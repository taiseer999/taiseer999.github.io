# -*- coding: utf-8 -*-
"""Collect accounts back from the installed add-ons (the reverse of a sync).

Every account the Account Manager pushes out is looked for in the add-ons that
received it, and copied back into the wizard.  Trakt is left out on purpose.

Rules
  * A service the wizard already holds is not touched (nothing is overwritten).
  * Each service is taken whole from ONE add-on (token, refresh, user ... of
    the same login), the first one in the list below that has it.
  * Nothing is written to the add-ons here; "Sync now" afterwards pushes the
    collected accounts to every add-on as usual.
"""
import json
import os
import sqlite3

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from acctmgr.modules import control, log_utils

WIZ = 'plugin.program.ABUKARIMwizard'
_DATA = xbmcvfs.translatePath('special://profile/addon_data/')
_ADDONS = xbmcvfs.translatePath('special://home/addons/')

FEN, RED, GEARS = 'plugin.video.fenlight', 'plugin.video.redlight', 'plugin.video.gears'
POV, BPOV, UMB = 'plugin.video.pov', 'plugin.video.betterpov', 'plugin.video.umbrella'
RURL, DEX, ABS = 'script.module.resolveurl', 'plugin.video.dexhub', 'script.module.abscrapers'
A4K, NAJD = 'service.subtitles.a4ksubtitles', 'service.subtitles.najdsmart'
OSCOM, SUBDL = 'service.subtitles.opensubtitles-com', 'service.subtitles.subdl-com'
AIS, GEM, AIO = 'plugin.video.aisearch', 'script.module.tmdbhelper.sync.gemini', 'plugin.video.aiostreams'
MDBP, ENX = 'script.module.tmdbhelper.sync.mdblist', 'plugin.video.easynewsx'

NAMES = {FEN: 'Fen Light', RED: 'Red Light', GEARS: 'The Gears', POV: 'POV', BPOV: 'BetterPOV',
         UMB: 'Umbrella', RURL: 'ResolveURL', DEX: 'Dex Hub', ABS: 'AB Scrapers', A4K: 'a4kSubtitles',
         NAJD: 'Najd', OSCOM: 'OpenSubtitles.com', SUBDL: 'SubDL.com', AIS: 'AI Search',
         GEM: 'TMDbHelper Gemini', AIO: 'AIOStreams', MDBP: 'TMDbHelper MDBList', ENX: 'EasyNewsX',
         'abtools': 'AB Tools', 'plugin.video.themoviedb.helper': 'TMDb Helper', 'skin.master.work': 'MasterWork'}


# ------------------------------------------------------------------ readers
def _installed(aid):
    return os.path.isdir(os.path.join(_ADDONS, aid))


def _xml(aid):
    """getter for an add-on's settings (empty when not installed)."""
    if not _installed(aid):
        return None
    try:
        addon = xbmcaddon.Addon(aid)
    except Exception:
        return None

    def get(key):
        try:
            return (addon.getSetting(key) or '').strip()
        except Exception:
            return ''
    return get


def _db(aid):
    """getter for Fen Light / Red Light / The Gears settings.db."""
    path = os.path.join(_DATA, aid, 'databases', 'settings.db')
    if not (_installed(aid) and os.path.isfile(path)):
        return None
    try:
        conn = sqlite3.connect(path, timeout=3)
        rows = dict(conn.execute('SELECT setting_id, setting_value FROM settings').fetchall())
        conn.close()
    except Exception as e:
        log_utils.error('Collect accounts: %s settings.db: %s' % (aid, e))
        return None

    def get(key):
        v = rows.get(key)
        v = '' if v in (None, 'empty_setting', 'None') else str(v).strip()
        return v
    return get


