"""Load private runtime configuration without embedding credentials in source."""

import os
from pathlib import Path

from dotenv import load_dotenv


def load_runtime_env():
    project = Path(__file__).resolve().parent
    load_dotenv(project / '.env')
    filename = os.getenv('COAP_ENV_FILE', '~/.config/coap-iot/runtime.env')
    load_dotenv(Path(filename).expanduser())
