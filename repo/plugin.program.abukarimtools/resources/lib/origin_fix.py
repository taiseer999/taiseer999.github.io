# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
Origin Fix – repairs the 'origin' column in Kodi's Addons database.

Add-ons installed by staged extraction (skin portal / wizard builds) or from a
zip file are registered with an EMPTY origin. Kodi 19+ only auto-updates an
add-on from the repository recorded as its origin, so an empty origin means
the add-on never receives updates and never shows as repo-installed.

This tool looks each such add-on up in the cached repository listings inside
the same database (repo / addonlinkrepo / addons tables) and, when a repo is
found that carries it, writes that repo's id into installed.origin.

Safety rules:
  * only add-ons physically present under special://home/addons are touched
    (system/binary add-ons that live in the read-only OS image are skipped,
    so CoreELEC binaries can never be pointed at repository.xbmc.org)
  * only rows whose origin is currently empty are modified
  * nothing is ever deleted; the change is a single UPDATE per add-on

Note: Kodi keeps origins in memory, so a restart is needed before the new
origins take effect for update checks. The interactive runner offers one.
"""

import os
import re
import sys
import sqlite3

import xbmc
import xbmcgui
import xbmcvfs

TITLE = 'ABUKARIM – Origin Fix'

ADDONS_PATH   = xbmcvfs.translatePath('special://home/addons/')
DATABASE_PATH = xbmcvfs.translatePath('special://database/')

# When several repos carry the same add-on id, prefer these (compared
# case-insensitively, first match wins), otherwise fall back to the
# alphabetically-first candidate so the result is deterministic.
PREFERRED_REPOS_22 = [
    'repository.taiseerKODI22',   # Piers / Kodi 22 repo
    'repository.taiseerCE',       # CoreELEC NG repo
    'repository.taiseer',         # Kodi 21 repo
]
PREFERRED_REPOS_21 = [
    'repository.taiseer',         # Kodi 21 repo
    'repository.taiseerCE',       # CoreELEC NG repo
    'repository.taiseerKODI22',   # Piers / Kodi 22 repo - last below Kodi 22
]


def _kodi_major():
    try:
        return int(re.match(r'\d+', xbmc.getInfoLabel('System.BuildVersion')).group(0))
    except Exception:
        return 22


PREFERRED_REPOS = PREFERRED_REPOS_22 if _kodi_major() >= 22 else PREFERRED_REPOS_21

# Never rewrite the origin of these ids even if a repo carries them.
SKIP_IDS = set()

# 3.4.18: add-ons that must update from ONE repository on every platform,
# whatever they were installed from. Arctic Fuse 3 now ships only from the
# Piers repo (all three skins.json point to it), so every existing install -
# Kodi 21.3, CoreELEC 21.3 "NG" and Piers - is linked to
# repository.taiseerKODI22, overriding an origin that points elsewhere. The
# repository add-on itself is installed first when it is missing.
# 4.8.8: Arctic Fuse 3 now ships in two builds - the Piers / Kodi 22 build in
# repository.taiseerKODI22 and the build for older Kodi in repository.taiseer.
# Below Kodi 22 every install (whatever it came from) is linked to
# repository.taiseer; Kodi 22 and later keep repository.taiseerKODI22.
AF3_REPO = ('repository.taiseerKODI22' if _kodi_major() >= 22
            else 'repository.taiseer')

PINNED_ORIGINS = {
    'skin.arctic.fuse.3': AF3_REPO,
    # 4.8.17: AF3's classic OSD flag badges ship next to AF3 in the same repo
    'resource.images.af3.classicflags': AF3_REPO,
    'resource.images.af3.frbadges': AF3_REPO,
    # 5.2.86: Hades PPI (CoreELEC 22) lives in the Piers repository only
    'script.hades.ppi.ce': 'repository.taiseerKODI22',
    # 3.4.20: AF3's own dependencies update from their author's repository
    # (jurialmunkey), not from the taiseer repos.
    'script.texturemaker':            'repository.jurialmunkey',
    'resource.images.arctic.splash':  'repository.jurialmunkey',
    'script.skinvariables':           'repository.jurialmunkey',
    'plugin.video.themoviedb.helper': 'repository.jurialmunkey',
    # 4.8.46: NewPipe updates from its author's repository (Twilight0), the
    # way it was installed by hand on 2026-11-13 (kodi.log 09:28:58:
    # repository.twilight0 2.0.2, then plugin.video.newpipe 1.2.0 from it).
    'plugin.video.newpipe':           'repository.twilight0',
    # 4.12.63: YouTube is a hard import of AB Tools and updates from repository.taiseer
    'plugin.video.youtube':           'repository.taiseer',
}
# 5.2.87: Spatial Vision on Kodi 22: the build with the engine for CoreELEC 22,
# or its author's repository would put one without it in its place
if _kodi_major() >= 22:
    PINNED_ORIGINS['service.spatialvision'] = 'repository.taiseerKODI22'
# Pins whose repository wins even when it carries an OLDER version than the
# one installed (the 4.7.5 "don't freeze a newer add-on" guard is skipped):
# a Kodi 21 box that took AF3 from the Piers repo must still move to
# repository.taiseer. Kodi never downgrades, so it simply waits there until
# repository.taiseer ships a higher AF3 version.
# 4.8.46: NewPipe too - linked to repository.twilight0 even where a higher
# build from another repo is installed; Kodi never downgrades, so such a box
# stays on it until Twilight0 publishes a higher version.
FORCED_PINS = {'skin.arctic.fuse.3', 'plugin.video.newpipe'}

_PINNED_REPO_BASE = {
    'repository.taiseerKODI22': ('https://raw.githubusercontent.com/taiseer999/'
                                 'taiseer999Piers.github.io/main/repo/zips/'),
    'repository.taiseer':       ('https://raw.githubusercontent.com/taiseer999/'
                                 'taiseer999.github.io/main/repo/zips/'),
    'repository.jurialmunkey':  ('https://raw.githubusercontent.com/jurialmunkey/'
                                 'repository.jurialmunkey/master/repo/zips/'),
    # datadir of repository.twilight0 2.0.2 (its own addon.xml)
    'repository.twilight0':     ('https://raw.githubusercontent.com/Twilight0/'
                                 'repository.twilight0/master/repo_dir/'),
}
_REPO_INSTALL_TRIED = set()     # one network attempt per repo per session


def _log(msg):
    xbmc.log('[AbukarimTools OriginFix] %s' % msg, xbmc.LOGINFO)


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def _find_addons_db():
    """Return the path of the newest non-empty AddonsNN.db, or None.

    4.5.6: a 0-byte file is skipped - it is either Kodi in the middle of
    creating the database or a stub some earlier open left behind; neither
    may be touched."""
    best_ver, best_path = -1, None
    try:
        for name in os.listdir(DATABASE_PATH):
            m = re.fullmatch(r'Addons(\d+)\.db', name)
            if not m or int(m.group(1)) <= best_ver:
                continue
            path = os.path.join(DATABASE_PATH, name)
            try:
                if os.path.getsize(path) == 0:
                    continue
            except OSError:
                continue
            best_ver = int(m.group(1))
            best_path = path
    except OSError as e:
        _log('cannot list Database dir: %s' % e)
    return best_path


class DatabaseNotReady(sqlite3.OperationalError):
    """The Addons DB is missing or Kodi has not finished initialising it."""


def _db_uri(db_path, mode):
    # pathlib percent-encodes spaces etc. ("Application Support" on macOS)
    import pathlib
    return '%s?mode=%s' % (pathlib.Path(db_path).resolve().as_uri(), mode)


def db_ready(db_path):
    """True only when db_path is a database Kodi has fully initialised:
    the file exists, is non-empty and its `version` table carries a row with
    idVersion > 0. Opened READ-ONLY - can never create or modify the file."""
    try:
        if not db_path or not os.path.isfile(db_path) or os.path.getsize(db_path) == 0:
            return False
    except OSError:
        return False
    conn = None
    try:
        conn = sqlite3.connect(_db_uri(db_path, 'ro'), uri=True, timeout=5.0)
        row = conn.execute('SELECT idVersion FROM version').fetchone()
        return bool(row and row[0] and int(row[0]) > 0)
    except (sqlite3.Error, ValueError, TypeError):
        return False
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass


def _connect(db_path):
    """Open an EXISTING, Kodi-initialised Addons database read/write.

    4.5.6: never creates the file. sqlite3.connect(path) silently creates a
    missing database; if that happened while Kodi was rebuilding Addons33.db
    (or right after the rebuild tool deleted it) the result was a schema-less
    file Kodi then rejected forever with "Can't update database Addons33 from
    version 0 - it's too old" and hung in FindAddons on every boot. mode=rw
    fails instead of creating, and db_ready() refuses a file whose version
    row Kodi has not written yet. Raises DatabaseNotReady (a sqlite3 error, so
    every existing caller's except-block already handles it).
    """
    if not db_ready(db_path):
        raise DatabaseNotReady('Addons database not initialised by Kodi yet: %s'
                               % db_path)
    conn = sqlite3.connect(_db_uri(db_path, 'rw'), uri=True, timeout=5.0)
    conn.execute('PRAGMA busy_timeout=5000')
    return conn


def wait_db_ready(monitor=None, timeout=60, step=2):
    """Block until Kodi has initialised the Addons database (or timeout).
    Returns the db path, or None. Used by the boot-time linking so it never
    runs in parallel with Kodi's own database creation / FindAddons scan."""
    waited = 0
    while True:
        db = _find_addons_db()
        if db and db_ready(db):
            return db
        if waited >= timeout:
            return None
        if monitor is not None:
            if monitor.waitForAbort(step):
                return None
        else:
            xbmc.sleep(step * 1000)
        waited += step


def _tables(cur):
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in cur.fetchall()}


