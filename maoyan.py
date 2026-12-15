"""Read the nationwide public Maoyan schedule and box-office pages."""

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import json
import re
import sys
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs, urlsplit

import requests


ZONE = timezone(timedelta(hours=8))
BASE = "https://piaofang.maoyan.com"
SESSION = BASE + "/session"
DASHBOARD = BASE + "/i/dashboard/movie"
PERCENT = re.compile(r"(?:100(?:\.0+)?|\d{1,2}(?:\.\d+)?)%")

_calibration = {}
_cache = {}
_cache_lock = Lock()
_browser_lock = Lock()


def today():
    return datetime.now(ZONE).date().isoformat()


def read_session(day, golden=False, seats=False):
    # The initial HTML uses 0 for seats, unlike the control's /session/query request.
    params = {"date": day, "periodType": int(golden), "orderType": int(not seats)}
    response = requests.get(SESSION, params=params, timeout=(4, 7))
    response.raise_for_status()
    match = re.search(r'"pageData"\s*:\s*', response.text)
    if not match:
        raise ValueError("猫眼排片页数据结构变化")
    data, _ = json.JSONDecoder().raw_decode(response.text, match.end())
    if not data.get("movieRankList") or not data.get("totalCount"):
        raise ValueError("猫眼排片页未公布该日期的数据")
    return data


def movie_entries(rows):
    return {row["movieId"]: row for row in rows if row.get("movieId", 0) > 0}


def catalogue(day, stopping=None):
    try:
        return [
            {"id": movie["movieId"], "name": movie["movieName"]}
            for movie in movie_entries(read_session(day)["movieRankList"]).values()
        ]
    except (requests.RequestException, ValueError):
        rows = read_dashboard(day, None, decode_metrics=False, stopping=stopping)["movies"]
        return [{"id": key, "name": row["name"]} for key, row in rows.items()]


def open_dashboard(browser, day):
    page = browser.new_page(viewport={"width": 375, "height": 812})
    date_code = day.replace("-", "")

    def is_day(response):
        url = urlsplit(response.url)
        if (url.hostname != "piaofang.maoyan.com"
                or url.path != "/i/api/encrypt/dashboard-ajax/movie"
                or response.status != 200):
            return False
        clean_query = parse_qs(url.query)
        default = [date_code] if day == today() else []
        return clean_query.get("showDate", default) == [date_code]

    try:
        with page.expect_response(is_day, timeout=13000) as event:
            page.goto(f"{DASHBOARD}?date={day}", wait_until="commit", timeout=12000)
        data = event.value.json()
        if not data.get("movieList", {}).get("list"):
            raise ValueError("猫眼票房榜未公布该日期的数据")
        return page, data
    except Exception:
        page.close()
        raise


def private_digits(data):
    counts = (str(row.get("showCount", "")) for row in data["movieList"]["list"])
    return sorted({char for count in counts for char in count
                   if "\ue000" <= char <= "\uf8ff"})


def decode(raw, digits):
    return "".join(digits.get(char, char) for char in str(raw))


def calibrate(data, session):
    """Match displayed digit glyphs against same-date counts on the public schedule."""
    glyphs = private_digits(data)
    if len(glyphs) != 10:
        raise ValueError("猫眼票房榜的数字字形有变化")
    votes = {glyph: [0] * 10 for glyph in glyphs}
    schedule = movie_entries(session["movieRankList"])
    pairs = []
    for row in data["movieList"]["list"]:
        record = schedule.get(row["movieInfo"]["movieId"])
        if record is None:
            continue
        raw, count = str(row["showCount"]).replace(",", ""), str(record["count"])
        if len(raw) != len(count):
            continue
        pairs.append((raw, count))
        for char, digit in zip(raw, count):
            if char in votes:
                votes[char][int(digit)] += 1

    @lru_cache(None)
    def best(index, used):
        if index == len(glyphs):
            return 0, ()
        scores = []
        for digit in range(10):
            if used & (1 << digit):
                continue
            score, tail = best(index + 1, used | (1 << digit))
            scores.append((score + votes[glyphs[index]][digit], (digit,) + tail))
        return max(scores)

    _, numbers = best(0, 0)
    for glyph, digit in zip(glyphs, numbers):
        support = votes[glyph]
        if support[digit] < 1 or support[digit] <= max(support[:digit] + support[digit + 1:]):
            raise ValueError("猫眼排片页和票房榜的场次未能相互校验")
    digits = dict(zip(glyphs, map(str, numbers)))
    verified = sum(decode(raw, digits) == count for raw, count in pairs)
    if verified < 4 or verified * 2 < len(pairs):
        raise ValueError("猫眼排片页和票房榜的场次未能相互校验")
    return digits