def _json(aid, name):
    try:
        with open(os.path.join(_DATA, aid, name), 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _from(getter, mapping):
    """{wizard key: source key} -> {wizard key: value} (empty values dropped)."""
    if getter is None:
        return {}
    out = {}
    for wk, sk in mapping.items():
        v = getter(sk)
        if v:
            out[wk] = v
    return out


def _dex_debrid(service, mapping):
    acct = (_json(DEX, 'debrid.json').get('accounts') or {}).get(service) or {}
    return {wk: str(acct[sk]).strip() for wk, sk in mapping.items() if acct.get(sk)}


# ------------------------------------------------------------------ services
def _debrid_sources(fen_keys, pov_keys, umb_keys, rurl_keys, dex=None):
    src = []
    for aid in (FEN, RED, GEARS):
        src.append((aid, lambda a=aid: _from(_db(a), fen_keys)))
    for aid in (POV, BPOV):
        src.append((aid, lambda a=aid: _from(_xml(a), pov_keys)))
    if umb_keys:
        src.append((UMB, lambda: _from(_xml(UMB), umb_keys)))
    if rurl_keys:
        src.append((RURL, lambda: _from(_xml(RURL), rurl_keys)))
    if dex:
        src.append((DEX, lambda: _dex_debrid(*dex)))
    return src


def _services():
    rd = ('realdebrid.token', 'realdebrid.username', 'realdebrid.client_id', 'realdebrid.refresh', 'realdebrid.secret')
    return [
        # (label, wizard key that says "held", key that must be found, [(source id, reader)])
        ('Real-Debrid', 'realdebrid.token', 'realdebrid.token', _debrid_sources(
            dict(zip(rd, ('rd.token', 'rd.account_id', 'rd.client_id', 'rd.refresh', 'rd.secret'))),
            dict(zip(rd, ('rd.token', 'rd.username', 'rd.client_id', 'rd.refresh', 'rd.secret'))),
            dict(zip(rd, ('realdebridtoken', 'realdebridusername', 'realdebrid.clientid', 'realdebridrefresh', 'realdebridsecret'))),
            dict(zip(rd, ('RealDebridResolver_token', 'RealDebridResolver_login', 'RealDebridResolver_client_id',
                          'RealDebridResolver_refresh', 'RealDebridResolver_client_secret'))),
            ('realdebrid', dict(zip(rd, ('token', 'user', 'client_id', 'refresh', 'client_secret')))))),
        ('AllDebrid', 'alldebrid.token', 'alldebrid.token', _debrid_sources(
            {'alldebrid.token': 'ad.token', 'alldebrid.username': 'ad.account_id'},
            {'alldebrid.token': 'ad.token', 'alldebrid.username': 'ad.account_id'},
            {'alldebrid.token': 'alldebridtoken', 'alldebrid.username': 'alldebridusername'},
            {'alldebrid.token': 'AllDebridResolver_token'},
            ('alldebrid', {'alldebrid.token': 'token', 'alldebrid.username': 'user'}))),
        ('Premiumize', 'premiumize.token', 'premiumize.token', _debrid_sources(
            {'premiumize.token': 'pm.token', 'premiumize.username': 'pm.account_id'},
            {'premiumize.token': 'pm.token', 'premiumize.username': 'pm.account_id'},
            {'premiumize.token': 'premiumizetoken', 'premiumize.username': 'premiumizeusername'},
            {'premiumize.token': 'PremiumizeMeResolver_token'})),
        ('TorBox', 'torbox.token', 'torbox.token', _debrid_sources(
            {'torbox.token': 'tb.token'},
            {'torbox.token': 'tb.token', 'torbox.acct_id': 'tb.account_id'},
            {'torbox.token': 'torboxtoken', 'torbox.acct_id': 'torbox.username'},
            {'torbox.token': 'TorBoxResolver_apikey'},
            ('torbox', {'torbox.token': 'token', 'torbox.username': 'user'}))),
        ('OffCloud', 'offcloud.token', 'offcloud.token', _debrid_sources(
            {'offcloud.token': 'oc.token', 'offcloud.userid': 'oc.account_id'},
            {'offcloud.token': 'oc.token', 'offcloud.userid': 'oc.account_id'},
            {'offcloud.token': 'offcloudtoken'},
            {'offcloud.token': 'OffCloudResolver_apikey', 'offcloud.userid': 'OffCloudResolver_user'})),
        ('Easynews', 'easynews.username', 'easynews.password', _easynews_sources()),
        ('MDBList API key', 'mdblist.apikey', 'mdblist.apikey', [
            (MDBP, lambda: _from(_xml(MDBP), {'mdblist.apikey': 'apikey'})),
            (DEX, lambda: _from(_xml(DEX), {'mdblist.apikey': 'mdblist_api_key'})),
            (GEARS, lambda: _from(_db(GEARS), {'mdblist.apikey': 'mdblist.api_key'}))]),
        ('MDBList login', 'mdblist.token', 'mdblist.refresh', [
            (RED, lambda: _from(_db(RED), {'mdblist.token': 'mdblist.token', 'mdblist.refresh': 'mdblist.refresh',
                                           'mdblist.username': 'mdblist.user'})),
            (POV, lambda: _from(_xml(POV), {'mdblist.token': 'mdblist.token', 'mdblist.refresh': 'mdblist.refresh',
                                            'mdblist.username': 'mdblist_user', 'mdblist.expires': 'mdblist.expires'})),
            (UMB, lambda: _from(_xml(UMB), {'mdblist.token': 'mdblist.token', 'mdblist.refresh': 'mdblist.refresh.token'}))]),
        ('AIOStreams', 'aiostreams.url', 'aiostreams.password', _aio_sources()),
        ('AIOMetadata', 'aiostreams.meta', 'aiostreams.meta', [
            (AIO, lambda: _from(_xml(AIO), {'aiostreams.meta': 'meta_url'})),
            (DEX, lambda: _from(_xml(DEX), {'aiostreams.meta': 'community_aio_url'}))]),
        ('SubDL', 'subs.subdl_key', 'subs.subdl_key', [
            (A4K, lambda: _from(_xml(A4K), {'subs.subdl_key': 'subdl.apikey'})),
            (NAJD, lambda: _from(_xml(NAJD), {'subs.subdl_key': 'subdl_key'})),
            (SUBDL, lambda: _from(_xml(SUBDL), {'subs.subdl_key': 'APIKey'}))]),
        ('SubSource', 'subs.subsource_key', 'subs.subsource_key', [
            (A4K, lambda: _from(_xml(A4K), {'subs.subsource_key': 'subsource.apikey'})),
            (NAJD, lambda: _from(_xml(NAJD), {'subs.subsource_key': 'subsource_key'}))]),
        ('OpenSubtitles.com', 'subs.os_user', 'subs.os_pass', [
            (OSCOM, _oscom),
            (NAJD, lambda: _from(_xml(NAJD), {'subs.os_user': 'os_user', 'subs.os_pass': 'os_pass', 'subs.os_key': 'os_key'})),
            (A4K, lambda: _from(_xml(A4K), {'subs.os_user': 'opensubtitles.username',
                                            'subs.os_pass': 'opensubtitles.password'}))]),
    ]


def _easynews_sources():
    keys = {'easynews.username': 'easynews_user', 'easynews.password': 'easynews_password'}

    def dex():
        d = _json(DEX, 'easynews.json')
        return {k: str(d[s]) for k, s in (('easynews.username', 'user'), ('easynews.password', 'password')) if d.get(s)}
    return [(FEN, lambda: _from(_db(FEN), keys)), (RED, lambda: _from(_db(RED), keys)),
            (POV, lambda: _from(_xml(POV), keys)), (BPOV, lambda: _from(_xml(BPOV), keys)),
            (UMB, lambda: _from(_xml(UMB), {'easynews.username': 'easynews.user', 'easynews.password': 'easynews.password'})),
            (ENX, lambda: _from(_xml(ENX), {'easynews.username': 'general.username', 'easynews.password': 'general.password'})),
            (DEX, dex)]


def _oscom():
    from acctmgr.modules.auth.subtitles import OS_PUBLIC_KEY
    got = _from(_xml(OSCOM), {'subs.os_user': 'OSuser', 'subs.os_pass': 'OSpass', 'subs.os_key': 'APIKey'})
    if got.get('subs.os_key') == OS_PUBLIC_KEY:
        got.pop('subs.os_key')                 # the add-on's built-in key is not the user's
    return got


def _aio_sources():
    from acctmgr.modules.sync.aiostreams_sync import POV_SLOTS, POV_CUSTOM, RED_SLOTS, RED_CUSTOM
    from acctmgr.modules.auth.aiostreams import PUBLIC_INSTANCES
    urls = dict(PUBLIC_INSTANCES)

    def pick(get, slot_key, user_key, pass_key, url_key, slots, custom):
        if get is None:
            return {}
        uuid, pwd, slot = get(user_key), get(pass_key), get(slot_key)
        if not (uuid and pwd):
            return {}
        name = next((n for n, s in slots.items() if s == slot), '')
        url = get(url_key) if (slot == custom or not name) else urls.get(name, '')
        if not url:
            return {}
        return {'aiostreams.url': url.rstrip('/'), 'aiostreams.uuid': uuid, 'aiostreams.password': pwd}

    return [
        (POV, lambda: pick(_xml(POV), 'aio.instance', 'aio.username', 'aio.password', 'aio.custom_url', POV_SLOTS, POV_CUSTOM)),
        (BPOV, lambda: pick(_xml(BPOV), 'aio.instance', 'aio.username', 'aio.password', 'aio.custom_url', POV_SLOTS, POV_CUSTOM)),
        (RED, lambda: pick(_db(RED), 'aiostreams.instance', 'aiostreams.username', 'aiostreams.password',
                           'aiostreams.custom_url', RED_SLOTS, RED_CUSTOM)),
        (ABS, lambda: pick(_xml(ABS), 'aiostreams.instance', 'aiostreams.username', 'aiostreams.password',
                           'aiostreams.custom_url', RED_SLOTS, RED_CUSTOM)),
    ]


def _ai_found():
    """{ai.<id>_key: (value, source id)} - per key, the first add-on that has it."""
    from acctmgr.modules.sync import ai_sync, dexhub_sync
    found = {}
    order = [ai_sync.AISEARCH, ai_sync.NAJD, ai_sync.GEMINI, ai_sync.SUBDL, ai_sync.A4K, DEX]
    for aid in order:
        get = _xml(aid)
        if get is None:
            continue
        mapping = dict(ai_sync.MAP.get(aid, {}))
        if aid == ai_sync.A4K and get('general.ai_provider') not in ('', '0'):
            mapping = {}                       # a4k's key belongs to another provider than OpenAI
        for am_id, key in mapping.items():
            v = get(key)
            if v and 'ai.%s_key' % am_id not in found:
                found['ai.%s_key' % am_id] = (v, aid)
    services = (_json(DEX, 'ai.json').get('services') or {})
    for am_id, (pid, _base) in dexhub_sync.AI.items():
        v = str((services.get(pid) or {}).get('key') or '').strip()
        if v and 'ai.%s_key' % am_id not in found:
            found['ai.%s_key' % am_id] = (v, DEX)
    return found


def _tmdb_skin_found():
    """{wizard key: (value, source id)} - TMDb account and keys in TMDb Helper / the MasterWork skin."""
    from acctmgr.modules.auth import tmdb_skin as hub
    from acctmgr.modules.sync import tmdb_skin_sync as ts
    found = {}

    def add(key, value, src):
        if value and value not in ('{}', 'null') and key not in found:
            found[key] = (value, src)
    get = _xml(hub.HELPER)
    if get:
        add('tmdb.access', get('tmdb_user_token'), hub.HELPER)
        add('ai.omdb_key', get('omdb_apikey'), hub.HELPER)
        add('tmdb.fanart_key', get('fanarttv_clientkey'), hub.HELPER)
        add('tmdb.rpdb_key', get('ratingposterdb_apikey'), hub.HELPER)
    get = _xml(ts.TVDB)
    if get:
        add('tmdb.tvdb_key', get('apikey'), hub.HELPER)
    if _installed(hub.SKIN):
        add('ai.omdb_key', ts.read_skin('omdb.key'), hub.SKIN)
        add('ai.tmdb_key', ts.read_skin('tmdb_key.txt'), hub.SKIN)
        data = _json(hub.SKIN, 'tmdb_account.json')
        if data.get('session'):
            add('tmdb.skin', json.dumps(data), hub.SKIN)
            add('tmdb.username', str(data.get('user') or 'TMDb'), hub.SKIN)
    return found


def _usenet_found():
    """(provider, indexers, source id) when the wizard has no Usenet yet."""
    from acctmgr.modules.auth import usenet
    prov, idxs = usenet.master()
    if prov or idxs:
        return None
    a_prov, a_idxs = usenet.abtools_config()
    if a_prov or a_idxs:
        return a_prov, a_idxs, 'abtools'
    d = _json(DEX, 'usenet.json')
    p = next((x for x in d.get('providers') or [] if isinstance(x, dict) and x.get('host')), None)
    prov = {}
    if p:
        prov = {'host': str(p['host']), 'port': int(p.get('port') or 563), 'ssl': bool(p.get('ssl', True)),
                'user': str(p.get('user') or ''), 'password': str(p.get('password') or ''),
                'conns': int(p.get('connections') or 20)}
    idxs = [{'name': str(i.get('name') or 'Newznab'), 'url': usenet.api_url(i['url']), 'key': str(i.get('key') or '')}
            for i in d.get('indexers') or [] if isinstance(i, dict) and i.get('url') and i.get('key')]
    if prov or idxs:
        return prov, idxs, DEX
    return None


# ------------------------------------------------------------------ scan / apply
def scan():
    """[(label, {wizard key: value}, source id)] for what the wizard does not hold."""
    wiz = xbmcaddon.Addon(WIZ)
    out = []
    for label, held_key, need_key, sources in _services():
        if wiz.getSetting(held_key):
            continue
        for aid, reader in sources:
            try:
                got = reader()
            except Exception as e:
                log_utils.error('Collect accounts: %s from %s: %s' % (label, aid, e))
                got = {}
            if got.get(held_key) and got.get(need_key):
                out.append((label, got, aid))
                break
    try:
        ai = {k: v for k, v in _ai_found().items() if not wiz.getSetting(k)}
        if ai:
            srcs = sorted({NAMES.get(a, a) for _v, a in ai.values()})
            out.append(('AI servers (%d)' % len(ai), {k: v for k, (v, _a) in ai.items()}, ', '.join(srcs)))
    except Exception as e:
        log_utils.error('Collect accounts: AI: %s' % e)
    try:
        taken = {k for _l, vals, _s in out for k in vals}
        ts = {k: v for k, v in _tmdb_skin_found().items() if k not in taken and not wiz.getSetting(k)}
        if set(ts) - {'tmdb.username'}:
            out.append(('TMDb Helper + MasterWork (%d)' % len([k for k in ts if k != 'tmdb.username']),
                        {k: v for k, (v, _a) in ts.items()}, ', '.join(sorted({NAMES.get(a, a) for _v, a in ts.values()}))))
    except Exception as e:
        log_utils.error('Collect accounts: TMDb / skin: %s' % e)
    try:
        u = _usenet_found()
        if u:
            out.append(('Usenet', {'__usenet__': (u[0], u[1])}, u[2]))
    except Exception as e:
        log_utils.error('Collect accounts: Usenet: %s' % e)
    return out


def _apply(values):
    wiz = xbmcaddon.Addon(WIZ)
    for k, v in values.items():
        if k == '__usenet__':
            from acctmgr.modules.auth import usenet
            usenet._save(prov=v[0], idxs=v[1])
            continue
        if not wiz.getSetting(k):
            wiz.setSetting(k, v)
    if values.get('alldebrid.token'):
        wiz.setSetting('alldebrid.apikey', values['alldebrid.token'])   # AM keeps both
    if values.get('torbox.token') and not wiz.getSetting('torbox.auth_status'):
        wiz.setSetting('torbox.auth_status', 'Authorized')
    if values.get('aiostreams.password'):
        _aio_finish(wiz)


def _aio_finish(wiz):
    """The manifest URL needs the encrypted password - ask the server once."""
    from acctmgr.modules.auth import aiostreams
    base, uuid, pwd = wiz.getSetting('aiostreams.url'), wiz.getSetting('aiostreams.uuid'), wiz.getSetting('aiostreams.password')
    try:
        ok, msg, enc = aiostreams.verify(base, uuid, pwd)
    except Exception as e:
        ok, msg, enc = False, str(e), ''
    if ok and enc:
        wiz.setSetting('aiostreams.encrypted', enc)
        wiz.setSetting('aiostreams.manifest', aiostreams.manifest_url(base, uuid, enc))
    else:
        log_utils.error('Collect accounts: AIOStreams check failed (%s) - saved without the manifest' % msg)


SYNC = {   # label prefix -> sync call (run after collecting, when asked)
    'Real-Debrid': ('debrid_rd', 'realdebrid_auth'), 'AllDebrid': ('debrid_ad', 'alldebrid_auth'),
    'Premiumize': ('debrid_pm', 'premiumize_auth'), 'TorBox': ('torbox_sync', 'torbox_auth'),
    'OffCloud': ('offcloud_sync', 'offcloud_auth'), 'Easynews': ('easynews_sync', 'easynews_auth'),
    'MDBList': ('mdblist_sync', 'mdblist_auth'), 'AIOStreams': ('aiostreams_sync', 'aiostreams_auth'),
    'AIOMetadata': ('aiostreams_sync', 'aiostreams_auth'), 'SubDL': ('subtitles_sync', 'subtitles_auth'),
    'SubSource': ('subtitles_sync', 'subtitles_auth'), 'OpenSubtitles': ('subtitles_sync', 'subtitles_auth'),
    'TMDb Helper': ('tmdb_skin_sync', 'tmdbskin_auth'), 'AI servers': ('ai_sync', 'ai_auth'), 'Usenet': ('usenet_sync', 'usenet_auth'),
}


def _sync(labels):
    import importlib
    done = set()
    for label in labels:
        for prefix, (mod, fn) in SYNC.items():
            if label.startswith(prefix) and (mod, fn) not in done:
                done.add((mod, fn))
                try:
                    m = importlib.import_module('acctmgr.modules.sync.%s' % mod)
                    getattr(m.Auth(), fn)()
                except Exception as e:
                    log_utils.error('Collect accounts: sync %s failed: %s' % (mod, e))


def run():
    dialog = xbmcgui.Dialog()
    title = _t(30450, 'Collect accounts from add-ons')
    found = scan()
    if not found:
        dialog.ok(title, _t(30451, 'Nothing new found - the wizard already holds every account the add-ons have (Trakt is not collected).'))
        return
    rows = ['%s  [COLOR FF8F9BA6]- %s[/COLOR]' % (label, NAMES.get(src, src)) for label, _v, src in found]
    picked = dialog.multiselect(title, rows, preselect=list(range(len(rows))))
    if not picked:
        return
    for i in picked:
        _apply(found[i][1])
    labels = [found[i][0] for i in picked]
    xbmc.log('AB Wizard Collect accounts: %s' % ', '.join('%s <- %s' % (found[i][0], found[i][2]) for i in picked), xbmc.LOGINFO)
    if dialog.yesno(title, _t(30452, '%d account(s) collected.[CR]Push them to every add-on now?').replace('%d', str(len(picked)))):
        xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        try:
            _sync(labels)
        finally:
            xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
    control.notification(title, _t(30453, 'Done'))


def _t(sid, default):
    try:
        s = xbmcaddon.Addon(WIZ).getLocalizedString(sid)
        return s or default
    except Exception:
        return default
