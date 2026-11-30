import asyncio
import logging
import sqlite3
import os
import psutil  # <-- Импорт для статистики
import csv              # <-- Добавлено
import datetime         # <-- Добавлено
from collections import deque
import re # <-- Добавлено для простой проверки email

# --- Импорты Aiogram ---
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.fsm.context import FSMContext # <-- Для машины состояний
from aiogram.fsm.state import State, StatesGroup # <-- Для машины состояний
# --- Конфигурация ---
from coap_iot.config import load_runtime_env, prepare_runtime, runtime_path
load_runtime_env()
prepare_runtime()
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise RuntimeError("BOT_TOKEN is not configured")
DB_FILE = str(runtime_path("database", "telegram_users.db"))

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Инициализация Базы Данных ---
def init_db():
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                notifications_enabled INTEGER NOT NULL DEFAULT 1,
                email TEXT
            )
        """)
        # Проверка и добавление колонки email, если ее нет (для обратной совместимости)
        cursor.execute("PRAGMA table_info(users)")
        columns = [column[1] for column in cursor.fetchall()]
        if 'email' not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
            logging.info("Колонка 'email' добавлена в таблицу 'users'.")
        conn.commit()
        conn.close()
        logging.info("База данных бота успешно инициализирована.")
    except Exception as e:
        logging.error(f"Критическая ошибка при инициализации БД: {e}")

# --- ИСПРАВЛЕННЫЕ Функции для работы с БД ---
def execute_query(query, params=(), fetchone=False, fetchall=False):
    """Универсальная функция для выполнения запросов к БД."""
    try:
        conn = sqlite3.connect(DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(query, params)
        if fetchone:
            result = cursor.fetchone()
            return dict(result) if result else {}
        if fetchall:
            results = cursor.fetchall()
            return [dict(row) for row in results]
        conn.commit()
    except Exception as e:
        logging.error(f"Ошибка выполнения запроса к БД: {e}, Запрос: {query}")
        return None
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def add_user_if_not_exists(user_id: int):
    """Добавляет пользователя, если его еще нет. Ничего не делает, если он уже есть."""
    logging.info(f"Проверка/добавление пользователя {user_id}")
    execute_query(
        "INSERT OR IGNORE INTO users (user_id) VALUES (?)",
        (user_id,)
    )

def set_user_tg_notifications(user_id: int, status: bool):
    """Устанавливает статус TG-уведомлений для пользователя."""
    add_user_if_not_exists(user_id) # Гарантируем, что пользователь существует
    logging.info(f"Установка TG-уведомлений для {user_id} в {status}")
    execute_query(
        "UPDATE users SET notifications_enabled = ? WHERE user_id = ?",
        (int(status), user_id)
    )

def set_user_email(user_id: int, email: str | None):
    """Устанавливает Email для пользователя."""
    add_user_if_not_exists(user_id) # Гарантируем, что пользователь существует
    logging.info(f"Установка Email для {user_id} в '{email}'")
    execute_query(
        "UPDATE users SET email = ? WHERE user_id = ?",
        (email, user_id)
    )

def get_user(user_id: int) -> dict:
    """Получает данные пользователя."""
    return execute_query("SELECT * FROM users WHERE user_id = ?", (user_id,), fetchone=True)

# --- Проверка Email (без изменений) ---
def is_valid_email(email: str) -> bool:
    return re.match(r"[^@]+@[^@]+\.[^@]+", email) is not None


def get_last_sensor_data():
    """Читает последнюю строку из сегодняшнего CSV и возвращает ее как словарь."""
    data_folder = str(runtime_path('measurements', 'box_data'))
    current_date = datetime.datetime.now().strftime("%Y-%m-%d")
    csv_filename = os.path.join(data_folder, f'{current_date}.csv')

    if not os.path.isfile(csv_filename):
        return None  # Файла нет

    try:
        with open(csv_filename, 'r', newline='', encoding='utf-8') as f:
            # Используем deque для эффективного чтения последней строки
            last_row_iter = deque(csv.DictReader(f), maxlen=1)

        if not last_row_iter:
            return None  # Файл пуст

        return last_row_iter[0]
    except Exception as e:
        logging.error(f"Ошибка при чтении CSV файла: {e}")
        return None

def get_user_notification_status(user_id: int) -> bool:
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT notifications_enabled FROM users WHERE user_id = ?", (user_id,))
    result = cursor.fetchone()
    conn.close()
    return bool(result[0]) if result else True


# --- Вспомогательные функции для статистики (из вашего второго бота) ---
def bytes_to_gb(bytes_val):
    return round(bytes_val / (1024 ** 3), 2)


def get_cpu_stats():
    return psutil.cpu_percent(interval=1)


def get_ram_stats():
    memory = psutil.virtual_memory()
    return {'total': bytes_to_gb(memory.total), 'available': bytes_to_gb(memory.available),
            'used': bytes_to_gb(memory.used), 'percent': memory.percent}


def get_disk_stats(path='/'):
    disk = psutil.disk_usage(path)
    return {'total': bytes_to_gb(disk.total), 'used': bytes_to_gb(disk.used), 'free': bytes_to_gb(disk.free),
            'percent': disk.percent}


class Form(StatesGroup): waiting_for_email = State()
BTN_STATS = "📊 Статистика сервера"; BTN_EMAIL = "📧 Управлять Email"; BTN_ENABLE_NOTIFICATIONS = "✅ Включить TG-уведомления"; BTN_DISABLE_NOTIFICATIONS = "❌ Отключить TG-уведомления"
def get_main_keyboard(user_id: int) -> ReplyKeyboardMarkup:
    user_data = get_user(user_id); tg_notifications_enabled = user_data.get('notifications_enabled', True)
    notification_button = BTN_DISABLE_NOTIFICATIONS if tg_notifications_enabled else BTN_ENABLE_NOTIFICATIONS
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=BTN_STATS), KeyboardButton(text=BTN_EMAIL)],[KeyboardButton(text=notification_button)]], resize_keyboard=True, input_field_placeholder="Выберите действие...")

# --- Инициализация бота и диспетчера ---
dp = Dispatcher()
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN))

# --- ИСПРАВЛЕННЫЕ Обработчики ---
@dp.message(CommandStart())
async def handle_start(message: types.Message):
    user_id = message.from_user.id
    add_user_if_not_exists(user_id) # Просто добавляем пользователя, если его нет
    set_user_tg_notifications(user_id, True) # Включаем ему уведомления
    keyboard = get_main_keyboard(user_id)
    await message.answer("Добро пожаловать в AgrotechServiceBot!", reply_markup=keyboard)


@dp.message(F.text == BTN_STATS)
async def handle_stats_request(message: types.Message):
    """Обработчик кнопки 'Статистика сервера'."""
    await message.answer("Собираю статистику, подождите...")

    loop = asyncio.get_event_loop()
    try:
        # --- Часть 1: Статистика сервера ---
        cpu_load = await loop.run_in_executor(None, get_cpu_stats)
        ram_stats = await loop.run_in_executor(None, get_ram_stats)
        disk_stats = await loop.run_in_executor(None, get_disk_stats, '/')

        stats_message = (
            f"*📊 Системная статистика:*\n\n"
            f"*CPU:*\n"
            f"   - Загрузка: {cpu_load}%\n\n"
            f"*RAM (Память):*\n"
            f"   - Всего: {ram_stats['total']} ГБ\n"
            f"   - Использовано: {ram_stats['used']} ГБ ({ram_stats['percent']}%)\n\n"
            f"*Диск (/):*\n"
            f"   - Всего: {disk_stats['total']} ГБ\n"
            f"   - Использовано: {disk_stats['used']} ГБ ({disk_stats['percent']}%)\n"
        )

        # --- Часть 2: Данные с датчиков ---
        sensor_data = await loop.run_in_executor(None, get_last_sensor_data)

        sensor_message = "\n*🌱 Последние данные с датчиков:*\n\n"
        if sensor_data:
            # Красиво форматируем дату и время
            try:
                timestamp_dt = datetime.datetime.fromisoformat(sensor_data.get("timestamp", ""))
                # Формат: 23 мая 2024, 15:45:30
                formatted_time = timestamp_dt.strftime("%d %B %Y, %H:%M:%S")
                sensor_message += f"Запись от: *{formatted_time}*\n\n"
            except (ValueError, TypeError):
                sensor_message += "Время записи: _некорректный формат_\n\n"

            # Собираем данные в красивый список
            # Используем .get(key, 'н/д') для устойчивости к отсутствующим полям
            sensor_message += f"🌡️ Температура воздуха: *{sensor_data.get('air_temperature', 'н/д')}°C*\n"
            sensor_message += f"💧 Влажность воздуха: *{sensor_data.get('air_humidity', 'н/д')}%*\n"
            sensor_message += f"💨 CO2: *{sensor_data.get('co2', 'н/д')} ppm*\n"
            sensor_message += f"💡 Освещенность: *{sensor_data.get('light_level', 'н/д')} люкс*\n"
            sensor_message += f"⚗️ pH: *{sensor_data.get('ph_level', 'н/д')}*\n"
            sensor_message += "----------------------------------\n"
            sensor_message += f"🌿 Влажность почвы (1-5):\n"
            sensor_message += f"   `{sensor_data.get('soil1', 'н/д')}, {sensor_data.get('soil2', 'н/д')}, {sensor_data.get('soil3', 'н/д')}, {sensor_data.get('soil4', 'н/д')}, {sensor_data.get('soil5', 'н/д')}`"

        else:
            sensor_message += "_Не удалось получить данные с датчиков за сегодня._"

        # --- Соединяем все части и отправляем ---
        full_message = stats_message + "\n" + "=" * 20 + sensor_message

        await message.answer(full_message, reply_markup=get_main_keyboard(message.from_user.id))

    except Exception as e:
        logging.error(f"Ошибка при получении полной статистики: {e}")
        await message.answer("Не удалось получить статистику.", reply_markup=get_main_keyboard(message.from_user.id))


@dp.message((F.text == BTN_ENABLE_NOTIFICATIONS) | (F.text == BTN_DISABLE_NOTIFICATIONS))
async def handle_toggle_tg_notifications(message: types.Message):
    user_id = message.from_user.id
    new_status = (message.text == BTN_ENABLE_NOTIFICATIONS)
    set_user_tg_notifications(user_id, new_status)  # Используем новую функцию
    response_text = "✅ TG-уведомления включены." if new_status else "❌ TG-уведомления отключены."
    await message.answer(response_text, reply_markup=get_main_keyboard(user_id))


@dp.message(F.text == BTN_EMAIL)
async def handle_email_manage(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    add_user_if_not_exists(user_id)  # Гарантируем, что пользователь есть в базе
    user_data = get_user(user_id)
    current_email = user_data.get('email')

    if current_email:
        text = f"Ваш текущий Email: `{current_email}`\n\nОтправьте новый, чтобы изменить, или нажмите кнопку, чтобы отписаться."
        keyboard = ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Отписаться от Email")]], resize_keyboard=True,
                                       one_time_keyboard=True)
    else:
        text = "Вы не подписаны на Email-оповещения. Отправьте свой Email, чтобы подписаться."
        keyboard = types.ReplyKeyboardRemove()

    await message.answer(text, reply_markup=keyboard)
    await state.set_state(Form.waiting_for_email)


@dp.message(F.text == "Отписаться от Email", Form.waiting_for_email)
async def handle_email_unsubscribe(message: types.Message, state: FSMContext):
    set_user_email(message.from_user.id, None)
    await state.clear()
    await message.answer("Вы успешно отписались от Email-рассылки.",
                         reply_markup=get_main_keyboard(message.from_user.id))


@dp.message(Form.waiting_for_email)
async def handle_email_input(message: types.Message, state: FSMContext):
    email_input = message.text.strip()

    if is_valid_email(email_input):
        set_user_email(message.from_user.id, email_input)  # Используем новую функцию
        await state.clear()
        await message.answer(f"✅ Ваш Email `{email_input}` успешно сохранен!",
                             reply_markup=get_main_keyboard(message.from_user.id))
    else:
        await message.answer("❌ Похоже, это не Email. Попробуйте еще раз или напишите /start, чтобы отменить.")


# --- Основная функция запуска ---
async def main():
    logging.info("Запуск бота...");
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен.")