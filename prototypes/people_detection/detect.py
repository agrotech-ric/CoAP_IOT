from pathlib import Path
import os
import cv2
import subprocess
from ultralytics import YOLO

INPUT_STREAM = "rtsp://10.1.10.144:8554/cam1"
OUTPUT_RTMP = "rtmp://10.1.10.144:1935/cam1_ai"

model = YOLO(os.getenv("YOLO_MODEL_PATH", str(Path(__file__).resolve().parents[2] / "models" / "yolov8n.pt")))

cap = cv2.VideoCapture(INPUT_STREAM)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
fps = int(cap.get(cv2.CAP_PROP_FPS) or 25)

ffmpeg = subprocess.Popen(
    [
        "ffmpeg",
        "-y",
        "-f", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}",
        "-r", str(fps),
        "-i", "-",

        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-tune", "zerolatency",
        "-g", "25",
        "-keyint_min", "25",

        "-f", "flv",
        OUTPUT_RTMP
    ],
    stdin=subprocess.PIPE
)

frame_count = 0
boxes = []

while True:
    cap.grab()
    cap.grab()
    cap.grab()

    ret, frame = cap.read()
    if not ret:
        break

    frame_count += 1

    # детекция только раз в 5 кадров
    if frame_count % 5 == 0:

        results = model(frame, conf=0.4, imgsz=416)

        boxes = []

        for r in results:
            for box in r.boxes:

                cls = int(box.cls[0])

                if cls == 0:  # person
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    boxes.append((x1, y1, x2, y2))

    # рисуем предыдущие боксы
    for (x1, y1, x2, y2) in boxes:

        cv2.rectangle(
            frame,
            (x1, y1),
            (x2, y2),
            (0,255,0),
            2
        )

    ffmpeg.stdin.write(frame.tobytes())