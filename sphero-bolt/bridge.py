#!/usr/bin/env python3
"""Raspberry Pi bridge between the DJI Tello and the tracker web page.

Browsers cannot send UDP or decode the Tello's raw H.264 stream, so this program
serves the web page on http://localhost:8000, turns the video into MJPEG and
passes flight commands to the drone.

    python3 pi/bridge.py              # real Tello (join its Wi-Fi first)
    python3 pi/bridge.py --simulate   # no drone needed
"""
import argparse
import json
import math
import socket
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np

TELLO = ("192.168.10.1", 8889)
STATE_PORT = 8890
VIDEO_URL = "udp://0.0.0.0:11111?overrun_nonfatal=1&fifo_size=5000000"
RC_TIMEOUT = 0.5       # no stick input for this long -> hover
PAGE_TIMEOUT = 5.0     # web page silent for this long -> land
MIN_BATTERY = 15


def clamp(value):
    return max(-100, min(100, int(value)))


class Drone:
    def __init__(self, simulate):
        self.simulate = simulate
        self.lock = threading.Lock()
        self.rc = (0, 0, 0, 0)
        self.rc_time = 0.0
        self.page_time = time.monotonic()
        self.airborne = False
        self.battery = 100 if simulate else None
        self.height = 0
        self.last_reply = ""
        self.state_time = 0.0
        self.jpeg = None
        self.frame_id = 0
        self.new_frame = threading.Condition()
        self.cam = [0.0, 0.0]          # simulated camera position
        if not simulate:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.bind(("", 8889))

    # ---- commands ---------------------------------------------------------
    def send(self, text):
        if self.simulate:
            return
        try:
            self.sock.sendto(text.encode(), TELLO)
        except OSError as exc:
            self.last_reply = f"send failed: {exc}"

    def connect(self):
        self.send("command")
        time.sleep(0.3)
        self.send("streamon")

    def connected(self):
        return self.simulate or time.monotonic() - self.state_time < 2.0

    def command(self, name):
        if name == "connect":
            self.connect()
        elif name == "takeoff":
            if not self.connected():
                return False, "No drone. Join the TELLO Wi-Fi, then press Connect."
            if self.battery is not None and self.battery < MIN_BATTERY:
                return False, f"Battery too low ({self.battery}%)."
            with self.lock:
                self.rc, self.airborne = (0, 0, 0, 0), True
            self.send("takeoff")
        elif name in ("land", "emergency"):
            with self.lock:
                self.rc, self.airborne = (0, 0, 0, 0), False
            # UDP can drop packets, so send the safety commands more than once.
            for _ in range(3):
                self.send(name)
                time.sleep(0.05)
        else:
            return False, "Unknown command."
        return True, "ok"

    def set_rc(self, a, b, c, d):
        with self.lock:
            self.rc = (clamp(a), clamp(b), clamp(c), clamp(d))
            self.rc_time = time.monotonic()

    def status(self):
        return {"bridge": True, "simulate": self.simulate, "connected": self.connected(),
                "airborne": self.airborne, "battery": self.battery, "height": self.height,
                "video": self.jpeg is not None, "reply": self.last_reply}

    # ---- background threads ----------------------------------------------
    def control_loop(self):
        """20 Hz: forwards the sticks. This also stops the Tello's 15 s auto-land,
        so the page watchdog below must land it if the browser disappears."""
        while True:
            now = time.monotonic()
            if self.airborne and now - self.page_time > PAGE_TIMEOUT:
                print("Web page stopped responding - landing.")
                self.command("land")
            if self.connected():
                rc = self.rc if now - self.rc_time < RC_TIMEOUT else (0, 0, 0, 0)
                self.send("rc %d %d %d %d" % rc)
                if self.simulate and self.airborne:
                    self.cam[0] += (rc[3] + rc[0]) * 0.15
                    self.cam[1] += (rc[1] - rc[2]) * 0.10
                    self.height = 100
                elif self.simulate:
                    self.height = 0
            time.sleep(0.05)

    def reply_loop(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(1024)
                if addr[0] == TELLO[0]:
                    self.last_reply = data.decode(errors="ignore").strip()
            except OSError:
                time.sleep(0.5)

    def state_loop(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind(("", STATE_PORT))
        while True:
            data, addr = sock.recvfrom(1024)
            if addr[0] != TELLO[0]:
                continue
            fields = dict(p.split(":", 1) for p in data.decode(errors="ignore").split(";") if ":" in p)
            self.state_time = time.monotonic()
            try:
                self.battery, self.height = int(fields["bat"]), int(fields["h"])
            except (KeyError, ValueError):
                pass

    def publish(self, frame):
        ok, buf = cv2.imencode(".jpg", cv2.resize(frame, (640, 360)), [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with self.new_frame:
                self.jpeg = buf.tobytes()
                self.frame_id += 1
                self.new_frame.notify_all()

    def video_loop(self):
        if self.simulate:
            return self.fake_video()
        while True:
            capture = cv2.VideoCapture(VIDEO_URL, cv2.CAP_FFMPEG)
            while capture.isOpened():
                ok, frame = capture.read()
                if not ok:
                    break
                self.publish(frame)
            capture.release()
            self.jpeg = None
            time.sleep(1)

    def fake_video(self):
        """A magenta ball wandering over a grey floor; flying moves the view."""
        start = time.monotonic()
        while True:
            t = time.monotonic() - start
            frame = np.full((360, 640, 3), (80, 85, 90), np.uint8)
            for x in range(int(-self.cam[0]) % 80, 640, 80):
                cv2.line(frame, (x, 0), (x, 359), (110, 115, 120), 1)
            for y in range(int(self.cam[1]) % 60, 360, 60):
                cv2.line(frame, (0, y), (639, y), (110, 115, 120), 1)
            x = 320 + 170 * math.sin(t * 0.7) - self.cam[0]
            y = 180 + 90 * math.sin(t * 1.1) + self.cam[1]
            cv2.circle(frame, (int(x), int(y)), 16, (255, 0, 255), -1)
            self.publish(frame)
            time.sleep(1 / 30)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def __init__(self, *args, drone, **kwargs):
        self.drone = drone
        super().__init__(*args, **kwargs)

    def log_message(self, *args):
        pass

    def local_host(self):
        """Refuse other host names, so another website cannot reach the drone."""
        host = self.headers.get("Host", "").rsplit(":", 1)[0]
        return not self.server.local_only or host in ("localhost", "127.0.0.1")

    def reply_json(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.local_host():
            return self.send_error(403)
        path = self.path.split("?")[0]
        if path == "/api/status":
            return self.reply_json(200, self.drone.status())
        if path == "/video":
            return self.stream()
        super().do_GET()

    def do_POST(self):
        # The custom header cannot be sent cross-site without permission.
        if not self.local_host() or self.headers.get("X-Bridge") != "1":
            return self.send_error(403)
        try:
            length = min(int(self.headers.get("Content-Length", 0)), 1024)
            body = json.loads(self.rfile.read(length) or b"{}")
            self.drone.page_time = time.monotonic()
            if self.path == "/api/rc":
                self.drone.set_rc(body["a"], body["b"], body["c"], body["d"])
                return self.reply_json(200, self.drone.status())
            if self.path == "/api/cmd":
                ok, message = self.drone.command(body["cmd"])
                return self.reply_json(200, {"ok": ok, "message": message})
        except (ValueError, KeyError, TypeError):
            return self.send_error(400)
        self.send_error(404)

    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        seen = 0
        try:
            while True:
                with self.drone.new_frame:
                    self.drone.new_frame.wait_for(lambda: self.drone.frame_id != seen, timeout=2)
                    seen, jpeg = self.drone.frame_id, self.drone.jpeg
                if jpeg:
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpeg))
                    self.wfile.write(jpeg + b"\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--simulate", action="store_true", help="fake drone and video")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--lan", action="store_true",
                        help="allow other devices on the network (they can fly the drone)")
    args = parser.parse_args()

    web = root / "dist" if (root / "dist" / "tracker.html").exists() else root / "web"
    drone = Drone(args.simulate)
    server = ThreadingHTTPServer(("0.0.0.0" if args.lan else "127.0.0.1", args.port),
                                 partial(Handler, drone=drone, directory=str(web)))
    server.local_only = not args.lan
    server.daemon_threads = True

    loops = [drone.control_loop, drone.video_loop]
    if not args.simulate:
        loops += [drone.reply_loop, drone.state_loop]
    for loop in loops:
        threading.Thread(target=loop, daemon=True).start()
    if not args.simulate:
        drone.connect()

    print(f"Open http://localhost:{args.port}/tracker.html in Chromium on this Pi")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if drone.airborne:
            drone.command("land")


if __name__ == "__main__":
    main()
