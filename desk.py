"""
KLOT LOTIEM TEXT WORKSTATION - the browser desk.

One page that puts the four tools the operator needs side by side:

  * IEMBot Monitor  - live messages for the LOT room, with a SOUND button that
    chimes and pops up a desktop notification when a new NWS product or an
    IEM VTEC (severe weather) alert arrives.
  * IEM VTEC Browser - the Chicago/Romeoville VTEC event browser (Iowa
    Environmental Mesonet) with the LOT map, warnings at any past moment.
  * NWS Forecast USA Map - the whole United States forecast/warning map with
    zoom in and out, built from api.weather.gov active alerts.
  * VTEC History - the events VTEC says are done (or that you expired on this
    desk), each with an EXPIRE PRODUCT button and a DELETE button.

"Send and receive" is the live feed: every refresh pulls new alerts from NWS
and IEM, the desk keeps them in a local file (desk_state.json) so the ones you
expire and delete stay expired and deleted across restarts, and the sound /
notification is how an arriving alert reaches you.

Standard library only, like the rest of WEB_SERVER.
"""

import datetime as dt
import json
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import basemap
import feeds
import pages as P

HERE = Path(__file__).resolve().parent
STATE_FILE = HERE / "desk_state.json"
STATE_LOCK = threading.Lock()

# The desk watches the whole LOT county warning area and its neighbours, so a
# warning across the lake still reaches the operator.
# api.weather.gov takes one state per request, so the desk polls each area and
# merges them. LOT's warning area is northeast Illinois and northwest Indiana;
# the rest are there so a warning across the lake still reaches the desk.
WATCH_AREAS = ["IL", "IN", "WI", "IA", "MO"]
NWS_ACTIVE = "https://api.weather.gov/alerts/active?area={area}"

# One request per area: the service rejects limit/offset parameters.


def _nws_area(area):
    """Every active alert for one state, paging until the service stops."""
    # api.weather.gov refuses a limit (400) and an offset (403), so one plain
    # request per area returns everything active for it.
    data = json.loads(feeds._get(NWS_ACTIVE.format(area=urllib.parse.quote(area)),
                                 accept="application/geo+json"))
    return data.get("features") or []

ALERT_TTL = 60          # seconds: NWS api.weather.gov active alerts
HISTORY_LIMIT = 400


# ── state on disk ────────────────────────────────────────────────────────
def _empty_state():
    return {"expired": {}, "deleted": {}, "seen": [], "log": []}


def load_state():
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return _empty_state()
    base = _empty_state()
    base.update({k: v for k, v in data.items() if k in base})
    return base


def save_state(state):
    with STATE_LOCK:
        state["seen"] = state.get("seen", [])[-HISTORY_LIMIT:]
        state["log"] = state.get("log", [])[-HISTORY_LIMIT:]
        try:
            STATE_FILE.write_text(json.dumps(state, indent=1), encoding="utf-8")
        except Exception:
            pass


def mutate(fn):
    """Read-modify-write the desk state; returns whatever fn returns."""
    state = load_state()
    out = fn(state)
    save_state(state)
    return out


# ── NWS active alerts (api.weather.gov) ──────────────────────────────────
def _iso(value):
    """NWS timestamps come as 2026-12-04T18:00:00-06:00."""
    if not value:
        return ""
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""


# The desk speaks for LOT: alerts from these offices (and anything inside the
# LOT counties) are what it watches. Neighbouring offices are listed so a
# warning that crosses the lake or the state line still reaches the operator.
LOT_OFFICES = ("NWS Chicago", "NWS Northern Indiana", "NWS Milwaukee",
               "NWS Quad Cities", "NWS Lincoln", "NWS Central Illinois",
               "NWS Peoria", "NWS Indianapolis")
LOT_UGC = ("ILZ", "INZ")


def _is_lot(row):
    office = (row.get("office") or "").lower()
    if any(o.lower().split("nws ")[-1] in office for o in LOT_OFFICES):
        return True
    ugc = row.get("ugc") or ""
    return any(code in ugc for code in ("ILZ014", "ILZ013", "ILZ006", "ILZ005",
                                        "ILZ012", "ILZ011", "ILZ010", "ILZ019",
                                        "ILZ020", "ILZ021", "ILZ022", "ILZ023",
                                        "ILZ032", "ILZ033", "ILZ039",
                                        "INZ001", "INZ002", "INZ010",
                                        "INZ011", "INZ019", "INZ020"))


