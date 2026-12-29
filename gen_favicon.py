"""
Render every raster copy of the emblem from static/favicon.svg, the one
hand-maintained source. Run after changing the SVG:

    venv/bin/python gen_favicon.py

Needs Playwright's Chromium (requirements-test.txt, then `playwright install`).

Web:    static/favicon.ico, static/apple-touch-icon.png, static/bot-logo-512.png
        (the bot logo is uploaded to Discord by hand).
Mobile: mobile/assets/icon.png (iOS, opaque), favicon.png, splash-icon.png and
        the Android adaptive-icon layers.
"""

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

SVG = Path('static/favicon.svg').read_text()
BG_RECT = '<rect width="64" height="64" fill="#0D0B10"/>'
assert BG_RECT in SVG, 'favicon.svg background rect changed; update BG_RECT'
EMBLEM_ONLY = SVG.replace(BG_RECT, '')   # transparent: the emblem without its tile
INK = (0x0D, 0x0B, 0x10)
# Android adaptive icons crop to the centre 66/108 of the canvas.
ANDROID_SAFE = 0.6
# iOS home-screen icon: emblem at this fraction of the tile, for breathing room.
IOS_SCALE = 0.95
# Discord crops avatars to a circle: shrink the emblem so its corners clear it.
DISCORD_SCALE = 0.75


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()

        def render(n, svg=SVG, scale=1.0):
            page = browser.new_page(viewport={'width': n, 'height': n})
            s = n * scale
            page.set_content(
                '<style>*{margin:0}body{display:grid;place-items:center;height:100vh}'
                f'svg{{width:{s}px;height:{s}px;display:block}}</style>{svg}')
            png = page.screenshot(omit_background=True)
            page.close()
            return Image.open(io.BytesIO(png)).convert('RGBA')

        tile = {n: render(n).convert('RGB') for n in (1024, 512, 180, 48, 32, 16)}
        tile[180].save('static/apple-touch-icon.png')
        tile[48].save('static/favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)],
                      append_images=[tile[32], tile[16]])

        bot = Image.new('RGBA', (512, 512), INK + (255,))
        bot.alpha_composite(render(512, EMBLEM_ONLY, DISCORD_SCALE))
        bot.convert('RGB').save('static/bot-logo-512.png')

        a = Path('mobile/assets')
        ios = Image.new('RGBA', (1024, 1024), INK + (255,))
        ios.alpha_composite(render(1024, EMBLEM_ONLY, IOS_SCALE))
        ios.convert('RGB').save(a / 'icon.png')          # iOS rejects alpha
        render(48).save(a / 'favicon.png')
        render(1024, EMBLEM_ONLY).save(a / 'splash-icon.png')
        render(512, EMBLEM_ONLY, ANDROID_SAFE).save(a / 'android-icon-foreground.png')
        Image.new('RGBA', (512, 512), INK + (255,)).save(a / 'android-icon-background.png')
        mono = render(432, EMBLEM_ONLY, ANDROID_SAFE)
        white = Image.new('RGBA', mono.size, (255, 255, 255, 255))
        white.putalpha(mono.getchannel('A'))
        white.save(a / 'android-icon-monochrome.png')

        browser.close()
    print('Wrote web icons in static/ and app icons in mobile/assets/')


if __name__ == '__main__':
    main()
