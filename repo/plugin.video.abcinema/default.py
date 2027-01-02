# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opened from Kodi's add-on list: there is no listing, the app opens."""
import re
import sys
from urllib.parse import parse_qsl

import xbmc
import xbmcplugin

from resources.lib import common as c

p = dict(parse_qsl((sys.argv[2] if len(sys.argv) > 2 else '').lstrip('?')))
if len(sys.argv) > 1 and int(sys.argv[1]) >= 0:
    xbmcplugin.endOfDirectory(int(sys.argv[1]), False)
more = ''.join(',%s=%s' % (k, re.sub('[^a-z0-9]', '', p[k])) for k in ('tab', 'tmdb_type', 'tmdb_id') if p.get(k))
xbmc.executebuiltin('RunScript(%s%s)' % (c.ID, more))