def nws_active(areas=None):
    """Active NWS alerts for the desk's areas, normalised for the page."""
    areas = tuple(areas or WATCH_AREAS)

    def build():
        features = []
        for area in areas:
            try:
                features.extend(_nws_area(area))
            except Exception:
                continue
        seen = set()
        out = []
        for f in features:
            pr = f.get("properties") or {}
            ident = pr.get("id") or f.get("id") or ""
            if not ident or ident in seen:
                continue
            seen.add(ident)
            area = ", ".join((pr.get("areaDesc") or "").split(";")[:4])
            out.append({
                "id": ident,
                "event": pr.get("event") or "Alert",
                "severity": pr.get("severity") or "",
                "urgency": pr.get("urgency") or "",
                "certainty": pr.get("certainty") or "",
                "status": pr.get("status") or "",
                "messageType": pr.get("messageType") or "",
                "headline": pr.get("headline") or pr.get("description", "")[:220],
                "area": area,
                "sent": pr.get("sent") or pr.get("effective") or "",
                "effective": pr.get("effective") or "",
                "onset": pr.get("onset") or "",
                "expires": pr.get("expires") or pr.get("ends") or "",
                "sender": pr.get("senderName") or "",
                "office": pr.get("senderName") or "",
                "ugc": ",".join(pr.get("geocode", {}).get("UGC") or []),
                "vtec": " ".join(pr.get("parameters", {}).get("VTEC") or []),
                "source": "NWS",
            })
        out.sort(key=lambda a: a.get("sent") or "", reverse=True)
        return out

    return feeds.cached("desk:nws:" + "-".join(areas), ALERT_TTL, build)


def iem_active():
    """KLOT VTEC events that IEM says are still running (not EXP/CAN)."""
    try:
        events = feeds.vtec_events()
    except Exception:
        return []
    now = dt.datetime.now(dt.timezone.utc)
    out = []
    for ev in events:
        exp = _iso(ev.get("expire"))
        if exp and exp < now:
            continue
        out.append({
            "id": "IEM-" + f"{ev['phenomena']}.{ev['significance']}."
                            f"{ev['eventid']:04d}-{ev['year']}",
            "event": ev.get("name") or "VTEC",
            "severity": "Extreme" if ev["phenomena"] in ("TO", "FF") else "Severe",
            "urgency": "Immediate",
            "certainty": "Observed",
            "status": "Actual",
            "messageType": "Alert",
            "headline": (f"{ev['name']} #{ev['eventid']:04d} "
                         f"({ev['phenomena']}.{ev['significance']}) "
                         f"UGC {ev.get('ugc') or '-'}"),
            "area": ev.get("ugc") or "LOT",
            "sent": ev.get("issue") or "",
            "effective": ev.get("issue") or "",
            "onset": ev.get("issue") or "",
            "expires": ev.get("expire") or "",
            "sender": "NWS Chicago/Romeoville (via IEM VTEC)",
            "ugc": ev.get("ugc") or "",
            "vtec": (f"/O.NEW.KLOT.{ev['phenomena']}.{ev['significance']}."
                     f"{ev['eventid']:04d}.{_compact(ev.get('issue'))}-"
                     f"{_compact(ev.get('expire'))}/"),
            "source": "IEM VTEC",
            "pid": ev.get("last_product_id") or ev.get("product_id") or "",
        })
    return out


def _compact(stamp):
    """2026-08-22T23:35:00Z -> 260822T2335Z (the VTEC form)."""
    when = _iso(stamp)
    if not when:
        return ""
    return when.strftime("%y%m%dT%H%MZ")


def current_alerts():
    """Both feeds, minus what this desk has expired or deleted."""
    state = load_state()
    expired = state.get("expired", {})
    deleted = state.get("deleted", {})
    out = []
    for src in (nws_active, iem_active):
        try:
            rows = src()
        except Exception:
            rows = []
        for row in rows:
            if row["id"] in deleted or row["id"] in expired:
                continue
            if src is nws_active and not _is_lot(row):
                continue
            out.append(row)
    out.sort(key=lambda a: (a.get("severity") != "Extreme",
                            a.get("sent") or ""), reverse=False)
    out.sort(key=lambda a: a.get("sent") or "", reverse=True)
    return out


