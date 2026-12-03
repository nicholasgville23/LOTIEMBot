"""
The LOT map: an interactive SVG/JS map of the Chicago/Romeoville county warning
area showing storm based warning polygons, watches, county outlines, radars,
interstates, Lake Michigan and the NOAA Weather Radio transmitters.

The map is rendered client side from JSON embedded in the page, so it works
from the file system as well as from the web server. Pan by dragging, zoom
with the wheel or the buttons.
"""

import json

import basemap
import pages as P

COLORS = {
    "Tornado Warning": "#ff2f2f",
    "Severe Thunderstorm Warning": "#ffd400",
    "Flash Flood Warning": "#00c46a",
    "Flood Warning": "#2ecc71",
    "Flood Advisory": "#7fd3a6",
    "Special Marine Warning": "#ff8c00",
    "Severe Thunderstorm Watch": "#ff9bd2",
    "Tornado Watch": "#ff6fbf",
    "Watch": "#ff9bd2",
    "Advisory": "#6fb7ff",
}


def color_for(name):
    for key, col in COLORS.items():
        if key.lower() in (name or "").lower():
            return col
    if "warning" in (name or "").lower():
        return "#ff5a5a"
    if "watch" in (name or "").lower():
        return "#ff9bd2"
    return "#6fb7ff"


def _rings(geometry):
    """Flatten a GeoJSON Polygon/MultiPolygon into a list of rings."""
    if not geometry:
        return []
    t = geometry.get("type")
    if t == "Polygon":
        return [geometry["coordinates"][0]]
    if t == "MultiPolygon":
        return [poly[0] for poly in geometry["coordinates"]]
    return []


def polygons(features, kind="sbw"):
    out = []
    for f in features:
        props = f.get("properties") or {}
        name = props.get("ps") or props.get("name") or props.get("phenomena") or "Warning"
        rings = _rings(f.get("geometry"))
        if not rings:
            continue
        out.append({
            "name": name,
            "phenomena": props.get("phenomena") or "",
            "significance": props.get("significance") or "",
            "eventid": props.get("eventid"),
            "wfo": props.get("wfo") or "LOT",
            "status": props.get("status") or "",
            "issue": props.get("issue") or "",
            "expire": props.get("expire") or "",
            "href": props.get("href") or "",
            "wind": props.get("windtag"),
            "hail": props.get("hailtag"),
            "tornado": props.get("tornadotag"),
            "damage": props.get("damagetag"),
            "color": color_for(name),
            "rings": rings,
        })
    return out


def _region_bounds():
    lats, lons = [], []
    for c in basemap.counties():
        for ring in c["rings"]:
            for lon, lat in ring:
                lats.append(lat)
                lons.append(lon)
    if not lats:
        return 40.6, 42.7, -89.6, -86.4
    return min(lats) - 0.12, max(lats) + 0.12, min(lons) - 0.12, max(lons) + 0.12


def map_payload(sbw=None, watches=None):
    south, north, west, east = _region_bounds()
    return {
        "bounds": {"south": south, "north": north, "west": west, "east": east},
        "counties": basemap.counties(),
        "highways": [{"name": n, "pts": pts} for n, pts in basemap.HIGHWAYS],
        "lake": basemap.LAKE_MICHIGAN,
        "cities": [{"name": n, "lat": la, "lon": lo, "big": bool(big)}
                   for n, la, lo, big in basemap.CITIES],
        "radars": [{"id": i, "name": n, "lat": la, "lon": lo}
                   for i, n, la, lo in basemap.RADARS],
        "transmitters": [
            {"id": "WXJ75", "name": "WXJ75 Valparaiso", "lat": 41.4731,
             "lon": -87.0611, "freq": "162.400"},
            {"id": "KBB58", "name": "KBB58 Gary", "lat": 41.5934,
             "lon": -87.3464, "freq": "162.425"},
        ],
        "sbw": polygons(sbw or []),
        "watches": polygons(watches or []),
    }


