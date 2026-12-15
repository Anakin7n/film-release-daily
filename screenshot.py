"""Read time labels and show counts from a local Maoyan screenshot."""

from base64 import b64encode
from dataclasses import dataclass, replace
from datetime import date
from functools import lru_cache
import json
from math import cos, radians, sin
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from unicodedata import normalize


MAX_UPLOAD = 10 * 1024 * 1024
SCRIPT = Path(__file__).resolve().parent / "ocr" / "windows-ocr.ps1"
DASHES = "-–—−一"
TIME = r"(?:[01]?\d|2[0-3]):[0-5]\d"
TIME_SLOT = re.compile(rf"({TIME})(?:[{DASHES}]({TIME}|24:00))?")
DATE_PATTERN = re.compile(r"(?<!\d)(20\d{2})(?:[-–—−一./]|年)(\d{1,2})(?:[-–—−一./]|月)(\d{1,2})(?!\d)")
COUNTS = re.compile(r"(?:(?:\d{1,3}(?:,\d{3})+|\d{1,7})|\d{1,5}(?:\.\d{1,3})?万)场?")


class OcrError(ValueError):
    pass


@dataclass(frozen=True)
class Span:
    text: str
    left: float
    top: float
    right: float
    bottom: float

    @property
    def height(self):
        return self.bottom - self.top

    @property
    def middle(self):
        return (self.top + self.bottom) / 2


def compact(text):
    return "".join(normalize("NFKC", text).split()).replace("·", ".")


def correct_tilt(part, width, height, angle):
    angle = radians(angle or 0)
    x = (part.left + part.right - width) / 2
    y = part.middle - height / 2
    dx = x * (cos(angle) - 1) - y * sin(angle)
    dy = x * sin(angle) + y * (cos(angle) - 1)
    return replace(part, left=part.left + dx, right=part.right + dx, top=part.top + dy, bottom=part.bottom + dy)


def clean_time(text):
    text = re.sub(r"(?<=\d)[,.;'、](?=\d{2}(?:[-–—−一]|$))", ":", text)
    return TIME_SLOT.fullmatch(text)


def pack(words):
    return Span(
        compact("".join(word["text"] for word in words)),
        words[0]["x"], min(word["y"] for word in words),
        max(word["x"] + word["w"] for word in words),
        max(word["y"] + word["h"] for word in words),
    )


def line_spans(lines):
    for line in lines:
        words = sorted(line["words"], key=lambda word: word["x"])
        if not words:
            continue
        cutoff = max(word["h"] for word in words) * 0.90
        group = []
        right = 0
        for word in words:
            if group and word["x"] - right > cutoff:
                yield pack(group)
                group = []
            group.append(word)
            right = word["x"] + word["w"]
        if group:
            yield pack(group)


def column_items(items, attribute, tolerance):
    if not items:
        return []
    clusters = [
        [other for other in items if abs(getattr(other, attribute) - getattr(item, attribute)) <= tolerance]
        for item in items
    ]
    return max(clusters, key=len)


def screen_date(lines, before_y):
    dates = set()
    for line in lines:
        if not line["words"] or min(word["y"] for word in line["words"]) >= before_y:
            continue
        for match in DATE_PATTERN.finditer(compact(line["text"])):
            try:
                dates.add(date(*map(int, match.groups())).isoformat())
            except ValueError:
                continue
    return next(iter(dates)) if len(dates) == 1 else None


def read_screen(data):
    width, height, lines = data["width"], data["height"], data["lines"]
    parts = [correct_tilt(part, width, height, data.get("angle")) for part in line_spans(lines)]
    headers = [part for part in parts if part.text.startswith("排片场次")]
    header = min(headers, key=lambda part: part.top, default=None)
    times = [
        part for part in parts
        if part.left < width * 0.36 and clean_time(part.text)
        and (header is None or part.top > header.bottom)
    ]
    times = column_items(times, "left", max(5, width * 0.016))
    groups = {kind: {"rows": [], "unread": []} for kind in ("special", "hourly")}
    first_table_row = min((part.top for part in times), default=height * 0.30)
    result = {"date": screen_date(lines, first_table_row), "groups": groups}
    if not times:
        return result

    left = median(part.left for part in times)
    font_height = median(part.height for part in times)
    numbers = [
        part for part in parts if COUNTS.fullmatch(part.text)
        and part.left > left + font_height * 3.6
        and part.top > font_height * 0.1 and part.bottom < height - font_height * 0.18
    ]

    if header is not None:
        right = header.right
    else:
        # The count column is right-aligned. Its distance from the time column,
        # measured in glyph heights, also survives cropping and resizing.
        nearby = [part for part in numbers if left + font_height * 10 <= part.right <= left + font_height * 18.5]
        cluster = column_items(nearby, "right", max(4, font_height * 0.44))
        right = median(part.right for part in cluster) if cluster else None

    for part in sorted(times, key=lambda item: item.top):
        match = clean_time(part.text)
        start, end = match.groups()
        slot = start.zfill(5) if end is None else f"{start.zfill(5)}–{end.zfill(5)}"
        group = groups["hourly" if end else "special"]
        aligned = [
            num for num in numbers
            if right is not None and abs(num.right - right) <= font_height * 0.75
            and abs(num.middle - part.middle) <= font_height * 1.15
            and font_height * 0.60 <= num.height <= font_height * 1.45
        ]
        if len(aligned) == 1:
            count = aligned[0].text.replace(",", "").removesuffix("场")
            row = {"time": slot, "count": count}
            if end is None:
                row["box"] = (part.left, part.bottom, font_height)
                row["badges"] = [
                    tag.text for tag in parts
                    if part.bottom < tag.middle < part.bottom + font_height * 2.1
                    and part.left - font_height * 0.7 <= tag.left < part.left + font_height * 6
                    and tag.right <= part.left + font_height * 9.3
                    and re.search(r"[^\W\d_]", tag.text)
                    and not clean_time(tag.text)
                ]
            group["rows"].append(row)
        else:
            group["unread"].append(slot)
    return result


