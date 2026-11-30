# stream_cam.py
import cv2
import time
import threading
from flask import Flask, Response

HOST = "0.0.0.0"     # слушать на всех интерфейсах
PORT = 8520          # свободный порт вместо 8080
CAM_INDEX = 0        # индекс вебкамеры (нужную можно поменять)

JPEG_QUALITY = 80    # 1..100
TARGET_FPS = 25

app = Flask(__name__)

_latest_jpeg = None
_lock = threading.Lock()
_stop = threading.Event()

def encode_and_store(frame_bgr):
    global _latest_jpeg
    ok, jpg = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), JPEG_QUALITY])
    if ok:
        with _lock:
            _latest_jpeg = jpg.tobytes()

def camera_worker():
    """Читает кадры с вебкамеры и кладет актуальный JPEG в буфер."""
    global _stop
    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)  # CAP_DSHOW полезен на Windows; на Linux игнорируется
    # Можно задать желаемое разрешение (раскомментировать при желании)
    # cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    # cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not cap.isOpened():
        print("[ERR] Не удалось открыть камеру (index=%d)" % CAM_INDEX)
        return

    frame_dt = 1.0 / TARGET_FPS
    next_t = time.time()
    while not _stop.is_set():
        ok, frame = cap.read()
        if not ok:
            time.sleep(0.05)
            continue

        # ---- место для вашей обработки: детекция, боксы и т.д. ----
        processed = frame
        # -----------------------------------------------------------

        encode_and_store(processed)

        # мягкий лимит FPS, чтобы не грузить CPU
        next_t += frame_dt
        sleep = next_t - time.time()
        if sleep > 0:
            time.sleep(sleep)
        else:
            next_t = time.time()

    cap.release()

def mjpeg_generator():
    """Отдаёт последний доступный JPEG как multipart MJPEG."""
    boundary = b"--frame"
    frame_dt = 1.0 / TARGET_FPS
    while not _stop.is_set():
        with _lock:
            buf = _latest_jpeg
        if buf is not None:
            yield (boundary + b"\r\n"
                   b"Content-Type: image/jpeg\r\n"
                   b"Content-Length: " + str(len(buf)).encode() + b"\r\n\r\n" +
                   buf + b"\r\n")
        time.sleep(frame_dt)

@app.route("/cam1")
def cam1():
    return Response(mjpeg_generator(),
                    mimetype="multipart/x-mixed-replace; boundary=frame")

def main():
    t = threading.Thread(target=camera_worker, daemon=True)
    t.start()
    try:
        # threaded=True — несколько клиентов одновременно
        app.run(host=HOST, port=PORT, threaded=True)
    except KeyboardInterrupt:
        pass
    finally:
        _stop.set()
        t.join(timeout=2.0)

if __name__ == "__main__":
    main()