def _vkey(v):
    """Sortable key for Kodi version strings (5.10.18, 100.0.30i, 2.0.2.2.1)."""
    out = []
    for tok in re.findall(r'\d+|[A-Za-z]+', str(v or '')):
        out.append((0, int(tok)) if tok.isdigit() else (1, tok.lower()))
    return tuple(out)


def _installed_version(addon_id):
    """Version attribute of the local addon.xml, or ''."""
    try:
        with open(os.path.join(ADDONS_PATH, addon_id, 'addon.xml'),
                  'r', encoding='utf-8', errors='replace') as f:
            head = f.read(4096)
        m = re.search(r'<addon\b[^>]*?\bversion="([^"]+)"', head, re.S)
        return m.group(1) if m else ''
    except Exception:
        return ''


_HAS_VERSION_COL = {}


def _repo_candidates(cur, addon_id):
    """[(repo_id, cached_version), ...] for every repository whose cached
    listing carries addon_id. cached_version is '' when unknown."""
    key = id(cur.connection)
    if key not in _HAS_VERSION_COL:
        try:
            cur.execute('PRAGMA table_info(addons)')
            _HAS_VERSION_COL[key] = any(r[1] == 'version' for r in cur.fetchall())
        except Exception:
            _HAS_VERSION_COL[key] = False
    col = 'a.version' if _HAS_VERSION_COL[key] else "''"
    cur.execute(
        'SELECT r.addonID, %s '
        'FROM repo r '
        'JOIN addonlinkrepo l ON l.idRepo = r.id '
        'JOIN addons a       ON a.id     = l.idAddon '
        'WHERE a.addonID = ?' % col, (addon_id,))
    best = {}
    for rid, ver in cur.fetchall():
        if not rid:
            continue
        if rid not in best or _vkey(ver) > _vkey(best[rid]):
            best[rid] = ver or ''
    return sorted(best.items())


