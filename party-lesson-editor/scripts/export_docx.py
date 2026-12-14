"""Export simple Markdown headings, paragraphs and pipe tables to editable DOCX."""
import argparse
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape
from common import W, run


def paragraph(text, style=None):
    props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ''
    return f'<w:p>{props}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def export(text, output):
    path = Path(output)
    if path.suffix.lower() != '.docx':
        raise ValueError('输出文件须为 .docx')
    blocks = []
    rows = []
    def flush():
        if rows:
            blocks.append('<w:tbl><w:tblPr><w:tblBorders>' + ''.join(
                f'<w:{side} w:val="single" w:sz="4"/>' for side in
                ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders></w:tblPr>' +
                ''.join('<w:tr>' + ''.join('<w:tc>' + paragraph(cell) + '</w:tc>' for cell in row)
                        + '</w:tr>' for row in rows) + '</w:tbl>')
            rows.clear()
    for line in text.splitlines():
        if line.strip().startswith('|') and line.strip().endswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if not all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                rows.append(cells)
            continue
        flush()
        heading = re.match(r'^(#{1,3})\s+(.+)$', line)
        blocks.append(paragraph(heading[2], f'Heading{len(heading[1])}') if heading else paragraph(line))
    flush()
    ns = W[1:-1]
    document = f'<w:document xmlns:w="{ns}"><w:body>' + ''.join(blocks) + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:bottom="1440" w:left="1440" w:right="1440"/></w:sectPr></w:body></w:document>'
    styles = f'<w:styles xmlns:w="{ns}"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:eastAsia="宋体"/><w:sz w:val="24"/></w:rPr></w:rPrDefault></w:docDefaults>' + ''.join(
        f'<w:style w:type="paragraph" w:styleId="Heading{i}"><w:name w:val="heading {i}"/><w:pPr><w:outlineLvl w:val="{i-1}"/></w:pPr><w:rPr><w:b/><w:sz w:val="{size}"/></w:rPr></w:style>'
        for i, size in ((1, 36), (2, 30), (3, 26))) + '</w:styles>'
    content_types = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/></Types>'
    rel_ns = 'http://schemas.openxmlformats.org/package/2006/relationships'
    base = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED) as archive:
        for name, value in {'[Content_Types].xml': content_types,
                            '_rels/.rels': f'<Relationships xmlns="{rel_ns}"><Relationship Id="rId1" Type="{base}officeDocument" Target="word/document.xml"/></Relationships>',
                            'word/document.xml': document, 'word/styles.xml': styles,
                            'word/_rels/document.xml.rels': f'<Relationships xmlns="{rel_ns}"><Relationship Id="rId1" Type="{base}styles" Target="styles.xml"/></Relationships>'}.items():
            archive.writestr(name, '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', help='UTF-8 Markdown 或文本')
    parser.add_argument('-o', '--output', required=True)
    args = parser.parse_args()
    export(Path(args.file).read_text(encoding='utf-8-sig'), args.output)


if __name__ == '__main__':
    run(main)
