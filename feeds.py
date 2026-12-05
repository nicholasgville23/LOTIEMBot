"""
KLOT IEMBot / Alerts feed service.

Pulls the live feeds used by the WEB_SERVER pages and keeps a small
in-memory cache so the HTML pages never hammer the upstream sites:

  IEMBot monitor  https://weather.im/iembot-json/room/LOT?seqnum=N
  IEM VTEC        https://mesonet.agron.iastate.edu/json/vtec_events_bywfo.py?wfo=KLOT
  IEM text        https://mesonet.agron.iastate.edu/api/1/nwstext/<product id>
  NWS WWA         https://forecast.weather.gov/wwamap/wwatxtget.php?cwa=LOT&wwa=all
  NWS products    https://forecast.weather.gov/product.php?site=LOT&issuedby=LOT&product=<PIL>

Standard library only (urllib), no keys required.
"""

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html import unescape

UA = "KLOT-LOTIEM-WEB/1.0 (NWS LOT text workstation simulator)"
TIMEOUT = 25

IEMBOT_ROOMS = ["LOT", "LOT-ALL", "SPC", "NHC"]
IEM_VTEC = "https://mesonet.agron.iastate.edu/json/vtec_events_bywfo.py?wfo=KLOT"
IEM_TEXT = "https://mesonet.agron.iastate.edu/api/1/nwstext/"
IEM_SBW = "https://mesonet.agron.iastate.edu/geojson/sbw.geojson?wfo=KLOT"
NWS_WWA = "https://forecast.weather.gov/wwamap/wwatxtget.php?cwa=LOT&wwa="
NWS_PRODUCT = ("https://forecast.weather.gov/product.php?site=LOT&issuedby=LOT"
               "&product={pil}&format=TXT&version={version}&glossary=0")
NWS_ALERTS = "https://api.weather.gov/alerts/active"

# PILs shown on the NWS Alerts & Tests page (product.php supports these)
PRODUCTS = [
    ("AFD", "Area Forecast Discussion"),
    ("SPS", "Special Weather Statement"),
    ("NPW", "Non-Precipitation Warnings / Advisories"),
    ("CLI", "Climate Report"),
    ("RWR", "Regional Weather Roundup"),
    ("HWO", "Hazardous Weather Outlook"),
    ("ZFP", "Zone Forecast Product"),
    ("TID", "Tide Report"),
    ("MWS", "Marine Weather Statement"),
    ("SMW", "Special Marine Warning"),
    ("SCY", "Small Craft Advisory"),
    ("GLF", "Great Lakes Forecast"),
    ("ESF", "Hydrologic Outlook"),
    ("HYD", "Hydrologic Forecast"),
    ("LST", "Local Storm Report"),
    ("PNS", "Public Information Statement"),
    ("LSR", "Local Storm Report (LSR)"),
    ("NSH", "Nearshore Marine Forecast"),
]

PHENOMENA = {
    "TO": "Tornado", "SV": "Severe Thunderstorm", "FF": "Flash Flood",
    "FA": "Flood", "FL": "Flood", "WS": "Winter Storm", "WW": "Winter Weather",
    "WC": "Wind Chill", "HS": "Heavy Snow", "LE": "Lake Effect Snow",
    "BZ": "Blizzard", "IS": "Ice Storm", "EC": "Extreme Cold",
    "EH": "Excessive Heat", "HT": "Heat", "HW": "High Wind",
    "WI": "Wind", "LW": "Lake Wind", "SC": "Small Craft", "SR": "Storm",
    "GL": "Gale", "MA": "Marine", "FA": "Areal Flood", "SU": "High Surf",
    "DS": "Dust Storm", "FG": "Dense Fog", "FW": "Fire Weather",
    "RF": "Red Flag", "ZF": "Freezing Fog", "ZF": "Freezing Fog",
    "BS": "Blowing Snow", "SB": "Snow and Blowing Snow",
}
SIGNIFICANCE = {"W": "Warning", "Y": "Advisory", "A": "Watch",
                "S": "Statement", "F": "Forecast", "O": "Outlook",
                "N": "Synopsis", "E": "Watch Status"}

_cache = {}
_lock = threading.Lock()


def _get(url, accept="application/json", body=None):
    headers = {"User-Agent": UA, "Accept": accept}
    data = None
    if body is not None:
        data = body.encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as fh:
        raw = fh.read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", "replace")


def cached(key, seconds, builder):
    """Return a cached value, refreshing in the background when stale."""
    now = time.time()
    with _lock:
        hit = _cache.get(key)
    if hit and now - hit[0] < seconds:
        return hit[1]
    try:
        value = builder()
    except Exception as exc:  # keep the stale copy, report the failure
        if hit:
            return hit[1]
        raise exc
    with _lock:
        _cache[key] = (now, value)
    return value


