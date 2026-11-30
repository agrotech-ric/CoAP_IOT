# API and data formats

The deployed reverse proxy mounts the application under `/dashboard/`. Paths below are relative to the Flask application; a request to `/photos` becomes `/dashboard/photos` through that proxy.

## Routes

| Method and path | Purpose | Access |
|---|---|---|
| `POST /sensor/data` | Main ESP32 ingestion | Expected device ID and numeric validation; no device authentication |
| `GET /data` | Current data, chart series and forecasts | JWT |
| `GET /data_by_date?date=YYYY-MM-DD` | Historical data | JWT |
| `GET /monitor-data` | Latest CSV row | JWT |
| `POST /sensor/data_experiment` | Water-measurement ingestion | Expected device ID and numeric validation |
| `GET /experiment/latest?file=YYYY-MM-DD.csv` | Experiment file browser | No authentication decorator in the current implementation |
| `GET /download/experiment_archive` | ZIP of experiment files | No authentication decorator in the current implementation |
| `POST /photos` | Multipart image upload | `X-API-Key` |
| `POST /top-secret/login` | Start gallery session | Gallery password |
| `POST /top-secret/logout` | Clear gallery session | Session operation |
| `GET /photos/list?date=YYYY-MM-DD` | List gallery images | Gallery session |
| `GET /photos/file/<filename>` | Read an image | Gallery session |
| `GET /photos/download/<filename>` | Download an image | Gallery session |
| `GET /top-secret/photo/<filename>` | Image detail page | Gallery session |
| `POST /chat` | Chat with selected sensor context | JWT |
| `/api/<path>` | Proxy to MicroTrack | Forwards `Authorization`; upstream enforces its routes |
| `GET /update` | Firmware update flag | Existing device-facing route |
| `GET /firmware1`, `/firmware2`, `/firmwareexperiment` | Firmware downloads | Existing device-facing routes |

JWT requests use `Authorization: Bearer <token>`. The main dashboard's `?demo=1` selects `/data?simulate=1`; generated data still requires JWT authorization.

## Main ingestion

Example payload, using a configured device ID:

```json
{
  "device_id": "esp1",
  "temperature": 25.3,
  "humidity": 35.0,
  "soil1": 42.0,
  "ph_level": 6.5,
  "ec": 850.0,
  "tds": 420.0,
  "water_temperature": 21.0
}
```

The current allowlist is `esp1` and `esp_water_test`. Consult `EXPECTED_DEVICES` in `coap_iot/server.py` when configuring devices. A successful write returns HTTP 201. Invalid payloads return HTTP 400 before any row is appended.

Records go to `runtime/measurements/box_data/YYYY-MM-DD.csv`. The server assigns the timestamp. Input `temperature` and `humidity` become `air_temperature` and `air_humidity` in storage.

```text
timestamp,device_id,soil1,soil2,soil3,soil4,soil5,ph_level,ec,tds,turbidity,co2,air_temperature,air_humidity,water_temperature,light_level
```

Missing readings remain empty in CSV and are exposed as `null` where the API supports missing values. Demonstration values must not be substituted for missing real measurements. Numeric types and limits are defined in `coap_iot/sensors.py`; booleans, non-finite numbers and out-of-range values are rejected.

## Experiment and photo protocols

The water experiment has a separate CSV schema and endpoint. See [water measurements](experiments/water-measurements.md) for a request example, file selection and archive download.

Images use multipart field `photo` and optional form field `device_id`. See [the photo gallery](components/photo-gallery.md) for upload, login, listing and download examples.

## Forecast files

| File in `runtime/forecasts/` | Value column |
|---|---|
| `forecast_temperature.csv` | `air_temperature` |
| `forecast_humidity.csv` | `air_humidity` |
| `forecast_temperature_arima.csv` | `air_temperature` |

Each file also has a `timestamp` column. Publication uses an atomic replacement. Forecasts retain their future timestamps; an expired horizon is not recycled as new data.

Real CSV files, subscriber databases and uploaded images are not versioned. The original CoAP prototype uses a different schema and date convention; see [its README](../prototypes/coap_transport/README.md).
