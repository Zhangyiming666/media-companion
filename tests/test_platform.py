import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import platform_captions as captions


class PlatformTests(unittest.TestCase):
    @patch.object(captions, 'bili_cookies', lambda: None)
    @patch.object(captions, 'read_json')
    def test_bili_selects_part_and_prefers_manual(self, read):
        read.side_effect = [
            {'code': 0, 'data': {'pages': [{'page': 1, 'cid': 21}, {'page': 2, 'cid': 22}]}},
            {'code': 0, 'data': {'subtitle': {'subtitles': [
                {'lan': 'ai-zh', 'subtitle_url': '//aisubtitle.hdslb.com/auto'},
                {'lan': 'zh', 'subtitle_url': '//subtitle.bilibili.com/manual'}]}}},
            {'body': [{'from': 1, 'to': 3, 'content': '你好'}]}]
        rows, source = captions.retrieve('https://www.bilibili.com/video/BV1234567890/?p=2')
        self.assertIn('cid=22', read.call_args_list[1].args[0])
        self.assertEqual(read.call_args.args[0], 'https://subtitle.bilibili.com/manual')
        self.assertEqual((rows, source), ([{'start': 1, 'end': 3, 'text': '你好'}], 'bilibili/zh'))
