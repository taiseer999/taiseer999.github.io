# -*- coding: utf-8 -*-
"""TMDb Helper + MasterWork skin (4.6.0).

One place for what the two need and the Account Manager did not hold yet:

  * TMDb account  - scan a code, approve on the phone. TMDb Helper needs an
    access token (API v4), the skin a session (API v3); the session is made
    from the same approval when TMDb allows it, else one more code is shown.
  * keys, all on ONE phone page - TMDb, OMDb, Gemini (shared with AI Servers),
    TVDb, Fanart.tv, RatingPosterDB.

Trakt and MDBList stay in their own sections.  The client keys are read from the
installed TMDb Helper / skin: an approval is only valid for the app that asked.
sync/tmdb_skin_sync.py writes everything to the two.
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from acctmgr.modules import control, log_utils
from acctmgr.modules.auth import ai
from acctmgr.modules.auth.base_auth import BaseDeviceAuth

WIZ = 'plugin.program.ABUKARIMwizard'
HELPER = 'plugin.video.themoviedb.helper'
SKIN = 'skin.master.work'
API = 'https://api.themoviedb.org/'
icon = os.path.join(control.iconsPath(), 'tmdb.png')
NAME = 'TMDb Helper + MasterWork'

# id, name, wizard setting, help page, what it is for (string id)
KEYS = (
    ('tmdb',   'TMDb',           'ai.tmdb_key',     'https://www.themoviedb.org/settings/api',         30460),
    ('omdb',   'OMDb',           'ai.omdb_key',     'https://www.omdbapi.com/apikey.aspx',             30461),
    ('gemini', 'Google Gemini',  'ai.gemini_key',   'https://aistudio.google.com/apikey',              30462),
    ('tvdb',   'TVDb',           'tmdb.tvdb_key',   'https://thetvdb.com/dashboard/account/apikey',    30463),
    ('fanart', 'Fanart.tv',      'tmdb.fanart_key', 'https://fanart.tv/get-an-api-key/',               30464),
    ('rpdb',   'RatingPosterDB', 'tmdb.rpdb_key',   'https://ratingposterdb.com/api-key/',             30465),
)
OWN_SETTINGS = ('tmdb.access', 'tmdb.skin', 'tmdb.username', 'tmdb.tvdb_key', 'tmdb.fanart_key', 'tmdb.rpdb_key')
SHARED = ('ai.tmdb_key', 'ai.omdb_key')         # also AI Servers'; Gemini is revoked there only


def T(sid):
    return xbmcaddon.Addon(WIZ).getLocalizedString(sid)


def folder(addon_id):
    return xbmcvfs.translatePath('special://home/addons/%s/' % addon_id)


def installed(addon_id):
    return os.path.isdir(folder(addon_id))


def master():
    return {k[0]: (control.setting(k[2]) or '').strip() for k in KEYS}


def authorized():
    return any((control.setting(s) or '') for s in OWN_SETTINGS + SHARED)


def _load(setting):
    try:
        data = json.loads(control.setting(setting) or '{}')
        return data if isinstance(data, dict) else {}
    except ValueError:
        return {}


def access():
    """TMDb's answer with the access token, the way TMDb Helper keeps it."""
    return _load('tmdb.access')


def skin_session():
    """{session, account, user}, the way the skin keeps it."""
    return _load('tmdb.skin')


# ------------------------------------------------------------------ TMDb API
def _source(addon_id, path, pattern):
    try:
        with open(os.path.join(folder(addon_id), *path.split('/')), encoding='utf-8') as f:
            m = re.search(pattern, f.read())
        return m.group(1) if m else ''
    except OSError:
        return ''


def helper_read_token():
    return _source(HELPER, 'resources/tmdbhelper/lib/api/api_keys/tmdb.py',
                   r"API_READ_ACCESS_TOKEN\s*=\s*['\"]([\w.\-]+)['\"]")


def skin_api_key():
    """The key the skin will use: the one the wizard gives it, its own file, or its built-in one."""
    from acctmgr.modules.sync import tmdb_skin_sync
    return (control.setting('ai.tmdb_key') or tmdb_skin_sync.read_skin('tmdb_key.txt')
            or _source(SKIN, 'scripts/info.py', r"MASTERWORK_TMDB_KEY\s*=\s*['\"](\w+)['\"]"))


