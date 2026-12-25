# SPDX-License-Identifier: GPL-3.0-or-later
#
# Tiny settings accessors, mirroring the reference Kodi add-on's addon_settings
# module: one place that reads Kodi settings so the rest of the code never
# touches xbmcaddon directly.

import xbmcaddon

ADDON = xbmcaddon.Addon()


def setting(setting_id):
    """Return a setting as a string ('' when unset)."""
    try:
        return ADDON.getSetting(setting_id) or ''
    except Exception:
        return ''


def setting_bool(setting_id):
    """Return a boolean setting. Falls back to parsing the string form."""
    try:
        return bool(ADDON.getSettingBool(setting_id))
    except Exception:
        return setting(setting_id).strip().lower() == 'true'


def setting_int(setting_id, default=0):
    """Return an integer setting, or default when unset/unparseable."""
    try:
        return int(ADDON.getSettingInt(setting_id))
    except Exception:
        pass
    try:
        return int(float(setting(setting_id)))
    except (TypeError, ValueError):
        return default


def setting_float(setting_id, default=0.0):
    """Return a float setting, or default when unset/unparseable."""
    try:
        return float(ADDON.getSettingNumber(setting_id))
    except Exception:
        pass
    try:
        return float(setting(setting_id))
    except (TypeError, ValueError):
        return default
