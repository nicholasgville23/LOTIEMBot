"""
Basemap data for the KLOT map: county outlines for the LOT county warning
area, radar sites, highways and cities.

The county polygons are downloaded once from the public US counties GeoJSON
(plotly datasets, US Census TIGER simplified) and clipped down to the LOT
area, then kept as a small local file so the pages never depend on the
network for the map. Everything else is a short hard-coded table.
"""

import json
import math
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
COUNTY_FILE = HERE / "counties_lot.json"
SOURCE = "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"

# LOT county warning area, by state FIPS + county FIPS
LOT_COUNTIES = {
    # Illinois (17)
    "17007": "Boone", "17037": "DeKalb", "17043": "DuPage", "17063": "Grundy",
    "17089": "Kane", "17091": "Kankakee", "17093": "Kendall", "17097": "Lake",
    "17099": "LaSalle", "17111": "McHenry", "17197": "Will", "17197": "Will",
    "17031": "Cook", "17075": "Iroquois", "17053": "Ford", "17105": "Livingston",
    "17085": "Jo Daviess", "17141": "Ogle", "17201": "Winnebago", "17177": "Stephenson",
    "17195": "Whiteside", "17161": "Rock Island", "17131": "Mercer", "17109": "McDonough",
    "17015": "Carroll", "17071": "Henderson", "17073": "Henry", "17113": "McLean",
    # Indiana (18)
    "18089": "Lake", "18091": "LaPorte", "18127": "Porter", "18111": "Newton",
    "18073": "Jasper", "18149": "Starke", "18141": "St. Joseph", "18039": "Elkhart",
    "18087": "LaGrange", "18033": "DeKalb", "18151": "Steuben", "18001": "Adams",
    "18003": "Allen", "18179": "Wells", "18069": "Huntington", "18169": "Wabash",
    "18053": "Grant", "18103": "Miami", "18067": "Howard", "18017": "Cass",
    "18181": "White", "18007": "Benton", "18171": "Warren", "18045": "Fountain",
}
# keep the map readable: the core LOT area plus the neighbouring ring
CORE_COUNTIES = [
    "17007", "17037", "17043", "17063", "17089", "17091", "17093", "17097",
    "17099", "17111", "17197", "17031", "17075", "17053", "17105",
    "18089", "18091", "18127", "18111", "18073", "18149", "18141",
]

RADARS = [
    ("KLOT", "KLOT - Romeoville, IL", 41.6044, -88.0846),
    ("KIWX", "KIWX - North Webster, IN", 41.3587, -85.7000),
    ("KMKX", "KMKX - Milwaukee, WI", 42.9678, -88.5506),
    ("KILX", "KILX - Lincoln, IL", 40.1505, -89.3368),
    ("KGRR", "KGRR - Grand Rapids, MI", 42.8939, -85.5449),
]

CITIES = [
    ("Chicago", 41.8781, -87.6298, "big"),
    ("Waukegan", 42.3636, -87.8448, ""),
    ("Rockford", 42.2711, -89.0940, ""),
    ("Joliet", 41.5250, -88.0817, ""),
    ("Aurora", 41.7606, -88.3201, ""),
    ("Naperville", 41.7508, -88.1535, ""),
    ("Elgin", 42.0354, -88.2826, ""),
    ("Wheaton", 41.8661, -88.1070, ""),
    ("Ottawa", 41.3456, -88.8426, ""),
    ("Kankakee", 41.1200, -87.8612, ""),
    ("DeKalb", 41.9295, -88.7504, ""),
    ("Morris", 41.3573, -88.4212, ""),
    ("Gary", 41.5934, -87.3464, ""),
    ("Valparaiso", 41.4731, -87.0611, ""),
    ("Crown Point", 41.4170, -87.3653, ""),
    ("Portage", 41.5759, -87.1761, ""),
    ("Hammond", 41.5834, -87.5000, ""),
    ("Michigan City", 41.7075, -86.8950, ""),
    ("LaPorte", 41.6106, -86.7225, ""),
    ("Rensselaer", 40.9367, -87.1509, ""),
    ("Pontiac", 40.8809, -88.6298, ""),
    ("Peru", 41.3275, -89.1290, ""),
    ("Rochelle", 41.9239, -89.0687, ""),
    ("Kenosha", 42.5847, -87.8212, ""),
]

