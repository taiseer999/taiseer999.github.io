# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""RunScript(plugin.video.ablive)                 opens the app
RunScript(plugin.video.ablive,tab=sports)      ... on a tab: guide, channels, sports, vod
RunScript(plugin.video.ablive,player=KEY)      the play bar over a channel that was started from a row"""
import sys
import traceback

from resources.lib import common as c

if __name__ == '__main__':
    args = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    try:
        if args.get('player'):
            from resources.lib import overlay
            overlay.over_widget(args['player'])
        else:
            from resources.lib import app
            app.run(args.get('tab', 'guide'))
    except Exception:
        c.warn(traceback.format_exc())
        c.notify(c.T(30156))
