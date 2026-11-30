# Socket.IO charts

An earlier Flask-SocketIO server watches `runtime/legacy_csv/sensor_data.csv` and emits the newest row when the row count increases. Its template is local to this directory.

```bash
export COAP_DATA_DIR=/absolute/path/to/chart-test-runtime
python -m prototypes.charts_socketio.app
```

Dependencies include Flask-SocketIO, eventlet and pandas. The direct entry point starts the watcher and binds port 80 in debug mode; avoid conflicts with nginx. Importing `app:app` through another launcher does not execute the `__main__` watcher startup.

The server installation retained an inactive `flask_app.service` with a Unix-socket path. A host-local, Git-ignored `flask_app` symlink preserves that location; `python3 deploy/setup_compat_links.py` creates it when deploying with that legacy configuration. This earlier implementation does not provide the main application's authorization layer.