def _pick_repo(candidates, installed_version=''):
    """Choose the origin among [(repo, cached_version)].

    3.1.11: (1) repositories that carry AT LEAST the installed version win -
    linking AF3 5.10.18 to a repo that only has 5.5.25 means it never updates;
    (2) PREFERRED_REPOS is now really case-insensitive (the old code lowercased
    the candidates but not the preferences, so repository.taiseerKODI22 /
    repository.taiseerCE could never match and repository.taiseer always won).
    """
    if not candidates:
        return None
    pool = candidates
    if installed_version:
        ok = [c for c in candidates
              if c[1] and _vkey(c[1]) >= _vkey(installed_version)]
        if ok:
            pool = ok
    lower = {c[0].lower(): c[0] for c in pool}
    for pref in PREFERRED_REPOS:
        if pref.lower() in lower:
            return lower[pref.lower()]
    # otherwise the repo with the newest cached version, then alphabetical
    return sorted(pool, key=lambda c: (_vkey(c[1]), c[0]), reverse=True)[0][0] \
        if any(c[1] for c in pool) else sorted(c[0] for c in pool)[0]


def _covers(candidates, repo_id, installed_version):
    """True when repo_id carries at least installed_version."""
    for rid, ver in candidates:
        if rid.lower() == (repo_id or '').lower():
            return (not installed_version or not ver
                    or _vkey(ver) >= _vkey(installed_version))
    return False


def _locally_installed(addon_id):
    """True when the add-on physically lives in the writable addons dir."""
    return os.path.isdir(os.path.join(ADDONS_PATH, addon_id))


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------

# Kodi's built-in origin id for add-ons bundled with Kodi (ORIGIN_SYSTEM).
ORIGIN_SYSTEM = 'b6a50484-93a0-4afb-a01c-8d17e059feda'


def _local_dir_for(addon_id):
    """Name of the add-on's folder in the addons dir (case-insensitive match,
    repo zips have shipped as repository.taiseerKodi22 too), or None."""
    if os.path.isfile(os.path.join(ADDONS_PATH, addon_id, 'addon.xml')):
        return addon_id
    try:
        low = addon_id.lower()
        for name in os.listdir(ADDONS_PATH):
            if name.lower() == low and os.path.isfile(
                    os.path.join(ADDONS_PATH, name, 'addon.xml')):
                return name
    except OSError:
        pass
    return None


