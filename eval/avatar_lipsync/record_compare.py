"""Quay video so sánh khẩu hình DH_live trước/sau bằng Firefox headless (geckodriver, không cần selenium).

    python eval/avatar_lipsync/record_compare.py --before-rev 0624e96 --out eval/results/avatar_lipsync \\
        --name compare_load --load-ms 30 clip1.wav clip2.wav

before/ là renderer ở revision git cũ (index.html, bridge.js, MiniLive2.js), after/ là working tree; tài nguyên
lớn (WASM, video, landmark) giống nhau. compare.html đóng vai phòng gọi, gửi cùng WAV 16 kHz cho hai bên và ghi
canvas ghép + tiếng. Không có geckodriver thì dùng --serve rồi mở URL in ra bằng trình duyệt bất kỳ và bấm nút.
"""

import argparse
import base64
import functools
import http.server
import json
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DH_LIVE = ROOT / "src/frontend/public/dh-live"
RENDERER_FILES = ("index.html", "bridge.js", "js/MiniLive2.js")


def build_site(before_rev: str, clips: list[Path]) -> Path:
    site = Path(tempfile.mkdtemp(prefix="dh-live-compare-"))
    for side in ("before", "after"):
        shutil.copytree(DH_LIVE, site / side)
    for name in RENDERER_FILES:
        old = subprocess.run(["git", "show", f"{before_rev}:src/frontend/public/dh-live/{name}"], cwd=ROOT,
                             check=True, capture_output=True).stdout
        (site / "before" / name).write_bytes(old)
    shutil.copy(Path(__file__).with_name("compare.html"), site / "compare.html")
    for clip in clips:
        shutil.copy(clip, site / clip.name)
    return site


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(site: Path, port: int) -> http.server.ThreadingHTTPServer:
    handler = functools.partial(QuietHandler, directory=str(site))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class Gecko:
    """WebDriver tối giản qua HTTP tới geckodriver."""

    def __init__(self, binary: str, port: int):
        self.base = f"http://127.0.0.1:{port}"
        self.proc = subprocess.Popen([binary, "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                urllib.request.urlopen(self.base + "/status", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        prefs = {"media.autoplay.default": 0, "media.autoplay.blocking_policy": 0}
        caps = {"capabilities": {"alwaysMatch": {"moz:firefoxOptions": {"args": ["-headless"], "prefs": prefs}}}}
        self.session = self.call("POST", "/session", caps)["sessionId"]
        self.call("POST", f"/session/{self.session}/timeouts", {"script": 600_000})

    def call(self, method: str, path: str, body: dict | None = None):
        request = urllib.request.Request(self.base + path, data=json.dumps(body).encode() if body is not None else None,
                                         method=method, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=900) as response:
            return json.loads(response.read())["value"]

    def run_async(self, script: str):
        return self.call("POST", f"/session/{self.session}/execute/async", {"script": script, "args": []})

    def close(self):
        try:
            self.call("DELETE", f"/session/{self.session}")
        finally:
            try:
                self.proc.terminate()
            except PermissionError:  # geckodriver bản snap đổi tiến trình; đóng session đã tắt Firefox
                pass


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("clips", nargs="+", type=Path, help="WAV PCM16 mono 16 kHz, phát lần lượt")
    parser.add_argument("--before-rev", required=True, help="revision git của renderer cũ")
    parser.add_argument("--out", type=Path, default=ROOT / "eval/results/avatar_lipsync")
    parser.add_argument("--name", default="compare")
    parser.add_argument("--load-ms", type=int, default=0, help="chiếm CPU mỗi 40 ms để giả lập máy yếu")
    parser.add_argument("--port", type=int, default=8790)
    parser.add_argument("--geckodriver", default="geckodriver")
    parser.add_argument("--serve", action="store_true", help="chỉ phục vụ trang để tự mở và bấm ghi")
    args = parser.parse_args()

    site = build_site(args.before_rev, args.clips)
    server = serve(site, args.port)
    url = f"http://127.0.0.1:{args.port}/compare.html?clips={','.join(c.name for c in args.clips)}&load_ms={args.load_ms}"
    try:
        if args.serve:
            print(url)
            input("Mở URL trên, bấm 'Ghi so sánh'; Enter để dừng server.")
            return
        driver = Gecko(args.geckodriver, args.port + 1)
        try:
            driver.call("POST", f"/session/{driver.session}/url", {"url": url})
            result = driver.run_async("window.recordForDriver().then(arguments[0], e => arguments[0]({error: String(e)}))")
        finally:
            driver.close()
        if "error" in result:
            raise SystemExit(result["error"])
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{args.name}.webm").write_bytes(base64.b64decode(result.pop("webm_base64")))
        result.pop("blob", None)
        result |= {"before_rev": args.before_rev, "browser": "Firefox headless", "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        (args.out / f"{args.name}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        print(json.dumps(result, ensure_ascii=False))
    finally:
        server.shutdown()
        shutil.rmtree(site, ignore_errors=True)


if __name__ == "__main__":
    main()
