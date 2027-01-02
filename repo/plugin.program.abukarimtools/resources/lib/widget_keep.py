# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
widget_keep.py - ABUKARIM TOOLS (5.3.0)

"Keep My Widgets" (الحفاظ على ودجاتي): the widget rows a user added to
Arctic Fuse 3 survive New Look and Widgets Layout, which replace the widget
files (script.skinvariables nodes, skinvariables-shortcut-*widgets.json).

    snap = widget_keep.before()     just before the files are replaced:
                                    a backup, and the user's own rows
    ... files replaced ...
    widget_keep.after(snap)         notes the new layout's rows, then puts
                                    the user's rows back, each one after the
                                    row it used to follow
    (the caller rebuilds the menus)

Which rows are the user's: all that are not in the layout. The rows of the
layout are noted in abk_widgets_base.json beside the widget files, so it
travels with them in every backup. A box without that note (layout put in
before 5.3.0) is compared with New Look and AF3's defaults; that is certain
only if New Look is what was applied, otherwise the user is asked - and
during setup, where nothing may ask, only Ready Libraries rows are kept.

Rows of Trakt Lists, Streaming Services and the anime rows have their own
saved picks and come back through trakt_hubs.ensure().

Installation Wizard (5.3.1, setup_flow.ask_widgets): when a backup of AB Tools
is restored - or only lies on the box or a USB stick - the wizard asks what to
do with the widgets in it: as in the backup / the new layout plus the user's
rows / the new layout only. ask_setup() asks, apply_setup() does it in the
layout step, with the rows read straight from the backup zip.

Modes (widget_keep.json): auto (default), ask, off. Backups are made in every
mode: before each replacement and at boot when something changed (10 kept).
"""
import json
import os
import re
import time
import zipfile

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

AF3_ID = 'skin.arctic.fuse.3'
TITLE = 'ABUKARIM TOOLS'
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
NODES = os.path.join(_DATA, 'script.skinvariables', 'nodes', AF3_ID)
PROFILE = os.path.join(_DATA, 'plugin.program.abukarimtools')
STATE_FILE = os.path.join(PROFILE, 'widget_keep.json')
BACKUPS = os.path.join(PROFILE, 'widget_backups')
BASE = 'abk_widgets_base.json'
AUTO, ASK, OFF = 'auto', 'ask', 'off'
MODES = ((AUTO, 32940), (ASK, 32941), (OFF, 32942))
KEPT = 10
READY = ('guid-abkl', 'guid-abkm')              # ready_libs, my_libs: always the user's
OWN_PICKS = ('guid-abkt', 'guid-abks', 'guid-abkn')     # trakt_hubs, streaming_rows, anime rows
SAME, ROWS, NEW = 'same', 'rows', 'new'          # answers of the wizard's page
_ZIP_NODES = 'addon_data/script.skinvariables/nodes/%s/' % AF3_ID
_ZIP_TMDBH = 'addon_data/plugin.video.themoviedb.helper/nodes/'
ASK_MS = 90000                       # no answer = every row is kept
_FILE = re.compile(r'^skinvariables-shortcut-(?:home|\d+)widgets\.json$')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools WidgetKeep] %s' % msg, level)


# ───────────────────────── files ─────────────────────────

def _load(path):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _dump(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.abk.part', 'w', encoding='utf-8') as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=4))
    os.replace(path + '.abk.part', path)


def _files(folder=None):
    """{file name: rows} of every widget file."""
    folder = folder or NODES
    out = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else ():
        if _FILE.match(name):
            data = _load(os.path.join(folder, name))
            if isinstance(data, list):
                out[name] = [it for it in data if isinstance(it, dict)]
    return out


def _state():
    st = _load(STATE_FILE)
    return st if isinstance(st, dict) else {}


def _set_state(**kw):
    st = _state()
    st.update(kw)
    try:
        _dump(STATE_FILE, st)
    except OSError as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def mode():
    m = _state().get('mode')
    return m if m in dict(MODES) else AUTO


def set_mode(m):
    if m in dict(MODES):
        _set_state(mode=m)


def mode_label(m=None):
    return T(dict(MODES)[m or mode()])


# ───────────────────────── backups ─────────────────────────

def backups():
    try:
        return [os.path.join(BACKUPS, f) for f in sorted(os.listdir(BACKUPS), reverse=True)
                if f.startswith('widgets-') and f.endswith('.json')]
    except OSError:
        return []


def backup():
    """The widget files as they are now. False when the newest backup is the
    same already (or there is nothing to keep)."""
    files = _files()
    if not files:
        return False
    data = {'files': files, 'base': _load(os.path.join(NODES, BASE)),
            'ready_libs': _load(os.path.join(PROFILE, 'ready_libs.json'))}
    old = backups()
    if old and _load(old[0]) == data:
        return False
    name = time.strftime('widgets-%Y%m%d-%H%M%S')
    if old and os.path.basename(old[0])[:-5] >= name:       # the clock went back, or twice in one second
        name = os.path.basename(old[0])[:-5] + 'a'
    _dump(os.path.join(BACKUPS, name + '.json'), data)
    for path in backups()[KEPT:]:
        try:
            os.remove(path)
        except OSError:
            pass
    _log('backup %s (%d files)' % (name, len(files)))
    return True


def boot():
    """At start: a backup when the widgets changed since the last one."""
    try:
        backup()
    except Exception as e:
        _log('boot backup failed: %s' % e, xbmc.LOGWARNING)


def _when(path):
    m = re.match(r'widgets-(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)', os.path.basename(path))
    return '%s-%s-%s  %s:%s' % m.groups() if m else os.path.basename(path)


def _restore(path):
    data = _load(path)
    if not isinstance(data, dict) or not isinstance(data.get('files'), dict) or not data['files']:
        return 0
    backup()                                    # so this can be undone too
    for name, rows in data['files'].items():
        if _FILE.match(name):
            _dump(os.path.join(NODES, name), rows)
    _set_base(data.get('base'))
    if isinstance(data.get('ready_libs'), dict):
        _dump(os.path.join(PROFILE, 'ready_libs.json'), data['ready_libs'])
    return len(data['files'])


# ───────────────────────── whose row is it ─────────────────────────

def _guid(it):
    return str(it.get('guid') or '')


def _stacked(it):
    return str(it.get('path') or '').startswith('Stacked_')


def _path(it):
    """A row's address without what changes by itself; '' for stacked rows."""
    p = str(it.get('path') or '')
    return '' if _stacked(it) else re.sub(r'[&?](?:reload|widget)=[^&]*', '', p).lower()


