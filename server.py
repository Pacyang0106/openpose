"""Local OpenPose → group pose → sine frequency bridge, with browser dashboard."""
import argparse
import copy
import importlib
import json
import math
import os
from pathlib import Path
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from pose_engine import PoseMatcher, canonical_people, normalize

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.json"
TOKEN = secrets.token_urlsafe(24)
LOCK = threading.RLock()
STATE = {"people": [], "people_count": 0, "active": None, "frequency": None,
         "candidate": None, "score": None, "progress": 0, "status": "等待骨架資料"}
LATEST = None
JPEG = None
STOP = threading.Event()
CONFIG = None
MATCHER = None
ARGS = None
WORKER = None


def load_config():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    if len(config["presets"]) != 5:
        raise ValueError("config.json 必須有五個姿勢。")
    if not (0.1 <= config["hold_seconds"] <= 5 and 0.1 <= config["max_frame_gap"] <= 5
            and 0 < config["match_threshold"] <= 2 and 0 <= config["match_margin"] <= 1):
        raise ValueError("辨識參數超出範圍。")
    for preset in config["presets"]:
        hz = preset["frequency"]
        if not isinstance(hz, (int, float)) or not math.isfinite(hz) or not 20 <= hz <= 10000:
            raise ValueError("頻率須為 20–10000 Hz。")
        if not 1 <= preset["people"] <= 4:
            raise ValueError("人數須為 1–4。")
        template = preset.get("template")
        if template:
            if len(canonical_people(template)) != preset["people"]:
                raise ValueError("姿勢模板的人數或關節可信度不足。")
            normalize(template)
    return config


def publish(people, width=640, height=480, jpeg=None, status="OpenPose 即時輸入"):
    global LATEST, JPEG
    with LOCK:
        result = MATCHER.update(people)
        result.update(width=width, height=height, status=status)
        STATE.update(result)
        JPEG = jpeg
        LATEST = time.monotonic()


def fail(message):
    global LATEST
    with LOCK:
        MATCHER.reset()
        STATE.update(active=None, frequency=None, candidate=None, progress=0, status=message)
        LATEST = None


def run_native():
    """Use the official OpenPose Python API, BODY_25 and multi-person inference."""
    capture = wrapper = None
    try:
        if ARGS.openpose_python:
            sys.path.insert(0, str(Path(ARGS.openpose_python).resolve()))
        try:
            op = importlib.import_module("openpose.pyopenpose")
        except ImportError:
            op = importlib.import_module("pyopenpose")
        import cv2
        wrapper = op.WrapperPython()
        wrapper.configure({"model_folder": str(Path(ARGS.models).resolve()) + os.sep,
                           "model_pose": "BODY_25", "net_resolution": ARGS.net_resolution,
                           "number_people_max": 5, "render_pose": 1})
        wrapper.start()
        capture = cv2.VideoCapture(ARGS.camera)
        if not capture.isOpened():
            raise RuntimeError("無法開啟攝影機，請檢查鏡頭權限或 --camera 編號。")
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        while not STOP.is_set():
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError("攝影機影像中斷。")
            datum = op.Datum()
            datum.cvInputData = frame
            wrapper.emplaceAndPop(op.VectorDatum([datum]))
            people = datum.poseKeypoints.tolist() if datum.poseKeypoints is not None else []
            rendered = datum.cvOutputData
            ok, encoded = cv2.imencode(".jpg", rendered, [cv2.IMWRITE_JPEG_QUALITY, 70])
            publish(people, frame.shape[1], frame.shape[0], encoded.tobytes() if ok else None)
    except Exception as error:
        fail(f"OpenPose 尚未就緒 · {error}")
        print(f"OpenPose 啟動失敗：{error}", file=sys.stderr, flush=True)
    finally:
        if capture is not None:
            capture.release()
        if wrapper is not None:
            wrapper.stop()


def run_json():
    """Read newly created OpenPose --write_json frames, never replay old files."""
    directory = Path(ARGS.json_dir)
    directory.mkdir(parents=True, exist_ok=True)
    seen = {path: (path.stat().st_mtime_ns, path.stat().st_size)
            for path in directory.glob("*_keypoints.json")}
    while not STOP.wait(.04):
        try:
            paths = list(directory.glob("*_keypoints.json"))
            changed = [p for p in paths if seen.get(p) != (p.stat().st_mtime_ns, p.stat().st_size)]
            if not changed:
                continue
            newest = max(changed, key=lambda p: p.stat().st_mtime_ns)
            # Stat before read. Partial writes are retried on the next pass.
            signature = (newest.stat().st_mtime_ns, newest.stat().st_size)
            data = json.loads(newest.read_text(encoding="utf-8"))
            people = []
            for person in data.get("people", []):
                flat = person.get("pose_keypoints_2d", [])
                if len(flat) == 75:
                    people.append([flat[i:i + 3] for i in range(0, 75, 3)])
            publish(people, ARGS.width, ARGS.height, status="OpenPose JSON 即時輸入")
            for path in paths:
                stat = path.stat()
                seen[path] = (stat.st_mtime_ns, stat.st_size)
            seen[newest] = signature
            # Bound bookkeeping when the producer cleans older files.
            seen = {p: value for p, value in seen.items() if p in paths}
        except (OSError, ValueError, TypeError) as error:
            fail(f"等待完整的 OpenPose JSON · {error}")


