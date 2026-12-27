# -*- coding: utf-8 -*-
"""Everything TMDb Helper can sign in to, for TMDb Helper alone (4.6.1).

    1. TMDb account   scan a code, approve on the phone
    2. keys           one phone page: OMDb, MDBList, Gemini, TVDb, Fanart.tv, RatingPosterDB
    3. Trakt          TMDb Helper's own sign-in (its Trakt module): no sync list, no client
                      key patch, no closing of Kodi, and it renews itself

Nothing here goes to another add-on.  Keys and TMDb token are kept apart from the shared
accounts, in the hidden setting tmdbh.only, and win over them inside TMDb Helper; start-up
puts them back where they are missing (after a build).  Trakt is not kept: its refresh token
works once, a copy would be dead the first time TMDb Helper renews it.
"""
import json
import re

import xbmc
import xbmcaddon
import xbmcgui

from acctmgr.modules import control, log_utils
from acctmgr.modules.auth import tmdb_skin as hub

HELPER = hub.HELPER
MODULE = 'script.module.tmdbhelper.sync.'
SETTING = 'tmdbh.only'
ICON = hub.icon
NAME = 'TMDb Helper'
# id -> (add-on, setting)
PLACES = {
    'access': (HELPER, 'tmdb_user_token'),
    'omdb': (HELPER, 'omdb_apikey'),
    'mdblist': (MODULE + 'mdblist', 'apikey'),
    'gemini': (MODULE + 'gemini', 'apikey'),
    'tvdb': (MODULE + 'tvdb', 'apikey'),
    'fanart': (HELPER, 'fanarttv_clientkey'),
    'rpdb': (HELPER, 'ratingposterdb_apikey'),
}
_INFO = {k[0]: k for k in hub.KEYS}
_INFO['mdblist'] = ('mdblist', 'MDBList', '', 'https://mdblist.com/preferences/', 30438)
KEYS = tuple(_INFO[k] for k in ('omdb', 'mdblist', 'gemini', 'tvdb', 'fanart', 'rpdb'))
SYNC_KEYS = ('sync_provider_watched', 'sync_provider_watchlist', 'sync_provider_collection', 'sync_provider_scrobbling')
T = hub.T


# ------------------------------------------------------------------ what is kept here
def held():
    try:
        data = json.loads(control.setting(SETTING) or '{}')
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def keep(kid, value):
    data = held()
    if value:
        data[kid] = value
    else:
        data.pop(kid, None)
    control.setSetting(SETTING, json.dumps(data) if data else '')


def enabled(addon_id):
    return bool(xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % addon_id))


def get(addon_id, sid):
    if not enabled(addon_id):
        return ''
    try:
        value = (xbmcaddon.Addon(addon_id).getSetting(sid) or '').strip()
        return '' if value in ('{}', 'null') else value
    except Exception:
        return ''


def now(kid):
    """What TMDb Helper has now; a key waiting for its module counts as well."""
    return get(*PLACES[kid]) or held().get(kid, '')


def push(force=False):
    """Write what is kept. Returns the ids written."""
    done = []
    for kid, value in held().items():
        addon_id, sid = PLACES.get(kid, ('', ''))
        if not addon_id or not enabled(addon_id):
            continue
        try:
            there = get(addon_id, sid)
            if there == value or (there and not force):
                continue
            xbmcaddon.Addon(addon_id).setSetting(sid, value)
            if get(addon_id, sid) != value:
                raise RuntimeError('not kept')
            done.append(kid)
        except Exception as e:
            log_utils.error('TMDb Helper only, %s: %s' % (kid, type(e).__name__))
    if done:
        xbmc.log('AB Wizard [TMDb Helper only]: written - %s' % ', '.join(done), xbmc.LOGINFO)
    return done


# ------------------------------------------------------------------ 1. TMDb account
def tmdb():
    answer = hub.HelperApproval().run()
    if not answer:
        return False
    keep('access', json.dumps(answer))
    push(force=True)
    return True


