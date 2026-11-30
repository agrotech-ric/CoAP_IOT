"""Exercise the real training/export pipeline on tiny synthetic data in /tmp."""
import ast
import csv
import datetime
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ['COAP_ENV_FILE'] = '/dev/null'
os.environ.setdefault('TF_NUM_INTRAOP_THREADS', '1')
os.environ.setdefault('TF_NUM_INTEROP_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
tree = ast.parse((ROOT / 'coap_iot/forecasting.py').read_text())
for node in ast.walk(tree):
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id in {'INPUT_LEN', 'FORECAST_STEPS', 'ARIMA_TRAIN_LEN', 'epochs'}:
                node.value = ast.Constant({'INPUT_LEN': 8, 'FORECAST_STEPS': 4, 'ARIMA_TRAIN_LEN': 20, 'epochs': 1}[target.id])
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'TCN':
        for kw in node.keywords:
            if kw.arg == 'nb_filters': kw.value = ast.Constant(2)
            if kw.arg == 'dilations': kw.value = ast.List(elts=[ast.Constant(1)], ctx=ast.Load())
ast.fix_missing_locations(tree)
with tempfile.TemporaryDirectory(prefix='coap-model-smoke-') as directory:
    os.chdir(directory)
    os.environ['COAP_DATA_DIR'] = str(Path(directory) / 'runtime')
    last = datetime.datetime.now().replace(microsecond=0)
    with open('sample.csv', 'w', newline='') as target:
        writer = csv.writer(target); writer.writerow(['timestamp', 'air_temperature', 'air_humidity'])
        for i in range(40):
            writer.writerow([(last - datetime.timedelta(seconds=(39-i)*6)).isoformat(), 20 + i/20, 30 + i/10])
    sys.argv = ['forecast_script.py', 'sample.csv']
    exec(compile(tree, str(ROOT / 'coap_iot/forecasting.py'), 'exec'), {'__name__': '__main__'})
    import math
    for filename, column in [('forecast_temperature.csv', 'air_temperature'), ('forecast_humidity.csv', 'air_humidity'), ('forecast_temperature_arima.csv', 'air_temperature')]:
        with open(Path(directory) / 'runtime/forecasts' / filename) as source: rows = list(csv.DictReader(source))
        assert len(rows) == 4
        assert datetime.datetime.fromisoformat(rows[0]['timestamp']) == last + datetime.timedelta(seconds=6)
        assert all(math.isfinite(float(row[column])) for row in rows)
    assert not list((Path(directory) / 'runtime/forecasts').glob('.forecast-*.csv'))
    print('Forecast smoke passed: TCN/ARIMA training, finite values, future timestamps, atomic exports')
