
import os
import csv
from flask import jsonify
from collections import deque


from coap_iot.config import runtime_path

csv_filename = str(runtime_path('legacy_csv', '2025-04-11.csv'))


# # Calculate the time threshold for 15 minutes ago
# fifteen_minutes_ago = datetime.datetime.now() - datetime.timedelta(minutes=5)
#
# humidity_data = []
# temperature_data = []
# last_row = None
#
# with open(csv_filename, 'r') as csvfile:
#     reader = csv.DictReader(csvfile)
#     for row in reader:
#         # Parse the timestamp and compare with the threshold
#         timestamp = datetime.datetime.fromisoformat(row["timestamp"])
#         if timestamp >= fifteen_minutes_ago:
#             humidity_data.append({
#                 "timestamp": row["timestamp"],
#                 "air_humidity": float(row["air_humidity"]) if row["air_humidity"] else 0
#             })
#             temperature_data.append({
#                 "timestamp": row["timestamp"],
#                 "air_temperature": float(row["air_temperature"]) if row["air_temperature"] else 0
#             })
#         last_row = row



with open(csv_filename, 'r') as csvfile:
    reader = csv.DictReader(csvfile)
    last_rows = deque(reader, maxlen=20)
humidity_data = [
    {
        "timestamp": row["timestamp"],
        "air_humidity": float(row["air_humidity"]) if row["air_humidity"] else 0
    }
    for row in last_rows
]

temperature_data = [
    {
        "timestamp": row["timestamp"],
        "air_temperature": float(row["air_temperature"]) if row["air_temperature"] else 0
    }
    for row in last_rows
]

last_row = last_rows[-1]



last_timestamp = last_row["timestamp"]

# Файл с прогнозом
forecast_filename = str(runtime_path('forecasts', 'forecast_temperature.csv'))


# Читаем и переименовываем первую колонку в "timestamp"
with open(forecast_filename, 'r', newline='') as f:
    reader = csv.reader(f)
    raw_header = next(reader)
    raw_header[0] = 'timestamp'
    fieldnames = raw_header

    # Пересоздаём DictReader с новыми именами
    f.seek(0)
    dict_reader = csv.DictReader(f, fieldnames=fieldnames)
    next(dict_reader)  # пропускаем оригинальную строку-заголовок

    forecast_data = []
    start_collect = False
    for row in dict_reader:
        ts = row['timestamp'].strip()
        if not start_collect:
            if ts == last_timestamp:
                start_collect = True
        if start_collect:
            temp = row.get("forecast_temperature", row.get("air_temperature", "0"))
            forecast_data.append({
                "timestamp": ts,
                "forecast_temperature": float(temp) if temp else 0
            })
            if len(forecast_data) >= 10:
                break

print(forecast_data)