def run_demo():
    """Synthetic skeletons to exercise controls. No camera or inference."""
    started = time.monotonic()
    while not STOP.wait(.08):
        index = int((time.monotonic() - started) / 7) % 5
        with LOCK:
            people = copy.deepcopy(CONFIG["presets"][index]["template"])
        publish(people, 640, 680, status="示範模式 · 合成骨架，未使用攝影機")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send(self, payload, content_type="application/json", status=200):
        raw = payload if isinstance(payload, bytes) else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/api/state":
            with LOCK:
                state = copy.deepcopy(STATE)
                age = time.monotonic() - LATEST if LATEST is not None else math.inf
                state["stale"] = age > CONFIG["max_frame_gap"]
                if state["stale"]:
                    state.update(active=None, frequency=None, candidate=None, progress=0)
                state["mode"] = ARGS.mode
                state["presets"] = [{k: p[k] for k in ("name", "people", "frequency")} for p in CONFIG["presets"]]
                state["token"] = TOKEN
            self.send(state)
        elif path == "/api/frame.jpg":
            with LOCK:
                jpeg = JPEG
            self.send(jpeg or b"", "image/jpeg", 200 if jpeg else 204)
        else:
            files = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/sand.js": "sand.js"}
            name = files.get(path)
            if not name:
                return self.send({"error": "找不到檔案"}, status=404)
            mime = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css"}
            self.send((ROOT / "web" / name).read_bytes(), mime[Path(name).suffix])

    def do_POST(self):
        global CONFIG, WORKER
        # Require a token and same-origin JSON. No cross-origin write access.
        if self.headers.get("X-Session-Token") != TOKEN:
            return self.send({"error": "請重新整理網頁。"}, status=403)
        origin = self.headers.get("Origin")
        if origin and origin not in (f"http://127.0.0.1:{ARGS.port}", f"http://localhost:{ARGS.port}"):
            return self.send({"error": "拒絕跨來源寫入。"}, status=403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length < 20000:
                raise ValueError("請求大小不正確。")
            payload = json.loads(self.rfile.read(length))
            with LOCK:
                updated = copy.deepcopy(CONFIG)
                path = urlparse(self.path).path
                if path == "/api/camera/reconnect":
                    if ARGS.mode != "native":
                        raise ValueError("請先以真人模式啟動服務。")
                    if WORKER is None or not WORKER.is_alive():
                        MATCHER.reset()
                        STATE.update(active=None, frequency=None, candidate=None, progress=0,
                                     status="正在重新開啟攝影機…")
                        WORKER = threading.Thread(target=run_native, daemon=True)
                        WORKER.start()
                    return self.send({"ok": True})
                elif path == "/api/frequencies":
                    values = payload["frequencies"]
                    if len(values) != 5 or any(isinstance(v, bool) or not isinstance(v, (int, float))
                                              or not math.isfinite(v) or not 20 <= v <= 10000 for v in values):
                        raise ValueError("請輸入五個 20–10000 Hz 的頻率。")
                    for preset, value in zip(updated["presets"], values):
                        preset["frequency"] = value
                elif path == "/api/capture":
                    if ARGS.mode == "demo":
                        raise ValueError("示範模式無法校正真人姿勢。")
                    index = payload["index"]
                    if type(index) is not int or not 0 <= index < 5:
                        raise ValueError("姿勢編號不正確。")
                    if LATEST is None or time.monotonic() - LATEST > CONFIG["max_frame_gap"]:
                        raise ValueError("鏡頭資料已過期。")
                    people = canonical_people(STATE["people"])
                    if len(people) != updated["presets"][index]["people"]:
                        raise ValueError("偵測人數不符。請讓肩膀與手臂露出。")
                    normalize(people)
                    updated["presets"][index]["template"] = people
                else:
                    return self.send({"error": "找不到操作"}, status=404)
                temporary = CONFIG_PATH.with_suffix(".json.tmp")
                temporary.write_text(json.dumps(updated, ensure_ascii=False, indent=2), encoding="utf-8")
                temporary.replace(CONFIG_PATH)
                CONFIG = updated
                MATCHER.config = CONFIG
                MATCHER.reset()
                STATE.update(active=None, frequency=None, candidate=None, progress=0)
            self.send({"ok": True})
        except (ValueError, TypeError, KeyError, OSError) as error:
            self.send({"error": str(error)}, status=400)


def main():
    global ARGS, CONFIG, MATCHER, WORKER
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("native", "json", "demo"), default="native")
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--models", default="models")
    parser.add_argument("--openpose-python", help="OpenPose build/python 或 Windows python/openpose/Release")
    parser.add_argument("--net-resolution", default="-1x368")
    parser.add_argument("--json-dir", default="live-keypoints")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=480)
    ARGS = parser.parse_args()
    CONFIG = load_config()
    MATCHER = PoseMatcher(CONFIG)
    with ThreadingHTTPServer(("127.0.0.1", ARGS.port), Handler) as server:
        WORKER = threading.Thread(target={"native": run_native, "json": run_json, "demo": run_demo}[ARGS.mode], daemon=True)
        WORKER.start()
        print(f"開啟 http://127.0.0.1:{ARGS.port}/ · 模式 {ARGS.mode}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            STOP.set()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"無法啟動：{error}")
