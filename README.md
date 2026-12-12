# LOTIEM WEB SERVER

Serves the three public-facing pages of the KLOT LOTIEM TEXT WORKSTATION
(receiving side of the LOTWPS database).

```
python WEB_SERVER/server.py          # http://10.0.0.117:3000  (BMH network address)
python WEB_SERVER/server.py 8080     # custom port
```

| Page | File | Description |
|------|------|-------------|
| IEMBot Monitor | `iembot_monitor.html` | Live feed in the Morrow Bay style: Monitor tab with timestamp/author/message table, audio alerts with test tone and volume, VTEC History tab to select a message and delete it by number, PILs Today tab with search for AFDLOT, ZFPLOT, CLILOT and more |
| IEM VTEC Tests and Alerts | `iem_vtec_alerts.html` | VTEC browser (`/O.NEW.KLOT.SV.W.0008.../`) with NEW/CON/EXP/CAN actions, full bulletin text (`BULLETIN - IMMEDIATE BROADCAST REQUESTED`, `BULLETIN - EAS ACTIVATION REQUESTED`), the `BROADCAST EAS REQUESTED` block with SAME codes, and RWT/RMT tests (Wednesday/Thursday) |
| weather.gov Map | `weather_gov_map.html` | Chicago/Romeoville, IL / northwest Indiana map with all 23 KLOT counties, zoom in/out with drag and wheel, All Hazards / By County sidebar, click for a detailed forecast, and an AWIPS II CAVE D2D dark view |

Opening an HTML file directly in a browser also works — no server required
(all data is embedded in the pages).
