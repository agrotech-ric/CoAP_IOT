#!/usr/bin/env python3
import os
import csv
import time
import datetime
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from collections import deque
import sqlite3
import fcntl
import json
import tempfile
import requests
from coap_iot.config import load_runtime_env, prepare_runtime, runtime_path


# STATE_FILE_TO_RESET = "last_alert_time.txt"
# if os.path.exists(STATE_FILE_TO_RESET):
#     try:
#         os.remove(STATE_FILE_TO_RESET)
#         print(f"Файл состояния '{STATE_FILE_TO_RESET}' удален. Кулдаун сброшен.")
#     except OSError as e:
#         print(f"Ошибка при удалении файла состояния: {e}")

load_runtime_env()
prepare_runtime()

# --- Конфигурация ---
SENDER_EMAIL = os.getenv("ALERTER_EMAIL")
SENDER_PASSWORD = os.getenv("ALERTER_PASSWORD")
TEMP_MIN = 23.0
TEMP_MAX = 30.0
HUMIDITY_MIN = 20.0
HUMIDITY_MAX = 40.0
CHECK_INTERVAL_SECONDS = 10
DATA_MAX_AGE_MINUTES = 15
ALERT_COOLDOWN_SECONDS = 60 * 120
BOT_TOKEN = os.getenv("BOT_TOKEN")
LAST_ALERT_STATE_FILE = str(runtime_path("state", "last_alert_time.txt"))
CHECK_LOCK_FILE = str(runtime_path("state", "alert_check.lock"))

DB_FILE = str(runtime_path("database", "telegram_users.db"))  # Убедитесь, что имя совпадает


# --- Функции ---
def send_alert_email(subject, body, due=lambda recipient: True):
    """Return {recipient: delivered}; absence of recipients is not a delivery."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            recipients = [row[0] for row in conn.execute(
                "SELECT email FROM users WHERE email IS NOT NULL AND email != ''")]
    except sqlite3.Error:
        print("Email subscriber database unavailable")
        return {}
    recipients = [recipient for recipient in recipients if due(recipient)]
    outcomes = dict.fromkeys(recipients, False)
    if not recipients or not SENDER_PASSWORD:
        return outcomes
    try:
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['Subject'] = subject
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        with smtplib.SMTP_SSL('smtp.mail.ru', 465, timeout=15) as server:
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            refused = server.sendmail(SENDER_EMAIL, recipients, msg.as_string())
        return {recipient: recipient not in refused for recipient in recipients}
    except (OSError, smtplib.SMTPException):
        print("Email delivery failed; retry will remain enabled")
        return outcomes


def send_telegram_alert(body, due=lambda recipient: True):
    """Require both an HTTP success and Telegram's explicit ok response."""
    try:
        with sqlite3.connect(DB_FILE) as conn:
            user_ids = [row[0] for row in conn.execute(
                "SELECT user_id FROM users WHERE notifications_enabled = 1")]
    except sqlite3.Error:
        print("Telegram subscriber database unavailable")
        return {}
    user_ids = [user_id for user_id in user_ids if due(str(user_id))]
    outcomes = dict.fromkeys((str(user_id) for user_id in user_ids), False)
    if not BOT_TOKEN:
        return outcomes
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for user_id in user_ids:
        try:
            response = requests.post(url, json={'chat_id': user_id, 'text': body}, timeout=10)
            response.raise_for_status()
            outcomes[str(user_id)] = response.json().get('ok') is True
        except (requests.RequestException, ValueError):
            # Do not log the exception: its URL can contain the bot token.
            print("Telegram delivery failed; retry will remain enabled")
    return outcomes


def _delivery_state():
    try:
        with open(LAST_ALERT_STATE_FILE) as source:
            state = json.load(source)
        if isinstance(state, dict):
            return state
        # Preserve a legacy cooldown during upgrade; new deliveries track each recipient.
        if isinstance(state, (int, float)):
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute("SELECT user_id, notifications_enabled, email FROM users").fetchall()
            migrated = {}
            for user_id, enabled, email in rows:
                if email:
                    migrated['email:' + email] = state
                if enabled:
                    migrated['telegram:' + str(user_id)] = state
            return migrated
        return {}
    except (OSError, ValueError, sqlite3.Error):
        return {}


def _save_delivery_state(state):
    directory = os.path.dirname(os.path.abspath(LAST_ALERT_STATE_FILE))
    fd, temporary = tempfile.mkstemp(prefix='.alert-state-', dir=directory)
    try:
        with os.fdopen(fd, 'w') as target:
            json.dump(state, target)
        os.replace(temporary, LAST_ALERT_STATE_FILE)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


