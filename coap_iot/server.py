#!/usr/bin/env python3
from flask import Flask, request,make_response,Response, jsonify, render_template, send_file, send_from_directory, session, url_for
import csv
import datetime
import os
from flask import send_file
from flask_cors import CORS
import requests
from collections import deque
from coap_iot.config import load_runtime_env, prepare_runtime, runtime_path, PROJECT_DIR as REPOSITORY_DIR, PACKAGE_DIR
from coap_iot.sensors import finite_number, validate_readings
import jwt
from coap_iot.chat import completeChat, ChatServiceError
import io
import zipfile
import json
import math
import random
import sys
import threading
import subprocess
import hmac
import fcntl
import tempfile
import uuid
from functools import wraps
from zoneinfo import ZoneInfo
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

load_runtime_env()
prepare_runtime()

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = os.getenv("FLASK_SECRET_KEY")
if not app.secret_key or len(app.secret_key) < 32:
    raise RuntimeError("Set an independent FLASK_SECRET_KEY of at least 32 characters")
JWT_SECRET = os.getenv("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    raise RuntimeError("Set JWT_SECRET shared with the authentication service")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
)

PROJECT_DIR = str(REPOSITORY_DIR)
PHOTO_UPLOAD_DIR = os.getenv(
    "PHOTO_UPLOAD_DIR",
    str(runtime_path("uploads", "photos")),
)
PHOTO_MAX_BYTES = 20 * 1024 * 1024
LOCAL_TIMEZONE = ZoneInfo("Asia/Almaty")
app.config["MAX_CONTENT_LENGTH"] = PHOTO_MAX_BYTES


@app.after_request
def security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    if (response.is_json or request.path.startswith(('/top-secret', '/photos'))):
        response.headers['Cache-Control'] = 'no-store'
    return response


@app.context_processor
def inject_app_base():
    return {"app_base": request.script_root or ""}


def _get_bearer_token():
    auth = request.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        return auth[7:].strip()
    return None


def _jwt_token_valid(token):
    if not token or len(token) > 8192:
        return False
    try:
        claims = jwt.decode(
            token, JWT_SECRET, algorithms=["HS256"],
            options={"require": ["exp", "userID", "role"]},
        )
        return (
            isinstance(claims["userID"], str) and bool(claims["userID"])
            and claims["role"] in ("admin", "user")
        )
    except (jwt.InvalidTokenError, TypeError, ValueError):
        return False


