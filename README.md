# CoAP_IOT

Growbox monitoring with ESP32 sensors, a Flask dashboard, measurement history and camera feeds. The server stores readings in daily CSV files and supports temperature and humidity forecasts, Telegram/email alerts and a plant journal.

![Growbox dashboard showing a live camera feed, sensor readings and time-series charts](docs/images/dashboard-overview.png)

*Dashboard with a live growbox camera feed, sensor measurements and forecast overlays.*

<details>
<summary>Temperature chart</summary>

![Expanded temperature chart from the dashboard](docs/images/temperature-detail.png)

*The dashboard's chart detail view, captured with live measurements.*

</details>

## Features

- Current readings and daily history for air, substrate and water sensors.
- TCN forecasts for temperature and humidity; ARIMA forecasts for temperature.
- Camera feeds with a separate YOLO person-detection pipeline.
- Telegram and email alerts with per-recipient delivery tracking.
- A plant journal backed by the separate MicroTrack service.
- A Gemini chat assistant that receives the selected sensor context.

The repository also includes a Raspberry Pi photo gallery, a separate water-measurement experiment and earlier transport and dashboard implementations. See the [project map](docs/project-map.md) for their status and entry points.

## System overview

```mermaid
flowchart LR
    ESP[ESP32 sensors] -->|HTTP JSON| Server[Flask / Gunicorn]
    Server <--> Browser[Dashboard]
    Server <--> CSV[CSV history]
    CSV --> Forecast[TCN / ARIMA]
    Forecast --> Server
    Server <--> Journal[MicroTrack]
    Media[MediaMTX video] --> Browser
```

The main application uses HTTP. The original CoAP client and server are preserved in [`prototypes/coap_transport/`](prototypes/coap_transport/README.md).

## Repository layout

| Directory | Contents |
|---|---|
| [`coap_iot/`](coap_iot/) | Main server, sensor validation, forecasting, notifications, templates and static assets |
| [`tools/`](tools/README.md) | Photo uploader and a forecast-inspection script |
| [`prototypes/`](prototypes/README.md) | Camera tools, earlier dashboards and transport experiments |
| [`firmware/`](firmware/README.md) | Existing ESP32 firmware binaries and the update flag |
| [`models/`](models/README.md) | YOLO weights used by the camera service |
| [`deploy/`](deploy/README.md) | systemd examples and the MicroTrack integration overlay |
| [`tests/`](tests/README.md) | Python, frontend and forecast checks |
| [`docs/`](docs/README.md) | Setup, architecture, API and experiment documentation |

Runtime data, uploaded photos, subscriber databases and credentials are kept outside Git. Root-level Python launchers and the `static` / `flask_app` symlinks support the installed service configuration.

## Getting started

Python 3.11+ is required. To run the tests without devices or external services:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
```

For a running dashboard, follow [local setup](docs/getting-started.md). A complete installation also needs private configuration, measurements or demo data, and any external services you want to use. MicroTrack and MediaMTX are separate deployments.

## Documentation

[Setup](docs/getting-started.md) · [Architecture](docs/architecture.md) · [API and data](docs/data-and-api.md) · [Experiments](docs/experiments/README.md) · [Deployment](deploy/README.md) · [Contributing](CONTRIBUTING.md)

No project-wide license has been selected. Third-party license notices are retained with the corresponding assets.
