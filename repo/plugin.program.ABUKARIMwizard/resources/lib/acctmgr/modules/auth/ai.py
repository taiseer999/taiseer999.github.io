# -*- coding: utf-8 -*-
"""AI servers for the built-in Account Manager.

One API key per AI provider (plus the TMDb / OMDb keys that AI Search needs) is
entered once here, checked live against the provider, and then pushed by
sync/ai_sync.py to every installed add-on that uses it:

    AI Search (plugin.video.aisearch), Najd Smart Subtitles, a4kSubtitles,
    TMDbHelper - Gemini, SubDL.com (TMDb key).
"""
import os
import json
import urllib.error
import urllib.parse
import urllib.request

import xbmc
import xbmcgui

from acctmgr.modules import control
from acctmgr.modules import log_utils

joinPath = os.path.join
ai_icon = joinPath(control.iconsPath(), 'ai.png')
ADDON_NAME = 'AI Servers'
TIMEOUT = 20
UA = 'AB Wizard (Kodi)'

# id, label, help page, check (method, url, auth style)
#   auth style: 'bearer' | 'gemini' (?key=) | 'anthropic' | 'tmdb' (?api_key=) | 'omdb' (?apikey=)
PROVIDERS = (
    ('gemini',     'Google Gemini',      'https://aistudio.google.com/apikey',
     'https://generativelanguage.googleapis.com/v1beta/models', 'gemini'),
    ('groq',       'Groq',               'https://console.groq.com/keys',
     'https://api.groq.com/openai/v1/models', 'bearer'),
    ('cerebras',   'Cerebras',           'https://cloud.cerebras.ai',
     'https://api.cerebras.ai/v1/models', 'bearer'),
    ('openrouter', 'OpenRouter',         'https://openrouter.ai/keys',
     'https://openrouter.ai/api/v1/key', 'bearer'),
    ('openai',     'OpenAI (ChatGPT)',   'https://platform.openai.com/api-keys',
     'https://api.openai.com/v1/models', 'bearer'),
    ('deepseek',   'DeepSeek',           'https://platform.deepseek.com/api_keys',
     'https://api.deepseek.com/models', 'bearer'),
    ('grok',       'xAI Grok',           'https://console.x.ai',
     'https://api.x.ai/v1/models', 'bearer'),
    ('claude',     'Anthropic Claude',   'https://console.anthropic.com/settings/keys',
     'https://api.anthropic.com/v1/models', 'anthropic'),
    ('mistral',    'Mistral',            'https://console.mistral.ai/api-keys',
     'https://api.mistral.ai/v1/models', 'bearer'),
    # Not AI, but AI Search cannot work without TMDb (OMDb adds ratings).
    ('tmdb',       'TMDb API key',       'https://www.themoviedb.org/settings/api',
     'https://api.themoviedb.org/3/configuration', 'tmdb'),
    ('omdb',       'OMDb API key',       'https://www.omdbapi.com/apikey.aspx',
     'https://www.omdbapi.com/', 'omdb'),
)
_BY_ID = {p[0]: p for p in PROVIDERS}
AI_IDS = tuple(p[0] for p in PROVIDERS if p[0] not in ('tmdb', 'omdb'))


def setting_id(pid):
    return 'ai.%s_key' % pid


SETTING_KEYS = tuple(setting_id(p[0]) for p in PROVIDERS)


def label(pid):
    return _BY_ID[pid][1]


def master():
    return {p[0]: (control.setting(setting_id(p[0])) or '').strip() for p in PROVIDERS}


def authorized():
    return any(master().values())


def count():
    return sum(1 for v in master().values() if v)


class CheckError(Exception):
    pass


