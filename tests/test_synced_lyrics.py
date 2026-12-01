import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from library.synced_lyrics import Lyrics, choose_record, load_track, online_lyrics, parse_lrc


class LyricsTests(unittest.TestCase):
    def test_timestamps_and_offset(self):
        self.assertEqual(parse_lrc("[offset:+150]\n[00:03][00:01.25]歌詞\n[00:02.500]"),
                         ([1100, 2350, 2850], ["歌詞", "", "歌詞"]))

    def test_lookup_and_seek(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "歌手 - 朝_夜.lrc").write_text("[00:02]朝\n[00:04]夜", encoding="utf-8-sig")
            source = Lyrics()
            self.addCleanup(source.worker.shutdown)
            key = (folder, "歌手", "朝/夜", "album", 10, True)
            with patch("library.synced_lyrics.urlopen", side_effect=AssertionError):
                self.assertEqual(source.line(key, 1), "")
                source.pending.result(timeout=2)
                self.assertEqual(source.line(key, 4100), "夜")
                self.assertEqual(source.line(key, 2000), "朝")
                self.assertEqual(source.line(key, 1000), "")
                self.assertEqual(source.line(None, 4000), "")

    def test_online_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            args = (Path(directory), "artist", "Title", "Album", 90)
            with patch("library.synced_lyrics.urlopen", return_value=io.BytesIO(
                    b'{"artistName":"artist","trackName":"Title","duration":90,"syncedLyrics":"[00:01]line"}')) as fetch:
                self.assertEqual(load_track(*args, False), ([], []))
                fetch.assert_not_called()
                self.assertEqual(load_track(*args, True), ([1000], ["line"]))
                self.assertIn("track_name=Title", fetch.call_args.args[0].full_url)

    def test_fallback_normalizes_japanese_video_metadata(self):
        from urllib.error import HTTPError
        record = dict(artistName="歌手", trackName="夜 A", duration=180, syncedLyrics="[00:01]行")
        missing = HTTPError("https://lrclib.net", 404, "missing", {}, None)
        with patch("library.synced_lyrics.lookup", side_effect=[missing, [record]]) as api:
            result = online_lyrics("歌手 - Topic", "歌手 - 夜　Ａ【Official MV】", "旧盤", 181)
            self.assertEqual(result, ([1000], ["行"]))
            self.assertEqual(api.call_args.args, ("search", {"artist_name": "歌手", "track_name": "夜 A"}))

    def test_excludes_other_recordings_and_ambiguous_matches(self):
        base = dict(artistName="歌手", trackName="朝", duration=100, syncedLyrics="[00:01]行")
        wrong = [dict(base, artistName="別人"), dict(base, trackName="朝 (Live)"),
                 dict(base, duration=104)]
        def select(records):
            return choose_record(records, "歌手", "朝", "原盤", 100)
        self.assertEqual(select(wrong), ([], []))
        other = dict(base, syncedLyrics="[00:05]別", albumName="別盤")
        for records in ([base, other], [other, base]):
            self.assertEqual(select(records), ([], []))
        self.assertEqual(select([other, dict(base, albumName="原盤")]), ([1000], ["行"]))

    def test_incomplete_metadata_and_rate_limit(self):
        from urllib.error import HTTPError
        with patch("library.synced_lyrics.lookup", return_value=[]) as api:
            self.assertEqual(online_lyrics("歌手", "朝", "", 0), ([], []))
            self.assertEqual(api.call_args.args[0], "search")
        with patch("library.synced_lyrics.lookup", side_effect=HTTPError("", 429, "", {}, None)) as api:
            self.assertEqual(online_lyrics("歌手", "朝", "原盤", 100), ([], []))
            api.assert_called_once()

    def test_character_credit_and_tv_cut(self):
        base = dict(artistName="登場人物", trackName="主題歌", duration=90, syncedLyrics="[00:01]行")
        records = [dict(base, artistName="登場人物（CV：別人）"), dict(base, duration=240), base]
        with patch("library.synced_lyrics.lookup", return_value=records) as api:
            self.assertEqual(online_lyrics("登場人物（CV：声優）", "主題歌（TVサイズ）", "", 90),
                             ([1000], ["行"]))
            self.assertEqual(api.call_args.args[1], {"artist_name":"登場人物", "track_name":"主題歌"})
        self.assertEqual(choose_record(records[:2], "登場人物 (CV:声優)", "主題歌 (TV size)", "", 90), ([], []))

    def test_hyphen_and_single_tiebreak(self):
        base = dict(artistName="歌手", trackName="A‐B", duration=120, syncedLyrics="[00:01]行")
        single = dict(base, albumName="A-B")
        collection = dict(base, albumName="選集", syncedLyrics="[00:10]別")
        self.assertEqual(choose_record([collection, single], "歌手", "Ａ－Ｂ", "", 120),
                         ([1000], ["行"]))

    def test_only_leading_timestamps_schedule_lines(self):
        self.assertEqual(parse_lrc("[00:01] [00:03]時計は[12:34]\n歌詞 [00:04]"),
                         ([1000, 3000], ["時計は[12:34]", "時計は[12:34]"]))
        self.assertEqual(parse_lrc("[00:01]\n[00:02] "), ([], []))

    def test_blank_exact_lyrics_fall_back_to_search(self):
        exact = dict(artistName="A", trackName="T", duration=100, syncedLyrics="[00:00]")
        with patch("library.synced_lyrics.lookup", side_effect=[exact, [dict(exact, syncedLyrics="[00:01]A")]]):
            self.assertEqual(online_lyrics("A", "T", "album", 100), ([1000], ["A"]))

    def test_cast_without_matching_album_or_duration(self):
        record = dict(artistName="役 (CV:歌手)", trackName="T", albumName="盤", syncedLyrics="[00:00]行")
        self.assertEqual(choose_record([record], "役", "T", "", 0), ([], []))
        self.assertEqual(choose_record([record], "役", "T", "盤", 0), ([0], ["行"]))

    def test_reserved_windows_device_is_never_opened(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(Path, "open", side_effect=FileNotFoundError) as op:
            self.assertEqual(load_track(Path(directory), "A", "CON", "", 0, False), ([], []))
            op.assert_called_once()
