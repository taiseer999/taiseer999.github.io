# -*- coding: utf-8 -*-
"""
core_update.py - mandatory update of AB Wizard and AB Tools at start-up (4.5.0).

Runs first in service.py, before any other wizard module is imported, so the
rest of the start-up already uses the new files. No question, no restart.

Kodi's own auto-update does this too, but at a moment of its own choosing: it
has stopped AB Tools in the middle of its setup (kodi.log 2026-12-17). Here:

  1. read the current version of both from the ABUKARIM repository;
  2. newer: download, check the zip, install missing dependencies first;
  3. swap the whole folder by rename - on any error the old one goes back;
  4. Window(Home).Property(abwizard.core_update) = check / run / done, which
     AB Tools (5.2.80+) waits for before it starts or resumes its setup.

No network, a broken zip or a dependency that cannot be had: nothing changes and
start-up goes on with the installed version. Only the standard library is used.
"""
import importlib
import json
import os
import re
import shutil
import time
import urllib.request
import zipfile

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

WIZARD = 'plugin.program.ABUKARIMwizard'
TOOLS = 'plugin.program.abukarimtools'
CORE = (TOOLS, WIZARD)
BASE = 'https://raw.githubusercontent.com/taiseer999/taiseer999.github.io/main/repo/zips/'
PROP = 'abwizard.core_update'
SETTING = 'general.addonupdates'

CHECK_S = 25            # no network by then: start-up goes on
MAX_FAILS = 2           # a version that failed this often is left alone ...
RETRY_AFTER = 86400     # ... for a day (no 26 MB download on every start)
MIN_FREE = 200 * 1024 * 1024

ADDONS = xbmcvfs.translatePath('special://home/addons/')
SYSTEM = xbmcvfs.translatePath('special://xbmc/addons/')
STAGE = os.path.join(ADDONS, 'temp', 'abw_core')
DATA = xbmcvfs.translatePath('special://profile/addon_data/%s/' % WIZARD)
HOLD_FILE = os.path.join(DATA, 'core_update.hold')
FAIL_FILE = os.path.join(DATA, 'core_update.json')


class Stop(Exception):
    pass


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AB Wizard CoreUpdate] %s' % msg, level)


def _key(v):
    return tuple(int(x) for x in re.findall(r'\d+', (v or '').split('~')[0])), '~' not in (v or '')


def _parse(text):
    """(id, version, [(import id, min version)]) of an addon.xml."""
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    head = re.search(r'<addon\b[^>]*>', text)
    if not head:
        raise Stop('not an addon.xml')

    def attr(tag, name):
        m = re.search(r'\b%s\s*=\s*"([^"]*)"' % name, tag)
        return m.group(1) if m else ''
    imports = [(attr(t, 'addon'), attr(t, 'version')) for t in re.findall(r'<import\b[^>]*>', text)
               if attr(t, 'optional') != 'true']
    return attr(head.group(0), 'id'), attr(head.group(0), 'version'), imports


def installed(aid):
    """Highest version on disk ('' = none)."""
    best = ''
    for root in (ADDONS, SYSTEM):
        try:
            with open(os.path.join(root, aid, 'addon.xml'), 'r', encoding='utf-8', errors='replace') as f:
                v = _parse(f.read())[1]
            if not best or _key(v) > _key(best):
                best = v
        except (OSError, Stop):
            pass
    return best


