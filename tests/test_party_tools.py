import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / 'party-lesson-editor/scripts'
sys.path.insert(0, str(SCRIPTS))
from common import read_segments
from extract import extract
from meetings import parse
from review import review
from export_docx import export


class ToolsTest(unittest.TestCase):
    def test_export_read_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'output.docx'
            export('# 学习记录\n保留原话：A & B < C\n|事项|状态|\n|---|---|\n|继续研究|未决定|', output)
            with zipfile.ZipFile(output) as z:
                for name in z.namelist():
                    if name.endswith(('.xml', '.rels')):
                        ET.fromstring(z.read(name))
            text = '\n'.join(s['text'] for s in read_segments(output))
            for expected in ['学习记录', 'A & B < C', '继续研究', '未决定']:
                self.assertIn(expected, text)
            with self.assertRaises(FileExistsError):
                export('不能覆盖', output)

    def test_sources_keep_locations_duplicates_and_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'a.txt', Path(tmp) / 'b.md'
            a.write_text('原文一\n\n原文二', encoding='utf-8-sig')
            b.write_bytes(a.read_bytes())
            result = extract([a, b])['sources']
            self.assertEqual(result[1]['duplicate_of'], 'S1')
            self.assertEqual(result[0]['segments'][1]['location'], 'line:3')
            self.assertEqual(result[0]['segments'][0]['text'], '原文一')

    def test_transcript_does_not_infer_decisions_or_merge_speakers(self):
        segments = [{'location': f'line:{i}', 'text': text} for i, text in enumerate([
            '时间：待补', '时间：2026年12月1日', '00:00:01.000 --> 00:00:03.000',
            '张某：建议下周再研究。', '李某：不同意现在表决。', '听不清'], 1)]
        result = parse(segments, '支部委员会')
        self.assertEqual(len(result['metadata']['时间']), 2)
        self.assertEqual([t['speaker'] for t in result['turns']], ['张某', '李某', '【待核：发言人】'])
        self.assertEqual(result['turns'][0]['timestamp'], '00:00:01.000')
        self.assertNotIn('decisions', result)
        self.assertEqual(result['turns'][1]['text'], '不同意现在表决。')

    def test_review_issues_and_no_sensitive_echo(self):
        text = '应到5人，实到6人，2026年2月30日。“错误引文”[S1] [S9] 【待补】 手机13800138000'
        sources = {'sources': [{'id': 'S1', 'segments': [{'text': '真实原文'}]}]}
        result = review([{'location': 'line:1', 'text': text}], sources)
        codes = {i['code'] for i in result['issues']}
        self.assertTrue({'attendance', 'date', 'quotation', 'source', 'placeholder', 'sensitive'} <= codes)
        self.assertNotIn('13800138000', json.dumps(result))
        clean = review([{'location': 'line:1', 'text': '应到5人，实到5人。2026年12月1日。“真实原文”[S1]'}], sources)
        self.assertEqual(clean['issues'], [])

    def test_cli_end_to_end_and_strict_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / '会议.txt'
            source.write_text('时间：2026年12月1日\n应到5人，实到6人\n张某：建议再研究。', encoding='utf-8')
            commands = [
                ['extract.py', str(source), '-o', str(tmp / 'sources.json')],
                ['meetings.py', str(source), '--type', '支部委员会', '-o', str(tmp / 'meeting.json')],
                ['review.py', str(source), '--sources', str(tmp / 'sources.json'), '-o', str(tmp / 'review.json'), '--strict'],
                ['export_docx.py', str(source), '-o', str(tmp / 'record.docx')]]
            for args, expected in zip(commands, [0, 0, 1, 0]):
                completed = subprocess.run([sys.executable, str(SCRIPTS / args[0]), *args[1:]], capture_output=True)
                self.assertEqual(completed.returncode, expected, completed.stderr.decode('utf-8', errors='replace'))
            self.assertTrue(read_segments(tmp / 'record.docx'))

    def test_unsupported_format_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'file.doc'
            path.write_bytes(b'legacy')
            with self.assertRaisesRegex(ValueError, '不支持'):
                read_segments(path)


if __name__ == '__main__':
    unittest.main()