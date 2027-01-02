# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""RunScript(plugin.video.abcinema)                                 opens the app
RunScript(plugin.video.abcinema,tab=library)                     ... on a tab: home, search, library, calendar, settings
RunScript(plugin.video.abcinema,tmdb_type=tv,tmdb_id=1396)       ... on a title's page"""
import sys
import traceback

from resources.lib import common as c

if __name__ == '__main__':
    args = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    try:
        from resources.lib import app
        app.run(args.get('tab', 'home'), args.get('tmdb_type'), args.get('tmdb_id'))
    except Exception:
        c.home().clearProperty(c.OPEN)
        c.warn(traceback.format_exc())
        c.notify(c.T('error'))