def ensure_repo_installed(repo_id):
    """Install a pinned repository add-on from its own repo when it is missing.

    Returns True when the repository is present afterwards. One network try
    per session; every failure is logged and returns False (the pinned origin
    is then left alone so the add-on keeps updating from where it does now).
    """
    if _local_dir_for(repo_id):
        return True
    base = _PINNED_REPO_BASE.get(repo_id)
    if not base or repo_id in _REPO_INSTALL_TRIED:
        return False
    _REPO_INSTALL_TRIED.add(repo_id)
    try:
        from resources.lib import skin_installer as si
        ver = si._companion_version(base, repo_id)
        if not ver:
            _log('pinned repo %s: version lookup failed' % repo_id)
            return False
        url = '%s%s/%s-%s.zip' % (base, repo_id, repo_id, ver)
        _log('installing pinned repository %s <- %s' % (repo_id, url))
        tmp = si._download_zip_silent(url)
        if not tmp or not si._extract_zip_silent(tmp):
            _log('pinned repo %s: download/extract failed' % repo_id)
            return False
        xbmc.executebuiltin('UpdateLocalAddons')
        xbmc.sleep(1500)
        si._enable_addon(repo_id)
        # one-time: fetch the new repository's listing so the update to its
        # Arctic Fuse 3 is found without waiting for Kodi's own schedule
        xbmc.executebuiltin('UpdateAddonRepos')
        ok = bool(_local_dir_for(repo_id))
        _log('pinned repository %s installed=%s' % (repo_id, ok))
        return ok
    except Exception as e:  # noqa: BLE001 - must never break linking
        _log('pinned repo %s install crashed: %s' % (repo_id, e))
        return False


def _apply_pinned_ready(cur, result, ready):
    """Point every ready PINNED_ORIGINS add-on at its repository, whatever
    origin it has now (empty, another taiseer repo, ...)."""
    for addon_id, repo_id in sorted(PINNED_ORIGINS.items()):
        if addon_id not in ready or not _locally_installed(addon_id):
            continue
        cur.execute('SELECT origin FROM installed WHERE addonID = ?', (addon_id,))
        row = cur.fetchone()
        if row is None:
            continue                      # not registered yet - next pass
        old = row[0] or ''
        target = repo_id
        # 4.7.5: a pin must not freeze an add-on newer than the pinned repo has.
        # TMDb Helper 7.0.23 (multiservice fork) was pinned to jurialmunkey,
        # whose newest is 6.20.3, so it could never update again (kodi.log
        # 2026-11-02 18:59:09). Only a KNOWN older cached version counts: an
        # empty cache or unknown version still pins as before.
        inst = _installed_version(addon_id)
        if inst and addon_id not in FORCED_PINS:
            cands = _repo_candidates(cur, addon_id)
            pinned_ver = next((v for r, v in cands if r.lower() == repo_id.lower()), '')
            if pinned_ver and _vkey(pinned_ver) < _vkey(inst):
                others = [c for c in cands if c[0].lower() != repo_id.lower()]
                alt = _pick_repo(others, inst) if others else None
                if not (alt and _covers(others, alt, inst)):
                    _log('origin pin skipped: %s %s is newer than %s %s - origin %s kept'
                         % (addon_id, inst, repo_id, pinned_ver, old or '(empty)'))
                    continue
                target = alt
        if old.lower() == target.lower():
            continue
        cur.execute('UPDATE installed SET origin = ? WHERE addonID = ?',
                    (target, addon_id))
        if cur.rowcount:
            result['fixed'][addon_id] = target
            if old:
                result.setdefault('corrected', []).append(addon_id)
            _log('origin pinned: %s %s -> %s' % (addon_id, old or '(empty)', target))


def _ensure_pinned_repos():
    """Install the repositories of the pinned add-ons that are on this box.
    Returns the set of pinned add-on ids whose repository is present."""
    ready = set()
    for addon_id, repo_id in PINNED_ORIGINS.items():
        if _locally_installed(addon_id) and ensure_repo_installed(repo_id):
            ready.add(addon_id)
    return ready