def history():
    """Every alert the desk knows is finished: expired here, or past its end."""
    state = load_state()
    rows = []
    now = dt.datetime.now(dt.timezone.utc)
    for src in (nws_active, iem_active):
        try:
            live = src()
        except Exception:
            live = []
        for row in live:
            exp = _iso(row.get("expires"))
            if row["id"] in state.get("expired", {}):
                row = dict(row, ended="expired on this desk")
                rows.append(row)
            elif exp and exp < now:
                row = dict(row, ended="past its expiration time")
                rows.append(row)
    # alerts that dropped off the live feed entirely but are on the log
    known = {r["id"] for r in rows}
    for entry in state.get("log", []):
        if entry.get("id") and entry["id"] not in known:
            rows.append({"id": entry["id"], "event": entry.get("event", ""),
                         "headline": entry.get("headline", ""),
                         "area": entry.get("area", ""),
                         "sent": entry.get("sent", ""),
                         "expires": entry.get("expires", ""),
                         "severity": entry.get("severity", ""),
                         "source": entry.get("source", ""),
                         "ugc": entry.get("ugc", ""),
                         "vtec": entry.get("vtec", ""),
                         "ended": entry.get("why", "no longer in the feed")})
    rows.sort(key=lambda r: r.get("sent") or "", reverse=True)
    return rows[:200]


def new_since_seen():
    """Alert ids that arrived since the last time the desk looked."""
    state = load_state()
    seen = set(state.get("seen", []))
    live = current_alerts()
    fresh = [a for a in live if a["id"] not in seen]
    if fresh:
        def remember(st):
            ids = [a["id"] for a in live]
            st["seen"] = (st.get("seen", []) + [i for i in ids
                                                if i not in st.get("seen", [])])
            for a in fresh:
                st.setdefault("log", []).append({
                    "id": a["id"], "event": a.get("event"),
                    "headline": a.get("headline"), "area": a.get("area"),
                    "sent": a.get("sent"), "expires": a.get("expires"),
                    "severity": a.get("severity"), "source": a.get("source"),
                    "ugc": a.get("ugc"), "vtec": a.get("vtec"),
                })
        mutate(remember)
    return fresh


def expire(alert_id):
    def go(st):
        st.setdefault("expired", {})[alert_id] = _now()
        for entry in st.get("log", []):
            if entry.get("id") == alert_id:
                entry["why"] = "expired on this desk"
    mutate(go)


def delete(alert_id):
    def go(st):
        st.setdefault("deleted", {})[alert_id] = _now()
        st.get("expired", {}).pop(alert_id, None)
        st["log"] = [e for e in st.get("log", []) if e.get("id") != alert_id]
    mutate(go)


def restore(alert_id):
    def go(st):
        st.get("deleted", {}).pop(alert_id, None)
        st.get("expired", {}).pop(alert_id, None)
    mutate(go)


def _now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def history_json():
    """What the page's VTEC History button fetches."""
    return json.dumps({"generated": _now(),
                       "alerts": current_alerts(),
                       "history": history()}).encode("utf-8")


# ── USA forecast / warning map ───────────────────────────────────────────
# A coarse, recognisable outline of the contiguous United States. It is drawn
# under the alert polygons only so the map reads as the country; it is not a
# survey-grade boundary.
# Coast to coast, from Florida and the Gulf up the Atlantic seaboard, the
# northern border, the Pacific coast and the southwest border, back to Texas.
USA_OUTLINE = [
    (-124.7, 48.4), (-123.0, 48.2), (-122.8, 47.9), (-124.1, 46.9),
    (-123.9, 46.1), (-124.0, 44.6), (-124.4, 43.4), (-124.2, 42.0),
    (-124.4, 40.4), (-123.8, 39.4), (-122.5, 37.8), (-121.0, 36.3),
    (-120.6, 35.1), (-119.6, 34.4), (-118.4, 34.0), (-117.1, 32.5),
    (-114.7, 32.7), (-111.0, 31.3), (-108.2, 31.3), (-106.5, 31.8),
    (-104.9, 30.6), (-103.1, 29.0), (-101.4, 29.8), (-99.5, 27.5),
    (-97.1, 25.9), (-97.2, 27.8), (-95.2, 29.0), (-93.8, 29.7),
    (-91.5, 29.2), (-89.6, 29.1), (-89.0, 30.4), (-87.5, 30.3),
    (-85.4, 29.7), (-84.0, 30.1), (-82.7, 27.9), (-81.1, 25.2),
    (-80.1, 25.8), (-80.5, 27.4), (-81.0, 29.5), (-81.4, 31.1),
    (-80.9, 32.1), (-79.2, 33.2), (-77.9, 34.0), (-75.9, 35.2),
    (-76.0, 36.9), (-75.7, 38.0), (-74.9, 39.0), (-74.0, 40.5),
    (-72.0, 41.0), (-70.6, 41.6), (-70.0, 42.0), (-70.8, 42.9),
    (-70.0, 43.7), (-68.0, 44.3), (-67.0, 44.8), (-67.8, 45.7),
    (-69.2, 47.3), (-68.2, 47.4), (-67.8, 47.1), (-69.0, 47.6),
    (-70.0, 46.7), (-71.5, 45.0), (-74.7, 45.0), (-75.4, 44.8),
    (-76.5, 44.2), (-79.0, 43.3), (-79.1, 42.9), (-80.5, 42.3),
    (-82.4, 41.7), (-83.1, 42.3), (-82.5, 43.0), (-82.6, 45.0),
    (-84.6, 46.5), (-88.0, 48.3), (-89.6, 48.0), (-92.0, 46.7),
    (-95.0, 49.0), (-95.2, 49.4), (-104.0, 49.0), (-110.0, 49.0),
    (-116.0, 49.0), (-122.8, 49.0), (-124.7, 48.4),
]

