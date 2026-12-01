# SPDX-License-Identifier: GPL-3.0-or-later
"""Read time-tagged UTF-8 LRC lyrics for the current Windows media session."""
import bisect
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

STAMP = re.compile(r"\[(\d{1,4}):([0-5]\d)(?:[.:](\d{1,3}))?\]")
MAX_BYTES = 512 * 1024


def parse_lrc(text):
    offset = re.search(r"\[offset:\s*([+-]?\d{1,9})\s*\]", text, re.I)
    advance = int(offset[1]) if offset else 0
    lines = []
    for line in text.splitlines():
        line = line.lstrip()
        stamps = []
        end = 0
        while stamp := STAMP.match(line, end):
            stamps.append(stamp)
            end = stamp.end()
            while end < len(line) and line[end].isspace():
                end += 1
        if stamps:
            words = line[end:].rstrip()
            for stamp in stamps:
                minutes, seconds, fraction = stamp.groups()
                ms = (int(minutes) * 60 + int(seconds)) * 1000
                ms += int((fraction or "").ljust(3, "0")) - advance
                lines.append((ms, words))
    if not any(words for _, words in lines):
        return [], []
    lines.sort(key=lambda item: item[0])
    return [ms for ms, _ in lines], [words for _, words in lines]


def load_track(folder, artist, title, album, duration, online):
    for name in (f"{artist} - {title}", title):
        safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
        # Windows treats device names as devices even with a file extension.
        if re.fullmatch(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³])", safe.split(".")[0].rstrip(), re.I):
            continue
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
        return online_lyrics(artist, title, album, duration)
    return [], []


def lookup(endpoint, params):
    request = Request("https://lrclib.net/api/" + endpoint + "?" + urlencode(params),
                      headers={"User-Agent": "WADFS35-Lyrics/0.2 (https://github.com/vnoiram/WeActStudio.SystemMonitor)"})
    with urlopen(request, timeout=5) as response:
        data = response.read(MAX_BYTES + 1)
    return json.loads(data) if len(data) <= MAX_BYTES else None


def spelling(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def match_key(value):
    # The Japanese prolonged sound mark (ー) is a letter, not a hyphen.
    return spelling(value).translate(str.maketrans("‐‑‒–−", "-----")).casefold().replace(" ", "")


def search_names(artist, title):
    artist = re.sub(r" +[-–—] +Topic$", "", spelling(artist), flags=re.I)
    title = spelling(title)
    prefix = re.split(r" +[-–—] +", title, maxsplit=1)
    if len(prefix) == 2 and match_key(prefix[0]) == match_key(artist):
        title = prefix[1]
    # Remove only presentation labels. Live, remix, acoustic and edition names
    # are part of the recording identity and must survive matching.
    title = re.sub(r"\s*[\[(【]\s*(?:(?:official\s+)?(?:music video|mv|lyric video)|official video|公式mv)\s*[\])】]$", "", title, flags=re.I)
    return artist, title.strip()


TV_SUFFIX = re.compile(
    r"\s*(?:[-~(【\[]\s*)?TV[ \-]*(?:size|サイズ|edit|ver(?:sion)?\.?)\s*[)】\]~]?\s*$", re.I)
CAST = re.compile(r"^(.+?)\s*[(【]\s*CV\s*[:.]?\s*(.+?)[)】]$", re.I)


def cast_credit(artist):
    credit = CAST.fullmatch(spelling(artist))
    if credit:
        return match_key(credit[1]), match_key(credit[2])
    return match_key(artist), ""


def choose_record(records, artist, title, album, duration):
    character, voice = cast_credit(artist)
    best_rank = None
    best = ([], [])
    for record in records:
        if not isinstance(record, dict):
            continue
        names = [record.get(field) for field in ("artistName", "trackName")]
        if not all(isinstance(name, str) for name in names):
            continue
        found_artist, found_title = search_names(*names)
        found_character, found_voice = cast_credit(found_artist)
        if character != found_character or (voice and found_voice and voice != found_voice):
            continue
        if match_key(TV_SUFFIX.sub("", title)) != match_key(TV_SUFFIX.sub("", found_title)):
            continue
        requested_tv = bool(TV_SUFFIX.search(title))
        candidate_tv = bool(TV_SUFFIX.search(found_title))
        # An unlabelled short recording can match a labelled TV cut only
        # when the player's duration corroborates it in both directions.
        if requested_tv != candidate_tv and not 0 < duration <= 130:
            continue
        length = record.get("duration")
        difference = 0
        if duration > 0:
            if not isinstance(length, (int, float)) or not abs(length - duration) <= 2:
                continue
            difference = abs(length - duration)
        text = record.get("syncedLyrics")
        if not isinstance(text, str):
            continue
        parsed = parse_lrc(text)
        if not parsed[0]:
            continue
        found_album = record.get("albumName")
        same_album = bool(album and isinstance(found_album, str) and match_key(found_album) == match_key(album))
        if voice != found_voice and not (same_album or duration > 0):
            continue
        single = bool(duration and isinstance(found_album, str) and match_key(found_album) == match_key(found_title))
        rank = (voice == found_voice, requested_tv == candidate_tv, same_album, -difference, single)
        if best_rank is None or rank > best_rank:
            best_rank, best = rank, parsed
        elif rank == best_rank and parsed != best:
            best = ([], [])
    return best


def online_lyrics(artist, title, album, duration):
    query_artist, query_title = search_names(artist, title)
    if not query_artist or not query_title:
        return [], []
    try:
        if album and duration > 0:
            try:
                record = lookup("get", {"artist_name": artist, "track_name": title,
                                        "album_name": album, "duration": duration})
            except HTTPError as error:
                if error.code != 404:
                    raise
                record = None
            exact = choose_record([record], query_artist, query_title, album, duration)
            if exact[0]:
                return exact
        # Search by the stable part of a character credit and track title.
        # Keep the original inputs for edition and cast checks after retrieval.
        credit = CAST.fullmatch(query_artist)
        records = lookup("search", {"artist_name": credit[1].strip() if credit else query_artist,
                                    "track_name": TV_SUFFIX.sub("", query_title) or query_title})
        if isinstance(records, list):
            return choose_record(records, query_artist, query_title, album, duration)
    except (HTTPException, OSError, ValueError, RecursionError):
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
