# Server reorganization plan

**Maintenance record — 2026-11-30.** This plan is complete. For current operation, use [deployment](../deploy/README.md). The installed path remains `/home/iot/Desktop/CoAP_IOT`.

## Constraints

- Preserve all source, prototypes, templates, media, firmware and model files. Do not delete unexplained files.
- Keep measurements, photos, databases, delivery state, logs and secrets on the server and out of Git.
- Prepare in the sibling `CoAP_IOT.organizing` checkout while the original installation runs.
- Preserve URLs, sensor schemas, credentials, device protocols and notification behavior.
- Do not start duplicate production bots, alerters or training jobs. Tests use temporary data and mocked external calls.
- Leave MicroTrack, nginx and unrelated services running. Include the discovered `camera_ai.service` in the controlled switch because it executes a relocated script; preserve RTSP/RTMP addresses.

## Completed steps

- [x] 1. Check resources, Git state and administrative access.
- [x] 2. Inventory files; save systemd/nginx/cron configuration, a full initial copy and an integrity-checked SQLite backup.
- [x] 3. Prepare an independent checkout on `codex/server-reorganization`, initially without live secrets or state.
- [x] 4. Record old-to-new paths and move all source and retained resources.
- [x] 5. Centralize state paths and preserve service entry points and external nginx paths.
- [x] 6. Update tests, setup instructions, README and AGENTS; run Python/frontend checks and the small ML smoke test.
- [x] 7. Check operation from another working directory and an isolated loopback Gunicorn; compare routes and responses.
- [x] 8. Prepare a state-aware switch/rollback script and verify its preconditions.
- [x] 9. Stop project services and the timer; copy the latest live state after writers stop; verify hashes and SQLite.
- [x] 10. Retain the old checkout as a private rollback directory; place the new checkout at the original path and apply log-path settings.
- [x] 11. Start services; check HTTP, JWT, gallery sessions, firmware, database, timer and incoming measurements; roll back on failure.
- [x] 12. Account for every initial file, save a private audit and record the outcome.

## Recovery rules

Preserve exact service settings before the switch. On failure, stop new processes, restore directory names and configuration, then restore the previous active service set. If the new version has received data, copy it back to the previous layout first. A rollback must restore code and state together rather than just renaming the source directory.

## Publication boundary

The migration did not update GitHub. Source and retained resources were prepared locally; secrets and runtime remained excluded. Firmware/model distribution rights still need owner review before public redistribution. Backups remain outside Git.

## Outcome

All local migration steps were completed. See [results](server-reorganization-result.md), [file inventory](file-inventory.md) and [path map](path-map.json). The first scheduled forecast completed at 18:31:58 UTC+05:00 on 2026-11-30 and published three files with 1200 finite values each. Real measurements continued arriving in the new runtime. The previous checkout and private backups were retained.
