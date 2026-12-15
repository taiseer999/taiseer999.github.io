# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""glass_look.py - ABUKARIM TOOLS (4.8.57, test)

AB Tools' own glass look: white glass icons with no background
(resources/icons_glass, made by tools/gen_glass_icons.py from
resources/icons) and a see-through settings window. Off by default; the
flag is a file in addon_data so every caller reads it without an Addon
object.
"""
import os

import xbmcvfs

ADDON_ID = 'plugin.program.abukarimtools'
_FLAG = 'special://profile/addon_data/%s/glass_look.txt' % ADDON_ID
_SRC = 'resources/icons/'
_DST = 'resources/icons_glass/'


def _flag():
    return xbmcvfs.translatePath(_FLAG)


def is_on():
    try:
        return os.path.isfile(_flag())
    except Exception:
        return False


def set_on(on):
    f = _flag()
    try:
        if on:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, 'w') as fh:
                fh.write('1')
        elif os.path.isfile(f):
            os.remove(f)
    except Exception:
        pass
    return is_on()


def toggle():
    return set_on(not is_on())


# 5.2.16: a second icon set in Arctic Fuse 3's own style (Font Awesome glyphs,
# tools/gen_skin_icons.py) - resources/icons_fa (tiles) and icons_fa_glass
# (white glyphs, also the AF3 card icons). Chosen with a flag file too.
_SKIN_FLAG = 'special://profile/addon_data/%s/skin_icons.txt' % ADDON_ID
_SKIN_SRC = 'resources/icons_fa/'
_SKIN_DST = 'resources/icons_fa_glass/'


def skin_icons_on():
    try:
        return os.path.isfile(xbmcvfs.translatePath(_SKIN_FLAG))
    except Exception:
        return False


def set_skin_icons(on):
    f = xbmcvfs.translatePath(_SKIN_FLAG)
    try:
        if on:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, 'w') as fh:
                fh.write('1')
        elif os.path.isfile(f):
            os.remove(f)
    except Exception:
        pass
    on = skin_icons_on()
    sync_skin_cards(on)
    return on


def toggle_skin_icons():
    return set_skin_icons(not skin_icons_on())


def card_dir(skin=None):
    """Folder (relative to the add-on) of the white glyphs AF3 shows on its
    AB Tools cards: the skin-style set while it is chosen."""
    return 'resources/icons_fa_glass' if (skin_icons_on() if skin is None else skin) else 'resources/icons_glass'


def card_source(rel):
    """The patcher's source for an AF3 card icon (resources/icons_glass/<f>),
    taken from the skin-style set while it is chosen."""
    p = (rel or '').replace('\\', '/')
    if p.startswith('resources/icons_glass/') and skin_icons_on():
        alt = 'resources/icons_fa_glass/' + p[len('resources/icons_glass/'):]
        root = xbmcvfs.translatePath('special://home/addons/%s/' % ADDON_ID)
        if os.path.isfile(os.path.join(root, alt)):
            return alt
    return rel


def sync_skin_cards(skin=None):
    """Copy the chosen white glyphs over AF3's extras/icons/abk/ at once (the
    patcher keeps them so afterwards)."""
    try:
        import shutil
        root = xbmcvfs.translatePath('special://home/addons/%s/' % ADDON_ID)
        src = os.path.join(root, card_dir(skin))
        dst = xbmcvfs.translatePath('special://home/addons/skin.arctic.fuse.3/extras/icons/abk/')
        if not (os.path.isdir(src) and os.path.isdir(dst)):
            return 0
        n = 0
        for f in os.listdir(src):
            if not f.endswith('.png'):
                continue
            a, b = os.path.join(src, f), os.path.join(dst, f)
            try:
                with open(a, 'rb') as fa:
                    data = fa.read()
                old = None
                if os.path.isfile(b):
                    with open(b, 'rb') as fb:
                        old = fb.read()
                if old != data:
                    with open(b, 'wb') as fb:
                        fb.write(data)
                    n += 1
            except Exception:
                pass
        return n
    except Exception:
        return 0


def icon(path, on=None):
    """The icon to show for an AB Tools icon path (relative or absolute): the
    skin-style copy while that set is chosen, then the glass copy while the
    glass look is on - each only when the copy exists."""
    if not path:
        return path
    p = path.replace('\\', '/')
    i = p.rfind(_SRC)
    if i < 0:
        return path
    skin = skin_icons_on()
    glass_on = is_on() if on is None else on
    if not skin and not glass_on:
        return path
    folder = (_SKIN_DST if glass_on else _SKIN_SRC) if skin else _DST
    alt = p[:i] + folder + p[i + len(_SRC):]
    if os.path.isabs(alt) and not os.path.isfile(alt):
        if skin and glass_on:                      # fall back to the plain glass copy
            alt = p[:i] + _DST + p[i + len(_SRC):]
            return alt if os.path.isfile(alt) else path
        return path
    return alt
