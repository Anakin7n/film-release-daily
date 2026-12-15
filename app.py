"""Launch the local release-report editor in the default Windows browser."""

from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic, sleep
from urllib.parse import parse_qs, quote, urlsplit
import webbrowser

import requests

import maoyan
import screenshot


PORT = 58176
HOST = f"127.0.0.1:{PORT}"
ORIGIN = f"http://{HOST}"
IDENTITY = "maoyan-release-daily"
VERSION = 7
WEB = Path(__file__).resolve().parent / "web"
STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/report.js": ("report.js", "text/javascript; charset=utf-8"),
}


def export_word(blocks):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Mm, Pt

    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.top_margin = section.bottom_margin = Mm(25.4)
    section.left_margin = section.right_margin = Mm(31.75)
    normal = document.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(11)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.2

    for block in blocks:
        kind = block["kind"]
        paragraph = document.add_paragraph()
        run = paragraph.add_run(block["text"])
        if kind in {"title", "section", "subheading"}:
            paragraph.paragraph_format.keep_with_next = True
            run.bold = True
        if kind == "title":
            run.font.size = Pt(16)
            paragraph.paragraph_format.space_after = Pt(9)
        if kind == "section":
            paragraph.paragraph_format.space_before = Pt(9)

    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class ReportServer(ThreadingHTTPServer):
    # Finish requests already in progress so their browser and OCR helpers can close.
    daemon_threads = False

    def __init__(self, address, handler):
        self.stopping = Event()
        self._page_lock = Lock()
        self._pages = 0
        self._idle_deadline = monotonic() + 45
        super().__init__(address, handler)

    def page_opened(self):
        with self._page_lock:
            if self.stopping.is_set():
                return False
            self._pages += 1
            return True

    def page_closed(self):
        with self._page_lock:
            self._pages -= 1
            if self._pages == 0:
                # Allow a page refresh or another open tab to take over the connection.
                self._idle_deadline = monotonic() + 4

    def request_stop(self, *, idle=False):
        with self._page_lock:
            if self.stopping.is_set() or (idle and (self._pages or monotonic() < self._idle_deadline)):
                return
            self.stopping.set()
        Thread(target=self.shutdown, daemon=True).start()

    def service_actions(self):
        self.request_stop(idle=True)


