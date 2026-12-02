"""
Page builders for the KLOT WEB_SERVER.

Each function returns a full HTML document (str) for one page:

    index()          Home / dashboard
    iembot(room)     IEMBot Monitor  (weather.im/iembot)
    iem_alerts()     IEM Alerts and Tests for KLOT/LOT (VTEC browser + text)
    nws_alerts(pil)  NWS Alerts and Tests (forecast.weather.gov/wwamap)
    vtec(...)        VTEC event detail for one event
    status()         Feed health
"""

import datetime as dt
import html as H

import feeds
import pages as P


# ── helpers ──────────────────────────────────────────────────────────────
def _local(stamp):
    """IEM/UTC timestamp -> 02 Dec 2026 3:09 PM CST"""
    if not stamp:
        return "-"
    try:
        t = dt.datetime.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S").replace(
            tzinfo=dt.timezone.utc)
    except ValueError:
        return P.esc(stamp)
    c = t.astimezone(dt.timezone(dt.timedelta(hours=-6)))
    hour = c.hour % 12 or 12
    return (f"{c:%d %b %Y} {hour}:{c:%M} {'AM' if c.hour < 12 else 'PM'} "
            + ("CDT" if _is_dst(c) else "CST"))


def _is_dst(when):
    # US DST: second Sunday in March .. first Sunday in November
    y = when.year
    mar = dt.datetime(y, 3, 8)
    start = mar + dt.timedelta(days=(6 - mar.weekday()) % 7)
    nov = dt.datetime(y, 11, 1)
    end = nov + dt.timedelta(days=(6 - nov.weekday()) % 7)
    return start.date() <= when.date() < end.date()


def _event_link(ev):
    q = (f"vtec.html?phenomena={ev['phenomena']}&significance={ev['significance']}"
         f"&eventid={ev['eventid']:04d}&year={ev['year']}")
    return f'<a href="{q}">LOT {ev["name"]} #{ev["eventid"]}</a>'


def _event_rows(events, limit=80):
    if not events:
        return ('<tr><td colspan="5" class="empty">No VTEC events returned '
                'for this filter.</td></tr>')
    out = []
    for ev in events[:limit]:
        pid = ev.get("last_product_id") or ev.get("product_id") or ""
        link = (f'<a href="product.html?id={pid}">{P.esc(pid[-6:] or "text")}</a>'
                if pid else "-")
        out.append(
            "<tr>"
            f"<td class='mono'>{P.z_ts(ev.get('issue'))}</td>"
            f"<td>{P.pill_for(ev['name'])}</td>"
            f"<td class='mono'>{P.esc(ev.get('ugc')) or '-'}</td>"
            f"<td class='mono'>{P.z_ts(ev.get('expire'))}</td>"
            f"<td>{_event_link(ev)} &nbsp; {link}</td>"
            "</tr>")
    return "".join(out)


