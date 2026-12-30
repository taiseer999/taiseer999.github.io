# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
hide_shortcuts.py - ABUKARIM TOOLS (5.2.96)

"Hide Shortcuts" (إخفاء الاختصارات): the rows and sub-menu entries the build
itself brings to the Arctic Fuse 3 hubs, in tick lists - ticked = shown.
Nothing is deleted: a hidden item gets script.skinvariables' own
"disabled": "True" plus the tag "abk_userhide" (what "disabled" was before),
and ticking it takes both away again. A row's stacked rows go with it.

Not listed: rows of Ready Libraries / My Lists / Streaming Services (they have
their own pages) and items hidden because their add-on is missing
(menu_reconcile). The top tabs have their own page too (Home tabs).

The choice is kept in hide_shortcuts.json. ensure() (from trakt_hubs.ensure at
boot) hides the items again - without network - after a file was replaced
wholesale (restore, Widgets Layout, New Look). An item the user brought back
in the skin's own editor keeps the tag without "disabled": it is dropped from
the choice instead of being hidden again.
"""
import hashlib
import json
import os

import xbmc
import xbmcgui

from resources.lib import ready_libs
from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
TAG = 'abk_userhide'
STATE_FILE = os.path.join(os.path.dirname(ready_libs.STATE_FILE), 'hide_shortcuts.json')
OWN = ('guid-abkl', 'guid-abkt', 'guid-abks')
# hub, name string
HUBS = (('home', 32925), ('1101', 32911), ('1102', 32912), ('1103', 32926), ('1109', 32917))
PARTS = (('widgets', 32923), ('submenu', 32924))
# rows the build ships with a technical name (TMDb Helper node file -> string)
NODE_NAMES = {'moviessort.json': 32931, 'tvsort.json': 32932, 'Movies_Geners.json': 32933, 'TV_Shows_Geners.json': 32934,
              'Movies Networks.json': 32935, 'TV Networks.json': 32936}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools HideShortcuts] %s' % msg, level)


def _load():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            st = json.load(f)
        return {k: v for k, v in st.items() if isinstance(v, list)} if isinstance(st, dict) else {}
    except Exception:
        return {}


def _save(st):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        tmp = STATE_FILE + '.part'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({k: v for k, v in st.items() if v}, f)
        os.replace(tmp, STATE_FILE)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def _id(item):
    """Survives a fresh copy of the file: what the item opens and its name."""
    text = '%s|%s' % (item.get('path') or '', item.get('label') or '')
    return hashlib.sha1(text.encode('utf-8')).hexdigest()[:12]


def _stacked(item):
    return str(item.get('path') or '').startswith('Stacked_')


def entries(data):
    """[(item, [stacked rows under it], name of its group or None)]"""
    out = []

    def walk(items, group):
        lead = None
        for it in items:
            if not isinstance(it, dict):
                continue
            if _stacked(it):
                if lead is not None and not str(it.get('guid') or '').startswith(OWN):
                    lead[1].append(it)
                continue
            lead = None
            if it.get('abk_hidden') or str(it.get('guid') or '').startswith(OWN) or not (it.get('path') or it.get('label')):
                continue
            lead = (it, [], group)
            out.append(lead)
            if isinstance(it.get('submenu'), list):
                walk(it['submenu'], it)
    walk(data, None)
    return out


def hide(item):
    if not ready_libs._off(item):
        item[TAG] = 'off:%s' % item['disabled'] if 'disabled' in item else 'off'     # a plain str (skinvariables)
        item['disabled'] = 'True'


def show(item):
    tag = item.pop(TAG, None)
    item.pop('abk_trakt', None)              # hidden by My Lists > replace
    if isinstance(tag, str) and tag.startswith('off:'):
        item['disabled'] = tag[4:]
    else:
        item.pop('disabled', None)


def _show_stack(stack):
    for x in stack:                          # only what was hidden with the row
        if TAG in x or 'abk_trakt' in x:
            show(x)


def name_of(item):
    label = str(item.get('label') or '')
    node = ready_libs._params(str(item.get('path') or '')).get('filename')
    if node in NODE_NAMES:
        return T(NODE_NAMES[node])
    if label.startswith('$LOCALIZE[') and label.endswith(']'):
        try:
            return xbmc.getLocalizedString(int(label[10:-1])) or label
        except Exception:
            return label
    return label or str(item.get('path') or '')


def _write(path, data):
    tmp = path + '.abk.part'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=4))
    os.replace(tmp, path)


def pages():
    """[(state key, path, title)] of the lists that have something to show."""
    out = []
    for num, hub in HUBS:
        for part, name in PARTS:
            path = ready_libs.hub_file(num, part)
            if entries(ready_libs._read(path) or []):
                out.append((num + part, path, '%s  •  %s' % (T(hub), T(name))))
    return out


def set_hidden(key, path, hidden):
    """hidden = ids to hide in this list, everything else is shown. True when
    the file changed."""
    data = ready_libs._read(path)
    if data is None:
        return False
    before = json.dumps(data)
    done = []
    for it, stack, _g in entries(data):
        if _id(it) in hidden:
            done.append(_id(it))
            for x in [it] + stack:
                hide(x)
        else:
            if ready_libs._off(it):
                show(it)
            _show_stack(stack)
    st = _load()
    st[key] = done
    _save(st)
    if json.dumps(data) == before:
        return False
    _write(path, data)
    return True


def ensure():
    """Boot. Returns the files written."""
    st, written, changed = _load(), [], False
    for num, _h in HUBS if st else ():
        for part, _n in PARTS:
            key, path = num + part, ready_libs.hub_file(num, part)
            want = st.get(key)
            data = ready_libs._read(path) if want else None
            if not data:
                continue
            touched = False
            for it, stack, _g in entries(data):
                if _id(it) not in want or ready_libs._off(it):
                    continue
                if TAG in it:                # brought back in the skin's editor
                    want.remove(_id(it))
                    it.pop(TAG)
                    _show_stack(stack)
                    changed = touched = True
                    continue
                for x in [it] + stack:
                    hide(x)
                touched = True
            if touched:
                try:
                    _write(path, data)
                    written.append(os.path.basename(path))
                except Exception as e:
                    _log('%s: %s' % (path, e), xbmc.LOGWARNING)
    if changed:
        _save(st)
    return written


def run():
    changed, pos = False, 0
    while True:
        pgs = pages()
        if not pgs:
            xbmcgui.Dialog().ok(TITLE, T(32914))
            return
        counts = [sum(ready_libs._off(e[0]) for e in entries(ready_libs._read(p) or [])) for _k, p, _t in pgs]
        labels = [t + ('   (%s)' % (T(32921) % n) if n else '') for (_k, _p, t), n in zip(pgs, counts)] + [T(32922)]
        pos = xbmcgui.Dialog().select(T(32918), labels, preselect=min(pos, len(labels) - 1))
        if pos < 0:
            break
        if pos == len(pgs):
            for key, path, _t in pgs:
                changed = set_hidden(key, path, set()) or changed
            continue
        key, path, title = pgs[pos]
        ents = entries(ready_libs._read(path) or [])
        names = [('%s  ›  ' % name_of(g) if g else '') + name_of(it) for it, _s, g in ents]
        sel = xbmcgui.Dialog().multiselect('%s - %s' % (title, T(32920)), names,
                                           preselect=[i for i, e in enumerate(ents) if not ready_libs._off(e[0])])
        if sel is None:
            continue
        changed = set_hidden(key, path, {_id(e[0]) for i, e in enumerate(ents) if i not in sel}) or changed
    if changed:
        try:
            from resources.lib import trakt_hubs
            trakt_hubs._rebuild()
        except Exception as e:
            _log('rebuild failed: %s' % e, xbmc.LOGWARNING)
        n = sum(len(v) for v in _load().values())
        xbmcgui.Dialog().notification(TITLE, T(32918) + ' - ' + T(32921) % n, xbmcgui.NOTIFICATION_INFO, 4000)
