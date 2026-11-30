# Telegram and email notifications

The bot manages subscriptions and provides server/sensor status. The alerter reads the latest measurements and delivers out-of-range warnings through Telegram and SMTP.

| Component | Module | Installed service |
|---|---|---|
| Telegram bot | `coap_iot.notifications.bot` | `bot.service` |
| Alert delivery | `coap_iot.notifications.alerter` | `alerter.service` |

The root `bot.py` and `alerter.py` files retain the installed CLI entry points.

## Configuration and state

Set `BOT_TOKEN` for Telegram, and `ALERTER_EMAIL` / `ALERTER_PASSWORD` for SMTP in private configuration. Both processes use:

- `runtime/database/telegram_users.db`: subscriber preferences and email addresses.
- `runtime/state/last_alert_time.txt`: successful-delivery timestamps.
- `runtime/state/alert_check.lock`: the process-shared check lock.
- `runtime/measurements/box_data/`: main sensor readings.

Current alerter constants are a 10-second check interval, a 15-minute maximum data age and a two-hour delivery cooldown. Temperature bounds are 23–30 and humidity bounds are 20–40. These are application settings, not documented crop-specific recommendations; see the module before changing them.

## Delivery behavior

The cooldown is tracked per recipient and channel, after successful delivery. A failed email or Telegram call remains eligible for retry without resending to recipients whose delivery already succeeded. SMTP recipient refusals and Telegram API errors are not treated as successful sends.

`flock` prevents concurrent checks. The operating system releases the lock when a process exits; the lock file itself remains in place so all processes lock the same inode.

## Operation and tests

Stop both consumers before moving the database or delivery state. Do not create a second production polling bot to test a change. Use the installed systemd services for normal operation and preserve a single shared runtime directory.

`tests/test_alert_delivery.py` uses a temporary SQLite database and mocks SMTP/Telegram. It covers failed and partial delivery, cooldown migration and lock behavior without sending messages.
