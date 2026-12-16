# -*- coding: utf-8 -*-
"""Dex Hub (plugin.video.dexhub) for the built-in Account Manager.

Dex Hub keeps most accounts in JSON files of its own, not in settings.xml:

  debrid.json    {"accounts": {"realdebrid": {token, refresh, client_id,
                  client_secret, expires, user}, "alldebrid": {token, user},
                  "torbox": {token, user}}, "order": [...], "options": {...}}
  easynews.json  {"user", "password", "t"}
  ai.json        {"v": 2, "services": {pid: {"key", "base"}}, "features": {...}}
  usenet.json    {"providers": [{host, port, ssl, user, password, connections}],
                  "indexers": [{name, url, key}], ...}
  settings.xml   tmdb_api_key, community_aio_url (AIOMetadata),
                  mdblist_api_key (mdblist_sync), Trakt (trakt_sync)

AIOStreams is a Stremio source in Dex Hub (its per-profile providers.json):
added and removed through Dex Hub's own routes (action=add_provider with
manifest_url - its headless JSON-RPC route - and action=remove_provider).

Premiumize is left out: Dex Hub asks for the account's API key, the Account
Manager holds an OAuth token.

Only Dex Hub's own files are written - Dex Hub's code is never changed.
Revoke removes an entry only while it still holds the Account Manager's
value, so an account linked inside Dex Hub by hand is left alone.
"""
import os
import json
import time
import hashlib

import xbmc
import xbmcaddon
import xbmcvfs

from acctmgr.modules import control
from acctmgr.modules import log_utils

DEX = 'plugin.video.dexhub'
_DIR = 'special://profile/addon_data/%s/' % DEX

# Account Manager AI ids -> Dex Hub ai.json service ids and API bases (ai_search.PROVIDERS)
AI = {
    'grok': ('grok', 'https://api.x.ai/v1'),
    'groq': ('groq', 'https://api.groq.com/openai/v1'),
    'openai': ('openai', 'https://api.openai.com/v1'),
    'gemini': ('gemini', 'https://generativelanguage.googleapis.com/v1beta/openai'),
    'openrouter': ('openrouter', 'https://openrouter.ai/api/v1'),
    'deepseek': ('deepseek', 'https://api.deepseek.com/v1'),
    'claude': ('anthropic', 'https://api.anthropic.com/v1'),
    'mistral': ('mistral', 'https://api.mistral.ai/v1'),
}
DEBRID = ('realdebrid', 'alldebrid', 'torbox')


def installed():
    return xbmcvfs.exists(xbmcvfs.translatePath('special://home/addons/%s/' % DEX))


def _path(name):
    return os.path.join(xbmcvfs.translatePath(_DIR), name)


def _read(name, default):
    try:
        with open(_path(name), 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, type(default)) else default
    except Exception:
        return default


def _write(name, data):
    path = _path(name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, path)


def _log(msg):
    xbmc.log('AM Lite [Dex Hub]: %s' % msg, xbmc.LOGINFO)


# ------------------------------------------------------------------ debrid
def _debrid_master(service):
    s = control.setting
    if service == 'realdebrid':
        return {'token': s('realdebrid.token'), 'refresh': s('realdebrid.refresh'),
                'client_id': s('realdebrid.client_id'), 'client_secret': s('realdebrid.secret'),
                'expires': 0, 'user': s('realdebrid.username')}
    if service == 'alldebrid':
        return {'token': s('alldebrid.token'), 'user': s('alldebrid.username')}
    if service == 'torbox':
        return {'token': s('torbox.token'), 'user': ''}
    return {}


def push_debrid(service):
    if service not in DEBRID or not installed():
        return
    try:
        acct = _debrid_master(service)
        if not acct.get('token'):
            return
        data = _read('debrid.json', {})
        accounts = data.get('accounts') if isinstance(data.get('accounts'), dict) else {}
        have = accounts.get(service) or {}
        if have.get('token') == acct['token']:
            return
        acct['linked'] = int(time.time())
        accounts[service] = acct
        order = data.get('order') if isinstance(data.get('order'), list) else []
        if service not in order:
            order.append(service)
        data['accounts'], data['order'] = accounts, order
        _write('debrid.json', data)
        _log('%s linked' % service)
    except Exception as e:
        log_utils.error('Dex Hub %s sync failed: %s' % (service, e))