# simplified interstate / tollway paths inside the LOT area
HIGHWAYS = [
    ("I-90", [(42.31, -89.10), (42.27, -88.95), (42.16, -88.70), (42.07, -88.45),
              (42.03, -88.28), (41.98, -87.90), (41.90, -87.63)]),
    ("I-94", [(42.36, -87.85), (42.20, -87.85), (41.98, -87.80), (41.78, -87.62),
              (41.66, -87.50), (41.60, -87.34), (41.61, -87.05), (41.71, -86.90)]),
    ("I-55", [(41.30, -89.10), (41.35, -88.84), (41.45, -88.42), (41.53, -88.08),
              (41.70, -87.95), (41.88, -87.63)]),
    ("I-57", [(41.88, -87.63), (41.53, -87.70), (41.12, -87.86), (40.88, -88.10)]),
    ("I-80", [(41.30, -89.15), (41.35, -88.60), (41.42, -88.05), (41.47, -87.35),
              (41.62, -86.95), (41.70, -86.60)]),
    ("I-65", [(41.60, -87.34), (41.42, -87.36), (41.10, -87.30), (40.90, -87.15)]),
    ("I-39", [(42.27, -89.09), (41.93, -89.07), (41.60, -89.10), (41.35, -89.13)]),
    ("IL-394", [(41.60, -87.62), (41.48, -87.60), (41.35, -87.60)]),
    ("US-41", [(42.36, -87.85), (42.10, -87.87), (41.88, -87.72), (41.60, -87.55),
               (41.47, -87.06), (41.42, -87.36)]),
]

# rough Lake Michigan shoreline, north to south
LAKE_MICHIGAN = [(42.60, -87.81), (42.50, -87.82), (42.40, -87.83), (42.30, -87.82),
                 (42.20, -87.81), (42.10, -87.79), (41.95, -87.72), (41.88, -87.63),
                 (41.80, -87.58), (41.70, -87.50), (41.62, -87.40), (41.60, -87.30),
                 (41.63, -87.18), (41.68, -87.05), (41.71, -86.90), (41.72, -86.75),
                 (41.75, -86.60), (41.78, -86.45)]


def _simplify(ring, step=0.01):
    """Drop points closer than `step` degrees to the previous kept point."""
    out = []
    for lon, lat in ring:
        if not out or abs(lon - out[-1][0]) + abs(lat - out[-1][1]) >= step:
            out.append([round(lon, 4), round(lat, 4)])
    return out


def build_counties():
    """Download the counties and keep only the LOT ones (small file)."""
    req = urllib.request.Request(SOURCE, headers={"User-Agent": "KLOT-WEB/1.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
    keep = set(CORE_COUNTIES)
    out = []
    for feat in data["features"]:
        p = feat.get("properties") or {}
        fips = (p.get("STATE") or "") + (p.get("COUNTY") or "")
        if fips not in keep:
            continue
        geom = feat.get("geometry") or {}
        polys = []
        if geom.get("type") == "Polygon":
            polys = [geom["coordinates"]]
        elif geom.get("type") == "MultiPolygon":
            polys = geom["coordinates"]
        rings = []
        for poly in polys:
            for ring in poly:
                s = _simplify(ring)
                if len(s) >= 4:
                    rings.append(s)
        out.append({"fips": fips, "name": p.get("NAME"), "rings": rings})
    COUNTY_FILE.write_text(json.dumps({"counties": out}), encoding="utf-8")
    return out


def counties():
    if not COUNTY_FILE.exists():
        return build_counties()
    return json.loads(COUNTY_FILE.read_text(encoding="utf-8"))["counties"]


def count():
    try:
        return len(counties())
    except Exception:
        return 0


if __name__ == "__main__":
    data = build_counties()
    print(f"{len(data)} counties -> {COUNTY_FILE.name}")
    for c in data[:5]:
        print(" ", c["fips"], c["name"], len(c["rings"]), "ring(s)")
