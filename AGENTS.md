# Repository instructions

## Start here

Read README.md, docs/project-map.md and deploy/README.md. Path handling is defined in coap_iot/config.py. Historical locations are recorded in docs/path-map.json.

This checkout is used by running services. Do not move runtime files, edit systemd/nginx, restart services or start a second bot, alerter or detector unless the user has requested that operational work. Keep the installation path `/home/iot/Desktop/CoAP_IOT` compatible with the existing deployment.

## Code map

- `coap_iot/server.py`: HTTP Flask application, sensors, gallery, proxy and pages.
- `coap_iot/config.py`: private environment loading and absolute runtime paths.
- `coap_iot/notifications/`: bot and alerter, shared SQLite database and delivery state.
- `coap_iot/forecasting.py`: TCN/ARIMA CLI; importing it runs the training pipeline.
- `prototypes/`: independent implementations, including the deployed person detector. Preserve them unless removal is explicitly requested.
- `deploy/microtrack/`: an incomplete overlay for a separate Go project.

## Development and checks

- Use a separate virtual environment. Do not alter the service environment for ordinary tests.
- Python: `python -m pip install -r requirements-test.txt`, then `python -m pytest -q`.
- Frontend: Node >=24.15.0, `npm --prefix tests ci`, then `npm --prefix tests test`.
- Forecast changes: `python tests/forecast_smoke.py` in an environment with requirements.txt. Use the small synthetic test rather than full production training.
- Do not send real notifications or call paid model APIs during routine checks.
- For stateful tests, set `COAP_ENV_FILE=/dev/null` and an absolute temporary `COAP_DATA_DIR` before imports. Test operation from an unrelated working directory.
- Preserve URLs, CSV schemas, JWT validation and gallery session behavior.
- Resolve new state paths through `runtime_path()`. The bot and alerter must share their database, lock and cooldown files.
- Stop all relevant consumers before moving database or lock files.
- Root launchers are deployment interfaces. The ignored host-local `static` / `flask_app` aliases preserve legacy nginx/service paths; create them with `python3 deploy/setup_compat_links.py` when needed. Do not remove working aliases during cleanup.
- Update the relevant documentation when behavior, configuration or paths change. Keep repository Markdown in English.

Never commit secrets, real measurements, subscriber databases, uploaded photos, runtime state or private backups. An ignored file is not disposable. Do not rewrite history or publish changes without a task that authorizes it.
