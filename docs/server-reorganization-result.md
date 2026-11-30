# Server reorganization results

**Maintenance record — 2026-11-30.** The new layout became the active installation at `/home/iot/Desktop/CoAP_IOT`. Changes were prepared locally on `codex/server-reorganization`; the migration did not create commits or push to GitHub.

## Preservation

- All 497 initially inventoried files were accounted for: 86 source/resource files, 403 runtime files, two private configuration files and six generated cache files.
- All 79 originally tracked Git files were preserved; see the [path map](path-map.json).
- SHA-256 matched for 54 original HTML/JS/CSS, image, video, firmware and model files.
- All previous bytes were preserved in 365 measurement, historical CSV and upload files. The current daily CSV continued receiving device readings.
- Before switching, 403 state files were compared by hash, modification time, owner and mode. SQLite passed `integrity_check`, with subscriber count preserved at copy time.
- Credentials were not rotated. Only paths changed in private configuration. Private file permissions and `iot` ownership of the database/state were retained.

## Operational checks

The main server, bot, alerter and camera detector were running after the switch, with the forecast timer restored. nginx, MicroTrack and MediaMTX retained their original processes and configuration. The processed HLS stream recovered. Root compatibility launchers and the `static` / `flask_app` symlinks remained in place.

Twenty-two HTTP scenarios were checked before and after switching: pages, JWT access, unauthenticated rejection, gallery sessions, firmware and plant-list reads through MicroTrack. Downloaded firmware/static hashes and JSON key sets matched. All 31 Flask routes were preserved. The nginx `/dashboard/` prefix and static alias on port 5001 were verified.

A request for `/static/auth.js` on the main port-80 virtual host already returned 404 before the migration; application assets there are under `/dashboard/static/`. A disabled `plan_b.service` already referenced an absent `top_secret.py`. Neither pre-existing condition was addressed by changing unrelated host configuration.

## Validation

- 47 Python regression tests passed in a separate test environment.
- Frontend security tests passed with a separate Node 24.15.0 installation.
- A short real TCN/ARIMA smoke test passed on synthetic data.
- The first scheduled production forecast completed successfully at 18:31:58 UTC+05:00. All three files in `runtime/forecasts/` contained 1200 finite values; temporary output files were gone. The next run was scheduled about 30 minutes later.
- An isolated Gunicorn running from `/tmp` was checked without production secrets or state.
- Markdown links and `git diff --check` were checked.
- systemd examples were checked with `systemd-analyze verify`; these examples did not replace existing service commands.
- Camera, detector and uploader dependency lists were recorded from the inspected environment without updating service dependencies.

## Rollbacks during validation

Two intermediate switches triggered automatic rollback. The first exposed ownership changes when individual private files were copied as root; copying was corrected to preserve UID/GID and check access as `iot` / `www-data` before switching. The second exposed an insufficient wait for camera/HLS warmup; the readiness window was increased to 90 seconds.

The final switch passed its checks. The full interval from HTTP shutdown to completion of all checks, including camera readiness, was about 25 seconds. This is not a measurement of HTTP downtime.

The previous checkout was retained as `CoAP_IOT.rollback-20261130`, restricted to its owner. The initial full copy, host configuration, detailed file inventory, attempt logs and rollback script are private and outside Git. The script copies newly accumulated data back before restoring the earlier code layout. Backups were not removed.

No live model-provider request, test Telegram/email delivery or journal write was made during migration checks. The remote Raspberry Pi sender and standalone physical MJPEG setup were not independently verified.
