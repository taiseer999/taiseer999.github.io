# -*- coding: utf-8 -*-
"""Write the wizard's TMDb account and keys to TMDb Helper and the MasterWork skin.

  wizard              TMDb Helper                       MasterWork (addon_data/skin.master.work)
  tmdb.access         tmdb_user_token                   -
  tmdb.skin           -                                 tmdb_account.json
  ai.tmdb_key         - (built-in key)                  tmdb_key.txt
  ai.omdb_key         omdb_apikey                       omdb.key
  mdblist.apikey      (tmdbh_mdblist.py)                mdblist.key
  ai.gemini_key       (ai_sync.py)                      -
  tmdb.tvdb_key       script.module.tmdbhelper.sync.tvdb: apikey
  tmdb.fanart_key     fanarttv_clientkey                -
  tmdb.rpdb_key       ratingposterdb_apikey             -
  trakt               (tmdbh_provider.py)               reads TMDb Helper's sign-in (skin 0.77.0+)

push(force=False), at start-up, only fills what is empty: a build that came without
the accounts gets them back, a key typed into the add-on itself is left alone.
push(force=True), after a change or "Sync now", writes the wizard's values.
Revoking clears a value only where it is still the wizard's.
"""
import json
import os
import time

import xbmc
import xbmcaddon
import xbmcvfs

from acctmgr.modules import control, log_utils
from acctmgr.modules.auth import tmdb_skin as hub

TVDB = 'script.module.tmdbhelper.sync.tvdb'
GEMINI = 'script.module.tmdbhelper.sync.gemini'
HELPER_KEYS = {'omdb': 'omdb_apikey', 'fanart': 'fanarttv_clientkey', 'rpdb': 'ratingposterdb_apikey'}
SKIN_FILES = {'tmdb': 'tmdb_key.txt', 'omdb': 'omdb.key', 'mdblist': 'mdblist.key'}
ACCOUNT_FILE = 'tmdb_account.json'


def _enabled(addon_id):
    return bool(xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % addon_id))


def _dir():
    return xbmcvfs.translatePath('special://profile/addon_data/%s/' % hub.SKIN)


