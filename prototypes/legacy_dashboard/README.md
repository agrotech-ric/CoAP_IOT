# Earlier combined dashboard

This Flask server buffers readings from `esp1` and `esp2`, then writes a combined row when both expected devices have reported. Its CSV header differs from the main server's current schema.

```bash
export COAP_DATA_DIR=/absolute/path/to/legacy-dashboard-runtime
python -m prototypes.legacy_dashboard.app
```

The application reuses templates and static assets from `coap_iot/`, and firmware from `firmware/binaries/`. It also exposes earlier monitoring/update routes. Inspect its port and dependencies before starting it; never point it at the main measurement directory for a trial run. Its access controls are not equivalent to the current main application.
