# Water-measurement experiment

This experiment records a separate set of water-related measurements through `POST /sensor/data_experiment`. It has its own daily CSV files, file browser and ZIP export; it does not share the main growbox CSV schema.

## Payload

The server expects a JSON object and a device ID from `EXPECTED_DEVICES`. The current implementation accepts `esp1` and `esp_water_test`; the latter is the experiment-oriented ID used below.

| Field | Meaning in the implementation |
|---|---|
| `device_id` | Configured sender ID |
| `ph_level` | pH reading; validation range 0–14 |
| `tds` | TDS reading; scaling and calibration are device-dependent |
| `water_temperature` | Water-temperature reading |
| `consumption` | Non-negative numeric measurement; physical meaning and unit are undocumented |

The server generates `timestamp`. Other than `device_id`, measurement fields may be omitted and are written as empty cells. Validation checks supplied values before appending a row; see `coap_iot/sensors.py` for all numeric limits.

## Send a sample

Use an isolated test instance. This request appends a real row to the selected server's experiment archive.

```bash
BASE_URL=http://127.0.0.1:15050
curl --fail-with-body --json '{
  "device_id": "esp_water_test",
  "ph_level": 6.8,
  "tds": 420,
  "water_temperature": 21.5,
  "consumption": 0
}' "$BASE_URL/sensor/data_experiment"
```

Success returns HTTP 201:

```json
{"message":"Data stored successfully"}
```

Invalid JSON, an unknown device or an invalid numeric reading returns HTTP 400. Device authentication is not implemented on this ingestion route.

## Files and browser

The default destination is:

```text
runtime/measurements/experiment/YYYY-MM-DD.csv
```

The header is:

```text
timestamp,device_id,ph_level,tds,water_temperature,consumption
```

The timestamp and daily filename use the server's local clock, without an explicit timezone offset in the stored timestamp. CSV writes use a process-safe file lock. These files are local measurement data and are excluded from Git.

Open `/experiment/latest` to select a daily CSV and view its last 50 rows. Select a file directly with:

```text
/experiment/latest?file=2026-11-30.csv
```

Download all files in the experiment directory as a ZIP:

```bash
curl --fail-with-body --output experiment-data.zip \
  "$BASE_URL/download/experiment_archive"
```

The current browser and archive routes do not have authentication decorators. Account for that access behavior when placing the application behind a reverse proxy. The archive includes all regular files in the experiment directory, not only CSV files.

## Implementation and verification

- Server handlers: `receive_sensor_data_experiment`, `view_experiment_data` and `download_experiment_archive` in `coap_iot/server.py`.
- Browser template: `coap_iot/templates/latest_experiment.html`.
- Regression check: `test_experiment_readings_validate_before_append` in `tests/test_security_and_data.py`.

The tests cover validation and storage behavior. They do not establish sensor accuracy or a scientific result.

## Experimental context still to document

The available code does not establish the physical research objective, equipment and calibration procedure, the meaning/unit of `consumption`, or the experiment's findings. Those details need the experiment owner's records. No relationship between this endpoint and a particular retained firmware binary has been verified.
