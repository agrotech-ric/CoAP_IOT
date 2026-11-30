# Tests

## Python regression suite

Use a separate environment with Python 3.11+:

```bash
python -m pip install -r requirements-test.txt
python -m pytest -q
```

The fixtures set `COAP_ENV_FILE=/dev/null` and temporary state paths. Network calls are mocked. The suite covers JWT, photo access/upload, sensor validation, historical data, forecast handling, proxy forwarding, notification delivery and path independence. It does not start a production bot or camera.

## Frontend security

Node >=24.15.0:

```bash
npm --prefix tests ci
npm --prefix tests test
```

The jsdom checks exercise text rendering, Markdown sanitization and the safe fallback. They are not a full browser or visual-regression suite.

## Forecast smoke test

With the ML dependencies from `requirements.txt`:

```bash
python tests/forecast_smoke.py
```

This executes a short real TCN/ARIMA pipeline on synthetic data in a temporary directory. The test reduces input length, horizon, model size and epochs in memory. It checks finite future points and atomic CSV export without changing the production constants or files. Run it separately from fast regression tests.

Physical sensor calibration, remote Raspberry Pi operation and all supported camera devices need their own integration checks. Production measurements, subscriber records and private images are not test fixtures.