def check(pid, key):
    """Return (ok, message, reachable). reachable=False -> network problem, not a bad key."""
    _pid, _label, _help, url, style = _BY_ID[pid]
    headers = {'User-Agent': UA, 'Accept': 'application/json'}
    params = {}
    if style == 'bearer':
        headers['Authorization'] = 'Bearer %s' % key
    elif style == 'gemini':
        params['key'] = key
    elif style == 'anthropic':
        headers['x-api-key'] = key
        headers['anthropic-version'] = '2023-06-01'
    elif style == 'tmdb':
        if len(key) > 40:                       # v4 read access token
            headers['Authorization'] = 'Bearer %s' % key
        else:
            params['api_key'] = key
    elif style == 'omdb':
        params.update({'apikey': key, 'i': 'tt1375666'})
    if params:
        url += '?' + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read().decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            return False, 'Key rejected (%s)' % e.code, True
        if e.code == 429:
            return True, 'Key accepted (rate limit reached for now)', True
        return False, 'Server error %s' % e.code, False
    except Exception as e:
        log_utils.error('AI key check %s failed: %s' % (pid, e))
        return False, 'Could not reach the server', False
    if style == 'omdb':
        try:
            if json.loads(raw or '{}').get('Response') == 'False':
                return False, 'Key rejected', True
        except Exception:
            pass
    return True, 'Key works', True


class AI:

    def _notify(self, message):
        control.notification(ADDON_NAME, message, icon=ai_icon)

    def _kb(self, heading, default=''):
        kb = xbmc.Keyboard(default, heading, False)
        kb.doModal()
        if not kb.isConfirmed():
            return None
        return (kb.getText() or '').strip()

    def _key_entry(self, pid, current):
        """Phone entry when possible (API keys are long), else the remote keyboard."""
        name, help_url = label(pid), _BY_ID[pid][2]
        try:
            from acctmgr.modules.auth.remote_entry import RemoteKeyEntry
            if RemoteKeyEntry.available():
                pick = xbmcgui.Dialog().select('%s - how to enter it?' % name,
                                               ['Paste from my phone', 'Type with the remote'])
                if pick < 0:
                    return None
                if pick == 0:
                    res = RemoteKeyEntry(name, lambda v: (bool(v.strip()), 'Empty', None), icon=ai_icon,
                                         field_label='%s key' % name, help_url=help_url).run()
                    if res:
                        return (res.get('value') or '').strip()
        except Exception as e:
            log_utils.error('AI phone entry failed: %s' % e)
        return self._kb('%s key' % name, current)

    def _row(self, pid, m):
        state = '[COLOR FF3FD17A]set[/COLOR]' if m[pid] else '[COLOR FF8F9BA6]not set[/COLOR]'
        return '%s   [%s]' % (label(pid), state)

    def auth(self):
        """Pick a provider, enter and check its key. Returns True if anything changed."""
        changed = False
        while True:
            m = master()
            ids = [p[0] for p in PROVIDERS]
            rows = [self._row(pid, m) for pid in ids] + ['[B]Done[/B]']
            pick = xbmcgui.Dialog().select('AI servers - API keys', rows)
            if pick < 0 or pick == len(ids):
                break
            pid = ids[pick]
            if m[pid]:
                act = xbmcgui.Dialog().select(label(pid), ['Replace key', 'Remove key'])
                if act < 0:
                    continue
                if act == 1:
                    from acctmgr.modules.sync import ai_sync
                    ai_sync.Auth().revoke_one(pid)
                    control.setSetting(setting_id(pid), '')
                    self._notify('%s key removed' % label(pid))
                    changed = True
                    continue
            changed = self._auth_key(pid) or changed
        return changed

    def _auth_key(self, pid):
        key = self._key_entry(pid, control.setting(setting_id(pid)))
        if not key:
            return False
        progress = xbmcgui.DialogProgress()
        progress.create(ADDON_NAME, 'Checking the %s key ...' % label(pid))
        try:
            ok, msg, reachable = check(pid, key)
        finally:
            progress.close()
        if not ok:
            if reachable:
                xbmcgui.Dialog().ok(ADDON_NAME, '%s: %s' % (label(pid), msg))
                return False
            if not control.yesnoDialog('%s: %s.\nSave the key anyway?' % (label(pid), msg),
                                       ADDON_NAME, 'No', 'Yes'):
                return False
            msg = 'Saved without checking'
        control.setSetting(setting_id(pid), key)
        self._notify('%s: %s' % (label(pid), msg))
        return True

    def revoke_am(self):
        for k in SETTING_KEYS:
            control.setSetting(k, '')
