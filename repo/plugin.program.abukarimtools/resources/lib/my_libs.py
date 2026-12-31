# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
my_libs.py - ABUKARIM TOOLS (5.3.2; without Dex Hub since 5.3.4)

"My Plex and Nuvio" (مكتباتي من Plex وNuvio), in Ready Libraries: the user's own
libraries as Arctic Fuse 3 widget rows. They differ on every box, so nothing
is shipped: the lists are read live from the installed add-ons (SOURCES) with
Kodi's own folder listing (JSON-RPC Files.GetDirectory), the way the widget
editor of the skin does. Nothing of those add-ons is changed or read directly.

    source -> its folders (open one, or tick lists on the page) -> hub -> row

A list of titles becomes one row. A folder of folders becomes a row of tiles
with a Stacked_Folder row under it. The rows carry a guid starting with
"guid-abkm"; the widget files themselves are the only record, so a restored
backup brings everything back, and widget_keep.py treats them as the user's.

Dex Hub itself is not offered (5.3.4, the user's choice); rows made from it
before stay and are listed under "Added lists". MegaNexus shares its code:
Dex Hub's root is no folder any more: while a busy dialog is up (ours, during
the read) it takes the call for a launch, fails the listing and opens its own
Home window (routes/simple_entry.py home / _home_ui_wanted). Its
action=home_classic always lists its menu; _root() uses it where it exists.
Links that are no lists (search opens a keyboard, sign-in, settings, "More",
the way back) are left out of the pages.