# ── home ─────────────────────────────────────────────────────────────────
def index():
    try:
        bot = feeds.iembot_room("LOT")
        bot_ok = True
    except Exception:
        bot, bot_ok = [], False
    try:
        events = feeds.vtec_events()
        vtec_ok = True
    except Exception:
        events, vtec_ok = [], False
    try:
        wwa = feeds.wwa_for_lot()
        wwa_ok = True
    except Exception:
        wwa, wwa_ok = [], False
    try:
        afd = feeds.nws_product("AFD")
        afd_ok = True
    except Exception:
        afd, afd_ok = "", False

    cards = [
        ("IEMBot Monitor", "weather.im/iembot", "iembot.html", bot_ok,
         f"{len(bot)} message(s) in the LOT room"),
        ("IEM Alerts &amp; Tests", "mesonet.agron.iastate.edu/vtec", "iem_alerts.html",
         vtec_ok, f"{len(events)} VTEC events for KLOT (current year)"),
        ("NWS Alerts &amp; Tests", "forecast.weather.gov/wwamap", "nws_alerts.html",
         wwa_ok, f"{len(wwa)} LOT product(s) in the WWA summary"),
        ("Latest AFD", "forecast.weather.gov/product.php", "nws_alerts.html?pil=AFD",
         afd_ok, (afd.splitlines()[0] if afd else "no text")),
    ]
    card_html = ""
    for title, src, href, ok, detail in cards:
        state = ('<span class="pill ok">live</span>' if ok
                 else '<span class="pill bad">unavailable</span>')
        card_html += (
            f'<section class="panel"><h2>{title}</h2><div class="body">'
            f'<div style="display:flex;justify-content:space-between;gap:10px">'
            f'<span class="mono">{P.esc(src)}</span>{state}</div>'
            f'<p class="sub" style="margin:8px 0">{detail}</p>'
            f'<a class="btn" href="{href}" style="display:inline-block;padding:6px 12px;'
            f'background:#2f7fbf;border-radius:3px;color:#fff">Open</a>'
            '</div></section>')

    # recent activity feed
    rows = []
    for ev in events[:12]:
        rows.append(f"<tr><td class='mono'>{P.z_ts(ev.get('issue'))}</td>"
                    f"<td>{P.pill_for(ev['name'])}</td>"
                    f"<td>{_event_link(ev)}</td></tr>")
    for m in bot[:6]:
        rows.append(f"<tr><td class='mono'>{P.esc(m.get('ts'))}</td>"
                    f"<td>{P.pill_for('IEMBot')}</td>"
                    f"<td>{P.esc(m.get('text'))[:160]}</td></tr>")
    activity = ("".join(rows) or
                '<tr><td colspan="3" class="empty">No recent messages.</td></tr>')

    body = f"""
<h1>KLOT LOTIEM WEB SERVER</h1>
<p class="sub">Live NWS text and alert feeds for WFO LOT - Chicago/Romeoville IL
and Northwest Indiana, as used by the KLOT LOTIEM TEXT WORKSTATION.</p>
<div class="grid g2">{card_html}</div>
<div class="grid" style="margin-top:14px">
  <section class="panel"><h2>Recent Activity &middot; VTEC and IEMBot</h2>
    <table><thead><tr><th>Issued</th><th>Product</th><th>Detail</th></tr></thead>
    <tbody>{activity}</tbody></table>
  </section>
</div>
<div class="note" style="margin-top:14px">
  Every page here is generated from the live services and cached for a few
  minutes, so it can be opened on a phone or a second monitor while the
  workstation runs. Feeds: IEMBot JSON, IEM VTEC JSON, IEM NWS text API,
  forecast.weather.gov WWA summary and product pages.
</div>"""
    return P.page("Home", body, "index.html", refresh=120)


# ── IEMBot monitor ───────────────────────────────────────────────────────
def iembot(room="LOT", q=""):
    room = (room or "LOT").upper()
    if room not in feeds.IEMBOT_ROOMS:
        room = "LOT"
    try:
        msgs = feeds.iembot_room(room)
        err = ""
    except Exception as exc:
        msgs, err = [], str(exc)
    if q:
        ql = q.lower()
        msgs = [m for m in msgs if ql in (m.get("text") or "").lower()]

    opts = "".join(
        f'<option value="{r}"{" selected" if r == room else ""}>{r}</option>'
        for r in feeds.IEMBOT_ROOMS)
    filters = (
        '<form class="filters" method="get" action="iembot.html">'
        f'<label>Room <select name="room" onchange="this.form.submit()">{opts}</select></label>'
        f'<input name="q" value="{P.esc(q)}" placeholder="filter messages..." size="30">'
        '<button type="submit">Filter</button>'
        f'<span class="sub" style="margin:0 0 0 auto">{len(msgs)} message(s)</span>'
        '</form>')

    rows = []
    for m in msgs[:300]:
        rows.append(
            "<tr>"
            f"<td class='mono' nowrap>{P.esc((m.get('ts') or '')[:16].replace('T', ' '))}Z</td>"
            f"<td class='mono'>{P.esc(m.get('author'))}</td>"
            f"<td>{m.get('log') or P.esc(m.get('text'))}</td>"
            "</tr>")
    if not rows:
        note = P.esc(err) if err else (
            "No messages are in this room right now. The LOT room is quiet when no "
            "products are being issued; the page refreshes every minute.")
        rows.append(f'<tr><td colspan="3" class="empty">{note}</td></tr>')

    body = f"""
<h1>IEMBot Monitor</h1>
<p class="sub">Messages produced by IEMBot for each NWS office, live from
weather.im/iembot-json. Author <span class="mono">iembot</span> rows are the
automated product announcements; anything else is a person.</p>
{filters}
<section class="panel"><h2>Room: {P.esc(room)}</h2>
<table><thead><tr><th>Timestamp (Z)</th><th>Author</th><th>Message</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table></section>
<div class="note" style="margin-top:12px">
  The monitor is a window on the JSON service described on
  <a href="https://weather.im/iembot/" target="_blank" rel="noopener">weather.im/iembot</a>.
  Messages arrive in bursts when the office issues a product; the page reloads
  every 60 seconds so the newest item is always at the top.
</div>"""
    return P.page("IEMBot Monitor", body, "iembot.html", refresh=60)