def _get(url, timeout=8):
    req = urllib.request.Request(url, headers={'User-Agent': 'ABUKARIM-Wizard'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def _remote(aid):
    got, ver, imports = _parse(_get('%s%s/addon.xml' % (BASE, aid)))
    if got != aid or not ver:
        raise Stop('%s: unexpected addon.xml in the repository' % aid)
    return ver, imports


def _rpc(method, params):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    except Exception:
        return {}


# -- Kodi's own auto-update must not touch the same folders meanwhile -------
def _restore_updates():
    """Also at the next start, when Kodi was stopped in the middle."""
    try:
        with open(HOLD_FILE, 'r') as f:
            prev = int(f.read().strip())
    except (OSError, ValueError):
        return
    if 'error' not in _rpc('Settings.SetSettingValue', {'setting': SETTING, 'value': prev}):
        os.remove(HOLD_FILE)


def _hold_updates():
    cur = (_rpc('Settings.GetSettingValue', {'setting': SETTING}).get('result') or {}).get('value')
    if cur != 0:
        return
    os.makedirs(DATA, exist_ok=True)
    with open(HOLD_FILE, 'w') as f:
        f.write('0')
    _rpc('Settings.SetSettingValue', {'setting': SETTING, 'value': 1})


# -- failures ---------------------------------------------------------------
def _fails():
    try:
        with open(FAIL_FILE, 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _blocked(aid, ver):
    e = _fails().get(aid) or {}
    return e.get('version') == ver and e.get('count', 0) >= MAX_FAILS \
        and 0 <= time.time() - e.get('time', 0) < RETRY_AFTER


def _note(aid, ver, ok):
    d = _fails()
    if ok:
        if d.pop(aid, None) is None:
            return
    else:
        e = d.get(aid) or {}
        n = e.get('count', 0) + 1 if e.get('version') == ver else 1
        d[aid] = {'version': ver, 'count': n, 'time': int(time.time())}
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(FAIL_FILE, 'w', encoding='utf-8') as f:
            json.dump(d, f)
    except OSError:
        pass


# -- install ----------------------------------------------------------------
def _plan(aid, ver, imports, plan, seen):
    """Dependencies first. Raises Stop when one cannot be satisfied."""
    seen.add(aid)
    for dep, need in imports:
        if dep in seen or dep in CORE:
            continue
        have = installed(dep)
        if have and _key(have) >= _key(need):
            continue
        if dep.startswith(('xbmc.', 'kodi.')):
            raise Stop('%s %s needs %s %s, this Kodi has %s' % (aid, ver, dep, need, have or 'none'))
        try:
            dver, dimports = _remote(dep)
        except Exception as e:
            raise Stop('%s needs %s %s: %s' % (aid, dep, need, e))
        if _key(dver) < _key(need):
            raise Stop('%s needs %s %s, the repository has %s' % (aid, dep, need, dver))
        _plan(dep, dver, dimports, plan, seen)
    plan.append((aid, ver))


def _fetch(aid, ver, monitor, progress):
    """Download and unpack into the staging folder; returns the new folder."""
    os.makedirs(STAGE, exist_ok=True)
    zpath = os.path.join(STAGE, '%s.zip' % aid)
    req = urllib.request.Request('%s%s/%s-%s.zip' % (BASE, aid, aid, ver),
                                 headers={'User-Agent': 'ABUKARIM-Wizard'})
    with urllib.request.urlopen(req, timeout=20) as r, open(zpath, 'wb') as f:
        total, done = int(r.headers.get('Content-Length') or 0), 0
        while True:
            chunk = r.read(262144)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            progress(done * 90 // total if total else 0)
            if monitor.abortRequested():
                raise Stop('Kodi is stopping')
    if total and done != total:
        raise Stop('download cut short (%d of %d)' % (done, total))
    out = os.path.join(STAGE, 'new')
    shutil.rmtree(out, ignore_errors=True)
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if not n.replace('\\', '/').startswith(aid + '/') or '..' in n.replace('\\', '/').split('/'):
                raise Stop('unexpected file in the zip: %s' % n)
        z.extractall(out)               # checks every CRC
    new = os.path.join(out, aid)
    with open(os.path.join(new, 'addon.xml'), 'r', encoding='utf-8', errors='replace') as f:
        got = _parse(f.read())
    if got[:2] != (aid, ver):
        raise Stop('the zip holds %s %s' % got[:2])
    return new


def _swap(aid, new):
    dest = os.path.join(ADDONS, aid)
    if os.path.islink(dest):
        raise Stop('%s is a link (development copy)' % dest)
    old = os.path.join(STAGE, aid + '.old')
    shutil.rmtree(old, ignore_errors=True)
    had = os.path.isdir(dest)
    if had:
        os.rename(dest, old)
    try:
        os.rename(new, dest)
    except OSError:
        if had:
            os.rename(old, dest)
        raise


def _enable(aid, monitor):
    for _ in range(40):
        if 'result' in _rpc('Addons.SetAddonEnabled', {'addonid': aid, 'enabled': True}):
            return True
        if monitor.waitForAbort(0.5):
            break
    return False


def _update(aid, ver, imports, monitor):
    plan = []
    _plan(aid, ver, imports, plan, set())
    if shutil.disk_usage(ADDONS).free < MIN_FREE:
        raise Stop('less than %d MB free' % (MIN_FREE >> 20))
    text = xbmcaddon.Addon(WIZARD).getLocalizedString
    bg = xbmcgui.DialogProgressBG()
    bg.create('AB Wizard', text(30720))
    fresh = []
    try:
        for a, v in plan:
            label = text(30721) % (a, v)
            bg.update(0, message=label)
            new = _fetch(a, v, monitor, lambda p: bg.update(p, message=label))
            if not installed(a):
                fresh.append(a)
            _swap(a, new)
            _log('%s %s installed' % (a, v))
    finally:
        bg.close()
    xbmc.executebuiltin('UpdateLocalAddons')
    for a in fresh:
        if not _enable(a, monitor):
            _log('%s could not be enabled' % a, xbmc.LOGWARNING)


def _check(monitor):
    """[(id, version, imports)] newer in the repository. Waits a little for the
    network / clock of a box that has just booted."""
    deadline = time.time() + CHECK_S
    while True:
        try:
            out = []
            for aid in CORE:
                ver, imports = _remote(aid)
                have = installed(aid)
                if _key(ver) > _key(have):
                    out.append((aid, ver, imports))
                _log('%s: installed %s, repository %s' % (aid, have or 'none', ver))
            return out
        except Stop as e:
            _log(str(e), xbmc.LOGWARNING)
            return []
        except Exception as e:
            if time.time() + 3 >= deadline or monitor.waitForAbort(3):
                _log('repository not reached (%s) - going on with the installed versions' % e,
                     xbmc.LOGWARNING)
                return []


def run():
    """Never raises. True when something was updated."""
    home = xbmcgui.Window(10000)
    monitor = xbmc.Monitor()
    done = False
    if home.getProperty(PROP):          # once per Kodi session
        return False
    try:
        home.setProperty(PROP, 'check')
        _restore_updates()
        todo = []
        for aid, ver, imports in _check(monitor):
            if _blocked(aid, ver):
                _log('%s %s failed %d times - next try in a day' % (aid, ver, MAX_FAILS), xbmc.LOGWARNING)
            else:
                todo.append((aid, ver, imports))
        if todo and not xbmc.getCondVisibility('Player.HasMedia'):
            home.setProperty(PROP, 'run')
            _hold_updates()
            for aid, ver, imports in todo:
                if monitor.abortRequested():
                    break
                try:
                    _update(aid, ver, imports, monitor)
                    _note(aid, ver, True)
                    done = True
                except Exception as e:
                    _log('%s %s not installed: %s' % (aid, ver, e), xbmc.LOGERROR)
                    if not monitor.abortRequested():
                        _note(aid, ver, False)
    except Exception as e:
        _log('failed (start-up goes on): %s' % e, xbmc.LOGERROR)
    finally:
        try:
            _restore_updates()
        except Exception:
            pass
        shutil.rmtree(STAGE, ignore_errors=True)
        importlib.invalidate_caches()       # the wizard's own folder may be a new one
        home.setProperty(PROP, 'done')
    return done
