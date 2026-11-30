# Tools

| Tool | Purpose | Guide |
|---|---|---|
| `photo_upload/` | Upload one device photograph to the gallery API | [Photo uploader](photo_upload/README.md) |
| `inspect_forecast.py` | Inspect a historical measurement CSV alongside a forecast | Notes below |

`inspect_forecast.py` is a retained one-off script. It reads `runtime/legacy_csv/2025-04-11.csv` and `runtime/forecasts/forecast_temperature.csv`, then prints a matching forecast segment. It requires those local files and is not part of service startup. Run as `python -m tools.inspect_forecast` from the repository root after reviewing its fixed input assumptions.