# ── IEM alerts and tests ─────────────────────────────────────────────────
def iem_alerts(year=None, product=""):
    try:
        events = feeds.vtec_events(year)
        err = ""
    except Exception as exc:
        events, err = [], str(exc)
    if product:
        events = [e for e in events
                  if e["name"].lower().startswith(product.lower())
                  or product.upper() in (e["phenomena"] + e["significance"])]
    years = sorted({e["year"] for e in feeds.vtec_events()} | {2026}, reverse=True)
    yopts = "".join(f'<option value="{y}"{" selected" if y == year else ""}>{y}</option>'
                    for y in years)
    products = sorted({e["name"] for e in feeds.vtec_events()})
    popts = '<option value="">all products</option>' + "".join(
        f'<option value="{p}"{" selected" if p == product else ""}>{p}</option>'
        for p in products)

    filters = (
        '<form class="filters" method="get" action="iem_alerts.html">'
        f'<label>Year <select name="year" onchange="this.form.submit()">{yopts}</select></label>'
        f'<label>Product <select name="product" onchange="this.form.submit()">{popts}</select></label>'
        f'<span class="sub" style="margin:0 0 0 auto">{len(events)} event(s)</span>'
        '</form>')

    # test products are the ones the office uses to exercise the system
    tests = [e for e in events
             if e["phenomena"] in ("RWT", "RMT", "DMO") or
             "test" in (e["name"] or "").lower()]
    test_rows = "".join(
        f"<tr><td class='mono'>{P.z_ts(e.get('issue'))}</td>"
        f"<td>{P.pill_for(e['name'])}</td><td>{_event_link(e)}</td></tr>"
        for e in tests[:10]) or ('<tr><td colspan="3" class="empty">No required weekly '
                                 'or monthly tests in this window.</td></tr>')

    body = f"""
<h1>IEM Alerts &amp; Tests &mdash; KLOT / LOT</h1>
<p class="sub">VTEC events issued by the Chicago/Romeoville office, from the IEM
VTEC service, with the raw product text one click away. The table below lists
tests (RWT/RMT/DMO) separately.</p>
{filters}
{'<div class="note">'+P.esc(err)+'</div>' if err else ''}
<div class="grid">
  <section class="panel"><h2>VTEC Events</h2>
    <table><thead><tr><th>Issued</th><th>Product</th><th>UGC</th>
    <th>Expires</th><th>Event / Text</th></tr></thead>
    <tbody>{_event_rows(events)}</tbody></table>
  </section>
</div>
<div class="grid g2" style="margin-top:14px">
  <section class="panel"><h2>Tests (RWT / RMT / DMO)</h2>
    <table><thead><tr><th>Issued</th><th>Product</th><th>Event</th></tr></thead>
    <tbody>{test_rows}</tbody></table></section>
  <section class="panel"><h2>How to read this page</h2><div class="body">
    <p class="sub">A VTEC event is one hazard with an event number, for example
    <span class="mono">/O.NEW.KLOT.SV.W.0069/</span> - a Severe Thunderstorm
    Warning issued by KLOT. The UGC column lists the counties and zones in the
    product; INZ001 and INZ002 are Lake and Porter Counties in Indiana, served by
    WXJ75 and KBB58.</p>
    <p class="sub">The IEM event page for any row shows the radar at issue time
    and the storm based warning history, which is how a warning's path is
    verified after the fact.</p>
    <p><a class="btn" href="https://mesonet.agron.iastate.edu/vtec/"
       target="_blank" rel="noopener">Open the IEM VTEC browser</a></p>
  </div></section>
</div>"""
    return P.page("IEM Alerts and Tests", body, "iem_alerts.html", refresh=300)