FONT_URL = re.compile(r'url\(["\']?((?:https:)?//[\w.-]+/[^"\')]+\.woff2?)["\']?\)')


def font_url(data):
    match = FONT_URL.search(data.get("fontStyle", ""))
    if match is None:
        raise ValueError("猫眼票房榜缺少网页数字字体")
    url = match[1]
    return "https:" + url if url.startswith("//") else url


def render_digits(page, data, glyphs):
    return page.evaluate(
        """async ({chars, url}) => {
            const font = new FontFace('report-digits', 'url("' + url + '")');
            await Promise.race([
                font.load(),
                new Promise((_, reject) => setTimeout(() => reject(Error('Font timed out')), 6500))
            ]);
            document.fonts.add(font);
            const canvas = document.createElement('canvas');
            canvas.width = 80;
            canvas.height = 90;
            const context = canvas.getContext('2d', {willReadFrequently: true});
            context.font = '64px report-digits';
            return Object.fromEntries(chars.map(char => {
                context.clearRect(0, 0, 80, 90);
                context.fillText(char, 8, 70);
                const rgba = context.getImageData(0, 0, 80, 90).data;
                let bitmap = '';
                for (let i = 3; i < rgba.length; i += 4) bitmap += rgba[i] > 127 ? '1' : '0';
                return [char, bitmap];
            }));
        }""",
        {"chars": list(glyphs), "url": font_url(data)},
    )


def reference_digits(browser, current_day):
    from playwright.sync_api import Error

    previous_day = (date.fromisoformat(current_day) - timedelta(days=1)).isoformat()
    # Yesterday's settled counts stay in sync across both pages more reliably.
    for day in (previous_day, current_day):
        try:
            page, data = open_dashboard(browser, day)
            try:
                digits = calibrate(data, read_session(day))
                return font_url(data), digits, render_digits(page, data, digits)
            finally:
                page.close()
        except (Error, ValueError, requests.RequestException):
            continue
    raise ValueError("猫眼网页数字暂时无法相互校验")


def dashboard_digits(browser, page, day, data, session):
    glyphs = private_digits(data)
    if not glyphs and any(str(row.get("showCount", "")).isdigit()
                          for row in data["movieList"]["list"]):
        return {}
    if session:
        try:
            return calibrate(data, session)
        except ValueError:
            pass
    current_day = today()
    if current_day not in _calibration:
        reference = reference_digits(browser, current_day)
        _calibration.clear()
        _calibration[current_day] = reference
    reference_url, digits, shapes = _calibration[current_day]
    if font_url(data) == reference_url and set(glyphs) == set(digits):
        return digits
    bitmaps = render_digits(page, data, glyphs)
    result = {}
    for char, bitmap in bitmaps.items():
        distances = sorted(
            (sum(a != b for a, b in zip(bitmap, known)), digits[glyph])
            for glyph, known in shapes.items()
        )
        if distances[0][0] > 250 or distances[1][0] - distances[0][0] < 50:
            raise ValueError(f"猫眼 {day} 的网页数字无法可靠辨认")
        result[char] = distances[0][1]
    if len(result) != 10 or len(set(result.values())) != 10:
        raise ValueError("猫眼票房榜的数字字形不完整")
    return result


