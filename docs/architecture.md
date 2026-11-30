# Architecture

## Processes and dependencies

The main application is a Flask server loaded by Gunicorn through `CoAP_server:app`. Its implementation is in `coap_iot/server.py`. It receives sensor payloads over HTTP, appends daily CSV records and serves the dashboard, historical readings, photo gallery and experiment browser.

Forecasting runs in a separate process. The bot and alerter are separate long-running services that share a subscriber database and notification state. Camera processing reads RTSP, runs YOLO and publishes RTMP to MediaMTX; the dashboard consumes HLS from that separate media server.

MicroTrack provides login and plant-journal operations through the Flask `/api/*` proxy. It is a separate Go/MongoDB deployment. Gemini, Telegram, SMTP and optional Open-Meteo weather requests are external integrations. The repository does not contain the complete source or configuration of every dependency.

## Paths

`coap_iot/config.py` resolves the checkout root from its own location. `COAP_DATA_DIR` selects an absolute state directory; it defaults to `<checkout>/runtime`. Set it before importing stateful modules. A different working directory must not redirect writes to a new database or measurement folder.

| Path relative to the runtime directory | Contents |
|---|---|
| `measurements/box_data/` | Main daily CSV files, named `YYYY-MM-DD.csv` |
| `measurements/experiment/` | Water-experiment CSV files |
| `measurements/csv_data/` | Original CoAP records, named `DD-MM-YYYY.csv` |
| `forecasts/` | TCN temperature/humidity and ARIMA temperature output |
| `database/` | `telegram_users.db` and any SQLite sidecar files |
| `state/` | Notification delivery timestamps and the shared lock file |
| `uploads/photos/` | Uploaded gallery images |
| `logs/` | File-based service logs |
| `legacy_csv/` | Historical CSV files used by earlier tools |
| `local/` | Preserved local IDE settings and caches |

The root `.env` can point to a private file through `COAP_ENV_FILE`. The uploader has a separate `.photo-upload.env` or `COAP_PHOTO_ENV_FILE`. Neither file belongs in Git.

## Deployment interfaces

The installed path is `/home/iot/Desktop/CoAP_IOT`. Small root-level Python launchers preserve existing systemd commands. Host-local `static` and `flask_app` symlinks preserve a legacy nginx alias and an older service/socket location. They are ignored by Git rather than listed as repository content. Existing installations retain them; after a fresh clone, create them with `python3 deploy/setup_compat_links.py` if those legacy configurations are used.

`firmware/status.txt` controls the existing update flag. Firmware downloads are resolved from `firmware/binaries/`. The main Flask templates and static assets live alongside the server package.

See [the project map](project-map.md) for the distinction between deployed services, supported tools and retained prototypes.