def call(path, bearer='', key='', body=None, method=None, **params):
    if key and len(key) > 40:                       # a v4 read token typed in as "the key"
        bearer, key = key, ''
    if key:
        params['api_key'] = key
    url = API + path + ('?' + urllib.parse.urlencode(params) if params else '')
    headers = {'User-Agent': ai.UA, 'Accept': 'application/json', 'Content-Type': 'application/json'}
    if bearer:
        headers['Authorization'] = 'Bearer ' + bearer
    req = urllib.request.Request(url, headers=headers, method=method or ('POST' if body is not None else 'GET'),
                                 data=json.dumps(body).encode('utf-8') if body is not None else None)
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode('utf-8') or '{}')


def account(session, key):
    """{session, account, user} when this session works with this key, else {}."""
    try:
        a = call('3/account', key=key, session_id=session)
        return {'session': session, 'account': a.get('id'), 'user': a.get('username') or 'TMDb'} if a.get('id') else {}
    except Exception as e:
        log_utils.error('TMDb account check failed: %s' % type(e).__name__)
        return {}


class _Approve(BaseDeviceAuth):
    """Scan, sign in at TMDb, Approve."""
    provider_name = 'TMDb'
    msg_success = ''

    def __init__(self):
        self.icon = icon
        self.request = ''

    def _device(self, url):
        return {'device_code': 'tmdb', 'user_code': 'Approve', 'verification_url': 'themoviedb.org',
                'expires_in': 600, 'interval': 3, 'qr_data': url, 'code_caption': T(30437)}

    def _exchange(self):
        raise NotImplementedError

    def poll_token(self, device_data):
        try:
            self.token_data = self._exchange()
        except urllib.error.HTTPError as e:
            if e.code >= 500 or e.code in (401, 404, 422, 429):     # not approved yet
                return
            self.abort_auth('TMDb: %s' % e.code)
        except OSError:                                             # the network was away for a moment
            return

    def save_account(self):
        return bool(self.token_data)

    def _notify(self, message):
        if message:
            BaseDeviceAuth._notify(self, message)

    def run(self):
        return self.token_data if self.authenticate() else None


class HelperApproval(_Approve):
    """API v4, asked in TMDb Helper's name."""
    provider_name = 'TMDb - TMDb Helper'

    def get_device_code(self):
        self.request = call('4/auth/request_token', bearer=helper_read_token(), body={})['request_token']
        return self._device('https://www.themoviedb.org/auth/access?request_token=' + self.request)

    def _exchange(self):
        answer = call('4/auth/access_token', bearer=helper_read_token(), body={'request_token': self.request})
        return answer if answer.get('access_token') else None


class SkinApproval(_Approve):
    """API v3, asked in the skin's name."""
    provider_name = 'TMDb - MasterWork'

    def get_device_code(self):
        self.request = call('3/authentication/token/new', key=skin_api_key())['request_token']
        return self._device('https://www.themoviedb.org/authenticate/' + self.request)

    def _exchange(self):
        return call('3/authentication/session/new', key=skin_api_key(),
                    body={'request_token': self.request}).get('session_id') or None


def login():
    """Sign in for every one of the two that is installed. True when something changed."""
    dialog = xbmcgui.Dialog()
    helper, skin = installed(HELPER) and bool(helper_read_token()), installed(SKIN)
    if not (helper or skin):
        dialog.ok(NAME, T(30466))
        return False
    changed, session = False, {}
    if helper:
        answer = HelperApproval().run()
        if answer:
            control.setSetting('tmdb.access', json.dumps(answer))
            changed = True
            try:                                    # the same approval, as a session
                sid = call('3/authentication/session/convert/4', bearer=helper_read_token(),
                           body={'access_token': answer['access_token']}).get('session_id')
                a = call('3/account', bearer=helper_read_token(), session_id=sid)
                control.setSetting('tmdb.username', a.get('username') or 'TMDb')
                session = account(sid, skin_api_key()) if skin else {}
            except Exception as e:
                log_utils.error('TMDb session from the access token: %s' % type(e).__name__)
        elif not skin or not dialog.yesno(NAME, T(30467)):
            return False
    if skin and not session:
        if changed and not dialog.yesno(NAME, T(30468)):
            return changed
        sid = SkinApproval().run()
        session = account(sid, skin_api_key()) if sid else {}
        if sid and not session:
            session = {'session': sid, 'account': None, 'user': 'TMDb'}
    if session:
        control.setSetting('tmdb.skin', json.dumps(session))
        control.setSetting('tmdb.username', session['user'])
        changed = True
    return changed