USA_JS = r"""
(function(){
const M = window.KLOT_USA;
const svg = document.getElementById('usamap');
if (!svg) return;
const NS = 'http://www.w3.org/2000/svg';
const W = 1000, H = 590, pad = 16;
const b = {south:24.0, north:49.6, west:-125.4, east:-66.6};
function proj(lon, lat){
  const x = (lon - b.west) / (b.east - b.west);
  const y = (b.north - lat) / (b.north - b.south);
  return [pad + x * (W - 2*pad), pad + y * (H - 2*pad)];
}
function el(n, a){ const e = document.createElementNS(NS, n);
  for (const k in a) e.setAttribute(k, a[k]); return e; }
function d(rings){
  return rings.map(r => r.map((p,i) => { const q = proj(p[0], p[1]);
    return (i?'L':'M') + q[0].toFixed(1) + ' ' + q[1].toFixed(1); }).join(' ') + ' Z').join(' ');
}
let view = {x:0, y:0, k:1};
const gRoot = el('g'); svg.appendChild(gRoot);
svg.insertBefore(el('rect', {x:0,y:0,width:W,height:H,fill:'#0d1c2b'}), gRoot);
gRoot.appendChild(el('path', {d: d([M.outline]), fill:'#213a2c', stroke:'#5f8f76',
  'stroke-width':1.2}));
// the LOT county warning area, so the desk's own patch is findable on the map
(M.lot || []).forEach(c => c.rings.forEach(r => {
  gRoot.appendChild(el('path', {d: d([r]), fill:'#f2c14e', 'fill-opacity':0.22,
    stroke:'#f2c14e', 'stroke-width':1.1}));
}));
const lotLab = el('text', {x:0, y:0, 'font-size':12, 'font-weight':'bold',
  fill:'#f2c14e', 'paint-order':'stroke', stroke:'#0d1c2b', 'stroke-width':3});
const lotC = (M.lot || [])[0];
if (lotC) {
  let sx = 0, sy = 0, n = 0;
  (M.lot || []).forEach(c => c.rings.forEach(r => r.forEach(p => {
    const q = proj(p[0], p[1]); sx += q[0]; sy += q[1]; n++; })));
  lotLab.setAttribute('x', (sx/n + 10).toFixed(1));
  lotLab.setAttribute('y', (sy/n).toFixed(1));
  lotLab.textContent = 'LOT';
  gRoot.appendChild(lotLab);
}
const gAlerts = el('g'); gRoot.appendChild(gAlerts);
M.alerts.forEach(a => {
  if (!a.rings || !a.rings.length) return;
  const p = el('path', {d: d(a.rings), fill:a.color, 'fill-opacity':0.20,
    stroke:a.color, 'stroke-width':1.4});
  const t = el('title');
  t.textContent = `${a.event}\n${a.office || ''}\n${a.area}\nexpires ${a.expires || 'n/a'}`;
  p.appendChild(t);
  if (a.href) p.addEventListener('click', () => { window.location = a.href; });
  gAlerts.appendChild(p);
});
function apply(){ gRoot.setAttribute('transform',
  `translate(${view.x},${view.y}) scale(${view.k})`); }
function zoom(f, cx, cy){
  const k = Math.min(14, Math.max(0.7, view.k * f));
  const px = cx === undefined ? W/2 : cx, py = cy === undefined ? H/2 : cy;
  view.x = px - (px - view.x) * (k / view.k);
  view.y = py - (py - view.y) * (k / view.k);
  view.k = k; apply();
}
const zin = document.getElementById('uzin'), zout = document.getElementById('uzout'),
      zr = document.getElementById('uzreset');
if (zin) zin.onclick = () => zoom(1.4);
if (zout) zout.onclick = () => zoom(1/1.4);
if (zr) zr.onclick = () => { view = {x:0,y:0,k:1}; apply(); };
svg.addEventListener('wheel', e => {
  e.preventDefault();
  const r = svg.getBoundingClientRect();
  zoom(e.deltaY < 0 ? 1.2 : 1/1.2, (e.clientX-r.left)*(W/r.width),
       (e.clientY-r.top)*(H/r.height));
}, {passive:false});
let drag = null;
svg.addEventListener('mousedown', e => { drag = {x:e.clientX, y:e.clientY,
  vx:view.x, vy:view.y}; svg.style.cursor = 'grabbing'; });
window.addEventListener('mousemove', e => { if (!drag) return;
  const r = svg.getBoundingClientRect();
  view.x = drag.vx + (e.clientX-drag.x)*(W/r.width);
  view.y = drag.vy + (e.clientY-drag.y)*(H/r.height); apply(); });
window.addEventListener('mouseup', () => { drag = null; svg.style.cursor = 'grab'; });
apply();
})();
"""

