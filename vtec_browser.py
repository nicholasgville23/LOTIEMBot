"""
VTEC Browser for KLOT/LOT - the IEM VTEC product browser, the LOT map and the
WWA / NWS product pages joined into one place inside the KLOT WEB_SERVER.

    vtec.html?year=2026&phenomena=SV&significance=W&eventid=0069   one event
    vtec.html?year=2026&phenomena=SV                              all SV events
    vtec.html                                                      the browser form
"""

import datetime as dt

import basemap
import feeds
import klotmap
import pages as P

PHENOMENA = [
    ("TO", "Tornado"), ("SV", "Severe Thunderstorm"), ("FF", "Flash Flood"),
    ("FA", "Areal Flood"), ("FL", "River Flood"), ("WS", "Winter Storm"),
    ("WW", "Winter Weather"), ("WC", "Wind Chill"), ("HS", "Heavy Snow"),
    ("LE", "Lake Effect Snow"), ("BZ", "Blizzard"), ("IS", "Ice Storm"),
    ("EC", "Extreme Cold"), ("EH", "Excessive Heat"), ("HT", "Heat"),
    ("HW", "High Wind"), ("WI", "Wind"), ("LW", "Lake Wind"),
    ("SC", "Small Craft"), ("GL", "Gale"), ("SR", "Storm"), ("MA", "Marine"),
    ("FG", "Dense Fog"), ("ZF", "Freezing Fog"), ("DS", "Dust Storm"),
    ("FW", "Fire Weather"), ("RF", "Red Flag"), ("SU", "High Surf"),
    ("BS", "Blowing Snow"), ("RWT", "Required Weekly Test"),
    ("RMT", "Required Monthly Test"), ("DMO", "Practice / Demo"),
]
SIGNIFICANCE = [("W", "Warning"), ("Y", "Advisory"), ("A", "Watch"),
                ("S", "Statement"), ("F", "Forecast"), ("O", "Outlook")]


def _map_for(ts):
    """Map at one moment (UTC ISO), with the warnings in effect then."""
    try:
        sbw = feeds.sbw_geojson(ts)
    except Exception:
        sbw = []
    try:
        watches = feeds.watches_geojson()
    except Exception:
        watches = []
    label = f"LOT Map &middot; warnings in effect {P.z_ts(ts)}" if ts else "LOT Map"
    return klotmap.map_page(sbw, watches, label)


def _products_panel(ev, text):
    pid = ev.get("last_product_id") or ""
    head = text.splitlines()[0] if text else pid
    return P.product_panel(f"{head}", text,
                           f"{pid} &middot; last product for this event")


def _map_section(year, ts):
    try:
        sbw = feeds.sbw_geojson(ts)
    except Exception:
        sbw = []
    try:
        watches = feeds.watches_geojson()
    except Exception:
        watches = []
    note = ""
    if not sbw and not ts:
        note = ('<div class="note" style="margin:0 12px 12px">No LOT storm based '
                'warning is in effect at this moment, so the map shows the counties, '
                'radars and transmitters only. Pick a time below to see the polygons '
                'that were in effect then.</div>')
    return note + klotmap.map_page(sbw, watches, "LOT Map &middot; warnings in effect")


def _time_form(year, ts):
    default = ts or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
    return f"""
<form class="filters" method="get" action="vtec.html">
  <input type="hidden" name="year" value="{P.esc(year)}">
  <label>Map time (UTC)
    <input type="datetime-local" name="ts" value="{P.esc(default[:16])}"></label>
  <button type="submit">Show warnings at that time</button>
  <span class="sub" style="margin:0 0 0 auto">
    e.g. 2026-04-02T23:35 - the SV warnings #52 and #53 in effect that evening
  </span>
</form>"""


