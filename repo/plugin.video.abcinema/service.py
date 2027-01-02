# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens the app when its tab in Arctic Fuse 3 is reached."""
import xbmc
import xbmcgui

from resources.lib import af3_hub, common as c

if __name__ == '__main__':
    c.home().clearProperty(c.OPEN)
    monitor = xbmc.Monitor()
    tab = af3_hub.Tab(monitor)
    tab.start()
    if af3_hub.is_home() and c.prefs()['start']:        # the home of the build: it opens with Kodi
        quiet = 0
        for _ in range(600):
            if monitor.waitForAbort(.5) or c.home().getProperty(c.OPEN) or xbmc.getCondVisibility('Player.HasMedia'):
                break
            ready = xbmcgui.getCurrentWindowId() == 10000 and not xbmc.getCondVisibility('System.HasModalDialog | System.HasVisibleModalDialog')
            quiet = quiet + 1 if ready else 0
            if quiet >= 4:
                xbmc.executebuiltin(af3_hub.LAUNCH)
                break
    monitor.waitForAbort()