# ── NWS alerts and tests ─────────────────────────────────────────────────
def nws_alerts(pil="AFD", version=1):
    pil = (pil or "AFD").upper()
    known = dict(feeds.PRODUCTS)
    if pil not in known:
        pil = "AFD"
    try:
        text = feeds.nws_product(pil, version)
        err = ""
    except Exception as exc:
        text, err = "", str(exc)
    try:
        versions = feeds.nws_product_versions(pil)
    except Exception:
        versions = 1
    try:
        wwa = feeds.wwa_for_lot()
        wwa_err = ""
    except Exception as exc:
        wwa, wwa_err = [], str(exc)

    popts = "".join(
        f'<option value="{p}"{" selected" if p == pil else ""}>{p} - {H.escape(n)}</option>'
        for p, n in feeds.PRODUCTS)
    vopts = "".join(
        f'<option value="{v}"{" selected" if v == version else ""}>version {v}</option>'
        for v in range(1, min(versions, 60) + 1))
    filters = (
        '<form class="filters" method="get" action="nws_alerts.html">'
        f'<label>Product <select name="pil" onchange="this.form.submit()">{popts}</select></label>'
        f'<label>Version <select name="version" onchange="this.form.submit()">{vopts}</select></label>'
        '<button type="submit" class="ghost">Load</button>'
        '<a class="btn" href="https://forecast.weather.gov/product.php?site=LOT&issuedby=LOT'
        f'&product={pil}&format=TXT&version={version}" target="_blank" rel="noopener" '
        'style="margin-left:auto;padding:7px 12px;background:#1b3a55;border-radius:3px;color:#fff">'
        'Open on weather.gov</a>'
        '</form>')

    wwa_rows = "".join(
        f'<tr><td>{P.esc(b["title"])}</td><td class="mono">{P.esc(b["office"])}</td>'
        f'<td>{len(b["text"].splitlines())} lines</td></tr>'
        for b in wwa) or ('<tr><td colspan="3" class="empty">The WWA summary has no '
                          'products from the Chicago/Romeoville office right now '
                          '(that is normal in quiet weather).</td></tr>')

    body = f"""
<h1>NWS Alerts &amp; Tests &mdash; weather.gov / LOT</h1>
<p class="sub">Products straight from the National Weather Service product
server for the Chicago/Romeoville office, plus the Watches, Warnings and
Advisories summary used by forecast.weather.gov/wwamap.</p>
{filters}
{'<div class="note">'+P.esc(err)+'</div>' if err else ''}
{P.product_panel(f"{pil} - {known.get(pil, pil)}",
                 text, f"KLOT / LOT - version {version} of {versions}")}
<div class="grid" style="margin-top:14px">
  <section class="panel"><h2>Watches, Warnings &amp; Advisories &middot; LOT office</h2>
    {'<div class="note">'+P.esc(wwa_err)+'</div>' if wwa_err else ''}
    <table><thead><tr><th>Product</th><th>Office</th><th>Size</th></tr></thead>
    <tbody>{wwa_rows}</tbody></table></section>
</div>
<div class="grid g2" style="margin-top:14px">
  <section class="panel"><h2>WWA Map</h2><div class="body">
    <p class="sub">The national watches, warnings and advisories map for the LOT
    county warning area, drawn by the NWS.</p>
    <p><a class="btn" href="https://forecast.weather.gov/wwamap/wwamap/wwatxtget.php?cwa=LOT&wwa=all"
      target="_blank" rel="noopener">WWA text summary</a>
      <a class="btn" href="https://www.weather.gov/lot/" target="_blank" rel="noopener"
      style="background:#1b3a55">weather.gov/lot</a></p>
  </div></section>
  <section class="panel"><h2>Tests</h2><div class="body">
    <p class="sub">Required Weekly Test and Required Monthly Test products are
    filed under the VTEC phenomena RWT and RMT. Open the IEM Alerts page to list
    them with their event numbers and text.</p>
    <p><a class="btn" href="iem_alerts.html?product=RWT">List RWT products</a>
    <a class="btn" href="iem_alerts.html?product=RMT" style="background:#1b3a55">List RMT products</a></p>
  </div></section>
</div>"""
    return P.page("NWS Alerts and Tests", body, "nws_alerts.html", refresh=300)


