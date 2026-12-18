# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""am_redirect.py - ABUKARIM TOOLS 5.2.36

Video add-ons that still ask for the retired Account Manager are pointed at AB Wizard.

kodi.log 2026-12-18 20:51-20:53 (Mac): the services of Fen Light, POV and
Umbrella logged "EXCEPTION: Unknown addon id 'script.module.acctmgr'" about
once a second each for up to two minutes after Kodi started, and only then
began their own work. They wait for the Account Manager's Trakt start-up
state (am_trakt_ready); since AB Wizard 4.3.0 the Account Manager is built
into AB Wizard (same setting ids, "AM Lite: Trakt startup state set to READY"
in the same log) and am_retire.py removed script.module.acctmgr, so they asked
for an add-on that is no longer there.

So, while script.module.acctmgr is not installed and AB Wizard carries the
Account Manager: in every plugin.video.* add-on, each .py file that names
'script.module.acctmgr' / "script.module.acctmgr" gets AB Wizard's id there
instead. Nothing else in the file changes. Idempotent (a fixed file no longer
names it); an add-on update that brings the old id back is fixed again at the
next start of AB Tools' service. Takes effect at the next Kodi start (the
services already running keep their loaded code). Never raises.
"""
import os

import xbmc
import xbmcvfs

OLD = 'script.module.acctmgr'
NEW = 'plugin.program.ABUKARIMwizard'
ADDONS = xbmcvfs.translatePath('special://home/addons/')
SKIP = {'plugin.program.abukarimtools', NEW}
MAX_BYTES = 2 * 1024 * 1024


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools AMRedirect] %s' % msg, level)


def _wizard_has_am():
    return os.path.isfile(os.path.join(ADDONS, NEW, 'resources', 'lib', 'acctmgr', 'migrate.py'))


def run():
    try:
        if os.path.isdir(os.path.join(ADDONS, OLD)):
            return 0                            # the old Account Manager is still here: leave its users alone
        if not _wizard_has_am():
            return 0
        fixed = []
        for name in sorted(os.listdir(ADDONS)):
            if not name.startswith('plugin.video.') or name in SKIP:
                continue
            root = os.path.join(ADDONS, name)
            for folder, _dirs, files in os.walk(root):
                for fname in files:
                    if not fname.endswith('.py'):
                        continue
                    path = os.path.join(folder, fname)
                    try:
                        if os.path.getsize(path) > MAX_BYTES:
                            continue
                        with open(path, 'rb') as handle:
                            data = handle.read()
                    except OSError:
                        continue
                    if OLD.encode() not in data:
                        continue
                    new = (data.replace(("'%s'" % OLD).encode(), ("'%s'" % NEW).encode())
                               .replace(('"%s"' % OLD).encode(), ('"%s"' % NEW).encode()))
                    if new == data:
                        continue
                    try:
                        tmp = path + '.abk-tmp'
                        with open(tmp, 'wb') as handle:
                            handle.write(new)
                        os.replace(tmp, path)
                        fixed.append(os.path.relpath(path, ADDONS))
                    except OSError as e:
                        _log('could not write %s: %s' % (path, e), xbmc.LOGWARNING)
        if fixed:
            _log('pointed %d file(s) at AB Wizard\'s Account Manager (next Kodi start): %s'
                 % (len(fixed), ', '.join(fixed)))
        return len(fixed)
    except Exception as e:
        _log('failed (ignored): %s' % e, xbmc.LOGWARNING)
        return 0
