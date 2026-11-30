# File inventory for the server reorganization

**Maintenance record — 2026-11-30.** All 497 initial files were accounted for: 86 source/resource files, 403 runtime files, two private configuration files and six generated cache files. Directories and Git metadata were tracked separately. The detailed inventory, hashes and private paths are retained in the restricted operational audit.

All originally tracked source files were preserved. Firmware binaries, YOLO weights and media were retained as project assets. Runtime data and secrets are excluded from Git.

## Source and resources

| Previous path | New location |
|---|---|
| `CoAP_server.py` | `coap_iot/server.py` |
| `runtime_config.py` | `coap_iot/config.py` |
| `sensor_utils.py` | `coap_iot/sensors.py` |
| `chatbot_utils.py` | `coap_iot/chat.py` |
| `forecast_script.py` | `coap_iot/forecasting.py` |
| `bot.py` | `coap_iot/notifications/bot.py` |
| `alerter.py` | `coap_iot/notifications/alerter.py` |
| `templates` | `coap_iot/templates` |
| `static` | `coap_iot/static` |
| `system_prompt.txt` | `coap_iot/resources/system_prompt.txt` |
| `raspberry_upload.py` | `tools/photo_upload/upload.py` |
| `send_photo.py` | `tools/photo_upload/send_photo.py` |
| `people_detection.py` | `prototypes/people_detection/detect.py` |
| `camera_test` | `prototypes/camera` |
| `CoAP WORK` | `prototypes/coap_transport` |
| `Flask` | `prototypes/charts_polling` |
| `flask_app` | `prototypes/charts_socketio` |
| `iot_dashboard.py` | `prototypes/legacy_dashboard/app.py` |
| `CoAP_client.py` | `prototypes/http_ingest/app.py` |
| `main.py` | `tools/inspect_forecast.py` |
| `new_dashboard(stream).html` | `prototypes/dashboard_variants/root_stream.html` |
| `status.txt` | `firmware/status.txt` |
| `soil_humi_temp.ino.bin` | `firmware/binaries/soil_humi_temp.ino.bin` |
| `Soil_ESP32_5_sens.ino.bin` | `firmware/binaries/Soil_ESP32_5_sens.ino.bin` |
| `BlackBoxCloud.ino.bin` | `firmware/binaries/BlackBoxCloud.ino.bin` |
| `status_send_new.ino.bin` | `firmware/binaries/status_send_new.ino.bin` |
| `BlackBox.ino.bin` | `firmware/binaries/BlackBox.ino.bin` |
| `normal_upload.ino.bin` | `firmware/binaries/normal_upload.ino.bin` |
| `yolov8n.pt` | `models/yolov8n.pt` |
| `deploy/coap-server-photo-upload.conf` | `deploy/systemd/coap-server-photo-upload.conf` |
| `deploy/microtrack-jwt.conf` | `deploy/systemd/microtrack-jwt.conf` |
| `deploy/coap-forecast.service` | `deploy/systemd/coap-forecast.service` |
| `deploy/coap-forecast.timer` | `deploy/systemd/coap-forecast.timer` |
| `deploy/coap-private-files.conf` | `deploy/systemd/coap-private-files.conf` |

## Local state

| Previous location | New location |
|---|---|
| `box_data` | `runtime/measurements/box_data` |
| `experiment` | `runtime/measurements/experiment` |
| `csv_data` | `runtime/measurements/csv_data` |
| `uploads` | `runtime/uploads` |
| `last_alert_time.txt` | `runtime/state/last_alert_time.txt` |
| `alert_check.lock` | `runtime/state/alert_check.lock` |
| `.idea` | `runtime/local/ide` |
| `.pytest_cache` | `runtime/local/pytest-cache` |
| `__pycache__` | `runtime/local/bytecode` |
| `2025-04-11.csv` | `runtime/legacy_csv/2025-04-11.csv` |
| `top_secret_error.log` | `runtime/logs/top_secret_error.log` |
| `bot.log` | `runtime/logs/bot.log` |
| `alerter.log` | `runtime/logs/alerter.log` |
| `top_secret.log` | `runtime/logs/top_secret.log` |
| `forecast_humidity.csv` | `runtime/forecasts/forecast_humidity.csv` |
| `forecast_temperature.csv` | `runtime/forecasts/forecast_temperature.csv` |
| `sensor_data.csv` | `runtime/legacy_csv/sensor_data.csv` |
| `server_error.log` | `runtime/logs/server_error.log` |
| `telegram_users.db` | `runtime/database/telegram_users.db` |
| `2025-02-28.csv` | `runtime/legacy_csv/2025-02-28.csv` |
| `bot_error.log` | `runtime/logs/bot_error.log` |
| `server.log` | `runtime/logs/server.log` |
| `alerter_error.log` | `runtime/logs/alerter_error.log` |
| `forecast_temperature_arima.csv` | `runtime/forecasts/forecast_temperature_arima.csv` |

Private `.env` and `.photo-upload.env` files retained their permissions. The previous checkout was kept intact for rollback, with an initial full backup outside Git. Python/pytest may generate new `__pycache__` and `.pytest_cache` files; these are also excluded from publication.
