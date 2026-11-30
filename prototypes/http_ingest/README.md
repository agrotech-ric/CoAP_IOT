# Simple HTTP receiver

Originally named `CoAP_client.py`, this file is a Flask HTTP server, not a CoAP client. It accepts a JSON object with `sensor1`–`sensor5` at `POST /sensor/data` and appends a timestamped row to `runtime/legacy_csv/sensor_data.csv`.

```bash
export COAP_DATA_DIR=/absolute/path/to/ingest-test-runtime
python -m prototypes.http_ingest.app
```

It uses port 5000 in debug mode. Run it separately from the main server. The payload, CSV schema and validation differ from the current ESP32 ingestion API; see [the current API](../../docs/data-and-api.md).