def fix_addons(addon_ids=None):
    """Repair empty origins.

    addon_ids: iterable of ids to fix, or None to scan every installed row
    with an empty origin.

    Returns a dict:
        {'fixed': {addonID: repoID, ...},
         'unmatched': [addonID, ...],   # empty origin but not in any repo
         'error': str or None}
    """
    result = {'fixed': {}, 'unmatched': [], 'error': None}

    pinned_ready = set()
    try:
        wanted = set(PINNED_ORIGINS) if addon_ids is None \
            else set(PINNED_ORIGINS) & set(addon_ids)
        if wanted:
            pinned_ready = _ensure_pinned_repos() & wanted
    except Exception as e:  # noqa: BLE001
        _log('pinned repo check crashed: %s' % e)

    db_path = _find_addons_db()
    if not db_path:
        result['error'] = 'No Addons database found.'
        _log(result['error'])
        return result
    _log('using database: %s' % db_path)

    conn = None
    try:
        conn = _connect(db_path)
        cur = conn.cursor()

        need = {'installed', 'repo', 'addonlinkrepo', 'addons'}
        missing = need - _tables(cur)
        if missing:
            result['error'] = ('Database schema unexpected '
                               '(missing: %s)' % ', '.join(sorted(missing)))
            _log(result['error'])
            return result

        # 3.4.18: pinned add-ons (Arctic Fuse 3 -> repository.taiseerKODI22 on
        # Kodi 22+, repository.taiseer below - 4.8.8) first, overriding any other origin; the generic passes skip them.
        if pinned_ready:
            _apply_pinned_ready(cur, result, pinned_ready)

        if addon_ids is None:
            cur.execute("SELECT addonID FROM installed "
                        "WHERE origin IS NULL OR origin = ''")
            targets = [row[0] for row in cur.fetchall()]
        else:
            targets = list(addon_ids)

        updates = []
        for addon_id in targets:
            if not addon_id or addon_id in SKIP_IDS or addon_id in PINNED_ORIGINS:
                continue
            if not _locally_installed(addon_id):
                continue  # bundled/system add-on – never touch

            cur.execute('SELECT origin FROM installed WHERE addonID = ?',
                        (addon_id,))
            row = cur.fetchone()
            if row is None or (row[0] or '') != '':
                continue  # not registered yet, or already has an origin

            inst = _installed_version(addon_id)
            cands = _repo_candidates(cur, addon_id)
            repo_id = _pick_repo(cands, inst)
            if repo_id:
                updates.append((repo_id, addon_id))
                if not _covers(cands, repo_id, inst):
                    result.setdefault('stale', []).append(addon_id)
            else:
                result['unmatched'].append(addon_id)

        for repo_id, addon_id in updates:
            cur.execute('UPDATE installed SET origin = ? '
                        "WHERE addonID = ? AND (origin IS NULL OR origin = '')",
                        (repo_id, addon_id))
            if cur.rowcount:
                result['fixed'][addon_id] = repo_id
                _log('origin set: %s -> %s' % (addon_id, repo_id))

        # Correction pass (3.1.11): an origin that points at a repository
        # which does NOT carry the installed version (e.g. AF3 5.10.18 linked
        # to repository.taiseer, which only has 5.5.25, by the old
        # preference bug) is moved to a repository that does. Origins Kodi set
        # itself always carry the installed version, so they are left alone.
        if addon_ids is None:
            cur.execute("SELECT addonID, origin FROM installed "
                        "WHERE origin IS NOT NULL AND origin != ''")
            for addon_id, origin in cur.fetchall():
                if (not addon_id or addon_id in SKIP_IDS
                        or addon_id in result['fixed'] or addon_id in PINNED_ORIGINS):
                    continue
                # 3.2.0: Kodi's ORIGIN_SYSTEM marks add-ons that ship with Kodi
                # itself. Kodi puts it back on every scan, so "correcting" it
                # rewrote the same 9 rows every 15 s (log 2026-10-03 09:04-09:07).
                if (origin or '').lower() == ORIGIN_SYSTEM:
                    continue
                if not _locally_installed(addon_id):
                    continue
                inst = _installed_version(addon_id)
                if not inst:
                    continue
                cands = _repo_candidates(cur, addon_id)
                if not cands or _covers(cands, origin, inst):
                    continue
                better = _pick_repo(cands, inst)
                if not (better and _covers(cands, better, inst)):
                    # nothing cached carries the installed version yet ->
                    # the caller refreshes the repositories and retries
                    result.setdefault('stale', []).append(addon_id)
                    continue
                if better.lower() != origin.lower():
                    cur.execute('UPDATE installed SET origin = ? WHERE addonID = ?',
                                (better, addon_id))
                    result['fixed'][addon_id] = better
                    result.setdefault('corrected', []).append(addon_id)
                    _log('origin corrected: %s %s -> %s (installed %s)'
                         % (addon_id, origin, better, inst))
        conn.commit()

    except sqlite3.DatabaseError as e:
        result['error'] = 'Database error: %s' % e
        _log(result['error'])
        try:
            if conn:
                conn.rollback()
        except sqlite3.Error:
            pass
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass

    return result


def snapshot_origins():
    """{addonID: origin} for every locally installed add-on that HAS an origin.

    Taken by the Addons33 rebuild (phase 1) from the old, still-working
    database so the links can be written back verbatim afterwards - a fresh
    Addons33.db has no repository listings cached, so fix_addons() alone
    cannot match anything right after a rebuild.
    """
    out = {}
    db_path = _find_addons_db()
    if not db_path:
        return out
    conn = None
    try:
        conn = _connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT addonID, origin FROM installed "
                    "WHERE origin IS NOT NULL AND origin != ''")
        for aid, origin in cur.fetchall():
            if aid and origin and _locally_installed(aid):
                out[aid] = origin
    except sqlite3.DatabaseError as e:
        _log('snapshot_origins db error: %s' % e)
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass
    _log('snapshot_origins: %d origin(s) saved' % len(out))
    return out


