from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()

def edit(rel, replacements):
    path = root / rel
    text = path.read_text(encoding="utf-8")
    for old, new in replacements:
        if old not in text:
            raise SystemExit(f"Patch no aplicado en {rel}: no se encontró {old[:90]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8")

model_path = root / "caset/ai/local_model.py"
model_text = model_path.read_text(encoding="utf-8")
if 'DEFAULT_MODEL = "qwen3.5:0.8b"' in model_text:
    model_text = model_text.replace('DEFAULT_MODEL = "qwen3.5:0.8b"', 'DEFAULT_MODEL = "qwen2.5:3b"', 1)
elif 'DEFAULT_MODEL = "qwen2.5:3b"' not in model_text:
    raise SystemExit("No se reconoce la configuración del modelo Ollama.")
model_path.write_text(model_text, encoding="utf-8")

camera_file = root / "caset/vision/camera.py"
camera_text = camera_file.read_text(encoding="utf-8")
if "width: int = 1280, height: int = 720" in camera_text:
    edit("caset/vision/camera.py", [
    ('def __init__(self, camera_index: int = 0, width: int = 1280, height: int = 720):',
     'def __init__(self, camera_index: int = 0, width: int = 640, height: int = 480):'),
    ('        self.width, self.height = width, height\n',
     '        self.width, self.height = width, height\n        self.target_fps = 60\n        self._frame_number = 0\n        self._cached_faces = ()\n        self._last_frame_time = 0.0\n'),
    ('        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)\n',
     '        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)\n'
     '        try:\n            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))\n        except Exception:\n            pass\n'
     '        self.cap.set(cv2.CAP_PROP_FPS, self.target_fps)\n'
     '        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)\n'
     '        self._frame_number = 0\n        self._cached_faces = ()\n'),
    ('            faces = ()\n            if self.cascade is not None:\n',
     '            self._frame_number += 1\n            faces = self._cached_faces\n            if self.cascade is not None and self._frame_number % 3 == 1:\n'),
    ('                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)\n'
     '                    faces = self.cascade.detectMultiScale(\n'
     '                        gray, scaleFactor=1.15, minNeighbors=5, minSize=(64, 64)\n'
     '                    )\n',
     '                    small = cv2.resize(frame, (320, 240), interpolation=cv2.INTER_AREA)\n'
     '                    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)\n'
     '                    found = self.cascade.detectMultiScale(\n'
     '                        gray, scaleFactor=1.15, minNeighbors=5, minSize=(24, 24)\n'
     '                    )\n'
     '                    sx, sy = frame.shape[1] / 320.0, frame.shape[0] / 240.0\n'
     '                    faces = tuple((int(x*sx), int(y*sy), int(w*sx), int(h*sy)) for x,y,w,h in found)\n'
     '                    self._cached_faces = faces\n'),
    ('cv2.IMWRITE_JPEG_QUALITY, 78', 'cv2.IMWRITE_JPEG_QUALITY, 65'),
    ('            else:\n                fps = self.fps\n            encoded_ok, encoded = cv2.imencode(',
     '            else:\n                fps = self.fps\n            self._last_frame_time = time.monotonic()\n            encoded_ok, encoded = cv2.imencode('),
    ('    def get_jpeg(self):\n        with self.lock: return self.jpeg\n',
     '    def get_jpeg(self):\n        with self.lock: return self.jpeg\n\n'
     '    def wait_for_jpeg(self, previous_timestamp: float, timeout: float = 1.0):\n'
     '        deadline = time.monotonic() + timeout\n'
     '        while time.monotonic() < deadline:\n'
     '            with self.lock:\n'
     '                if self.jpeg is not None and self._last_frame_time != previous_timestamp:\n'
     '                    return self.jpeg, self._last_frame_time, self.camera_running\n'
     '                running = self.camera_running\n'
     '            if not running: break\n'
     '            time.sleep(0.002)\n'
     '        with self.lock: return self.jpeg, self._last_frame_time, self.camera_running\n'),
    ('            "fps": round(self.fps, 1),\n',
     '            "fps": round(self.fps, 1),\n            "target_fps": self.target_fps,\n'),
])
elif "width: int = 640, height: int = 480" in camera_text:
    # The repository archive already uses the low-latency 640x480 capture size.
    # Add best-effort camera driver hints if they are not present yet.
    if "CAP_PROP_FPS" not in camera_text:
        camera_text = camera_text.replace(
            "        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)\\n",
            "        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)\\n"
            "        try:\\n            self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*\\"MJPG\\"))\\n        except Exception:\\n            pass\\n"
            "        self.cap.set(cv2.CAP_PROP_FPS, 60)\\n"
            "        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)\\n"
        )
    camera_file.write_text(camera_text, encoding="utf-8")
else:
    raise SystemExit("No se reconoce la configuración de resolución de la cámara.")

server_path = root / "caset/server.py"
server = server_path.read_text(encoding="utf-8")
if "import time" not in server:
    server = server.replace("import json, logging, threading, webbrowser",
                            "import json, logging, threading, webbrowser, time", 1)
needle = '        if path in ("/", "/index.html"):\n'
stream = '''        if path == "/api/stream.mjpg":
            if not runtime.camera.camera_running:
                self.send_error(503, "Camera is not running")
                return
            boundary = b"--casetframe"
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=casetframe")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Connection", "close")
            self.end_headers()
            last_timestamp = 0.0
            try:
                while runtime.camera.camera_running:
                    jpg, timestamp, running = runtime.camera.wait_for_jpeg(last_timestamp, timeout=1.0)
                    if not running or not jpg:
                        continue
                    if timestamp == last_timestamp:
                        continue
                    last_timestamp = timestamp
                    self.wfile.write(
                        boundary + b"\\r\\nContent-Type: image/jpeg\\r\\n"
                        + f"Content-Length: {len(jpg)}\\r\\n\\r\\n".encode("ascii")
                        + jpg + b"\\r\\n"
                    )
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            return
'''
if needle not in server:
    raise SystemExit("No se encontró el punto de inserción del stream MJPEG.")
server = server.replace(needle, stream + needle, 1)
server_path.write_text(server, encoding="utf-8")

edit("web/assets/app.js", [
    ("""if(s.camera_running){const img=$('preview').querySelector('img')||document.createElement('img');img.alt='Vídeo local de cámara';img.src='/api/frame.jpg?t='+Date.now();if(!img.isConnected)$('preview').replaceChildren(img);}""",
     """if(s.camera_running){const img=$('preview').querySelector('img')||document.createElement('img');img.alt='Vídeo local de cámara';if(!img.isConnected || !img.src.includes('/api/stream.mjpg')){img.src='/api/stream.mjpg';$('preview').replaceChildren(img);}}"""),
])
print("Parche aplicado: Qwen 2.5 3B y captura MJPEG optimizada.")
