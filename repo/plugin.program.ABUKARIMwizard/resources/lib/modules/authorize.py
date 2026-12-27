"""Debrid / Trakt authorization menu - driven by the Account Manager that is
built into AB Wizard (formerly the separate script.module.acctmgr "AM" and
script.module.acctvwr "Account Viewer" add-ons).

Every action is a RunPlugin(...?action=...) call into the wizard's own am.py, which
authorizes the service once (QR / device code) and then syncs the token to
every supported add-on.  The menu reads the wizard's settings to show which
services are already authorized.
"""
import os
import sys
import xbmc
import xbmcgui
import xbmcvfs
import xbmcaddon
import xbmcplugin
from .addonvar import addon_name, addon_icon, addon_fanart, addon_path, local_string
from .utils import add_dir
from .colors import colors

AM_ID = xbmcaddon.Addon().getAddonInfo('id')     # the Account Manager lives in AB Wizard itself
AM_VIEWER_ID = AM_ID

COLOR1 = colors.color_text1
COLOR2 = colors.color_text2
COLOR3 = colors.color_text3
COLOR4 = colors.color_text4

try:
    HANDLE = int(sys.argv[1])
except (IndexError, ValueError):
    HANDLE = -1

DEBRID_ICON = os.path.join(addon_path, 'resources', 'media', 'icons', 'accounts.png')

# key -> display name, AM action prefix, settings that prove authorization
# (first non-empty one is shown as the account name), has "Acct" action,
# AM "ShowSupported_*" suffix.
SERVICES = [
    ('realdebrid', 'Real-Debrid', ('realdebrid.username', 'realdebrid.token'), True,  'Debrid'),
    ('premiumize', 'Premiumize',  ('premiumize.username', 'premiumize.token'), True,  'Debrid'),
    ('alldebrid',  'AllDebrid',   ('alldebrid.username', 'alldebrid.token'),   True,  'Debrid'),
    ('torbox',     'TorBox',      ('torbox.token',),                           True,  'Torbox'),
    ('easydebrid', 'Easy Debrid', ('easydebrid.token',),                       False, 'Easydebrid'),
    ('offcloud',   'OffCloud',    ('offcloud.userid', 'offcloud.token'),       False, 'Offcloud'),
    ('easynews',   'Easynews',    ('easynews.username',),                      False, 'Easynews'),
    ('aiostreams', 'AIOStreams',  ('aiostreams.url', 'aiostreams.uuid'),       False, 'AIOStreams'),
    ('subtitles',  'Subtitles',   ('subs.subdl_key', 'subs.subsource_key'),    False, 'Subtitles'),
    ('ai',         local_string(30432),
                   tuple('ai.%s_key' % p for p in ('gemini', 'groq', 'cerebras', 'openrouter', 'openai',
                                                   'deepseek', 'grok', 'claude', 'mistral', 'tmdb', 'omdb')),
                                                                               False, 'AI'),
    ('usenet',     'Usenet',      ('usenet.provider', 'usenet.indexers'),      False, 'Usenet'),
    ('tmdbskin',   'TMDb Helper + MasterWork',
                   ('tmdb.access', 'tmdb.skin', 'ai.tmdb_key', 'ai.omdb_key', 'tmdb.tvdb_key', 'tmdb.fanart_key', 'tmdb.rpdb_key'),
                                                                               False, 'TMDbSkin'),
    ('trakt',      'Trakt',       ('trakt.username', 'trakt.token'),           True,  'Trakt'),
    ('simkl',      'Simkl',       ('simkl.username', 'simkl.token'),           True,  'Simkl'),
    ('mdblist',    'MDBList',     ('mdblist.username', 'mdblist.apikey'),      False, 'MDBList'),
]
_BY_KEY = {s[0]: s for s in SERVICES}
_TOKEN_ONLY = {'torbox', 'easydebrid'}      # no account name stored -> just "Authorized"


def _has(addon_id):
    return xbmc.getCondVisibility(f'System.HasAddon({addon_id})')


def _am():
    try:
        from acctmgr import migrate                # one-time move from the retired add-ons
        migrate.ensure()
    except Exception:
        pass
    try:
        return xbmcaddon.Addon(AM_ID)
    except Exception:
        return None


def _am_icon(key):
    # Bundled service logos in their original brand colours (resources/media/icons/svc_*.png)
    from .glass_look import icon as _glass
    path = os.path.join(addon_path, 'resources', 'media', 'icons', f'svc_{key}.png')
    return _glass(path if os.path.isfile(path) else DEBRID_ICON)


# Services shown only when the bundled Account Manager ships their module.
_NEEDS_MODULE = {'simkl': 'simkl.py', 'aiostreams': 'aiostreams.py', 'subtitles': 'subtitles.py', 'ai': 'ai.py', 'usenet': 'usenet.py', 'tmdbskin': 'tmdb_skin.py'}
# Account Viewer is built in: every service has its viewer.
_AM_VIEWER = tuple(s[0] for s in SERVICES)
# Services where "Authorize" stays offered after the first account (several accounts in one).
_MULTI = ('subtitles', 'ai', 'usenet')


