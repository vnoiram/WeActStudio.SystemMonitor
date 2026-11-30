import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from library.synced_lyrics import Lyrics, load_track, parse_lrc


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
                    b'{"syncedLyrics":"[00:01]line"}')) as fetch:
                self.assertEqual(load_track(*args, False), ([], []))
                fetch.assert_not_called()
                self.assertEqual(load_track(*args, True), ([1000], ["line"]))
                self.assertIn("track_name=Title", fetch.call_args.args[0].full_url)