def revoke_debrid(service, token=None):
    if service not in DEBRID or not installed():
        return
    try:
        token = token if token is not None else _debrid_master(service).get('token')
        data = _read('debrid.json', {})
        accounts = data.get('accounts') if isinstance(data.get('accounts'), dict) else {}
        if not token or (accounts.get(service) or {}).get('token') != token:
            return
        accounts.pop(service, None)
        data['accounts'] = accounts
        data['order'] = [x for x in (data.get('order') or []) if x != service]
        _write('debrid.json', data)
        _log('%s unlinked' % service)
    except Exception as e:
        log_utils.error('Dex Hub %s revoke failed: %s' % (service, e))


# ------------------------------------------------------------------ EasyNews
def push_easynews():
    if not installed():
        return
    try:
        user, pwd = control.setting('easynews.username'), control.setting('easynews.password')
        if not (user and pwd):
            return
        have = _read('easynews.json', {})
        if have.get('user') == user and have.get('password') == pwd:
            return
        _write('easynews.json', {'user': user, 'password': pwd, 't': int(time.time())})
        _log('EasyNews linked')
    except Exception as e:
        log_utils.error('Dex Hub EasyNews sync failed: %s' % e)


def revoke_easynews():
    if not installed():
        return
    try:
        have = _read('easynews.json', {})
        if have.get('user') and have.get('user') == control.setting('easynews.username'):
            os.remove(_path('easynews.json'))
            _log('EasyNews unlinked')
    except Exception as e:
        log_utils.error('Dex Hub EasyNews revoke failed: %s' % e)


# ------------------------------------------------------------------ AI keys
def _ai_data():
    data = _read('ai.json', {})
    if data.get('v') != 2:
        # an older single-service file: read into version 2 the way Dex Hub does
        out = {'v': 2, 'services': {}, 'features': {}, 'search_mode': 'auto'}
        pid = data.get('provider')
        if pid and data.get('base'):
            out['services'][pid] = {'key': data.get('key') or '', 'base': data['base']}
            for fid in ('search', 'lists'):
                out['features'][fid] = {'on': True, 'service': pid, 'model': data.get('model') or '',
                                        'free': bool(data.get('free'))}
        data = out
    data.setdefault('services', {})
    data.setdefault('features', {})
    return data


def push_ai(master):
    """master: {am_id: key} (auth/ai.master())."""
    if not installed():
        return
    try:
        data = _ai_data()
        changed = False
        for am_id, (pid, base) in AI.items():
            key = master.get(am_id) or ''
            if not key:
                continue
            svc = data['services'].get(pid) or {}
            if svc.get('key') != key:
                data['services'][pid] = {'key': key, 'base': svc.get('base') or base}
                changed = True
        if changed:
            _write('ai.json', data)
            _log('AI keys synced')
    except Exception as e:
        log_utils.error('Dex Hub AI sync failed: %s' % e)


def revoke_ai(master, am_ids=None):
    if not installed():
        return
    try:
        data = _ai_data()
        changed = False
        for am_id, (pid, _base) in AI.items():
            if am_ids is not None and am_id not in am_ids:
                continue
            key = master.get(am_id) or ''
            if key and (data['services'].get(pid) or {}).get('key') == key:
                data['services'].pop(pid, None)
                changed = True
        if changed:
            _write('ai.json', data)
            _log('AI keys removed')
    except Exception as e:
        log_utils.error('Dex Hub AI revoke failed: %s' % e)


def ai_status(master):
    data = _ai_data()
    want = [AI[k][0] for k in AI if master.get(k)]
    if not want:
        return None
    return all((data['services'].get(AI[k][0]) or {}).get('key') == master[k] for k in AI if master.get(k))


# ------------------------------------------------------------------ settings.xml values
def _set(setting_id, value):
    addon = xbmcaddon.Addon(DEX)
    if addon.getSetting(setting_id) != value:
        addon.setSetting(setting_id, value)
        return True
    return False