def number(raw, digits):
    value = decode(raw, digits).replace(",", "")
    return int(value) if re.fullmatch(r"[0-9]+", value) else None


def percent(raw, digits):
    value = decode(raw, digits)
    return value if PERCENT.fullmatch(value) else None


def scaled_value(raw, digits, unit):
    if isinstance(raw, dict):
        raw = f'{raw.get("num", "")}{raw.get("unit", "")}'
    value = decode(raw, digits).replace(",", "").strip()
    if value.endswith(unit):
        value = value[:-len(unit)].strip()
    if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?[万亿]?", value):
        return value + unit
    return None


def film_metrics(row, digits, position):
    info = row["movieInfo"]
    metrics = {"name": info["movieName"], "releaseInfo": info.get("releaseInfo") or None}
    if digits is None:
        return metrics
    metrics.update({
        "shows": number(row.get("showCount"), digits),
        "schedule": percent(row.get("showCountRate"), digits),
        "box": percent(row.get("boxRate"), digits),
        "boxAmount": scaled_value(row.get("boxSplitUnit"), digits, "元"),
        "splitBoxAmount": scaled_value(row.get("splitBoxSplitUnit"), digits, "元"),
        "splitBoxShare": percent(row.get("splitBoxRate"), digits),
        "totalBoxAmount": scaled_value(row.get("sumBoxDesc"), digits, "元"),
        "totalSplitBoxAmount": scaled_value(row.get("sumSplitBoxDesc"), digits, "元"),
        "admissionsPerShow": scaled_value(row.get("avgShowView"), digits, "人"),
        "occupancy": percent(row.get("avgSeatView"), digits),
    })
    if metrics["boxAmount"] is not None:
        metrics["boxRank"] = position
    return metrics


@contextmanager
def browser_slot(stopping):
    with _browser_lock:
        if stopping is not None and stopping.is_set():
            raise ValueError("程序正在退出")
        yield


def read_dashboard(day, session, decode_metrics=True, stopping=None):
    from playwright.sync_api import Error, sync_playwright

    with browser_slot(stopping), sync_playwright() as playwright:
        channels = (None, "chrome", "msedge") if sys.platform == "darwin" else ("msedge", "chrome")
        for channel in channels:
            if stopping is not None and stopping.is_set():
                raise ValueError("程序正在退出")
            try:
                browser = playwright.chromium.launch(channel=channel, headless=True, timeout=8000)
                break
            except Error:
                continue
        else:
            if sys.platform == "darwin":
                raise ValueError("取数浏览器启动失败，可重新解压应用后重试")
            raise ValueError("打开猫眼票房榜需要已安装的 Microsoft Edge 或 Google Chrome")
        try:
            page, data = open_dashboard(browser, day)
            digits = None
            if decode_metrics and (stopping is None or not stopping.is_set()):
                try:
                    digits = dashboard_digits(browser, page, day, data, session)
                except (Error, ValueError, requests.RequestException):
                    pass
            movies = data["movieList"]
            market = {}
            if digits is not None:
                nation = movies.get("nationBoxInfo", {})
                market = {
                    "market": scaled_value(nation.get("showCountDesc"), digits, "场"),
                    "marketBox": scaled_value(nation.get("nationBoxSplitUnit"), digits, "元"),
                    "marketSplitBox": scaled_value(nation.get("nationSplitBoxSplitUnit"), digits, "元"),
                    "marketTickets": scaled_value(nation.get("viewCountDesc"), digits, "张"),
                }
            rows = {
                row["movieInfo"]["movieId"]: film_metrics(row, digits, position)
                for position, row in enumerate(movies["list"], start=1)
            }
            return {"movies": rows, "market": market, "decoded": digits is not None}
        finally:
            browser.close()