JS = r"""
(function(){
const M = window.KLOT_MAP;
const svg = document.getElementById('lotmap');
const NS = 'http://www.w3.org/2000/svg';
const W = 900, H = 700;
const b = M.bounds;
const pad = 18;
function proj(lon, lat){
  // equirectangular, corrected for latitude so the map is not stretched
  const x = (lon - b.west) / (b.east - b.west);
  const y = (b.north - lat) / (b.north - b.south);
  return [pad + x * (W - 2*pad), pad + y * (H - 2*pad)];
}
function el(name, attrs){
  const e = document.createElementNS(NS, name);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  return e;
}
function path(rings){
  return rings.map(r => r.map((pt,i) => {
    const [x,y] = proj(pt[0], pt[1]);
    return (i?'L':'M') + x.toFixed(1) + ' ' + y.toFixed(1);
  }).join(' ') + ' Z').join(' ');
}
let view = {x:0, y:0, k:1};
const gRoot = el('g', {id:'viewport'});
svg.appendChild(gRoot);
const gCounties = el('g'); gRoot.appendChild(gCounties);
const gHighways = el('g'); gRoot.appendChild(gHighways);
const gWatches = el('g'); gRoot.appendChild(gWatches);
const gSBW = el('g'); gRoot.appendChild(gSBW);
const gCities = el('g'); gRoot.appendChild(gCities);
const gRadars = el('g'); gRoot.appendChild(gRadars);
const gXmit = el('g'); gRoot.appendChild(gXmit);

// land + lake
svg.insertBefore(el('rect', {x:0,y:0,width:W,height:H,fill:'#2b3f2c'}), gRoot);
const lakePts = M.lake.map(p => { const [x,y] = proj(p[1], p[0]); return x+','+y; }).join(' ');
svg.insertBefore(el('polygon', {points: lakePts + ` ${W-pad},${H-pad} ${W-pad},0`,
  fill:'#123a5e', stroke:'#4f8fc0', 'stroke-width':1}), gRoot);

// counties
M.counties.forEach(c => {
  c.rings.forEach(r => gCounties.appendChild(el('path', {
    d: path([r]), fill:'#33503a', 'fill-opacity':0.35, stroke:'#6f8f6a',
    'stroke-width':0.6})));
});
// highways
M.highways.forEach(h => {
  gHighways.appendChild(el('path', {d: path([h.pts]), fill:'none', stroke:'#8a2b2b',
    'stroke-width':2.2, 'stroke-opacity':0.95}));
});
// watches (semi transparent, hatched)
M.watches.forEach(w => {
  const p = el('path', {d: path(w.rings), fill:w.color, 'fill-opacity':0.18,
    stroke:w.color, 'stroke-width':1.5, 'stroke-dasharray':'6 4'});
  p.appendChild(el('title')).textContent = `${w.name} #${w.eventid}`;
  gWatches.appendChild(p);
});
// warnings
M.sbw.forEach(w => {
  const p = el('path', {d: path(w.rings), fill:w.color, 'fill-opacity':0.16,
    stroke:w.color, 'stroke-width':2.4, 'class':'sbw'});
  const t = el('title');
  t.textContent = `${w.name} #${w.eventid} (${w.status})\nexpires ${w.expire}`;
  p.appendChild(t);
  p.addEventListener('click', () => { if (w.href) window.location = w.href; });
  gSBW.appendChild(p);
  // label at the polygon centroid
  const ring = w.rings[0];
  let cx=0, cy=0;
  ring.forEach(pt => { const [x,y] = proj(pt[0],pt[1]); cx+=x; cy+=y; });
  cx/=ring.length; cy/=ring.length;
  const lab = el('text', {x:cx, y:cy, 'text-anchor':'middle', fill:'#fff',
    'font-size':11, 'font-weight':'bold', 'paint-order':'stroke',
    stroke:'#000', 'stroke-width':3});
  lab.textContent = `${w.phenomena}.${w.significance} ${w.eventid}`;
  gSBW.appendChild(lab);
});
// cities
M.cities.forEach(c => {
  const [x,y] = proj(c.lon, c.lat);
  gCities.appendChild(el('circle', {cx:x, cy:y, r:c.big?3:2, fill:'#dbe8f3'}));
  const t = el('text', {x:x+5, y:y-4, fill:'#e9f2f8', 'font-size':c.big?12:10,
    'paint-order':'stroke', stroke:'#1a2b1a', 'stroke-width':3});
  t.textContent = c.name;
  gCities.appendChild(t);
});
// radars
M.radars.forEach(r => {
  const [x,y] = proj(r.lon, r.lat);
  const g = el('g');
  g.appendChild(el('circle', {cx:x, cy:y, r:6, fill:'#0e2b40', stroke:'#7fd3ff',
    'stroke-width':1.2}));
  const t = el('text', {x:x, y:y+3, 'text-anchor':'middle', fill:'#7fd3ff',
    'font-size':7, 'font-weight':'bold'});
  t.textContent = r.id.replace('K','');
  g.appendChild(t);
  g.appendChild(el('title')).textContent = r.name;
  gRadars.appendChild(g);
});
// transmitters
M.transmitters.forEach(t0 => {
  const [x,y] = proj(t0.lon, t0.lat);
  const g = el('g');
  g.appendChild(el('polygon', {points:`${x},${y-8} ${x-7},${y+5} ${x+7},${y+5}`,
    fill:'#ff9bd2', stroke:'#fff', 'stroke-width':1}));
  const t = el('text', {x:x, y:y+18, 'text-anchor':'middle', fill:'#ff9bd2',
    'font-size':9, 'paint-order':'stroke', stroke:'#000', 'stroke-width':3});
  t.textContent = t0.id;
  g.appendChild(t);
  g.appendChild(el('title')).textContent = `${t0.name} ${t0.freq} MHz`;
  gXmit.appendChild(g);
});

function apply(){
  gRoot.setAttribute('transform',
    `translate(${view.x},${view.y}) scale(${view.k})`);
}
function zoom(factor, cx, cy){
  const k = Math.min(8, Math.max(0.6, view.k * factor));
  const px = cx === undefined ? W/2 : cx;
  const py = cy === undefined ? H/2 : cy;
  view.x = px - (px - view.x) * (k / view.k);
  view.y = py - (py - view.y) * (k / view.k);
  view.k = k;
  apply();
}
document.getElementById('zin').onclick = () => zoom(1.35);
document.getElementById('zout').onclick = () => zoom(1/1.35);
document.getElementById('zreset').onclick = () => { view = {x:0,y:0,k:1}; apply(); };
svg.addEventListener('wheel', e => {
  e.preventDefault();
  const r = svg.getBoundingClientRect();
  zoom(e.deltaY < 0 ? 1.18 : 1/1.18,
       (e.clientX - r.left) * (W / r.width),
       (e.clientY - r.top) * (H / r.height));
}, {passive:false});
let drag = null;
svg.addEventListener('mousedown', e => { drag = {x:e.clientX, y:e.clientY,
  vx:view.x, vy:view.y}; svg.style.cursor='grabbing'; });
window.addEventListener('mousemove', e => {
  if (!drag) return;
  const r = svg.getBoundingClientRect();
  view.x = drag.vx + (e.clientX - drag.x) * (W / r.width);
  view.y = drag.vy + (e.clientY - drag.y) * (H / r.height);
  apply();
});
window.addEventListener('mouseup', () => { drag = null; svg.style.cursor='grab'; });
apply();
})();
"""


