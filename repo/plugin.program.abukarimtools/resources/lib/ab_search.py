# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
ab_search.py - ABUKARIM TOOLS (3.4.48, EasyNews 4.7.16)

"Search All": one stream list collected from every supported video add-on,
in the style of Dex Hub's source browser (filter chips per add-on and per
quality, one row per release with the add-ons that found it).

How the streams are collected - each add-on scrapes with its own settings,
scrapers and debrid accounts, and plays with its own resolver:

  plugin://<add-on>/?mode=app_list_sources&request_id=<id>&media_type=...
      run through JSON-RPC Files.GetDirectory, one thread per add-on. The
      add-on scrapes with no window and saves its sorted results to
      addon_data/<add-on>/device_select/<id>.json (Fen Light's own
      device-select protocol; Red Light gets the same two modes from the
      "Search All bridge" patch, lucent_sources.SPECS['redlight_search']).
  RunPlugin(plugin://<add-on>/?mode=app_play_source&request_id=<id>&selected_index=N...)
      plays results[N] through that add-on (resolve + failover through the rest).

Started from TMDbHelper's player list ("AB Search All", players JSON injected
by the patcher) as plugin://plugin.program.abukarimtools/?mode=ab_search&...

4.6.32 - AIOStreams (plugin.video.aiostreams) joins the list while it is
installed and has a manifest URL. It has no device-select modes: AB Tools
asks the AIOStreams instance itself (the add-on's own manifest URL, timeout
and SSL settings, an "AIO..." User-Agent so every stream carries streamData)
and turns the streams into rows. Playing one writes the add-on's
last_streams.json and runs its own play_index, so the add-on resolves it
(proxy headers, subtitles, P2P handler) exactly like its own stream list.

4.7.13 - Dex Hub (plugin.video.dexhub) joins the list. The "Search All
bridge" patch (lucent_sources.SPECS['dexhub_search']) adds the same two modes
to its dispatcher (action=app_list_sources / app_play_source): Dex Hub asks
every one of its own stream add-ons with no window and saves the rows to
device_select/<id>.json; playing one runs Dex Hub's own play() on the row's
stream key (resolve, subtitles, resume, scrobbling), with the next rows as
fallbacks.

4.7.16 - EasyNews (plugin.video.easynewsx) joins the list while it is
installed and signed in. Like AIOStreams it has no device-select modes: AB
Tools searches EasyNews itself (members.easynews.com solr search, the same
request Fen Light's EasyNews scraper makes) with the add-on's own login -
the one Account Manager writes into it (general.username / general.password;
AM's own easynews.* login is copied over when the add-on has none yet).
Only files whose name starts with the title, then the year (or SxxEyy), are
kept. Playing one runs the add-on's own /play route through PlayMedia, so
EasyNews Video resolves it (CDN redirect, play history) like its own list.

4.6.13 - threads: every window call happens on the dialog's own thread (the
one in doModal). The four provider threads and the TMDb meta thread only
change data and post JSONRPC.NotifyAll; a Monitor created on the dialog
thread receives it there (Kodi runs Monitor and window callbacks on the
thread that created them, inside doModal's MakePendingCalls) and rebuilds
the list. kodi.log 2026-10-30 06:40 / 06:49 (macOS, Kodi 22): the window
stopped responding right after the last add-on's results were drawn from a
worker thread - the same class of freeze as 3.4.23 (window calls from a
background thread).

4.8.6 - a pick that does not play brings the results back. After a pick the
script waits: playback starting ends Search All; the add-on giving up (no
link resolved, its "Searching for streams" / resume screen closed with Back
or Cancel, nothing left on screen) opens the same results again - same
search, tab, filters and the row that was picked. Only Back in Search All's
own window ends the search.

4.11.0 - Usenet (usenet_stream.py) joins the list once Mods > "Search All:
Usenet" has a news server and a Newznab indexer: the indexers are searched by
IMDb / TVDb id and a pick streams the NZB straight from the news server
through AB Tools' local NZB server - no debrid, no download. AIOStreams
"nzbUrl" streams (its Newznab / Prowlarr / NZBHydra built-ins with no
streaming service) are kept too and played the same way.
"""
import gc
import json
import os
import re
import threading
import time
from urllib.parse import urlencode

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T as _T_kodi

# 4.12.90: T() asks Kodi (getLocalizedString) on every call - ~10 calls a card
# in _stream_specs, each one giving up Python's lock to the busy search
# threads and waiting to get it back. The strings do not change while
# Search All is open.
_T_CACHE = {}


def T(string_id):
    s = _T_CACHE.get(string_id)
    if s is None:
        s = _T_CACHE[string_id] = _T_kodi(string_id)
    return s

ADDON_ID = 'plugin.program.abukarimtools'
ADDON_PATH = xbmcvfs.translatePath('special://home/addons/%s/' % ADDON_ID)
MEDIA = 'special://home/addons/%s/resources/lucent/media/' % ADDON_ID
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')

# (key, add-on id, name, tag) in play priority order; key picks the colour in ab_search.xml
ADDONS = (('rl', 'plugin.video.redlight', 'Red Light', 'RL'),
          ('fl', 'plugin.video.fenlight', 'Fen Light', 'FL'),
          ('umb', 'plugin.video.umbrella', 'Umbrella', 'UM'),
          ('pov', 'plugin.video.pov', 'POV', 'POV'),
          ('bpov', 'plugin.video.betterpov', 'BetterPOV', 'BPOV'),   # 4.12.124: POV fork
          ('aio', 'plugin.video.aiostreams', 'AIOStreams', 'AIO'),
          ('dex', 'plugin.video.dexhub', 'Dex Hub', 'DEX'),
          ('al', 'plugin.video.arablite', 'ArabLite', 'AL'),   # 4.12.163: its own device-select modes
          ('en', 'plugin.video.easynewsx', 'EasyNews', 'EN'),
          ('nn', '', 'Usenet', 'NN'),            # 4.11.0: NZBs streamed over NNTP (usenet_stream.py)
          ('loc', '', 'My folders', 'MY'))   # 4.10.0: local / SMB / NFS folders (local_folders.py)
_MODULES = os.path.join('resources', 'lib', 'modules')
# file that carries the device-select modes (relative to the add-on), and the text that proves it
_SUPPORT = {'fl': (os.path.join(_MODULES, 'router.py'), 'app_list_sources'),
            'rl': (os.path.join(_MODULES, 'router.py'), 'abk_device_select'),
            'umb': (os.path.join(_MODULES, 'router.py'), 'abk_device_select'),
            'pov': (os.path.join(_MODULES, 'entry.py'), 'abk_device_select'),
            'bpov': (os.path.join(_MODULES, 'entry.py'), 'abk_device_select'),
            'dex': (os.path.join('resources', 'lib', 'plugin.py'), 'abk_dexhub_search'),
            'al': ('default.py', 'app_list_sources')}          # ArabLite 2.5.1+: native, no bridge
# Search All bridge patch (lucent_sources.SPECS) per add-on; Fen Light has the modes natively
_BRIDGE = {'rl': 'redlight_search', 'umb': 'umbrella_search', 'pov': 'pov_search',
           'bpov': 'betterpov_search', 'dex': 'dexhub_search'}

LIST, CHIPS = 2000, 2300
# 4.10.6: source grid under the plot (Fen Light+ style), 3 x 7 chips - keep in
# step with tools/gen_lucent.py AB_SRC_*
SRC_GRID, _SRC_SLOTS = 2500, 21
# 4.6.7: expanded view - the same streams over the whole page (two columns)
LIST_X, CHIPS_X = 2002, 2310
VIEW_BTN, VIEW_BTN_X = 2400, 2410
FILTER_BTN, FILTER_BTN_X = 2420, 2430     # 4.12.116: Filter in the panel header (was the last chip)
_VIEW_FILE = os.path.join(_DATA, ADDON_ID, 'ab_search_view.json')
_QUALITIES = ('4K', '1080P', '720P', 'SD')
_QRANK = {'4K': 0, '1080P': 1, '720P': 2, 'SD': 3}
_ACTION_BACK = (9, 10, 92, 216, 247, 257, 275, 61467, 61448)
_ACTION_MENU = (101, 117)            # long press / context menu: "Play with ..."
_ACTION_RIGHT = 2                    # RIGHT on the stream list: filter menu
_SCRAPE_TIMEOUT = 240                # a listing that never answers stops counting after this


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools Search All] %s' % msg, level)


# ───────────────────────── Glass theme helper (shared) ─────────────────────────

_THEME = []


def _theme():
    """resources/lucent/lucent_theme.py - the helper the add-ons' Glass windows use
    (badges, resolution flags, service icons, title/meta properties)."""
    if not _THEME:
        mod = None
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                'abk_lucent_theme', os.path.join(ADDON_PATH, 'resources', 'lucent', 'lucent_theme.py'))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except Exception as e:
            _log('theme helper failed: %s' % e, xbmc.LOGWARNING)
        _THEME.append(mod)
    return _THEME[0]


# ───────────────────────── add-ons ─────────────────────────

def _addon_dir(aid):
    return xbmcvfs.translatePath('special://home/addons/%s/' % aid)


def _supported(key, aid):
    if key == 'aio':                        # no bridge: needs only its manifest URL
        return bool(_aio_manifest())
    if key == 'en':                         # no bridge: needs only the EasyNews login
        return all(_en_login())
    if key == 'loc':                        # 4.10.0: no add-on, only the folder list
        from resources.lib import local_folders
        return local_folders.configured()
    if key == 'nn':                         # 4.11.0: a news server and an indexer
        from resources.lib import usenet_stream
        ok = usenet_stream.configured()
        if not ok:                          # 4.11.4: say why it is not searched
            _log('Usenet: not searched - needs a news server AND a Newznab indexer '
                 '(Mods > Search All: Usenet): %d server(s), %d indexer(s)'
                 % (len(usenet_stream.providers()), len(usenet_stream.indexers())))
        return ok
    try:
        rel, mark = _SUPPORT[key]
        with open(os.path.join(_addon_dir(aid), rel), 'r', encoding='utf-8', errors='replace') as f:
            return mark in f.read()
    except Exception:
        return False


def _ensure_bridge(key, aid):
    """Bridge missing (add-on just installed / updated): add it now."""
    if key not in _BRIDGE or _supported(key, aid):
        return
    try:
        from resources.lib import lucent_sources
        ok, msg = lucent_sources.apply(_addon_dir(aid), _BRIDGE[key])
        _log('bridge: %s' % msg)
    except Exception as e:
        _log('bridge failed: %s' % e, xbmc.LOGWARNING)


def available_addons():
    """[(key, aid, name, tag, supported)] for the installed add-ons."""
    out = []
    for key, aid, name, tag in ADDONS:
        if key == 'loc':                    # 4.10.0: listed once folders are set
            if _supported(key, aid):
                # 4.10.2: one folder shows under its own (renamable) name
                from resources.lib import local_folders
                out.append((key, aid, local_folders.display_name(), tag, True))
            continue
        if key == 'nn':                     # 4.11.0: listed once a server + an indexer are set
            if _supported(key, aid):
                out.append((key, aid, name, tag, True))
            continue
        if not xbmc.getCondVisibility('System.HasAddon(%s)' % aid):
            continue
        _ensure_bridge(key, aid)
        out.append((key, aid, name, tag, _supported(key, aid)))
    return out


# ───────────────────────── collecting ─────────────────────────

class Session(object):
    def __init__(self, media, addons):
        self.media = media
        self.rid = 'abs%d' % int(time.time() * 1000)
        self.addons = addons
        self.lock = threading.Lock()
        self.started = time.time()
        self.state = {}
        for key, aid, name, tag, ok in addons:
            self.state[key] = {'state': 'searching' if ok else 'unsupported', 'results': [], 'took': 0}
        self.listener = None
        self.closed = False
        self.threads = []          # 4.7.44: joined before the script ends
        self.started_threads = False

    def request_id(self, key):
        return '%s_%s' % (self.rid, key)

    def url(self, key, aid, kind, index=None):
        """plugin:// URL of an add-on's list ('list') or play ('play') mode."""
        m = self.media
        if key == 'umb':
            m = getattr(self, 'umb_media', None) or m
        elif key == 'dex':
            m = getattr(self, 'dex_media', None) or m
        elif key == 'al':
            m = getattr(self, 'al_media', None) or m
        mode = 'app_list_sources' if kind == 'list' else 'app_play_source'
        if key == 'dex':                    # Dex Hub: action=..., IMDb id (show id for episodes) for its add-ons
            params = {'action': mode}
            if kind == 'list':
                params.update({'media_type': m['media_type'], 'tmdb_id': m['tmdb_id'], 'imdb_id': m.get('imdb', ''),
                               'tvdb_id': m.get('tvdb', ''),
                               'title': m.get('tvshowtitle') if m['media_type'] == 'episode' else m.get('title', '')})
                if m['media_type'] == 'episode':
                    params.update({'season': m['season'], 'episode': m['episode']})
        elif key == 'al':                     # 4.12.163 ArabLite: action=..., ids + English and own-language title
            params = {'action': mode}
            if kind == 'list':
                ep = m['media_type'] == 'episode'
                params.update({'media_type': m['media_type'], 'tmdb_id': m['tmdb_id'], 'imdb_id': m.get('imdb', ''),
                               'title': (m.get('tvshowtitle') if ep else m.get('title')) or '',
                               'alt_title': (self.media.get('tvshowtitle') if ep else self.media.get('title')) or '',
                               'year': m.get('year', '')})
                if ep:
                    params.update({'season': m['season'], 'episode': m['episode']})
        elif key == 'umb':                    # Umbrella: action=..., needs the names and the other ids
            params = {'action': mode, 'title': m.get('title', ''), 'year': m.get('year', ''),
                      'imdb': m.get('imdb', ''), 'tmdb': m['tmdb_id'], 'tvdb': m.get('tvdb', ''),
                      'premiered': m.get('premiered', '')}
            if m['media_type'] == 'episode':
                params.update({'tvshowtitle': m.get('tvshowtitle', ''), 'season': m['season'], 'episode': m['episode']})
        else:
            params = {'mode': mode, 'media_type': m['media_type'], 'tmdb_id': m['tmdb_id']}
            if m['media_type'] == 'episode':
                params.update({'season': m['season'], 'episode': m['episode']})
            if kind == 'list':
                params.update({'autoplay': 'false', 'prescrape': 'false'})
        params['request_id'] = self.request_id(key)
        if index is not None:
            params['selected_index'] = index
        return 'plugin://%s/?%s' % (aid, urlencode(params))

    def start(self):
        for key, aid, name, tag, ok in self.addons:
            if ok:
                t = threading.Thread(target=self._run, args=(key, aid, name), name='abs_' + key)
                self.threads.append(t)
                t.start()

    def done(self):
        return all(s['state'] != 'searching' for s in self.state.values())

    def _run(self, key, aid, name):
        if key == 'aio':
            return self._run_aio(name)
        if key == 'en':
            return self._run_en(name)
        if key == 'loc':
            return self._run_loc(name)
        if key == 'nn':
            return self._run_nn(name)
        rid = self.request_id(key)
        if key == 'umb':
            self.umb_media = _english_names(self.media)
        elif key == 'dex':
            self.dex_media = _english_names(self.media)
        elif key == 'al':
            self.al_media = _english_names(self.media)
        url = self.url(key, aid, 'list')
        path = os.path.join(_DATA, aid, 'device_select', '%s.json' % rid)
        t0 = time.time()
        _log('%s: %s' % (name, url))
        answer = ''
        try:
            answer = xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory',
                'params': {'directory': url, 'media': 'files'}}))
        except Exception as e:
            answer = str(e)
        results, found = [], False
        for _ in range(10):                    # the file is written just before the listing ends
            if os.path.isfile(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        results = json.load(f)
                    found = True
                    break
                except Exception:
                    pass
            xbmc.sleep(200)
        took = time.time() - t0
        if not found:
            _log('%s: no result file after %.1fs - %s' % (name, took, (answer or '')[:300]), xbmc.LOGWARNING)
        else:
            _log('%s: %d sources in %.1fs' % (name, len(results), took))
        with self.lock:
            self.state[key] = {'state': 'done' if found else 'failed', 'results': results if isinstance(results, list) else [],
                               'took': took}
        listener = self.listener
        if listener and not self.closed:
            try:
                listener()
            except Exception as e:
                _log('update failed: %s' % e, xbmc.LOGWARNING)


    def _run_aio(self, name):
        t0 = time.time()
        self.aio_media = _english_names(self.media)     # IMDb id (show id for episodes)
        results, raw, found = [], [], False
        try:
            raw, vid, type_ = _aio_streams(self.aio_media)
            results = [_aio_item(st) for st in raw]
            self.aio_play = {'type': type_, 'id': vid, 'streams': raw,
                             'title': self.aio_media.get('tvshowtitle') or self.aio_media.get('title') or ''}
            found = True
            _log('%s: %d sources in %.1fs' % (name, len(results), time.time() - t0))
        except Exception as e:
            _log('%s: failed after %.1fs - %s' % (name, time.time() - t0, e), xbmc.LOGWARNING)
        with self.lock:
            self.state['aio'] = {'state': 'done' if found else 'failed', 'results': results,
                                 'took': time.time() - t0}
        listener = self.listener
        if listener and not self.closed:
            try:
                listener()
            except Exception as e:
                _log('update failed: %s' % e, xbmc.LOGWARNING)


    def _run_en(self, name):
        t0 = time.time()
        self.en_media = _english_names(self.media)      # English title + year for the search
        results, found = [], False
        try:
            results = _en_search(self.en_media)
            found = True
            _log('%s: %d sources in %.1fs' % (name, len(results), time.time() - t0))
        except Exception as e:
            _log('%s: failed after %.1fs - %s' % (name, time.time() - t0, e), xbmc.LOGWARNING)
        with self.lock:
            self.state['en'] = {'state': 'done' if found else 'failed', 'results': results,
                                'took': time.time() - t0}
        listener = self.listener
        if listener and not self.closed:
            try:
                listener()
            except Exception as e:
                _log('update failed: %s' % e, xbmc.LOGWARNING)


    def _run_loc(self, name):
        """4.10.0: My folders - the file index of each folder, EasyNews' title match."""
        t0 = time.time()
        results, found = [], False
        try:
            from resources.lib import local_folders
            media = dict(self.media)
            if any('\u0600' <= ch <= '\u06ff' for ch in (media.get('tvshowtitle') or media.get('title') or '')):
                media = _english_names(self.media)      # Arabic UI: file names are English
            results = local_folders.search(media, _en_words, _en_match)
            found = True
            _log('%s: %d sources in %.1fs' % (name, len(results), time.time() - t0))
        except Exception as e:
            _log('%s: failed after %.1fs - %s' % (name, time.time() - t0, e), xbmc.LOGWARNING)
        with self.lock:
            self.state['loc'] = {'state': 'done' if found else 'failed', 'results': results,
                                 'took': time.time() - t0}
        listener = self.listener
        if listener and not self.closed:
            try:
                listener()
            except Exception as e:
                _log('update failed: %s' % e, xbmc.LOGWARNING)


    def _run_nn(self, name):
        """4.11.0: Usenet - the Newznab indexers, English title and the ids."""
        t0 = time.time()
        results, found = [], False
        try:
            from resources.lib import usenet_stream
            results = usenet_stream.search(_english_names(self.media), _en_words, _en_match)
            found = True
            _log('%s: %d sources in %.1fs' % (name, len(results), time.time() - t0))
        except Exception as e:
            _log('%s: failed after %.1fs - %s' % (name, time.time() - t0, e), xbmc.LOGWARNING)
        with self.lock:
            self.state['nn'] = {'state': 'done' if found else 'failed', 'results': results,
                                'took': time.time() - t0}
        listener = self.listener
        if listener and not self.closed:
            try:
                listener()
            except Exception as e:
                _log('update failed: %s' % e, xbmc.LOGWARNING)


# ───────────────────────── EasyNews ─────────────────────────
# plugin.video.easynewsx keeps its login in general.username / .password;
# Account Manager (built into AB Wizard 4.3.0+, before that script.module.acctmgr; easynews_sync "Easynews Video")
# writes it there. The search is members.easynews.com's solr search with the
# parameters Fen Light's EasyNews scraper uses (relevance order, video files
# only, spam filter); every row carries the members /dl/ link that the
# add-on's /play route resolves.

_EN_ID = 'plugin.video.easynewsx'
_EN_AM = ('plugin.program.ABUKARIMwizard', 'script.module.acctmgr')   # AB Wizard 4.3.0+ first, retired AM as fallback
_EN_SEARCH = 'https://members.easynews.com/2.0/search/solr-search/advanced'
_EN_EXT = ('mkv', 'mp4', 'avi', 'm4v', 'ts', 'm2ts', 'mts', 'mov', 'wmv', 'webm', 'mpg', 'mpeg', 'divx', 'xvid', 'flv',
           'vob', 'iso')
_EN_PARAMS = {'st': 'adv', 'sb': 1, 'fex': ', '.join(_EN_EXT), 'fty[]': 'VIDEO', 'spamf': 1, 'u': 1, 'gx': 1,
              'pno': 1, 'sS': 3, 's1': 'relevance', 's1d': '-', 's2': 'dsize', 's2d': '-', 'pby': 250, 'safeO': 0}
_EN_JUNK = re.compile(r'(?<![a-z])(sample|trailer|teaser|featurette|extras?|behind[ ._-]the[ ._-]scenes)(?![a-z])', re.I)
_EN_WORD = re.compile(r'[a-z0-9]+')


def _en_addon(aid=_EN_ID):
    from resources.lib import paths
    if not paths.has_addon(aid):
        raise RuntimeError('%s not installed' % aid)
    import xbmcaddon
    return xbmcaddon.Addon(aid)


def _en_login():
    """(username, password) EasyNews Video uses. When it has none yet but Account
    Manager holds an EasyNews login, AM's login is written into the add-on first
    (the same keys AM's own Easynews sync writes)."""
    try:
        addon = _en_addon()
        user = (addon.getSetting('general.username') or '').strip()
        pwd = addon.getSetting('general.password') or ''
    except Exception:
        return '', ''
    if user and pwd:
        return user, pwd
    am_user = am_pwd = ''
    for am_id in _EN_AM:
        try:
            am = _en_addon(am_id)
            am_user = (am.getSetting('easynews.username') or '').strip()
            am_pwd = am.getSetting('easynews.password') or ''
        except Exception:
            am_user = am_pwd = ''
        if am_user and am_pwd:
            break
    if am_user and am_pwd:
        try:
            addon.setSetting('general.username', am_user)
            addon.setSetting('general.password', am_pwd)
            _log('EasyNews: login copied from Account Manager')
        except Exception as e:
            _log('EasyNews: login not copied from Account Manager: %s' % e, xbmc.LOGWARNING)
        return am_user, am_pwd
    return user, pwd


def en_sync_from_am():
    """Add-on Portal, after an install: give EasyNews Video the AM login now."""
    try:
        if xbmc.getCondVisibility('System.HasAddon(%s)' % _EN_ID):
            _en_login()
    except Exception as e:
        _log('EasyNews: login sync failed: %s' % e, xbmc.LOGWARNING)


def _en_words(text):
    t = str(text or '').lower().replace('&', ' and ').replace("'", '').replace('’', '')
    return _EN_WORD.findall(t)


def _en_query(media):
    """(search text, title words, year, season, episode)."""
    ep = media['media_type'] == 'episode'
    title = (media.get('tvshowtitle') if ep else media.get('title')) or media.get('title') or ''
    words = _en_words(title)
    if not words:
        raise ValueError('no title')
    year = str(media.get('year') or '')[:4]
    if ep:
        season, episode = int(media['season']), int(media['episode'])
        return '%s S%02dE%02d' % (' '.join(words), season, episode), words, year, season, episode
    return ('%s %s' % (' '.join(words), year)).strip(), words, year, None, None


def _en_match(name, words, year, season, episode):
    """The file name starts with the title, then the year (movies) or SxxEyy."""
    fw = _en_words(name)
    if fw[:1] == ['the'] and words[:1] != ['the']:
        fw = fw[1:]
    if words[:1] == ['the'] and fw[:1] != ['the']:
        words = words[1:]
    if fw[:len(words)] != words:
        return False
    rest = fw[len(words):]
    if season is None:
        if not year.isdigit():
            return True
        ys = {str(int(year) + d) for d in (-1, 0, 1)}
        return any(w in ys for w in rest[:3])
    if year.isdigit() and rest[:1] and rest[0].isdigit() and len(rest[0]) == 4:
        rest = rest[1:]                                   # "Show 2019 S01E02"
    for w in rest[:3]:
        m = re.match(r'^s(\d{1,2})e(\d{1,3})(?:e\d{1,3})*$', w)
        if m and int(m.group(1)) == season and int(m.group(2)) == episode:
            return True
        m = re.match(r'^(\d{1,2})x(\d{1,3})$', w)
        if m and int(m.group(1)) == season and int(m.group(2)) == episode:
            return True
    return False


def _en_quality(width, name):
    m = _AIO_RES.search(re.sub(r'[._]', ' ', name or ''))
    if m:
        q = m.group(1).upper()
        if q in ('4K', 'UHD', '2160P'):
            return '4K'
        return 'SD' if q in ('576P', '480P', '360P') else q
    try:
        width = int(width or 0)
    except (TypeError, ValueError):
        width = 0
    if width > 1920:
        return '4K'
    if width > 1280:
        return '1080P'
    if width > 720:
        return '720P'
    return 'SD'


def _en_rows(data, words, year, season, episode, no_erotica=False):
    """EasyNews solr answer -> Fen Light style rows (+ 'abk_en' for the /play route)."""
    from urllib.parse import quote
    farm, port = data.get('dlFarm'), data.get('dlPort')
    out, seen = [], set()
    min_secs = 300 if season is not None else 1200        # leave samples / clips out
    for f in data.get('data') or []:
        try:
            if not isinstance(f, dict):
                continue
            if str(f.get('type') or 'VIDEO').upper() != 'VIDEO' or f.get('virus') or f.get('passwd'):
                continue
            post_hash, name, ext = str(f['0']), str(f['10']), str(f['11'])
            if ext.lstrip('.').lower() not in _EN_EXT:
                continue
            if no_erotica and 'erotica' in str(f.get('9') or ''):
                continue
            if _EN_JUNK.search(name) or not _en_match(name, words, year, season, episode):
                continue
            try:
                secs = int(float(f.get('runtime') or 0))
            except (TypeError, ValueError):
                secs = 0
            if 0 < secs < min_secs:
                continue
            try:
                gb = round(float(f.get('rawSize') or 0) / 1073741824.0, 2)
            except (TypeError, ValueError):
                gb = 0.0
            key = (name.lower(), gb)
            if key in seen:
                continue
            seen.add(key)
            path = quote('%s%s/%s%s' % (post_hash, ext, name, ext))
            if farm and port:
                dl = 'https://members.easynews.com/dl/%s/%s/%s' % (farm, port, path)
            else:
                dl = 'https://members.easynews.com/dl/' + path
            langs = f.get('alangs') or []
            if isinstance(langs, str):
                langs = [langs]
            info = [ext.lstrip('.').upper()] + [str(x).upper() for x in langs[:3] if x]
            if _has_arabic(langs):              # 5.2.55: also when it is the 4th track or later
                info.append('AUD-AR')
            if _has_arabic(f.get('slangs')):
                info.append('SUB-AR')
            display = re.sub(r'[._]+', ' ', name).strip()
            out.append({'name': name + ext, 'display_name': display, 'quality': _en_quality(f.get('width'), name),
                        'size': gb, 'size_label': ('%.2f GB' % gb) if gb else '',
                        'scrape_provider': 'easynews', 'source': 'easynews', 'debrid': '',
                        'extraInfo': ' | '.join(info),
                        'abk_en': {'video': dl, 'title': display, 'runtime': str(secs),
                                   'thumb': 'https://th.easynews.com/thumbnails-%s/pr-%s.jpg' % (
                                       post_hash[0:3], post_hash[:41]),
                                   'newsgroups': str(f.get('9') or '').strip()}})
        except Exception as e:
            _log('EasyNews: row skipped: %s' % e, xbmc.LOGDEBUG)
    return out


def _en_search(media):
    """EasyNews files for the media (signed in with the add-on's own login)."""
    import base64
    import urllib.request
    from urllib.parse import quote
    user, pwd = _en_login()
    if not (user and pwd):
        raise ValueError('not signed in')
    text, words, year, season, episode = _en_query(media)
    url = _EN_SEARCH + '?' + urlencode(dict(_EN_PARAMS, gps=text))
    auth = base64.b64encode(('%s:%s' % (user, pwd)).encode('utf-8')).decode('ascii')
    try:
        addon = _en_addon()
        version = addon.getAddonInfo('version') or ''
        no_erotica = (addon.getSetting('general.newsgroup_exclusions.erotica') or '').lower() == 'true'
    except Exception:
        version, no_erotica = '', False
    req = urllib.request.Request(url, headers={
        'Authorization': 'Basic ' + auth, 'Accept': 'application/json',
        'Cookie': 'chickenlicker=%s%%3A%s' % (quote(user, safe=''), quote(pwd, safe='')),
        'User-Agent': '%s %s' % (_EN_ID, version)})
    _log('EasyNews: search "%s"' % text)
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode('utf-8', 'replace'))
    if not isinstance(data, dict):
        raise ValueError('unexpected answer')
    out = _en_rows(data, words, year, season, episode, no_erotica)
    _log('EasyNews: %d of %d files match' % (len(out), len(data.get('data') or [])))
    return out


