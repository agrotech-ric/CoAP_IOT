# Cameras and person detection

The project contains three related video components: the dashboard player, standalone camera experiments and a deployed person-detection process. Photograph uploads are documented [separately](../components/photo-gallery.md).

## Video paths

```text
RTSP camera → YOLO/OpenCV → FFmpeg → RTMP → MediaMTX → HLS → dashboard
```

The main dashboard maps Camera 1 to `cam1_ai` and Camera 2 to the original `cam1` stream. MediaMTX is a separate deployment. Direct-IP browser access uses its HLS port; the domain deployment uses the application's reverse-proxy HLS prefix.

## Person detector

`prototypes/people_detection/detect.py` is used by the installed `camera_ai.service` through the root `people_detection.py` launcher. Its location under `prototypes/` does not mean the deployed service is inactive.

The script reads `INPUT_STREAM`, detects every fifth processed frame with YOLOv8, keeps detections of class `person`, draws boxes and writes raw BGR frames to FFmpeg. FFmpeg publishes H.264 video to `OUTPUT_RTMP`.

The current input/output are LAN addresses defined in the source. Weights default to `models/yolov8n.pt`; `YOLO_MODEL_PATH` can override the file. Install the detector's Python dependencies in an isolated environment:

```bash
python -m pip install -r prototypes/people_detection/requirements.txt
```

FFmpeg is a separate system dependency. The recorded package versions reflect the inspected installation, not a guarantee of compatibility with every CPU/GPU platform. Do not launch another process that publishes to the same RTMP path.

## Standalone camera experiments

| File | Purpose | Entry point from the repository root |
|---|---|---|
| `prototypes/camera/app.py` | FastAPI page with HLS and WebRTC links | `uvicorn prototypes.camera.app:app` |
| `prototypes/camera/model_translation.py` | Flask MJPEG server for a local webcam | `python -m prototypes.camera.model_translation` |

Use `prototypes/camera/requirements.txt` for the Python packages. The player expects the configured MediaMTX streams; the MJPEG server uses camera index 0 and port 8520 by default. It requests `cv2.CAP_DSHOW`, so compatibility with a Linux capture device needs separate verification.

## Verification and limits

A running systemd process alone does not establish a usable stream. Check the camera input, RTMP publication and HLS playlist, then view the output in a browser. Allow time for model initialization and the first HLS segments after a restart.

On 2026-11-30 the installed detector and processed HLS stream were verified. The independent webcam prototype and all alternate capture devices were not verified. No person-detection accuracy study is recorded here. The documentation overview includes a live camera frame of the growbox equipment.