# ------------------------------------------------------------------ keys
def check(kid, key):
    """(state, text) - state True: works, False: refused (not saved), None: saved unchecked."""
    if re.search(r'[^\x21-\x7e]', key):
        return False, T(30470)
    try:
        if kid in ('tmdb', 'omdb', 'gemini'):
            ok, _msg, reachable = ai.check(kid, key)
            if not ok and not reachable:
                return None, T(30472)
            if not ok:
                return False, T(30470) + (' ' + T(30471) if kid == 'omdb' else '')
            return True, T(30469)
        if kid == 'fanart':                         # has no way to check a key
            return (None, T(30473)) if re.fullmatch(r'[0-9a-fA-F]{32}', key) else (False, T(30470))
        if kid == 'tvdb':
            req = urllib.request.Request('https://api4.thetvdb.com/v4/login', method='POST',
                                         data=json.dumps({'apikey': key}).encode('utf-8'),
                                         headers={'User-Agent': ai.UA, 'Content-Type': 'application/json'})
        else:
            req = urllib.request.Request('https://api.ratingposterdb.com/%s/isValid' % urllib.parse.quote(key, safe=''),
                                         headers={'User-Agent': ai.UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read(200)
        return True, T(30469)
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            return False, T(30470)
    except Exception as e:
        log_utils.error('%s key check failed: %s' % (kid, type(e).__name__))
    return None, T(30472)


def save(values):
    """{id: key} -> {id: (state, text)}"""
    by_id = {k[0]: k for k in KEYS}
    out = {}
    for kid, key in values.items():
        out[kid] = check(kid, key)
        if out[kid][0] is not False:
            control.setSetting(by_id[kid][2], key)
    return out


def dots(key):
    return '••••' + key[-4:] if len(key) > 8 else ('••••' if key else '')


def fields():
    m = master()
    return [(kid, name, T(why), link, dots(m[kid])) for kid, name, _s, link, why in KEYS]


def enter_keys():
    """Returns the ids of the keys that were saved."""
    from acctmgr.modules.auth.remote_entry import MultiKeyEntry
    dialog = xbmcgui.Dialog()
    if MultiKeyEntry.available():
        pick = dialog.select(NAME, [T(30474), T(30475), T(30476)])
        if pick == 0:
            entry = MultiKeyEntry(NAME, fields, save, icon=icon)
            entry.run()
            return entry.saved
    else:
        pick = dialog.select(NAME, [T(30475), T(30476)])
        pick = pick + 1 if pick >= 0 else pick
    if pick < 0:
        return []
    m = master()
    which = dialog.select(NAME, ['%s   [%s]' % (k[1], dots(m[k[0]]) or '-') for k in KEYS])
    if which < 0:
        return []
    kid, name, setting = KEYS[which][:3]
    if pick == 2:                                   # remove one key
        if m[kid] and dialog.yesno(NAME, T(30477).format(name)):
            from acctmgr.modules.sync import tmdb_skin_sync, ai_sync
            tmdb_skin_sync.clear((kid,))
            if setting.startswith('ai.'):
                ai_sync.Auth().revoke_one(kid)
            control.setSetting(setting, '')
            control.notification(NAME, T(30478).format(name), icon=icon)
        return []
    key = (dialog.input('%s key' % name) or '').strip()
    if not key:
        return []
    state, text = save({kid: key})[kid]
    dialog.ok(name, text)
    return [kid] if state is not False else []


def revoke_am():
    for s in OWN_SETTINGS + SHARED:
        control.setSetting(s, '')
