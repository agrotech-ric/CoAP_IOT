import asyncio
import logging
import sqlite3
import os
import psutil  # <-- Импорт для статистики
import csv              # <-- Добавлено
import datetime         # <-- Добавлено
from collections import deque # <-- Добавлено
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton  # <-- Изменили импорт для клавиатуры
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties

# --- Конфигурация ---
BOT_TOKEN = "***REMOVED***"
DB_FILE = "telegram_users.db"

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')


# --- Инициализация Базы Данных ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            notifications_enabled INTEGER NOT NULL DEFAULT 1
        )
    """)
    conn.commit()
    conn.close()
    print("База данных бота инициализирована.")


# --- Функции для работы с БД (без изменений) ---
def add_or_update_user(user_id: int, status: bool = True):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO users (user_id, notifications_enabled) VALUES (?, ?)
        ON CONFLICT(user_id) DO UPDATE SET notifications_enabled = excluded.notifications_enabled;
    """, (user_id, int(status)))
    conn.commit()
    conn.close()


def get_last_sensor_data():
    """Читает последнюю строку из сегодняшнего CSV и возвращает ее как словарь."""
    data_folder = 'box_data'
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


# --- Новая клавиатура (ReplyKeyboardMarkup) ---
# Кнопки
BTN_STATS = "📊 Статистика сервера"
BTN_ENABLE_NOTIFICATIONS = "✅ Включить уведомления"
BTN_DISABLE_NOTIFICATIONS = "❌ Отключить уведомления"


def get_main_keyboard(user_id: int) -> ReplyKeyboardMarkup:
    """Создает клавиатуру внизу экрана."""
    is_enabled = get_user_notification_status(user_id)

    # Выбираем, какую кнопку для уведомлений показать
    notification_button = BTN_DISABLE_NOTIFICATIONS if is_enabled else BTN_ENABLE_NOTIFICATIONS

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_STATS)],
            [KeyboardButton(text=notification_button)],
        ],
        resize_keyboard=True,  # Делает кнопки более компактными
        input_field_placeholder="Выберите действие..."  # Подсказка в поле ввода
    )
    return keyboard




# --- Инициализация бота и диспетчера ---
dp = Dispatcher()
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN))


# --- Обработчики ---
@dp.message(CommandStart())
async def handle_start(message: types.Message):
    """Обработчик команды /start."""
    user_id = message.from_user.id
    add_or_update_user(user_id, status=True)  # Добавляем или обновляем пользователя

    keyboard = get_main_keyboard(user_id)
    await message.answer(
        "Добро пожаловать в систему мониторинга! 🤖\n\n"
        "Используйте кнопки ниже, чтобы получать статистику сервера или управлять подпиской на оповещения.",
        reply_markup=keyboard
    )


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
async def handle_toggle_notifications(message: types.Message):
    """Обработчик кнопок управления уведомлениями."""
    user_id = message.from_user.id
    new_status = (message.text == BTN_ENABLE_NOTIFICATIONS)

    add_or_update_user(user_id, status=new_status)

    response_text = "✅ Уведомления включены." if new_status else "❌ Уведомления отключены."

    # Отправляем ответ и обновляем клавиатуру
    await message.answer(response_text, reply_markup=get_main_keyboard(user_id))


# --- Основная функция запуска ---
async def main():
    logging.info("Запуск бота...")
    init_db()

    # Пропускаем старые обновления, чтобы бот не отвечал на команды, присланные, когда он был оффлайн
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот остановлен вручную.")