def map_page(sbw, watches, title="LOT Map"):
    payload = map_payload(sbw, watches)
    data = json.dumps(payload).replace("</", "<\\/")
    legend = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:6px;margin-right:14px">'
        f'<span style="width:14px;height:14px;background:{c};display:inline-block;'
        f'border-radius:2px"></span>{P.esc(n)}</span>'
        for n, c in (("Tornado", "#ff2f2f"), ("Severe Thunderstorm", "#ffd400"),
                     ("Flash Flood", "#00c46a"), ("Flood", "#2ecc71"),
                     ("Watch", "#ff9bd2"), ("Advisory", "#6fb7ff")))
    return f"""
<script>window.KLOT_MAP = {data};</script>
<section class="panel">
  <h2>{P.esc(title)} &middot; WFO LOT Chicago/Romeoville</h2>
  <div style="position:relative;background:#1b2a1c">
    <svg id="lotmap" viewBox="0 0 900 700" style="width:100%;height:auto;display:block;
      cursor:grab;touch-action:none"></svg>
    <div style="position:absolute;top:10px;right:10px;display:flex;flex-direction:column;gap:6px">
      <button id="zin" title="Zoom in">+</button>
      <button id="zout" title="Zoom out">&minus;</button>
      <button id="zreset" class="ghost" title="Reset view">&#8634;</button>
    </div>
    <div style="position:absolute;bottom:8px;left:10px;font-size:11px;color:#cfe0ee;
      background:rgba(6,18,30,.75);padding:6px 10px;border-radius:3px;line-height:1.6">
      {legend}
      <div style="color:#8aa6bd">Drag to pan &middot; wheel to zoom &middot; click a polygon
      for its product. Counties, radars (KLOT, KIWX, KMKX, KILX, KGRR) and the two NOAA
      Weather Radio transmitters WXJ75 / KBB58 are marked.</div>
    </div>
  </div>
</section>
<script>{JS}</script>
"""