def combine_passes(data):
    screens = [read_screen({**reading, "width": data["width"], "height": data["height"]})
               for reading in data["passes"]]
    dates = {screen["date"] for screen in screens if screen["date"]}
    groups = {}
    for kind in ("special", "hourly"):
        readings = [screen["groups"][kind] for screen in screens]
        preferred = max(readings, key=lambda reading: len(reading["rows"]))
        other_counts = {}
        for reading in readings:
            for row in reading["rows"]:
                other_counts.setdefault(row["time"], set()).add(row["count"])
        rows = [row for row in preferred["rows"] if len(other_counts[row["time"]]) == 1]
        unread = [row["time"] for row in preferred["rows"] if len(other_counts[row["time"]]) > 1]
        groups[kind] = {"rows": rows, "unread": list(dict.fromkeys(preferred["unread"] + unread))}
    return {"date": dates.pop() if len(dates) == 1 else None, "groups": groups}


@lru_cache(maxsize=1)
def powershell_command():
    executable = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    encoded = b64encode(SCRIPT.read_text(encoding="utf-8").encode("utf-16-le")).decode("ascii")
    return [str(executable), "-NoLogo", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def run_ocr(path, badges=False):
    env = {**os.environ, "MAOYAN_REPORT_OCR_IMAGE": str(path), "MAOYAN_REPORT_OCR_BADGES": str(int(badges))}
    if sys.platform == "darwin":
        command = [sys.executable, "-B", str(SCRIPT.with_name("macos_ocr.py"))]
        flags = 0
    else:
        command = powershell_command()
        flags = subprocess.CREATE_NO_WINDOW
    try:
        completed = subprocess.run(
            command, env=env, capture_output=True, timeout=25, creationflags=flags, check=True,
        )
        result = json.loads(completed.stdout.decode("utf-8-sig"))
    except subprocess.TimeoutExpired as error:
        raise OcrError("识别耗时过长，请把截图裁成较短的几张后重试。") from error
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        raise OcrError("无法启动本机文字识别，请重试或手填场次。") from error

    error = result.get("error")
    if error == "language":
        if sys.platform == "darwin":
            raise OcrError("本机 Apple Vision 没有提供所需的文字识别语言。")
        raise OcrError("Windows 需要安装中文或英文文字识别语言包。")
    if error == "dimensions":
        raise OcrError("截图过长或分辨率过高，请拆成几张清晰截图。")
    if error == "image":
        raise OcrError("这张截图无法读取，请换一张 JPG 或 PNG 重试。")
    return result


def read_badge_tiles(path, rows):
    from PIL import Image, ImageOps

    tile_height = 148
    tiles = Image.new("L", (510, tile_height * len(rows)), 255)
    with Image.open(path) as original:
        for index, row in enumerate(rows):
            x, y, font = row["box"]
            bounds = (
                max(0, round(x + 1.7 * font)),
                max(0, round(y + 0.2 * font)),
                min(original.width, round(x + 8.8 * font)),
                min(original.height, round(y + 2.2 * font)),
            )
            if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
                continue
            tile = ImageOps.autocontrast(ImageOps.grayscale(original.crop(bounds)))
            tile = ImageOps.contain(tile, (480, 120), Image.Resampling.LANCZOS)
            tiles.paste(tile, (14, index * tile_height + 10))
    output = path.with_name("badges.png")
    tiles.save(output)
    data = run_ocr(output, badges=True)
    for reading in data["passes"]:
        for line in reading["lines"]:
            if not line["words"]:
                continue
            y = median(word["y"] + word["h"] / 2 for word in line["words"])
            position = int(y / tile_height)
            tag = compact(line["text"])
            if 0 <= position < len(rows) and re.search(r"[^\W\d_]", tag):
                rows[position]["badges"].insert(0, tag)


def recognize(content, stopping=None):
    if content.startswith(b"\xff\xd8\xff"):
        suffix = ".jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        suffix = ".png"
    else:
        raise OcrError("请选择 JPG 或 PNG 截图。")
    if os.name != "nt" and sys.platform != "darwin":
        raise OcrError("截图识别需要 Windows 或 macOS 的本机文字识别功能。")
    with TemporaryDirectory(prefix="maoyan-screenshot-") as directory:
        path = Path(directory) / ("screenshot" + suffix)
        path.write_bytes(content)
        passes = run_ocr(path)
        result = combine_passes(passes)
        special = result["groups"]["special"]["rows"]
        if (0 < len(special) <= 50 and (stopping is None or not stopping.is_set())
                and any(reading["language"].startswith("zh") for reading in passes["passes"])):
            try:
                read_badge_tiles(path, special)
            except (OcrError, OSError, ValueError):
                pass
        for row in special:
            del row["box"]
            row["badges"] = list(dict.fromkeys(row["badges"]))
    return result