def get_snapshot(day, stopping=None):
    with _cache_lock:
        cached = _cache.get(day)
        if cached and monotonic() - cached[0] < 25:
            return cached[1]

    from concurrent.futures import ThreadPoolExecutor

    def safe_session(options):
        try:
            return read_session(day, *options)
        except (requests.RequestException, ValueError, KeyError):
            return {}

    options = [(False, False), (True, False), (False, True), (True, True)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        session, gold, seats, gold_seats = pool.map(safe_session, options)
    if seats.get("totalCount", 0) <= session.get("totalCount", 0):
        seats = {}
    if gold_seats.get("totalCount", 0) <= gold.get("totalCount", 0):
        gold_seats = {}

    messages = []
    dashboard = None
    try:
        dashboard = read_dashboard(day, session, stopping=stopping)
    except Exception as error:
        if isinstance(error, ValueError):
            messages.append(str(error))
        else:
            messages.append("猫眼票房榜暂时无法读取，可重试或手填票房类指标")
    snapshot = (session, gold, seats, gold_seats, dashboard, messages,
                datetime.now(ZONE).isoformat(timespec="seconds"))
    if session or dashboard or gold or seats or gold_seats:
        with _cache_lock:
            if len(_cache) >= 30:
                _cache.pop(next(iter(_cache)))
            _cache[day] = monotonic(), snapshot
    return snapshot


def lookup(day, name, movie_id=None, stopping=None):
    session, gold, seats, gold_seats, dashboard, notes, fetched = get_snapshot(day, stopping)
    messages = list(notes)
    schedule, golden, seat_rank, gold_seat_rank = (
        movie_entries(ranking.get("movieRankList", []))
        for ranking in (session, gold, seats, gold_seats)
    )
    dash = dashboard["movies"] if dashboard else {}
    movies = {key: row["name"] for key, row in dash.items()}
    for ranking in (gold_seat_rank, seat_rank, golden, schedule):
        movies.update({key: row["movieName"] for key, row in ranking.items()})
    matches = [key for key, label in movies.items() if label == name]
    if movie_id not in matches:
        movie_id = matches[0] if len(matches) == 1 else None
    ranked = schedule.get(movie_id, {})
    detailed = {key: value for key, value in dash.get(movie_id, {}).items() if key != "name"}
    gold_row = golden.get(movie_id, {})
    seat_row = seat_rank.get(movie_id, {})
    gold_seat_row = gold_seat_rank.get(movie_id, {})
    shows = ranked.get("count", detailed.get("shows"))
    golden_shows = gold_row.get("count")
    # The website's golden-period ranking divides by nationwide golden-period shows.
    # The daily report divides by the film's own all-day shows.
    golden_share = (f"{golden_shows / shows:.1%}"
                    if golden_shows is not None and shows and golden_shows <= shows else None)
    if len(matches) > 1 and movie_id is None:
        messages.append("找到同名影片，请通过选片窗口选择对应影片编号")
    elif movie_id is None:
        messages.append(f"猫眼数据中未找到《{name}》，请核对片名或手填")
    if dashboard and not dashboard["decoded"]:
        messages.append("票房榜数字校验未通过，相关指标已留待填写")
    metrics = {
        **(dashboard["market"] if dashboard else {}),
        **detailed,
        "marketGold": gold.get("totalCount"),
        "marketSeats": seats.get("totalCount"),
        "marketGoldSeats": gold_seats.get("totalCount"),
        "shows": shows,
        "schedule": ranked.get("countRate", detailed.get("schedule")),
        "box": detailed.get("box"),
        "gold": golden_shows,
        "goldShare": golden_share,
        "goldSchedule": gold_row.get("countRate"),
        "seats": seat_row.get("count"),
        "seatShare": seat_row.get("countRate"),
        "goldSeats": gold_seat_row.get("count"),
        "goldSeatShare": gold_seat_row.get("countRate"),
    }
    metrics["market"] = session.get("totalCount", metrics.get("market"))
    choices = [{"id": key, "name": movies[key]} for key in matches] if len(matches) > 1 else []
    return {"date": day, "movieId": movie_id, "metrics": metrics, "choices": choices,
            "presale": day > today(),
            "messages": messages, "fetched": fetched}