def _event_table(events, limit=150):
    rows = []
    for ev in events[:limit]:
        q = (f"vtec.html?year={ev['year']}&phenomena={ev['phenomena']}"
             f"&significance={ev['significance']}&eventid={ev['eventid']:04d}")
        pid = ev.get("last_product_id") or ""
        rows.append(
            "<tr>"
            f"<td class='mono' nowrap>{P.z_ts(ev.get('issue'))}</td>"
            f"<td>{P.pill_for(ev['name'])}</td>"
            f"<td class='mono'>{P.esc(ev.get('ugc')) or '-'}</td>"
            f"<td class='mono' nowrap>{P.z_ts(ev.get('expire'))}</td>"
            f"<td><a href='{q}'>#{ev['eventid']:04d}</a>"
            + (f" &middot; <a href='product.html?id={pid}'>{P.esc(pid[-6:])}</a>"
               if pid else "")
            + "</td></tr>")
    if not rows:
        return ('<tr><td colspan="5" class="empty">No VTEC events for this filter. '
                'Try another year or product.</td></tr>')
    return "".join(rows)


def _browser_form(year, phenomena, significance, eventid):
    years = sorted({2026, 2025, 2024} | {e["year"] for e in feeds.vtec_events()},
                   reverse=True)
    yopts = "".join(f'<option value="{y}"{" selected" if str(y) == str(year) else ""}>'
                    f"{y}</option>" for y in years)
    popts = '<option value="">all</option>' + "".join(
        f'<option value="{c}"{" selected" if c == phenomena else ""}>{c} - {n}</option>'
        for c, n in PHENOMENA)
    sopts = '<option value="">all</option>' + "".join(
        f'<option value="{c}"{" selected" if c == significance else ""}>{c} - {n}</option>'
        for c, n in SIGNIFICANCE)
    return f"""
<form class="filters" method="get" action="vtec.html">
  <label>Year <select name="year">{yopts}</select></label>
  <label>Phenomena <select name="phenomena">{popts}</select></label>
  <label>Significance <select name="significance">{sopts}</select></label>
  <label>Event # <input name="eventid" size="5" value="{P.esc(eventid)}"
     placeholder="e.g. 0069"></label>
  <button type="submit">Load Product</button>
  <a class="btn" style="background:#1b3a55" href="https://mesonet.agron.iastate.edu/vtec/"
     target="_blank" rel="noopener">Open the IEM VTEC browser</a>
</form>"""


