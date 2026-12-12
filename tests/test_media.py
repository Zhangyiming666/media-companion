import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import media
class Tests(unittest.TestCase):
    def test_vtt_and_cutoff(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.vtt';p.write_text('WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<b>hello</b>\n\n00:00:03.000 --> 00:00:06.000\nfuture\n')
            rows=media.parse_caption(p);self.assertEqual(len(rows),2);self.assertEqual(media.slice_rows(rows,4,90),[dict(start=1.,end=3.,text='hello')])
    def test_srt(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.srt';p.write_text('1\n00:01:02,000 --> 00:01:04,500\n你好\n');self.assertEqual(media.parse_caption(p)[0]['end'],64.5)
    def test_dedup(self):
        r=dict(start=1,end=2,text='x');self.assertEqual(len(media.normalize([r,r])),1)
    def test_episode_key(self): self.assertNotEqual(media.key('https://x/?p=1'),media.key('https://x/?p=2'))
    def test_json3(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.json3';p.write_text('{"events":[{"tStartMs":1000,"dDurationMs":2000,"segs":[{"utf8":"hi"}]}]}');self.assertEqual(media.parse_caption(p),[dict(start=1.,end=3.,text='hi')])
if __name__=='__main__': unittest.main()