def push_setting(setting_id, value):
    if not installed() or not value:
        return
    try:
        if _set(setting_id, value):
            _log('%s set' % setting_id)
    except Exception as e:
        log_utils.error('Dex Hub %s sync failed: %s' % (setting_id, e))


def revoke_setting(setting_id, value):
    if not installed() or not value:
        return
    try:
        if xbmcaddon.Addon(DEX).getSetting(setting_id) == value:
            _set(setting_id, '')
    except Exception as e:
        log_utils.error('Dex Hub %s revoke failed: %s' % (setting_id, e))


# ------------------------------------------------------------------ AIOStreams (a Stremio source)
def _scope():
    """Dex Hub's active profile folder (profile_scope.token_key)."""
    token = _read('nuvio_token.json', {})
    owner = str(token.get('user_id') or '')
    if not owner:
        return 'local'
    index = token.get('profile_index')
    identity = owner + ':' + str(index if index is not None else 'unselected')
    return 'nuvio-' + hashlib.sha256(identity.encode()).hexdigest()[:32]


def _providers():
    return _read(os.path.join('profiles', _scope(), 'providers.json'), [])


def aio_provider(manifest):
    """The Dex Hub source row of this AIOStreams manifest, or None."""
    if not manifest:
        return None
    for row in _providers():
        if isinstance(row, dict) and row.get('manifest_url') == manifest:
            return row
    return None


def push_aiostreams(manifest):
    if not installed() or not manifest or aio_provider(manifest):
        return
    try:
        from urllib.parse import quote
        xbmc.executebuiltin('RunPlugin(plugin://%s/?action=add_provider&manifest_url=%s)'
                            % (DEX, quote(manifest, safe='')))
        _log('AIOStreams source added')
    except Exception as e:
        log_utils.error('Dex Hub AIOStreams sync failed: %s' % e)


def revoke_aiostreams(manifest):
    """Dex Hub asks before it removes a source (its own dialog)."""
    row = aio_provider(manifest) if installed() else None
    if not row or not row.get('id'):
        return
    xbmc.executebuiltin('RunPlugin(plugin://%s/?action=remove_provider&provider_id=%s)' % (DEX, row['id']))


# ------------------------------------------------------------------ Usenet
def _url(u):
    from acctmgr.modules.auth.usenet import api_url
    return api_url(u).lower()


def push_usenet(provider, indexers):
    """provider: {host, port, ssl, user, password, conns}; indexers: [{name, url, key}]."""
    if not installed() or not (provider or indexers):
        return
    try:
        data = _read('usenet.json', {})
        provs = [p for p in (data.get('providers') or []) if isinstance(p, dict)]
        idxs = [i for i in (data.get('indexers') or []) if isinstance(i, dict)]
        changed = False
        if provider and provider.get('host'):
            row = {'host': provider['host'], 'port': int(provider.get('port') or 563),
                   'ssl': bool(provider.get('ssl', True)), 'user': provider.get('user') or '',
                   'password': provider.get('password') or '', 'connections': int(provider.get('conns') or 20)}
            rest = [p for p in provs if str(p.get('host') or '').lower() != row['host'].lower()]
            old = next((p for p in provs if str(p.get('host') or '').lower() == row['host'].lower()), None)
            if not old or any(old.get(k) != v for k, v in row.items()):
                provs = [dict(old or {}, **row)] + rest
                changed = True
        for idx in indexers or []:
            row = {'name': idx.get('name') or '', 'url': idx.get('url') or '', 'key': idx.get('key') or ''}
            old = next((i for i in idxs if _url(i.get('url')) == _url(row['url'])), None)
            if old is None:
                idxs.append(row)
                changed = True
            elif old.get('key') != row['key'] or (row['name'] and old.get('name') != row['name']):
                old.update(row)
                changed = True
        if changed:
            data['providers'], data['indexers'] = provs, idxs
            _write('usenet.json', data)
            _log('Usenet synced')
    except Exception as e:
        log_utils.error('Dex Hub Usenet sync failed: %s' % e)


