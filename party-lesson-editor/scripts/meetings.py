"""Parse explicitly labelled meeting metadata and transcript turns without inventing decisions."""
import argparse
import re
from common import read_segments, write_json, run

FIELDS = ('会议名称', '会议类型', '时间', '地点', '主持人', '记录人', '应到', '实到', '缺席', '列席', '授课人', '主题')
TIME = r'(?:\d{1,2}:)?\d{2}:\d{2}(?:[,.]\d{3})?'
TURN = re.compile(r'^(?:\[?(?P<time>' + TIME + r')\]?\s+)?(?P<speaker>[^：:\[\]]{1,20})[：:]\s*(?P<text>.*)$')


def parse(segments, meeting_type):
    metadata = {}
    turns = []
    timestamp = None
    for index, segment in enumerate(segments):
        line = segment['text'].strip()
        field = re.match(r'^(' + '|'.join(FIELDS) + r')[：:]\s*(.*)$', line)
        if field:
            metadata.setdefault(field[1], []).append({'value': field[2], 'location': segment['location']})
            continue
        timing = re.match(r'^(' + TIME + r')\s*-->\s*(' + TIME + r')', line)
        if timing:
            timestamp = timing[1]
            continue
        if line == 'WEBVTT' or (line.isdigit() and index + 1 < len(segments) and '-->' in segments[index + 1]['text']):
            continue
        match = TURN.match(line)
        turns.append({'speaker': match['speaker'].strip() if match else '【待核：发言人】',
                      'timestamp': (match['time'] if match else None) or timestamp,
                      'text': match['text'] if match else line, 'location': segment['location']})
    missing = [f for f in ('时间', '地点', '主持人', '记录人') if not any(v['value'] for v in metadata.get(f, []))]
    return {'schema_version': 1, 'meeting_type': meeting_type, 'metadata': metadata,
            'turns': turns, 'missing_fields': missing,
            'note': '元数据保留所有原始值；未识别的行不推定身份。议定事项须人工对照原文确认。'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('--type', required=True, choices=('党员大会', '支部委员会', '党小组会', '党课'))
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    write_json(parse(read_segments(args.file), args.type), args.output)


if __name__ == '__main__':
    run(main)
