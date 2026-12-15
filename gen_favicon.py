"""
Render the raster icons (favicon.ico, apple-touch-icon.png) from
static/favicon.svg, the hand-maintained source. Run after changing it:

    venv/bin/python gen_favicon.py

Needs Playwright's Chromium (see requirements-test.txt) to rasterize the SVG.
"""

import io

from PIL import Image
from playwright.sync_api import sync_playwright

SVG = 'static/favicon.svg'


def render(page, n):
    page.set_viewport_size({'width': n, 'height': n})
    svg = open(SVG).read().replace('<svg ', f'<svg width="{n}" height="{n}" ', 1)
    page.set_content(f'<body style="margin:0;line-height:0">{svg}</body>')
    return Image.open(io.BytesIO(page.screenshot())).convert('RGB')


def main():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        render(page, 64).save('static/favicon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48)])
        render(page, 180).save('static/apple-touch-icon.png')
        b.close()
    print('Wrote static/favicon.ico and static/apple-touch-icon.png')


if __name__ == '__main__':
    main()