def _en_play(session, index):
    """Hand the picked file to plugin.video.easynewsx (its /play route)."""
    with session.lock:
        results = list(session.state.get('en', {}).get('results') or [])
    if not (0 <= index < len(results)):
        return
    play = {k: v for k, v in (results[index].get('abk_en') or {}).items() if v and v != '0'}
    if not play.get('video'):
        return
    url = 'plugin://%s/play?%s' % (_EN_ID, urlencode(play))
    _log('play: plugin://%s/play (%s)' % (_EN_ID, play.get('title', '')))
    xbmc.executebuiltin('PlayMedia(%s)' % url)
    return True


# ───────────────────────── AIOStreams ─────────────────────────
# Same requests as plugin.video.aiostreams resources/lib/api.py (Stremio
# protocol at <host>/stremio/<uuid>/<password>/...), read with the add-on's
# own settings. Streams it cannot play (errors, statistics, usenet/archive,
# P2P without a handler) are left out exactly as the add-on does.

_AIO_ID = 'plugin.video.aiostreams'
_AIO_SVC = {'realdebrid': 'Real-Debrid', 'alldebrid': 'AllDebrid', 'premiumize': 'Premiumize',
            'torbox': 'TorBox', 'offcloud': 'Offcloud', 'easynews': 'Easynews', 'easydebrid': 'EasyDebrid',
            'debridlink': 'Debrid-Link', 'debrider': 'Debrider', 'putio': 'Put.io', 'pikpak': 'PikPak',
            'seedr': 'Seedr'}
_AIO_RES = re.compile(r'\b(2160p|4k|uhd|1440p|1080p|720p|576p|480p|360p)\b', re.I)


def _aio_addon():
    import xbmcaddon
    return xbmcaddon.Addon(_AIO_ID)


def _aio_manifest():
    try:
        return (_aio_addon().getSetting('manifest_url') or '').strip()
    except Exception:
        return ''


def _aio_int(addon, key, default):
    try:
        return int(addon.getSetting(key) or default)
    except (TypeError, ValueError):
        return default


def _aio_base(url):
    """(base, query) like the add-on's normalise_manifest_url."""
    from urllib.parse import urlsplit, urlunsplit
    if url.startswith('stremio://'):
        url = 'https://' + url[len('stremio://'):]
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    parts = urlsplit(url)
    path = parts.path.rstrip('/')
    for suffix in ('/manifest.json', '/configure'):
        if path.endswith(suffix):
            path = path[:-len(suffix)]
            break
    if '/stremio/' not in path + '/':
        raise ValueError('not an AIOStreams manifest URL')
    return urlunsplit((parts.scheme, parts.netloc, path, '', '')), parts.query


def _aio_streams(media):
    """(playable raw streams, video id, stremio type) for the media."""
    import ssl
    import urllib.request
    from urllib.parse import quote
    imdb = media.get('imdb') or ''
    if not str(imdb).startswith('tt'):
        raise ValueError('no IMDb id')
    if media['media_type'] == 'episode':
        type_, vid = 'series', '%s:%s:%s' % (imdb, int(media['season']), int(media['episode']))
    else:
        type_, vid = 'movie', imdb
    addon = _aio_addon()
    base, query = _aio_base(_aio_manifest())
    url = '%s/stream/%s/%s.json' % (base, type_, quote(vid, safe=''))
    if query:
        url += '?' + query
    ctx = ssl.create_default_context()
    if (addon.getSetting('insecure_ssl') or '').lower() == 'true':
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    version = addon.getAddonInfo('version') or '1.0.0'
    req = urllib.request.Request(url, headers={'User-Agent': 'AIOStreams-Kodi/%s (Kodi)' % version,
                                               'Accept': 'application/json'})
    timeout = max(10, min(_aio_int(addon, 'timeout', 60), _SCRAPE_TIMEOUT))
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        data = json.loads(r.read().decode('utf-8'))
    streams = (data.get('streams') or []) if isinstance(data, dict) else []
    p2p = _aio_int(addon, 'p2p_handler', 0) > 0
    try:                                    # 4.11.0: nzbUrl streams play through usenet_stream
        from resources.lib import usenet_stream
        nzb_ok = usenet_stream.can_play()
    except Exception:
        nzb_ok = False
    out = []
    for st in streams:
        if not isinstance(st, dict):
            continue
        sd = st.get('streamData') or {}
        if sd.get('type') in ('error', 'statistic'):
            continue
        if st.get('url') or (p2p and st.get('infoHash')):
            out.append(st)
        elif st.get('nzbUrl') and (nzb_ok or st.get('servers')):
            out.append(st)
    return out, vid, type_


def _aio_gb(st):
    sd = st.get('streamData') or {}
    try:
        return float(sd.get('size') or (st.get('behaviorHints') or {}).get('videoSize') or 0) / 1073741824.0
    except (TypeError, ValueError):
        return 0.0


def _has_arabic(langs):
    """True when a language list (names or codes) holds Arabic."""
    if isinstance(langs, str):
        langs = re.split(r'[,|/;]', langs)
    return any(str(x).strip().lower() in ('ar', 'ara', 'arabic') or str(x).strip().lower().startswith('ar-')
               for x in (langs if isinstance(langs, (list, tuple)) else ()))