USA_COLORS = {
    "Tornado Warning": "#ff2f2f",
    "Severe Thunderstorm Warning": "#ffd400",
    "Flash Flood Warning": "#00c46a",
    "Flood Warning": "#2ecc71",
    "Extreme Wind Warning": "#ff8c00",
    "Winter Storm Warning": "#4fa3ff",
    "Blizzard Warning": "#c39bff",
    "Ice Storm Warning": "#9ad0ff",
    "Heat Advisory": "#ff7a45",
    "Red Flag Warning": "#ff5ea8",
    "Watch": "#ff9bd2",
}


def usa_color(event):
    name = (event or "")
    for key, col in USA_COLORS.items():
        if key.lower() in name.lower():
            return col
    if "warning" in name.lower():
        return "#ff6b6b"
    if "watch" in name.lower():
        return "#ff9bd2"
    if "advisory" in name.lower():
        return "#6fb7ff"
    return "#8aa6bd"


def usa_payload(alerts):
    """Alert polygons for the USA map, from the NWS GeoJSON features."""
    try:
        features = []
        for area in WATCH_AREAS:
            features.extend(_nws_area(area))
    except Exception:
        features = []
    out = []
    for f in features:
        pr = f.get("properties") or {}
        geom = f.get("geometry") or {}
        rings = []
        if geom.get("type") == "Polygon":
            rings = [geom["coordinates"][0]]
        elif geom.get("type") == "MultiPolygon":
            rings = [poly[0] for poly in geom["coordinates"]]
        if not rings:
            continue
        out.append({
            "event": pr.get("event") or "Alert",
            "area": ", ".join((pr.get("areaDesc") or "").split(";")[:3]),
            "expires": pr.get("expires") or "",
            "color": usa_color(pr.get("event")),
            "rings": rings,
            "office": pr.get("senderName") or "",
            "href": (f"https://www.weather.gov/lot/" if "LOT" in
                     (pr.get("senderName") or "") else ""),
        })
    return out


def _lot_counties():
    """The LOT county warning area as map rings (cached with the module)."""
    out = []
    for c in basemap.counties():
        rings = c.get("rings") or []
        if rings:
            out.append({"name": c.get("name") or "", "rings": rings})
    return out


def usa_map(alerts=None):
    payload = {"outline": USA_OUTLINE, "alerts": usa_payload(alerts or []),
               "lot": _lot_counties(), "desk": [a["event"] for a in (alerts or [])]}
    data = json.dumps(payload).replace("</", "<\\/")
    return f"""
<script>window.KLOT_USA = {data};</script>
<section class="panel">
  <h2>NWS Forecast &middot; USA map &middot; active alerts</h2>
  <div class="body" style="padding-bottom:0">
    <p class="sub" style="margin:0">api.weather.gov publishes alert areas as county
    lists, not outlines, so the map shows the outline of the United States and the
    LOT county warning area (in gold) rather than filled alert polygons. The
    warnings with outlines of their own are on the
    <a href="vtec.html">VTEC Browser's LOT map</a>, which draws storm based warning
    polygons for the office.</p>
  </div>
  <div style="position:relative;background:#0d1c2b">
    <svg id="usamap" viewBox="0 0 1000 590" style="width:100%;height:auto;display:block;
      cursor:grab;touch-action:none"></svg>
    <div style="position:absolute;top:10px;right:10px;display:flex;flex-direction:column;gap:6px">
      <button id="uzin" title="Zoom in">+</button>
      <button id="uzout" title="Zoom out">&minus;</button>
      <button id="uzreset" class="ghost" title="Reset view">&#8634;</button>
    </div>
    <div style="position:absolute;bottom:8px;left:10px;font-size:11px;color:#cfe0ee;
      background:rgba(6,18,30,.75);padding:6px 10px;border-radius:3px">
      Active NWS alerts for the United States, from api.weather.gov &middot; gold is the
      LOT county warning area &middot; drag to pan &middot; wheel or + / &minus; to zoom.
    </div>
  </div>
</section>
<script>{USA_JS}</script>
"""