def _ids(files):
    guids = sorted({_guid(it) for rows in files.values() for it in rows if _guid(it)})
    return {'guids': guids, 'paths': {name: sorted({_path(it) for it in rows if _path(it)}) for name, rows in files.items()}}


def _set_base(base):
    path = os.path.join(NODES, BASE)
    if base:
        _dump(path, base)
    elif os.path.isfile(path):
        os.remove(path)


def _shipped():
    """New Look's and AF3's own rows, for a box without a note."""
    from resources.lib import paths
    out = {'guids': set(), 'paths': {}}
    for folder in (os.path.join(paths.ADDON_PATH, 'resources', 'af3_newlook', 'skinvariables', AF3_ID),
                   xbmcvfs.translatePath('special://home/addons/%s/shortcuts/' % AF3_ID)):
        ids = _ids(_files(folder))
        out['guids'].update(ids['guids'])
        for name, p in ids['paths'].items():
            out['paths'].setdefault(name, set()).update(p)
    return out


def _new_look_on():
    try:
        from resources.lib import af3_newlook, af3_shortcuts
        last = af3_shortcuts.current_mode()
        return last == af3_shortcuts.LIGHT or (last is None and af3_newlook.is_applied())
    except Exception:
        return False


def _base(files, src=None):
    """(guids, paths, certain). src: the backup the files come from."""
    ship = _shipped()
    note = src['note'] if src else _load(os.path.join(NODES, BASE))
    if isinstance(note, dict) and note.get('guids'):
        have = {_guid(it) for rows in files.values() for it in rows}
        guids = set(note['guids'])
        # the files were replaced by something else since (the wizard's Patch GUI): the note is void
        if len(guids & have) * 2 >= len(guids):
            for name, p in (note.get('paths') or {}).items():
                ship['paths'].setdefault(name, set()).update(p)
            return guids | ship['guids'], ship['paths'], True
    return ship['guids'], ship['paths'], not src and _new_look_on()


def _mine(files, src=None):
    """({file: [[row, its stacked rows...]]} of the user's rows, certain)"""
    guids, paths, certain = _base(files, src)
    out = {}
    for name, rows in files.items():
        groups = []
        for it in rows:
            if _stacked(it) and groups:
                groups[-1].append(it)
            else:
                groups.append([it])
        for g in groups:
            head = g[0]
            if _guid(head).startswith(OWN_PICKS):
                continue
            if _guid(head).startswith(READY) or not (_guid(head) in guids or _path(head) in paths.get(name, ())):
                out.setdefault(name, []).append(g)
            else:                              # the layout's row with a stacked row of the user's under it
                extra = [it for it in g[1:] if _guid(it) and _guid(it) not in guids]
                if extra:
                    out.setdefault(name, []).append(extra)
    return out, certain


