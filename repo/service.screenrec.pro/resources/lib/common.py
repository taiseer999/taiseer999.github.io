# -*- coding: utf-8 -*-
"""Shared helpers: logging, settings, notifications, paths."""
import logging
import os
import traceback
from logging.handlers import RotatingFileHandler

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from .strings_data import STR

ADDON_ID = 'service.screenrec.pro'
_ADDON = xbmcaddon.Addon(ADDON_ID)
ADDON_NAME = _ADDON.getAddonInfo('name')
ADDON_PATH = xbmcvfs.translatePath(_ADDON.getAddonInfo('path'))
PROFILE = xbmcvfs.translatePath(_ADDON.getAddonInfo('profile'))
ICON = os.path.join(ADDON_PATH, 'resources', 'icon.png')

try:
    os.makedirs(PROFILE, exist_ok=True)
except OSError:
    pass

LOG_FILE = os.path.join(PROFILE, 'screenrec.log')
FFMPEG_LOG = os.path.join(PROFILE, 'ffmpeg.log')

# Window properties used for script <-> service communication
HOME_WINDOW = 10000
PROP_CMD = 'screenrec.cmd'
PROP_STATE = 'screenrec.state'      # idle | countdown | recording | finalizing
PROP_ALIVE = 'screenrec.alive'      # unix time of the service heartbeat
PROP_REPORT_URL = 'screenrec.report_url'   # set by the service once the report page is up

_logger = logging.getLogger(ADDON_ID)
_logger.setLevel(logging.DEBUG)
if not _logger.handlers:
    try:
        _h = RotatingFileHandler(LOG_FILE, maxBytes=512 * 1024, backupCount=2, encoding='utf-8')
        _h.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
        _logger.addHandler(_h)
    except OSError:
        pass


PROFILE_VERSION = 5
# Recommended profile, measured on the Ugoos AM9 Pro: 960x540 sustains ~30 fps, a 2nd capture
# reader gives ~2/3 of the possible gain and more readers add almost nothing.  Sync accuracy is
# 'balanced' (x1.5, capped by what the readers can sustain): reading at exactly the source rate
# loses ~18% of frames to phase aliasing, which shows up as judder.
RECOMMENDED = {'manual_tuning': 'false', 'capture_mode': '2', 'resolution': '4', 'fps': '2', 'follow_video': 'true', 'workers': '2',
               'oversample': '1', 'quality': '2', 'encoder': '0', 'preset': '0',
               'priority': '1', 'cfr': 'false', 'remux': 'true'}


def apply_recommended_once():
    """Set the recommended profile once per PROFILE_VERSION. Folder, hotkey etc. are untouched."""
    a = addon()
    try:
        done = int(a.getSetting('profile_version') or 0)
    except ValueError:
        done = 0
    if done >= PROFILE_VERSION:
        return False
    for key, value in RECOMMENDED.items():
        a.setSetting(key, value)
    a.setSetting('profile_version', str(PROFILE_VERSION))
    return True


def addon():
    """Fresh Addon object so the latest settings are always read."""
    return xbmcaddon.Addon(ADDON_ID)


def T(string_id, *fmt):
    text = addon().getLocalizedString(string_id) or STR.get(string_id, ('', ''))[0]
    if fmt:
        try:
            return text.format(*fmt)
        except (IndexError, KeyError, ValueError):
            return text
    return text


def get_int(key, default=0):
    try:
        return int(addon().getSetting(key))
    except (TypeError, ValueError):
        return default


def get_bool(key, default=False):
    v = (addon().getSetting(key) or '').strip().lower()
    if not v:
        return default
    return v in ('true', '1', 'yes', 'on')


def get_str(key, default=''):
    return addon().getSetting(key) or default


def debug_enabled():
    return get_bool('debug', False)


def log(msg, *args):
    text = (msg % args) if args else msg
    xbmc.log('[ScreenRec] ' + text, xbmc.LOGINFO)
    _logger.info(text)


def dlog(msg, *args):
    if debug_enabled():
        text = (msg % args) if args else msg
        xbmc.log('[ScreenRec] ' + text, xbmc.LOGDEBUG)
        _logger.debug(text)


def log_exc(msg):
    tb = traceback.format_exc()
    xbmc.log('[ScreenRec] %s\n%s' % (msg, tb), xbmc.LOGERROR)
    _logger.error('%s\n%s', msg, tb)


def notify(message, ms=3000, error=False, force=False):
    if not force and not error and not get_bool('notify', True):
        return
    icon = xbmcgui.NOTIFICATION_ERROR if error else ICON
    try:
        xbmcgui.Dialog().notification(ADDON_NAME, message, icon, ms, False)
    except Exception:
        log_exc('notification failed')


def save_dir():
    p = xbmcvfs.translatePath(get_str('save_path', '/storage/videos/'))
    return p or '/storage/videos/'


def fmt_duration(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return '%d:%02d:%02d' % (h, m, s) if h else '%02d:%02d' % (m, s)


def fmt_size(num_bytes):
    n = float(num_bytes)
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return '%.0f %s' % (n, unit) if unit == 'B' else '%.1f %s' % (n, unit)
        n /= 1024.0
