"""Local file handling shared by the party-material tools; never calls a network API."""
import json
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MAX_BYTES = 50 * 1024 * 1024


def read_segments(filename):
    path = Path(filename)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('文件超过 50 MiB，请先拆分')
    suffix = path.suffix.lower()
    if suffix in ('.txt', '.md', '.srt', '.vtt'):
        text = path.read_text(encoding='utf-8-sig')
        return [{'location': f'line:{i}', 'text': line} for i, line in
                enumerate(text.splitlines(), 1) if line.strip()]
    if suffix == '.docx':
        result = []
        with zipfile.ZipFile(path) as archive:
            parts = [n for n in archive.namelist() if n == 'word/document.xml'
                     or n.startswith(('word/header', 'word/footer')) and n.endswith('.xml')
                     or n in ('word/footnotes.xml', 'word/endnotes.xml', 'word/comments.xml')]
            if 'word/document.xml' not in parts:
                raise ValueError('DOCX 缺少正文')
            if sum(archive.getinfo(n).file_size for n in parts) > MAX_BYTES:
                raise ValueError('DOCX 解压内容过大')
            for name in sorted(parts, key=lambda n: (n != 'word/document.xml', n)):
                root = ET.fromstring(archive.read(name))
                for i, paragraph in enumerate(root.iter(W + 'p'), 1):
                    text = ''.join('\t' if el.tag == W + 'tab' else '\n' if el.tag == W + 'br'
                                   else el.text or '' for el in paragraph.iter()
                                   if el.tag in (W + 't', W + 'tab', W + 'br'))
                    if text.strip():
                        result.append({'location': f'{name}:paragraph:{i}', 'text': text})
        return result
    raise ValueError(f'不支持的文件格式：{suffix}')


def write_json(data, output):
    path = Path(output)
    if path.exists():
        raise ValueError(f'输出文件已存在：{path}；请换用新路径')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def run(main):
    try:
        raise SystemExit(main() or 0)
    except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f'输入/输出错误：{exc}', file=sys.stderr)
        raise SystemExit(2)
