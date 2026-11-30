import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
from statsmodels.tsa.arima.model import ARIMA
from tcn import TCN
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Dense, Input
import os
import sys
import datetime
import glob
import tempfile
from coap_iot.config import load_runtime_env, prepare_runtime, runtime_path

load_runtime_env()
prepare_runtime()

INPUT_LEN = 600
FORECAST_STEPS = 1200
ARIMA_TRAIN_LEN = 600
DATA_FOLDER = str(runtime_path('measurements', 'box_data'))


def resolve_csv_filename():
    """CLI argument > today's file > most recent file in box_data/."""
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        if os.path.isfile(arg):
            return arg
        candidate = os.path.join(DATA_FOLDER, f'{arg}.csv')
        if os.path.isfile(candidate):
            return candidate
        print(f"Ошибка: Файл не найден: {arg} / {candidate}")
        sys.exit(1)

    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_file = os.path.join(DATA_FOLDER, f'{today}.csv')
    if os.path.isfile(today_file):
        return today_file

    csv_files = sorted(glob.glob(os.path.join(DATA_FOLDER, '*.csv')), reverse=True)
    if csv_files:
        print(f"Файл за сегодня не найден, используется последний: {csv_files[0]}")
        return csv_files[0]

    print(f"Ошибка: Нет CSV файлов в '{DATA_FOLDER}'")
    sys.exit(1)



def write_forecast(frame, filename):
    destination = runtime_path('forecasts', filename)
    frame = frame.copy()
    frame.index.name = 'timestamp'
    fd, temporary = tempfile.mkstemp(prefix='.forecast-', suffix='.csv', dir=destination.parent)
    try:
        with os.fdopen(fd, 'w', newline='') as output:
            frame.to_csv(output)
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

CSV_FILENAME = resolve_csv_filename()
print(f"=== Forecast: используется файл {CSV_FILENAME} ===")

try:
    df_full = pd.read_csv(CSV_FILENAME, parse_dates=['timestamp'])
except FileNotFoundError:
    print(f"Ошибка: Файл не найден: {CSV_FILENAME}")
    sys.exit(1)

df_full.set_index('timestamp', inplace=True)
df_full = df_full[['air_temperature', 'air_humidity']].apply(pd.to_numeric, errors='coerce').replace([np.inf, -np.inf], np.nan).dropna()
print(f"Загружено {len(df_full)} точек.")

min_tcn_loop_len = INPUT_LEN + FORECAST_STEPS
if len(df_full) < min_tcn_loop_len:
    print(f"Ошибка: Недостаточно данных ({len(df_full)}).")
    print(f"Требуется минимум {min_tcn_loop_len} точек (~{min_tcn_loop_len * 6 // 3600} ч при 6 с/точку).")
    sys.exit(1)

inferred_freq = pd.infer_freq(df_full.index)
if inferred_freq:
    df_full.index.freq = inferred_freq
else:
    try:
        df_full.index.freq = '6s'
    except ValueError:
        pass

# --- 2. ARIMA ---
print("Подготовка и обучение ARIMA...")
arima_train_data = df_full['air_temperature'].iloc[-ARIMA_TRAIN_LEN:]

print(f"Используется {len(arima_train_data)} точек для обучения ARIMA.")

arima_preds = None
if len(arima_train_data) >= 10:
    try:
        arima_model = ARIMA(arima_train_data, order=(3, 1, 2)).fit()
        arima_preds = arima_model.forecast(steps=FORECAST_STEPS)
        print("ARIMA обучена.")
    except Exception as e:
        print(f"Ошибка ARIMA: {e}")
else:
    print("Мало данных для ARIMA, пропуск.")

# --- 3. TCN ---
print("Подготовка данных и обучение TCN...")
scaler = MinMaxScaler()
scaled_full = scaler.fit_transform(df_full)

X_tcn, y_tcn = [], []
num_samples = len(scaled_full) - INPUT_LEN - FORECAST_STEPS + 1
if num_samples > 0:
    print(f"Создание {num_samples} обучающих выборок для TCN...")
    for i in range(num_samples):
        X_tcn.append(scaled_full[i: i + INPUT_LEN])
        y_tcn.append(scaled_full[i + INPUT_LEN: i + INPUT_LEN + FORECAST_STEPS])
    X_tcn, y_tcn = np.array(X_tcn), np.array(y_tcn)
else:
    print(f"Недостаточно данных для TCN ({len(scaled_full)} < {INPUT_LEN + FORECAST_STEPS})")
    X_tcn, y_tcn = np.array([]), np.array([])

future_pred = None
if X_tcn.shape[0] > 1:
    X_train_tcn = X_tcn
    y_train_tcn = y_tcn.reshape(X_train_tcn.shape[0], -1)
    latest_input_scaled = scaled_full[-INPUT_LEN:].reshape(1, INPUT_LEN, df_full.shape[1])

    n_features = df_full.shape[1]
    model_tcn = Sequential([
        Input(shape=(INPUT_LEN, n_features)),
        TCN(nb_filters=64, kernel_size=4, dilations=[1, 2, 4, 8], return_sequences=False),
        Dense(FORECAST_STEPS * n_features)
    ])
    model_tcn.compile(optimizer='adam', loss='mse')

    n_train = len(X_train_tcn)
    epochs = 30 if n_train < 50 else (20 if n_train < 200 else 10)
    print(f"Обучение TCN: {n_train} выборок, {epochs} эпох...")
    model_tcn.fit(X_train_tcn, y_train_tcn,
                  epochs=epochs,
                  batch_size=min(32, n_train),
                  verbose=1)

    print("Предсказание TCN...")
    future_pred_scaled = model_tcn.predict(latest_input_scaled).reshape(FORECAST_STEPS, n_features)
    future_pred = scaler.inverse_transform(future_pred_scaled)
    print("TCN завершён.")
else:
    print("Недостаточно выборок для TCN, пропуск.")

# --- 4. Сохранение ---
print("Сохранение результатов...")
last_time = df_full.index[-1]
future_time = pd.date_range(start=last_time + pd.Timedelta(seconds=6),
                            periods=FORECAST_STEPS, freq='6s')

if future_pred is not None:
    df_forecast = pd.DataFrame(future_pred, columns=df_full.columns, index=future_time)
    df_forecast.index.name = 'timestamp'
    write_forecast(df_forecast[['air_temperature']], "forecast_temperature.csv")
    write_forecast(df_forecast[['air_humidity']], "forecast_humidity.csv")
    print("Прогнозы TCN сохранены.")
else:
    df_empty = pd.DataFrame(index=future_time, columns=['air_temperature'])
    write_forecast(df_empty, "forecast_temperature.csv")
    df_empty['air_humidity'] = np.nan
    write_forecast(df_empty[['air_humidity']], "forecast_humidity.csv")
    print("Файлы прогнозов TCN созданы (пустые).")

if arima_preds is not None:
    n = min(len(arima_preds), len(future_time))
    df_arima = pd.DataFrame({'air_temperature': arima_preds.values[:n]},
                            index=future_time[:n])
    write_forecast(df_arima, "forecast_temperature_arima.csv")
    print("Прогноз ARIMA сохранён.")
else:
    write_forecast(pd.DataFrame(index=future_time, columns=['air_temperature']),
        "forecast_temperature_arima.csv")

print("Скрипт завершён.")