def _am_supports(key):
    mod = _NEEDS_MODULE.get(key)
    if not mod:
        return True
    path = os.path.join(addon_path, 'resources', 'lib', 'acctmgr', 'modules', 'auth', mod)
    return os.path.isfile(path)


def _run(action):
    return f'RunPlugin(plugin://{AM_ID}/?action={action})'


def _status(am, key):
    """Return the account label if the service is authorized in AM, else ''."""
    if key == 'ai':                                     # several keys: show how many
        n = 0
        for sid in _BY_KEY[key][2]:
            try:
                n += 1 if am.getSetting(sid) else 0
            except Exception:
                pass
        return '%s (%d)' % (local_string(30405), n) if n else ''
    if key == 'tmdbskin':                               # TMDb user name + number of keys
        ids = _BY_KEY[key][2]
        keys = sum(1 for sid in ids[2:] if am.getSetting(sid))
        user = (am.getSetting('tmdb.username') or 'TMDb') if any(am.getSetting(sid) for sid in ids[:2]) else ''
        return ' + '.join(x for x in (user, local_string(30455).format(keys) if keys else '') if x)
    if key == 'usenet':                                 # the news server's host
        import json as _json
        try:
            prov = _json.loads(am.getSetting('usenet.provider') or '{}')
            idxs = _json.loads(am.getSetting('usenet.indexers') or '[]')
        except Exception:
            prov, idxs = {}, []
        if not (prov or idxs):
            return ''
        return '%s + %d' % (prov.get('host') or '-', len(idxs))
    for sid in _BY_KEY[key][2]:
        try:
            val = am.getSetting(sid)
        except Exception:
            val = ''
        if val:
            if key == 'subtitles':                      # never show an API key
                return local_string(30405)
            if key == 'aiostreams':                     # show the server host, not the long URL/UUID
                from urllib.parse import urlsplit
                return urlsplit(val).netloc or val
            if key in _TOKEN_ONLY or sid.endswith(('.token', '.apikey')):
                return local_string(30405)              # Authorized
            return val
    return ''


def _not_installed():
    add_dir(COLOR3(f'[B]{local_string(30402)}[/B]'), '', '', DEBRID_ICON, addon_fanart,
            COLOR2(local_string(30403)), isFolder=False)                          # AM not installed
    add_dir(COLOR2(local_string(30404)), '', 41, DEBRID_ICON, addon_fanart,
            COLOR2(local_string(30403)), isFolder=False)                          # Install AM


def authorize_menu():
    xbmcplugin.setPluginCategory(HANDLE, local_string(30026))
    add_dir(COLOR1(f'<><> [B]{local_string(30400)}[/B] <><>'), '', '', DEBRID_ICON, addon_fanart,
            COLOR1(local_string(30401)), isFolder=False)                          # Header

    am = _am()
    if am is None:
        _not_installed()
        return

    for key, label, _ids, _acct, _sup in SERVICES:
        if not _am_supports(key):
            continue
        icon = _am_icon(key)
        state = _status(am, key)
        if state:
            row = f'{label}   {COLOR4("[" + state + "]")}'
            desc = local_string(30406).format(label, state)                       # Authorized as ...
        else:
            row = f'{label}   [COLOR FF8F9BA6][{local_string(30407)}][/COLOR]'
            desc = local_string(30408).format(label)                              # Not authorized
        add_dir(COLOR2(row), '', 27, icon, addon_fanart, COLOR2(desc), name2=key)

    if _has('plugin.video.dexhub'):
        add_dir(COLOR2(local_string(30434)), _run('dexhubViewer'), 25, DEBRID_ICON, addon_fanart,
                COLOR2(local_string(30435)), isFolder=False)                      # Dex Hub - what it holds
    add_dir(COLOR2(local_string(30450)), _run('collectAccounts'), 25, DEBRID_ICON, addon_fanart,
            COLOR2(local_string(30454)), isFolder=False)                          # Collect from add-ons
    add_dir(COLOR2(local_string(30420)), _run('allRevoke'), 25, DEBRID_ICON, addon_fanart,
            COLOR2(local_string(30421)), isFolder=False)                          # Revoke all
    add_dir(COLOR2(local_string(30422)), '', 40, DEBRID_ICON, addon_fanart,
            COLOR2(local_string(30423)), isFolder=False)                          # AM settings


