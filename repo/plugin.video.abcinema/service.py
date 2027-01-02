# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens the app when its tab in Arctic Fuse 3 is reached."""
import xbmc

from resources.lib import af3_hub, common as c

if __name__ == '__main__':
    c.home().clearProperty(c.OPEN)
    monitor = xbmc.Monitor()
    tab = af3_hub.Tab(monitor)
    tab.start()
    monitor.waitForAbort()