# ── IEMBot ───────────────────────────────────────────────────────────────
def iembot_room(room="LOT"):
    """Most recent messages for one IEMBot room (newest first)."""
    def build():
        url = f"https://weather.im/iembot-json/room/{room}?seqnum=0"
        data = json.loads(_get(url))
        msgs = data.get("messages") or []
        out = []
        for m in msgs:
            log = m.get("log") or ""
            text = unescape(re.sub(r"<[^>]+>", "", log)).strip()
            out.append({
                "seqnum": m.get("seqnum"),
                "ts": m.get("ts"),
                "author": m.get("author") or "iembot",
                "log": log,
                "text": text,
            })
        out.sort(key=lambda r: (r.get("seqnum") or 0), reverse=True)
        return out
    return cached(f"iembot:{room}", 60, build)


# ── IEM VTEC events ──────────────────────────────────────────────────────
def _event_key(ev):
    return (ev.get("phenomena"), ev.get("significance"), ev.get("eventid"))


def vtec_events(year=None, limit=400):
    """VTEC events for KLOT from the IEM JSON service, newest first."""
    def build():
        data = json.loads(_get(IEM_VTEC))
        events = data.get("events") or []
        # the service returns one row per VTEC action; fold into one event
        folded = {}
        for ev in events:
            key = _event_key(ev)
            row = folded.get(key)
            if row is None:
                folded[key] = dict(ev)
                row = folded[key]
            else:
                if (ev.get("issue") or "") > (row.get("issue") or ""):
                    row["issue"] = ev["issue"]
                    row["product_id"] = ev.get("product_id")
                if (ev.get("expire") or "") > (row.get("expire") or ""):
                    row["expire"] = ev["expire"]
                row["last_product_id"] = ev.get("last_product_id")
                row["updated"] = ev.get("updated")
        out = []
        for ev in folded.values():
            phe = ev.get("phenomena") or ""
            sig = ev.get("significance") or ""
            ev["name"] = f"{PHENOMENA.get(phe, phe)} {SIGNIFICANCE.get(sig, sig)}".strip()
            ev["year"] = int((ev.get("issue") or "2025")[:4])
            ev["ugc"] = ev.get("ugc") or ""
            out.append(ev)
        out.sort(key=lambda e: e.get("issue") or "", reverse=True)
        if year:
            out = [e for e in out if e.get("year") == int(year)]
        return out[:limit]
    return cached(f"vtec:{year}", 300, build)


def vtec_event(phenomena, significance, eventid, year=None):
    for ev in vtec_events(year):
        if (ev["phenomena"] == phenomena and ev["significance"] == significance
                and str(ev["eventid"]).zfill(4) == str(eventid).zfill(4)):
            return ev
    return None


def product_text(product_id):
    """Raw NWS text product by IEM product id (e.g. 202612022009-KLOT-AFD-AFDLOT)."""
    if not product_id or not re.match(
            r"^\d{12}-[A-Z]{4}-[A-Z0-9]{6}-[A-Z0-9]{6}$", product_id):
        raise ValueError("bad product id")
    return cached(f"nwstext:{product_id}", 3600,
                  lambda: _get(IEM_TEXT + product_id, "text/plain"))


SBW_TS = "https://mesonet.agron.iastate.edu/geojson/sbw.geojson?ts="
IEM_WATCHES = "https://mesonet.agron.iastate.edu/json/spcwatch.py"


def sbw_geojson(ts=None, wfo="LOT"):
    """Storm based warning polygons as of `ts` (ISO, default now), for one WFO.

    The service returns every office's polygons at that moment; this keeps the
    requested office (and KLOT, which IEM uses interchangeably).
    """
    def build():
        stamp = ts or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        url = SBW_TS + urllib.parse.quote(stamp)
        data = json.loads(_get(url))
        feats = data.get("features") or []
        if wfo:
            want = {wfo.upper(), "K" + wfo.upper(), wfo.upper().lstrip("K")}
            feats = [f for f in feats
                     if ((f.get("properties") or {}).get("wfo") or "").upper() in want]
        return feats
    return cached(f"sbw:{wfo}:{ts or 'now'}", 120, build)


def watches_geojson():
    """SPC watch outlines (tornado / severe thunderstorm watches)."""
    def build():
        data = json.loads(_get(IEM_WATCHES))
        feats = data.get("features") or []
        out = []
        for f in feats:
            props = f.get("properties") or {}
            num = props.get("num") or props.get("watch") or ""
            typ = (props.get("type") or props.get("phenomena") or "").upper()
            if "TOR" in typ or typ in ("TO", "TOR"):
                name = "Tornado Watch"
            elif "SVR" in typ or "SEV" in typ or typ in ("SV", "SVR"):
                name = "Severe Thunderstorm Watch"
            else:
                name = props.get("name") or "Watch"
            p = dict(props)
            p["ps"] = name
            p["eventid"] = num
            p["href"] = f"https://mesonet.agron.iastate.edu/vtec/#{num}"
            out.append({"type": "Feature", "properties": p,
                        "geometry": f.get("geometry")})
        return out
    return cached("watches", 300, build)


