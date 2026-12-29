# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""Which ABUKARIM TOOLS service copy is the live one (3.2.18).

Window(Home).Property(abukarimtools.service.alive) holds '<version>/<origin>/<token>'.
A newer copy started after an in-place update takes the property over; the
older copy's loops see a foreign token and stop, so the new code takes effect
without a duplicate watchdog. (Copies started by the guardian via RunScript are
not managed by Kodi, so Kodi never stops them on an update - this does.)
"""
import time

import xbmcgui

PROP = 'abukarimtools.service.alive'
_token = None


def claim(value):
    global _token
    _token = value
    xbmcgui.Window(10000).setProperty(PROP, value)


def current():
    try:
        return xbmcgui.Window(10000).getProperty(PROP)
    except Exception:
        return ''


def still_mine():
    """True when this process is (still) the live service, or never claimed."""
    if _token is None:
        return True
    return current() == _token


def release():
    if _token is not None and current() == _token:
        xbmcgui.Window(10000).clearProperty(PROP)


def superseded():
    """True once a NEWER copy has taken over. An empty property (it is cleared
    for a moment while copies change) does not count."""
    if _token is None:
        return False
    now = current()
    return bool(now) and now != _token


class LiveMonitor(object):
    """5.2.88: the service's xbmc.Monitor for its background engines. It also
    reports an abort when a newer service copy is live, so after an in-place
    update every engine of the old copy ends. Before, the old Seek Preview,
    add-on tabs, next-episode watch ... worked on beside the new ones until
    Kodi was restarted (kodi.log 2026-12-29 06:48: each preview made twice).
    """
    CHECK = 1.0             # seconds between two looks at the property
    SLICE = 2.0             # a longer wait is cut into these

    def __init__(self, monitor):
        self._monitor = monitor
        self._next = 0.0
        self._over = False

    def _superseded(self):
        now = time.monotonic()
        if not self._over and now >= self._next:
            self._next = now + self.CHECK
            self._over = superseded()
        return self._over

    def abortRequested(self):
        return self._monitor.abortRequested() or self._superseded()

    def waitForAbort(self, timeout=-1):
        end = None if timeout is None or timeout < 0 else time.monotonic() + timeout
        while True:
            left = self.SLICE if end is None else min(self.SLICE, max(0.001, end - time.monotonic()))
            if self._monitor.waitForAbort(left) or self._superseded():
                return True
            if end is not None and time.monotonic() >= end:
                return False

    def __getattr__(self, name):
        return getattr(self._monitor, name)
