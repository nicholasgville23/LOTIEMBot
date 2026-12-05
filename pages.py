"""Shared page shell and helpers for the KLOT WEB_SERVER pages."""

import html as _html
import datetime as _dt

NAV = [
    ("desk.html", "Web Desk"),
    ("index.html", "Home"),
    ("vtec.html", "VTEC Browser"),
    ("iembot.html", "IEMBot Monitor"),
    ("iem_alerts.html", "IEM Alerts &amp; Tests"),
    ("nws_alerts.html", "NWS Alerts &amp; Tests"),
    ("status.html", "Feed Status"),
]

CSS = """
:root{
  --navy:#0a1a2b; --panel:#0f2437; --panel2:#13293d; --line:#1d3a52;
  --text:#d7e6f2; --muted:#8aa6bd; --accent:#2f7fbf; --green:#1f9d55;
  --red:#c0392b; --orange:#e08e0b; --yellow:#f2c14e; --mono:"Consolas","DejaVu Sans Mono",monospace;
}
*{box-sizing:border-box}
body{margin:0;background:var(--navy);color:var(--text);
  font-family:"Segoe UI",Roboto,Helvetica,Arial,sans-serif;font-size:14px}
a{color:#6cb6ff;text-decoration:none}
a:hover{text-decoration:underline}
header{background:linear-gradient(180deg,#12324e,#0b2036);border-bottom:2px solid #2a5b86;
  padding:10px 16px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
header .brand{font-weight:700;font-size:18px;letter-spacing:.5px}
header .brand small{display:block;font-weight:400;font-size:11px;color:var(--muted);
  letter-spacing:1.2px;text-transform:uppercase}
header .clock{margin-left:auto;font-family:var(--mono);font-size:13px;color:var(--yellow);
  text-align:right;line-height:1.35}
nav{background:#0d2135;border-bottom:1px solid var(--line);padding:0 12px;display:flex;
  flex-wrap:wrap;gap:2px}
nav a{color:var(--text);padding:9px 14px;font-size:13px;border-bottom:3px solid transparent}
nav a:hover{background:#14324c;text-decoration:none}
nav a.on{border-bottom-color:var(--accent);background:#14324c;color:#fff}
main{padding:16px;max-width:1400px;margin:0 auto}
h1{font-size:20px;margin:0 0 4px}
h2{font-size:15px;margin:0;padding:8px 12px;background:var(--panel2);
  border-bottom:1px solid var(--line);color:#cfe3f5;letter-spacing:.4px}
.sub{color:var(--muted);font-size:12px;margin:0 0 14px}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(auto-fit,minmax(420px,1fr))}
.g3{grid-template-columns:repeat(auto-fit,minmax(280px,1fr))}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:4px;overflow:hidden}
.panel .body{padding:10px 12px}
table{width:100%;border-collapse:collapse;font-size:13px}
th{background:#16304a;color:#a9c6de;text-align:left;padding:7px 9px;font-weight:600;
  font-size:12px;text-transform:uppercase;letter-spacing:.5px;border-bottom:1px solid var(--line)}
td{padding:7px 9px;border-bottom:1px solid #16304a;vertical-align:top}
tr:hover td{background:#13293d}
.mono{font-family:var(--mono);font-size:12.5px}
pre.product{background:#f7f9fb;color:#10263a;font-family:var(--mono);font-size:12.5px;
  line-height:1.45;padding:14px 16px;margin:0;white-space:pre-wrap;word-wrap:break-word;
  max-height:70vh;overflow:auto;border-radius:3px}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:11px;
  font-weight:600;letter-spacing:.3px;text-transform:uppercase}
.pill.tor{background:#8e1b1b;color:#fff}
.pill.svr{background:#c9a227;color:#1a1a1a}
.pill.ffw{background:#1f6b3a;color:#fff}
.pill.adv{background:#2f5f8f;color:#fff}
.pill.watch{background:#7d4b9c;color:#fff}
.pill.test{background:#3d4b58;color:#dbe8f3}
.pill.ok{background:var(--green);color:#fff}
.pill.bad{background:var(--red);color:#fff}
.pill.idle{background:#3d4b58;color:#dbe8f3}
button,.btn{background:var(--accent);color:#fff;border:0;border-radius:3px;padding:7px 12px;
  font-size:13px;cursor:pointer;font-family:inherit}
button:hover{filter:brightness(1.15)}
button.ghost{background:#1b3a55}
input,select{background:#0a1c2c;color:var(--text);border:1px solid var(--line);
  border-radius:3px;padding:6px 8px;font-family:inherit;font-size:13px}
input[type=checkbox]{width:auto}
form.filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:10px 12px;
  background:var(--panel2);border-bottom:1px solid var(--line)}
.note{background:#12293c;border-left:4px solid var(--orange);padding:10px 12px;
  font-size:12.5px;color:#cfe0ee;border-radius:3px}
.empty{padding:18px;color:var(--muted);font-style:italic}
footer{border-top:1px solid var(--line);margin-top:20px;padding:12px 16px;color:var(--muted);
  font-size:11.5px;display:flex;flex-wrap:wrap;gap:14px}
.kv{display:grid;grid-template-columns:150px 1fr;gap:4px 12px;font-size:13px}
.kv dt{color:var(--muted)}
.kv dd{margin:0;font-family:var(--mono);font-size:12.5px}
"""