def restore_origins(mapping):
    """Write a snapshot_origins() mapping back, in ONE transaction.

    Only fills rows whose origin is currently empty and whose add-on is local
    (never overrides what Kodi set itself). Returns {'fixed': {id: origin},
    'pending': [ids not registered yet], 'error': str|None}.
    """
    result = {'fixed': {}, 'pending': [], 'error': None}
    if not mapping:
        return result
    db_path = _find_addons_db()
    if not db_path:
        result['error'] = 'No Addons database found.'
        return result
    conn = None
    try:
        conn = _connect(db_path)
        cur = conn.cursor()
        for aid, origin in sorted(mapping.items()):
            if not aid or not origin or aid in SKIP_IDS:
                continue
            if aid in PINNED_ORIGINS:
                origin = PINNED_ORIGINS[aid]
            if not _locally_installed(aid):
                continue
            cur.execute('SELECT origin FROM installed WHERE addonID = ?', (aid,))
            row = cur.fetchone()
            if row is None:
                result['pending'].append(aid)
                continue
            if (row[0] or '') != '':
                continue
            cur.execute("UPDATE installed SET origin = ? "
                        "WHERE addonID = ? AND (origin IS NULL OR origin = '')",
                        (origin, aid))
            if cur.rowcount:
                result['fixed'][aid] = origin
        conn.commit()
    except sqlite3.DatabaseError as e:
        result['error'] = 'Database error: %s' % e
        try:
            if conn:
                conn.rollback()
        except sqlite3.Error:
            pass
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass
    _log('restore_origins: %d restored, %d not registered yet%s'
         % (len(result['fixed']), len(result['pending']),
            (', error: %s' % result['error']) if result['error'] else ''))
    return result


def repo_cache_empty():
    """True when no repository listing is cached yet (fresh Addons33.db)."""
    db_path = _find_addons_db()
    if not db_path:
        return True
    conn = None
    try:
        conn = _connect(db_path)
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM addonlinkrepo')
        return (cur.fetchone() or [0])[0] == 0
    except sqlite3.DatabaseError:
        return True
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass


def relink_with_repo_refresh(monitor=None, origins=None, budget=180, step=15):
    """Link empty origins, refreshing the repositories first when needed.

    1. restore a phase-1 snapshot (origins) verbatim, if given;
    2. fix_addons() from the cached repo listings (incl. the correction pass);
    3. if add-ons are still unmatched, or only matched a repo with an OLDER
       version than installed ("stale" - an out-of-date cached listing), run
       UpdateAddonRepos and retry every `step` s for up to `budget` s while
       Kodi refreshes the listings.
    Returns {'fixed': {...}, 'unmatched': [...], 'stale': [...]} (cumulative).
    """
    fixed = {}
    if origins:
        fixed.update(restore_origins(origins)['fixed'])
    res = fix_addons(None)
    fixed.update(res.get('fixed') or {})
    unmatched = list(res.get('unmatched') or [])
    stale = list(res.get('stale') or [])
    if not unmatched and not stale:
        return {'fixed': fixed, 'unmatched': [], 'stale': []}

    _log('%d unmatched, %d only in an out-of-date listing - refreshing '
         'repositories and retrying.' % (len(unmatched), len(stale)))
    xbmc.executebuiltin('UpdateAddonRepos')
    waited = 0
    while (unmatched or stale) and waited < budget:
        if monitor is not None:
            if monitor.waitForAbort(step):
                break
        else:
            xbmc.sleep(step * 1000)
        waited += step
        if origins:
            fixed.update(restore_origins(origins)['fixed'])
        res = fix_addons(None)
        fixed.update(res.get('fixed') or {})
        unmatched = [a for a in (res.get('unmatched') or []) if a not in fixed]
        stale = list(res.get('stale') or [])
    _log('relink done: %d linked, %d still without a repository, %d only in '
         'an older listing.' % (len(fixed), len(unmatched), len(stale)))
    return {'fixed': fixed, 'unmatched': unmatched, 'stale': stale}


def fix_addons_silent(addon_ids):
    """Targeted, exception-proof variant for use right after an install.
    A best-effort helper: failures are logged, never raised."""
    try:
        res = fix_addons(addon_ids)
        if res['error']:
            _log('silent fix skipped: %s' % res['error'])
        return res
    except Exception as e:  # noqa: BLE001 – must never break an install
        _log('silent fix crashed: %s' % e)
        return {'fixed': {}, 'unmatched': list(addon_ids), 'error': str(e)}


