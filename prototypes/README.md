# Prototypes and independent implementations

This directory retains earlier transport, charting and camera implementations. It also contains the person detector used by the deployed camera service. Status is described in the [project map](../docs/project-map.md).

| Directory | Purpose | Guide |
|---|---|---|
| `coap_transport/` | Original aiocoap client, server and Telegram status bot | [CoAP transport](coap_transport/README.md) |
| `charts_polling/` | CSV charts updated through HTTP polling | [Polling charts](charts_polling/README.md) |
| `charts_socketio/` | CSV chart updates over Socket.IO | [Socket.IO charts](charts_socketio/README.md) |
| `http_ingest/` | Simple HTTP JSON-to-CSV receiver | [HTTP receiver](http_ingest/README.md) |
| `legacy_dashboard/` | Earlier dashboard combining readings from two ESP devices | [Earlier dashboard](legacy_dashboard/README.md) |
| `camera/` | Standalone HLS/WebRTC page and MJPEG capture server | [Camera experiments](camera/README.md) |
| `people_detection/` | Deployed RTSP/YOLO/RTMP processing | [Person detector](people_detection/README.md) |
| `dashboard_variants/` | Distinct earlier root dashboard template | [Template notes](dashboard_variants/README.md) |

Run package entry points from the repository root. Several applications bind the same port or read/write shared local files. Use a separate absolute `COAP_DATA_DIR` and inspect configuration before starting them. Earlier prototypes do not inherit all the authentication and validation of the main server.
