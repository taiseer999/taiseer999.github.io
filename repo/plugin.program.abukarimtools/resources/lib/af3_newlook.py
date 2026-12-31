# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_newlook.py - "New Look" (المظهر الجديد) for Arctic Fuse 3 (4.12.121).

One setup that lays three things over the box, then reloads the skin:

    resource.images.abk.landscape/resources/*
        -> addons/skin.arctic.fuse.3/extras/icons/          (section icons)
    resources/af3_newlook/tmdbhelper_nodes/*.json  (shipped here)
        -> addon_data/plugin.video.themoviedb.helper/nodes/
    resources/af3_newlook/skinvariables/skin.arctic.fuse.3/*.json  (shipped)
        -> addon_data/script.skinvariables/nodes/skin.arctic.fuse.3/

Copy, never wipe: files with other names in those folders stay. Every file
about to be overwritten (and the list of files that did not exist before) is
zipped first to addon_data/plugin.program.abukarimtools/af3_newlook_backup/
(3 kept), so "Restore previous look" puts the box back exactly.

4.12.170 - the hub setup goes with the menus: resources/af3_newlook/
skin_settings.json holds the homeswitcher.* skin settings of the reference
box (hub type / mode / name / icon / spotlight / shortcut, home and search
layout). They are set with Skin.SetString / SetBool / Reset while AF3 is the
active skin (Kodi keeps the active skin's settings in memory, a file edit
would be written over); their previous values are kept in af3_newlook.json
and "Restore previous look" sets them back. Image paths from the reference
box are special://home/addons paths, never a machine's own folders.

The icon pack is installed (AF3's repository, else Kodi's installer) when it
is not on the box yet. After copying: cached textures of the copied icons are
dropped, the AF3 menus are rebuilt (skin_rebuild - node files are not part of
skinvariables' change check) and the skin is reloaded.

5.0.4/5.0.5 - apply() notes the AF3 version it ran on. After an AF3 update
af3_look_keep.py (Look > "After an Arctic Fuse 3 update": Ask / Apply
automatically / Do nothing) calls apply(silent=True, auto=True): no new
backup (Restore still goes back to the look before New Look) and the first
apply's saved hub settings stay what Restore puts back.

5.2.11 - skin_settings.json covers the whole hub / home setup of the
reference box, not only the homeswitcher.* values that were set: also the
unset ones (Reset, so the box ends up as the reference), hub.* (what each
hub shows), spotlight.*, widgets.*, ratings.* and customrating.* (the ratings
order, with the ratings* menus). Never abk.* (AB Tools' own) or the theme.

5.2.39 - the reference box of December 2026 (menus, widgets of every hub,
the Arabic Section as widgets - not ArabLite - and the YouTube tab):
  * skin_settings.json now holds the WHOLE AF3 setup of that box (look, info
    lines, OSD, flags, AB Tools' abk.* look switches ...), minus what belongs
    to one box (build stamps, weather, skin users, hashes). The full list is
    set on a manual apply; the re-apply after an AF3 update (auto) still sets
    only the hub / home part (AUTO_PREFIXES), so later choices stay.
  * abtools_prefs.json - AB Tools' own choices of that box (add-on tabs, OSD
    flags style, font and size, hub positions, YouTube TV look, auto trailers,
    seek preview, Glass Look state and colour theme, after-update mode). Set
    on a manual apply only, then one patch pass puts them on the skin. No
    accounts, keys or Usenet servers are in it.
  * The Arabic Section (1109) is always left as widgets: ArabLite off for
    that hub and its set-aside widgets dropped (New Look brings its own).
"""

import json
import os
import shutil
import threading
import time
import zipfile

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

RES_ID   = 'resource.images.abk.landscape'
AF3_ID   = 'skin.arctic.fuse.3'
TMDBH_ID = 'plugin.video.themoviedb.helper'

_ADDONS    = xbmcvfs.translatePath('special://home/addons/')
ADDON_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
PROFILE    = os.path.join(ADDON_DATA, 'plugin.program.abukarimtools')
BACKUP_DIR = os.path.join(PROFILE, 'af3_newlook_backup')
STATE_FILE = os.path.join(PROFILE, 'af3_newlook.json')
MENUS_ONCE = '55.60'      # 5.2.64
KEEP_BACKUPS = 3
_MANIFEST = 'abk_newlook_manifest.json'

_LOCK = threading.Lock()


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AF3NewLook] %s' % msg, level)


def _addon_path():
    return xbmcvfs.translatePath(
        xbmcaddon.Addon('plugin.program.abukarimtools').getAddonInfo('path'))


def _is_local(addon_id):
    return os.path.isfile(os.path.join(_ADDONS, addon_id, 'addon.xml'))


def _af3_dir():
    try:
        from resources.lib import patcher
        d = patcher._resolve_addon_dir(AF3_ID)
        if d and os.path.isdir(d):
            return d
    except Exception:
        pass
    d = os.path.join(_ADDONS, AF3_ID)
    return d if os.path.isdir(d) else None


# ---------------------------------------------------------------------------
# icon pack
# ---------------------------------------------------------------------------

def _repo_id():
    try:
        from resources.lib import origin_fix
        return origin_fix.AF3_REPO
    except Exception:
        return 'repository.taiseer'


def _res_dir():
    d = os.path.join(_ADDONS, RES_ID, 'resources')
    return d if os.path.isdir(d) else None


def ensure_icons():
    """Install + enable resource.images.abk.landscape when missing. Returns
    its resources/ folder or None. Never raises."""
    if _res_dir():
        return _res_dir()
    if not _LOCK.acquire(False):
        return None
    repo = _repo_id()
    try:
        from resources.lib import addon_portal as ap
        ok = False
        try:
            from resources.lib import origin_fix
            origin_fix.ensure_repo_installed(repo)
        except Exception as e:
            _log('repo check failed: %s' % e, xbmc.LOGWARNING)
        if _is_local(repo):
            zip_url, ver = ap._resolve_zip_in_repo(repo, RES_ID)
            if zip_url:
                _log('%s %s <- %s' % (RES_ID, ver, zip_url))
                ok = ap._install_zip(zip_url, RES_ID)
        if not ok:
            _log('%s: falling back to InstallAddon' % RES_ID, xbmc.LOGWARNING)
            ok = ap._kodi_install(RES_ID)
        if ok:
            ap._enable(RES_ID)
            try:
                ap._force_origin(RES_ID, repo)
            except Exception:
                pass
    except Exception as e:
        _log('install failed: %s' % e, xbmc.LOGWARNING)
    finally:
        _LOCK.release()
    return _res_dir()


# ---------------------------------------------------------------------------
# what goes where
# ---------------------------------------------------------------------------

def _pairs(src_root, dest_root):
    """(src, dest, rel) for every file under src_root (sub-folders kept)."""
    out = []
    if not src_root or not os.path.isdir(src_root):
        return out
    for base, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d != '__MACOSX' and not d.startswith('.')]
        for f in files:
            if f.startswith('.'):
                continue
            src = os.path.join(base, f)
            rel = os.path.relpath(src, src_root)
            out.append((src, os.path.join(dest_root, rel), rel))
    return out


def _plan(af3_dir, res_dir):
    ship = os.path.join(_addon_path(), 'resources', 'af3_newlook')
    return {
        'icons': _pairs(res_dir, os.path.join(af3_dir, 'extras', 'icons')),
        'tmdbh': _pairs(os.path.join(ship, 'tmdbhelper_nodes'),
                        os.path.join(ADDON_DATA, TMDBH_ID, 'nodes')),
        'menus': _pairs(os.path.join(ship, 'skinvariables', AF3_ID),
                        os.path.join(ADDON_DATA, 'script.skinvariables', 'nodes', AF3_ID)),
    }


# ---------------------------------------------------------------------------
# backup / restore
# ---------------------------------------------------------------------------

def _same(a, b):
    try:
        if os.path.getsize(a) != os.path.getsize(b):
            return False
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def _backups():
    try:
        return sorted(os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR)
                      if f.endswith('.zip'))
    except OSError:
        return []


def _backup(plan):
    """Zip every file the plan will overwrite; note the ones it will create."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    path = os.path.join(BACKUP_DIR, 'newlook_%s.zip' % time.strftime('%Y%m%d_%H%M%S'))
    created, saved = [], 0
    tmp = path + '.part'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as z:
        for pairs in plan.values():
            for src, dest, _rel in pairs:
                if not os.path.isfile(dest):
                    created.append(dest)
                elif not _same(src, dest):
                    z.write(dest, 'files/%d' % saved)
                    z.writestr('paths/%d' % saved, dest)
                    saved += 1
        z.writestr(_MANIFEST, json.dumps({'saved': saved, 'created': created}))
    if not saved and not created:          # already the New Look: keep the older backup
        os.remove(tmp)
        _log('backup skipped - nothing would change')
        return None
    os.replace(tmp, path)
    for old in _backups()[:-KEEP_BACKUPS]:
        try:
            os.remove(old)
        except OSError:
            pass
    _log('backup %s: %d saved, %d new' % (os.path.basename(path), saved, len(created)))
    return path


def _restore(path):
    n = 0
    with zipfile.ZipFile(path) as z:
        man = json.loads(z.read(_MANIFEST).decode('utf-8'))
        for i in range(int(man.get('saved') or 0)):
            dest = z.read('paths/%d' % i).decode('utf-8')
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + '.abk.part'
            with open(tmp, 'wb') as f:
                f.write(z.read('files/%d' % i))
            os.replace(tmp, dest)
            n += 1
        for dest in man.get('created') or []:
            try:
                if os.path.isfile(dest):
                    os.remove(dest)
                    n += 1
            except OSError as e:
                _log('could not remove %s: %s' % (dest, e), xbmc.LOGWARNING)
    return n


# ---------------------------------------------------------------------------
# copy + refresh
# ---------------------------------------------------------------------------

def _copy(pairs):
    n = 0
    for src, dest, rel in pairs:
        if os.path.isfile(dest) and _same(src, dest):
            continue
        try:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            tmp = dest + '.abk.part'
            shutil.copyfile(src, tmp)
            os.replace(tmp, dest)
            n += 1
        except OSError as e:
            _log('copy failed %s: %s' % (rel, e), xbmc.LOGWARNING)
    return n


def _bust_texture_cache(rels):
    """Drop Kodi's cached copies of the icons so the new files are read."""
    import glob
    import pathlib
    import sqlite3
    urls = []
    for rel in rels:
        rel = rel.replace(os.sep, '/')
        urls.append('special://skin/extras/icons/%s' % rel)
        urls.append('special://home/addons/%s/extras/icons/%s' % (AF3_ID, rel))
        urls.append(os.path.join(_ADDONS, AF3_ID, 'extras', 'icons', rel))
    dbs = sorted(glob.glob(os.path.join(
        xbmcvfs.translatePath('special://database/'), 'Textures*.db')))
    if not dbs:
        return
    thumbs = xbmcvfs.translatePath('special://thumbnails/')
    try:
        con = sqlite3.connect(pathlib.Path(dbs[-1]).resolve().as_uri() + '?mode=rw',
                              uri=True, timeout=5.0)
        cur = con.cursor()
        for u in urls:
            cur.execute('SELECT id, cachedurl FROM texture WHERE url = ?', (u,))
            for tid, cached in cur.fetchall():
                if cached:
                    try:
                        os.remove(os.path.join(thumbs, cached))
                    except OSError:
                        pass
                cur.execute('DELETE FROM sizes WHERE idtexture = ?', (tid,))
            cur.execute('DELETE FROM texture WHERE url = ?', (u,))
        con.commit()
        con.close()
    except Exception as e:
        _log('cache bust failed: %s' % e, xbmc.LOGWARNING)


def _refresh(icon_rels):
    """Textures, menus, then a skin reload (AF3 active) - in that order."""
    if icon_rels:
        _bust_texture_cache(icon_rels)
    try:
        from resources.lib import menu_reconcile
        menu_reconcile.run(rebuild=False)
    except Exception as e:
        _log('menu reconcile failed: %s' % e, xbmc.LOGWARNING)
    from resources.lib import skin_rebuild
    active = xbmc.getSkinDir() == AF3_ID
    from resources.lib.settings_engine import close_pages, safe_reload_skin
    if active:
        close_pages()                       # never rebuild/reload under a page
    skin_rebuild.force(AF3_ID)
    if not active:
        return False
    if skin_rebuild.setup_held():           # 5.2.79: setup builds once and restarts
        return True
    monitor = xbmc.Monitor()
    monitor.waitForAbort(2)
    for _ in range(300):                    # let skinvariables finish writing
                                            # (5.0.7: 90 s was too short on an AM9)
        if not skin_rebuild.busy() or monitor.waitForAbort(1):
            break
    safe_reload_skin(reopen=False)
    try:                                    # 5.2.46: reloaded here - the build owes no second reload
        if os.path.exists(skin_rebuild.RELOAD_OWED):
            os.remove(skin_rebuild.RELOAD_OWED)
    except Exception:
        pass
    return True


def _load_state():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_state(applied, **extra):
    try:
        d = _load_state()
        d.update({'applied': applied, 'time': int(time.time())})
        d.update(extra)
        os.makedirs(PROFILE, exist_ok=True)
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# skin settings (4.12.170)
# ---------------------------------------------------------------------------

def _skin_settings():
    path = os.path.join(_addon_path(), 'resources', 'af3_newlook', 'skin_settings.json')
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return [(i, t, v) for i, t, v in data if i and t in ('bool', 'string')]
    except Exception as e:
        _log('skin settings not read: %s' % e, xbmc.LOGWARNING)
        return []


def _quote(v):
    return '"%s"' % str(v).replace('\\', '\\\\').replace('"', '\\"')


def _set_skin(sid, typ, val):
    if typ == 'bool':
        xbmc.executebuiltin('Skin.SetBool(%s)' % sid if val else 'Skin.Reset(%s)' % sid)
    elif val in (None, ''):
        xbmc.executebuiltin('Skin.Reset(%s)' % sid)
    else:
        xbmc.executebuiltin('Skin.SetString(%s,%s)' % (sid, _quote(val)))


AUTO_PREFIXES = ('homeswitcher.', 'hub.', 'spotlight.', 'widgets.', 'ratings.', 'customrating.')


def _apply_skin_settings(auto=False):
    """Set the reference hub settings on the active AF3; returns the previous
    values ([id, type, value]) or None when AF3 is not the active skin.
    auto (5.2.39): only the hub / home part (AUTO_PREFIXES)."""
    items = _skin_settings()
    if auto:
        items = [it for it in items if it[0].lower().startswith(AUTO_PREFIXES)]
    if not items:
        return []
    if xbmc.getSkinDir() != AF3_ID:
        _log('AF3 is not the active skin - hub settings skipped', xbmc.LOGWARNING)
        return None
    global _CHANGED
    prev = []
    changed = 0
    for sid, typ, val in items:
        if typ == 'bool':
            cur = bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' % sid))
            same = cur == bool(val)
        else:
            cur = xbmc.getInfoLabel('Skin.String(%s)' % sid)
            same = cur == (val or '')
        prev.append([sid, typ, cur])
        if not same:                        # 5.2.46: only what differs
            _set_skin(sid, typ, val)
            changed += 1
    _CHANGED = changed
    _log('hub settings: %d checked, %d changed' % (len(items), changed))
    return prev


_CHANGED = 0


def _restore_skin_settings(prev):
    if not prev or xbmc.getSkinDir() != AF3_ID:
        return 0
    for sid, typ, val in prev:
        _set_skin(sid, typ, val)
    return len(prev)


def is_applied():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            return bool(json.load(f).get('applied'))
    except Exception:
        return False



# ---------------------------------------------------------------------------
# 5.0.4: AF3's version (af3_look_keep re-applies New Look after updates)
# ---------------------------------------------------------------------------

def _af3_version():
    """AF3's version from its addon.xml (no Kodi call, cheap to poll)."""
    af3 = _af3_dir()
    if not af3:
        return ''
    try:
        import re
        with open(os.path.join(af3, 'addon.xml'), 'r', encoding='utf-8') as f:
            head = f.read(4096)
        m = re.search(r'<addon[^>]*?\sversion="([^"]+)"', head, re.S)
        return m.group(1) if m else ''
    except Exception:
        return ''


# ---------------------------------------------------------------------------
# 5.2.39: Arabic Section as widgets, AB Tools' own choices
# ---------------------------------------------------------------------------

def _arabic_widgets():
    """The Arabic Section hub (1109) shows its widgets, never ArabLite."""
    try:
        from resources.lib import addon_tabs, arabic_hub
        cfg = addon_tabs.load_config()
        if cfg.get(arabic_hub.APP):
            cfg[arabic_hub.APP] = False
            addon_tabs._save_config(cfg)
            _log('Arabic Section: ArabLite off - widgets')
        if os.path.exists(arabic_hub.STASH):
            os.remove(arabic_hub.STASH)     # New Look's own 1109 widgets win
    except Exception as e:
        _log('Arabic Section not set to widgets: %s' % e, xbmc.LOGWARNING)


def _prefs():
    path = os.path.join(_addon_path(), 'resources', 'af3_newlook', 'abtools_prefs.json')
    try:
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as e:
        _log('AB Tools settings not read: %s' % e, xbmc.LOGWARNING)
        return {}


def _apply_prefs():
    """AB Tools' choices of the reference box. Returns the colour theme to set
    afterwards ('' = leave it). Each step on its own: one failure skips one."""
    p = _prefs()
    if not p:
        return ''

    def step(name, fn):
        try:
            fn()
            _log('setting: %s' % name)
        except Exception as e:
            _log('setting %s failed: %s' % (name, e), xbmc.LOGWARNING)

    if isinstance(p.get('addon_tabs'), dict):
        def _tabs():
            from resources.lib import addon_tabs
            cfg = addon_tabs.load_config()
            cfg.update(p['addon_tabs'])
            addon_tabs._save_config(cfg)
            addon_tabs.sync(cfg, rebuild=False)     # New Look rebuilds once, at the end
        step('add-on tabs', _tabs)
    if 'flagstyle' in p:
        def _flags():
            from resources.lib import af3_flagstyle
            af3_flagstyle.set_style(p['flagstyle'])
            af3_flagstyle.sync_skin_string(p['flagstyle'])
        step('OSD flags style', _flags)
    if 'font_face' in p:
        step('font', lambda: __import__('resources.lib.font_face', fromlist=['x']).set_choice(p['font_face']))
    if 'font_scale' in p:
        step('font size', lambda: __import__('resources.lib.font_scale', fromlist=['x']).set_mode(p['font_scale']))
    if 'hubside_left' in p:
        step('hub positions', lambda: __import__('resources.lib.af3_hubside', fromlist=['x']).set_left(p['hubside_left']))
    if isinstance(p.get('youtube_tv_look'), dict):
        def _yt():
            from resources.lib import youtube_tv_look
            cfg = youtube_tv_look.load()
            cfg.update(p['youtube_tv_look'])
            youtube_tv_look.save(cfg)
        step('YouTube TV look', _yt)
    if isinstance(p.get('trailers'), dict):
        def _tr():
            from resources.lib.af3_trailers import config
            cfg = config.load() if hasattr(config, 'load') else {}
            cfg.update(p['trailers'])
            config.save(cfg)
            if cfg.get('enabled'):
                from resources.lib import af3_trailers_toggle as t
                t._ensure_engine()              # its skin entries come with the patch pass below
        step('auto trailers', _tr)
    if isinstance(p.get('seek_preview'), dict):
        def _sp():
            from resources.lib.seek_preview import engine
            cfg = engine.load_config()
            cfg.update(p['seek_preview'])
            if cfg.get('enabled'):
                from resources.lib import seek_preview_toggle
                if not seek_preview_toggle._ensure_ffmpeg():
                    cfg['enabled'] = False
            engine.save_config(cfg)
        step('seek preview', _sp)
    if p.get('look_keep'):
        step('after an AF3 update', lambda: __import__('resources.lib.af3_look_keep', fromlist=['x'])._save(mode=p['look_keep']))
    colors = ''
    lucent = p.get('lucent')
    if isinstance(lucent, dict) and xbmc.getSkinDir() == AF3_ID:
        def _lu():
            from resources.lib import lucent_keep, lucent_back
            state = lucent_keep._load()
            state['snap'] = dict(lucent)
            state['sig'] = lucent_keep._signature()
            lucent_keep._save(state)
            lucent_back.sync_keymap(bool(lucent.get('abk.lucentplayer')))
        step('Glass Look', _lu)
        want = lucent.get('colors') or ''
        try:
            from resources.lib import lucent_keep
            if want and lucent_keep._theme_present(want) and lucent_keep._colors() != want:
                colors = want
        except Exception:
            pass
    return colors


def _patch_pass():
    """One patch pass so the choices above reach the skin files."""
    try:
        from resources.lib import patch_watchdog
        changed, failed = patch_watchdog.patch_after_install(reason='New Look')
        _log('patch pass: %d written, %d failed' % (changed, failed))
    except Exception as e:
        _log('patch pass failed: %s' % e, xbmc.LOGWARNING)


# ---------------------------------------------------------------------------
# entry points
# ---------------------------------------------------------------------------

def once_pending():
    """5.2.64: a box that uses New Look has not had its menus put in for AF3
    55.60.0 (New Look built into the skin) yet."""
    try:
        st = _load_state()
        return bool(st.get('applied')) and st.get('menus_once') != MENUS_ONCE and bool(_af3_dir())
    except Exception:
        return False


def apply(silent=False, auto=False, widgets=None):
    """Copy everything, then rebuild + reload. Returns True on success.
    auto (5.0.4): the re-apply after an AF3 update - no new backup, and the
    hub settings saved by the first apply stay the ones Restore puts back.
    widgets (5.3.1): the wizard's answer about the user's rows (widget_keep)."""
    title = T(32494)
    dlg = xbmcgui.Dialog()
    af3 = _af3_dir()
    if not af3:
        if not silent:
            dlg.ok(title, T(32499))
        return False
    res = _res_dir()
    if not res:
        dlg.notification(title, T(32501), xbmcgui.NOTIFICATION_INFO, 3000)
        res = ensure_icons()
    if not res:
        _log('%s missing - icons skipped' % RES_ID, xbmc.LOGWARNING)
        if not silent and not dlg.yesno(title, T(32500) % RES_ID):
            return False
    plan = _plan(af3, res)
    if not any(plan.values()):
        if not silent:
            dlg.ok(title, T(32506))
        return False
    # 5.2.64: New Look became AF3's own (55.60.0): its menus are put in once more on
    # every box that uses New Look, then never again - later order changes are kept
    once = False                                  # 5.2.65: never automatically
    if not auto or once:
        try:
            _backup(plan)
        except Exception as e:
            _log('backup failed: %s' % e, xbmc.LOGERROR)
            if not silent and not dlg.yesno(title, T(32507)):
                return False
    if auto:
        # 5.2.61: after an AF3 update only what the update wiped comes back - the icons in the
        # skin folder. The menus (script.skinvariables' nodes), TMDbHelper nodes and the hub /
        # home settings live in addon_data and survive the update; copying New Look's again put
        # back its order over the one the user had arranged since.
        global _CHANGED
        _CHANGED = 0
        counts = {k: (_copy(v) if (k == 'icons' or (once and k in ('menus', 'tmdbh'))) else 0)
                  for k, v in plan.items()}
        prev = None
        if once:
            _arabic_widgets()
            try:
                from resources.lib import af3_icon_link
                af3_icon_link.link_nodes()
            except Exception as e:
                _log('icon link failed: %s' % e, xbmc.LOGWARNING)
            _save_state(True, menus_once=MENUS_ONCE)
            _log('New Look menus put in once for AF3 %s (built in from now on)' % _af3_version())
    else:
        from resources.lib import widget_keep
        snap = widget_keep.before(widgets)        # 5.3.0: the user's own widget rows
        counts = {k: _copy(v) for k, v in plan.items()}
        _arabic_widgets()                         # 5.2.39
        try:                                      # 5.2.63: icons read from the resource add-on
            from resources.lib import af3_icon_link
            af3_icon_link.link_nodes()
        except Exception as e:
            _log('icon link failed: %s' % e, xbmc.LOGWARNING)
        widget_keep.after(snap)
        prev = _apply_skin_settings(auto=auto)    # 4.12.170 (5.2.39: all of it unless auto)
    colors = ''
    if not auto and prev is not None:             # 5.2.39: AB Tools' own choices
        colors = _apply_prefs()
        _patch_pass()
    if prev and not auto:
        _save_state(True, skin_prev=prev)
    _log('applied: icons %d/%d, tmdbh nodes %d/%d, af3 menus %d/%d' % (
        counts['icons'], len(plan['icons']), counts['tmdbh'], len(plan['tmdbh']),
        counts['menus'], len(plan['menus'])))
    _save_state(True, af3_version=_af3_version())  # 5.0.4
    if auto:
        dlg.notification(title, T(32666), xbmcgui.NOTIFICATION_INFO, 4000)
    else:
        dlg.notification(title, T(32502) % (len(plan['icons']), len(plan['tmdbh']),
                                             len(plan['menus'])),
                         xbmcgui.NOTIFICATION_INFO, 4000)
    if auto and not counts['menus'] and not counts['tmdbh'] and not _CHANGED:
        # 5.2.46: after an AF3 update with menus and hub settings already as
        # New Look has them, only the icons came back - no menu rebuild and no
        # extra skin reload (each one made AF3 start another build at load:
        # a storm of overlapping builds and reloads, kodi.log 2026-12-20).
        _bust_texture_cache([rel for _s, _d, rel in plan['icons']])
        _log('auto re-apply: menus and hub settings unchanged - no rebuild')
    elif not _refresh([rel for _s, _d, rel in plan['icons']]):
        dlg.notification(title, T(32505), xbmcgui.NOTIFICATION_INFO, 4000)
    if colors:                                    # 5.2.39: last - Kodi reloads the skin itself
        try:
            from resources.lib import lucent_keep
            lucent_keep.apply_colors(colors)
        except Exception as e:
            _log('colour theme not set: %s' % e, xbmc.LOGWARNING)
    return True


def restore():
    title = T(32494)
    bks = _backups()
    if not bks:
        return False
    from resources.lib import widget_keep
    snap = widget_keep.before()                   # 5.3.0
    try:
        n = _restore(bks[-1])
    except Exception as e:
        _log('restore failed: %s' % e, xbmc.LOGERROR)
        xbmcgui.Dialog().ok(title, T(32508))
        return False
    try:
        os.remove(bks[-1])                  # the next restore goes one further back
    except OSError:
        pass
    widget_keep.after(snap, restored=True)
    _restore_skin_settings(_load_state().get('skin_prev'))   # 4.12.170
    _save_state(False, skin_prev=None)
    _log('restored %d file(s) from %s' % (n, os.path.basename(bks[-1])))
    xbmcgui.Dialog().notification(title, T(32503) % n, xbmcgui.NOTIFICATION_INFO, 4000)
    af3 = _af3_dir()
    icons_dir = os.path.join(af3, 'extras', 'icons') if af3 else ''
    rels = [r for _s, _d, r in _pairs(_res_dir(), icons_dir)] if af3 else []
    if not _refresh(rels):
        xbmcgui.Dialog().notification(title, T(32505), xbmcgui.NOTIFICATION_INFO, 4000)
    return True


def run():
    """Customizations -> Look -> New Look."""
    title = T(32494)
    if not _af3_dir():
        xbmcgui.Dialog().ok(title, T(32499))
        return
    if _backups():
        idx = xbmcgui.Dialog().select(title, [T(32497), T(32498)])
        if idx == 1:
            if xbmcgui.Dialog().yesno(title, T(32509)):
                restore()
            return
        if idx != 0:
            return
    if not xbmcgui.Dialog().yesno(title, T(32496)):
        return
    apply()