# ── the desk page ────────────────────────────────────────────────────────
DESK_JS = r"""
(function(){
const refreshMs = 60000;
let soundOn = true, lastIds = new Set();

function chime(){
  if (!soundOn) return;
  try {
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const ctx = chime.ctx || (chime.ctx = new C());
    // NWS alert attention: two short 1050 Hz pips, like the NWR tone
    [0, 0.42].forEach(offset => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = 'sine'; o.frequency.value = 1050;
      g.gain.setValueAtTime(0.0001, ctx.currentTime + offset);
      g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + offset + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + offset + 0.34);
      o.connect(g); g.connect(ctx.destination);
      o.start(ctx.currentTime + offset); o.stop(ctx.currentTime + offset + 0.36);
    });
  } catch (e) {}
}

function notify(list){
  if (!soundOn || !list.length) return;
  chime();
  const first = list[0];
  const body = list.length === 1
    ? `${first.event} — ${first.area || ''}`
    : `${list.length} new alerts — ${first.event} …`;
  if (window.Notification && Notification.permission === 'granted') {
    const n = new Notification('KLOT LOTIEM — NWS / IEM VTEC alert', {body});
    n.onclick = () => window.focus();
  }
  const box = document.getElementById('alertpop');
  if (box) {
    box.innerHTML = `<b>${list.length} new alert${list.length>1?'s':''}</b><br>`
      + list.slice(0,4).map(a => `${a.event} &middot; ${a.area || ''}`).join('<br>')
      + `<div style="margin-top:6px"><button onclick="this.closest('#alertpop').style.display='none'">
         Dismiss</button></div>`;
    box.style.display = 'block';
    setTimeout(() => { box.style.display = 'none'; }, 20000);
  }
}

async function poll(){
  try {
    const r = await fetch('desk.json?t=' + Date.now(), {cache:'no-store'});
    const data = await r.json();
    const ids = new Set(data.alerts.map(a => a.id));
    const fresh = data.alerts.filter(a => !lastIds.has(a.id));
    if (lastIds.size && fresh.length) notify(fresh);
    lastIds = ids;
    const badge = document.getElementById('alertcount');
    if (badge) badge.textContent = data.alerts.length;
    const stamp = document.getElementById('lastpoll');
    if (stamp) stamp.textContent = new Date().toLocaleTimeString('en-US',
      {timeZone:'America/Chicago', timeZoneName:'short'});
  } catch (e) {}
}

function toggleSound(btn){
  soundOn = !soundOn;
  btn.textContent = soundOn ? '\uD83D\uDD14 SOUND ON' : '\uD83D\uDD07 SOUND OFF';
  btn.style.background = soundOn ? '#1f9d55' : '#3d4b58';
  if (soundOn) chime();
}

async function askPermission(){
  if (window.Notification && Notification.permission === 'default') {
    try { await Notification.requestPermission(); } catch (e) {}
  }
}

async function loadHistory(){
  const box = document.getElementById('history');
  box.innerHTML = '<div class="empty">loading VTEC history…</div>';
  try {
    const r = await fetch('desk.json?t=' + Date.now(), {cache:'no-store'});
    const data = await r.json();
    if (!data.history.length) {
      box.innerHTML = '<div class="empty">No expired alerts yet. Alerts appear here '
        + 'when they pass their expiration time or when you expire one.</div>';
      return;
    }
    box.innerHTML = '<table><thead><tr><th>Issued</th><th>Product</th><th>Area</th>'
      + '<th>Expired</th><th>Why</th><th>Action</th></tr></thead><tbody>'
      + data.history.map(a => `<tr><td class="mono">${(a.sent||'').replace('T',' ').slice(0,16)}Z</td>
          <td><b>${a.event||''}</b><div class="mono" style="color:#8aa6bd">${a.id}</div></td>
          <td class="mono">${a.area||''}</td>
          <td class="mono">${(a.expires||'').replace('T',' ').slice(0,16)}Z</td>
          <td>${a.ended||''}</td>
          <td style="white-space:nowrap">
            <button class="ghost" onclick="deskAction('expire','${a.id}')">Expire Product</button>
            <button style="background:#c0392b" onclick="deskAction('delete','${a.id}')">Delete</button>
          </td></tr>`).join('') + '</tbody></table>';
  } catch (e) {
    box.innerHTML = '<div class="empty">Could not load the history.</div>';
  }
}

async function deskAction(kind, id){
  if (kind === 'delete' && !confirm('Delete this expired product from the VTEC history?')) return;
  await fetch('desk.json?action=' + kind + '&id=' + encodeURIComponent(id),
              {method:'POST', cache:'no-store'});
  loadHistory();
  poll();
}

window.deskAction = deskAction;
window.toggleSound = toggleSound;
window.loadHistory = loadHistory;

document.addEventListener('DOMContentLoaded', () => {
  const btn = document.getElementById('soundbtn');
  if (btn) { btn.textContent = '\uD83D\uDD14 SOUND ON';
    btn.onclick = () => { askPermission(); toggleSound(btn); }; }
  poll();
  setInterval(poll, refreshMs);
  setInterval(() => { if (document.getElementById('history').style.display !== 'none')
    loadHistory(); }, 120000);
  const hb = document.getElementById('histbtn');
  if (hb) hb.onclick = () => {
    const box = document.getElementById('history');
    const open = box.style.display !== 'none';
    box.style.display = open ? 'none' : 'block';
    hb.textContent = open ? 'VTEC History' : 'Hide VTEC History';
    if (!open) loadHistory();
  };
});
})();
"""


