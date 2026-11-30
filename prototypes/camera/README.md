# Camera experiments

Standalone HLS/WebRTC playback and local MJPEG capture. See [video architecture and limits](../../docs/experiments/cameras.md).

`requirements.txt` records the Python versions present in the inspected server environment. Install into an isolated environment; hardware/backend compatibility still needs verification.

From the repository root:

```bash
uvicorn prototypes.camera.app:app
# Separate local webcam server:
python -m prototypes.camera.model_translation
```

The player needs the configured external MediaMTX streams. The webcam server defaults to index 0 and port 8520 and requests `CAP_DSHOW`. Do not bind over a working service.
