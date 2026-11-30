# SPDX-License-Identifier: GPL-3.0-or-later
"""Read time-tagged UTF-8 LRC lyrics for the current Windows media session."""
import bisect
import json
import re
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STAMP = re.compile(r"\[(\d{1,4}):([0-5]\d)(?:[.:](\d{1,3}))?\]")
MAX_BYTES = 512 * 1024


def parse_lrc(text):
    offset = re.search(r"\[offset:\s*([+-]?\d{1,9})\s*\]", text, re.I)
    advance = int(offset[1]) if offset else 0
    lines = []
    for line in text.splitlines():
        stamps = list(STAMP.finditer(line))
        if stamps:
            words = line[stamps[-1].end():].strip()
            for stamp in stamps:
                minutes, seconds, fraction = stamp.groups()
                ms = (int(minutes) * 60 + int(seconds)) * 1000
                ms += int((fraction or "").ljust(3, "0")) - advance
                lines.append((ms, words))
    lines.sort(key=lambda item: item[0])
    return [ms for ms, _ in lines], [words for _, words in lines]


def load_track(folder, artist, title, album, duration, online):
    for name in (f"{artist} - {title}", title):
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
        try:
            with (folder / (safe + ".lrc")).open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
            if len(data) <= MAX_BYTES:
                parsed = parse_lrc(data.decode("utf-8-sig"))
                if parsed[0]:
                    return parsed
        except (OSError, ValueError):
            continue
    if online and artist and title:
        params = {"artist_name": artist, "track_name": title}
        if album:
            params["album_name"] = album
        if duration > 0:
            params["duration"] = duration
        request = Request("https://lrclib.net/api/get?" + urlencode(params),
                          headers={"User-Agent": "WeActStudio-SystemMonitor-Lyrics/1.0"})
        try:
            with urlopen(request, timeout=5) as response:
                data = response.read(MAX_BYTES + 1)
            if len(data) <= MAX_BYTES:
                result = json.loads(data)
                if isinstance(result, dict) and isinstance(result.get("syncedLyrics"), str):
                    return parse_lrc(result["syncedLyrics"])
        except (HTTPException, OSError, ValueError):
            pass
    return [], []


class Lyrics:
    """At most one lookup in flight, and only the current song retained."""
    def __init__(self):
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.pending = None
        self.key = None
        self.lines = ([], [])

    def line(self, key, position_ms):
        if self.pending and self.pending.done():
            self.lines = self.pending.result()
            self.pending = None
        if key != self.key:
            if self.pending:
                return ""
            self.key = key
            self.lines = ([], [])
            if key:
                self.pending = self.worker.submit(load_track, *key)
        times, words = self.lines
        index = bisect.bisect_right(times, position_ms) - 1
        return words[index] if index >= 0 else ""