# ───────────────────────── before / after ─────────────────────────

def _in_setup():
    try:
        from resources.lib import setup_overlay
        return bool(xbmcgui.Window(10000).getProperty(setup_overlay.PROP_RUNNING))
    except Exception:
        return False


def _where(name):
    if 'homewidgets' in name:
        return T(32951)
    num = re.search(r'(\d+)widgets', name).group(1)
    hubs = _load(os.path.join(NODES, 'skinvariables-shortcut-hubs.json')) or []
    lab = next((str(h.get('label') or '') for h in hubs if isinstance(h, dict) and str(h.get('window')) == num), '')
    return (xbmc.getInfoLabel(lab) if lab.startswith('$') else lab) or num


def _choose(mine, wait=ASK_MS):
    flat = [(name, g) for name, gs in mine.items() for g in gs]
    li = [xbmcgui.ListItem(str(g[0].get('label') or g[0].get('path') or ''), _where(name)) for name, g in flat]
    got = xbmcgui.Dialog().multiselect(T(32948), li, autoclose=wait, preselect=list(range(len(li))), useDetails=True)
    if got is None:
        return mine                            # Back / no answer: nothing is lost
    out = {}
    for i in got:
        out.setdefault(flat[i][0], []).append(flat[i][1])
    return out


def before(plan=None):
    """Call before the widget files are replaced. Never raises."""
    try:
        backup()
        if plan:
            return plan                        # the wizard asked already
        m, files = mode(), _files()
        if m == OFF or not files:
            return {'mine': {}, 'files': files, 'off': m == OFF}
        mine, certain = _mine(files)
        ready = {n: r for n, r in ((n, [g for g in gs if _guid(g[0]).startswith(READY)]) for n, gs in mine.items()) if r}
        if _in_setup():
            if not certain:
                mine = ready
        elif mine and (m == ASK or (not certain and mine != ready)):
            mine = _choose(mine)
        return {'mine': mine, 'files': files}
    except Exception as e:
        _log('before: %s' % e, xbmc.LOGERROR)
        return {'mine': {}, 'files': {}}


def _insert(new, old, group, mine):
    """group into new, after the nearest row before it that is there too. When
    the layout's rows it stood below are gone, it goes to the end."""
    have = {_guid(it) for it in new if _guid(it)}
    if _guid(group[0]) in have:
        return False
    if not _stacked(group[0]) and _path(group[0]) in {_path(it) for it in new}:
        return False                           # the layout brings it itself
    pos = next((i for i, it in enumerate(old) if it is group[0]), len(old))
    if _stacked(group[0]):                     # it follows one row: only right under that one
        prev = _guid(old[pos - 1]) if pos else ''
        at = next((i for i, it in enumerate(new) if prev and _guid(it) == prev), None)
        if at is None:
            return False
        new[at + 1:at + 1] = group
        return True
    if pos == 0:
        new[0:0] = group
        return True
    at, gone = len(new), False
    for it in reversed(old[:pos]):
        if _guid(it) and _guid(it) in have:
            if gone and _guid(it) in mine:
                break
            at = next(i for i, x in enumerate(new) if _guid(x) == _guid(it)) + 1
            while at < len(new) and _stacked(new[at]):
                at += 1
            break
        gone = gone or _guid(it) not in mine
    new[at:at] = group
    return True


def after(snap, restored=False, same_layout=False):
    """Call once the files are replaced, before the menu rebuild. restored:
    New Look was taken out again, so the note of before it counts again.
    same_layout: nothing was replaced, only the rows are added.
    Returns the number of rows put back. Never raises."""
    count = 0
    try:
        files = _files()
        if same_layout:
            pass
        elif restored:
            _set_base(_state().get('prev_base'))
            _set_state(prev_base=None)
        else:
            _set_state(prev_base=_load(os.path.join(NODES, BASE)))
            # rows with saved picks of their own are never the layout's
            _set_base(_ids({n: [it for it in rows if not _guid(it).startswith(OWN_PICKS + READY)]
                            for n, rows in files.items()}))
        for name, groups in (snap.get('mine') or {}).items():
            new = files.get(name)
            if new is None:                    # no file of the user's yet: AF3 shows its own rows
                new = _load(xbmcvfs.translatePath('special://home/addons/%s/shortcuts/%s' % (AF3_ID, name)))
            new = [it for it in new or [] if isinstance(it, dict)]
            ids = {_guid(it) for g in groups for it in g}
            put = [g for g in groups if _insert(new, snap['files'][name], g, ids)]
            if put:
                _dump(os.path.join(NODES, name), new)
                count += len(put)
        if not snap.get('off') and not _in_setup():     # setup has its own steps for these
            from resources.lib import trakt_hubs
            trakt_hubs.ensure(rebuild=False)
        _log('%d row(s) of the user put back' % count)
        if count and not _in_setup():
            xbmcgui.Dialog().notification(TITLE, T(32947) % count, xbmcgui.NOTIFICATION_INFO, 4000)
    except Exception as e:
        _log('after: %s' % e, xbmc.LOGERROR)
    return count