An address can hold a server token: no address is ever written to the log.
"""
import hashlib
import json
import os
import re
import threading
import time
from urllib.parse import parse_qsl, urlsplit

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import paths, widget_keep
from resources.lib.i18n import T

PREFIX = 'guid-abkm'
TITLE = 'ABUKARIM TOOLS'
PKC = 'plugin.video.plexkodiconnect'
# add-on, name, what it holds, root folder
SOURCES = (
    ('plugin.video.dplex', 'DPlex', 'Plex', 'plugin://plugin.video.dplex/?content_type=video'),
    ('plugin.video.meganexus', 'MegaNexus', 'Plex · Nuvio', 'plugin://plugin.video.meganexus/?content_type=video'),
    (PKC, 'PlexKodiConnect', 'Plex', 'library://video/'),
)
WAIT_S = 45                      # a server that does not answer must not hold the page
PROBE_S = 15
SLOW = 'slow'
# add-ons whose root may open a window -> (file, word in it) that shows the menu's own address
CLASSIC = ('plugin.video.meganexus',)
CLASSIC_IN = ('resources/lib/routes/simple_entry.py', "'home_classic'")
# MegaNexus pages that are no lists of titles
NO_LIST = re.compile(r'(?:^|_)(?:search|login|logout|connect|settings|setup|accounts?|refresh)(?:_|$)'
                     r'|^(?:providers|home|home_ui|home_classic|nuvio_sync_menu|collection_set_\w+)$')
MORE = ('المزيد', 'الصفحة التالية', 'more', 'next page')
# their menu's names say neither the service nor, in Arabic, the list: action (media) -> string
NAMES = {'continue': 32975, 'nextup': 32976, 'favorites': 32977, 'nuvio_home_media movie': 32978,
         'nuvio_home_media series': 32979, 'collection_sets': 32980,
         'silo_menu': 'Silo'}
TITLES = ('movie', 'tvshow', 'season', 'episode', 'musicvideo')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools MyLibraries] %s' % msg, level)


# ───────────────────────── reading folders ─────────────────────────

def _query(path):
    r = json.loads(xbmc.executeJSONRPC(json.dumps({
        'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
        'params': {'directory': path, 'media': 'files', 'properties': ['art', 'thumbnail']}})))
    if 'error' in r:
        return None
    return [f for f in (r.get('result') or {}).get('files') or [] if isinstance(f, dict) and f.get('file')]


def listing(path, wait=WAIT_S):
    """The entries of a folder; None = it failed, SLOW = no answer in time."""
    box = {}

    def work():
        try:
            box['got'] = _query(path)
        except Exception as e:
            _log('a folder could not be read: %s' % type(e).__name__, xbmc.LOGWARNING)
            box['got'] = None
    t = threading.Thread(target=work, name='abk-my-libs', daemon=True)
    t.start()
    mon, end = xbmc.Monitor(), time.time() + wait
    while t.is_alive() and time.time() < end:
        if mon.waitForAbort(0.1):
            return None
    if t.is_alive():
        _log('no answer after %d s' % wait, xbmc.LOGWARNING)
        return SLOW
    return box.get('got')


def _busy(path, wait=WAIT_S):
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
    try:
        return listing(path, wait)
    finally:
        xbmc.executebuiltin('Dialog.Close(busydialognocancel)')


def _label(f):
    s = re.sub(r'\[/?(?:B|I|LIGHT|UPPERCASE|LOWERCASE|CAPITALIZE|COLOR[^\]]*)\]', '', str(f.get('label') or ''), flags=re.I)
    return re.sub(r'\s+', ' ', s.replace('[CR]', ' ')).strip()


def _icon(f):
    art = f.get('art') or {}
    return art.get('icon') or art.get('thumb') or art.get('poster') or f.get('thumbnail') or 'DefaultFolder.png'


def _root(source):
    aid, _name, _what, root = source
    if aid in CLASSIC:
        try:
            with open(os.path.join(xbmcvfs.translatePath('special://home/addons/%s/' % aid), *CLASSIC_IN[0].split('/')),
                      'r', encoding='utf-8') as f:
                if CLASSIC_IN[1] in f.read():
                    return 'plugin://%s/?action=home_classic' % aid
        except Exception:
            pass
    return root


def _args(path):
    return dict(parse_qsl(urlsplit(path).query))


def _is_list(f, seen):
    """False for the links of a MegaNexus page that are no lists. seen = the
    arguments of the pages on the way here."""
    a = _args(f['file'])
    if NO_LIST.search(a.get('action') or '') or a in seen or _label(f).lower() in MORE:
        return False
    return True


def folders(aid, path, root, seen=()):
    """(sub-folders to show, does the page hold titles?), or None / SLOW.
    Titles (a show is a folder too) are not sub-folders."""
    got = _busy(path)
    if got is None or got == SLOW:
        _log('%s: "%s" %s' % (aid, _args(path).get('action') or 'root', 'did not answer in time' if got else 'gave no list'),
             xbmc.LOGWARNING)
        return got
    if aid in CLASSIC:
        got = [f for f in got if _is_list(f, seen)]
        if path == root:
            for f in got:
                a = _args(f['file'])
                name = NAMES.get(' '.join(x for x in (a.get('action'), a.get('media')) if x))
                if name:
                    f['label'] = T(name) if isinstance(name, int) else name
    titles = any(f.get('type') in TITLES or f.get('filetype') == 'file' for f in got)
    out = [f for f in got if f.get('filetype') == 'directory' and f.get('type') not in TITLES and _label(f)]
    if aid == PKC and path == root:              # Kodi's own nodes are not Plex; PKC names its nodes Plex-<id>
        out = [f for f in out if re.match(r'library://video/plex-', f['file'], re.I)]
    return out, titles


def installed():
    return [s for s in SOURCES if paths.has_addon(s[0])]


# ───────────────────────── rows ─────────────────────────

def places():
    """[(file part, name)] of the hubs a row can go to."""
    out = [('home', T(32951)), ('1101', T(32911)), ('1102', T(32912))]
    have = widget_keep._files()
    return [(n, lab) for n, lab in out if _file(n) in have or _default(n) is not None]


def _file(num):
    return 'skinvariables-shortcut-%swidgets.json' % num


def _default(num):
    data = widget_keep._load(xbmcvfs.translatePath(
        'special://home/addons/%s/shortcuts/%s' % (widget_keep.AF3_ID, _file(num))))
    return data if isinstance(data, list) else None


def ours(it):
    return isinstance(it, dict) and str(it.get('guid') or '').startswith(PREFIX)


def _guid(num, path):
    return '%s-%s-%s' % (PREFIX, num, hashlib.md5(path.encode('utf-8')).hexdigest()[:10])


def current():
    """[(file name, row)] of every row made here, without the stacked ones."""
    return [(name, it) for name, rows in widget_keep._files().items() for it in rows
            if ours(it) and not widget_keep._stacked(it)]


def _row(num, name, path, branch, wide):
    guid = _guid(num, path)
    items = [{'label': name, 'path': path, 'target': 'videos', 'icon': 'special://skin/extras/icons/list-ol.png',
              'guid': guid, 'widget_style': 'Landscape' if branch or wide else 'Poster'}]
    if branch:
        items.append({'label': 'Stacked Folder', 'path': 'Stacked_Folder', 'target': '',
                      'icon': 'special://skin/extras/icons/list-ol.png', 'guid': guid + '-stack', 'widget_style': 'Poster'})
    return items


def _kind(path):
    """(folder of folders?, wide pictures?) of a list, from its first entries."""
    got = _busy(path, PROBE_S)
    got = got[:10] if isinstance(got, list) else []
    if not got:
        return False, False
    if any(f.get('type') in TITLES or f.get('filetype') != 'directory' for f in got):
        return False, all(f.get('type') == 'episode' for f in got)
    return True, True


def add(num, picks):
    """picks = [(name, path)]. Returns the number of rows added."""
    name = _file(num)
    data = widget_keep._files().get(name)
    if data is None:
        data = _default(num) or []
    have = {str(it.get('guid') or '') for it in data if isinstance(it, dict)}
    n = 0
    for label, path in picks:
        if _guid(num, path) in have:
            continue
        data = data + _row(num, label, path, *_kind(path))
        n += 1
    if n:
        widget_keep.backup()
        widget_keep._dump(os.path.join(widget_keep.NODES, name), data)
        _log('%d row(s) added to %s' % (n, num))
    return n


def remove(guids):
    """Take these rows (and the stacked rows under them) out again."""
    gone = set(guids) | {g + '-stack' for g in guids}
    n = 0
    for name, rows in widget_keep._files().items():
        new = [it for it in rows if str(it.get('guid') or '') not in gone]
        if len(new) != len(rows):
            if not n:
                widget_keep.backup()
            widget_keep._dump(os.path.join(widget_keep.NODES, name), new)
            n += 1
    return n


# ───────────────────────── pages ─────────────────────────

def _li(label, label2='', icon=''):
    li = xbmcgui.ListItem(label, label2)
    li.setArt({'icon': icon, 'thumb': icon})
    return li


def _place(picks):
    """Ask for the hub and add. Returns rows added."""
    pl = places()
    if not pl:
        xbmcgui.Dialog().ok(TITLE, T(32914))
        return 0
    pos = xbmcgui.Dialog().select(T(32967), [lab for _n, lab in pl])
    if pos < 0:
        return 0
    n = add(pl[pos][0], picks)
    xbmcgui.Dialog().notification(TITLE, T(32968) % n if n else T(32969), xbmcgui.NOTIFICATION_INFO, 3000)
    return n


def _browse(source):
    aid, name = source[:2]
    root = _root(source)
    added, stack = 0, [(name, root, 0)]
    cache = {}
    while stack:
        title, path, pos = stack[-1]
        if path not in cache:
            cache[path] = folders(aid, path, root, [_args(p) for _t, p, _n in stack])
        page = cache[path]
        subs, titles = page if isinstance(page, tuple) else ((), False)
        if not subs and (not titles or len(stack) == 1):
            cache.pop(path)
            xbmcgui.Dialog().ok(TITLE, T(32974) % (title, WAIT_S) if page == SLOW else T(32973) % title if page is None
                                else T(32970) % title)
            stack.pop()
            continue
        made = {str(it.get('path')) for _f, it in current()}
        head = []
        if len(stack) > 1:
            head.append(('this', _li(T(32965) % title, T(32971) if path in made else '', 'DefaultAddonsInstalled.png')))
        if subs:
            head.append(('tick', _li(T(32966), '', 'DefaultPlaylist.png')))
        lis = [li for _k, li in head] + [
            _li(('[COLOR FF38C172]✓[/COLOR]  ' if f['file'] in made else '') + _label(f), '', _icon(f)) for f in subs]
        pos = xbmcgui.Dialog().select(title, lis, preselect=min(pos, len(lis) - 1), useDetails=True)
        if pos < 0:
            stack.pop()
            continue
        stack[-1] = (title, path, pos)
        if pos >= len(head):
            f = subs[pos - len(head)]
            stack.append((_label(f), f['file'], 0))
        elif head[pos][0] == 'this':
            added += _place([(title, path)])
        else:
            got = xbmcgui.Dialog().multiselect(T(32966), [_li(_label(f), '', _icon(f)) for f in subs], useDetails=True)
            if got:
                added += _place([(_label(subs[i]), subs[i]['file']) for i in got])
    return added


def _manage():
    rows = current()
    lis = [_li(str(it.get('label') or ''), widget_keep._where(name)) for name, it in rows]
    keep = xbmcgui.Dialog().multiselect(T(32964), lis, preselect=list(range(len(lis))), useDetails=True)
    if keep is None:
        return 0
    return remove([it['guid'] for i, (_n, it) in enumerate(rows) if i not in keep])


def run():
    """The page. Rebuilds the menus once at the end when something changed."""
    changed = 0
    while True:
        srcs, mine = installed(), current()
        if not srcs and not mine:
            xbmcgui.Dialog().ok(TITLE, T(32972))
            break
        lis = [_li(s[1], s[2], 'special://home/addons/%s/icon.png' % s[0]) for s in srcs]
        if mine:
            lis.append(_li(T(32964), T(32902) % len(mine), 'DefaultPlaylist.png'))
        pos = xbmcgui.Dialog().select(T(32962), lis, useDetails=True)
        if pos < 0:
            break
        changed += _browse(srcs[pos]) if pos < len(srcs) else _manage()
    if changed:
        from resources.lib import trakt_hubs
        trakt_hubs._rebuild()
    return changed
