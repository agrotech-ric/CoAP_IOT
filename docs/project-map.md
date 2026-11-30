# Project map

This map distinguishes the main application, supporting services and retained experiments. Deployment observations are dated 2026-11-30; an implementation in the repository is not evidence that its hardware is connected.

| Direction | Main files | Role and recorded status |
|---|---|---|
| Growbox monitoring | `coap_iot/server.py`, `sensors.py`, `templates/` | Deployed HTTP/Flask server; ESP32 ingestion, current readings and daily history |
| Photographs | `tools/photo_upload/`, `/photos`, gallery templates | Separate uploader/gallery experiment; server paths tested, remote sender reported stopped |
| Water measurements | `/sensor/data_experiment`, `latest_experiment.html` | Separate CSV schema, last-row browser and ZIP export |
| Forecasting | `coap_iot/forecasting.py` | TCN/ARIMA, separate systemd service and timer |
| Chat | `coap_iot/chat.py`, `resources/system_prompt.txt` | Gemini with current or historical sensor context |
| Notifications | `coap_iot/notifications/` | Deployed bot and alerter; shared SQLite and delivery state |
| Plant journal / login | Journal templates, `static/script.js`, `/api/*` | Separate MicroTrack backend with MongoDB |
| Camera playback | Main dashboard, `prototypes/camera/` | HLS/WebRTC playback through external MediaMTX; separate MJPEG prototype |
| Person detection | `prototypes/people_detection/detect.py` | Deployed `camera_ai.service`; RTSP → YOLO → RTMP |
| Firmware distribution | `firmware/` | Existing binaries, update flag and HTTP downloads; no `.ino` source tree |
| CoAP transport | `prototypes/coap_transport/` | Original aiocoap client/server and an earlier bot |
| Polling charts | `prototypes/charts_polling/` | Earlier independent Flask chart server |
| Socket.IO charts | `prototypes/charts_socketio/` | Earlier streaming chart server; installed `flask_app.service` was inactive |
| Earlier dashboard | `prototypes/legacy_dashboard/app.py` | Two-ESP aggregation server with a different data schema |
| Simple HTTP ingestion | `prototypes/http_ingest/app.py` | Earlier Flask receiver, originally named `CoAP_client.py` |
| Dashboard variants | `coap_iot/templates/`, `prototypes/dashboard_variants/` | Distinct templates retained; `root_stream.html` is not the active template |
| Forecast inspection | `tools/inspect_forecast.py` | One-off historical CSV inspection tool |

The active template for `/` and `/dashboard-new` is `coap_iot/templates/new_dashboard(stream).html`. `/dashboard` serves `dashboard.html`.

The `prototypes/` directory groups independent development directions, including the deployed detector. Follow each guide before running a component; ports and data directories may overlap with the main application.

`deploy/microtrack/` is an overlay, not the full Go project. Its complete source and database deployment live elsewhere. A disabled `plan_b.service` also existed on the server and referenced a missing `top_secret.py` before reorganization; no missing implementation was reconstructed from its name.

For transport/setup details, use the [experiment index](experiments/README.md) and [prototype index](../prototypes/README.md).