# ───────────────────────── backups of the whole box (backup_manager) ─────────────────────────

def restored(names):
    """A backup was written over userdata; names = its members. The widget
    files are now the backup's, so a note that is not from it goes, and
    Ready Libraries learns its picks from the rows (they are not in the
    backup: AB Tools' own folder never is). Never raises."""
    try:
        names = {n.replace('\\', '/').lstrip('/') for n in names}
        mine = [n for n in names if n.startswith(_ZIP_NODES) and _FILE.match(n[len(_ZIP_NODES):])]
        if not mine:
            return
        if _ZIP_NODES + BASE not in names:
            _set_base(None)
        if _ZIP_NODES + 'abk_cinema/state.json' not in names:       # 5.4.0
            from resources.lib import cinema_home
            cinema_home.forget()
        _adopt()
    except Exception as e:
        _log('restored: %s' % e, xbmc.LOGWARNING)


def _adopt():
    from resources.lib import ready_libs
    ready_libs.adopt()


def read_zip(path):
    """{'files', 'note', 'path'} of the AF3 widgets in a backup, or None."""
    try:
        with zipfile.ZipFile(path) as zf:
            files, note = {}, None
            members = {n.replace('\\', '/').lstrip('/'): n for n in zf.namelist()}
            # 5.4.0: made while AB Cinema was the home - the user's own rows are in its off/
            kept, st = _ZIP_NODES + 'abk_cinema/', {}
            if kept + 'state.json' in members:
                try:
                    st = json.loads(zf.read(members[kept + 'state.json']).decode('utf-8'))
                except ValueError:
                    pass
            own = kept + 'off/' if st.get('on') and st.get('place') == 'on' else _ZIP_NODES
            for rel, n in members.items():
                if not rel.startswith(_ZIP_NODES):
                    continue
                name = rel[len(_ZIP_NODES):]
                if own != _ZIP_NODES and name != BASE:
                    name = rel[len(own):] if rel.startswith(own) else ''
                if name != BASE and not _FILE.match(name):
                    continue
                try:
                    data = json.loads(zf.read(n).decode('utf-8'))
                except ValueError:
                    continue
                if name == BASE:
                    note = data if isinstance(data, dict) else None
                elif isinstance(data, list):
                    files[name] = [it for it in data if isinstance(it, dict)]
        return {'files': files, 'note': note, 'path': path} if any(files.values()) else None
    except Exception as e:
        _log('%s: %s' % (os.path.basename(path), e), xbmc.LOGWARNING)
        return None


def _zip_nodes(path):
    """TMDb Helper's custom nodes of a backup that are not on the box: rows can open them."""
    count = 0
    with zipfile.ZipFile(path) as zf:
        for n in zf.namelist():
            rel = n.replace('\\', '/').lstrip('/')
            name = rel[len(_ZIP_TMDBH):] if rel.startswith(_ZIP_TMDBH) else ''
            dest = os.path.join(_DATA, 'plugin.video.themoviedb.helper', 'nodes', name)
            if not name.endswith('.json') or '/' in name or os.path.exists(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, 'wb') as f:
                f.write(zf.read(n))
            count += 1
    return count


# ───────────────────────── Installation Wizard ─────────────────────────

def _row_id(name, group):
    return '%s|%s' % (name, _guid(group[0]) or _path(group[0]))


