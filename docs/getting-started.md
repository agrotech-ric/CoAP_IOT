# Getting started

## Requirements

Use Python 3.11+ on Linux for the main server. File locking uses `fcntl`; deployment examples use systemd. Frontend tests require Node >=24.15.0. Camera processing also needs FFmpeg and its own Python dependencies.

Run commands from the repository root unless stated otherwise. Keep a development environment separate from the virtual environment used by installed services.

## Run the regression tests

These tests use temporary state and mock external calls. Devices, MicroTrack and real API credentials are not required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt
.venv/bin/python -m pytest -q
```

For frontend and ML checks, see [testing](../tests/README.md).

## Start a local dashboard

Create a separate application environment and install the full dependency list. This includes TensorFlow and is heavier than the test setup.

```bash
python3 -m venv /tmp/coap-app-venv
/tmp/coap-app-venv/bin/python -m pip install -r requirements.txt
/tmp/coap-app-venv/bin/python -m pip install --no-deps -e .
```

Create a private environment file outside the repository. Generate independent random values of at least 32 characters for `FLASK_SECRET_KEY` and `JWT_SECRET`; never use sample strings as production secrets. To generate a value locally:

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

The private file needs the two keys. Add `PHOTO_GALLERY_PASSWORD`, `PHOTO_UPLOAD_TOKEN` and other integration settings only when using those features. See [`.env.example`](../.env.example) for variable names.

```bash
export COAP_ENV_FILE=/absolute/path/to/private/runtime.env
export COAP_DATA_DIR=/absolute/path/to/development-runtime
/tmp/coap-app-venv/bin/python -m gunicorn --workers 1 --bind 127.0.0.1:15050 CoAP_server:app
```

Open `http://127.0.0.1:15050/`. The dashboard requires a JWT. For normal login, run the separate MicroTrack service and configure the same `JWT_SECRET` in both services. A fresh runtime directory has no real measurements. The browser's `?demo=1` option uses generated readings, but does not bypass authentication.

An isolated UI preview can use a short-lived, locally signed development token. This is a development shortcut, not a replacement for MicroTrack login. Do this only with your own development key and local instance:

```python
import datetime
import os
import jwt
from dotenv import load_dotenv

load_dotenv(os.environ["COAP_ENV_FILE"])
token = jwt.encode(
    {
        "userID": "local-preview",
        "role": "user",
        "exp": datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10),
    },
    os.environ["JWT_SECRET"],
    algorithm="HS256",
)
# In this local page's browser console:
# localStorage.setItem("jwtToken", "<the locally generated token>")
# location.href = "/?demo=1"
```

The snippet leaves `token` in the Python session; do not commit or share its value. Gallery login is separate and uses Secure cookies: use HTTPS, or an appropriate local HTTPS reverse proxy, to test the full browser flow.

## Configuration

| Variable | Purpose / default |
|---|---|
| `COAP_ENV_FILE` | Private environment file; defaults to `~/.config/coap-iot/runtime.env` |
| `COAP_DATA_DIR` | Absolute state directory; defaults to `<checkout>/runtime` |
| `FLASK_SECRET_KEY` | Independent Flask session-signing key |
| `JWT_SECRET` | HS256 signing key shared with MicroTrack |
| `PHOTO_UPLOAD_TOKEN` | Write-only gallery upload key |
| `PHOTO_GALLERY_PASSWORD` | Gallery viewing password; no default |
| `PHOTO_UPLOAD_DIR` | Overrides `runtime/uploads/photos` |
| `COAP_PHOTO_ENV_FILE` | Uploader environment file; defaults to `<checkout>/.photo-upload.env` |
| `PHOTO_UPLOAD_URL` | Uploader destination; can also be set with `--url` |
| `SYSTEM_PROMPT_FILE` | Overrides `coap_iot/resources/system_prompt.txt` |
| `UPSTREAM_API_URL` | MicroTrack base URL; defaults to `http://127.0.0.1:8080` |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` | Chat provider settings |
| `BOT_TOKEN`, `ALERTER_EMAIL`, `ALERTER_PASSWORD` | Notification credentials |
| `LAT`, `LON` | Optional weather coordinates |
| `ENABLE_FORECAST_WORKER` | Optional embedded scheduler; keep `0` when using the systemd timer |

## Other components

The full MicroTrack source and MongoDB are separate from this repository. `deploy/microtrack/` is only an integration overlay. MediaMTX is also a separate deployment.

Camera, detector and uploader dependency lists are provided in their own directories. The retained prototypes may use conflicting ports or shared data paths; use a separate `COAP_DATA_DIR` and check their configuration before starting them. Do not start a second production bot, alerter or RTMP publisher for testing.

See [deployment](../deploy/README.md) for the existing server installation, and [experiments](experiments/README.md) for individual setups.