def _aio_item(st):
    """An AIOStreams stream as a Fen Light style result row."""
    sd = st.get('streamData') or {}
    pf = sd.get('parsedFile') or {}
    hints = st.get('behaviorHints') or {}
    name = sd.get('filename') or hints.get('filename') or ''
    if not name:
        lines = [ln.strip() for ln in str(st.get('description') or st.get('title') or '').splitlines() if ln.strip()]
        name = lines[0] if lines else _clean(st.get('name')).replace('\n', ' ')
    res = str(pf.get('resolution') or '').strip()
    if not res:
        m = _AIO_RES.search('%s %s' % (name, st.get('name') or ''))
        res = m.group(1) if m else 'SD'
    res = res.upper()
    if res in ('4K', 'UHD', '2160P'):
        res = '4K'
    elif res in ('576P', '480P', '360P'):
        res = 'SD'
    gb = _aio_gb(st)
    svc = sd.get('service') or {}
    sid = str(svc.get('id') or '')
    info = []
    for part in (list(pf.get('visualTags') or []) + [pf.get('encode')] + list(pf.get('audioTags') or [])
                 + list(pf.get('audioChannels') or []) + str(pf.get('quality') or '').split()):
        if part and str(part) not in info:
            info.append(str(part))
    # 5.2.55: Arabic audio / subtitles as AIOStreams parsed them
    for key, tag in (('languages', 'AUD-AR'), ('subtitles', 'SUB-AR')):
        if _has_arabic(pf.get(key)):
            info.append(tag)
    item = {'name': name, 'display_name': name, 'quality': res, 'size': gb,
            'size_label': ('%.2f GB' % gb) if gb else '', 'scrape_provider': 'external',
            'debrid': _AIO_SVC.get(sid, sid.title()) if sid else ('P2P' if st.get('infoHash') else
                                                                  ('Usenet' if st.get('nzbUrl') else '')),
            'source': sd.get('addon') or 'AIOStreams', 'extraInfo': ' | '.join(info),
            'hash': st.get('infoHash') or (sd.get('torrent') or {}).get('infoHash') or ''}
    if sid and svc.get('cached') is False:
        item['cache_provider'] = 'Uncached'
    if st.get('nzbUrl'):                    # 4.12.74: where the NZB came from (the indexer)
        try:
            from resources.lib import usenet_stream
            src = _clean(sd.get('indexer') or '') or _clean(sd.get('addon') or '')
            if src:
                item['abk_site'] = usenet_stream.nice_name(src)
            if not sid:                     # 4.12.75: played here - the news server it streams from
                item['abk_nn_server'] = usenet_stream.server_label(st.get('servers'))
        except Exception:
            pass
    if pf.get('seasonPack') or (pf.get('seasons') and not pf.get('episodes')):
        item['package'] = True
    return item


def _aio_play(session, index):
    """Hand the picked stream to plugin.video.aiostreams (its play_index)."""
    data = getattr(session, 'aio_play', None)
    if not data:
        return
    streams = data.get('streams') or []
    st = streams[index] if 0 <= index < len(streams) else {}
    if st.get('nzbUrl') and not st.get('url'):      # 4.11.0: an NZB - streamed here over NNTP
        from resources.lib import usenet_stream
        hints = st.get('behaviorHints') or {}
        title = (st.get('streamData') or {}).get('filename') or hints.get('filename') or ''
        return usenet_stream.play_nzb(st['nzbUrl'], session.media, title, st.get('servers'))
    # 4.12.42: the film's own metadata (TMDb plot, title, art, ids) for the
    # played item - without it AIOStreams used the release card (with emoji,
    # boxes in Kodi's fonts) as the plot the OSD shows. AIOStreams 1.4.2+
    # reads 'meta'; older versions ignore it.
    data = dict(data)
    try:
        pub = json.loads(xbmcgui.Window(10000).getProperty('abk.search.meta') or '{}')
        if pub.get('rid') == getattr(session, 'rid', None):
            meta = {k: v for k, v in pub.items() if k not in ('rid', 'runtime') and v}
            media = getattr(session, 'media', None) or {}
            for k in ('tmdb_id', 'imdb', 'tvdb', 'media_type', 'season', 'episode'):
                if media.get(k) and k not in meta:
                    meta[k] = media[k]
            if pub.get('runtime'):
                meta['runtime'] = pub['runtime']
            data['meta'] = meta
    except Exception as e:
        _log('AIOStreams: meta not passed: %s' % e)
    path = os.path.join(_DATA, _AIO_ID, 'last_streams.json')
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except Exception as e:
        _log('AIOStreams: last_streams.json not written: %s' % e, xbmc.LOGWARNING)
        return
    url = 'plugin://%s/?%s' % (_AIO_ID, urlencode({'action': 'play_index', 'idx': index}))
    _log('play: %s' % url)
    xbmc.executebuiltin('RunPlugin(%s)' % url)
    return True


# ───────────────────────── Umbrella: English names ─────────────────────────
# Umbrella scrapes by title. With Kodi in Arabic, TMDbHelper (and the focused
# item) give the Arabic title, and title-based scrapers then find nothing
# (kodi.log 2026-10-29: "Koko" sent as "كوكو", 0 results). Ask TMDb for the
# English names, with Umbrella's own TMDb key.

_UMB_TMDB_KEY = 'edde6b5e41246ab79a2697cd125e1781'     # Umbrella's built-in default


def _latin(text):
    return all(ord(c) < 0x250 for c in str(text or ''))


def _tmdb(path, lang='en-US'):
    import urllib.request
    key = ''
    # 4.12.153: only ask Umbrella when it is installed - Addon() on a missing
    # id logs "EXCEPTION: Unknown addon id" (several times per search)
    if xbmc.getCondVisibility('System.HasAddon(plugin.video.umbrella)'):
        try:
            import xbmcaddon
            key = xbmcaddon.Addon('plugin.video.umbrella').getSetting('tmdb.apikey')
        except Exception:
            pass
    url = 'https://api.themoviedb.org/3/%s%sapi_key=%s&language=%s' % (path, '&' if '?' in path else '?', key or _UMB_TMDB_KEY, lang)
    with urllib.request.urlopen(url, timeout=6) as r:
        return json.loads(r.read().decode('utf-8'))


def _english_names(media):
    m = dict(media)
    if _latin(m.get('title')) and _latin(m.get('tvshowtitle')) and m.get('imdb'):
        return m
    try:
        if m['media_type'] == 'movie':
            d = _tmdb('movie/%s?append_to_response=external_ids' % m['tmdb_id'])
            m['title'] = d.get('title') or m.get('title', '')
            m['year'] = (d.get('release_date') or '')[:4] or m.get('year', '')
            m['imdb'] = m.get('imdb') or d.get('imdb_id') or ''
        else:
            d = _tmdb('tv/%s?append_to_response=external_ids' % m['tmdb_id'])
            ext = d.get('external_ids') or {}
            m['tvshowtitle'] = d.get('name') or m.get('tvshowtitle', '')
            m['year'] = (d.get('first_air_date') or '')[:4] or m.get('year', '')
            m['imdb'] = m.get('imdb') or ext.get('imdb_id') or ''
            m['tvdb'] = m.get('tvdb') or str(ext.get('tvdb_id') or '')
            try:
                e = _tmdb('tv/%s/season/%s/episode/%s' % (m['tmdb_id'], m['season'], m['episode']))
                m['title'] = e.get('name') or m.get('title', '')
            except Exception:
                pass
        _log('Umbrella names: %s / %s (%s) %s' % (m.get('title'), m.get('tvshowtitle'), m.get('year'), m.get('imdb')))
    except Exception as e:
        _log('Umbrella names from TMDb failed (%s) - using the ones given' % e, xbmc.LOGWARNING)
    return m


# ───────────────────────── window meta from TMDb ─────────────────────────
# Logo, backdrop, plot, rating, certificate and genres for the left column.
# TMDbHelper's player URL carries only ids and names, and the focused item is
# often not the title any more by the time AB Tools runs (screenshot
# 2026-10-29: title and year only). Kodi's language first, English fallback.

_IMG = 'https://image.tmdb.org/t/p/%s%s'


def _ui_lang():
    try:
        return xbmc.getLanguage(xbmc.ISO_639_1) or 'en'
    except Exception:
        return 'en'


def _pick_logo(logos, lang):
    for want in (lang, 'en', None):
        for lg in logos or []:
            if lg.get('iso_639_1') == want and lg.get('file_path', '').endswith('.png'):
                return _IMG % ('w500', lg['file_path'])
    return ''


def tmdb_window_meta(media):
    """{'fanart', 'clearlogo', 'plot', 'rating', 'mpaa', 'genre', 'year', ...} or {}."""
    lang = _ui_lang()
    tag = 'en-US' if lang == 'en' else lang
    imgs = 'include_image_language=%s,en,null' % lang
    out = {}
    try:
        if media['media_type'] == 'movie':
            d = _tmdb('movie/%s?append_to_response=images,release_dates&%s' % (media['tmdb_id'], imgs), tag)
            out['year'] = (d.get('release_date') or '')[:4]
            for c in (d.get('release_dates') or {}).get('results', []):
                if c.get('iso_3166_1') == 'US':
                    cert = [r.get('certification') for r in c.get('release_dates', []) if r.get('certification')]
                    if cert:
                        out['mpaa'] = cert[0]
        else:
            d = _tmdb('tv/%s?append_to_response=images,content_ratings&%s' % (media['tmdb_id'], imgs), tag)
            out['year'] = (d.get('first_air_date') or '')[:4]
            for c in (d.get('content_ratings') or {}).get('results', []):
                if c.get('iso_3166_1') == 'US' and c.get('rating'):
                    out['mpaa'] = c['rating']
            try:
                e = _tmdb('tv/%s/season/%s/episode/%s' % (media['tmdb_id'], media['season'], media['episode']), tag)
                out['ep_plot'] = e.get('overview') or ''
                out['ep_runtime'] = e.get('runtime') or 0
                out['ep_name_tmdb'] = e.get('name') or ''
                if tag != 'en-US':          # 4.7.20: English name under the localized one
                    out['ep_name_en'] = _tmdb('tv/%s/season/%s/episode/%s' % (
                        media['tmdb_id'], media['season'], media['episode'])).get('name') or ''
            except Exception:
                pass
        out['plot'] = out.pop('ep_plot', '') or d.get('overview') or ''
        if not out['plot'] and tag != 'en-US':
            try:
                path = 'movie/%s' if media['media_type'] == 'movie' else 'tv/%s'
                out['plot'] = _tmdb(path % media['tmdb_id']).get('overview') or ''
            except Exception:
                pass
        if d.get('backdrop_path'):
            out['fanart'] = _IMG % ('w1280', d['backdrop_path'])
        out['clearlogo'] = _pick_logo((d.get('images') or {}).get('logos'), lang)
        if d.get('vote_average'):
            out['rating'] = d['vote_average']
        out['genre'] = ', '.join(g.get('name', '') for g in (d.get('genres') or [])[:3])
        # running time (minutes) for the bitrate estimate
        if media['media_type'] == 'movie':
            out['runtime'] = d.get('runtime') or 0
        else:
            out['runtime'] = out.pop('ep_runtime', 0) or ((d.get('episode_run_time') or [0])[0])
    except Exception as e:
        _log('window meta from TMDb failed: %s' % e, xbmc.LOGWARNING)
        return {}
    return {k: v for k, v in out.items() if v}


# TMDb's stand-in name for an untranslated episode ("Episode 7", "الحلقة 7")
_EP_PLACEHOLDER = re.compile(r'^\s*(?:episode|ep\.?|الحلقة|حلقة)\s*\d+\s*$', re.I)


def episode_props(meta):
    """abs.ep_caption / abs.ep_name / abs.ep_orig for the block under the plot
    (4.7.20). Empty for a movie. Name: TMDb in the UI language, else the add-on's
    own; a second line with the English name when it differs."""
    out = {'abs.ep_caption': '', 'abs.ep_name': '', 'abs.ep_orig': ''}
    try:
        if meta.get('media_type') != 'episode':
            return out
        season, episode = int(meta.get('season')), int(meta.get('episode'))
    except Exception:
        return out
    names = [_clean(meta.get(k)) for k in ('ep_name_tmdb', 'ep_name', 'ep_name_en')]
    names = [n for n in names if n and not _EP_PLACEHOLDER.match(n)]
    name = names[0] if names else ''
    en = _clean(meta.get('ep_name_en'))
    orig = en if en and name and not _EP_PLACEHOLDER.match(en) and en.casefold() != name.casefold() else ''
    out['abs.ep_caption'] = T(30845) % (season, episode)
    out['abs.ep_name'] = name or (T(30846) % episode)
    out['abs.ep_orig'] = orig
    return out


# ───────────────────────── merging ─────────────────────────

_TAG_RE = re.compile(r'\[/?(?:B|I|UPPERCASE|LOWERCASE|CAPITALIZE|COLOR[^\]]*)\]', re.I)


def _clean(text):
    return _TAG_RE.sub('', str(text or '')).strip()


def _quality(item):
    q = _clean(item.get('quality') or 'SD').upper()
    if q in ('2160P', 'UHD', '8K'):
        return '4K'
    return q or 'SD'


def _group(q):
    return q if q in _QRANK else 'SD'


def _provider(item):
    get = item.get
    sp = get('scrape_provider', '')
    if sp == 'folders':
        return _clean(get('source', ''))
    if sp == 'external' or get('debrid'):
        return _clean(get('debrid') or get('source', '')).replace('.me', '')
    return _clean(sp or get('source', ''))


def _site(item):
    return _clean(item.get('abk_site') or ((item.get('source') or item.get('provider'))
                                           if item.get('scrape_provider') == 'external' else ''))


_PRETTY = {'ALLDEBRID': 'AllDebrid', 'REAL-DEBRID': 'Real-Debrid', 'REALDEBRID': 'Real-Debrid', 'TORBOX': 'TorBox',
           'PREMIUMIZE': 'Premiumize', 'OFFCLOUD': 'Offcloud', 'EASYNEWS': 'Easynews', 'EASYDEBRID': 'EasyDebrid',
           'DEBRID-LINK': 'Debrid-Link', 'DEBRIDLINK': 'Debrid-Link'}


# 4.5.8: short service code on the card (replaces the coloured icon)
_SHORT = (('REAL', 'RD'), ('ALLDEBRID', 'AD'), ('ALL-DEBRID', 'AD'), ('PREMIUMIZE', 'PM'),
          ('TORBOX', 'TB'), ('OFFCLOUD', 'OC'), ('EASYNEWS', 'EN'), ('EASYDEBRID', 'ED'),
          ('DEBRID-LINK', 'DL'), ('DEBRIDLINK', 'DL'))


def _service_code(provider):
    up = (provider or '').upper().replace(' ', '')
    for key, code in _SHORT:
        if up.startswith(key):
            return code
    if up in ('RD', 'AD', 'PM', 'TB', 'OC', 'EN', 'ED', 'DL'):
        return up
    return ''


_SERVICE_ORDER = ('RD', 'AD', 'PM', 'TB', 'OC', 'EN', 'ED', 'DL')


# ───────────────────────── stream details (4.8.25) ─────────────────────────
# When the search is done the left column shows the focused stream in tiles
# (resolution, size, bitrate, video, HDR, audio, channels, release, service,
# languages). Read from the add-on's info string AND the release name: the
# badges row keeps 7 badges and one per family, the tiles want everything.
_SP_SEP = re.compile(r'[\s._\[\]()|/,]+')
_SP_RES = {'4K': ('4K', '3840 × 2160'), '1080P': ('1080p', '1920 × 1080'), '720P': ('720p', '1280 × 720'),
           'SD': ('SD', ''), 'CAM': ('CAM', ''), 'SCR': ('SCR', ''), 'TELE': ('TELESYNC', ''), 'HC': ('HC', '')}
_SP_REL = (('Remux', r'REMUX\b'), ('Blu-ray', r'\bBLU[- ]?RAY\b|\bBDRIP\b|\bBRRIP\b'),
           ('WEB-DL', r'\bWEB[- ]?DL\b'), ('WEBRip', r'\bWEB[- ]?RIP\b'), ('WEB', r'\bWEB\b'),
           ('HDTV', r'\bHDTV\b'), ('DVD', r'\bDVD(?:RIP)?\b'), ('HDRip', r'\bHD[- ]?RIP\b'))
_SP_VIDEO = (('AV1', r'\bAV1\b'), ('HEVC', r'\bHEVC\b|\b[HX][- ]?265\b'), ('AVC', r'\bAVC\b|\b[HX][- ]?264\b'),
             ('VP9', r'\bVP9\b'), ('XviD', r'\bXVID\b'), ('MPEG-2', r'\bMPEG[- ]?2\b'))
_SP_AUDIO = (('TrueHD', r'\bTRUE[- ]?HD\b'), ('DTS:X', r'\bDTS[- ]?X\b|\bDTS:X\b'),
             ('DTS-HD MA', r'\bDTS[- ]?HD[- ]?MA\b|\bDTS-HDMA\b'), ('DTS-HD', r'\bDTS[- ]?HD\b'), ('DTS', r'\bDTS\b'),
             ('DD+', r'\bDDP|\bDD\+|\bE[- ]?AC[- ]?3\b|\bDOLBY[- ]?DIGITAL[- ]?PLUS\b|\bDOLBYDIGITALPLUS\b'),
             ('DD', r'\bDD(?![A-Z+])|\bAC[- ]?3\b|\bDOLBY[- ]?DIGITAL\b'),
             ('FLAC', r'\bFLAC\b'), ('PCM', r'\bL?PCM\b'), ('AAC', r'\bAAC'), ('Opus', r'\bOPUS\b'),
             ('MP3', r'\bMP3\b'))
_SP_AUDIO_LONG = {'TrueHD': 'Dolby TrueHD', 'DD+': 'Dolby Digital Plus', 'DD': 'Dolby Digital',
                  'DTS-HD MA': 'Master Audio', 'DTS-HD': 'High Resolution', 'DTS:X': 'DTS:X'}
