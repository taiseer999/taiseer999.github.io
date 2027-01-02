# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""Opens the app when its tab in Arctic Fuse 3 is reached, and by itself while it is the home of the build."""
import json
import time

import xbmc
import xbmcgui

from resources.lib import af3_hub, common as c

GIVE_UP = 120           # s: waiting for the skin to settle


def dialog():
    return xbmc.getCondVisibility('System.HasModalDialog | System.HasVisibleModalDialog | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)')


class Keeper:
    """The app as the home: opened with Kodi and after AB Tools made it the home, closed when it is that no more."""

    def __init__(self):
        self.on = af3_hub.is_home()
        self.due = time.time() if self.on and c.prefs()['start'] else 0     # since when it is to be opened
        self.boot = True                                                    # ... with Kodi: on Home only
        self.close, self.quiet = False, 0

    def look(self):
        on, now = af3_hub.is_home(), time.time()
        is_open = bool(c.home().getProperty(c.OPEN))
        here = xbmcgui.getCurrentWindowId()
        if on != self.on:
            self.on, self.boot, self.quiet = on, False, 0
            self.due = now + 3 if on else 0         # by then AB Tools has asked for the new menu
            self.close = is_open                    # the skin is loaded anew only when the app is closed
        if self.close:
            if not is_open:
                self.close = False
            elif dialog() or af3_hub.loading():
                pass
            elif str(here) == c.home().getProperty(c.WINDOW):
                xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'JSONRPC.NotifyAll', 'params': {'sender': c.ID, 'message': 'close'}}))
            elif here == 10000 or here in af3_hub.TABS:
                xbmc.executebuiltin(af3_hub.LAUNCH)     # to the front first: Kodi crashes after a window was closed underneath another
            return
        if is_open and af3_hub.loading():           # the skin was loaded anew under the open app: Home lies on top of it then
            self.due, self.boot, self.quiet = now, False, 0
        if not self.due or now < self.due:
            return
        if now - self.due > GIVE_UP or xbmc.getCondVisibility('Player.HasMedia') or is_open and str(here) == c.home().getProperty(c.WINDOW):
            self.due = 0
            return
        ready = (here == 10000 if self.boot else not 13000 <= here < 13100) and not dialog() and not af3_hub.loading() and (self.boot or not af3_hub.to_come())
        self.quiet = self.quiet + 1 if ready else 0
        if self.quiet >= 4:
            self.due = self.quiet = 0
            xbmc.executebuiltin(af3_hub.LAUNCH)


if __name__ == '__main__':
    c.home().clearProperty(c.OPEN)
    c.home().clearProperty(c.WINDOW)
    monitor = xbmc.Monitor()
    tab = af3_hub.Tab(monitor)
    tab.start()
    keeper = Keeper()
    while not monitor.waitForAbort(.5):
        try:
            keeper.look()
        except Exception as e:
            c.warn('keeper: %r' % e)