def set_origin(addon_id, repo_id):
    """Deterministically write installed.origin for a single add-on.

    Unlike fix_addons(), this does NOT require the repository's listing to be
    cached in addonlinkrepo/addons — the caller already knows which repo the
    add-on came from (e.g. the skin portal knows the user picked Kodi/CE/Piers),
    so we write that repo id straight into the origin column. This is the
    robust path for portal/zip installs where the repo listing may never have
    been fetched, which otherwise leaves origin empty and blocks all updates.

    Only touches a row whose origin is currently empty and whose add-on is
    physically present in the writable addons dir. Returns True on write.
    """
    if not addon_id or not repo_id:
        return False
    if not _locally_installed(addon_id):
        _log('set_origin skipped (not local): %s' % addon_id)
        return False
    pinned = PINNED_ORIGINS.get(addon_id)
    if pinned:
        # 3.4.18: AF3 is linked to its pinned repo whatever skins.json it was
        # installed from (4.8.8: Piers repo on Kodi 22+, repository.taiseer
        # below), overriding any origin.
        if not ensure_repo_installed(pinned):
            _log('set_origin: pinned repo %s missing, using %s' % (pinned, repo_id))
            pinned = None
        else:
            repo_id = pinned

    db_path = _find_addons_db()
    if not db_path:
        _log('set_origin: no Addons database found')
        return False

    conn = None
    try:
        conn = _connect(db_path)
        cur = conn.cursor()
        if 'installed' not in _tables(cur):
            _log('set_origin: no installed table')
            return False
        cur.execute('SELECT origin FROM installed WHERE addonID = ?',
                    (addon_id,))
        row = cur.fetchone()
        if row is None:
            _log('set_origin: %s not yet registered' % addon_id)
            return False
        if pinned:
            if (row[0] or '').lower() == pinned.lower():
                return False
            cur.execute('UPDATE installed SET origin = ? WHERE addonID = ?',
                        (repo_id, addon_id))
            conn.commit()
            _log('set_origin (pinned): %s %s -> %s' % (addon_id, row[0] or '(empty)', repo_id))
            return bool(cur.rowcount)
        if (row[0] or '') != '':
            _log('set_origin: %s already has origin %s' % (addon_id, row[0]))
            return False
        cur.execute("UPDATE installed SET origin = ? "
                    "WHERE addonID = ? AND (origin IS NULL OR origin = '')",
                    (repo_id, addon_id))
        conn.commit()
        if cur.rowcount:
            _log('set_origin: %s -> %s' % (addon_id, repo_id))
            return True
        return False
    except sqlite3.DatabaseError as e:
        _log('set_origin db error: %s' % e)
        try:
            if conn:
                conn.rollback()
        except sqlite3.Error:
            pass
        return False
    finally:
        try:
            if conn:
                conn.close()
        except sqlite3.Error:
            pass


def set_origin_silent(addon_id, repo_id):
    """Exception-proof wrapper for set_origin — never raises."""
    try:
        return set_origin(addon_id, repo_id)
    except Exception as e:  # noqa: BLE001
        _log('set_origin crashed: %s' % e)
        return False


# ---------------------------------------------------------------------------
# Interactive runner (menu entry)
# ---------------------------------------------------------------------------

def _is_coreelec():
    if os.path.isdir('/etc/coreelec'):
        return True
    try:
        with open('/etc/os-release') as f:
            return any('coreelec' in line.lower() for line in f)
    except OSError:
        return False


def _is_macos():
    try:
        return sys.platform == 'darwin'
    except Exception:
        return False


WIZARD_ID = 'plugin.program.ABUKARIMwizard'


def force_restart(reason=''):
    """3.2.16: every ABUKARIM restart goes through ABUKARIM Wizard >
    Maintenance > Force Close (plugin mode 18 = os._exit). A clean Quit /
    RestartApp hung on Kodi 22: shutdown waits for every Python script and
    the add-on services (ours included) did not stop within its timeout, so
    Kodi sat on "Stopping the application..." forever (log 2026-10-04 12:14).
    CoreELEC's systemd brings Kodi straight back after the exit; on macOS /
    desktop Kodi closes and is reopened by hand.
    If the wizard is missing or does not act within 5 s, exit directly - the
    same thing the wizard does.
    """
    _log('Force restart%s via ABUKARIM Wizard > Maintenance > Force Close'
         % (' (%s)' % reason if reason else ''))
    _persist_gui_settings()
    if not _is_coreelec():
        _notify_quit()
    xbmc.sleep(1500)          # let the notification show
    wiz = xbmcvfs.translatePath('special://home/addons/%s/addon.xml' % WIZARD_ID)
    if os.path.isfile(wiz):
        xbmc.executebuiltin('RunPlugin(plugin://%s/?mode=18)' % WIZARD_ID)
        xbmc.sleep(5000)
        _log('wizard Force Close did not exit Kodi - exiting directly')
    os._exit(1)


# 5.2.27: a force close (os._exit) skips Kodi's save of guisettings.xml, so
# every GUI setting changed in memory since the last save was lost on the
# restart: kodi.log 2026-12-17 09:47:26 "colours Lucent Glass -> Lucent Glass
# AMOLED", Font & Size forced the restart at 09:48:00, and the box came back
# on "Lucent Glass" (lucent_keep then took that as the user's choice). These
# are the settings our tools change right before a restart.
_KEEP_ON_RESTART = ('lookandfeel.skin', 'lookandfeel.skincolors',
                    'lookandfeel.font', 'lookandfeel.skintheme',
                    'locale.language')