# ------------------------------------------------------------------ 2. keys
def check(kid, key):
    if kid != 'mdblist':
        return hub.check(kid, key)
    if re.search(r'[^\x21-\x7e]', key):
        return False, T(30470)
    import urllib.error
    import urllib.parse
    import urllib.request
    try:
        req = urllib.request.Request('https://api.mdblist.com/user?apikey=' + urllib.parse.quote(key, safe=''),
                                     headers={'User-Agent': hub.ai.UA, 'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read(200)
        return True, T(30469)
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            return False, T(30470)
    except Exception as e:
        log_utils.error('mdblist key check failed: %s' % type(e).__name__)
    return None, T(30472)


def save(values):
    out = {}
    for kid, key in values.items():
        out[kid] = check(kid, key)
        if out[kid][0] is not False:
            keep(kid, key)
    return out


def fields():
    return [(kid, name, T(why), link, hub.dots(now(kid))) for kid, name, _s, link, why in KEYS]


def keys():
    """Returns the ids of the saved keys."""
    from acctmgr.modules.auth.remote_entry import MultiKeyEntry
    saved = []
    if MultiKeyEntry.available():
        entry = MultiKeyEntry(NAME, fields, save, icon=ICON)
        entry.run()
        saved = entry.saved
    else:                                           # no home network: one by one with the remote
        dialog = xbmcgui.Dialog()
        while True:
            pick = dialog.select(NAME, ['%s   [%s]' % (k[1], hub.dots(now(k[0])) or '-') for k in KEYS] + [T(30453)])
            if pick < 0 or pick == len(KEYS):
                break
            kid, name = KEYS[pick][:2]
            key = (dialog.input('%s key' % name) or '').strip()
            if key:
                state, text = save({kid: key})[kid]
                dialog.ok(name, text)
                saved += [kid] if state is not False else []
    if saved:
        modules(saved)
        push(force=True)
    return saved


def modules(ids):
    """The small modules these need: one question for all that are missing."""
    from acctmgr.modules.sync import tmdb_skin_sync
    missing = sorted({PLACES[k][0] if k in PLACES else MODULE + k for k in ids} - {HELPER})
    missing = [a for a in missing if not enabled(a)]
    if not missing or not xbmcgui.Dialog().yesno(NAME, T(30439).format(', '.join(m[len(MODULE):] for m in missing))):
        return not missing
    failed = [a for a in missing if not tmdb_skin_sync._install(a)]
    if failed:
        xbmcgui.Dialog().ok(NAME, T(30480).format(', '.join(failed)))
    return not failed


# ------------------------------------------------------------------ 3. Trakt
def trakt_token():
    try:
        data = json.loads(get(MODULE + 'trakt', 'token') or '{}')
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def trakt_shared():
    """The wizard's own Trakt sign-in is in TMDb Helper (tmdbh_provider.py marks it so)."""
    return trakt_token().get('refresh_token') == '1'


def _follow(done, quiet_limit=30):
    """Wait for the module's own windows: until done(), or until none has been open for a while."""
    quiet = 0
    for _ in range(1500):
        if done():
            return True
        quiet = 0 if xbmc.getCondVisibility('System.HasActiveModalDialog') else quiet + 1
        if quiet > quiet_limit or control.monitor.abortRequested():
            break
        xbmc.sleep(500)
    return done()


def trakt():
    if not modules(['trakt']):
        return False
    before = trakt_token().get('access_token')
    xbmc.executebuiltin('RunScript(%strakt,action=authenticate)' % MODULE)
    return _follow(lambda: trakt_token().get('access_token') not in (None, '', before))


# ------------------------------------------------------------------ the button
def _provider():
    """Which of the two TMDb Helper syncs with. Asked only when it has both."""
    options = [s for s, on in (('trakt', trakt_token().get('access_token')), ('mdblist', get(*PLACES['mdblist']))) if on]
    if not options:
        return
    helper = xbmcaddon.Addon(HELPER)
    active = helper.getSetting('sync_provider_watched')
    if len(options) == 1:
        if active:                                  # chosen before: leave it
            return
        choice = options[0]
    else:
        pick = xbmcgui.Dialog().select(T(30507), ['Trakt', 'MDBList'], preselect=options.index(active) if active in options else 0)
        if pick < 0:
            return
        choice = options[pick]
    from acctmgr.modules.sync import tmdbh_choice
    control.setSetting(tmdbh_choice.PREFERENCE, choice)
    for key in SYNC_KEYS + (('sync_provider_stats',) if choice == 'trakt' else ()):
        if helper.getSetting(key) != choice:
            helper.setSetting(key, choice)


def steps():
    """[(id, name, done, state text)]"""
    n = sum(1 for k in KEYS if get(*PLACES[k[0]]))         # one waiting for its module does not count
    on = '[COLOR FF3FD17A]%s[/COLOR]'
    off = '[COLOR FF8F9BA6]%s[/COLOR]'
    account, signed = bool(now('access')), bool(trakt_token().get('access_token'))
    return [('tmdb', T(30481), account, (on if account else off) % T(30405 if account else 30407)),
            ('keys', T(30508), n == len(KEYS), (on if n else off) % ('%d / %d' % (n, len(KEYS)))),
            ('trakt', 'Trakt', signed, (on if signed else off) % T(30405 if signed else 30407))]


def run():
    """Pick the steps (the missing ones are ticked), then one after the other."""
    dialog = xbmcgui.Dialog()
    if not enabled(HELPER):
        dialog.ok(NAME, T(30509))
        return
    rows = steps()
    picked = dialog.multiselect(T(30511), ['%s   [%s]' % (name, state) for _i, name, _d, state in rows],
                                preselect=[i for i, r in enumerate(rows) if not r[2]])
    if not picked:
        return
    work = {'tmdb': tmdb, 'keys': keys, 'trakt': trakt}
    for i in sorted(picked):
        try:
            work[rows[i][0]]()                      # a cancelled step does not stop the next one
        except Exception as e:
            log_utils.error('TMDb Helper only, step %s: %s' % (rows[i][0], e))
    if set(picked) & {1, 2}:
        _provider()
    dialog.ok(NAME, '[CR]'.join('%s:  %s' % (name, state) for _i, name, _d, state in steps()))


def revoke(ask=True):
    if ask and not xbmcgui.Dialog().yesno(NAME, T(30518)):
        return False
    for kid, value in held().items():
        addon_id, sid = PLACES.get(kid, ('', ''))
        if addon_id and get(addon_id, sid) == value:
            xbmcaddon.Addon(addon_id).setSetting(sid, '')
    control.setSetting(SETTING, '')
    if ask and trakt_token().get('access_token') and not trakt_shared():
        xbmc.executebuiltin('RunScript(%strakt,action=revoke)' % MODULE)       # asks by itself
        _follow(lambda: not trakt_token().get('access_token'))
    return True
