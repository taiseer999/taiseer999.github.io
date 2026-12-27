# -*- coding: utf-8 -*-
"""Push the AI server keys saved in the Account Manager to every installed add-on.

  key          AI Search          Najd Smart Subs   a4kSubtitles        TMDbH Gemini   SubDL.com
  gemini       gemini_key         gemini_key        -                   apikey         -
  groq         groq_key           groq_key          -                   -              -
  cerebras     cerebras_key       -                 -                   -              -
  openrouter   openrouter_key     openrouter_key    -                   -              -
  openai       openai_key         openai_key        general.ai_api_key  -              -
  deepseek     deepseek_key       deepseek_key      -                   -              -
  grok         grok_key           grok_key          -                   -              -
  claude       -                  claude_key        -                   -              -
  mistral      -                  mistral_key       -                   -              -
  tmdb         tmdb_key           -                 -                   -              TMDBApiKey
  omdb         omdb_key           -                 -                   -              -

Dex Hub: the AI keys go into its ai.json "services" (Gemini, Groq, OpenRouter,
OpenAI, DeepSeek, Grok, Claude, Mistral - via dexhub_sync) and the TMDb key
into its tmdb_api_key setting. Which service and model each Dex Hub feature
uses stays Dex Hub's choice.

Only the keys are written. Models, provider order and on/off switches stay as
each add-on has them - except a4kSubtitles, whose provider is set to OpenAI
(the only provider of its list the Account Manager holds) when the OpenAI key
is pushed.  Revoke clears a key only where it still holds the Account
Manager's value, so a key typed into an add-on by hand is left alone.
"""
import xbmc
import xbmcaddon
import xbmcvfs

from acctmgr.modules import log_utils
from acctmgr.modules.auth import ai
from acctmgr.modules.sync import dexhub_sync

translatePath = xbmcvfs.translatePath
exists = xbmcvfs.exists

AISEARCH = 'plugin.video.aisearch'
NAJD = 'service.subtitles.najdsmart'
A4K = 'service.subtitles.a4ksubtitles'
GEMINI = 'script.module.tmdbhelper.sync.gemini'
SUBDL = 'service.subtitles.subdl-com'

SUPPORTED = (
    ('AI Search', AISEARCH),
    ('Najd Smart Subtitles', NAJD),
    ('a4kSubtitles', A4K),
    ('TMDbHelper - Gemini', GEMINI),
    ('SubDL.com', SUBDL),
    ('Dex Hub', dexhub_sync.DEX),
)

# add-on -> {AM key id: add-on setting id}
MAP = {
    AISEARCH: {'gemini': 'gemini_key', 'groq': 'groq_key', 'cerebras': 'cerebras_key',
               'openrouter': 'openrouter_key', 'openai': 'openai_key', 'deepseek': 'deepseek_key',
               'grok': 'grok_key', 'tmdb': 'tmdb_key', 'omdb': 'omdb_key'},
    NAJD: {'gemini': 'gemini_key', 'groq': 'groq_key', 'openrouter': 'openrouter_key',
           'openai': 'openai_key', 'deepseek': 'deepseek_key', 'grok': 'grok_key',
           'claude': 'claude_key', 'mistral': 'mistral_key'},
    A4K: {'openai': 'general.ai_api_key'},
    GEMINI: {'gemini': 'apikey'},
    SUBDL: {'tmdb': 'TMDBApiKey'},
    dexhub_sync.DEX: {'tmdb': 'tmdb_api_key'},       # + ai.json (dexhub_sync)
}

# Shown on "Supported add-ons" / the viewer: which keys each add-on takes.
def keys_for(addon_id):
    keys = list(MAP[addon_id])
    if addon_id == dexhub_sync.DEX:
        keys = list(dexhub_sync.AI) + keys
    return [ai.label(k) for k in keys]


def installed(addon_id):
    return exists(translatePath('special://home/addons/%s/' % addon_id))