def authorize_submenu(name, icon=None):
    key = name if name in _BY_KEY else None
    am = _am()
    if am is None or key is None:
        if am is None:
            _not_installed()
        return

    _key, label, _ids, has_acct, supported = _BY_KEY[key]
    icon = _am_icon(key)
    state = _status(am, key)
    xbmcplugin.setPluginCategory(HANDLE, label)

    if key == 'tmdbskin':
        _tmdbskin_rows(am, label, icon, state)
        return

    if state:
        add_dir(COLOR4(f'[B]{label}[/B]   [{state}]'), '', '', icon, addon_fanart,
                COLOR2(local_string(30406).format(label, state)), isFolder=False)
        if has_acct:
            add_dir(COLOR2(local_string(30410)), _run(f'{key}Acct'), 25, icon, addon_fanart,
                    COLOR2(local_string(30411)), isFolder=False)                  # Account info
        add_dir(COLOR2(local_string(30412)), _run(f'{key}ReSync'), 25, icon, addon_fanart,
                COLOR2(local_string(30413) if key != 'trakt' else local_string(30419)),
                isFolder=False)                                                   # Re-sync
        if key == 'trakt':
            add_dir(COLOR2(local_string(30418)), _run('traktEditSyncList'), 25, icon, addon_fanart,
                    COLOR2(local_string(30419)), isFolder=False)                  # Edit Trakt sync list
        if _has(AM_VIEWER_ID) or key in _AM_VIEWER:            # these viewers are built into AM
            add_dir(COLOR2(local_string(30414)), _run(f'{key}Viewer'), 25, icon, addon_fanart,
                    COLOR2(local_string(30415)), isFolder=False)                  # View authorized add-ons
        add_dir(COLOR3(local_string(30416)), _run(f'{key}Revoke'), 25, icon, addon_fanart,
                COLOR2(local_string(30417)), isFolder=False)                       # Revoke
        if key in _MULTI:
            add_dir(COLOR2(local_string(30424).format(label)), _run(f'{key}Auth'), 25, icon, addon_fanart,
                    COLOR2(local_string({'ai': 30433, 'usenet': 30436}.get(key, 30409))), isFolder=False)  # Add / edit accounts
    else:
        add_dir(COLOR4(f'[B]{label}[/B]   [{local_string(30407)}]'), '', '', icon, addon_fanart,
                COLOR2(local_string(30408).format(label)), isFolder=False)
        auth_desc = local_string(30425) if key == 'trakt' else local_string({'ai': 30433, 'usenet': 30436}.get(key, 30409))
        add_dir(COLOR2(local_string(30424).format(label)), _run(f'{key}Auth'), 25, icon, addon_fanart,
                COLOR2(auth_desc), isFolder=False)                                # Authorize

    if key == 'aiostreams':
        add_dir(COLOR2(local_string(30430)), _run('aiostreamsMeta'), 25, icon, addon_fanart,
                COLOR2(local_string(30431)), isFolder=False)                  # AIOMetadata (optional)
    add_dir(COLOR2(local_string(30426)), _run(f'ShowSupported_{supported}'), 25, icon, addon_fanart,
            COLOR2(local_string(30427)), isFolder=False)                          # Supported add-ons


def _tmdbskin_rows(am, label, icon, state):
    """TMDb Helper + MasterWork: the TMDb account, all keys, and the way to Trakt / MDBList."""
    def row(text, action, desc, color=COLOR2):
        add_dir(color(local_string(text)), _run(action), 25, icon, addon_fanart, COLOR2(local_string(desc)), isFolder=False)
    add_dir(COLOR4(f'[B]{label}[/B]   [{state or local_string(30407)}]'), '', '', icon, addon_fanart,
            COLOR2(local_string(30456)), isFolder=False)
    row(30511, 'tmdbhOnlyAuth', 30521)                                            # TMDb Helper alone
    row(30497, 'tmdbskinLoginAuth', 30457)                                        # TMDb account
    row(30498, 'tmdbskinAuth', 30458)                                             # keys, by phone
    for key in ('trakt', 'mdblist'):
        s = _status(am, key)
        name = _BY_KEY[key][1]
        add_dir(COLOR2(f'{name}   ') + (COLOR4(f'[{s}]') if s else f'[COLOR FF8F9BA6][{local_string(30407)}][/COLOR]'),
                '', 27, _am_icon(key), addon_fanart, COLOR2(local_string(30459)), name2=key)
    if state:
        row(30412, 'tmdbskinReSync', 30413)
    row(30414, 'tmdbskinViewer', 30415)
    if state:
        row(30416, 'tmdbskinRevoke', 30417, COLOR3)
    if am.getSetting('tmdbh.only'):
        row(30522, 'tmdbhOnlyRevoke', 30521, COLOR3)
    row(30426, 'ShowSupported_TMDbSkin', 30427)


def open_am_settings():
    # Account Manager settings are the "Accounts" tabs of the wizard's own settings.
    xbmc.executebuiltin(f'Addon.OpenSettings({AM_ID})')


def install_am():
    """Kept for old menu links (mode 41): the Account Manager is built in now."""
    xbmc.executebuiltin('Container.Refresh')
