# Forecasting

`coap_iot/forecasting.py` trains a TCN on temperature/humidity and an ARIMA model on temperature. TCN output is read by the dashboard; ARIMA temperature output is exported as a separate CSV. The main request handler does not train a model.

## Input and output

The input CSV needs `timestamp`, `air_temperature` and `air_humidity`. Non-numeric, non-finite and incomplete temperature/humidity rows are removed. Input selection is: CLI argument, today's file, then the most recent file in `runtime/measurements/box_data/`.

```bash
python -m coap_iot.forecasting /absolute/path/to/readings.csv
# Or select a daily file by date:
python -m coap_iot.forecasting 2026-11-30
```

These commands run training and publish output to the configured runtime. Use an isolated `COAP_DATA_DIR` for development.

| Setting | Current value |
|---|---|
| TCN input window | Last 600 observations |
| Forecast horizon | 1200 points |
| ARIMA training window | Last 600 observations |
| ARIMA order | `(3, 1, 2)` |
| Output spacing | 6 seconds |

The pipeline requires at least 1800 usable rows. TCN training also requires more than one training window; exactly 1800 rows produce only one window and skip TCN training. At a six-second measurement cadence, the input window covers about one hour and the forecast horizon about two hours. These durations depend on the input sampling assumptions.

Output files in `runtime/forecasts/`:

- `forecast_temperature.csv`: TCN temperature.
- `forecast_humidity.csv`: TCN humidity.
- `forecast_temperature_arima.csv`: ARIMA temperature.

Files are written to temporary files in the destination directory, then atomically replaced. The API retains forecast timestamps and returns an empty series after the horizon expires.

## Scheduling

The installed server runs `coap-forecast.service` through `coap-forecast.timer`, about 30 minutes after the previous run becomes inactive. Keep `ENABLE_FORECAST_WORKER=0` in this setup. Enabling the embedded scheduler as well would create competing runs; multiple Gunicorn workers must not each train a model.

The service example limits CPU, memory and run time. See [`deploy/systemd/coap-forecast.service`](../../deploy/systemd/coap-forecast.service) and [deployment](../../deploy/README.md).

## Verification

```bash
python tests/forecast_smoke.py
```

The smoke test trains small TCN/ARIMA models on temporary synthetic data, checks finite future values and verifies atomic export. It requires the ML dependencies from `requirements.txt`. It does not measure predictive accuracy. No research metrics or comparison with a held-out dataset are documented here.