def _persist_gui_settings():
    """Write Kodi's current values of _KEEP_ON_RESTART (and, through the save
    trigger, every other in-memory setting) to guisettings.xml before the
    force close. Never raises."""
    try:
        import json
        values = {}
        for sid in _KEEP_ON_RESTART:
            try:
                r = json.loads(xbmc.executeJSONRPC(json.dumps({
                    'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
                    'params': {'setting': sid}})))
                v = r.get('result', {}).get('value')
            except Exception:
                v = None
            if isinstance(v, str) and v:
                values[sid] = v
        from resources.lib import settings_flush
        if settings_flush.flush(values):
            _log('GUI settings saved before the restart: %s' % values)
        else:
            _log('GUI settings may not survive the restart: %s' % values,
                 xbmc.LOGWARNING)
    except Exception as e:
        _log('GUI settings save before restart failed: %s' % e, xbmc.LOGWARNING)


def _restart_kodi():
    """Kept for callers: now always the wizard force restart."""
    force_restart()


def _notify_quit():
    """Best-effort heads-up so a bare quit isn't mistaken for a crash."""
    try:
        xbmc.executebuiltin(
            'Notification(%s, %s, 4000)'
            % (TITLE, 'Closing Kodi to finish — please reopen it.'))
    except Exception:
        pass


def recommend_restart(message=None, title='ABUKARIM TOOLS',
                      yeslabel=None, nolabel=None):
    """Recommend — but never force — a restart so pending changes take effect.

    Used after repo linking, an in-place tools update, or a portal skin
    install. The repo linking is already written to the Addons DB by the time
    this is called, so declining loses nothing: Kodi reads the new origins on
    its next normal start, and the service re-applies linking on every boot as
    a safety net (see origin_fix.fix_addons run from service.py). Shows a
    dialog and restarts ONLY if the user agrees. Returns True only if the user
    accepted and a restart was triggered.
    """
    # 4.12.101: no dialog any more - it held the service (and with it the
    # patches) until it was answered: 95 s on the Mac after an update
    # (kodi.log 2026-12-01 06:02:18 -> 06:03:53). Everything it waited for is
    # already on disk and is used at the user's next restart; the repository
    # links are applied again on every boot.
    _log('Restart not asked (takes effect at the next restart): %s'
         % (message or '').split('\n', 1)[0])
    return False


def run():
    dialog = xbmcgui.Dialog()
    if not dialog.yesno(
            TITLE,
            'Scan for add-ons installed without a repository origin\n'
            '(zip / portal installs) and link them back to their repo\n'
            'so they show as installed and receive updates again?',
            yeslabel='Scan && fix', nolabel='Cancel'):
        return

    if repo_cache_empty():
        # Fresh Addons33.db: no repository listing cached yet, so nothing
        # could match. Refresh the repos and retry while Kodi fetches them.
        pd = xbmcgui.DialogProgress()
        pd.create(TITLE, 'Refreshing repositories... / تحديث المستودعات...')
        try:
            r = relink_with_repo_refresh(None, budget=120, step=10)
        finally:
            pd.close()
        res = {'fixed': r['fixed'], 'unmatched': r['unmatched'], 'error': None}
    else:
        res = fix_addons(None)

    if res['error']:
        dialog.ok(TITLE,
                  'Could not complete the fix:\n%s\n\n'
                  'If the database is corrupt, rebuild it first '
                  '(stop Kodi, delete Addons*.db, restart).' % res['error'])
        return

    fixed, unmatched = res['fixed'], res['unmatched']

    if not fixed and not unmatched:
        dialog.ok(TITLE, 'Nothing to fix – every locally installed add-on '
                         'already has a repository origin.')
        return

    lines = []
    if fixed:
        lines.append('[B]Linked to a repository (%d):[/B]' % len(fixed))
        lines += ['%s  →  %s' % (a, r) for a, r in sorted(fixed.items())]
    if unmatched:
        lines.append('')
        lines.append('[B]No repository carries these (%d) – left as-is:[/B]'
                     % len(unmatched))
        lines += sorted(unmatched)
    dialog.textviewer(TITLE, '\n'.join(lines))

    if fixed:
        # Kodi only uses the repaired origins for update checks after a
        # restart. Recommend one (don't force it) — the origins are already on
        # disk, so they take effect on the next normal start regardless.
        recommend_restart(
            message=('Repository links were repaired.\n'
                     'A restart is recommended so updates become active.\n'
                     'تم إصلاح روابط المستودعات.\n'
                     'يُنصح بإعادة التشغيل حتى تصبح التحديثات فعّالة.'))