def _alert_rows(alerts):
    if not alerts:
        return ('<tr><td colspan="6" class="empty">No NWS or IEM VTEC alerts are '
                'in effect for the LOT area right now. The desk keeps listening; '
                'the sound and the popup fire when one arrives.</td></tr>')
    out = []
    for a in alerts[:60]:
        link = (f'<a href="product.html?id={P.esc(a["pid"])}">text</a>'
                if a.get("pid") else "")
        link += (f' <button class="ghost" style="padding:2px 6px;font-size:11px" '
                 f'onclick="deskAction(\'expire\',\'{P.esc(a["id"])}\')">'
                 f'Expire</button>')
        ugc = (a.get("ugc") or "").split(",")
        ugc_txt = ugc[0] + (f" +{len(ugc)-1}" if len(ugc) > 1 else "") if ugc[0] else "-"
        out.append(
            "<tr>"
            f"<td class='mono' nowrap>{(a.get('sent') or '')[:16].replace('T',' ')}Z</td>"
            f"<td nowrap>{P.pill_for(a.get('event'))}<div class='mono' "
            f"style='color:#8aa6bd'>{P.esc(a.get('source'))}</div></td>"
            f"<td>{P.esc((a.get('headline') or '')[:180])}"
            f"<div class='mono' style='color:#8aa6bd'>"
            f"{P.esc((a.get('office') or '')[:60])}</div></td>"
            f"<td class='mono'>{P.esc(ugc_txt)}</td>"
            f"<td class='mono' nowrap>{(a.get('expires') or '')[:16].replace('T',' ')}Z</td>"
            f"<td>{link}</td>"
            "</tr>")
    return "".join(out)