# ── NWS WWA (Watches, Warnings & Advisories) ─────────────────────────────
def _strip_html(html):
    text = re.sub(r"(?is)<(script|style).*?</\1>", "", html)
    text = re.sub(r"(?i)<br\s*/?>", "\n", text)
    text = re.sub(r"(?i)</p>", "\n\n", text)
    text = re.sub(r"<[^>]+>", "", text)
    return unescape(text).replace("\xa0", " ")


def wwa_products(wwa="all"):
    """Parse the forecast.weather.gov WWA summary into product blocks.

    The page keeps every product inside a single <pre>, separated by '$$';
    each block starts with its title line (often repeated) and the issuing
    office line.
    """
    def build():
        html = _get(NWS_WWA + urllib.parse.quote(wwa), "text/html")
        chunks = re.findall(r"(?is)<pre[^>]*>(.*?)</pre>", html)
        if not chunks:
            return []
        text = unescape(re.sub(r"<[^>]+>", "", "$$".join(chunks)))
        text = text.replace("\r\n", "\n").replace("\xa0", " ")
        blocks = []
        for part in text.split("$$"):
            lines = [ln.rstrip() for ln in part.strip("\n").split("\n")]
            if len(lines) < 4:
                continue
            title, office = "", ""
            for i, ln in enumerate(lines):
                if "National Weather Service" in ln:
                    office = ln.replace("National Weather Service", "").strip()
                    title = lines[i - 1].strip() if i else ""
                    break
            if not office:
                continue
            # the doubled title ("Hazardous Weather OutlookHazardous...")
            if title and len(title) % 2 == 0 and title[:len(title)//2] == title[len(title)//2:]:
                title = title[:len(title)//2]
            blocks.append({"title": title or "Product", "office": office,
                           "text": "\n".join(lines).strip("\n")})
        return blocks
    return cached(f"wwa:{wwa}", 180, build)


def wwa_for_lot():
    """Only the products issued by the Chicago/Romeoville (LOT) office."""
    out = []
    for b in wwa_products("all"):
        office = (b.get("office") or "").upper()
        if "CHICAGO" in office or "ROMEOVILLE" in office:
            out.append(b)
    return out


# ── NWS products (product.php) ───────────────────────────────────────────
def nws_product(pil, version=1):
    def build():
        html = _get(NWS_PRODUCT.format(pil=pil, version=version), "text/html")
        m = re.search(r"(?is)<pre[^>]*>(.*?)</pre>", html)
        if not m:
            return ""
        text = unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        return text.replace("\r\n", "\n").strip("\n")
    return cached(f"product:{pil}:{version}", 300, build)


def nws_product_versions(pil):
    """How many versions of a product the NWS page is currently offering."""
    def build():
        html = _get(NWS_PRODUCT.format(pil=pil, version=1), "text/html")
        nums = [int(n) for n in re.findall(r"product=" + pil + r"&format=TXT&version=(\d+)",
                                           html)]
        return max(nums) if nums else 1
    return cached(f"versions:{pil}", 300, build)


# ── api.weather.gov (backup for the alert map) ───────────────────────────
def api_alerts(area="IL"):
    def build():
        data = json.loads(_get(f"{NWS_ALERTS}?area={area}"))
        return data.get("features") or []
    return cached(f"apialerts:{area}", 120, build)


# ── feed health ──────────────────────────────────────────────────────────
def feed_status():
    """One row per upstream feed: name, url, ok, detail."""
    rows = []

    def probe(name, url, fn):
        t0 = time.time()
        try:
            value = fn()
            n = len(value) if hasattr(value, "__len__") else 1
            rows.append({"name": name, "url": url, "ok": True,
                         "detail": f"{n} item(s)",
                         "ms": int((time.time() - t0) * 1000)})
        except Exception as exc:
            rows.append({"name": name, "url": url, "ok": False,
                         "detail": str(exc)[:120],
                         "ms": int((time.time() - t0) * 1000)})

    probe("IEMBot room LOT", "https://weather.im/iembot-json/room/LOT?seqnum=0",
          lambda: iembot_room("LOT"))
    probe("IEM VTEC (KLOT)", IEM_VTEC, lambda: vtec_events())
    probe("IEM SBW geojson", IEM_SBW, sbw_geojson)
    probe("NWS WWA text (LOT)", NWS_WWA + "all", lambda: wwa_products("all"))
    probe("NWS product AFD", NWS_PRODUCT.format(pil="AFD", version=1),
          lambda: nws_product("AFD"))
    probe("api.weather.gov alerts", f"{NWS_ALERTS}?area=IL",
          lambda: api_alerts("IL"))
    return rows