def esc(value):
    return _html.escape("" if value is None else str(value))


def page(title, body, active="", refresh=None):
    """Wrap page content in the shared shell."""
    nav = "".join(
        '<a href="%s"%s>%s</a>' % (href, ' class="on"' if href == active else "", label)
        for href, label in NAV)
    meta = ""
    if refresh:
        meta = f'<meta http-equiv="refresh" content="{refresh}">'
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{meta}
<title>{esc(title)} - KLOT WEB_SERVER</title>
<style>{CSS}</style>
</head><body>
<header>
  <div class="brand">KLOT LOTIEM / LOTWPS
    <small>WFO LOT Chicago/Romeoville &middot; NOAA Weather Radio WXJ75 &amp; KBB58</small></div>
  <div class="clock"><span id="utc">--:--:-- UTC</span><br>
    <span id="cst">--:-- CST</span></div>
</header>
<nav>{nav}</nav>
<main>
{body}
</main>
<footer>
  <span>KLOT LOTIEM TEXT WORKSTATION &middot; WEB_SERVER</span>
  <span>IEMBot &amp; VTEC: Iowa Environmental Mesonet (mesonet.agron.iastate.edu)</span>
  <span>Products &amp; WWA: National Weather Service (weather.gov / forecast.weather.gov)</span>
  <span>Data is provided without warranty; not an official NWS product.</span>
</footer>
<script>
function tick(){{
  const now = new Date();
  const p = n => String(n).padStart(2,'0');
  document.getElementById('utc').textContent =
    now.getUTCFullYear()+'-'+p(now.getUTCMonth()+1)+'-'+p(now.getUTCDate())+' '+
    p(now.getUTCHours())+':'+p(now.getUTCMinutes())+':'+p(now.getUTCSeconds())+' UTC';
  const c = new Date(now.toLocaleString('en-US',{{timeZone:'America/Chicago'}}));
  document.getElementById('cst').textContent =
    p(c.getMonth()+1)+'/'+p(c.getDate())+' '+p(c.getHours())+':'+p(c.getMinutes())+
    (now.toLocaleString('en-US',{{timeZone:'America/Chicago',timeZoneName:'short'}})
      .includes('CDT') ? ' CDT' : ' CST');
}}
tick(); setInterval(tick,1000);
</script>
</body></html>"""


def z_ts(value):
    """2026-12-02T22:09:00Z -> 02 Dec 2026 22:09Z"""
    if not value:
        return "-"
    try:
        dt = _dt.datetime.strptime(value[:19], "%Y-%m-%dT%H:%M:%S")
    except ValueError:
        return esc(value)
    return dt.strftime("%d %b %Y %H:%MZ")


def pill_for(name):
    n = (name or "").lower()
    if "tornado" in n:
        cls = "tor"
    elif "severe thunderstorm" in n:
        cls = "svr"
    elif "flash flood" in n:
        cls = "ffw"
    elif "watch" in n:
        cls = "watch"
    elif "warning" in n:
        cls = "tor"
    elif "advisory" in n:
        cls = "adv"
    elif "test" in n:
        cls = "test"
    else:
        cls = "idle"
    return f'<span class="pill {cls}">{esc(name or "-")}</span>'


def product_panel(title, text, subtitle=""):
    sub = f'<div class="sub" style="padding:8px 12px 0">{esc(subtitle)}</div>' if subtitle else ""
    if not text:
        return (f'<section class="panel"><h2>{esc(title)}</h2>{sub}'
                '<div class="empty">No text available from this product right now.</div>'
                '</section>')
    return (f'<section class="panel"><h2>{esc(title)}</h2>{sub}'
            f'<pre class="product">{esc(text)}</pre></section>')
