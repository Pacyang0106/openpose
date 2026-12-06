"""Keep the exhibition service in its Terminal window and open it when ready."""
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parent
URL = "http://127.0.0.1:8767/"


def service_ready():
    try:
        with urlopen(URL + "api/state", timeout=1) as response:
            return json.load(response).get("mode") == "native"
    except (URLError, OSError, ValueError):
        return False


def open_page():
    chrome = Path("/Applications/Google Chrome.app")
    if sys.platform == "darwin" and chrome.exists():
        subprocess.run(["open", "-a", str(chrome), URL], check=False)
    else:
        webbrowser.open(URL)


def main():
    if service_ready():
        open_page()
        return 0
    command = [sys.executable, str(ROOT / "server.py"), "--mode", "native",
               "--port", "8767", "--models", str(ROOT / "models"),
               "--openpose-python", str(ROOT / "vendor/openpose/build/python"),
               "--net-resolution=-1x256"]
    process = subprocess.Popen(command, cwd=ROOT)
    try:
        for _ in range(60):
            if process.poll() is not None:
                print("服務啟動失敗，請查看上方錯誤訊息。", flush=True)
                return process.returncode or 1
            if service_ready():
                print("網頁已就緒。使用時請保持這個視窗開啟。", flush=True)
                open_page()
                return process.wait()
            time.sleep(0.25)
        print("服務尚未就緒，請查看上方訊息。", flush=True)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    sys.exit(main())
