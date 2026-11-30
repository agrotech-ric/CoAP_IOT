# HTTP polling charts

An earlier standalone Flask server reads `runtime/legacy_csv/sensor_data.csv` and serves an animated chart page. `GET /api/data` returns timestamp and `sensor1`–`sensor5` series.

```bash
export COAP_DATA_DIR=/absolute/path/to/chart-test-runtime
python -m prototypes.charts_polling.app
```

The script binds port 80 in debug mode. Inspect the bind settings before use: that port usually belongs to nginx and may require privileges. It needs Flask, pandas and a CSV with the expected header. This prototype has no dashboard authentication layer and is not a drop-in replacement for the main server.
