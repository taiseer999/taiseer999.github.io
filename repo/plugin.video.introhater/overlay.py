# SPDX-License-Identifier: GPL-3.0-or-later
#
# The skip button: a small dialog with one button, shown while playback is
# inside a segment window — the same UX as the reference Kodi add-on's overlay.
# It closes by itself when the window ends; pressing the button seeks.

import xbmc
import xbmcaddon
import xbmcgui

ADDON = xbmcaddon.Addon()

ACTION_SELECT_ITEM = 7
ACTION_NAV_BACK = 92
ACTION_PREVIOUS_MENU = 10

BUTTON_CONTROL_ID = 1001

# Kodi dialog coordinates are in the 1280x720 skin space; the button sits
# bottom-right, clear of the centre of the picture.
_BUTTON_X = 920
_BUTTON_Y = 610
_BUTTON_W = 320
_BUTTON_H = 48

# Localised "Skip <type>" strings (resources/language/.../strings.po).
STR_SKIP_BY_TYPE = {
    'intro': 32001,
    'recap': 32002,
    'credits': 32003,
    'preview': 32004,
}


def skip_label(segment_type):
    string_id = STR_SKIP_BY_TYPE.get(segment_type, STR_SKIP_BY_TYPE['intro'])
    return ADDON.getLocalizedString(string_id)


class SkipOverlay(xbmcgui.WindowDialog):
    """A one-button dialog that reports whether the viewer pressed Skip."""

    def __init__(self, label):
        super(SkipOverlay, self).__init__()
        self.pressed = False
        self.dismissed = False
        button = xbmcgui.ControlButton(
            _BUTTON_X, _BUTTON_Y, _BUTTON_W, _BUTTON_H, label,
            alignment=2,  # centre the text
        )
        self.addControl(button)
        self.setFocus(button)

    def onAction(self, action):
        action_id = action.getId()
        if action_id == ACTION_SELECT_ITEM:
            self.pressed = True
            self.close()
        elif action_id in (ACTION_NAV_BACK, ACTION_PREVIOUS_MENU):
            self.dismissed = True
            self.close()

    def show_and_wait(self, player, monitor, end_time):
        """Show the button until it is pressed, dismissed, or the segment
        window ends. Returns True only when the viewer pressed Skip.

        end_time is the segment end in seconds, or None for an open-ended
        segment (stays until pressed, dismissed, or playback stops).
        """
        self.show()
        try:
            while not monitor.abortRequested():
                if self.pressed or self.dismissed:
                    return self.pressed
                if not player.isPlaying():
                    return False
                try:
                    position = player.getTime()
                except Exception:
                    return False
                if end_time is not None and position >= end_time:
                    return False
                if monitor.waitForAbort(0.1):
                    return False
            return False
        finally:
            try:
                self.close()
            except Exception:
                pass