def vtec(year=None, phenomena="", significance="", eventid="", ts=""):
    try:
        all_events = feeds.vtec_events()
    except Exception as exc:
        all_events = []
        err = str(exc)
    else:
        err = ""
    year = int(year) if year else (all_events[0]["year"] if all_events else 2026)
    phenomena = (phenomena or "").upper()
    significance = (significance or "").upper()
    eventid = (eventid or "").strip()

    # one event: full page with its text, radar history and the map
    if phenomena and significance and eventid:
        ev = feeds.vtec_event(phenomena, significance, eventid, year)
        if ev:
            pid = ev.get("last_product_id") or ev.get("product_id") or ""
            try:
                text = feeds.product_text(pid) if pid else ""
            except Exception as exc:
                text = ""
                err = str(exc)
            map_ts = ev.get("issue") or ""
            body = f"""
<h1>2026 [KLOT] CHICAGO &mdash; {P.esc(ev['name'])} Number {ev['eventid']}</h1>
<p class="sub">VTEC <span class="mono">{P.esc(ev['phenomena'])}.{P.esc(ev['significance'])}.{ev['eventid']:04d}</span>
&middot; issued {P.z_ts(ev.get('issue'))} &middot; expires {P.z_ts(ev.get('expire'))}
&middot; UGC {P.esc(ev.get('ugc')) or '-'}</p>
{_browser_form(year, phenomena, significance, eventid)}
<div class="grid g2" style="margin-top:14px">
  {_products_panel(ev, text)}
  <section class="panel"><h2>Event Info</h2><div class="body">
    <dl class="kv">
      <dt>Product</dt><dd>{P.esc(ev['name'])}</dd>
      <dt>Phenomena</dt><dd>{P.esc(ev['phenomena'])}</dd>
      <dt>Significance</dt><dd>{P.esc(ev['significance'])}</dd>
      <dt>Event number</dt><dd>{ev['eventid']:04d}</dd>
      <dt>Issued</dt><dd>{P.z_ts(ev.get('issue'))}</dd>
      <dt>Expires</dt><dd>{P.z_ts(ev.get('expire'))}</dd>
      <dt>Last product</dt><dd>{P.esc(pid)}</dd>
      <dt>UGC</dt><dd>{P.esc(ev.get('ugc')) or '-'}</dd>
    </dl>
    <p style="margin-top:12px">
      <a class="btn" href="{P.esc(ev.get('url'))}" target="_blank" rel="noopener">
        IEM event page (radar + warning history)</a>
      <a class="btn" href="product.html?id={P.esc(pid)}" style="background:#1b3a55">
        Full product text</a></p>
  </div></section>
</div>
<div style="margin-top:14px">{_map_for(map_ts)}</div>
<p style="margin-top:14px"><a class="btn" href="vtec.html?year={year}" style="background:#1b3a55">
&larr; All {year} events</a></p>"""
            return P.page(f"{ev['name']} {ev['eventid']}", body, "vtec.html")

    # filtered list + map
    events = all_events
    if year:
        events = [e for e in events if e["year"] == year]
    if phenomena:
        events = [e for e in events if e["phenomena"] == phenomena]
    if significance:
        events = [e for e in events if e["significance"] == significance]

    try:
        sbw = feeds.sbw_geojson(ts)
    except Exception:
        sbw = []
    try:
        watches = feeds.watches_geojson()
    except Exception:
        watches = []
    filt = " ".join(x for x in (phenomena, significance) if x) or "all products"
    note = ""
    if not sbw:
        note = ('<div class="note" style="margin:0 12px 12px">No LOT storm based '
                'warning is in effect right now. The map shows the county warning '
                'area, the radars and the two transmitters; use the time box to see '
                'the polygons that were in effect at a past moment.</div>')

    body = f"""
<h1>VTEC Browser &mdash; KLOT / LOT</h1>
<p class="sub">Every VTEC event the Chicago/Romeoville office has issued, from the
IEM VTEC service, with the map of what is in effect, the product text, and the
NWS Watches, Warnings and Advisories summary.</p>
{_browser_form(year, phenomena, significance, eventid)}
{_time_form(year, ts)}
{'<div class="note">'+P.esc(err)+'</div>' if err else ''}
<div class="grid" style="margin-top:14px">
  <section class="panel"><h2>{year} &middot; {P.esc(filt)} &middot; {len(events)} event(s)</h2>
    <table><thead><tr><th>Issued</th><th>Product</th><th>UGC</th><th>Expires</th>
    <th>Event / Text</th></tr></thead>
    <tbody>{_event_table(events)}</tbody></table>
  </section>
</div>
<div style="margin-top:14px">{note}
{klotmap.map_page(sbw, watches, "LOT Map &middot; warnings in effect")}</div>
<div class="grid g2" style="margin-top:14px">
  <section class="panel"><h2>Watches, Warnings &amp; Advisories (WWA)</h2><div class="body">
    <p class="sub">The forecast.weather.gov WWA summary for the LOT county warning
    area - the same text the public site shows.</p>
    <p><a class="btn" href="nws_alerts.html">NWS Alerts &amp; Tests page</a>
    <a class="btn" style="background:#1b3a55"
      href="https://forecast.weather.gov/wwamap/wwatxtget.php?cwa=LOT&wwa=all"
      target="_blank" rel="noopener">WWA text on weather.gov</a></p>
  </div></section>
  <section class="panel"><h2>IEMBot</h2><div class="body">
    <p class="sub">The IEMBot monitor lists each product as the office issues it,
    with the event number and a link back here.</p>
    <p><a class="btn" href="iembot.html">IEMBot Monitor</a>
    <a class="btn" style="background:#1b3a55" href="https://www.weather.gov/lot/"
      target="_blank" rel="noopener">weather.gov/lot</a></p>
  </div></section>
</div>"""
    return P.page("VTEC Browser", body, "vtec.html", refresh=180)
