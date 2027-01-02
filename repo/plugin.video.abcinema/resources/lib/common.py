# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Shared helpers: paths, strings, the user's choices, files and dates."""
import json
import os
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.strings import TEXT

ID = 'plugin.video.abcinema'
NAME = 'AB Cinema'
WINDOW = 'ABCinema.Window'                 # ... and the id of its window
OPEN = 'ABCinema.App'                       # home window: 'app' while the app is open


def log(msg, level=xbmc.LOGINFO):
    xbmc.log('[%s] %s' % (NAME, msg), level)


def warn(msg):
    log(msg, xbmc.LOGWARNING)


def version():
    return xbmcaddon.Addon(ID).getAddonInfo('version')


def has(addon_id):
    return xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % addon_id)


def profile(*parts):
    root = xbmcvfs.translatePath('special://profile/addon_data/%s/' % ID)
    target = os.path.join(root, *parts)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    return target


def arabic():
    return xbmc.getLanguage(xbmc.ISO_639_1).lower().startswith('ar')


def rtl():
    """The window runs from the right."""
    return arabic() and bool(prefs()['rtl'])


def T(key, *args):
    text = TEXT[key][1 if arabic() else 0]
    return text % args if args else text


def home():
    return xbmcgui.Window(10000)


def notify(msg, ms=4000):
    xbmcgui.Dialog().notification(NAME, msg, xbmcgui.NOTIFICATION_INFO, ms, False)


# ---- files --------------------------------------------------------------------

_LOCK = threading.RLock()


def read_json(name, default):
    try:
        with open(profile(name), 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except (OSError, ValueError):
        return default


def write_json(name, data):
    with _LOCK:
        target = profile(name)
        part = '%s.%d.part' % (target, threading.get_ident())
        with open(part, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(part, target)


PREFS = {'shape': 'wide', 'player': 'search', 'colour': 'title', 'size': 'normal', 'new': True, 'ratings': True, 'live': True, 'youtube': True, 'motion': True, 'start': True, 'trailers': True, 'calendar': True, 'korean': True, 'arabic': True, 'weather': True, 'rtl': True, 'spot': True,
         'af3': True, 'wait': 1, 'hidden': [], 'order': [], 'searches': []}


def prefs():
    out = dict(PREFS)
    have = read_json('prefs.json', {})
    if have.pop('tint', True) is False:         # up to 1.4
        have.setdefault('colour', 'gold')
    out.update(have)
    return out


def save_pref(key, value):
    with _LOCK:
        data = read_json('prefs.json', {})
        data[key] = value
        write_json('prefs.json', data)


# ---- how things are written ------------------------------------------------------

def clock(seconds):
    s = int(seconds)
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


def length(seconds):
    m = int(seconds) // 60
    if m <= 0:
        return ''
    text = T('hm', m // 60, m % 60) if m >= 60 and m % 60 else T('h', m // 60) if m >= 60 else T('m', m)
    return '\u200f%s\u200f' % text if arabic() else text          # a number at its start would go to the wrong side


def left(seconds):
    return T('left', length(max(60, seconds)))


def day(date):
    """'2026-01-28' as '28 January 2026', in Kodi's language."""
    try:
        y, m, d = [int(x) for x in date[:10].split('-')]
        return '%d %s %d' % (d, xbmc.getLocalizedString(20 + m), y)
    except (ValueError, TypeError):
        return ''


def today(shift=0):
    return time.strftime('%Y-%m-%d', time.localtime(time.time() + shift * 86400))