def _wanted(addon_id, m):
    w = {}
    if addon_id == GEMINI:                      # a key for TMDb Helper alone wins there (4.6.1)
        from acctmgr.modules.auth import tmdbh_only
        if 'gemini' in tmdbh_only.held():
            return w
    for am_key, sid in MAP[addon_id].items():
        if m.get(am_key):
            w[sid] = m[am_key]
    if addon_id == A4K and 'general.ai_api_key' in w:
        w['general.ai_provider'] = '0'          # 0 = OpenAI (a4k reads anything else as NexosAI)
    return w


class Auth:

    def ai_auth(self, force=True):
        m = ai.master()
        for name, addon_id in SUPPORTED:
            if not installed(addon_id):
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                for k, v in _wanted(addon_id, m).items():
                    if addon.getSetting(k) != v:
                        addon.setSetting(k, v)
                        xbmc.sleep(50)
            except Exception as e:
                log_utils.error('%s AI keys sync failed: %s' % (name, e))
        dexhub_sync.push_ai(m)
        from acctmgr.modules.sync import tmdb_skin_sync     # TMDb / OMDb key: TMDb Helper and MasterWork
        tmdb_skin_sync.push(force)

    def _clear(self, pids):
        m = ai.master()
        for name, addon_id in SUPPORTED:
            if not installed(addon_id):
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                for am_key, sid in MAP[addon_id].items():
                    if am_key in pids and m.get(am_key) and addon.getSetting(sid) == m[am_key]:
                        addon.setSetting(sid, '')
            except Exception as e:
                log_utils.error('%s AI keys revoke failed: %s' % (name, e))
        dexhub_sync.revoke_ai(m, pids)
        from acctmgr.modules.sync import tmdb_skin_sync
        tmdb_skin_sync.clear(tuple(p for p in pids if p in ('tmdb', 'omdb')))

    def revoke_one(self, pid):
        self._clear((pid,))

    def ai_revoke(self):
        self._clear(tuple(p[0] for p in ai.PROVIDERS))

    def status_lines(self):
        m = ai.master()
        lines = ['[B]Keys held by the Account Manager[/B]']
        for p in ai.PROVIDERS:
            lines.append('   %s:  %s' % (p[1], '[COLOR FF3FD17A]set[/COLOR]' if m[p[0]]
                                         else '[COLOR FF8F9BA6]-[/COLOR]'))
        lines.append('')
        lines.append('[B]Add-ons[/B]')
        for name, addon_id in SUPPORTED:
            if not installed(addon_id):
                lines.append('%s:  [COLOR FF8F9BA6]not installed[/COLOR]' % name)
                continue
            wanted = _wanted(addon_id, m)
            if addon_id == dexhub_sync.DEX:
                st = dexhub_sync.ai_status(m)
                if st is not None:
                    try:
                        bad = [k for k, v in wanted.items() if xbmcaddon.Addon(addon_id).getSetting(k) != v]
                    except Exception:
                        bad = list(wanted)
                    n = sum(1 for k in dexhub_sync.AI if m.get(k)) + len(wanted)
                    lines.append('%s:  %s' % (name, ('[COLOR FF3FD17A]synced (%d key%s)[/COLOR]' % (n, '' if n == 1 else 's'))
                                              if st and not bad else '[COLOR FFE05252]not synced[/COLOR]'))
                    continue
            if not wanted:
                lines.append('%s:  [COLOR FF8F9BA6]no key for it yet[/COLOR]  (%s)'
                             % (name, ', '.join(keys_for(addon_id))))
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                bad = [k for k, v in wanted.items() if addon.getSetting(k) != v]
            except Exception:
                bad = list(wanted)
            n = len([k for k in wanted if k != 'general.ai_provider'])
            lines.append('%s:  %s' % (name, ('[COLOR FF3FD17A]synced (%d key%s)[/COLOR]' % (n, '' if n == 1 else 's'))
                                      if not bad else '[COLOR FFE05252]not synced[/COLOR]'))
        return '\n'.join(lines)
