# -*- coding: utf-8 -*-
"""Install a keymap so one key starts/stops recording even during video playback."""
import os

import xbmc
import xbmcvfs

from . import common as C

# index -> (keymap section, key name)
HOTKEYS = [None, ('remote', 'red'), ('remote', 'green'), ('remote', 'yellow'),
           ('remote', 'blue'), ('remote', 'record'), ('keyboard', 'f9'), ('keyboard', 'f10')]
ACTION = 'RunScript(%s,toggle)' % C.ADDON_ID
KEYMAP_FILE = 'screenrec_hotkey.xml'


def install():
    idx = C.get_int('hotkey', 0)
    folder = xbmcvfs.translatePath('special://userdata/keymaps/')
    path = os.path.join(folder, KEYMAP_FILE)
    if idx <= 0 or idx >= len(HOTKEYS):
        if os.path.exists(path):
            os.remove(path)
    else:
        section, key = HOTKEYS[idx]
        os.makedirs(folder, exist_ok=True)
        body = ('<keymap>\n'
                '  <global>\n    <%(s)s>\n      <%(k)s>%(a)s</%(k)s>\n    </%(s)s>\n  </global>\n'
                '  <FullscreenVideo>\n    <%(s)s>\n      <%(k)s>%(a)s</%(k)s>\n    </%(s)s>\n  </FullscreenVideo>\n'
                '</keymap>\n') % {'s': section, 'k': key, 'a': ACTION}
        with open(path, 'w', encoding='utf-8') as f:
            f.write(body)
    xbmc.executebuiltin('Action(reloadkeymaps)')
    C.notify(C.T(30412), ms=5000, force=True)
