"""Rule-based issue hints; never certifies facts, policy validity, or confidentiality."""
import argparse
import datetime
import json
import re
from common import read_segments, write_json, run

SENSITIVE = [('密级/内部标识', re.compile(r'(?:绝密|机密|秘密)\s*[★☆*]|工作秘密|内部资料|不得外传|内部使用')),
             ('疑似手机号', re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)')),
             ('疑似身份证号', re.compile(r'(?<!\d)\d{17}[\dXx](?!\w)'))]


def review(segments, sources=None):
    issues = []
    def add(code, loc, message):
        issues.append({'code': code, 'location': loc, 'message': message})
    counts = {'应到': [], '实到': []}
    for segment in segments:
        text, loc = segment['text'], segment['location']
        for label, pattern in SENSITIVE:
            if pattern.search(text):
                add('sensitive', loc, f'发现{label}，请在本地人工核查；报告不复述原值')
        if re.search(r'【待(?:补|核)[^】]*】', text):
            add('placeholder', loc, '存在待补/待核项')
        for kind, num in re.findall(r'(应到|实到)\s*[：:]?\s*(\d+)\s*人?', text):
            counts[kind].append((int(num), loc))
        for year, month, day in re.findall(r'(\d{4})年(\d{1,2})月(\d{1,2})日', text):
            try:
                datetime.date(int(year), int(month), int(day))
            except ValueError:
                add('date', loc, '存在无效日期')
        if sources is not None:
            source_map = {s['id']: s for s in sources['sources']}
            for sid in re.findall(r'\[(S\d+)\]', text):
                if sid not in source_map:
                    add('source', loc, f'来源编号 {sid} 不存在')
            # Only check explicit adjacent quote citations; other quotes need human review.
            for quote, sid in re.findall(r'“([^”]+)”\s*\[(S\d+)\]', text):
                if sid in source_map and not any(quote in s['text'] for s in source_map[sid]['segments']):
                    add('quotation', loc, f'引文未在 {sid} 单一原文片段中逐字匹配，请人工核对')
    for kind, values in counts.items():
        if len({v for v, _ in values}) > 1:
            add('attendance', 'document', f'{kind}人数存在多个值；可能涉及不同会议，请人工核对')
    if len(counts['应到']) == len(counts['实到']) == 1:
        if counts['实到'][0][0] > counts['应到'][0][0]:
            add('attendance', counts['实到'][0][1], '实到人数大于应到人数，请核对统计口径')
    return {'schema_version': 1, 'issues': issues, 'limitations': [
        '仅作规则提示；不能判断事实真实性、逻辑充分性、决议成立或政策有效性。',
        '引文仅核对“引文”[S1]格式且逐片段匹配；其他引用由模型和经办人核查。',
        '未提供来源表，未执行来源和引文比对。' if sources is None else '已按提供来源表比对，未联网核验。',
        '敏感信息检测不穷尽，未发现问题不代表可以对外发布。']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('--sources')
    parser.add_argument('-o', '--output', required=True)
    parser.add_argument('--strict', action='store_true', help='有提示时返回退出码 1')
    args = parser.parse_args()
    sources = json.loads(open(args.sources, encoding='utf-8').read()) if args.sources else None
    result = review(read_segments(args.file), sources)
    write_json(result, args.output)
    return 1 if args.strict and result['issues'] else 0


if __name__ == '__main__':
    run(main)
