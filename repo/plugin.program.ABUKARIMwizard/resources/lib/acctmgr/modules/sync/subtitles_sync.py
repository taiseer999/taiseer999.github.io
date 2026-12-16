# -*- coding: utf-8 -*-
"""Push the subtitle accounts saved in the wizard to every installed subtitle add-on.

                         SubDL key      SubSource key     OpenSubtitles.com login (+ own API key)
  a4kSubtitles           subdl.apikey   subsource.apikey  opensubtitles.username / .password
  Najd Smart Subtitles   subdl_key      subsource_key     os_user / os_pass (os_key)
  SubDL.com              APIKey         -                 -
  OpenSubtitles.com      -              -                 OSuser / OSpass (APIKey)

An own OpenSubtitles API key is written only when one was given; otherwise
each add-on keeps its built-in key.
"""
import xbmc
import xbmcaddon
import xbmcvfs

from acctmgr.modules import control
from acctmgr.modules import log_utils

translatePath = xbmcvfs.translatePath
exists = xbmcvfs.exists

A4K = 'service.subtitles.a4ksubtitles'
NAJD = 'service.subtitles.najdsmart'
SUBDL = 'service.subtitles.subdl-com'
OSCOM = 'service.subtitles.opensubtitles-com'

SUPPORTED = (
    ('a4kSubtitles', A4K),
    ('Najd Smart Subtitles', NAJD),
    ('SubDL.com', SUBDL),
    ('OpenSubtitles.com', OSCOM),
)

LEGACY_KEYS = ()


def master():
    return {k: control.setting('subs.%s' % k) or '' for k in ('subdl_key', 'subsource_key', 'os_user', 'os_pass', 'os_key')}


def authorized():
    m = master()
    return bool(m['subdl_key'] or m['subsource_key'] or m['os_user'])


def installed(addon_id):
    return exists(translatePath('special://home/addons/%s/' % addon_id))


def _wanted(addon_id, m):
    """Settings each add-on should hold for the keys AM has (empty ones are skipped)."""
    w = {}
    if addon_id == A4K:
        if m['subdl_key']:
            w.update({'subdl.apikey': m['subdl_key'], 'subdl.enabled': 'true'})
        if m['subsource_key']:
            w.update({'subsource.apikey': m['subsource_key'], 'subsource.enabled': 'true'})
    elif addon_id == NAJD:
        if m['subdl_key']:
            w.update({'subdl_key': m['subdl_key'], 'use_subdl': 'true'})
        if m['subsource_key']:
            w.update({'subsource_key': m['subsource_key'], 'use_subsource': 'true'})
    elif addon_id == SUBDL:
        if m['subdl_key']:
            w.update({'APIKey': m['subdl_key']})
    if m['os_user'] and m['os_pass']:
        if addon_id == A4K:
            w.update({'opensubtitles.username': m['os_user'], 'opensubtitles.password': m['os_pass'],
                      'opensubtitles.enabled': 'true'})
        elif addon_id == NAJD:
            w.update({'os_user': m['os_user'], 'os_pass': m['os_pass'], 'use_opensubtitles': 'true'})
            if m['os_key']:
                w['os_key'] = m['os_key']
        elif addon_id == OSCOM:
            w.update({'OSuser': m['os_user'], 'OSpass': m['os_pass']})
            if m['os_key']:
                w['APIKey'] = m['os_key']
    return w


# Cleared on revoke - only when they still hold AM's value, so a key typed into
# an add-on by hand is left alone.
_REVOKE = {
    A4K: (('subdl.apikey', 'subdl_key'), ('subsource.apikey', 'subsource_key')),
    NAJD: (('subdl_key', 'subdl_key'), ('subsource_key', 'subsource_key')),
    SUBDL: (('APIKey', 'subdl_key'),),
    OSCOM: (),
}
_REVOKE_OS = {
    A4K: (('opensubtitles.username', 'os_user'), ('opensubtitles.password', 'os_pass')),
    NAJD: (('os_user', 'os_user'), ('os_pass', 'os_pass'), ('os_key', 'os_key')),
    OSCOM: (('OSuser', 'os_user'), ('OSpass', 'os_pass')),     # APIKey: back to its default below
}


def _drop_legacy():
    """AM 1.2.1f could hold an OpenSubtitles login; forget it (add-ons are not touched)."""
    for k in LEGACY_KEYS:
        try:
            if control.setting(k):
                control.setSetting(k, '')
        except Exception:
            pass


class Auth:

    def subtitles_auth(self):
        _drop_legacy()
        m = master()
        for label, addon_id in SUPPORTED:
            if not installed(addon_id):
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                for k, v in _wanted(addon_id, m).items():
                    if addon.getSetting(k) != v:
                        addon.setSetting(k, v)
                        xbmc.sleep(50)
            except Exception as e:
                log_utils.error('%s subtitles sync failed: %s' % (label, e))

    def revoke_opensubtitles(self):
        m = master()
        for label, addon_id in SUPPORTED:
            if addon_id not in _REVOKE_OS or not installed(addon_id):
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                for setting_id, am_key in _REVOKE_OS[addon_id]:
                    if m[am_key] and addon.getSetting(setting_id) == m[am_key]:
                        addon.setSetting(setting_id, '')
                if addon_id == OSCOM and m['os_key'] and addon.getSetting('APIKey') == m['os_key']:
                    from acctmgr.modules.auth.subtitles import OS_PUBLIC_KEY
                    addon.setSetting('APIKey', OS_PUBLIC_KEY)
            except Exception as e:
                log_utils.error('%s OpenSubtitles revoke failed: %s' % (label, e))

    def subtitles_revoke(self):
        self.revoke_opensubtitles()
        m = master()
        for label, addon_id in SUPPORTED:
            if not installed(addon_id):
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                for setting_id, am_key in _REVOKE[addon_id]:
                    if m[am_key] and addon.getSetting(setting_id) == m[am_key]:
                        addon.setSetting(setting_id, '')
            except Exception as e:
                log_utils.error('%s subtitles revoke failed: %s' % (label, e))

    def status_lines(self):
        m = master()
        lines = [
            '[B]SubDL API key:[/B]  %s' % ('set' if m['subdl_key'] else '-'),
            '[B]SubSource API key:[/B]  %s' % ('set' if m['subsource_key'] else '-'),
            '[B]OpenSubtitles.com:[/B]  %s' % (m['os_user'] or '-'),
            '',
        ]
        for label, addon_id in SUPPORTED:
            if not installed(addon_id):
                lines.append('%s:  [COLOR FF8F9BA6]not installed[/COLOR]' % label)
                continue
            wanted = _wanted(addon_id, m)
            if addon_id == NAJD and m['os_user'] and not m['os_key']:
                lines.append('%s (OpenSubtitles):  [COLOR FF8F9BA6]needs your own API key[/COLOR]' % label)
            if not wanted:
                lines.append('%s:  [COLOR FF8F9BA6]nothing to sync[/COLOR]' % label)
                continue
            try:
                addon = xbmcaddon.Addon(addon_id)
                ok = all(addon.getSetting(k) == v for k, v in wanted.items())
            except Exception:
                ok = False
            lines.append('%s:  %s' % (label, '[COLOR FF3FD17A]authorized[/COLOR]' if ok
                                      else '[COLOR FFE05252]not synced[/COLOR]'))
        return '\n'.join(lines)
