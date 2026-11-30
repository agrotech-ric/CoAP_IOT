"""Load private runtime configuration without embedding credentials in source."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parents[1]
PACKAGE_DIR = Path(__file__).resolve().parent


def load_runtime_env():
    load_dotenv(PROJECT_DIR / '.env')
    filename = os.getenv('COAP_ENV_FILE', '~/.config/coap-iot/runtime.env')
    load_dotenv(Path(filename).expanduser())


def runtime_path(*parts):
    """Resolve state independently of cwd; COAP_DATA_DIR isolates tests/installs."""
    directory = Path(os.getenv('COAP_DATA_DIR', str(PROJECT_DIR / 'runtime'))).expanduser()
    if not directory.is_absolute():
        raise ValueError('COAP_DATA_DIR must be an absolute path')
    return directory.joinpath(*parts)


def prepare_runtime():
    for parts in [('measurements', 'box_data'), ('measurements', 'experiment'),
                  ('measurements', 'csv_data'), ('forecasts',), ('database',),
                  ('state',), ('uploads', 'photos'), ('logs',), ('legacy_csv',)]:
        runtime_path(*parts).mkdir(parents=True, exist_ok=True)