def ask_setup(path, restoring, prev=None):
    """The wizard's page. path: the backup; restoring: it is restored as a
    whole in this setup. {'path', 'what', 'rows'} or None (no widgets in it)."""
    from resources.lib import dialog_guard
    src = read_zip(path)
    if not src:
        return None
    mine, certain = _mine(src['files'], src)
    count = sum(len(gs) for gs in mine.values())
    keys = [SAME] + ([ROWS] if count else []) + [NEW]
    texts = {SAME: (32954, T(32955)), ROWS: (32956, T(32957) % count), NEW: (32958, T(32959))}
    li = [xbmcgui.ListItem(T(texts[k][0]), texts[k][1]) for k in keys]
    old = (prev or {}).get('what')
    pos = dialog_guard.select(T(32953) % os.path.basename(path), li, useDetails=True,
                              preselect=keys.index(old) if old in keys else 0 if restoring else len(keys) - 1)
    # Back: nothing is lost from a backup being restored, nothing is brought in from another one
    what = keys[pos] if pos is not None and pos >= 0 else (SAME if restoring else NEW)
    out = {'path': path, 'what': what, 'restoring': bool(restoring)}
    if what == ROWS:
        if not certain:                        # made before 5.3.0: which rows are the user's is a guess
            mine = _choose(mine, 0)
        out['rows'] = [_row_id(name, g) for name, gs in mine.items() for g in gs]
    return out


def setup_label(ans):
    if not ans:
        return ''
    if ans['what'] == ROWS:
        return T(32960) % len(ans.get('rows') or [])
    return T({SAME: 32954, NEW: 32958}[ans['what']])


def _put_all(src):
    """The backup's widget files as they are (the rest of it is not restored)."""
    for name, rows in src['files'].items():
        _dump(os.path.join(NODES, name), rows)
    _set_base(src['note'])


def apply_setup(ans, layout, apply_layout):
    """The layout step. apply_layout(mode, plan) puts a layout in; layout is
    None / 'keep' when none was chosen. Returns True / False."""
    from resources.lib import skin_rebuild
    what = ans['what']
    src = read_zip(ans['path']) if what != NEW else None
    if what != NEW and not src and ans.get('restoring'):
        # the stick is gone, but its files are on the box since the restore step
        src = {'files': _files(), 'note': _load(os.path.join(NODES, BASE)), 'path': ''}
    if what != NEW and not (src and src['files']):
        _log('setup: %s cannot be read any more' % ans['path'], xbmc.LOGWARNING)
        what, src, failed = NEW, None, True
    else:
        failed = False
    if src and src['path']:
        try:
            _zip_nodes(src['path'])
        except Exception as e:
            _log('TMDb Helper nodes: %s' % e, xbmc.LOGWARNING)
    if what == SAME:
        if not ans.get('restoring'):
            backup()
            _put_all(src)
            _adopt()
            skin_rebuild.force(AF3_ID)
        return True
    plan = {'mine': {}, 'files': {}, 'off': True}
    if what == ROWS:
        rows = set(ans.get('rows') or ())
        mine, _certain = _mine(src['files'], src)
        plan = {'files': src['files'], 'mine': {
            n: [g for g in gs if _row_id(n, g) in rows] for n, gs in mine.items()}}
    ok = True
    if layout and layout != 'keep':
        ok = apply_layout(layout, plan)        # calls before(plan) / after()
    elif what == ROWS and not ans.get('restoring'):
        backup()
        if after(plan, same_layout=True):
            skin_rebuild.force(AF3_ID)
    if what == ROWS or ans.get('restoring'):   # also: rows left behind must not come back at boot
        _adopt()
    return bool(ok) and not failed


# ───────────────────────── menu ─────────────────────────

def run():
    dlg = xbmcgui.Dialog()
    while True:
        olds = backups()
        pos = dlg.select(T(32938), [T(32950) % mode_label(), T(32943), '%s (%d)' % (T(32944), len(olds))])
        if pos == 0:
            keys = [k for k, _l in MODES]
            got = dlg.select(T(32938), [T(lab) for _k, lab in MODES], preselect=keys.index(mode()))
            if got >= 0:
                set_mode(keys[got])
        elif pos == 1:
            made = backup()
            dlg.notification(TITLE, T(32945) if made or backups() else T(32949), xbmcgui.NOTIFICATION_INFO, 3000)
        elif pos == 2:
            if not olds:
                dlg.ok(TITLE, T(32949))
                continue
            got = dlg.select(T(32944), [_when(p) for p in olds])
            if got < 0 or not dlg.yesno(TITLE, T(32946) % _when(olds[got])):
                continue
            try:
                n = _restore(olds[got])
            except Exception as e:
                _log('restore failed: %s' % e, xbmc.LOGERROR)
                n = 0
            if n:
                from resources.lib import trakt_hubs
                trakt_hubs._rebuild()
            else:
                dlg.ok(TITLE, T(32952))
            return
        else:
            return
