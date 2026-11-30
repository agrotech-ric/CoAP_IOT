import csv
import datetime
import fcntl
import importlib.util
import json
import os
import pathlib
import sqlite3
import sys
from unittest.mock import Mock

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture
def alerts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('COAP_ENV_FILE', '/dev/null')
    monkeypatch.setenv('COAP_DATA_DIR', str(tmp_path))
    sys.path.insert(0, str(ROOT))
    spec = importlib.util.spec_from_file_location('alerts_test', ROOT / 'coap_iot/notifications/alerter.py')
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    monkeypatch.setattr(module, 'SENDER_PASSWORD', 'test-only')
    monkeypatch.setattr(module, 'SENDER_EMAIL', 'sender@example.invalid')
    monkeypatch.setattr(module, 'BOT_TOKEN', 'test-only')
    with sqlite3.connect(module.DB_FILE) as db:
        db.execute('CREATE TABLE users (user_id INTEGER, notifications_enabled INTEGER, email TEXT)')
        db.execute("INSERT INTO users VALUES (1,1,'test@example.invalid')")
    pathlib.Path('measurements/box_data').mkdir(parents=True, exist_ok=True)
    with (pathlib.Path('measurements/box_data') / (datetime.date.today().isoformat() + '.csv')).open('w') as target:
        writer = csv.DictWriter(target, fieldnames=['timestamp', 'air_temperature', 'air_humidity'])
        writer.writeheader(); writer.writerow({'timestamp': datetime.datetime.now().isoformat(), 'air_temperature': 99, 'air_humidity': 30})
    return module


def test_failed_delivery_does_not_start_cooldown(alerts, monkeypatch):
    monkeypatch.setattr(alerts.smtplib, 'SMTP_SSL', Mock(side_effect=OSError('offline')))
    monkeypatch.setattr(alerts.requests, 'post', Mock(side_effect=alerts.requests.ConnectionError()))
    alerts.check_and_alert()
    assert not pathlib.Path(alerts.LAST_ALERT_STATE_FILE).exists()


def test_partial_success_retries_only_failed_recipient(alerts, monkeypatch):
    smtp = Mock()
    smtp.__enter__ = Mock(return_value=smtp); smtp.__exit__ = Mock(return_value=False)
    smtp.sendmail.return_value = {}
    monkeypatch.setattr(alerts.smtplib, 'SMTP_SSL', Mock(return_value=smtp))
    reply = Mock(); reply.json.return_value = {'ok': False}
    post = Mock(return_value=reply); monkeypatch.setattr(alerts.requests, 'post', post)
    alerts.check_and_alert()
    state = json.loads(pathlib.Path(alerts.LAST_ALERT_STATE_FILE).read_text())
    assert 'email:test@example.invalid' in state
    assert 'telegram:1' not in state
    reply.json.return_value = {'ok': True}
    alerts.check_and_alert()
    assert smtp.sendmail.call_count == 1
    assert post.call_count == 2
    state = json.loads(pathlib.Path(alerts.LAST_ALERT_STATE_FILE).read_text())
    assert 'telegram:1' in state
    alerts.check_and_alert()
    assert post.call_count == 2


def test_stale_lock_file_does_not_disable_alerts(alerts, monkeypatch):
    pathlib.Path(alerts.CHECK_LOCK_FILE).touch()
    email = Mock(return_value={}); telegram = Mock(return_value={})
    monkeypatch.setattr(alerts, 'send_alert_email', email); monkeypatch.setattr(alerts, 'send_telegram_alert', telegram)
    alerts.check_and_alert()
    assert email.called and telegram.called


def test_active_lock_prevents_parallel_check(alerts, monkeypatch):
    fd = os.open(alerts.CHECK_LOCK_FILE, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        email = Mock(); monkeypatch.setattr(alerts, 'send_alert_email', email)
        alerts.check_and_alert()
        assert not email.called
    finally:
        os.close(fd)


def test_smtp_refusal_is_not_reported_as_delivery(alerts, monkeypatch):
    smtp = Mock(); smtp.__enter__ = Mock(return_value=smtp); smtp.__exit__ = Mock(return_value=False)
    smtp.sendmail.return_value = {'test@example.invalid': (550, 'refused')}
    monkeypatch.setattr(alerts.smtplib, 'SMTP_SSL', Mock(return_value=smtp))
    assert alerts.send_alert_email('test', 'body') == {'test@example.invalid': False}


def test_upgrade_preserves_existing_legacy_cooldown(alerts, monkeypatch):
    pathlib.Path(alerts.LAST_ALERT_STATE_FILE).write_text(str(datetime.datetime.now().timestamp()))
    smtp = Mock(); post = Mock()
    monkeypatch.setattr(alerts.smtplib, 'SMTP_SSL', smtp)
    monkeypatch.setattr(alerts.requests, 'post', post)
    alerts.check_and_alert()
    assert not smtp.called and not post.called