def read_skin(name):
    try:
        with open(os.path.join(_dir(), name), encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return ''


def _write_skin(name, text):
    path = os.path.join(_dir(), name)
    if not text:
        if os.path.isfile(path):
            os.remove(path)
        return
    os.makedirs(_dir(), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(path + '.tmp', path)


def _values():
    m = hub.master()
    m['mdblist'] = (control.setting('mdblist.apikey') or '').strip()
    return m


def _targets():
    """[(add-on, label, get(), set(value), wizard value)] of everything that can be written now."""
    v, out = _values(), []

    def setting(addon_id, sid, label, value):
        out.append((addon_id, label, lambda: (xbmcaddon.Addon(addon_id).getSetting(sid) or '').strip(),
                    lambda new: xbmcaddon.Addon(addon_id).setSetting(sid, new), value))
    if hub.installed(hub.HELPER) and _enabled(hub.HELPER):
        setting(hub.HELPER, 'tmdb_user_token', 'account', json.dumps(hub.access()) if hub.access() else '')
        for kid, sid in HELPER_KEYS.items():
            setting(hub.HELPER, sid, kid, v[kid])
    if hub.installed(TVDB) and _enabled(TVDB):
        setting(TVDB, 'apikey', 'tvdb', v['tvdb'])
    if hub.installed(hub.SKIN):
        for kid, name in SKIN_FILES.items():
            out.append((hub.SKIN, kid, lambda n=name: read_skin(n), lambda new, n=name: _write_skin(n, new), v[kid]))
        out.append((hub.SKIN, 'account', lambda: read_skin(ACCOUNT_FILE), lambda new: _write_skin(ACCOUNT_FILE, new),
                    json.dumps(hub.skin_session()) if hub.skin_session() else ''))
    return out


def _own(addon_id, label):
    """Set for TMDb Helper alone (tmdbh_only.py): the shared value stays out."""
    from acctmgr.modules.auth import tmdbh_only
    return addon_id != hub.SKIN and ('access' if label == 'account' else label) in tmdbh_only.held()


def _same(label, a, b):
    if label != 'account' or not (a and b):
        return a == b
    try:
        a, b = json.loads(a), json.loads(b)
        return (a.get('access_token'), a.get('session')) == (b.get('access_token'), b.get('session'))
    except (ValueError, AttributeError):
        return False


def _empty(label, now):
    if label == 'account':
        try:
            data = json.loads(now or '{}') or {}
            return not (data.get('access_token') or data.get('session'))
        except (ValueError, AttributeError):
            return True
    return not now


def _keeps_session(new_key):
    """A new TMDb key must not break the TMDb sign-in the skin already has."""
    try:
        sid = json.loads(read_skin(ACCOUNT_FILE) or '{}').get('session')
    except (ValueError, AttributeError):
        sid = ''
    return not sid or bool(hub.account(sid, new_key))


def push(force=False):
    """Returns the labels written."""
    done = []
    for addon_id, label, get, put, value in _targets():
        if not value or _own(addon_id, label):
            continue
        try:
            now = get()
            if _same(label, now, value) or not (force or _empty(label, now)):
                continue
            if addon_id == hub.SKIN and label == 'tmdb' and not _keeps_session(value):
                log_utils.error('MasterWork keeps its own TMDb key: the new one does not go with its TMDb sign-in')
                continue
            put(value)
            if not _same(label, get(), value):
                raise RuntimeError('not kept')
            done.append('%s: %s' % (addon_id, label))
        except Exception as e:
            log_utils.error('TMDb/skin sync %s %s failed: %s' % (addon_id, label, type(e).__name__))
    if done:
        xbmc.log('AB Wizard [TMDb + skin]: written - %s' % ', '.join(done), xbmc.LOGINFO)
    labels()
    return done


def clear(ids):
    """Remove these ('tmdb', 'omdb', ..., 'mdblist', 'account') where they are the wizard's."""
    for addon_id, label, get, put, value in _targets():
        if label not in ids or not value or _own(addon_id, label):
            continue
        try:
            if _same(label, get(), value):
                put('')
        except Exception as e:
            log_utils.error('TMDb/skin revoke %s %s failed: %s' % (addon_id, label, type(e).__name__))
    labels()


def labels():
    """The skin shows these on its Accounts page; Kodi can only set them while it is the skin in use."""
    if xbmc.getSkinDir() != hub.SKIN:
        return
    try:
        data = json.loads(read_skin(ACCOUNT_FILE) or '{}') or {}
    except ValueError:
        data = {}
    if data.get('session'):
        user = str(data.get('user') or 'TMDb')
        if xbmc.getInfoLabel('Skin.String(masterwork.tmdb.user)') != user:
            xbmc.executebuiltin('Skin.SetString(masterwork.tmdb.user,%s)' % user)
    elif xbmc.getCondVisibility('!String.IsEmpty(Skin.String(masterwork.tmdb.user))'):
        xbmc.executebuiltin('Skin.Reset(masterwork.tmdb.user)')


def modules(ids):
    """TVDb and Gemini need a small module of TMDb Helper: install it when it is missing."""
    import xbmcgui
    for kid, addon_id in (('tvdb', TVDB), ('gemini', GEMINI)):
        if kid not in ids or not hub.installed(hub.HELPER) or _enabled(addon_id):
            continue
        if not xbmcgui.Dialog().yesno(hub.NAME, hub.T(30479).format(addon_id)):
            continue
        if not _install(addon_id):
            xbmcgui.Dialog().ok(hub.NAME, hub.T(30480).format(addon_id))


def _install(addon_id, timeout=60):
    try:
        if hub.installed(addon_id):
            xbmc.executebuiltin('EnableAddon(%s)' % addon_id, True)
        else:
            from acctmgr.modules.sync import tmdbh_repository
            tmdbh_repository.ensure_repository()
            xbmc.executebuiltin('InstallAddon(%s)' % addon_id)
        clicked, start = False, time.monotonic()
        while time.monotonic() - start < timeout:
            if _enabled(addon_id):
                return True
            if not clicked and xbmc.getCondVisibility('Window.IsTopMost(yesnodialog)'):
                xbmc.executebuiltin('SendClick(yesnodialog, 11)')
                clicked = True
            if xbmc.getCondVisibility('Window.IsTopMost(okdialog)'):
                xbmc.executebuiltin('SendClick(okdialog, 11)')
                return False
            xbmc.sleep(500)
    except Exception as e:
        log_utils.error('%s: install failed: %s' % (addon_id, e))
    return False


class Auth:
    def tmdbskin_auth(self):
        """Everything, everywhere (also the other add-ons that take the TMDb / OMDb / Gemini key)."""
        from acctmgr.modules.sync import ai_sync
        if any(hub.master()[k] for k in ('tmdb', 'omdb', 'gemini')):
            control.setSetting('sync.ai.service', 'true')
            ai_sync.Auth().ai_auth()
        return push(force=True)

    def tmdbskin_revoke(self):
        from acctmgr.modules.sync import ai_sync
        clear(('account', 'tmdb', 'omdb', 'tvdb', 'fanart', 'rpdb'))
        for kid in ('tmdb', 'omdb'):
            ai_sync.Auth().revoke_one(kid)

    def status_lines(self):
        green, grey, red = '[COLOR FF3FD17A]%s[/COLOR]', '[COLOR FF8F9BA6]%s[/COLOR]', '[COLOR FFE05252]%s[/COLOR]'
        names = {k[0]: k[1] for k in hub.KEYS}
        names.update(mdblist='MDBList', account=hub.T(30481))
        rows = {}
        for addon_id, label, get, _put, value in _targets():
            try:
                now = get()
            except Exception:
                now = ''
            if _own(addon_id, label) and not _empty(label, now):
                text = green % hub.T(30483)
            elif value and _same(label, now, value):
                text = green % hub.T(30482)                 # same as the wizard
            elif not _empty(label, now):
                text = (red if value else green) % hub.T(30483)     # has its own
            else:
                text = grey % hub.T(30447)                  # not set
            rows.setdefault(addon_id, []).append('   %s:  %s' % (names[label], text))
        lines = []
        for title, ids in (('TMDb Helper', (hub.HELPER, TVDB)), ('MasterWork', (hub.SKIN,))):
            lines.append('[B]%s[/B]' % title)
            got = [r for i in ids for r in rows.get(i, [])]
            lines += got or ['   ' + grey % hub.T(30484)]
            lines.append('')
        return '\n'.join(lines).strip()