def revoke_usenet(provider, indexers):
    if not installed():
        return
    try:
        data = _read('usenet.json', {})
        if not data:
            return
        host = str((provider or {}).get('host') or '').lower()
        pwd = (provider or {}).get('password') or ''
        provs = [p for p in (data.get('providers') or []) if isinstance(p, dict)
                 and not (host and str(p.get('host') or '').lower() == host and (p.get('password') or '') == pwd)]
        keys = {(_url(i.get('url')), i.get('key') or '') for i in indexers or []}
        idxs = [i for i in (data.get('indexers') or []) if isinstance(i, dict)
                and (_url(i.get('url')), i.get('key') or '') not in keys]
        if len(provs) != len(data.get('providers') or []) or len(idxs) != len(data.get('indexers') or []):
            data['providers'], data['indexers'] = provs, idxs
            _write('usenet.json', data)
            _log('Usenet removed')
    except Exception as e:
        log_utils.error('Dex Hub Usenet revoke failed: %s' % e)


def usenet_status(provider, indexers):
    data = _read('usenet.json', {})
    ok = True
    if provider and provider.get('host'):
        ok = any(str(p.get('host') or '').lower() == provider['host'].lower()
                 and (p.get('password') or '') == (provider.get('password') or '')
                 for p in data.get('providers') or [] if isinstance(p, dict))
    for idx in indexers or []:
        ok = ok and any(_url(i.get('url')) == _url(idx['url']) and i.get('key') == idx['key']
                        for i in data.get('indexers') or [] if isinstance(i, dict))
    return ok


# ------------------------------------------------------------------ overview (viewer)
def status_lines():
    try:
        return _status_lines()
    except Exception as e:
        log_utils.error('Dex Hub status failed: %s' % e)
        return ['[B]Dex Hub[/B]', 'Status:  [COLOR FFE05252]could not be read (%s)[/COLOR]' % e]


def _status_lines():
    if not installed():
        return ['Dex Hub:  [COLOR FF8F9BA6]not installed[/COLOR]']
    G, R, N = '[COLOR FF3FD17A]%s[/COLOR]', '[COLOR FFE05252]%s[/COLOR]', '[COLOR FF8F9BA6]%s[/COLOR]'
    out = ['[B]Dex Hub[/B]']
    deb = _read('debrid.json', {}).get('accounts') or {}
    for svc, label in (('realdebrid', 'Real-Debrid'), ('alldebrid', 'AllDebrid'), ('torbox', 'TorBox')):
        tok = _debrid_master(svc).get('token')
        if not tok:
            out.append('   %s:  %s' % (label, N % 'not in the wizard'))
        else:
            out.append('   %s:  %s' % (label, G % 'linked' if (deb.get(svc) or {}).get('token') == tok
                                       else R % 'not synced'))
    en = _read('easynews.json', {})
    if control.setting('easynews.username'):
        out.append('   EasyNews:  %s' % (G % 'linked' if en.get('user') == control.setting('easynews.username')
                                         else R % 'not synced'))
    try:
        from acctmgr.modules.auth import ai
        st = ai_status(ai.master())
        if st is not None:
            out.append('   AI keys:  %s' % (G % 'synced' if st else R % 'not synced'))
    except Exception:
        pass
    manifest = control.setting('aiostreams.manifest')
    if manifest:
        out.append('   AIOStreams source:  %s' % (G % 'added' if aio_provider(manifest) else R % 'not added'))
    meta = control.setting('aiostreams.meta')
    if meta:
        try:
            have = xbmcaddon.Addon(DEX).getSetting('community_aio_url')
        except Exception:
            have = ''
        out.append('   AIOMetadata:  %s' % (G % 'set' if have == meta else R % 'not synced'))
    try:
        from acctmgr.modules.auth import usenet
        prov, idxs = usenet.master()
        if prov or idxs:
            out.append('   Usenet:  %s' % (G % 'synced' if usenet_status(prov, idxs) else R % 'not synced'))
    except Exception:
        pass
    out.append('   Premiumize:  %s' % (N % 'API key - link it in Dex Hub'))
    return out