def require_jwt(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not _jwt_token_valid(_get_bearer_token()):
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


def require_photo_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        expected_token = os.getenv("PHOTO_UPLOAD_TOKEN", "").strip()
        if not expected_token:
            return jsonify({"error": "Photo upload is not configured"}), 503

        supplied_token = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(supplied_token, expected_token):
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated


def require_photo_gallery_access(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("photo_gallery_authenticated") is True:
            return f(*args, **kwargs)

        return jsonify({"error": "Unauthorized"}), 401
    return decorated


def _detect_photo_extension(header):
    if header.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return ".webp"
    return None


def _chat_json_response(payload: dict, status_code: int = 200) -> Response:
    """Всегда валидный JSON для /chat — обход сбоев jsonify на нестандартных типах."""
    try:
        body = json.dumps(payload, ensure_ascii=False, default=str)
    except (TypeError, ValueError) as ser_err:
        body = json.dumps(
            {
                "reply": None,
                "error": f"Ошибка сериализации ответа: {ser_err}",
            },
            ensure_ascii=False,
        )
        status_code = 500
    return Response(
        body,
        status=status_code,
        mimetype="application/json; charset=utf-8",
    )


@app.errorhandler(500)
def handle_500(e):
    # JSON вместо HTML-страницы Werkzeug (важно для fetch().json() на клиенте)
    print(f"HTTP 500 handler: {e!r}")
    return _chat_json_response(
        {
            "reply": None,
            "error": "Внутренняя ошибка сервера. Подробности — в консоли, где запущен Python.",
        },
        status_code=500,
    )


@app.errorhandler(413)
def handle_file_too_large(_error):
    return jsonify({
        "error": "Photo is too large",
        "max_bytes": PHOTO_MAX_BYTES,
    }), 413


# --------------- Forecast cache (module-level) ---------------
_forecast_cache = {
    'temperature': {'mtime': 0, 'first_ts': None, 'values': []},
    'humidity':    {'mtime': 0, 'first_ts': None, 'values': []},
}
_forecast_lock = threading.Lock()

def _read_forecast_csv(filepath, column):
    first_ts = None
    values = []
    try:
        with open(filepath, 'r', newline='') as f:
            reader = csv.DictReader(f)
            previous_ts = None
            for row in reader:
                val = finite_number(row.get(column))
                try:
                    timestamp = datetime.datetime.fromisoformat(row.get("timestamp", "").strip())
                except (ValueError, AttributeError):
                    return None, []
                if val is None:
                    return None, []
                if previous_ts is not None and (timestamp - previous_ts).total_seconds() != 6:
                    return None, []
                if first_ts is None:
                    first_ts = timestamp
                previous_ts = timestamp
                values.append(val)

    except Exception as e:
        print(f"Forecast cache read error ({filepath}): {e}")
    return first_ts, values

def get_cached_forecast(key, filepath, column):
    """Return (first_ts, [values]) from cache; reload only when file changes."""
    cache = _forecast_cache[key]
    try:
        info = os.stat(filepath)
        mtime = (info.st_mtime_ns, info.st_size, info.st_ino)
    except OSError:
        return None, []
    if mtime != cache['mtime']:
        first_ts, values = _read_forecast_csv(filepath, column)
        smoothed = _smooth_values(values, window=8) if values else []
        with _forecast_lock:
            cache['mtime'] = mtime
            cache['first_ts'] = first_ts
            cache['values'] = smoothed
    return cache['first_ts'], cache['values']


def _smooth_values(values, window=30):
    """Centered moving average to remove sensor/model noise."""
    n = len(values)
    if n < window:
        return values
    half = window // 2
    out = []
    for i in range(n):
        lo = max(0, i - half)
        hi = min(n, i + half + 1)
        out.append(sum(values[lo:hi]) / (hi - lo))
    return out

data_folder = str(runtime_path('measurements', 'box_data'))
# Ожидаемые устройства (ESP32)
EXPECTED_DEVICES = ["esp1", "esp_water_test"]

file_path = os.getenv("SYSTEM_PROMPT_FILE", str(PACKAGE_DIR / "resources" / "system_prompt.txt"))

with open(file_path, "r", encoding="utf-8") as f:
    SYSTEM_PROMPT_BASE = f.read()
lat = os.getenv("LAT")
lon = os.getenv("LON")
# Буфер для хранения временных данных от ESP
# sensor_data_buffer = {}
# buffer_lock = threading.Lock()  # Блокировка для работы с буфером





import time as _time

WEATHER_API_URL = (
    "https://api.open-meteo.com/v1/forecast"
    f"?latitude={lat}&longitude={lon}"
    "&current=temperature_2m,wind_speed_10m,wind_direction_10m,weathercode"
    "&wind_speed_unit=kmh&temperature_unit=celsius&timezone=auto"
) if lat and lon else None

_weather_cache = {"current": {}, "last_fetch": 0}
WEATHER_CACHE_TTL = 600  # 10 minutes

def get_cached_weather():
    """Returns cached weather data, refreshing from Open-Meteo at most once per WEATHER_CACHE_TTL."""
    now = _time.time()
    if now - _weather_cache["last_fetch"] < WEATHER_CACHE_TTL and _weather_cache["current"]:
        return _weather_cache["current"]

    if not WEATHER_API_URL:
        print("WEATHER: LAT/LON not configured, skipping weather fetch")
        return _weather_cache["current"]

    try:
        resp = requests.get(WEATHER_API_URL, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            _weather_cache["current"] = data.get("current", {})
            _weather_cache["last_fetch"] = now
            print(f"WEATHER: updated, temp={_weather_cache['current'].get('temperature_2m')}°C")
        else:
            print(f"WEATHER: API error {resp.status_code}")
    except requests.exceptions.RequestException as e:
        print(f"WEATHER: fetch failed — {e}")

    return _weather_cache["current"]

# Weather is fetched on demand, not during module import.


# Убедитесь, что папка существует
os.makedirs(runtime_path('measurements', 'box_data'), exist_ok=True)
os.makedirs(runtime_path('measurements', 'experiment'), exist_ok=True)
# Заголовки для CSV-файла
CSV_HEADERS = [
    "timestamp", "device_id",  # Изменено "device" на "device_id" для соответствия
    "soil1", "soil2", "soil3", "soil4", "soil5",
    "ph_level", "ec", "tds", "turbidity", "co2",
    "air_temperature",
    "air_humidity",
    "water_temperature",
    "light_level"
]

CSV_HEADERS_EXPERIMENT = [
    "timestamp", "device_id", "ph_level", "tds", "water_temperature", "consumption"
]

CORS(app, resources={r"/api/*": {"origins": "*"}})


def get_growbox_data_for_date(date_str=None):
    """
    Универсальная функция для получения данных.
    - Если date_str is None или 'now', возвращает последние данные за сегодня.
    - Если date_str - это дата 'YYYY-MM-DD', возвращает средние данные за этот день.
    Возвращает кортеж (dict_с_данными, is_historical_data)
    """

    # Функция для безопасного преобразования в float
    def safe_float(val, default=None):
        return finite_number(val, default)

    is_historical = False
    requested_date = date_str if date_str and date_str != 'now' else None
    if requested_date:
        datetime.date.fromisoformat(requested_date)

    # Определяем имя файла
    filename_date = requested_date or datetime.datetime.now().strftime("%Y-%m-%d")
    csv_filename = os.path.join(data_folder, f'{filename_date}.csv')

    if not os.path.isfile(csv_filename):
        print(f"Файл данных не найден: {csv_filename}")
        return None, requested_date is not None, requested_date

    try:
        with open(csv_filename, 'r', newline='') as csvfile:
            reader = csv.DictReader(csvfile)
            all_rows = list(reader)

        if not all_rows:
            return None, requested_date is not None, requested_date

        last_row_in_file = all_rows[-1]

        # Если это исторический запрос, считаем средние
        if requested_date:
            is_historical = True
            fields_to_average = [
                "soil1", "soil2", "soil3", "soil4", "soil5",
                "ph_level", "ec", "tds", "turbidity", "co2",
                "air_temperature", "air_humidity", "light_level", "water_temperature"
            ]
            data = {}
            for field in fields_to_average:
                readings = [safe_float(row.get(field)) for row in all_rows]
                readings = [value for value in readings if value is not None]
                data[field] = sum(readings) / len(readings) if readings else None
            # --- ВАЖНО: сохраняем реальный timestamp последнего замера за тот день ---
            data["timestamp"] = last_row_in_file.get("timestamp")

        # Если нужны последние данные за сегодня
        else:
            is_historical = False
            data = {key: safe_float(val) for key, val in last_row_in_file.items() if key != 'timestamp'}
            data["timestamp"] = last_row_in_file.get("timestamp")

        return data, is_historical, requested_date

    except Exception as e:
        print(f"Ошибка при чтении данных из {csv_filename}: {e}")
        return None, requested_date is not None, requested_date

UPSTREAM_API_URL = os.getenv('UPSTREAM_API_URL', 'http://127.0.0.1:8080').rstrip('/')
_PROXY_SKIP_HEADERS = frozenset({
    'host', 'x-forwarded-prefix', 'connection', 'content-length',
    'transfer-encoding', 'keep-alive', 'upgrade', 'proxy-authorization',
})


@app.route('/api/<path:path>', methods=['OPTIONS', 'GET', 'POST', 'PUT', 'DELETE'])
def proxy(path):
    # 1) Префлайт: отвечаем сами, без обхода на Go
    if request.method == 'OPTIONS':
        resp = make_response()
        resp.headers.update({
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization'
        })
        return resp

    # 2) Все остальные запросы проксируем на Go
    url = f'{UPSTREAM_API_URL}/{path}'
    upstream_headers = {
        k: v for k, v in request.headers
        if k.lower() not in _PROXY_SKIP_HEADERS
    }
    try:
        resp = requests.request(
            method=request.method,
            url=url,
            headers=upstream_headers,
            params=list(request.args.items(multi=True)),
            data=request.get_data(),
            timeout=(3.05, 20),
            allow_redirects=True,
        )
    except requests.Timeout:
        return jsonify({"error": "Authentication/API service timed out"}), 504
    except requests.RequestException:
        app.logger.warning("Upstream API unavailable")
        return jsonify({"error": "Authentication/API service unavailable"}), 502

    # 3) Убираем хиды, которые не нужны в браузеру
    excluded = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
    headers = [(k, v) for k, v in resp.raw.headers.items() if k.lower() not in excluded]

    # 4) Возвращаем ответ Go с кодом и телом
    return Response(resp.content, resp.status_code, headers)

def _append_sensor_row(filename, headers, row):
    with open(filename, 'a', newline='') as csvfile:
        fcntl.flock(csvfile.fileno(), fcntl.LOCK_EX)
        try:
            writer = csv.writer(csvfile)
            if os.fstat(csvfile.fileno()).st_size == 0:
                writer.writerow(headers)
            writer.writerow(row)
            csvfile.flush()
        finally:
            fcntl.flock(csvfile.fileno(), fcntl.LOCK_UN)


@app.route('/sensor/data', methods=['POST'])
def receive_sensor_data():
    try:
        try:
            data = validate_readings(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not data or "device_id" not in data:
            return jsonify({"error": "Invalid request format or missing device_id"}), 400

        device_id = data["device_id"]
        if device_id not in EXPECTED_DEVICES: # Проверка, что устройство ожидаемое
            return jsonify({"error": f"Unknown device: {device_id}"}), 400

        # Append atomically under a process-safe CSV lock.

        timestamp = datetime.datetime.now().isoformat()

        # Формируем строку CSV напрямую из полученных данных
        # Порядок должен соответствовать CSV_HEADERS
        row = [
            timestamp,
            data.get("device_id", ""),
            data.get("soil1", ""),
            data.get("soil2", ""),
            data.get("soil3", ""),
            data.get("soil4", ""),
            data.get("soil5", ""),
            data.get("ph_level", ""),
            data.get("ec", ""),
            data.get("tds", ""),
            data.get("turbidity", ""),
            data.get("co2", ""),
            data.get("temperature", ""),  # Будет записано в столбец 'air_temperature'
            data.get("humidity", ""),     # Будет записано в столбец 'air_humidity'
            data.get("water_temperature", ""),
            data.get("light_level", "")   # Пустое значение для 'light_level'
        ]

        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        csv_filename = str(runtime_path('measurements', 'box_data', f'{current_date}.csv'))

        _append_sensor_row(csv_filename, CSV_HEADERS, row)

        print(f"Записаны данные в {csv_filename}: {row}")

        return jsonify({"message": "Data stored successfully"}), 201

    except Exception as e:
        print(f"Ошибка при обработке данных датчика: {e}")
        return jsonify({"error": "Failed to process request"}), 500



@app.route('/photos', methods=['POST'])
@require_photo_api_key
def upload_photo():
    photo = request.files.get("photo")
    if photo is None:
        return jsonify({"error": "Missing multipart field 'photo'"}), 400
    if not photo.filename:
        return jsonify({"error": "Photo filename is empty"}), 400

    header = photo.stream.read(16)
    photo.stream.seek(0)
    extension = _detect_photo_extension(header)
    if extension is None:
        return jsonify({
            "error": "Unsupported image format",
            "allowed_formats": ["jpeg", "png", "webp"],
        }), 415

    device_id = secure_filename(request.form.get("device_id", "raspberry-pi"))
    if not device_id:
        device_id = "raspberry-pi"
    device_id = device_id[:64]

    now = datetime.datetime.now(datetime.timezone.utc)
    stored_name = (
        f"{device_id}_{now.strftime('%Y%m%dT%H%M%S_%fZ')}_"
        f"{uuid.uuid4().hex[:12]}{extension}"
    )
    os.makedirs(PHOTO_UPLOAD_DIR, mode=0o750, exist_ok=True)
    final_path = os.path.join(PHOTO_UPLOAD_DIR, stored_name)

    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            prefix=".upload-",
            dir=PHOTO_UPLOAD_DIR,
            delete=False,
        ) as temporary_file:
            temporary_path = temporary_file.name
            photo.save(temporary_file)
        os.replace(temporary_path, final_path)
    except OSError:
        if temporary_path:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
        app.logger.exception("Could not save uploaded photo")
        return jsonify({"error": "Could not save photo"}), 500

    size_bytes = os.path.getsize(final_path)
    app.logger.info(
        "Photo saved: device_id=%s filename=%s size=%s",
        device_id,
        stored_name,
        size_bytes,
    )
    return jsonify({
        "ok": True,
        "photo": {
            "id": os.path.splitext(stored_name)[0],
            "filename": stored_name,
            "device_id": device_id,
            "size_bytes": size_bytes,
            "uploaded_at": now.isoformat(),
        },
    }), 201


def _stored_photos():
    if not os.path.isdir(PHOTO_UPLOAD_DIR):
        return []

    photos = []
    for filename in os.listdir(PHOTO_UPLOAD_DIR):
        if not filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            continue
        path = os.path.join(PHOTO_UPLOAD_DIR, filename)
        if not os.path.isfile(path):
            continue

        stat = os.stat(path)
        uploaded_at = datetime.datetime.fromtimestamp(
            stat.st_mtime,
            tz=LOCAL_TIMEZONE,
        )
        photos.append({
            "filename": filename,
            "size_bytes": stat.st_size,
            "uploaded_at": uploaded_at,
        })
    return photos


@app.route('/photos/list', methods=['GET'])
@require_photo_gallery_access
def list_photos():
    requested_date = request.args.get("date", "").strip()
    if requested_date:
        try:
            datetime.date.fromisoformat(requested_date)
        except ValueError:
            return jsonify({"error": "Date must be in YYYY-MM-DD format"}), 400

    photos = _stored_photos()
    available_dates = sorted(
        {item["uploaded_at"].date().isoformat() for item in photos},
        reverse=True,
    )

    if not requested_date:
        requested_date = (
            available_dates[0]
            if available_dates
            else datetime.datetime.now(LOCAL_TIMEZONE).date().isoformat()
        )

    selected = [
        {
            "filename": item["filename"],
            "size_bytes": item["size_bytes"],
            "uploaded_at": item["uploaded_at"].isoformat(),
            "url": url_for("get_photo", filename=item["filename"]),
            "detail_url": url_for("photo_detail", filename=item["filename"]),
        }
        for item in photos
        if item["uploaded_at"].date().isoformat() == requested_date
    ]
    selected.sort(key=lambda item: item["uploaded_at"], reverse=True)

    return jsonify({
        "date": requested_date,
        "available_dates": available_dates,
        "photos": selected,
    })


@app.route('/photos/file/<path:filename>', methods=['GET'])
@require_photo_gallery_access
def get_photo(filename):
    return send_from_directory(PHOTO_UPLOAD_DIR, filename, conditional=True)


@app.route('/top-secret/photo/<path:filename>', methods=['GET'])
@require_photo_gallery_access
def photo_detail(filename):
    return render_template(
        "photo_detail.html",
        filename=filename,
        photo_url=url_for("get_photo", filename=filename),
        download_url=url_for("download_photo", filename=filename),
        gallery_url=url_for("photo_gallery"),
    )


@app.route('/photos/download/<path:filename>', methods=['GET'])
@require_photo_gallery_access
def download_photo(filename):
    return send_from_directory(
        PHOTO_UPLOAD_DIR,
        filename,
        as_attachment=True,
        download_name=filename,
    )


@app.route('/top-secret/login', methods=['POST'])
def photo_gallery_login():
    data = request.get_json(silent=True)
    expected_password = os.getenv("PHOTO_GALLERY_PASSWORD", "")
    if not expected_password:
        return jsonify({"error": "Gallery login is not configured"}), 503
    if not isinstance(data, dict) or not isinstance(data.get("password"), str):
        return jsonify({"error": "Password must be a string"}), 400
    supplied_password = data["password"]
    if not hmac.compare_digest(supplied_password.encode(), expected_password.encode()):
        return jsonify({"error": "Неверный пароль"}), 401

    session.clear()
    session["photo_gallery_authenticated"] = True
    session.permanent = False
    return jsonify({"ok": True})


@app.route('/top-secret/logout', methods=['POST'])
def photo_gallery_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route('/top-secret', methods=['GET'])
def photo_gallery():
    return render_template('top_secret_gallery.html')


@app.route('/sensor/data_experiment', methods=['POST'])
def receive_sensor_data_experiment():
    try:
        try:
            data = validate_readings(request.get_json(silent=True))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not data or "device_id" not in data:
            return jsonify({"error": "Invalid request format or missing device_id"}), 400

        device_id = data["device_id"]
        if device_id not in EXPECTED_DEVICES:
            return jsonify({"error": f"Unknown device: {device_id}"}), 400

        timestamp = datetime.datetime.now().isoformat()

        row = [
            timestamp,
            data.get("device_id", ""),
            data.get("ph_level", ""),
            data.get("tds", ""),
            data.get("water_temperature", ""),
            data.get("consumption", ""),
        ]

        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        csv_filename = str(runtime_path('measurements', 'experiment', f'{current_date}.csv'))

        _append_sensor_row(csv_filename, CSV_HEADERS_EXPERIMENT, row)

        print(f"Записаны данные в {csv_filename}: {row}")

        return jsonify({"message": "Data stored successfully"}), 201

    except Exception as e:
        print(f"Ошибка при обработке данных датчика (эксперимент): {e}")
        return jsonify({"error": "Failed to process request"}), 500

@app.route('/download/experiment_archive')
def download_experiment_archive():
    """
    Создает ZIP-архив со всеми файлами из папки 'experiment'
    и отдает его для скачивания.
    """
    experiment_folder = str(runtime_path('measurements', 'experiment'))

    # 1. Проверяем, существует ли папка
    if not os.path.isdir(experiment_folder):
        return jsonify({"error": "Папка с данными эксперимента не найдена."}), 404

    # 2. Создаем "файл" в оперативной памяти
    memory_file = io.BytesIO()

    # 3. Создаем ZIP-архив в этом файле в памяти
    with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Проходимся по всем файлам в папке experiment
        for filename in os.listdir(experiment_folder):
            file_path = os.path.join(experiment_folder, filename)
            # Добавляем файл в архив. `arcname=filename` убирает путь 'experiment/' внутри архива.
            if os.path.isfile(file_path):
                zf.write(file_path, arcname=filename)

    # 4. Перемещаем "курсор" в начало файла в памяти, чтобы Flask мог его прочитать
    memory_file.seek(0)

    # 5. Генерируем уникальное имя для скачиваемого файла
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_name = f'experiment_data_{timestamp}.zip'

    # 6. Отправляем файл пользователю
    return send_file(
        memory_file,
        download_name=archive_name,
        as_attachment=True,
        mimetype='application/zip'
    )

@app.route('/update', methods=['GET'])
def check_update():
    try:
        with open(REPOSITORY_DIR / "firmware" / "status.txt", "r") as file:
            status = file.read().strip()
            if status == "1":
                return jsonify({"update_available": True}), 200
            else:
                return jsonify({"update_available": False}), 200
    except FileNotFoundError:
        return jsonify({"update_available": False}), 200

@app.route('/firmware1', methods=['GET'])
def get_firmware1():
    # Укажите путь к файлу прошивки
    firmware_path = str(REPOSITORY_DIR / "firmware" / "binaries" / "BlackBoxCloud.ino.bin")

    try:
        # Отправляем файл клиенту
        return send_file(firmware_path, as_attachment=True)
    except Exception as e:
        # Обработка ошибок, если файл не найден или произошла другая ошибка
        print(f"Ошибка при отправке файла: {e}")
        return jsonify({"error": "Failed to send firmware file"}), 500

@app.route('/firmware2', methods=['GET'])
def get_firmware2():
    # Укажите путь к файлу прошивки
    firmware_path = str(REPOSITORY_DIR / "firmware" / "binaries" / "soil_humi_temp.ino.bin")

    try:
        # Отправляем файл клиенту
        return send_file(firmware_path, as_attachment=True)
    except Exception as e:
        # Обработка ошибок, если файл не найден или произошла другая ошибка
        print(f"Ошибка при отправке файла: {e}")
        return jsonify({"error": "Failed to send firmware file"}), 500


@app.route('/firmwareexperiment', methods=['GET'])
def get_firmware_experiment():
    firmware_path = str(REPOSITORY_DIR / "firmware" / "binaries" / "soil_humi_temp.ino.bin")

    try:
        # Отправляем файл клиенту
        return send_file(firmware_path, as_attachment=True)
    except Exception as e:
        # Обработка ошибок, если файл не найден или произошла другая ошибка
        print(f"Ошибка при отправке файла: {e}")
        return jsonify({"error": "Failed to send firmware file"}), 500

@app.route('/firmware/status', methods=['GET'])
def get_firmware_status():
    print("Succesfull")
    return jsonify({"message": True}), 200

@app.route('/')
def dashboard_home():
    return render_template('new_dashboard(stream).html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/dashboard-new')
def new_dashboard():
    return render_template('new_dashboard(stream).html')


def _sim_noise(seed, noise):
    """Deterministic jitter: same second always produces the same offset."""
    rng = random.Random(seed)
    return rng.uniform(-noise, noise)

def _generate_simulated_data():
    """Generate realistic growbox sensor data for demo purposes.

    Base values drift on multi-hour sine periods.  Noise is seeded by
    the rounded timestamp so the same 30-s slot always returns the same
    value — no flicker between 5-s polling cycles.
    """
    now = datetime.datetime.now()
    t = now.timestamp()
    t_slot = int(t // 5) * 5  # quantise to 5-s slots for card values

    def _stable(base, noise, key_salt=0):
        return round(base + _sim_noise(t_slot + key_salt, noise), 2)

    # --- base levels (drift over hours, virtually constant within 5 min) ---
    temp_base   = 25.5 + 0.8 * math.sin(t / 7200)
    hum_base    = 58.0 + 3.0 * math.sin(t / 9000 + 1)
    co2_base    = 480  + 30  * math.sin(t / 10800 + 2)
    ec_base     = 1.25 + 0.1 * math.sin(t / 14400 + 3)
    tds_base    = 520  + 10  * math.sin(t / 14400 + 3)
    turb_base   = 22   + 3   * math.sin(t / 18000 + 4)
    ph_base     = 6.2  + 0.1 * math.sin(t / 21600)
    light_base  = 3200 + 800 * math.sin(t / 43200 + 5)
    wtemp_base  = 22.5 + 0.4 * math.sin(t / 10800 + 6)

    # --- time-series: 30 min window, thin by timestamp interval ---
    SIM_THIN_SEC = 90
    SIM_RECENT_SEC = 30
    SIM_STEP = 6
    SIM_RAW = 300
    points = []
    last_kept = None
    for i in range(SIM_RAW):
        pt_time = now - datetime.timedelta(seconds=(SIM_RAW - 1 - i) * SIM_STEP)
        secs_ago = (now - pt_time).total_seconds()
        if secs_ago <= SIM_RECENT_SEC:
            keep = True
        elif last_kept is None or (pt_time - last_kept).total_seconds() >= SIM_THIN_SEC:
            keep = True
        else:
            keep = False
        if keep:
            slot = int(pt_time.timestamp() // SIM_STEP) * SIM_STEP
            points.append({
                "timestamp":       pt_time.isoformat(),
                "air_temperature": round(temp_base + _sim_noise(slot + 1, 0.08), 2),
                "air_humidity":    round(hum_base  + _sim_noise(slot + 2, 0.15), 2),
                "co2":             round(co2_base  + _sim_noise(slot + 3, 2),    1),
                "ec":              round(ec_base   + _sim_noise(slot + 4, 0.01), 3),
                "tds":             round(tds_base  + _sim_noise(slot + 5, 0.5),  1),
                "turbidity":       round(turb_base + _sim_noise(slot + 6, 0.3),  1),
            })
            last_kept = pt_time

    last = points[-1]
    today_str = now.strftime("%Y-%m-%d")

    weather = get_cached_weather()

    return jsonify({
        "soil1": _stable(72, 0.4, 10), "soil2": _stable(68, 0.4, 11),
        "soil3": _stable(75, 0.4, 12), "soil4": _stable(70, 0.4, 13),
        "soil5": _stable(65, 0.4, 14),
        "ph_level":          _stable(ph_base, 0.01, 20),
        "ec":                last["ec"],
        "tds":               last["tds"],
        "turbidity":         last["turbidity"],
        "co2":               last["co2"],
        "air_temperature":   last["air_temperature"],
        "air_humidity":      last["air_humidity"],
        "light_level":       _stable(light_base, 3, 30),
        "water_temperature": _stable(wtemp_base, 0.05, 40),

        "humidity_data":    [{"timestamp": p["timestamp"], "air_humidity": p["air_humidity"]} for p in points],
        "temperature_data": [{"timestamp": p["timestamp"], "air_temperature": p["air_temperature"]} for p in points],
        "co2_data":         [{"timestamp": p["timestamp"], "co2": p["co2"]} for p in points],
        "ec_data":          [{"timestamp": p["timestamp"], "ec": p["ec"]} for p in points],
        "tds_data":         [{"timestamp": p["timestamp"], "tds": p["tds"]} for p in points],
        "turbidity_data":   [{"timestamp": p["timestamp"], "turbidity": p["turbidity"]} for p in points],

        "weather_temp":                weather.get("temperature_2m"),
        "temperature_data_prediction": None,
        "humidity_data_prediction":    None,
        "history_data":                [today_str]
    })

@app.route('/data')
@require_jwt
def get_data():
    if request.args.get('simulate') == '1':
        return _generate_simulated_data()

    data_folder = str(runtime_path('measurements', 'box_data'))

    current = get_cached_weather()

    current_date = datetime.datetime.now().strftime("%Y-%m-%d")
    csv_filename = f'{data_folder}/{current_date}.csv'

    # --- ИСПРАВЛЕНИЕ НАЧИНАЕТСЯ ЗДЕСЬ ---

    # Инициализируем пустые списки по умолчанию
    humidity_data = []
    temperature_data = []
    co2_data = []
    turbidity_data = []
    ec_data = []
    tds_data = []

    # Инициализируем last_row нулями на случай отсутствия файла
    last_row = {
        "soil1": None, "soil2": None, "soil3": None, "soil4": None, "soil5": None,
        "ph_level": None, "ec": None, "tds": None, "turbidity": None, "co2": None,
        "air_temperature": None, "air_humidity": None, "light_level": None,
        "water_temperature": None,
        "timestamp": datetime.datetime.now().isoformat()
    }

    # Время для синхронизации прогноза (по дефолту - сейчас)
    last_ts_dt = datetime.datetime.now()

    # Проверяем, существует ли файл
    if os.path.isfile(csv_filename):
        try:
            with open(csv_filename, 'r') as csvfile:
                reader = csv.DictReader(csvfile)
                last_rows = deque(reader, maxlen=300)

            if last_rows:
                all_rows = list(last_rows)
                last_row = all_rows[-1]

                THIN_INTERVAL = 90
                RECENT_SEC = 30
                now_dt = datetime.datetime.now()

                display_rows = []
                last_kept_ts = None
                for row in all_rows:
                    try:
                        ts = datetime.datetime.fromisoformat(row["timestamp"])
                    except (ValueError, KeyError):
                        continue
                    secs_ago = (now_dt - ts).total_seconds()
                    if secs_ago <= RECENT_SEC:
                        display_rows.append(row)
                    elif last_kept_ts is None or (ts - last_kept_ts).total_seconds() >= THIN_INTERVAL:
                        display_rows.append(row)
                        last_kept_ts = ts

                humidity_data = [
                    {"timestamp": row["timestamp"],
                     "air_humidity": finite_number(row.get("air_humidity"))}
                    for row in display_rows
                ]
                temperature_data = [
                    {"timestamp": row["timestamp"],
                     "air_temperature": finite_number(row.get("air_temperature"))}
                    for row in display_rows
                ]
                co2_data = [
                    {"timestamp": row["timestamp"], "co2": finite_number(row.get("co2"))}
                    for row in display_rows
                ]
                turbidity_data = [
                    {"timestamp": row["timestamp"], "turbidity": finite_number(row.get("turbidity"))}
                    for row in display_rows
                ]
                ec_data = []
                tds_data = []
                for row in display_rows:
                    ts = row["timestamp"]
                    ec_v = finite_number(row.get("ec"))
                    tds_v = finite_number(row.get("tds"))
                    ec_data.append({"timestamp": ts, "ec": ec_v})
                    tds_data.append({"timestamp": ts, "tds": tds_v})

                # Обновляем время последнего замера для корректной стыковки прогноза
                last_timestamp = last_row["timestamp"]
                try:
                    last_ts_dt = datetime.datetime.fromisoformat(last_timestamp)
                except ValueError:
                    pass
        except Exception as e:
            print(f"Ошибка чтения основного CSV: {e}")
            # При ошибке last_row останется дефолтным (нулевым)

    # --- Обработка прогнозов (Forecast) ---
    FORECAST_STEP_SEC = 6
    FORECAST_RAW_PTS  = 50
    FORECAST_THIN     = 3

    def _sliding_forecast(first_ts, values, last_real_dt, last_real_val,
                          step_sec, raw_count, thin, key_name):
        if not values or first_ts is None or last_real_val is None:
            return []
        now = datetime.datetime.now(first_ts.tzinfo)
        cutoff = max(last_real_dt, now)
        offset = max(0, math.floor((cutoff - first_ts).total_seconds() / step_sec) + 1)
        if offset >= len(values):
            return []
        return [
            {"timestamp": (first_ts + datetime.timedelta(seconds=step_sec * idx)).isoformat(),
             key_name: round(values[idx], 2)}
            for idx in range(offset, min(offset + raw_count, len(values)), thin)
        ]

    temp_first_ts, temp_values = get_cached_forecast(
        'temperature', str(runtime_path('forecasts', 'forecast_temperature.csv')), 'air_temperature')
    hum_first_ts, hum_values = get_cached_forecast(
        'humidity', str(runtime_path('forecasts', 'forecast_humidity.csv')), 'air_humidity')

    last_temp_val = None
    last_hum_val  = None
    try:
        last_temp_val = finite_number(last_row.get("air_temperature"))
        last_hum_val = finite_number(last_row.get("air_humidity"))
    except (ValueError, TypeError):
        pass

    forecast_data_temp = _sliding_forecast(
        temp_first_ts, temp_values, last_ts_dt, last_temp_val,
        FORECAST_STEP_SEC, FORECAST_RAW_PTS, FORECAST_THIN, 'forecast_temperature')
    forecast_data_hum  = _sliding_forecast(
        hum_first_ts, hum_values, last_ts_dt, last_hum_val,
        FORECAST_STEP_SEC, FORECAST_RAW_PTS, FORECAST_THIN, 'forecast_humidity')

    # Получение списка доступных дат
    available_dates = []
    if os.path.isdir(data_folder):
        for fname in os.listdir(data_folder):
            if fname.lower().endswith('.csv'):
                date_part = fname[:-4]
                try:
                    datetime.datetime.strptime(date_part, '%Y-%m-%d')
                    available_dates.append(date_part)
                except ValueError:
                    continue
        available_dates.sort(reverse=True)
        available_dates = available_dates[:10]

    # Формируем итоговый ответ
    def get_val(row, key):
        return finite_number(row.get(key))

    snap_ts = last_row.get("timestamp") or datetime.datetime.now().isoformat()
    ec_snap, tds_snap = get_val(last_row, "ec"), get_val(last_row, "tds")

    data = {
        "soil1": get_val(last_row, "soil1"),
        "soil2": get_val(last_row, "soil2"),
        "soil3": get_val(last_row, "soil3"),
        "soil4": get_val(last_row, "soil4"),
        "soil5": get_val(last_row, "soil5"),
        "ph_level": get_val(last_row, "ph_level"),
        "ec": ec_snap,
        "tds": tds_snap,
        "turbidity": get_val(last_row, "turbidity"),
        "co2": get_val(last_row, "co2"),
        "air_temperature": get_val(last_row, "air_temperature"),
        "air_humidity": get_val(last_row, "air_humidity"),
        "light_level": get_val(last_row, "light_level"),
        "water_temperature": get_val(last_row, "water_temperature"),

        "humidity_data": humidity_data,
        "temperature_data": temperature_data,
        "co2_data": co2_data,
        "turbidity_data": turbidity_data,
        "ec_data": ec_data,
        "tds_data": tds_data,

        # Погода вернется даже если CSV нет
        "weather_temp": current.get("temperature_2m"),

        "temperature_data_prediction": forecast_data_temp,
        "humidity_data_prediction": forecast_data_hum,
        "history_data": available_dates
    }

    return jsonify(data)
@app.route('/data_by_date')
@require_jwt
def data_by_date():
    # Получаем параметр date в формате YYYY-MM-DD
    date_str = request.args.get('date')
    if not date_str:
        return jsonify({"error": "Параметр 'date' обязателен (формат YYYY-MM-DD)"}), 400

    # Проверяем корректность формата даты
    try:
        datetime.datetime.strptime(date_str, '%Y-%m-%d')
    except ValueError:
        return jsonify({"error": f"Неверный формат даты: {date_str}. Ожидается YYYY-MM-DD."}), 400

    # Формируем имя CSV-файла для запрошенной даты
    csv_filename = os.path.join(data_folder, f'{date_str}.csv')
    if not os.path.isfile(csv_filename):
        return jsonify({"error": f"Нет данных за дату {date_str}"}), 404

    current_weather = get_cached_weather()

    # Читаем все строки CSV-файла, чтобы посчитать средние значения и выполнить сэмплинг
    with open(csv_filename, 'r', newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        all_rows = list(reader)

    if not all_rows:
        return jsonify({"error": "Файл пустой или некорректный формат"}), 404

    def safe_float(val):
        return finite_number(val)

    fields_to_average = [
        "soil1", "soil2", "soil3", "soil4", "soil5",
        "ph_level", "air_temperature", "air_humidity", "light_level"
    ]
    averages = {}
    for field in fields_to_average:
        readings = [finite_number(row.get(field)) for row in all_rows]
        readings = [value for value in readings if value is not None]
        averages[field] = sum(readings) / len(readings) if readings else None

    # Вместо последних 10 строк: делаем выборку из 10 строк с равным шагом
    N = len(all_rows)
    step = max(1, N // 10)  # шаг по количеству строк
    sampled_rows = []
    for i in range(10):
        idx = i * step
        if idx >= N:
            idx = N - 1
        sampled_rows.append(all_rows[idx])

    # Собираем time-series данные из sampled_rows
    humidity_data = [
        {
            "timestamp": row["timestamp"],
            "air_humidity": safe_float(row.get("air_humidity"))
        }
        for row in sampled_rows
    ]

    temperature_data = [
        {
            "timestamp": row["timestamp"],
            "air_temperature": safe_float(row.get("air_temperature"))
        }
        for row in sampled_rows
    ]

    co2_data = [
        {
            "timestamp": row["timestamp"],
            "co2": safe_float(row.get("co2"))
        }
        for row in sampled_rows
    ]

    turbidity_data = [
        {
            "timestamp": row["timestamp"],
            "turbidity": safe_float(row.get("turbidity"))
        }
        for row in sampled_rows
    ]

    ec_data = []
    tds_data = []
    for row in sampled_rows:
        ts = row["timestamp"]
        ec_v = finite_number(row.get("ec"))
        tds_v = finite_number(row.get("tds"))
        ec_data.append({"timestamp": ts, "ec": ec_v})
        tds_data.append({"timestamp": ts, "tds": tds_v})

    # Последняя строка для окончательных значений co2, turbidity, ec и tds
    last_row = all_rows[-1]

    max_dates = 5  # например, возвращаем 5 самых свежих дат из папки box_data
    # -------------------------------

    # Собираем список CSV-файлов из папки box_data
    box_data_folder = str(runtime_path('measurements', 'box_data'))
    available_dates = []
    if os.path.isdir(box_data_folder):
        for fname in os.listdir(box_data_folder):
            if fname.lower().endswith('.csv'):
                date_part = fname[:-4]  # отбросить ".csv"
                try:
                    # Убедиться, что имя файла — это YYYY-MM-DD
                    datetime.datetime.strptime(date_part, '%Y-%m-%d')
                    available_dates.append(date_part)
                except ValueError:
                    continue
        # Сортируем по убыванию (чтобы первыми шли самые новые)
        available_dates.sort(reverse=True)
        # Теперь делаем срез по нужному количеству
        available_dates = available_dates[:max_dates]
    else:
        available_dates = []

    hist_snap_ts = last_row.get("timestamp") or f"{date_str}T23:55:00"
    ec_hist = finite_number(last_row.get("ec"))
    tds_hist = finite_number(last_row.get("tds"))

    result = {
        "soil1": averages["soil1"],
        "soil2": averages["soil2"],
        "soil3": averages["soil3"],
        "soil4": averages["soil4"],
        "soil5": averages["soil5"],
        "ph_level": averages["ph_level"],
        "air_temperature": averages["air_temperature"],
        "air_humidity": averages["air_humidity"],
        "light_level": averages["light_level"],

        "co2": safe_float(last_row.get("co2", 0)),
        "turbidity": safe_float(last_row.get("turbidity", 0)),
        "ec": ec_hist,
        "tds": tds_hist,

        # Time-series данные (сэмплированные 10 точек)
        "humidity_data": humidity_data,
        "temperature_data": temperature_data,
        "co2_data": co2_data,
        "turbidity_data": turbidity_data,
        "ec_data": ec_data,
        "tds_data": tds_data,

        "weather_temp": current_weather.get("temperature_2m"),

        # Прогнозные данные заменяем на None (null в JSON)
        "temperature_data_prediction": None,
        "humidity_data_prediction": None,

        # История доступных дат (последние 5)
        "history_data": available_dates
    }

    return jsonify(result), 200
@app.route('/monitor')
def monitor():
    # The page shell contains no measurements; authenticated JS fetches them.
    return render_template('monitor.html', data={})


@app.route('/monitor-data')
@require_jwt
def monitor_data():
    current_date = datetime.datetime.now().strftime("%Y-%m-%d")
    csv_filename = f'{data_folder}/{current_date}.csv'

    if not os.path.isfile(csv_filename):
        return jsonify({"error": "No data available"}), 404

    last_row = None
    with open(csv_filename, 'r') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            last_row = row

    if last_row is None:
        return jsonify({"error": "No data available"}), 404

    return jsonify(last_row)

@app.route('/data-status')
def data_status():
    return jsonify({"message": True})

@app.route('/login')
def login_page():
    return render_template('login_page.html')

@app.route('/journal')
def journal_form():
    return render_template('journal_form.html')

@app.route('/history/')
def journal_history():
    return render_template('journal_history.html')


@app.route('/experiment/latest')
def view_experiment_data():
    """
    Отображает страницу для выбора CSV файла из папки 'experiment'
    и просмотра его последних 50 строк.
    """
    # --- НАСТРОЙКИ ---
    experiment_folder = str(runtime_path('measurements', 'experiment'))
    lines_per_file = 50  # Теперь читаем 50 строк
    # -------------------

    # Проверяем, существует ли папка
    if not os.path.isdir(experiment_folder):
        return "Ошибка: Папка 'experiment' не найдена.", 404

    # 1. Получаем список всех CSV файлов и сортируем их (новые сверху)
    try:
        all_files = [f for f in os.listdir(experiment_folder) if f.endswith('.csv')]
        all_files.sort(reverse=True)
    except Exception as e:
        return f"Ошибка при чтении содержимого папки 'experiment': {e}", 500

    # 2. Проверяем, какой файл выбрал пользователь (из URL параметра ?file=...)
    selected_file_name = request.args.get('file')
    selected_file_data = None

    # 3. Если пользователь выбрал существующий файл, читаем его
    if selected_file_name and selected_file_name in all_files:
        file_path = os.path.join(experiment_folder, selected_file_name)
        try:
            with open(file_path, 'r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                last_lines = list(deque(reader, maxlen=lines_per_file))

                if last_lines:
                    header = list(last_lines[0].keys())
                    # Собираем данные только для выбранного файла
                    selected_file_data = {
                        'header': header,
                        'rows': last_lines
                    }
        except Exception as e:
            print(f"Не удалось прочитать файл {selected_file_name}: {e}")
            # Можно добавить сообщение об ошибке для пользователя
            pass

    # 4. Передаем в шаблон:
    #    - весь список файлов для выпадающего меню
    #    - имя выбранного файла (чтобы меню знало, какой пункт активен)
    #    - данные из выбранного файла для отображения таблицы (или None)
    return render_template(
        'latest_experiment.html',
        all_files=all_files,
        selected_file_name=selected_file_name,
        selected_file_data=selected_file_data
    )
def _normalize_chat_history(raw_history):
    """Оставляем только пары role/content (строки) для Gemini."""
    if not isinstance(raw_history, list):
        return []
    out = []
    for item in raw_history[-10:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant"):
            continue
        if content is None:
            continue
        out.append({"role": str(role), "content": str(content)})
    return out


@app.route('/chat', methods=['POST'])
@require_jwt
def chat():
    try:
        data = request.get_json(silent=True) or {}
        user_input = data.get("message") or ""
        if not isinstance(user_input, str):
            user_input = str(user_input)
        user_input = user_input.strip()
        history = _normalize_chat_history(data.get("history"))
        date_context = data.get("date_context")
        # --- Получаем timestamp от клиента ---
        last_context_timestamp = data.get("last_context_timestamp")

        if not user_input:
            return jsonify({"error": "Empty message"}), 400

        # 1. Получаем данные
        current_data, is_historical, requested_date = get_growbox_data_for_date(date_context)

        # 2. Формируем контекстный блок с ЖЕСТКИМИ РАЗДЕЛИТЕЛЯМИ
        current_request_time = datetime.datetime.now().isoformat(timespec='seconds')

        # Начинаем блок
        data_context_block = "\n<CURRENT_DATA>\n"
        data_context_block += f"info: Текущее время запроса: {current_request_time}\n"

        if current_data:
            data_header = "type: Средние показатели за день" if is_historical else "type: Текущие показатели"
            real_timestamp = current_data.get("timestamp", "неизвестно")

            data_context_block += f"{data_header}\n"
            data_context_block += f"timestamp: {real_timestamp}\n\n"

            def _sf(key, fmt=".1f"):
                try:
                    return f"{float(current_data.get(key)):{fmt}}"
                except (ValueError, TypeError):
                    return "N/A"

            data_context_block += f"air_temperature: {_sf('air_temperature')}\n"
            data_context_block += f"air_humidity: {_sf('air_humidity')}\n"
            data_context_block += f"co2: {_sf('co2', '.0f')}\n"
            data_context_block += f"light_level: {_sf('light_level', '.0f')}\n"
            data_context_block += f"soil_moisture: {_sf('soil1','.0f')}, {_sf('soil2','.0f')}, {_sf('soil3','.0f')}, {_sf('soil4','.0f')}, {_sf('soil5','.0f')}\n"
            data_context_block += f"ph_level: {_sf('ph_level', '.2f')}\n"
            data_context_block += f"ec: {_sf('ec', '.2f')}\n"
            data_context_block += f"tds: {_sf('tds', '.0f')}\n"
            data_context_block += f"turbidity: {_sf('turbidity', '.0f')}\n"
            data_context_block += f"water_temperature: {_sf('water_temperature', '.0f')}\n"

        else:
            date_info = f"за {requested_date}" if requested_date else "на текущий момент"
            data_context_block += f"status: Данные недоступны {date_info}."

        # Завершаем блок
        data_context_block += "\n</CURRENT_DATA>"
        greeting_instruction = ""
        new_timestamp_for_client = None

        if current_data:
            new_timestamp_for_client = current_data.get("timestamp")

            # Сравниваем timestamp'ы
            if new_timestamp_for_client != last_context_timestamp:
                # Контекст изменился!
                context_description = "средние данные за " + requested_date if is_historical else "текущие показатели"
                greeting_instruction = f"Всегда начинай свой ответ с фразы 'Анализирую {context_description}...'. Это приказ."
            else:
                # Контекст тот же.
                greeting_instruction = "Просто отвечай на вопрос пользователя без лишних вступлений. Не используй фразу 'Анализирую...'."

        # 4. Собираем финальный промпт (replace — безопаснее .format при лишних { } в файле промпта)
        final_system_prompt = SYSTEM_PROMPT_BASE.replace(
            "{GREETING_INSTRUCTION}", greeting_instruction
        )
        final_system_prompt += data_context_block  # Добавляем блок данных после правил

        # 5. Подготавливаем историю (нормализована в _normalize_chat_history)
        messages_to_send = [
            {"role": "system", "content": final_system_prompt}
        ]
        messages_to_send.extend(history)

        # 6. Вызываем чат-бота
        response_text = completeChat(prompt=user_input, history=messages_to_send)

        # --- ВОЗВРАЩАЕМ ОТВЕТ И НОВЫЙ TIMESTAMP КЛИЕНТУ ---
        return _chat_json_response(
            {
                "reply": response_text if isinstance(response_text, str) else str(response_text),
                "new_context_timestamp": new_timestamp_for_client,
            },
            status_code=200,
        )

    except ChatServiceError as exc:
        return _chat_json_response({"reply": None, "error": str(exc)}, status_code=exc.status_code)
    except Exception:
        app.logger.error("Could not process chat request")
        return _chat_json_response(
            {"reply": None, "error": "Не удалось обработать сообщение. Попробуйте ещё раз."},
            status_code=500,
        )

def get_latest_growbox_data():
    """
    Получает самые последние данные с датчиков из CSV-файла.
    Возвращает словарь с данными или None в случае ошибки.
    """
    current_date = datetime.datetime.now().strftime("%Y-%m-%d")
    csv_filename = str(runtime_path('measurements', 'box_data', f'{current_date}.csv'))

    if not os.path.isfile(csv_filename):
        print(f"Файл данных за сегодня ({csv_filename}) не найден.")
        return None

    try:
        with open(csv_filename, 'r') as csvfile:
            reader = csv.DictReader(csvfile)
            # Эффективно читаем только последнюю строку
            last_row = None
            for row in reader:
                last_row = row

        if not last_row:
            return None

        # Преобразуем данные в числа, обрабатывая возможные пустые значения
        data = {
            "soil1": float(last_row.get("soil1") or 0),
            "soil2": float(last_row.get("soil2") or 0),
            "soil3": float(last_row.get("soil3") or 0),
            "soil4": float(last_row.get("soil4") or 0),
            "soil5": float(last_row.get("soil5") or 0),
            "ph_level": float(last_row.get("ph_level") or 0),
            "ec": float(last_row.get("ec") or 0),
            "tds": float(last_row.get("tds") or 0),
            "turbidity": float(last_row.get("turbidity") or 0),
            "co2": float(last_row.get("co2") or 0),
            "air_temperature": float(last_row.get("air_temperature") or 0),
            "air_humidity": float(last_row.get("air_humidity") or 0),
            "light_level": float(last_row.get("light_level") or 0),
            "water_temperature": float(last_row.get("water_temperature") or 0),
            "timestamp": last_row.get("timestamp")
        }
        return data
    except Exception as e:
        print(f"Ошибка при чтении данных из CSV: {e}")
        return None

# --------------- Background forecast scheduler ---------------
FORECAST_INTERVAL_SEC = 30 * 60  # 30 minutes

def _forecast_worker():
    """Run forecast_script.py periodically in a background thread."""
    script = 'coap_iot.forecasting'
    while True:
        try:
            print(f"[Forecast] Запуск {datetime.datetime.now().isoformat()}")
            result = subprocess.run(
                [sys.executable, "-m", script],
                capture_output=True, text=True, timeout=300,
                cwd=PROJECT_DIR
            )
            if result.returncode == 0:
                print(f"[Forecast] OK: {result.stdout[-200:]}" if result.stdout else "[Forecast] OK")
            else:
                print(f"[Forecast] Ошибка (код {result.returncode}): {result.stderr[-300:]}")
        except subprocess.TimeoutExpired:
            print("[Forecast] Таймаут (>5 мин), пропуск")
        except Exception as e:
            print(f"[Forecast] Исключение: {e}")
        _time.sleep(FORECAST_INTERVAL_SEC)

if os.environ.get('ENABLE_FORECAST_WORKER') == '1':
    _forecast_thread = threading.Thread(target=_forecast_worker, daemon=True)
    _forecast_thread.start()


if __name__ == '__main__':
    is_debug_mode = os.environ.get("FLASK_ENV") == "development"
    if is_debug_mode:
        print("--- Запуск Flask в режиме ОТЛАДКИ (DEBUG) ---")
        app.run(host='0.0.0.0', port=5000, debug=True)
    else:
        # Важно: debug=False — при ошибках отдаётся JSON из errorhandler(500), а не HTML-трассировка
        print("--- Запуск Flask (production, debug=False) ---")
        app.run(host='0.0.0.0', port=5000, debug=False)