_SP_CH_TAG = {'8': '7.1', '7': '6.1', '6': '5.1', '2': '2.0', '1': '1.0'}
_SP_LANG = {'ENG': 'ENG', 'ENGLISH': 'ENG', 'ITA': 'ITA', 'ITALIAN': 'ITA', 'GER': 'GER', 'DEU': 'GER',
            'GERMAN': 'GER', 'FRE': 'FRE', 'FRA': 'FRE', 'FRENCH': 'FRE', 'VFF': 'FRE', 'SPA': 'SPA',
            'ESP': 'SPA', 'SPANISH': 'SPA', 'LATINO': 'LAT', 'RUS': 'RUS', 'RUSSIAN': 'RUS', 'UKR': 'UKR',
            'ARA': 'ARA', 'ARABIC': 'ARA', 'TUR': 'TUR', 'TURKISH': 'TUR', 'JPN': 'JPN', 'JAP': 'JPN',
            'JAPANESE': 'JPN', 'KOR': 'KOR', 'KOREAN': 'KOR', 'HIN': 'HIN', 'HINDI': 'HIN', 'POR': 'POR',
            'POL': 'POL', 'CHI': 'CHI', 'MULTI': 'MULTI', 'DUAL': 'DUAL'}
_SP_GROUP = re.compile(r'-([A-Za-z0-9]{2,15})(?:\.(?:mkv|mp4|avi|ts|m2ts|iso))?\s*$')


def _sp_first(table, text):
    for label, rx in table:
        if re.search(rx, text):
            return label
    return ''


def _stream_specs(item, q, rate, provider, n_addons, pack=False):
    """abs.sp_* properties of one result (value + _sub line per tile)."""
    name = _clean(item.get('name') or item.get('display_name') or '')
    raw = '%s | %s' % (_clean(item.get('extraInfo', '')), name)
    up = raw.upper().replace('D/VISION', 'DOLBY-VISION')
    text = ' %s ' % _SP_SEP.sub(' ', up)            # tokens, '-' and '+' kept
    out = {}
    res = _SP_RES.get(q, (q, ''))
    out['abs.sp_res'], out['abs.sp_res_sub'] = res
    out['abs.sp_size'] = _clean(item.get('size_label'))
    if out['abs.sp_size'].upper() in ('N/A', 'NA', 'NONE', '0', '0 B'):
        out['abs.sp_size'] = ''
    out['abs.sp_size_sub'] = T(32215) if pack else ''
    out['abs.sp_rate'] = ('~%d Mbps' % round(rate)) if rate else ''
    out['abs.sp_rate_sub'] = T(32210) if rate else ''
    # video codec + bit depth
    out['abs.sp_video'] = _sp_first(_SP_VIDEO, text)
    m = re.search(r'\b(10|12)[- ]?BITS?\b|\bHI10P?\b', text)
    out['abs.sp_video_sub'] = ('%s-bit' % (m.group(1) or '10')) if m else ''
    # 4.12.96: a 4K Blu-ray / Remux is HEVC by the UHD Blu-ray standard - the
    # name often leaves the codec out ("UHD BluRay REMUX DV HDR10+")
    if not out['abs.sp_video'] and q in ('4K', '2160P') and \
            re.search(r'\bREMUX\b|\bBLU[- ]?RAY\b|\bBDREMUX\b|\bUHD[- ]?BD\b|\bBD(?:25|50|66|100)\b', text):
        out['abs.sp_video'] = 'HEVC'
        out['abs.sp_video_sub'] = out['abs.sp_video_sub'] or T(32431)
    # HDR: Dolby Vision (+ profile) and the HDR layer under it
    dv = re.search(r'\b(?:DV|DOVI|DOLBY[- ]?VISION|DOLBYVISION)(?:[- ]?P?([4578]))?\b', text)
    dv2 = re.search(r'\b(?:DV2|DOVI2|DOLBY[- ]?VISION[- ]?2)\b', text)
    layer = ('HDR10+' if re.search(r'\bHDR10(?:\+|PLUS|P)', text) else
             'HDR10' if re.search(r'\bHDR10\b', text) else
             'HDR' if re.search(r'\bHDR\b', text) else
             'HLG' if re.search(r'\bHLG\b', text) else '')
    if dv2 or dv:
        out['abs.sp_hdr'] = 'Dolby Vision 2' if dv2 else 'Dolby Vision'
        bits = []
        if dv and dv.group(1):
            bits.append('P%s' % dv.group(1))
        if layer:
            bits.append(layer)
        elif re.search(r'\bHYBRID\b', text):
            bits.append('Hybrid')
        out['abs.sp_hdr_sub'] = ' · '.join(bits)
    elif layer:
        out['abs.sp_hdr'], out['abs.sp_hdr_sub'] = layer, ''
    elif re.search(r'\bSDR\b', text):
        out['abs.sp_hdr'], out['abs.sp_hdr_sub'] = 'SDR', ''
    else:
        out['abs.sp_hdr'] = out['abs.sp_hdr_sub'] = ''
    # audio codec + Atmos
    codec = _sp_first(_SP_AUDIO, text)
    atmos = bool(re.search(r'\bATMOS\b', text))
    if codec:
        out['abs.sp_audio'] = codec
        out['abs.sp_audio_sub'] = 'Dolby Atmos' if atmos else _SP_AUDIO_LONG.get(codec, '')
    else:
        out['abs.sp_audio'] = 'Dolby Atmos' if atmos else ''
        out['abs.sp_audio_sub'] = ''
    # channels: 5.1 / 7.1 in the name (DDP5.1, "5 1"), else 6CH / AUDIO_8CH tags
    ch = ''
    m = re.search(r'(?<![\d.])([1-9])[ ._]([01])(?![\d])', raw)
    if m and m.group(1) in '125678':
        ch = '%s.%s' % (m.group(1), m.group(2))
    if not ch:
        m = re.search(r'\b(?:AUDIO_)?([12678])CH\b', up)
        ch = _SP_CH_TAG.get(m.group(1), '') if m else ''
    out['abs.sp_ch'] = ch
    out['abs.sp_ch_sub'] = (T(32211) if ch[:1] in '5678' else T(32212) if ch == '2.0'
                            else T(32213) if ch == '1.0' else '') if ch else ''
    # release type + group
    rel = _sp_first(_SP_REL, text)
    if not rel and q in ('CAM', 'SCR', 'TELE', 'HC'):
        rel = _SP_RES[q][0]
    out['abs.sp_rel'] = rel
    g = _SP_GROUP.search(name)
    out['abs.sp_rel_sub'] = g.group(1) if g and not re.match(r'^(?:DL|RIP|HD|X|MA|\d+)$', g.group(1), re.I) else ''
    # service + in how many add-ons
    up_p = (provider or '').upper()
    out['abs.sp_svc'] = _PRETTY.get(up_p, provider if up_p not in ('N/A', 'NONE') else '')
    out['abs.sp_svc_sub'] = (T(32214) % n_addons) if n_addons else ''
    if up_p == 'USENET':                    # 4.12.74/75: news server, indexer under it
        server = _clean(item.get('abk_nn_server') or '')
        if server:
            out['abs.sp_svc'] = server
        if _site(item):
            out['abs.sp_svc_sub'] = T(32399) % _site(item)
    # languages
    langs = []
    for tok in text.split():
        code = _SP_LANG.get(tok.strip('-+'))
        if code and code not in langs:
            langs.append(code)
    out['abs.sp_lang'] = '  ·  '.join(langs[:5])
    out['abs.sp_langs'] = langs
    # 4.12.96: Usenet post age / grabs, and the whole name (left column)
    age = item.get('abk_nn_age')
    out['abs.sp_age'] = (T(32432) if age == 0 else T(32433) % age) if isinstance(age, int) else ''
    grabs = item.get('abk_nn_grabs')
    out['abs.sp_grabs'] = str(grabs) if grabs else ''
    out['abs.sp_file'] = name
    return out


# 4.12.96: the left tiles are filled in order with what is known about the
# stream - no empty "—" tiles; Languages / Posted / Grabs take the free places.
_TILE_KEYS = (('res', 32201), ('size', 32202), ('rate', 32203), ('video', 32204), ('hdr', 32205),
              ('audio', 32206), ('ch', 32207), ('rel', 32208), ('svc', 32209))
_TILE_SLOTS = 9


def _tiles(props):
    out, n = {}, 0
    for key, sid in _TILE_KEYS:
        v, icon = props.get('abs.sp_%s' % key) or '', props.get('abs.sp_%s_icon' % key) or ''
        if not (v or icon) or n >= _TILE_SLOTS:
            continue
        n += 1
        s = props.get('abs.sp_%s_sub' % key) or ''
        if key == 'res' and icon:
            s = ''                          # "1920 × 1080" under the 1080p badge says it twice
        elif key == 'audio' and s != 'Dolby Atmos':
            s = ''                          # "Dolby Digital Plus" under DD+: too long, same thing
        out.update({'abs.t%d_l' % n: T(sid), 'abs.t%d_v' % n: v, 'abs.t%d_i' % n: icon, 'abs.t%d_s' % n: s})
    langs = props.get('abs.sp_langs') or []
    extra = []
    if langs:
        extra.append((T(32434), ' · '.join(langs[:2]), ('+%d' % (len(langs) - 2)) if len(langs) > 2 else ''))
    if props.get('abs.sp_age'):
        extra.append((T(32435), props['abs.sp_age'], ''))
    if props.get('abs.sp_grabs'):
        extra.append((T(32436), props['abs.sp_grabs'], ''))
    for label, v, s in extra:
        if n >= _TILE_SLOTS:
            break
        n += 1
        out.update({'abs.t%d_l' % n: label, 'abs.t%d_v' % n: v, 'abs.t%d_i' % n: '', 'abs.t%d_s' % n: s})
    for k in range(n + 1, _TILE_SLOTS + 1):
        out.update({'abs.t%d_l' % k: '', 'abs.t%d_v' % k: '', 'abs.t%d_i' % k: '', 'abs.t%d_s' % k: ''})
    return out


# 4.12.24: the left-column tiles show the badge (same art as the card's badge
# row, in the chosen flags style) instead of the text; text stays when no
# badge exists for the value. Tile value -> badge name in lucent/flags.
_SP_BADGE = {
    'res': {'4K': '4K', '8K': '8K', '1080p': '1080P', '720p': '720P', 'SD': 'SD', 'CAM': 'CAM',
            'SCR': 'SCR', 'HC': 'HC'},
    'video': {'HEVC': 'HEVC', 'AV1': 'AV1', 'AVC': 'AVC', 'VP9': 'VP9', 'XviD': 'XVID', 'MPEG-2': 'MPEG'},
    'hdr': {'Dolby Vision': 'DV', 'Dolby Vision 2': 'DV2', 'HDR10+': 'HDR10+', 'HDR10': 'HDR10',
            'HDR': 'HDR', 'HLG': 'HLG', 'SDR': 'SDR'},
    'audio': {'TrueHD': 'TRUEHD', 'DTS:X': 'DTS-X', 'DTS-HD MA': 'DTS-HDMA', 'DTS-HD': 'DTS-HD',
              'DTS': 'DTS', 'DD+': 'DD+', 'DD': 'DD', 'FLAC': 'FLAC', 'PCM': 'PCM', 'AAC': 'AAC',
              'Opus': 'OPUS', 'MP3': 'MP3', 'Dolby Atmos': 'ATMOS'},
    'ch': {'7.1': '7.1', '6.1': '6.1', '5.1': '5.1', '2.0': '2.0', '1.0': '1.0'},
    'rel': {'Remux': 'REMUX', 'Blu-ray': 'BLURAY', 'WEB-DL': 'WEB', 'WEBRip': 'WEB', 'WEB': 'WEB',
            'HDTV': 'HDTV', 'DVD': 'DVDRIP', 'HDRip': 'HD-RIP'}}
_ICON_OK = {}


def _icon_exists(path):
    ok = _ICON_OK.get(path)
    if ok is None:
        ok = _ICON_OK[path] = bool(xbmcvfs.exists(path))
    return ok


def _news_icon(server):
    """4.12.76: a news server's logo - lucent/providers/<name>.png, the name
    lower-case with no spaces or signs (Premiumize +1 -> premiumize.png,
    Frugal Usenet -> frugalusenet.png). Any logo dropped in that folder is
    used from then on; '' when there is none (the tile writes the name)."""
    name = re.sub(r'\s*\+\d+$', '', str(server or ''))
    slug = re.sub(r'[^a-z0-9]', '', name.lower())
    if not slug or slug == 'usenet':
        return ''
    path = MEDIA + 'lucent/providers/%s.png' % slug
    return path if _icon_exists(path) else ''


def _spec_icons(props, th, provider):
    out = {}
    for key, table in _SP_BADGE.items():
        name = table.get(props.get('abs.sp_%s' % key) or '')
        path = ''
        if name:
            if th is not None and hasattr(th, 'badge_path'):
                path = th.badge_path(name, MEDIA + 'lucent/flags/')
            if not path or not _icon_exists(path):
                path = MEDIA + 'lucent/flags/%s.png' % name
                if not _icon_exists(path):
                    path = ''
        out['abs.sp_%s_icon' % key] = path
    out['abs.sp_svc_icon'] = _service_icon(_service_code(provider)) if props.get('abs.sp_svc') else ''
    if (provider or '').upper() == 'USENET':
        # 4.12.75: the news server's logo (Premiumize, Easynews); no logo ->
        # no icon, so the tile writes the server's name; NN only with no server
        svc = props.get('abs.sp_svc') or ''
        out['abs.sp_svc_icon'] = (_news_icon(svc) if svc.upper() != 'USENET' else _own_icon('Usenet'))
        return out
    if not out['abs.sp_svc_icon']:
        out['abs.sp_svc_icon'] = _own_icon(props.get('abs.sp_svc'))
    return out


# 4.12.28: services that are one of our own sources show that source's icon
# 4.12.39: AIOStreams as the service (its own streams, no debrid named) - its logo
_OWN_ICON = {'USENET': 'nn', 'MYFOLDERS': 'loc', 'FOLDERS': 'loc', 'AIOSTREAMS': 'aio', 'AIOSTREAM': 'aio'}


def _own_icon(name):
    key = _OWN_ICON.get((name or '').upper().replace(' ', ''))
    return (MEDIA + 'lucent/addons/%s.png' % key) if key else ''


_SERVICE_ICON = {'RD': 'realdebrid', 'AD': 'alldebrid', 'PM': 'premiumize', 'TB': 'torbox',
                 'OC': 'offcloud', 'EN': 'easynews', 'ED': 'easydebrid'}


def _service_icon(code):
    name = _SERVICE_ICON.get(code or '')
    return (MEDIA + 'lucent/providers/%s.png' % name) if name else ''      # 4.11.2: colour logos


def _row_service(row):
    code = row.get('svc')
    if code is None:
        code = row['svc'] = _service_code(_provider(row['item']))
    return code


def _pretty(name):
    return _PRETTY.get(name.upper(), name.title() if name.isupper() else name)


# Title fit for the stream cards, in lucent_theme._px units: Kodi in Arabic
# cut an overflowing label from the START ("sion 2025 ..." for "Obsession
# 2025 ...", screenshot 2026-10-29), so titles are fitted here.
# 4.7.8: the cards use abk_srch_s (22 px). Measured on AF3's Inter, real
# width = 0.865 x _px at 22 px; the label is 740 wide; a 16:10 screen (Mac)
# draws the 1080i window ~11 % wider-per-height -> 740 / 0.865 / 1.11 = 770.
# The FOCUSED card shows the whole title (lucent.title_full, scrolling).
_TITLE_PX = 690                    # 4.12.98: was 760 - wider than the 740 px label

# size buckets in the filter menu (GB, string id)
_SIZES = ((0, 5, 30830), (5, 15, 30831), (15, 40, 30832), (40, 1e9, 30833))
# estimated bitrate buckets (Mbit/s, string id)
_BITRATES = ((40, 1e9, 30837), (20, 40, 30838), (10, 20, 30839), (0, 10, 30840))


# 4.7.25 (restored 4.7.39): ISO / BDISO disc images ("Movie.2023.BDISO",
# "...COMPLETE.UHD.BLURAY.ISO", "movie.iso")
# 4.8.82: upper-case ISO tag, BDISO / UHDISO / DVDISO, or a .iso file name - a title
# word ("Iso", "Isolation") is not a disc image
_ISO_RE = re.compile(r'(?<![A-Za-z0-9])(?:(?i:bd|uhd|dvd)(?i:iso)|ISO)(?![A-Za-z0-9])|(?i:\.iso)\s*$')


# 4.12.86: whole discs that are not .iso images - the BDMV folder of a full
# Blu-ray ("COMPLETE.UHD.BLURAY", "BD50", "BD66", "BDMV"): the add-ons play
# only its largest .m2ts, without menus (see disc_debrid.py). Remux / encode
# names ("BluRay.Remux", "BluRay.x265") are not discs.
_DISC_RE = re.compile(r'(?<![A-Za-z0-9])(?:COMPLETE[ ._-]*(?:UHD[ ._-]*)?BLU[ ._-]?RAY|BD(?:25|50|66|100)|BDMV)'
                      r'(?![A-Za-z0-9])', re.I)


def _is_iso(item):
    """A disc image: .iso / BDISO ... or a whole Blu-ray disc folder."""
    text = _clean(' '.join(str(item.get(k) or '') for k in ('name', 'display_name', 'filename', 'title', 'extraInfo')))
    return bool(_ISO_RE.search(text) or _DISC_RE.search(text))


def _size(item):
    try:
        return float(item.get('size') or 0)
    except Exception:
        return 0.0


