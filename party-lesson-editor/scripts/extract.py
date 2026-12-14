"""Extract source text and stable location IDs, not AI summaries."""
import argparse
import hashlib
from pathlib import Path
from common import read_segments, write_json, run


def extract(files):
    sources = []
    seen = {}
    for i, filename in enumerate(files, 1):
        path = Path(filename)
        segments = read_segments(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        source_id = f'S{i}'
        sources.append({'id': source_id, 'filename': path.name, 'sha256': digest,
                        'duplicate_of': seen.get(digest), 'segments': segments,
                        'warnings': ['未提取到文字，可能需要 OCR 或人工核对']
                        if not segments or any(not s['text'].strip() for s in segments) else []})
        seen.setdefault(digest, source_id)
    return {'schema_version': 1, 'sources': sources,
            'note': '仅提取原文；主题分类、观点提炼与政策核验由模型及经办人完成。'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files', nargs='+')
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    write_json(extract(args.files), args.output)


if __name__ == '__main__':
    run(main)
