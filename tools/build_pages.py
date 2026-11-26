"""Build the GitHub Pages site into dist/.

site/index.html is written as an Artifact page body (no doctype, <html> or <head>),
so this wraps it into a complete standards-mode document and copies the scene data.

Usage: python3 tools/build_pages.py
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, DIST = ROOT / 'site', ROOT / 'dist'

DESCRIPTION = '台北市電腦公會所在的三傑大廈（八德路三段2號3樓）與周邊中崙街區 3D 模型，含 3F 剖切和捷運、公車步行路線。'
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect x='8' y='3' width='16' height='26' rx='1' fill='%23E6E9EB' stroke='%2314181C' stroke-width='2'/%3E"
           "%3Crect x='8' y='19' width='16' height='4' fill='%23EE5119'/%3E%3C/svg%3E")


def main():
    src = (SITE / 'index.html').read_text(encoding='utf-8')
    cut = src.index('<div id="stage"')
    head, body = src[:cut], src[cut:]
    # The wrapper supplies these, so drop the copies kept in the source for local preview.
    head = re.sub(r'<meta (charset|name="viewport")[^>]*>\n', '', head)
    title = re.search(r'<title>(.*?)</title>', head).group(1)
    doc = (
        '<!doctype html>\n<html lang="zh-Hant">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        f'<meta name="description" content="{DESCRIPTION}">\n'
        f'<meta property="og:title" content="{title}">\n'
        f'<meta property="og:description" content="{DESCRIPTION}">\n'
        f'<link rel="icon" href="{FAVICON}">\n'
        f'{head}</head>\n<body>\n{body}</body>\n</html>\n'
    )
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / 'index.html').write_text(doc, encoding='utf-8')
    shutil.copy2(SITE / 'scene.json', DIST / 'scene.json')
    print(f'built {DIST}: index.html ({len(doc.encode()):,} bytes), scene.json')


if __name__ == '__main__':
    main()