# ───────────────────────── source grid (4.10.6) ─────────────────────────
# Fen Light+ shows every scraper while it searches. Search All does the same
# for everything it asks: one chip per add-on (pulses while it searches), and
# as each add-on's results land, one chip per scraper / site behind them
# (Torrentio, Comet, Easynews, RD Cloud, a Dex Hub add-on, an AIOStreams
# add-on ...) with the streams it found - counted once, however many add-ons
# found the same release.
_SRC_PRETTY = {'rd_cloud': 'RD Cloud', 'pm_cloud': 'PM Cloud', 'ad_cloud': 'AD Cloud', 'oc_cloud': 'OC Cloud',
               'tb_cloud': 'TB Cloud', 'easynews': 'Easynews', 'folders': 'Folders', 'torrent': 'Torrent'}


def _source_name(item):
    get = item.get
    sp = str(get('scrape_provider') or '')
    if get('abk_site'):
        name = get('abk_site')
    elif sp == 'external':
        name = get('provider') or get('source')
    elif sp == 'folders':
        name = get('source') or sp
    else:
        name = sp or get('provider') or get('source')
    name = _clean(name).strip()
    if not name:
        return ''
    low = name.lower()
    if low in _SRC_PRETTY:
        return _SRC_PRETTY[low]
    return name.title() if name == low else name


def source_breakdown(session):
    """{name: number of releases} over every add-on's playable results."""
    found = {}
    with session.lock:
        snapshot = [list(session.state.get(key, {}).get('results') or []) for key, _a, _n, _t, _ok in session.addons]
    for results in snapshot:
        for item in results:
            if not isinstance(item, dict) or 'Uncached' in str(item.get('cache_provider', '')):
                continue
            name = _source_name(item)
            if name:
                found.setdefault(name, set()).add(_row_key(item, service=False))   # a release once per site
    return {k: len(v) for k, v in found.items()}


def _row_key(item, service=True):
    """4.11.1: the debrid service is part of a release's key. One torrent
    cached on Real-Debrid AND Premiumize comes back from the add-ons as two
    entries with the same hash; keyed by the hash alone the second (usually
    Premiumize - the add-ons list RD / AD first) was merged away, so PM rows
    and the PM chip never showed for anyone with two services."""
    h = str(item.get('hash') or '').strip().lower()
    if h:
        if service:
            code = _service_code(_provider(item))
            if code:
                return 'h:%s|%s' % (h, code)
        return 'h:' + h
    return 'n:%s|%s' % (_clean(item.get('name') or item.get('display_name')).lower(), _clean(item.get('size_label')))


def merge(session):
    """One row per release: {'item', 'refs': [(key, index)], 'q', 'group', 'size', 'order'}."""
    rows, order = {}, 0
    with session.lock:
        snapshot = [(key, list(session.state.get(key, {}).get('results') or [])) for key, _a, _n, _t, _ok in session.addons]
    for key, results in snapshot:
        for idx, item in enumerate(results):
            if not isinstance(item, dict) or 'Uncached' in str(item.get('cache_provider', '')):
                continue
            rk = _row_key(item)
            row = rows.get(rk)
            if row is None:
                q = _quality(item)
                rows[rk] = {'item': item, 'refs': [(key, idx)], 'q': q, 'group': _group(q),
                            'size': _size(item), 'order': order}
                order += 1
            elif all(k != key for k, _i in row['refs']):
                row['refs'].append((key, idx))
    out = list(rows.values())
    out.sort(key=lambda r: (_QRANK.get(r['group'], 9), r['q'] != r['group'], -r['size'], r['order']))
    return out


# ───────────────────────── the window ─────────────────────────

def _view_get(key):
    try:
        with open(_VIEW_FILE, 'r', encoding='utf-8') as f:
            return bool(json.load(f).get(key))
    except Exception:
        return False