# --- ГЛАВНАЯ ФУНКЦИЯ ПРОВЕРКИ (ИЗМЕНЕНА) ---
def check_and_alert():
    print("\n--- [DEBUG] Начало новой проверки ---")

    try:
        lock_fd = os.open(CHECK_LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(lock_fd)
            raise
    except BlockingIOError:
        print("[DEBUG] Lock-файл уже существует, другая проверка активна. Пропускаю.")
        return

    try:
        now = datetime.datetime.now()

        delivery_state = _delivery_state()

        def due(channel, recipient):
            previous = delivery_state.get(channel + ':' + recipient, 0)
            return not isinstance(previous, (int, float)) or now.timestamp() - previous >= ALERT_COOLDOWN_SECONDS

        # 2. Проверка файла данных
        print("[DEBUG] 2. Ищу файл данных...")
        current_date = now.strftime("%Y-%m-%d")
        csv_filename = str(runtime_path('measurements', 'box_data', f'{current_date}.csv'))
        if not os.path.isfile(csv_filename):
            print(f"[DEBUG] Файл данных {csv_filename} не найден. Выход.")
            return
        print(f"[DEBUG] Файл данных найден: {csv_filename}")

        # 3. Чтение последней строки
        print("[DEBUG] 3. Читаю последнюю строку из файла...")
        with open(csv_filename, 'r', newline='') as f:
            last_row_iter = deque(csv.DictReader(f), maxlen=1)
        if not last_row_iter:
            print("[DEBUG] Файл данных пуст. Выход.")
            return
        last_row = last_row_iter[0]
        print(f"[DEBUG] Последняя строка: {last_row}")

        # 4. Проверка возраста данных
        print("[DEBUG] 4. Проверяю возраст данных...")
        timestamp_str = last_row.get("timestamp", "")
        if not timestamp_str:
            print("[DEBUG] Временная метка отсутствует. Выход.")
            return
        try:
            timestamp_dt = datetime.datetime.fromisoformat(timestamp_str)
            data_age_seconds = (now - timestamp_dt).total_seconds()
            if data_age_seconds > DATA_MAX_AGE_MINUTES * 60:
                print(f"[DEBUG] Данные слишком старые ({int(data_age_seconds)} сек). Выход.")
                return
        except ValueError:
            print(f"[DEBUG] Неверный формат временной метки: '{timestamp_str}'. Выход.")
            return
        print(f"[DEBUG] Возраст данных в норме ({int(data_age_seconds)} сек).")

        # 5. Анализ показателей
        print("[DEBUG] 5. Анализирую показатели...")
        problem_messages = []

        # --- УСТОЙЧИВАЯ ПРОВЕРКА ТЕМПЕРАТУРЫ ---
        air_temp_str = last_row.get("air_temperature", "").strip()
        if air_temp_str:
            try:
                air_temp = float(air_temp_str)
                print(f"[DEBUG]   Температура: {air_temp}°C")
                if air_temp < TEMP_MIN or air_temp > TEMP_MAX:
                    problem_messages.append(f"❗️ Температура: {air_temp}°C (норма: {TEMP_MIN}-{TEMP_MAX}°C)")
            except ValueError:
                print(f"[DEBUG]   Ошибка конвертации температуры: '{air_temp_str}' не является числом.")
        else:
            print("[DEBUG]   Поле 'air_temperature' пустое.")

        # --- УСТОЙЧИВАЯ ПРОВЕРКА ВЛАЖНОСТИ ---
        air_humidity_str = last_row.get("air_humidity", "").strip()
        if air_humidity_str:
            try:
                air_humidity = float(air_humidity_str)
                print(f"[DEBUG]   Влажность: {air_humidity}%")
                if air_humidity < HUMIDITY_MIN or air_humidity > HUMIDITY_MAX:
                    problem_messages.append(f"❗️ Влажность: {air_humidity}% (норма: {HUMIDITY_MIN}-{HUMIDITY_MAX}%)")
            except ValueError:
                print(f"[DEBUG]   Ошибка конвертации влажности: '{air_humidity_str}' не является числом.")
        else:
            print("[DEBUG]   Поле 'air_humidity' пустое.")

        if problem_messages:
            print("Alerter: Обнаружены проблемы, формируется оповещение...")
            subject = "🚨 Срочное оповещение от системы мониторинга"

            # Формируем тело сообщения один раз для всех
            full_body = "Обнаружены следующие критические отклонения:\n\n"
            full_body += "\n".join(problem_messages)
            full_body += "\n\n" + "=" * 40 + "\n\nПОЛНЫЕ ДАННЫЕ:\n"
            for key, value in last_row.items():
                full_body += f"- {key.replace('_', ' ').capitalize()}: {value}\n"

            outcomes = {
                'email': send_alert_email(subject, full_body, lambda recipient: due('email', recipient)),
                'telegram': send_telegram_alert(full_body, lambda recipient: due('telegram', recipient)),
            }
            changed = False
            for channel, results in outcomes.items():
                for recipient, delivered in results.items():
                    if delivered:
                        delivery_state[channel + ':' + recipient] = now.timestamp()
                        changed = True
            if changed:
                _save_delivery_state(delivery_state)

        else:
            print("Alerter: Все показатели в норме.")

    finally:

    # Гарантированно снимаем блокировку

        os.close(lock_fd)

        # Keep the inode stable: closing releases flock, including on process death.


# --- ГЛАВНЫЙ ЦИКЛ ---

if __name__ == '__main__':

    print("--- Запуск сервиса оповещений (Alerter) ---")

    while True:
        check_and_alert()

        time.sleep(CHECK_INTERVAL_SECONDS)