# ── VTEC event detail ────────────────────────────────────────────────────
def vtec(phenomena="SV", significance="W", eventid=69, year=None):
    try:
        ev = feeds.vtec_event(phenomena, significance, eventid, year)
        err = ""
    except Exception as exc:
        ev, err = None, str(exc)
    if not ev:
        why = P.esc(err) or "No event with that number in the current window."
        body = ('<h1>VTEC event not found</h1>'
                f'<p class="sub">{why}</p>'
                '<p><a class="btn" href="iem_alerts.html">Back to IEM Alerts</a></p>')
        return P.page("VTEC", body, "iem_alerts.html")
    pid = ev.get("last_product_id") or ev.get("product_id") or ""
    try:
        text = feeds.product_text(pid) if pid else ""
    except Exception as exc:
        text = f"(product text unavailable: {exc})"
    body = f"""
<h1>2026 [KLOT] CHICAGO &mdash; {P.esc(ev['name'])} Number {ev['eventid']}</h1>
<p class="sub">VTEC <span class="mono">{P.esc(ev['phenomena'])}.{P.esc(ev['significance'])}.{ev['eventid']:04d}</span>
&middot; issued {P.z_ts(ev.get('issue'))} &middot; expires {P.z_ts(ev.get('expire'))}
&middot; UGC {P.esc(ev.get('ugc')) or '-'}</p>
<div class="grid g2">
  {P.product_panel('Product Text', text, pid)}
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
        IEM event page (radar + warning history)</a></p>
  </div></section>
</div>
<p style="margin-top:14px"><a class="btn" href="iem_alerts.html" style="background:#1b3a55">
&larr; All VTEC events</a></p>"""
    return P.page(f"{ev['name']} {ev['eventid']}", body, "iem_alerts.html")


# ── raw product ──────────────────────────────────────────────────────────
def product(pid):
    try:
        text = feeds.product_text(pid)
        err = ""
    except Exception as exc:
        text, err = "", str(exc)
    head = text.splitlines()[0] if text else pid
    body = f"""
<h1>{P.esc(head)}</h1>
<p class="sub">Raw NWS text product <span class="mono">{P.esc(pid)}</span> from the
IEM NWS text API.</p>
{'<div class="note">'+P.esc(err)+'</div>' if err else ''}
{P.product_panel("Product Text", text)}"""
    return P.page(head, body, "iem_alerts.html")


# ── feed health ──────────────────────────────────────────────────────────
def status():
    rows = feeds.feed_status()
    out = []
    for r in rows:
        state = ('<span class="pill ok">ok</span>' if r["ok"]
                 else '<span class="pill bad">failed</span>')
        out.append(f'<tr><td>{state}</td><td>{P.esc(r["name"])}</td>'
                   f'<td class="mono">{P.esc(r["detail"])}</td>'
                   f'<td class="mono">{r["ms"]} ms</td>'
                   f'<td class="mono" style="word-break:break-all">'
                   f'<a href="{P.esc(r["url"])}" target="_blank" rel="noopener">'
                   f'{P.esc(r["url"])}</a></td></tr>')
    body = f"""
<h1>Feed Status</h1>
<p class="sub">Every upstream service this server uses, probed now.</p>
<section class="panel"><h2>Upstream feeds</h2>
<table><thead><tr><th>State</th><th>Feed</th><th>Result</th><th>Time</th>
<th>URL</th></tr></thead><tbody>{''.join(out)}</tbody></table></section>"""
    return P.page("Feed Status", body, "status.html", refresh=60)