def _view_set(key, on):
    try:
        with open(_VIEW_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
    except Exception:
        data = {}
    data[key] = bool(on)
    try:
        os.makedirs(os.path.dirname(_VIEW_FILE), exist_ok=True)
        with open(_VIEW_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except Exception as e:
        _log('view not saved: %s' % e, xbmc.LOGWARNING)


def _load_expanded():
    return _view_get('expanded')


def _save_expanded(on):
    _view_set('expanded', on)       # 4.12.86: merged - 'hide_iso' lives in the same file


# 4.12.115: a pick that does not play moves on to the next stream by itself -
# the next rows of the list on screen (the filtered list when a tab, chip or
# filter is on, else All), at most _AUTO_NEXT_MAX of them, then the results
# come back as before. Switch in Customizations > Sources and subtitles; on
# unless turned off (stored as 'auto_next_off' in the view file).
_AUTO_NEXT_MAX = 5


def auto_next_on():
    from resources.lib import search_autonext
    return search_autonext.is_on()


def _fonts_ready():
    """4.12.99: Search All's fonts (abk_srch_*) in the skin at their current
    sizes before the window opens - a font the skin does not know is drawn in
    the skin's default size (the 4.12.98 small font looked big until the next
    patch run). Registers them and reloads the skin once when needed."""
    try:
        path = xbmcvfs.translatePath('special://skin/1080i/Font.xml')
        with open(path, 'r', encoding='utf-8') as f:
            text = f.read()
        m = re.search(r'<name>\s*abk_srch_xs\s*</name>[\s\S]*?<size>\s*(\d+)\s*</size>(?:<!--abk-fs:(\d+)-->)?',
                      text)
        ok = bool(m and (m.group(2) or m.group(1)) == '16')
    except Exception:
        return                                  # not AF3's layout: the patch run handles it
    marker = os.path.join(_DATA, ADDON_ID, 'skin_reload.pending')       # patcher._SKIN_RELOAD_MARKER
    if ok and not os.path.exists(marker):
        return
    try:
        from resources.lib import patcher
        wrote = False
        if not ok:
            _present, wrote = patcher._ensure_search_fonts()
        # 5.2.43: never ReloadSkin under another add-on's window (Search All
        # started from Last Played, a source list, YouTube TV) or a dialog -
        # the same reload-under-a-script-window crash as 2026-12-17 10:45:49.
        # Leave the reload to the patcher's guarded one; Search All opens
        # with the fonts of the last load this one time.
        if wrote or os.path.exists(patcher._SKIN_RELOAD_MARKER):
            from resources.lib import skin_rebuild
            if skin_rebuild.addon_window_open() or xbmc.getCondVisibility(
                    'System.HasActiveModalDialog | Window.IsActive(busydialog) | '
                    'Window.IsActive(busydialognocancel)'):
                if wrote:
                    patcher._mark_skin_reload()
                _log('Search All fonts: an add-on window or dialog is open - '
                     'skin reload left to the guarded reload')
                return
        # 4.12.100: written but not loaded yet - a patch run wrote Font.xml and
        # its skin reload was still waiting (a dialog was up), so Kodi drew
        # Search All with the fonts of the last load (Mac kodi.log 2026-12-01
        # 06:04:08 written, search 06:04:20, no reload in between)
        if not wrote and os.path.exists(patcher._SKIN_RELOAD_MARKER):
            try:
                os.remove(patcher._SKIN_RELOAD_MARKER)
            except OSError:
                pass
            wrote = True
        if wrote:
            _log('Search All fonts updated in the skin - reloading it')
            xbmc.executebuiltin('ReloadSkin()')
            xbmc.sleep(1500)
    except Exception as e:
        _log('Search All fonts: %s' % e, xbmc.LOGWARNING)


# 4.12.172 / 4.12.173: Search All's backdrop and glass panels follow the AF3
# Glass Look. 4.12.172 read the colour theme file and only for a theme named
# "Lucent Glass*" - the panels stayed blue next to the Glass Look's black
# dialogs. Now, while AF3 is the skin and its Glass Look is on
# (Skin.HasSetting(abk.lucent)), the properties hold the Glass Look's own
# colour NAMES - main_bg_* and AF3's ABK_Lucent_Glass choice (dialog_overlay, or
# dialog_bg_30 / 50 / 90 for the glass opacity) - which Kodi looks up
# in the active colour theme exactly as AF3's dialogs do (Glass, AMOLED or any
# later theme). Otherwise the classic glass colours. ab_search.xml reads
# abs.bg_<alpha> / abs.panel_<alpha>.
_GLASS_DEFAULT = ('0B1119', '162532')
_BG_ALPHAS = ('FF', 'F5', '99')
_PANEL_ALPHAS = ('E0',)
_BG_NAMES = {'FF': 'main_bg_100', 'F5': 'main_bg_90', '99': 'main_bg_70'}
_GLASS_LEVEL = {'30': 'dialog_bg_30', '50': 'dialog_bg_50', '90': 'dialog_bg_90'}


def _glass_colors():
    """{property: colour} for the window's backdrop / panel colours."""
    bg, panel = _GLASS_DEFAULT
    out = {'abs.bg_%s' % a: a + bg for a in _BG_ALPHAS}
    out.update({'abs.panel_%s' % a: a + panel for a in _PANEL_ALPHAS})
    try:
        if xbmc.getSkinDir() == 'skin.arctic.fuse.3' and xbmc.getCondVisibility('Skin.HasSetting(abk.lucent)'):
            out.update({'abs.bg_%s' % a: _BG_NAMES[a] for a in _BG_ALPHAS})
            level = _GLASS_LEVEL.get(xbmc.getInfoLabel('Skin.String(abk.lucent.glass)'), 'dialog_overlay')
            out.update({'abs.panel_%s' % a: level for a in _PANEL_ALPHAS})
    except Exception as e:
        _log('glass colours: %s' % e)
    return out


class SearchWindow(xbmcgui.WindowXMLDialog):

    # 4.12.90: every window / list item call waits for Kodi's GUI lock (about
    # one drawn frame) on top of Python's - the status, source grid and tabs
    # set ~150 unchanged values each refresh ("heads 1.1-2.9s" with 0 rows,
    # kodi.log 2026-11-30 18:46:46). Only a change is sent now.
    def setProperty(self, key, value):
        value = '' if value is None else str(value)
        cache = self.__dict__.setdefault('_wprops', {})
        if cache.get(key) == value:
            return
        cache[key] = value
        super().setProperty(key, value)

    def clearProperty(self, key):
        self.__dict__.setdefault('_wprops', {}).pop(key, None)
        super().clearProperty(key)

    def _li_set(self, cid, n, li, values):
        """A list item's label / label2 / properties, only what changed since
        this item was last written (cache dropped with the list: _li_reset)."""
        cache = self.__dict__.setdefault('_liprops', {}).setdefault((cid, n), {})
        props = {}
        for k, v in values.items():
            v = '' if v is None else str(v)
            if cache.get(k) == v:
                continue
            cache[k] = v
            if k == '__label':
                li.setLabel(v)
            elif k == '__label2':
                li.setLabel2(v)
            else:
                props[k] = v
        if props:
            li.setProperties(props)

    def _li_reset(self, cid):
        cache = self.__dict__.setdefault('_liprops', {})
        for k in [k for k in cache if k[0] == cid]:
            del cache[k]

    def __init__(self, *args, **kwargs):
        super().__init__()
        for _k, _v in _glass_colors().items():      # 4.12.172: before the first frame
            self.setProperty(_k, _v)
        self.session = kwargs['session']
        self.meta = kwargs.get('meta') or {}
        self.tags = {key: (name, tag) for key, _a, name, tag, _ok in self.session.addons}
        self.rows, self.shown = [], []
        self.f_addon, self.f_quality = None, None
        self.f_service = None         # 4.5.9: service chip (RD / AD / PM ...)
        self.chips = []
        self.picked = None
        self.next_picks = []          # 4.12.115: the streams after the pick, for "next stream on failure"
        self.ui_lock = threading.RLock()
        self.ready = False
        self.focused_key = None
        self.runtime = 0              # minutes, from TMDb: bitrate = size / running time
        self.filters = []            # filter menu (RIGHT / "Filter" chip): [{'kind', 'value', 'label'}]
        self._badge_cache = {}
        self._props_cache = {}         # 4.11.3: a row's card properties, built once
        self.expanded = _load_expanded()   # 4.6.7: last view is kept
        self.hide_iso = _view_get('hide_iso')   # 4.12.86: disc images always hidden (filter menu)
        self.hidden_iso = 0           # how many the switch hides in this search
        self._dirty = False           # 4.6.13: new data waiting for the dialog thread
        self._dirty_at = 0.0
        self._pending_meta = None     # TMDb meta fetched by the meta thread
        self._busy = 0                # nested dialog open (filter menu / "Play with")
        self._finished = False        # 4.7.24: the All tab gets the focus once, when the search ends
        self.played = False           # 4.8.6: a late start of the last pick closed the reopened window
        self._restore = kwargs.get('restore') or None   # 4.8.6: reopened after a pick that did not play
        self._meta_thread = None
        self.src_names = None         # 4.10.6: names on the source grid, in order

    # ---- view (4.6.7) ----
    def _lid(self):
        return LIST_X if self.expanded else LIST

    def _cid(self):
        return CHIPS_X if self.expanded else CHIPS

    def _bid(self):
        return VIEW_BTN_X if self.expanded else VIEW_BTN

    def _view_props(self):
        self.setProperty('abs.expanded', 'true' if self.expanded else '')
        self.setProperty('abs.viewlabel', T(30842) if self.expanded else T(30841))

    def _toggle_view(self):
        with self.ui_lock:
            try:
                pos = self.getControl(self._lid()).getSelectedPosition()
                if 0 <= pos < len(self.shown):
                    self.focused_key = _row_key(self.shown[pos]['item'])
            except Exception:
                pass
            old = (self._lid(), self._cid())
            self.expanded = not self.expanded
            self._view_props()
            for cid in old:                     # the hidden view stays empty
                try:
                    self.getControl(cid).reset()
                except Exception:
                    pass
            self.shown, self.chips = [], []     # rebuild in the other view
            self._chips()
            self._rows()
        _save_expanded(self.expanded)
        _log('view: %s' % ('expanded' if self.expanded else 'default'))
        self._focus(self._bid())

    # ---- life cycle ----
    def onInit(self):
        th = _theme()
        if th:
            try:
                th.lucent_window(self, self.meta, fanart=self.meta.get('fanart', ''), clearlogo=self.meta.get('clearlogo', ''))
            except Exception as e:
                _log('window meta: %s' % e)
        self._episode_props()
        self.setProperty('abs.heading', T(30817))
        self.setProperty('abs.addons_heading', T(30818))
        # 4.8.25: stream details tiles (search done)
        self.setProperty('abs.spec_heading', T(32200))
        for key, sid in (('res', 32201), ('size', 32202), ('rate', 32203), ('video', 32204), ('hdr', 32205),
                         ('audio', 32206), ('ch', 32207), ('rel', 32208), ('svc', 32209)):
            self.setProperty('abs.sl_%s' % key, T(sid))
        self._view_props()
        r = self._restore
        if r:                                   # 4.8.6: back from a pick that did not play
            self.f_addon, self.f_quality, self.f_service = r.get('f_addon'), r.get('f_quality'), r.get('f_service')
            self.filters = list(r.get('filters') or [])
            self.focused_key = r.get('focused_key')
            self.runtime = int(r.get('runtime') or 0)
            self._finished = True               # no jump to the All tab: stay on the picked row
        if not self.runtime:
            # besides any missing art / plot it brings the running time
            self._meta_thread = threading.Thread(target=self._fill_meta, name='abs_meta')
            self._meta_thread.start()
        self.ready = True
        self.session.listener = self.request_refresh
        if not self.session.done():          # 4.10.6: running time beside the source grid
            t = threading.Thread(target=self._ticker, name='abs_tick')
            self.session.threads.append(t)
            t.start()
        self.refresh()
        self._focus(self._lid() if r and self.shown else self._cid())
        if not self.session.started_threads:
            self.session.started_threads = True
            self.session.start()

    def close(self):
        self.session.closed = True
        super().close()

    def snapshot(self):
        """4.8.6: what a reopened window needs to look the same."""
        return {'f_addon': self.f_addon, 'f_quality': self.f_quality, 'f_service': self.f_service,
                'filters': list(self.filters), 'focused_key': self.focused_key, 'runtime': self.runtime}

    # ---- cross-thread (4.6.13): workers change data only, the dialog thread draws ----
    def request_refresh(self):
        """Any thread. Mark new data and wake the dialog thread; no window call here."""
        if self.session.closed:
            return
        if not self._dirty:
            self._dirty_at = time.time()
        self._dirty = True
        try:
            xbmc.executeJSONRPC(json.dumps({
                'jsonrpc': '2.0', 'id': 1, 'method': 'JSONRPC.NotifyAll',
                'params': {'sender': ADDON_ID, 'message': 'abs_refresh', 'data': {'rid': self.session.rid}}}))
        except Exception as e:
            _log('refresh notify failed: %s' % e, xbmc.LOGWARNING)

    def _ticker(self):
        """Ticker thread (4.10.6): once a second while the add-ons search, ask the
        dialog thread to redraw the running time. No window call here."""
        mon = xbmc.Monitor()
        try:
            while not self.session.closed and not self.session.done() and not mon.abortRequested():
                if mon.waitForAbort(1.0) or self.session.closed:
                    break
                try:
                    xbmc.executeJSONRPC(json.dumps({
                        'jsonrpc': '2.0', 'id': 1, 'method': 'JSONRPC.NotifyAll',
                        'params': {'sender': ADDON_ID, 'message': 'abs_tick', 'data': {'rid': self.session.rid}}}))
                except Exception:
                    pass
        finally:
            del mon

    def tick(self):
        """Dialog thread: running time of the search (stops when the last add-on ends)."""
        if self.session.closed:
            return
        if self.session.done():
            took = max([s.get('took') or 0 for s in self.session.state.values()] or [0])
            secs = took or (time.time() - self.session.started)
        else:
            secs = time.time() - self.session.started
        try:
            self.setProperty('abs.elapsed', T(30878) % secs)
        except Exception:
            pass

    def pump(self):
        """Dialog thread only: Monitor.onNotification, onAction, after a nested dialog."""
        if not self._dirty or self._busy or not self.ready or self.session.closed:
            return
        self._dirty = False
        lag = time.time() - self._dirty_at
        if lag > 2:
            _log('refresh ran %.1fs after the data arrived' % lag, xbmc.LOGWARNING)
        meta, self._pending_meta = self._pending_meta, None
        if meta:
            self._apply_meta(meta)
        self.refresh()

    def _fill_meta(self):
        """Meta thread: TMDb only, then hand the result to the dialog thread."""
        extra = tmdb_window_meta(self.session.media)
        if not extra or self.session.closed:
            return
        self._pending_meta = extra
        self.request_refresh()

    def _apply_meta(self, extra):
        """Dialog thread."""
        try:
            runtime = int(extra.pop('runtime', 0) or 0)
        except Exception:
            runtime = 0
        if runtime > 0 and not self.runtime:
            self.runtime = runtime
            _log('running time %d min - bitrate estimates on' % runtime)
            self.shown = []                   # rebuild the cards with the estimate (refresh follows)
        meta = dict(self.meta)
        for k, v in extra.items():
            if not meta.get(k):
                meta[k] = v
        self.meta = meta
        th = _theme()
        if th:
            try:
                th.lucent_window(self, meta, fanart=meta.get('fanart', ''), clearlogo=meta.get('clearlogo', ''))
            except Exception as e:
                _log('window meta: %s' % e)
        self._episode_props()

    def _episode_props(self):
        """Dialog thread: the episode name block under the plot."""
        for k, v in episode_props(self.meta).items():
            self.setProperty(k, v)

    def _focus(self, cid):
        # no <defaultcontrol>: the chips are empty until onInit fills them, and
        # Kodi then logs "Control 2300 ... can't focus". Focus once they exist.
        for _ in range(40):
            try:
                self.setFocusId(cid)
                if self.getFocusId() == cid:
                    return
            except Exception:
                pass
            xbmc.sleep(25)

    # ---- building ----
    def refresh(self):
        if not self.ready or self.session.closed:
            return
        with self.ui_lock:
            t0 = time.time()
            self.rows = self._without_discs(merge(self.session))
            t1 = time.time()
            self._status()
            self._sources()
            self.tick()
            self._chips()
            t2 = time.time()
            self._rows()
            t3 = time.time()
        if t3 - t0 > 1.0:       # 4.12.87: where a slow refresh spends its time
            _log('refresh %.1fs: merge %.1fs, heads %.1fs, cards %.1fs (%d rows, %d shown, %d built)'
                 % (t3 - t0, t1 - t0, t2 - t1, t3 - t2, len(self.rows), len(self.shown),
                    len(self._props_cache)), xbmc.LOGINFO)
        if not self._finished and self.session.done():
            self._finished = True
            self._focus_all()

    def _without_discs(self, rows):
        """4.12.86: "Always hide disc images" - every count and tab then leaves
        them out. When a search found nothing else they stay (an empty list
        would read as "no results")."""
        self.hidden_iso = 0
        if not self.hide_iso or not rows:
            return rows
        keep = [r for r in rows if not _is_iso(r['item'])]
        if not keep:
            return rows
        self.hidden_iso = len(rows) - len(keep)
        return keep

    def _focus_all(self):
        """Dialog thread, once: every add-on has finished - the All tab, and the
        focus on the best stream (row 1). 4.12.24: was the All chip, with the
        list left wherever it had been scrolled to while results came in."""
        with self.ui_lock:
            self.f_addon = self.f_quality = self.f_service = None
            self.filters = []
            self.focused_key = None
            self._status()
            self._chips()
            self._rows()
        try:
            self.getControl(self._cid()).selectItem(0)      # chip 0 = All
        except Exception:
            pass
        if self.shown:
            try:
                self.getControl(self._lid()).selectItem(0)
            except Exception:
                pass
            self._focus(self._lid())
            _log('search done - All tab, focus on the best stream')
        else:
            self._focus(self._cid())
            _log('search done - no streams, focus on the All tab')

    def _status(self):
        st = self.session.state
        lines = []
        for idx, (key, _aid, name, _tag, ok) in enumerate(self.session.addons):
            s = st[key]
            count = 0
            if s['state'] == 'searching':
                text = T(30819)
            elif s['state'] == 'done':           # playable rows only (uncached left out)
                count = sum(1 for r in self.rows if any(k == key for k, _i in r['refs']))
                text = T(30820) % count
            elif s['state'] == 'unsupported':
                text = T(30843) if key == 'aio' else (T(30844) if key == 'en' else
                                                     (T(32317) if key == 'nn' else T(30829)))
            else:
                text = T(30821)
            # 4.7.40: most streams first, then the add-ons still searching, then
            # the ones with nothing (none found / not set up / failed)
            if count:
                rank = (0, -count, idx)
            elif s['state'] == 'searching':
                rank = (1, 0, idx)
            else:
                rank = (2, 0, idx)
            lines.append((rank, key, name, s, text))
        lines.sort(key=lambda l: l[0])
        for n, (_rank, key, name, s, text) in enumerate(lines, 1):
            self.setProperty('abs.s%d.key' % n, key)
            self.setProperty('abs.s%d.name' % n, name)
            self.setProperty('abs.s%d.state' % n, s['state'])
            self.setProperty('abs.s%d.status' % n, text)
        searching = sum(1 for s in st.values() if s['state'] == 'searching')
        active = len({k for r in self.rows for k, _i in r['refs']})
        self._summary()
        if searching:
            self.setProperty('abs.subhead', T(30822) % searching)
            self.setProperty('abs.waitmsg', T(30828))
            self.setProperty('abs.empty', '')
        else:
            sub = T(30823) % (len(self.rows), active, int(time.time() - self.session.started))
            if self.filters:
                sub += '  ·  ' + T(30836) % ' + '.join(f['label'] for f in self.filters)
            if self.hidden_iso:
                sub += '  ·  ' + T(32421) % self.hidden_iso
            self.setProperty('abs.subhead', sub)
            self.setProperty('abs.waitmsg', T(30824))
            self.setProperty('abs.empty', 'true')

    def _summary(self):
        """4.12.96: under the plot while searching - streams per resolution and
        the best one found so far."""
        counts = {'4K': 0, '1080P': 0, '720P': 0, 'SD': 0}
        for r in self.rows:
            counts[r['group'] if r['group'] in counts else 'SD'] += 1
        th = _theme()
        for key, prop in (('4K', '4k'), ('1080P', '1080'), ('720P', '720'), ('SD', 'sd')):
            self.setProperty('abs.sum_%s' % prop, str(counts[key]))
            # 4.12.98: the resolution flag (chosen flags style) in place of the text
            # 5.2.1: with the Lucent flags, a colour per resolution (flags_sum,
            # tools/gen_res_summary.py) - 4K green, 1080p blue, 720p orange, SD slate
            icon = MEDIA + 'lucent/flags_sum/%s.png' % key
            if th is not None and hasattr(th, 'badge_path'):
                try:
                    icon = th.badge_path(key, MEDIA + 'lucent/flags_sum/') or icon
                except Exception:
                    pass
            self.setProperty('abs.sumicon_%s' % prop, icon)

    def _source_defs(self):
        """(name, key, state, count, took) per line: 4.12.96 - add-ons with
        streams first (most first), then the ones still searching, then the
        ones that found nothing / failed / are not set up (dimmed)."""
        st = self.session.state
        defs = []
        for idx, (key, _aid, name, _tag, ok) in enumerate(self.session.addons):
            s = st[key]['state']
            took = ''        # 4.12.97: the time next to the count read as a second count - gone
            if s == 'searching':
                defs.append(((1, 0, idx), (name, key, 'searching', '', '')))
            elif s == 'done':
                count = sum(1 for r in self.rows if any(k == key for k, _i in r['refs']))
                defs.append(((0, -count, idx) if count else (2, 0, idx),
                             (name, key, 'done' if count else 'empty', str(count), took)))
            elif s == 'failed':
                defs.append(((2, 0, idx), (name, key, 'failed', '×', took)))
            else:
                defs.append(((3, 0, idx), (name, key, 'off', '—', '')))
        # 4.11.3: add-ons only - the scraper / site chips (Torrentio, Comet ...)
        # crowded the grid with 1000s of streams and are left out
        defs.sort(key=lambda d: d[0])
        return [d for _r, d in defs][:_SRC_SLOTS]

    def _sources(self):
        """Dialog thread: fill / update the source grid (rebuilt only when the
        names change, otherwise the chips are updated in place)."""
        defs = self._source_defs()
        try:
            ctl = self.getControl(SRC_GRID)
        except Exception:
            return
        names = [(d[0], d[1]) for d in defs]
        if names != self.src_names:
            ctl.reset()
            self._li_reset(SRC_GRID)
            items = []
            for n, (name, key, state, count, took) in enumerate(defs):
                li = xbmcgui.ListItem(name, offscreen=True)
                li.setLabel2(count)
                li.setProperties({'abs.key': key, 'abs.state': state, 'abs.took': took})
                self.__dict__.setdefault('_liprops', {})[(SRC_GRID, n)] = {
                    '__label2': str(count), 'abs.state': state, 'abs.took': took}
                items.append(li)
            ctl.addItems(items)
            self.src_names = names
            return
        prev = self.__dict__.setdefault('_liprops', {})
        for n, (_name, _key, state, count, took) in enumerate(defs):
            had = prev.get((SRC_GRID, n), {})
            if had.get('__label2') == str(count) and had.get('abs.state') == state and had.get('abs.took') == took:
                continue                         # 4.12.90: no getListItem for nothing
            self._li_set(SRC_GRID, n, ctl.getListItem(n), {'__label2': count, 'abs.state': state, 'abs.took': took})

    def _chip_defs(self):
        st = self.session.state
        chips = [('all', None, T(30825), len(self.rows), '', False)]
        for key, _aid, name, _tag, ok in self.session.addons:
            if not ok:
                continue
            count = sum(1 for r in self.rows if any(k == key for k, _i in r['refs']))
            searching = st[key]['state'] == 'searching'
            if not count and not searching and key != self.f_addon:
                continue                    # 4.12.29: no empty add-on tabs once it has answered
            chips.append(('addon', key, name, count, key, searching))
        for q in _QUALITIES:
            count = sum(1 for r in self.rows if r['group'] == q)
            if count:
                chips.append(('quality', q, q.replace('P', 'p'), count, '', False))
        # 4.5.9: one chip per debrid service (4.6.1: shown from one service on)
        svc = {}
        for r in self.rows:
            code = _row_service(r)
            if code:
                svc[code] = svc.get(code, 0) + 1
        if svc:
            for code in _SERVICE_ORDER:
                if code in svc:
                    chips.append(('service', code, code, svc[code], '', False))
        return chips

    def _filter_button(self):
        """4.12.116: the header's Filter button - its label (with the number
        of filters on), hidden until there are streams."""
        label = ''
        if self.rows:
            label = T(30835) + ('  %d' % len(self.filters) if self.filters else '')
        on = 'true' if self.filters else ''
        if (label, on) != getattr(self, '_filter_btn', None):
            self._filter_btn = (label, on)
            self.setProperty('abs.filterlabel', label)
            self.setProperty('abs.filteron', on)

    def _chips(self):
        self._filter_button()
        defs = self._chip_defs()
        ctl = self.getControl(self._cid())
        same = [(d[0], d[1]) for d in defs] == [(d[0], d[1]) for d in self.chips]
        cid = self._cid()
        if not same:
            pos = ctl.getSelectedPosition()
            ctl.reset()
            self._li_reset(cid)
            ctl.addItems([xbmcgui.ListItem('', offscreen=True) for _d in defs])
            if 0 <= pos < len(defs):
                ctl.selectItem(pos)
        self.chips = defs
        prev = self.__dict__.setdefault('_liprops', {})
        for n, (kind, value, label, count, key, loading) in enumerate(defs):
            active = (kind == 'all' and not self.f_addon and not self.f_quality and not self.f_service
                      and not self.filters) or \
                     (kind == 'addon' and value == self.f_addon) or (kind == 'quality' and value == self.f_quality) or \
                     (kind == 'service' and value == self.f_service) or \
                     (kind == 'filter' and bool(self.filters))
            want = {'__label': label, '__label2': '' if loading else str(count), 'abs.key': key,
                    'abs.loading': 'true' if loading else '',
                    'abs.chipicon': _service_icon(value) if kind == 'service' else '',
                    'abs.active': 'true' if active else ''}
            had = prev.get((cid, n), {})
            if all(had.get(k) == ('' if v is None else str(v)) for k, v in want.items()):
                continue                         # 4.12.90: nothing changed - no Kodi call
            self._li_set(cid, n, ctl.getListItem(n), want)

    def _chip_rows(self):
        out = []
        for r in self.rows:
            if self.f_addon and all(k != self.f_addon for k, _i in r['refs']):
                continue
            if self.f_quality and r['group'] != self.f_quality:
                continue
            if self.f_service and _row_service(r) != self.f_service:
                continue
            out.append(r)
        return out

    def _visible_rows(self):
        return [r for r in self._chip_rows() if all(self._match(r, f) for f in self.filters)]

    # ---- filter menu ----
    def _badges(self, row):
        item = row['item']
        found = self._badge_cache.get(id(item))
        if found is None:
            th = _theme()
            try:
                found = th.badges(item.get('extraInfo', ''), row['q'],
                                   item.get('name') or item.get('display_name') or '') if th else []
            except Exception:
                found = []
            lang = getattr(th, 'LANG_BADGES', ())
            if th and not [b for b in found if b not in lang]:   # 5.2.55: Arabic alone is not a badge row
                found = self._name_badges(row, th) or found
            self._badge_cache[id(item)] = found
        return found

    def _name_badges(self, row, th):
        """4.12.29: streams with no info string (EasyNews, AIOStreams, Dex Hub,
        Usenet ...) had no badge row in their own tab - the All tab showed the
        badges of a merged twin from another add-on. Read them from the release
        name, as the detail tiles do."""
        item = row['item']
        try:
            sp = _stream_specs(item, row['q'], None, _provider(item), 1)
        except Exception:
            return []
        names = []
        for key, table in _SP_BADGE.items():
            if key == 'res':
                continue
            name = table.get(sp.get('abs.sp_%s' % key) or '')
            if name:
                names.append(name)
        extra = _SP_BADGE['hdr'].get((sp.get('abs.sp_hdr_sub') or '').strip())
        if extra and extra not in names:
            names.append(extra)                 # Dolby Vision + its HDR10 / HDR10+ layer
        if 'ATMOS' in (sp.get('abs.sp_audio_sub') or '').upper() and 'ATMOS' not in names:
            names.append('ATMOS')
        try:
            names += [b for b in th.arabic_badges(item.get('extraInfo', '')) if b not in names]
            return th.badges(' | '.join(names), row['q'], item.get('name') or item.get('display_name') or '') \
                if names else []
        except Exception:
            return []

    def _mbps(self, row):
        """Average bitrate estimate in Mbit/s: size x 8 / running time. None for
        season / show packs (one size for many episodes) or unknown size."""
        item = row['item']
        if not self.runtime or row['size'] <= 0:
            return None
        if item.get('package') or item.get('pack') or item.get('last_season'):
            return None
        return row['size'] * 8000.0 / (self.runtime * 60.0)

    def _match(self, row, f):
        kind, value, item = f['kind'], f['value'], row['item']
        if kind == 'bitrate':
            lo, hi = value
            rate = self._mbps(row)
            return rate is not None and lo <= rate < hi
        if kind == 'service':
            return _provider(item).upper() == value
        if kind == 'site':
            return _site(item).upper() == value
        if kind == 'size':
            lo, hi = value
            return row['size'] > 0 and lo <= row['size'] < hi       # unknown size fits no bucket
        if kind == 'title':
            name = _clean(item.get('display_name') or item.get('name')).upper()
            return all(w in name for w in value)
        if kind == 'iso':                       # value True = ISO only, False = hide ISO
            return _is_iso(item) == value
        if kind == 'info':
            have = self._badges(row)
            return all(w in have for w in value)
        return True

    def _filter_menu(self):
        th = _theme()
        if not th:
            return
        th._addon_root = lambda: ADDON_PATH.rstrip('/\\')       # AB Tools' own lucent_select.xml
        _t = th._t
        base = self._visible_rows()
        if not base and not self.filters:
            return
        choices = []                    # (label, kind, value, count)
        if self.filters:
            choices.append((_t('Show all results'), 'clear', None, len(self._chip_rows())))
        def counted(kind, value, label):
            n = sum(1 for r in base if self._match(r, {'kind': kind, 'value': value}))
            if 0 < n < len(base):       # a filter that keeps everything (or nothing) is no filter
                choices.append((label, kind, value, n))
        counted('iso', False, T(30847))         # shown when some (not all) results are ISO
        counted('iso', True, T(30848))
        services = sorted({_provider(r['item']).upper() for r in base} - {''})
        for s in services:
            counted('service', s, _t('Show %s only') % _pretty(s))
        for lo, hi, sid in _SIZES:
            counted('size', (lo, hi), T(sid))
        if self.runtime:
            for lo, hi, sid in _BITRATES:
                counted('bitrate', (lo, hi), T(sid))
        sites = {}
        for r in base:
            s = _site(r['item']).upper()
            if s:
                sites[s] = sites.get(s, 0) + 1
        for s in sorted(sites, key=lambda k: -sites[k])[:12]:
            counted('site', s, _t('Source: %s') % s.title())
        choices.append((_t('Filter by title...'), 'title', None, None))
        choices.append((_t('Filter by info (HDR, Atmos ...)...'), 'info', None, None))
        # 4.12.86: kept for every search, until switched off here
        choices.append((T(32423) if self.hide_iso else T(32422), 'iso_always', None,
                        self.hidden_iso or None))
        pick = th.lucent_select(_t('Filter results'), [c[0] for c in choices], _t('%s results') % len(base),
                                counts=[c[3] for c in choices])
        if pick is None or pick < 0:
            return
        label, kind, value, _n = choices[pick]
        if kind == 'iso_always':
            self.hide_iso = not self.hide_iso
            _view_set('hide_iso', self.hide_iso)
            _log('disc images: %s in every search' % ('hidden' if self.hide_iso else 'shown'))
            self.filters = [f for f in self.filters if f['kind'] != 'iso']
            with self.ui_lock:
                self.rows = self._without_discs(merge(self.session))
            return self._apply_filters()
        if kind == 'clear':
            self.filters = []
            return self._apply_filters()
        if kind == 'title':
            text = xbmcgui.Dialog().input(_t('Keywords (comma separated)'))
            words = [w.strip().upper() for w in (text or '').split(',') if w.strip()]
            if not words:
                return
            value, label = words, _t('Title: %s') % ', '.join(words)
        elif kind == 'info':
            present = []
            for r in base:
                for b in self._badges(r):
                    if b not in present:
                        present.append(b)
            present.sort(key=lambda b: th._RANK.get(b, 999))
            if not present:
                return
            sets = [set(self._badges(r)) for r in base]
            def live(checked):
                want = [present[c] for c in checked]
                pool = [s for s in sets if all(w in s for w in want)]
                out = {None: len(pool)}
                for i, b in enumerate(present):
                    out[i] = len(pool) if i in checked else sum(1 for s in pool if b in s)
                return out
            sel = th.lucent_select(_t('Filter by info'), present, multi=True,
                                   counts=[sum(1 for s in sets if b in s) for b in present], live=live)
            if not sel:
                return
            value = [present[n] for n in sel]
            label = ' + '.join(value)
        elif kind == 'service':
            label = _pretty(value)
        elif kind == 'site':
            label = value.title()
        new = self.filters + [{'kind': kind, 'value': value, 'label': label}]
        if not any(all(self._match(r, f) for f in new) for r in self._chip_rows()):
            xbmcgui.Dialog().notification(_t('Filter results'), _t('No results'), xbmcgui.NOTIFICATION_INFO, 2500)
            return
        self.filters = new
        _log('filter: %s' % ' + '.join(f['label'] for f in self.filters))
        self._apply_filters()

    def _apply_filters(self):
        with self.ui_lock:
            self.focused_key = None
            self._status()
            self._chips()
            self._rows()
        if self.shown:
            self._focus(self._lid())
            try:
                self.getControl(self._lid()).selectItem(0)
            except Exception:
                pass

    def _rows(self):
        ctl = self.getControl(self._lid())
        try:
            pos = ctl.getSelectedPosition()
            if 0 <= pos < len(self.shown):
                self.focused_key = _row_key(self.shown[pos]['item'])
        except Exception:
            pass
        shown = self._visible_rows()
        if [id(r['item']) for r in shown] == [id(r['item']) for r in self.shown] and \
                [len(r['refs']) for r in shown] == [len(r['refs']) for r in self.shown]:
            return
        items = [self._listitem(r) for r in shown]
        ctl.reset()
        if items:
            ctl.addItems(items)
        self.shown = shown
        if self.focused_key:
            for n, r in enumerate(shown):
                if _row_key(r['item']) == self.focused_key:
                    ctl.selectItem(n)
                    break
        if not shown and self.getFocusId() == self._lid():
            self.setFocusId(self._cid())

    def _listitem(self, row):
        """4.11.3: a card's properties are worked out once per row (same release,
        same add-ons, same running time) and reused by every later refresh -
        with 4000 streams Search All rebuilt every card each time an add-on
        answered (kodi.log 2026-11-19: "refresh ran 11.5s after the data arrived")."""
        props = self._row_props(row)
        # offscreen: a new row, filled before addItems and never changed after
        li = xbmcgui.ListItem(props.get('lucent.title_full') or '', offscreen=True)
        li.setProperties(props)
        return li

    def _row_props(self, row):
        """4.12.87: the card in two parts. What depends on the release only
        (badges, icons, title fit, stream details - the slow part) is built once
        per release; what depends on the add-ons that found it (their tags, the
        width left for the meta line, "found by N") is cheap and done per row.
        The cache was keyed by the add-ons too, so each add-on that answered
        rebuilt every card it shared with an earlier one - Umbrella, Fen Light
        and Red Light share most releases (kodi.log 2026-11-30 18:02:52:
        "refresh ran 8.8s after the data arrived", 1119 + 411 + 356 streams)."""
        item = row['item']
        bk = (id(item), self.runtime)
        base = self._props_cache.get(bk)
        if base is None:
            base = self._card_props(row)
            self._props_cache[bk] = base
        ntags = min(len(row['refs']), 4)
        props = dict(base['props'])
        fits = base['fits']
        meta = fits.get(ntags)
        if meta is None:
            meta = fits[ntags] = self._fit_meta(base, 680 - ntags * 74)   # 4.7.8: 22 px font
        props['lucent.meta'] = meta
        n = len(row['refs'])
        tiles = props.pop('abs.tiles', None) or {}
        props.update(tiles)
        if base['svc_count']:               # "in N add-ons" (a Usenet row names its indexer instead)
            props['abs.sp_svc_sub'] = T(32214) % n
            for k in range(1, _TILE_SLOTS + 1):           # 4.12.96: and in its tile
                if tiles.get('abs.t%d_l' % k) == T(32209):
                    props['abs.t%d_s' % k] = props['abs.sp_svc_sub']
                    break
        for i in range(4):
            key = row['refs'][i][0] if i < n else ''
            props['abs.tag_%d' % (i + 1)] = key
            props['abs.tagtxt_%d' % (i + 1)] = self.tags.get(key, ('', ''))[1] if key else ''
        return props

    def _fit_meta(self, base, meta_px):
        th = _theme()
        meta = list(base['meta'])
        if not th:
            return '  ·  '.join(meta)
        try:
            # too long: drop the site first, then the service name, keep
            # size and the bitrate estimate longest
            for drop in base['drops']:
                if len(meta) <= 1 or th._px('  ·  '.join(meta).upper()) <= meta_px:
                    break
                if drop in meta:
                    meta.remove(drop)
            while len(meta) > 1 and th._px('  ·  '.join(meta).upper()) > meta_px:
                meta.pop()
            return th._fit('  ·  '.join(meta), meta_px)
        except Exception:
            return '  ·  '.join(meta)

    def _card_props(self, row):
        """The release-only part of a card: {'props', 'meta', 'drops', 'fits',
        'svc_count'} (see _row_props)."""
        th = _theme()
        item, q = row['item'], row['q']
        provider = _provider(item)
        site = _site(item)
        size = _clean(item.get('size_label'))
        meta = []
        rate = self._mbps(row)
        rate = ('~%d Mbps' % round(rate)) if rate else ''
        # 4.12.74: a Usenet row names its indexer first (where the NZB came
        # from); "Usenet" itself is the service icon and the left tile
        usenet = (provider or '').upper() == 'USENET'
        server = _clean(item.get('abk_nn_server') or '') if usenet else ''
        # 4.12.75: news server first, then the indexer: "Premiumize · NZBGeek · 84 GB"
        for part in ((server, site, size, rate) if usenet else (provider, size, rate, site)):
            if part and part.upper() not in ('N/A', 'NA', 'NONE') and \
                    not any(part.upper() in m.upper() or m.upper() in part.upper() for m in meta):
                meta.append(part)
        drops = (rate, site) if usenet and server else (rate,) if usenet else (site, provider, rate)
        title = _clean(item.get('display_name') or item.get('name'))
        props = {'lucent.quality': q, 'lucent.lowq': 'true' if q in ('CAM', 'SCR', 'TELE', 'HC') else '',
                 'lucent.uncached': '', 'lucent.res': '', 'lucent.icon': '',
                 'abs.svc': _service_code(provider), 'abs.svcicon': ''}
        if th:
            try:
                props['lucent.title'] = th._fit(title, _TITLE_PX)
                props['lucent.title_full'] = title
                # 4.6.1: no resolution flags; service icon (AB Wizard
                # artwork, lucent/providers) under the quality pill
                icon = th._provider_icon(provider, site)
                # 4.11.2: the colour service logos (lucent/providers; B&W providers_bw since 4.8.58)
                props['abs.svcicon'] = (MEDIA + icon.replace('/providers_bw/', '/providers/')) if icon else \
                    _own_icon(provider)                      # 4.12.28: Usenet / My folders
                if (provider or '').upper() == 'USENET':      # 4.12.76: the news server's logo, NN without one
                    props['abs.svcicon'] = _news_icon(item.get('abk_nn_server')) or _own_icon(provider)
                found = self._badges(row)
            except Exception:
                found = []
        else:
            props['lucent.title'], found = title, []
            props['lucent.title_full'] = title
        # 4.8.25: details of this stream for the left-column tiles
        try:
            # n_addons 1: only abs.sp_svc_sub depends on it - set per row (_row_props)
            props.update(_stream_specs(item, q, self._mbps(row), provider, 1,
                                       pack=bool(item.get('package') or item.get('pack'))
                                       and self.session.media.get('media_type') == 'episode'))
            props.update(_spec_icons(props, th, provider))
            props['abs.tiles'] = _tiles(props)
            props.pop('abs.sp_langs', None)
        except Exception as e:
            _log('stream details: %s' % e, xbmc.LOGDEBUG)
        for n in range(7):
            props['lucent.badge_%d' % (n + 1)] = found[n] if n < len(found) else ''
            # 4.8.76: the badge in the chosen OSD Flags Style (Lucent pill otherwise)
            name = found[n] if n < len(found) else ''
            if name and th is not None and hasattr(th, 'badge_path'):
                props['lucent.badgepath_%d' % (n + 1)] = th.badge_path(name, MEDIA + 'lucent/flags/')
            else:
                props['lucent.badgepath_%d' % (n + 1)] = (MEDIA + 'lucent/flags/%s.png' % name) if name else ''
        dim = th.badge_diffuse() if th is not None and hasattr(th, 'badge_diffuse') else ('99FFFFFF', 'E6FFFFFF')
        props['lucent.badgedim'], props['lucent.badgelit'] = dim
        return {'props': props, 'meta': meta, 'drops': drops, 'fits': {},
                'svc_count': props.get('abs.sp_svc_sub') == T(32214) % 1}

    # ---- input ----
    def onClick(self, cid):
        if cid in (VIEW_BTN, VIEW_BTN_X):
            return self._toggle_view()
        if cid in (FILTER_BTN, FILTER_BTN_X):
            return self._menu(self._filter_menu)
        if cid in (CHIPS, CHIPS_X):
            pos = self.getControl(cid).getSelectedPosition()
            if 0 <= pos < len(self.chips):
                kind, value = self.chips[pos][0], self.chips[pos][1]
                if kind == 'filter':
                    return self._menu(self._filter_menu)
                with self.ui_lock:
                    # 4.12.29: one tab at a time - an add-on tab picked earlier
                    # (My folders, 0 streams) stayed on under 4K / SD / PM and
                    # every later tab showed "no sources"
                    was = {'addon': self.f_addon, 'quality': self.f_quality, 'service': self.f_service}.get(kind)
                    self.f_addon = self.f_quality = self.f_service = None
                    if kind == 'addon' and was != value:
                        self.f_addon = value
                    elif kind == 'service' and was != value:
                        self.f_service = value
                    elif kind == 'quality' and was != value:
                        self.f_quality = value
                    self.focused_key = None
                    self._chips()
                    self._rows()
                if self.shown:
                    self.setFocusId(self._lid())
        elif cid in (LIST, LIST_X):
            self._play(None)

    def _menu(self, fn, *args, **kwargs):
        """A nested dialog: no list rebuild under it, catch up when it closes."""
        self._busy += 1
        try:
            return fn(*args, **kwargs)
        finally:
            self._busy -= 1
            self.pump()

    def onAction(self, action):
        self.pump()                             # fallback: any key catches up
        aid = action.getId()
        if aid in _ACTION_BACK:
            if self.filters:                    # Back first drops the filter-menu filters
                self.filters = []
                return self._apply_filters()
            if self.getFocusId() == self._lid() and (self.f_addon or self.f_quality or self.f_service):
                self.setFocusId(self._cid())    # first Back from a filtered list: back to the chips
                return
            self.close()
            return
        if aid in _ACTION_MENU and self.getFocusId() == self._lid():
            self._menu(self._play, choose=True)
        elif aid == _ACTION_RIGHT and self.getFocusId() == LIST:      # one column only: RIGHT moves in the panel
            self._menu(self._filter_menu)

    def _current(self):
        pos = self.getControl(self._lid()).getSelectedPosition()
        return self.shown[pos] if 0 <= pos < len(self.shown) else None

    def _play(self, choose=None):
        row = self._current()
        if not row:
            return
        refs = list(row['refs'])
        # 4.7.18: an add-on tab is on - play through that add-on, not the first by priority
        if self.f_addon and not choose:
            refs = [r for r in refs if r[0] == self.f_addon] or refs
        if choose and len(refs) > 1:
            pick = xbmcgui.Dialog().contextmenu([T(30826) % self.tags[k][0] for k, _i in refs])
            if pick < 0:
                return
            refs = [refs[pick]]
        self.picked = refs[0]
        self.focused_key = _row_key(row['item'])     # 4.8.6: back on this row if it does not play
        self.next_picks = self._next_picks(row)
        self.close()

    def _next_picks(self, row):
        """4.12.115: the rows after the pick in the list on screen - the
        filtered one when a tab / chip / filter is on, All otherwise - each as
        {'key', 'ref'}, played through the tab's add-on when one is on (as a
        pick of the row would be)."""
        if not auto_next_on():
            return []
        out = []
        try:
            pos = next(n for n, r in enumerate(self.shown) if r is row)
        except StopIteration:
            return []
        for r in self.shown[pos + 1:]:
            refs = list(r['refs'])
            if self.f_addon:
                refs = [x for x in refs if x[0] == self.f_addon] or refs
            if refs:
                out.append({'key': _row_key(r['item']), 'ref': refs[0]})
            if len(out) >= _AUTO_NEXT_MAX:
                break
        return out


# ───────────────────────── entry ─────────────────────────

class _Pump(xbmc.Monitor):
    """4.6.13: created on the dialog thread, so Kodi runs onNotification there too."""

    def __init__(self, rid):
        super().__init__()
        self.rid = rid
        self.win = None

    def onNotification(self, sender, method, data):
        method = str(method)
        tick = method.endswith('abs_tick')
        if not (tick or method.endswith('abs_refresh')) or self.rid not in str(data or ''):
            return
        win = self.win
        if win is not None:
            try:
                win.tick() if tick else win.pump()
            except Exception as e:
                _log('refresh failed: %s' % e, xbmc.LOGWARNING)


class _PlayWatch(xbmc.Player):
    """4.8.6: created on the dialog thread of a REOPENED window. The add-on
    behind the last pick was only slow, not failed: its file starting now
    closes the results again."""

    def __init__(self):
        super().__init__()
        self.win = None

    def onAVStarted(self):
        win = self.win
        if win is None or _real_file() is None:
            return
        _log('the last pick started after all - closing the results')
        win.played = True
        try:
            win.close()
        except Exception:
            pass


_SAMPLE_RE = re.compile(r'(?:^|[._\-\s\[(])sample(?:[._\-\s\])]|$)', re.I)


def _is_sample(path):
    """4.12.153: a release's sample clip (…-sample.m2ts) is not the film: the
    disc service swaps it for the whole disc, or it ends in a minute."""
    from urllib.parse import unquote, urlsplit
    bare = str(path or '').split('|', 1)[0]
    if bare.lower().startswith(('http://', 'https://')):
        bare = urlsplit(bare).path
    return bool(_SAMPLE_RE.search(unquote(bare).replace('\\', '/').rsplit('/', 1)[-1]))


def _playing_file():
    """The playing file, None for nothing / TMDbHelper's dummy.mp4."""
    if not xbmc.getCondVisibility('Player.HasMedia'):
        return None
    try:
        f = xbmc.Player().getPlayingFile() or ''
    except Exception:
        f = ''
    return None if not f or f.endswith('dummy.mp4') else f


def _real_file():
    """The playing film: None also for a sample clip (4.12.153 - kodi.log
    2026-12-05 22:11:40: the sample counted as "pick playing", Search All
    quit, the disc swap failed and nothing was left)."""
    f = _playing_file()
    return None if f is None or _is_sample(f) else f


# 4.12.153: one Search All at a time. A second one (kodi.log 2026-12-05 22:09:
# AIOStreams handing a film over while the first still waited on its pick)
# takes over; the first stops instead of playing its next picks alongside.
OWNER_PROP = 'abk.search.owner'


def _superseded(rid):
    owner = xbmcgui.Window(10000).getProperty(OWNER_PROP)
    return bool(owner) and owner != rid


# Windows that mean "the add-on is still at work on the pick": Kodi's busy /
# progress / question dialogs, the add-ons' Glass "Searching for streams"
# screens and AB Tools' own resume screen (Umbrella bridge).
_PICK_WINDOWS = ('busydialog', 'busydialognocancel', 'progressdialog', 'yesnodialog', 'okdialog',
                 'selectdialog', 'contextmenu', 'numericinput',
                 'sources_playback.xml', 'progress_media.xml', 'source_progress.xml', 'abk_resume.xml')
_PICK_FIRST = 12.0          # s for the add-on to show anything at all
_PICK_QUIET = 3.0           # s with nothing on screen after that = it gave up
_PICK_MAX = 300.0           # s from pick to picture (search_nextep._PICK_TO_PLAY)


def _pick_busy():
    cond = xbmc.getCondVisibility
    if cond('System.HasActiveModalDialog') or _playing_file():  # a file opening (not TMDbHelper's dummy; a sample too)
        return True
    if xbmcgui.Window(10000).getProperty('abk.disc.busy'):     # 4.8.79: a disc image being reopened
        return True
    return any(cond('Window.IsVisible(%s)' % w) for w in _PICK_WINDOWS)


def _wait_playback(rid=None):
    """4.8.6: after a pick. True = playing (or Kodi is quitting, or - 4.12.153 -
    a newer Search All took over), False = the add-on gave up / was
    cancelled: show the results again."""
    mon = xbmc.Monitor()
    try:
        start = time.time()
        seen = False
        quiet_since = None
        while not mon.abortRequested():
            now = time.time()
            if rid and _superseded(rid):
                _log('a newer Search All took over after %.1fs - this one stops' % (now - start))
                return True
            if _real_file() and xbmc.getCondVisibility('Player.HasVideo | Player.HasAudio'):
                _log('pick playing after %.1fs' % (now - start))
                return True
            if _pick_busy():
                seen, quiet_since = True, None
            elif seen:
                if quiet_since is None:
                    quiet_since = now
                elif now - quiet_since >= _PICK_QUIET:
                    _log('pick not played (add-on finished / cancelled after %.1fs)' % (now - start))
                    return False
            elif now - start >= _PICK_FIRST:
                _log('pick not played (nothing happened in %.0fs)' % _PICK_FIRST)
                return False
            if now - start >= _PICK_MAX:
                _log('pick not played in %.0fs' % _PICK_MAX, xbmc.LOGWARNING)
                return False
            if mon.waitForAbort(0.25):
                break
        return True
    finally:
        del mon


def _tmdb_from_imdb(params, media_type):
    """4.12.48: callers that only know the IMDb id (AIOStreams' FEL catalog and
    catalogs, its "Stream selection: AB Search All") - ask TMDb /find for the
    TMDb id. For an episode the IMDb id is the show's. Fills a missing
    title / year in params from the same answer."""
    imdb = str(params.get('imdb') or '').strip()
    try:
        d = _tmdb('find/%s?external_source=imdb_id' % imdb)
    except Exception as e:
        _log('TMDb find %s failed: %s' % (imdb, e), xbmc.LOGWARNING)
        return ''
    if media_type == 'movie':
        res = d.get('movie_results') or []
        if res:
            params.setdefault('title', res[0].get('title') or '')
            params.setdefault('year', (res[0].get('release_date') or '')[:4])
    else:
        res = d.get('tv_results') or []
        if not res and d.get('tv_episode_results'):        # an episode's own IMDb id
            ep = d['tv_episode_results'][0]
            params.setdefault('season', str(ep.get('season_number') or ''))
            params.setdefault('episode', str(ep.get('episode_number') or ''))
            params.pop('imdb', None)
            return str(ep.get('show_id') or '')
        if res:
            params.setdefault('showname', res[0].get('name') or '')
    tid = str(res[0].get('id') or '') if res else ''
    _log('IMDb %s -> TMDb %s (%s)' % (imdb, tid or 'not found', media_type))
    return tid


def _focused_meta(tmdb_id, imdb=''):
    """Logo / fanart / plot of the item TMDbHelper was started from (4.12.48:
    or an AIOStreams item, matched by its IMDb id - it carries no TMDb id)."""
    info = xbmc.getInfoLabel
    ids = {info(i).strip() for i in ('ListItem.UniqueID(tmdb)', 'ListItem.Property(tmdb_id)',
                                     'ListItem.UniqueID(tvshow.tmdb)', 'ListItem.Property(tvshow.tmdb_id)')}
    imdbs = {info(i).strip() for i in ('ListItem.UniqueID(imdb)', 'ListItem.IMDBNumber')} if imdb else set()
    if not ((tmdb_id and tmdb_id in ids) or (imdb and imdb in imdbs)):
        return {}
    return {'clearlogo': info('ListItem.Art(clearlogo)') or info('ListItem.Art(tvshow.clearlogo)'),
            'fanart': info('ListItem.Art(fanart)') or info('ListItem.Art(tvshow.fanart)'),
            'plot': info('ListItem.Plot'), 'rating': info('ListItem.Rating'), 'mpaa': info('ListItem.Mpaa'),
            'genre': info('ListItem.Genre').replace(' / ', ', '), 'year': info('ListItem.Year'),
            'tvshowtitle': info('ListItem.TVShowTitle'), 'title': info('ListItem.Title'),
            'imdb': info('ListItem.UniqueID(imdb)') or info('ListItem.IMDBNumber'),
            'show_imdb': info('ListItem.UniqueID(tvshow.imdb)') or info('ListItem.Property(tvshow.imdb_id)'),
            'tvdb': info('ListItem.UniqueID(tvdb)'), 'show_tvdb': info('ListItem.UniqueID(tvshow.tvdb)'),
            'premiered': info('ListItem.Premiered')}


def replay_after_end(media):
    """4.7.23: Kodi starts the launching TMDbHelper item again when an episode
    Search All played ends by itself (search_nextep.py). That request is not
    the user's: the add-on that played the episode handles the next one with
    its own settings, so Search All does nothing."""
    from resources.lib import search_nextep
    if media.get('media_type') != 'episode' or not search_nextep.take_ended(media):
        return False
    _log('S%sE%s replayed by Kodi after its end - ignored, the add-on handles the next episode'
         % (media['season'], media['episode']))
    return True


def _settle(session, extra=(), wait=45.0):
    """4.7.44: Kodi 22 / Python 3.14 crash fix. When Search All returned while
    its search threads were still running (Dex Hub / AIOStreams finish after
    the pick), Kodi logged 'waiting on thread', waited, then tore the
    interpreter down - and its garbage collection ran a weakref callback on a
    half-freed object: SIGSEGV in CPythonInvoker::onExecutionDone (macOS crash
    reports 2026-11-09 07:38:35 / 07:45:02). The script now waits for its own
    threads (playback has already been started), drops its references and
    collects while Python is still healthy, so nothing is left for teardown."""
    session.closed = True
    session.listener = None
    threads = [t for t in list(session.threads) + list(extra) if t is not None]
    deadline = time.time() + wait
    mon = xbmc.Monitor()
    try:
        for t in threads:
            while t.is_alive() and time.time() < deadline and not mon.abortRequested():
                t.join(0.25)
    finally:
        del mon
    left = [t.name for t in threads if t.is_alive()]
    if left:
        _log('threads still running after %.0fs: %s' % (wait, ', '.join(left)), xbmc.LOGWARNING)
    del threads
    gc.collect()


def run(params):
    # TMDbHelper fills a missing {imdb}/{year}/{title}/... with "_" (seen when
    # its item details failed to load); treat those as missing so "_" never
    # reaches the scrapers as a title or year.
    params = {k: v for k, v in params.items() if str(v).strip() not in ('_', 'None')}
    media_type = 'episode' if params.get('media_type') in ('episode', 'tv', 'tvshow') else 'movie'
    tmdb_id = str(params.get('tmdb_id') or params.get('tmdb') or '').strip()
    if not tmdb_id and str(params.get('imdb') or '').startswith('tt'):
        tmdb_id = _tmdb_from_imdb(params, media_type)
    if not tmdb_id:
        _log('no tmdb_id in %s' % params, xbmc.LOGWARNING)
        return
    media = {'media_type': media_type, 'tmdb_id': tmdb_id}
    if media_type == 'episode':
        media['season'] = str(params.get('season', ''))
        media['episode'] = str(params.get('episode', ''))
        if replay_after_end(media):
            return
    addons = available_addons()
    # ?only=<key>: search one add-on only
    only = str(params.get('only') or '').strip()
    if only:
        addons = [a for a in addons if a[0] == only]
        if addons and addons[0][4]:
            xbmcgui.Dialog().notification('AB Search All', T(30988) % addons[0][2],
                                          xbmcgui.NOTIFICATION_INFO, 4000)
    if not any(ok for *_x, ok in addons):
        xbmcgui.Dialog().ok('ABUKARIM TOOLS', T(30827))
        return
    focused = _focused_meta(tmdb_id, str(params.get('imdb') or '') if media_type == 'movie' else '')
    meta = {k: v for k, v in params.items() if v and k in ('title', 'tvshowtitle', 'year', 'plot', 'fanart', 'clearlogo', 'ep_name')}
    if params.get('showname') and not meta.get('tvshowtitle'):
        meta['tvshowtitle'] = params['showname']
    # the focused item's own labels win for names: a title with "&" arrives cut from TMDbHelper's URL.
    # 4.12.164: only when it carries TMDbHelper's name (or there is none) - a list
    # that keeps its own titles (AB Last Played kept a YouTube video's title for
    # a film) must not rename the film; TMDbHelper's title comes from TMDb.
    for k in ('title', 'tvshowtitle'):
        f, p_ = (focused.get(k) or '').strip(), (meta.get(k) or '').strip()
        if f and (not p_ or f.lower().startswith(p_.lower())):
            meta[k] = focused[k]
        elif f:
            _log('focused %s "%s" is not TMDb Helper\'s "%s" - keeping TMDb Helper\'s' % (k, f, p_))
    for k, v in focused.items():
        if v and not meta.get(k):
            meta[k] = v
    # names and other ids for Umbrella (it scrapes by title / IMDb id)
    if media_type == 'episode':
        imdb = focused.get('show_imdb') or params.get('imdb') or ''
        tvdb = focused.get('show_tvdb') or params.get('tvdb') or ''
    else:
        imdb = params.get('imdb') or focused.get('imdb') or ''
        tvdb = ''
    media.update({'title': meta.get('title', ''), 'tvshowtitle': meta.get('tvshowtitle', ''),
                  'year': str(params.get('year') or meta.get('year') or ''), 'imdb': imdb if str(imdb).startswith('tt') else '',
                  'tvdb': tvdb, 'premiered': params.get('premiered') or focused.get('premiered') or ''})
    for k in ('imdb', 'show_imdb', 'tvdb', 'show_tvdb', 'premiered'):
        meta.pop(k, None)
    meta.update({'media_type': media_type, 'tmdb_id': tmdb_id})
    if media_type == 'episode':
        meta.update({'season': media['season'], 'episode': media['episode']})
        if meta.get('tvshowtitle'):          # lucent_window: title = show, ep_name = episode
            meta.setdefault('ep_name', meta.get('title', ''))
            meta['title'] = meta['tvshowtitle']
    session = Session(media, addons)
    rid = session.rid
    home = xbmcgui.Window(10000)
    old = home.getProperty(OWNER_PROP)
    if old:
        _log('Search All %s still waiting on a pick - this search (%s) takes over' % (old, rid))
    home.setProperty(OWNER_PROP, rid)
    meta_threads = []
    restore = None
    try:
        # 4.8.6: a pick that does not play opens the results again; only Back
        # in this window (no pick) ends the search.
        while True:
            if _superseded(rid):
                return
            session.closed = False
            pump = _Pump(session.rid)
            watch = _PlayWatch() if restore else None
            _fonts_ready()
            win = SearchWindow('ab_search.xml', ADDON_PATH, 'Default', '1080i', session=session, meta=meta,
                               restore=restore)
            pump.win = win
            if watch:
                watch.win = win
            win.doModal()
            session.closed = True
            pump.win = None
            if watch:
                watch.win = None
            picked, played = win.picked, win.played
            next_picks = list(getattr(win, 'next_picks', None) or [])
            meta_threads.append(getattr(win, '_meta_thread', None))
            meta = getattr(win, 'meta', None) or meta
            restore = win.snapshot()
            _publish_meta(session.rid, meta, restore.get('runtime', 0))
            del win, pump, watch
            if played or not picked:
                return
            if _after_pick(session, addons, media, picked) and _wait_playback(rid):
                return
            # 4.12.115: the next stream of the list, until one plays
            tried, total = 0, len(next_picks)
            while next_picks and auto_next_on() and not xbmc.Monitor().abortRequested():
                if _superseded(rid):
                    return
                nxt = next_picks.pop(0)
                tried += 1
                _log('pick did not play - next stream %d of %d' % (tried, total))
                xbmcgui.Dialog().notification('AB Search All', T(32490) % (tried, total),
                                              xbmcgui.NOTIFICATION_INFO, 3000)
                restore['focused_key'] = nxt['key']      # results come back on the last one tried
                if _after_pick(session, addons, media, nxt['ref']) and _wait_playback(rid):
                    return
            if _superseded(rid):
                return
            if tried:
                _log('none of the next %d stream(s) played - back to the results' % tried)
            xbmcgui.Dialog().notification('AB Search All', T(30989), xbmcgui.NOTIFICATION_INFO, 3000)
    finally:
        if home.getProperty(OWNER_PROP) == rid:
            home.clearProperty(OWNER_PROP)
            _release_widget_reload(home)
        del home
        _settle(session, meta_threads)


def _release_widget_reload(home):
    """4.12.154: the TMDbHelper widget reload held back while Search All was
    open (patcher: playback_refresh / kodi_utils) - a Kodi core deadlock in
    CDirectoryProvider when ~30 widgets change URL during a search."""
    pending = home.getProperty('abk.tmdbh.reload.pending')
    if not pending:
        return
    home.clearProperty('abk.tmdbh.reload.pending')
    home.setProperty('TMDbHelper.Widgets.Reload', pending)
    _log('TMDbHelper widget reload held during the search - applied now')


def _publish_meta(rid, meta, runtime):
    """4.8.2: what Search All knows about the item (TMDb art, plot, running
    time...) for the add-on that plays the pick - the Umbrella bridge builds
    its resume screen from it. Tagged with the search id: never reused."""
    keys = ('title', 'tvshowtitle', 'year', 'mpaa', 'genre', 'rating', 'plot', 'clearlogo', 'fanart',
            'season', 'episode', 'ep_name')
    data = {k: meta.get(k) for k in keys if meta.get(k)}
    data.update({'rid': rid, 'runtime': int(runtime or 0)})
    try:
        xbmcgui.Window(10000).setProperty('abk.search.meta', json.dumps(data))
    except Exception as e:
        _log('publish meta: %s' % e)


SRC_PROP = 'abk.lp.src'          # ISO / REMUX / BLURAY / WEB ... of the picked release
SRC_TS_PROP = 'abk.lp.src.ts'


def _remember_src(item):
    """4.8.85: the picked release's type (the Lucent badge of the 'src' family)
    for the Lucent Player's source badge - debrid links often carry no release
    name (.../00278.m2ts), so AF3's file-name test finds nothing. Cleared by the
    service when another file plays (disc_stream)."""
    home = xbmcgui.Window(10000)
    src = ''
    found = []
    th = _theme()
    if th and item:
        found = th.badges(item.get('extraInfo', ''), _quality(item),
                          item.get('name') or item.get('display_name') or '')
        src = next((b for b in found if th._FAMILY.get(b) == 'src'), '')
    if th and item and 'IMAX' in found:                # 4.8.88: IMAX badge in the player
        home.setProperty('abk.lp.imax', '1')
    else:
        home.clearProperty('abk.lp.imax')
    if src:
        home.setProperty(SRC_PROP, src)
        home.setProperty(SRC_TS_PROP, str(int(time.time())))
    else:
        home.clearProperty(SRC_PROP)
        home.clearProperty(SRC_TS_PROP)
    _log('source badge for the pick: %s' % (src or 'none'))


def _after_pick(session, addons, media, picked):
    """Hand the pick to its add-on. True = sent, False = nothing to send."""
    if not picked:
        return False
    key, index = picked
    name = dict((k, n) for k, _a, n, _t, _ok in addons).get(key, key)
    _log('picked: %s #%s' % (name, index))
    xbmcgui.Dialog().notification('AB Search All', T(30987) % name, xbmcgui.NOTIFICATION_INFO, 3500)
    xbmcgui.Window(10000).clearProperty('abk.search.nextep')     # 4.7.20: left over from 4.7.18
    try:
        from resources.lib import search_nextep
        search_nextep.mark_pick(media)
    except Exception as e:
        _log('next-episode mark: %s' % e)
    try:                                             # 4.8.81: whole discs in a debrid torrent
        from resources.lib import disc_debrid
        with session.lock:
            item = (list(session.state.get(key, {}).get('results') or []) + [None] * (index + 1))[index]
        disc_debrid.remember_pick(item or {}, _service_code(_provider(item or {})))
    except Exception as e:
        _log('disc pick: %s' % e)
    try:                                             # 4.8.85: release type for the player's source badge
        _remember_src(item or {})
    except Exception as e:
        _log('source badge: %s' % e)
    if key == 'aio':
        return _aio_play(session, index)
    if key == 'en':
        return _en_play(session, index)
    if key == 'loc':                                 # 4.10.0: play the file itself
        from resources.lib import local_folders
        return local_folders.play(item or {}, media)
    if key == 'nn':                                  # 4.11.0: the NZB over NNTP
        from resources.lib import usenet_stream
        return usenet_stream.play(item or {}, media)
    aid = dict((k, a) for k, a, _n, _t, _ok in addons)[key]
    url = session.url(key, aid, 'play', index)
    _log('play: %s' % url)
    xbmc.executebuiltin('RunPlugin(%s)' % url)
    return True
