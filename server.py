"""WEB_SERVER: serve the three LOTIEM web pages on the BMH network address.

Run:  python WEB_SERVER/server.py            ->  http://10.0.0.117:3000
      python WEB_SERVER/server.py 8080       ->  custom port

Pages:
  /                       -> index: links to all three pages
  /iembot_monitor.html    -> IEMBot Monitor on weather.im
  /iem_vtec_alerts.html   -> IEM VTEC Tests and Alerts
  /weather_gov_map.html   -> weather.gov style USA map, Illinois / Indiana zoom
"""
from __future__ import annotations

import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
HERE = os.path.dirname(os.path.abspath(__file__))

INDEX = """<!DOCTYPE html><html><head><meta charset="utf-8">
<title>LOTIEM WEB SERVER</title><style>
body{font-family:Segoe UI,Arial;background:#1b1f24;color:#dfe6ee;margin:0}
header{background:#101418;padding:14px 22px;border-bottom:2px solid #3498db}
h1{margin:0;font-size:20px}.sub{color:#8b96a5;font-size:13px}
main{max-width:760px;margin:40px auto}
a.card{display:block;background:#23282f;border:1px solid #3a4552;border-radius:6px;
padding:16px 20px;margin:12px 0;color:#dfe6ee;text-decoration:none}
a.card:hover{border-color:#3aa1ff}
a.card b{color:#3aa1ff;font-size:16px}
</style></head><body>
<header><h1>LOTIEM WEB SERVER</h1>
<div class="sub">KLOT LOTIEM TEXT WORKSTATION - receiving side - 10.0.0.117:3000</div></header>
<main>
<a class="card" href="/iembot_monitor.html"><b>IEMBot Monitor</b><br>
Chicago Illinois Iowa Environmental Mesonet and IEMBot Monitor on weather.im</a>
<a class="card" href="/iem_vtec_alerts.html"><b>IEM VTEC Tests and Alerts</b><br>
Valid Event Code browser for KLOT warnings, watches, statements and tests</a>
<a class="card" href="/weather_gov_map.html"><b>weather.gov - USA Map</b><br>
National Weather Service USA map with Illinois / Indiana zoom in and zoom out</a>
</main></body></html>"""


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=HERE, **kw)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = INDEX.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def log_message(self, fmt, *args):          # quiet
        pass


if __name__ == "__main__":
    print(f"LOTIEM WEB SERVER -> http://10.0.0.117:{PORT}  (Ctrl+C to stop)")
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()