class Handler(BaseHTTPRequestHandler):
    timeout = 12

    def log_message(self, *_args):
        pass

    def send_content(self, data, mime, status=200, headers=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError, BrokenPipeError):
            pass

    def send_json(self, data, status=200):
        self.send_content(json.dumps(data, ensure_ascii=False).encode("utf-8"),
                          "application/json; charset=utf-8", status)

    def local_request(self):
        origin = self.headers.get("Origin")
        valid = (self.headers.get("Host") == HOST
                 and origin in (None, ORIGIN)
                 and self.headers.get("Sec-Fetch-Site") != "cross-site")
        if not valid:
            self.send_json({"error": "此应用仅接受本机页面访问"}, 403)
        return valid

    def do_GET(self):
        if not self.local_request():
            return
        url = urlsplit(self.path)
        static = STATIC.get(url.path)
        if static:
            name, mime = static
            self.send_content((WEB / name).read_bytes(), mime)
            return
        if url.path == "/favicon.ico":
            self.send_content(b"", "image/x-icon", 204)
            return
        if url.path == "/api/health":
            self.send_json({"app": IDENTITY, "version": VERSION})
            return
        if url.path == "/api/presence":
            self.keep_page_open()
            return
        if url.path not in {"/api/catalogue", "/api/metrics"}:
            self.send_json({"error": "页面不存在"}, 404)
            return
        query = parse_qs(url.query)
        day = query.get("date", [""])[0]
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
                raise ValueError
            date.fromisoformat(day)
            name = query.get("name", [""])[0].strip()
            movie_id = query.get("movieId", [""])[0]
            movie_id = int(movie_id) if movie_id else None
            if url.path == "/api/metrics" and not 0 < len(name) <= 150:
                raise ValueError
        except ValueError:
            self.send_json({"error": "请选择有效日期并填写影片名称"}, 400)
            return
        try:
            if url.path == "/api/catalogue":
                self.send_json({"date": day, "movies": maoyan.catalogue(day, stopping=self.server.stopping)})
            else:
                self.send_json(maoyan.lookup(day, name, movie_id, stopping=self.server.stopping))
        except ValueError as error:
            self.send_json({"error": str(error)}, 502)
        except Exception:
            logging.exception("Maoyan lookup failed")
            self.send_json({"error": "猫眼网页暂时无法读取，请稍后重试或手工填写"}, 502)

    def do_POST(self):
        if not self.local_request():
            return
        if self.path == "/api/quit":
            self.send_json({"ok": True})
            self.server.request_stop()
            return
        if self.path == "/api/ocr":
            self.recognize_screenshot()
            return
        if self.path != "/api/word":
            self.send_json({"error": "页面不存在"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 300_000:
                raise ValueError
            payload = json.loads(self.rfile.read(length))
            blocks = payload["blocks"]
            filename = str(payload["title"])[:90]
            if not isinstance(blocks, list) or not 0 < len(blocks) <= 1000:
                raise ValueError
            for block in blocks:
                if (block["kind"] not in {"title", "section", "subheading", "text"}
                        or not isinstance(block["text"], str)
                        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", block["text"])):
                    raise ValueError
            result = export_word(blocks)
        except (ValueError, KeyError, TypeError):
            self.send_json({"error": "日报内容过长或含有无法写入 Word 的字符"}, 400)
            return
        except Exception:
            logging.exception("Word export failed")
            self.send_json({"error": "Word 导出失败，请尝试复制日报"}, 500)
            return
        self.send_content(
            result,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}.docx"},
        )

    def keep_page_open(self):
        if not self.server.page_opened():
            self.send_json({"error": "程序正在退出"}, 503)
            return
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"retry: 1000\n\n")
            while not self.server.stopping.wait(1):
                self.wfile.write(b": present\n\n")
        except OSError:
            pass
        finally:
            self.server.page_closed()

    def recognize_screenshot(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= screenshot.MAX_UPLOAD:
                raise screenshot.OcrError("请选择一张不超过 10 MB 的截图。")
            data = screenshot.recognize(self.rfile.read(length), stopping=self.server.stopping)
        except screenshot.OcrError as error:
            self.send_json({"error": str(error)}, 400)
            return
        except Exception:
            logging.exception("Screenshot recognition failed")
            self.send_json({"error": "截图识别失败，请换一张图片或手填场次。"}, 500)
            return
        self.send_json(data)


def open_editor():
    if os.name == "nt":
        os.startfile(ORIGIN)
    elif sys.platform == "darwin":
        subprocess.run(["/usr/bin/open", ORIGIN], check=True)
    else:
        webbrowser.open(ORIGIN)


def running_version():
    try:
        old = requests.get(ORIGIN + "/api/health", timeout=1).json()
        if old.get("app") == IDENTITY:
            return int(old.get("version", 1))
    except (requests.RequestException, ValueError, AttributeError, TypeError):
        pass
    return None


def main():
    running = running_version()
    if running is not None and running >= VERSION:
        if "--no-browser" not in sys.argv:
            open_editor()
        return

    deadline = monotonic()
    if running is not None:
        try:
            requests.post(ORIGIN + "/api/quit", timeout=2).raise_for_status()
            deadline = monotonic() + 5
        except requests.RequestException:
            pass
    while True:
        try:
            server = ReportServer(("127.0.0.1", PORT), Handler)
            break
        except OSError:
            if monotonic() >= deadline:
                if running_version() == VERSION:
                    if "--no-browser" not in sys.argv:
                        open_editor()
                elif os.name == "nt":
                    import ctypes
                    ctypes.windll.user32.MessageBoxW(None, f"本机端口 {PORT} 已被占用。", "发行日报", 0x10)
                elif sys.platform == "darwin":
                    subprocess.run(
                        ["/usr/bin/osascript", "-e", f'display alert "发行日报" message "本机端口 {PORT} 已被占用。"'],
                        check=False,
                    )
                return
            sleep(0.2)

    with server:
        if "--no-browser" not in sys.argv:
            Thread(target=open_editor, daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    if getattr(sys, "frozen", False):
        state_folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MaoyanDailyReport"
        state_folder.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=state_folder / "app.log", encoding="utf-8", level=logging.WARNING)
    elif sys.platform == "darwin" and os.environ.get("MAOYAN_REPORT_PACKAGED") == "1":
        state_folder = Path.home() / "Library" / "Logs" / "MaoyanDailyReport"
        state_folder.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=state_folder / "app.log", encoding="utf-8", level=logging.WARNING)
    main()
