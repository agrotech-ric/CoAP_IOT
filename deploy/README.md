# Deployment

These examples describe the existing Linux installation. Adapt paths, users, environments and external dependencies before using them on another host.

## Installed services

The checkout is `/home/iot/Desktop/CoAP_IOT`, with Python in `/home/iot/.virtualenvs/CoAP_IOT`. Application services run as `iot`.

| Service | Entry point | Purpose |
|---|---|---|
| `coap_server.service` | Gunicorn `CoAP_server:app`, port 5000 | Main HTTP application |
| `bot.service` | `bot.py` | Telegram subscriptions and status |
| `alerter.service` | `alerter.py` | Sensor alert delivery |
| `coap-forecast.service` / `.timer` | `forecast_script.py` | Periodic TCN/ARIMA training and CSV publication |
| `camera_ai.service` | `people_detection.py` | RTSP → YOLO → RTMP processing |

Examples are in [`systemd/`](systemd/). The small root launchers preserve the installed commands. The bot and alerter share `runtime/database/` and `runtime/state/`. File-based logs go to `runtime/logs/`; the layout drop-ins override the earlier log locations.

MicroTrack at `/home/iot/MicroTrack`, MongoDB, MediaMTX and nginx are separate deployments. The root `static` symlink supports an existing nginx alias on port 5001. The main domain proxies Flask under `/dashboard/`. The `flask_app` symlink preserves an older inactive service/socket path.

## Host-local compatibility paths

The repository contains the actual directories `coap_iot/static/` and `prototypes/charts_socketio/`. Root `static` and `flask_app` aliases are local installation details and are excluded from Git. After a fresh clone, create them before using the legacy nginx alias or old socket/service path:

```bash
python3 deploy/setup_compat_links.py
```

The script uses relative symlinks, keeps matching existing links and refuses to overwrite other files or links. It does not edit nginx, start services or modify application data. Existing working aliases do not need to be recreated during a documentation update.

## Configuration

Private configuration is loaded through `COAP_ENV_FILE`. Set an absolute `COAP_DATA_DIR`, preserve independent Flask/JWT/photo credentials and share `JWT_SECRET` with MicroTrack. Paths such as `SYSTEM_PROMPT_FILE` and `PHOTO_UPLOAD_DIR` must match the installation; see [the configuration reference](../docs/getting-started.md#configuration).

The photo-upload drop-in can load `/etc/coap-server-photo-upload.env`. The MicroTrack JWT drop-in uses `/etc/coap-iot-jwt.env`. These private files are not included in Git. The server's runtime directory and private configuration must be accessible to their service user and restricted from unrelated users.

Keep `ENABLE_FORECAST_WORKER=0` when the systemd forecast timer is enabled. The timer starts a single training process; the service example sets CPU, memory and time limits.

## Changes on a running server

Prepare and test in a separate checkout. Inventory external paths and preserve current source, configuration and a consistent database backup. Do not copy a stale state snapshot over newly received measurements.

For a layout or state migration:

1. Stop the relevant project services and forecast timer; wait for writers to stop.
2. Copy the latest data, preserving modification times, ownership and permissions.
3. Check file hashes and SQLite integrity before switching directories or paths.
4. Restore the expected installation path, private configuration and service settings.
5. Start the application services once, then verify their actual outputs.

Stopping `camera_ai.service` temporarily interrupts the processed stream. Allow for model initialization and HLS segment warmup after restarting it. Do not restart unrelated services to compensate for an unverified path problem.

## Checks after deployment

- Main pages and assets load through the deployed reverse-proxy prefix.
- JWT-protected APIs reject unauthenticated calls and accept a valid session/token.
- Gallery listing and file access require its separate session.
- Firmware downloads return the intended binary files.
- MicroTrack can serve an authenticated plant-list request.
- New ESP32 rows appear in the intended measurement directory.
- The forecast timer publishes fresh files to `runtime/forecasts/`.
- The processed camera stream produces a playable HLS playlist.

Routine checks do not need a paid chat request, a journal write or a test notification to real subscribers.

## Rollback

Stop new consumers before restoring the previous code. First copy any newly accumulated runtime data back to the previous layout, then restore private configuration, service drop-ins and directory names. Restart the previous services and repeat the operational checks. Do not replace current subscriber preferences, delivery state or readings with an initial backup.

The dated [reorganization plan](../docs/server-reorganization-plan.md) and [results](../docs/server-reorganization-result.md) describe the completed host migration. Detailed backups and its operational rollback script are stored privately outside Git.

## Legacy host entries

`gunicorn.service` and `flask_app.service` were inactive during inspection. A disabled `plan_b.service` referenced `top_secret.py`, which was already absent before the migration. These entries were not started or reconstructed. The host's original service configuration was backed up privately.

For the separate authentication backend, see [the MicroTrack overlay](microtrack/README.md).
