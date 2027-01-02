# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""AB Tools' "Skin-style icons" set (5.2.16) - Arctic Fuse 3's own icon style.

AF3 draws its setting and menu icons with Font Awesome 6 Solid: a white glyph,
no background, filling the middle half of the canvas. This draws every AB
Tools icon that way, as a second set beside the originals (chosen in Look ->
"AB Tools: Skin-style icons", glass_look.skin_icons_on()):

  resources/icons_fa_glass/<name>.png  white glyph on transparent, 512 px
                                       (AF3 card icons + the glass look)
  resources/icons_fa/<name>.png        the same glyph on a dark rounded tile

Same file names as resources/icons / icons_glass. Switch entries
(<name>_on / _off) carry a small toggle, some entries a badge.

Usage:  python3 tools/gen_skin_icons.py /path/to/fa-solid-900.ttf
        (the font ships with Arctic Fuse 3: skin.arctic.fuse.3/fonts/)
Font Awesome Free icons: CC BY 4.0, https://fontawesome.com/license/free
"""
import os
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GLASS = os.path.join(ROOT, 'resources', 'icons_fa_glass')
TILES = os.path.join(ROOT, 'resources', 'icons_fa')
SIZE, SS = 512, 2
BOX = SIZE // 2
TILE_TOP, TILE_BOTTOM, TILE_RADIUS = (44, 49, 60), (24, 27, 34), 96

ICONS = {
    'ab_glass': ('clone', None), 'abk_back_ltr': ('arrow-left', None), 'abk_back_rtl': ('arrow-right', None),
    'abtools': ('toolbox', None), 'abukarimwizard': ('hat-wizard', None), 'addon_portal': ('puzzle-piece', None),
    'af3_classicflags': ('flag', None), 'af3_defaultosd': ('display', None), 'af3_discmenu': ('compact-disc', None),
    'af3_flagstyle': ('tags', None), 'af3_hubcodecs': ('certificate', None), 'af3_hubside': ('table-columns', None),
    'af3_lookkeep': ('arrows-rotate', 'circle-check'), 'af3_lucent': ('window-maximize', 'star'),
    'af3_lucentplayer': ('circle-play', None), 'af3_osdpanel': ('desktop', None), 'af3_percent': ('percent', None),
    'af3_plotright': ('align-right', None), 'af3_plotsize': ('paragraph', None), 'af3_shortcuts': ('bars', None),
    'af3_stats': ('chart-column', None), 'af3_trailers': ('clapperboard', None), 'af3_waves': ('water', None), 'af3sc_full': ('table-cells', None),
    'af3sc_light': ('table-list', None), 'af3sc_moderate': ('table-cells-large', None),
    'arabic_hub': ('language', None), 'backup': ('box-archive', None), 'binary_install': ('cube', None),
    'bootstrap': ('rocket', None), 'build_cleanup': ('box', 'circle-minus'), 'cat_patch': ('shield-halved', None),
    'cat_profiles': ('id-card', None), 'cat_toggle': ('toggle-on', None), 'clear_cache': ('trash-can', None),
    'cpu_benchmark': ('microchip', None), 'dexhub_dexworld': ('earth-asia', None), 'dexhub_tab': ('circle-nodes', None),
    'dplex_toggle': ('forward', None), 'first_run': ('wand-magic-sparkles', None), 'font_scale': ('text-height', None),
    'grp_af3': ('brush', None), 'grp_fonts': ('paintbrush', None), 'grp_tabs': ('grip', None),
    'hw_tuning': ('sliders', None), 'icons_toggle': ('icons', None), 'skin_icons': ('icons', 'star'),
    'install_setup': ('download', None), 'korean_toggle': ('yin-yang', None), 'log_share': ('file-lines', None),
    'lucent_from_af3': ('border-all', None), 'lucent_theme': ('swatchbook', None),
    'maintenance': ('screwdriver-wrench', None), 'menu_reconcile': ('list-check', None), 'mr_colours': ('palette', None),
    'mr_from_af3': ('moon', None), 'mr_logo': ('signature', None), 'mr_ratings': ('star', None),
    'najd_subs': ('closed-captioning', None), 'old_thumbs': ('images', 'clock'), 'patcher': ('bandage', None),
    'phone_setup': ('mobile-screen-button', None), 'players_update': ('tv', 'circle-arrow-down'),
    'profile_export': ('id-card', 'circle-arrow-up'), 'profile_restore': ('id-card', 'circle-arrow-down'),
    'rebuild_addons33': ('database', 'rotate'), 'remote_refresh': ('cloud-arrow-down', None),
    'repo_coreelec': ('power-off', None), 'repo_kodi': ('box-open', None), 'repo_piers': ('anchor', None),
    'search_autonext': ('forward-step', None), 'search_folders': ('folder-open', None),
    'search_usenet': ('newspaper', None), 'sec_home': ('house', None), 'seek_preview': ('photo-film', None),
    'skin_installer': ('paint-roller', None), 'skin_switcher': ('arrow-right-arrow-left', None),
    'cinema_home': ('film', None), 'hide_shortcuts': ('eye-slash', None), 'widget_keep': ('shield-halved', None), 'ready_libs': ('layer-group', None), 'sources': ('link', None), 'speedtest': ('gauge-high', None), 'streaming_rows': ('rectangle-list', None),
    'support': ('mug-hot', None), 'toggle_off': ('toggle-off', None), 'toggle_on': ('toggle-on', None),
    'total_clean': ('broom', None), 'trakt_hubs': ('heart', None), 'traktsc_anime': ('list', 'torii-gate'),
    'traktsc_custom': ('list', 'heart'), 'traktsc_original': ('list', 'circle-check'), 'webserver': ('server', None),
    'xray_setup': ('user-astronaut', None), 'youtube_tab': ('square-caret-right', None),
    'yt_look': ('square-caret-right', 'palette'),
}
SWITCHES = ('af3_lucentplayer', 'af3_plotright', 'af3_trailers', 'af3_waves', 'dplex_toggle',
            'korean_toggle', 'seek_preview')


class Glyphs(object):
    def __init__(self, path):
        self.code = {}
        for cp, name in TTFont(path).getBestCmap().items():
            self.code.setdefault(name, cp)
        self.path, self._f = path, {}

    def mask(self, name, box):
        ch = chr(self.code[name])
        big = box * 2
        font = self._f.get(big) or self._f.setdefault(big, ImageFont.truetype(self.path, big))
        l, t, r, b = font.getbbox(ch)
        c = Image.new('L', (r - l + 4, b - t + 4), 0)
        ImageDraw.Draw(c).text((2 - l, 2 - t), ch, font=font, fill=255)
        c = c.crop(c.getbbox())
        k = box / float(max(c.size))
        return c.resize((max(1, round(c.width * k)), max(1, round(c.height * k))), Image.LANCZOS)


def _place(m, size, cx, cy):
    out = Image.new('L', (size, size), 0)
    out.paste(m, (round(cx - m.width / 2.0), round(cy - m.height / 2.0)))
    return out


def alpha_of(g, glyph, badge=None, switch=None):
    s, box = SIZE * SS, BOX * SS
    a = _place(g.mask(glyph, box), s, s / 2.0, s / 2.0)
    mark = ('toggle-on' if switch == 'on' else 'toggle-off') if switch else badge
    if mark:
        side = int(box * (0.78 if switch else 0.62))
        m = g.mask(mark, side)
        cx = s / 2.0 + box / 2.0 - side * 0.12
        cy = s / 2.0 + box / 2.0 - m.height * 0.12
        ring = int(side * 0.14)
        hole = Image.new('L', (m.width + 2 * ring, m.height + 2 * ring), 0)
        d = ImageDraw.Draw(hole)
        if switch:
            d.rounded_rectangle((0, 0, hole.width - 1, hole.height - 1), radius=hole.height // 2, fill=255)
        else:
            d.ellipse((0, 0, hole.width - 1, hole.height - 1), fill=255)
        a = ImageChops.subtract(a, _place(hole, s, cx, cy))
        if not switch:
            m = g.mask(mark, int(side * 0.86))
        a = ImageChops.lighter(a, _place(m, s, cx, cy))
    return a.resize((SIZE, SIZE), Image.LANCZOS)


def _tile():
    grad = Image.new('RGB', (1, SIZE))
    for y in range(SIZE):
        k = y / float(SIZE - 1)
        grad.putpixel((0, y), tuple(round(p + (q - p) * k) for p, q in zip(TILE_TOP, TILE_BOTTOM)))
    bg = grad.resize((SIZE, SIZE)).convert('RGBA')
    shape = Image.new('L', (SIZE * SS, SIZE * SS), 0)
    ImageDraw.Draw(shape).rounded_rectangle((0, 0, SIZE * SS - 1, SIZE * SS - 1), radius=TILE_RADIUS * SS, fill=255)
    bg.putalpha(shape.resize((SIZE, SIZE), Image.LANCZOS))
    return bg


def main(font_path):
    g, tile = Glyphs(font_path), _tile()
    os.makedirs(GLASS, exist_ok=True)
    os.makedirs(TILES, exist_ok=True)
    jobs = []
    for name, (glyph, badge) in ICONS.items():
        jobs.append((name, glyph, badge, None))
        if name in SWITCHES:
            jobs += [(name + '_on', glyph, None, 'on'), (name + '_off', glyph, None, 'off')]
    white = Image.new('RGBA', (SIZE, SIZE), (255, 255, 255, 255))
    for name, glyph, badge, sw in jobs:
        a = alpha_of(g, glyph, badge, sw)
        gl = Image.new('RGBA', (SIZE, SIZE), (255, 255, 255, 0))
        gl.putalpha(a)
        gl.save(os.path.join(GLASS, name + '.png'))
        t = tile.copy()
        t.paste(white, (0, 0), a)
        t.save(os.path.join(TILES, name + '.png'))
    print('icons:', len(jobs))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