def desk():
    try:
        alerts = current_alerts()
        err = ""
    except Exception as exc:
        alerts, err = [], str(exc)
    try:
        bot = feeds.iembot_room("LOT")
        bot_err = ""
    except Exception as exc:
        bot, bot_err = [], str(exc)
    try:
        events = feeds.vtec_events()
    except Exception:
        events = []

    bot_rows = "".join(
        "<tr>"
        f"<td class='mono' nowrap>{P.esc((m.get('ts') or '')[:16].replace('T',' '))}Z</td>"
        f"<td class='mono'>{P.esc(m.get('author'))}</td>"
        f"<td>{m.get('log') or P.esc(m.get('text'))}</td>"
        "</tr>" for m in bot[:40]) or (
        f'<tr><td colspan="3" class="empty">'
        f'{P.esc(bot_err) or "The LOT IEMBot room is quiet right now."}</td></tr>')

    top = "".join(
        f'<tr><td class="mono">{(e.get("issue") or "")[:16].replace("T"," ")}Z</td>'
        f'<td>{P.pill_for(e.get("name"))}</td>'
        f'<td><a href="vtec.html?year={e["year"]}&phenomena={e["phenomena"]}'
        f'&significance={e["significance"]}&eventid={e["eventid"]:04d}">'
        f'#{e["eventid"]:04d}</a></td></tr>' for e in events[:8])

    body = f"""
<h1>KLOT LOTIEM TEXT WORKSTATION &mdash; web desk</h1>
<p class="sub">IEMBot monitor with sound and pop-up, the IEM VTEC browser for
Chicago/Romeoville, the NWS forecast map of the United States, and a VTEC
history where expired products are expired and deleted.</p>

<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">
  <section class="panel"><h2>Alert sound</h2><div class="body">
    <button id="soundbtn" style="background:#1f9d55;width:100%">&#128276; SOUND ON</button>
    <p class="sub" style="margin:8px 0 0">Chimes the 1050 Hz attention pip and pops up
    a desktop notification the moment a new NWS product or IEM VTEC alert arrives.
    Allow notifications when the browser asks.</p>
  </div></section>
  <section class="panel"><h2>In effect now</h2><div class="body">
    <div style="font-size:34px;font-weight:700;color:#f2c14e"
      id="alertcount">{len(alerts)}</div>
    <div class="mono" style="color:#8aa6bd;font-size:12px">WFO LOT alerts only
    (Chicago/Romeoville, Northern Indiana and the neighbours)</div>
    <p class="sub" style="margin:0">Last check: <span id="lastpoll">-</span> &middot;
    every 60 s</p>
  </div></section>
  <section class="panel"><h2>Send &amp; receive</h2><div class="body">
    <p class="sub" style="margin:0 0 8px">Receiving is the live feed above. To send an
    alert, take it into the workstation's WarnGen and BMH.</p>
    <a class="btn" href="vtec.html">VTEC Browser</a>
    <a class="btn" style="background:#1b3a55" href="iembot.html">IEMBot Monitor</a>
  </div></section>
  <section class="panel"><h2>VTEC history</h2><div class="body">
    <button id="histbtn" class="ghost" style="width:100%">VTEC History</button>
    <p class="sub" style="margin:8px 0 0">Expired products, with Expire Product and
    Delete.</p>
  </div></section>
</div>

{'<div class="note" style="margin-top:12px">'+P.esc(err)+'</div>' if err else ''}

<div id="alertpop" style="display:none;position:fixed;right:18px;top:18px;z-index:50;
  background:#8e1b1b;color:#fff;padding:14px 16px;border-radius:6px;max-width:340px;
  box-shadow:0 8px 30px rgba(0,0,0,.55);font-size:13px;line-height:1.5"></div>

<div class="grid" style="margin-top:14px">
  <section class="panel"><h2>NWS &amp; IEM VTEC alerts in effect &middot; LOT area</h2>
    <table><thead><tr><th>Sent (Z)</th><th>Product</th><th>Headline</th><th>UGC</th>
    <th>Expires (Z)</th><th>Text</th></tr></thead>
    <tbody>{_alert_rows(alerts)}</tbody></table>
  </section>
</div>

<div id="history" class="panel" style="display:none;margin-top:14px">
  <h2>VTEC History &middot; expired products</h2>
  <div class="body"><div class="empty">Open VTEC History above to load it.</div></div>
</div>

<div class="grid g2" style="margin-top:14px">
  <section class="panel"><h2>IEMBot Monitor &middot; room LOT</h2>
    <table><thead><tr><th>Timestamp (Z)</th><th>Author</th><th>Message</th></tr></thead>
    <tbody>{bot_rows}</tbody></table>
  </section>
  <section class="panel"><h2>Latest VTEC events &middot; KLOT</h2>
    <table><thead><tr><th>Issued (Z)</th><th>Product</th><th>Event</th></tr></thead>
    <tbody>{top or '<tr><td colspan="3" class="empty">No VTEC events right now.</td></tr>'}
    </tbody></table>
    <div class="body"><a class="btn" href="vtec.html">Open the VTEC Browser</a></div>
  </section>
</div>

<div style="margin-top:14px">{usa_map()}</div>

<div class="grid g2" style="margin-top:14px">
  <section class="panel"><h2>Iowa Environmental Mesonet &middot; VTEC Browser</h2>
    <div class="body">
      <p class="sub">The same VTEC service IEM publishes, for KLOT/LOT: every event,
      the map at any past moment, and the product text.</p>
      <a class="btn" href="vtec.html">VTEC Browser (Chicago / IEM)</a>
      <a class="btn" style="background:#1b3a55" target="_blank" rel="noopener"
        href="https://mesonet.agron.iastate.edu/vtec/">mesonet.agron.iastate.edu/vtec</a>
    </div></section>
  <section class="panel"><h2>NWS Forecast &middot; Chicago/Romeoville</h2>
    <div class="body">
      <p class="sub">The office forecast, the WWA summary and the local warnings.</p>
      <a class="btn" href="nws_alerts.html">NWS Alerts &amp; Tests</a>
      <a class="btn" style="background:#1b3a55" target="_blank" rel="noopener"
        href="https://www.weather.gov/lot/">weather.gov/lot</a>
    </div></section>
</div>
<script>{DESK_JS}</script>"""
    return P.page("KLOT LOTIEM Web Desk", body, "desk.html", refresh=120)
