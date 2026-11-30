# Person detector

This code runs in the installed `camera_ai.service`. It receives RTSP, draws YOLO person detections and publishes RTMP through FFmpeg. See [the camera guide](../../docs/experiments/cameras.md).

`requirements.txt` records the inspected Python environment. FFmpeg is a separate system dependency. Weights are in `models/yolov8n.pt`, with an optional `YOLO_MODEL_PATH` override.

The root `people_detection.py` launcher preserves the installed command. Do not start a second copy with the same RTMP destination. Confirm a processed HLS playlist after a restart, allowing for model and segment warmup.
