# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_hubside.py - ABUKARIM TOOLS (4.12.168)

Home screen entry "Hub Positions": how many hubs of the Arctic Fuse 3 top
menu sit on the LEFT (beside Search and Home); the rest sit on the RIGHT
(beside Power). AF3 itself always puts menu slots 0-3 left and 4-7 right.

How AF3 splits them: shortcuts/generator/data/base/home_hubs.xml has the
lists left (0123), right (4567) and all (01234567). script.skinvariables
turns each list into an include (skinvariables-hubs-left/right/all) in
1080i/script-skinvariables-generator-includes-*.xml, and Includes_Home.xml
uses hubs-left in the left grouplists and hubs-right in the right ones (the
icon row and the submenu row).

What this does (reconcile(), run after every patch pass and by the entry):
  1. home_hubs.xml gets lists abkl1-7 / abkr1-7 (left = the first N slots,
     right = the rest; N = 4 is AF3's own split, N = 8 / 0 use "all").
  2. If the chosen split needs includes the generated file does not have
     yet, the skin's template build is run (only possible while AF3 is the
     active skin) and waited for.
  3. The four hub include sites in Includes_Home.xml are pointed at the
     chosen includes (an empty side gets no include at all). A site whose
     include is not generated yet stays on AF3's split - never a missing
     include.
The choice is kept in addon_data (af3_hubside.json), so an AF3 update or a
fresh patch run puts it back. Includes are read at skin load, so a change
reloads the skin.

Which hubs move is set by the hub order: AF3's hub editor decides which hub
is first, second, ...
"""
import glob
import json
import os
import re
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

SKIN_ID = 'skin.arctic.fuse.3'
TITLE = 'ABUKARIM TOOLS'
DEFAULT = 4
SLOTS = 8
TAG = '<!-- ABUKARIM: hub positions -->'
_WIDTH_TAG = '  <!-- ABUKARIM: hub positions width -->'
_STATE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                      'plugin.program.abukarimtools', 'af3_hubside.json')
_HUBS_XML = os.path.join('shortcuts', 'generator', 'data', 'base', 'home_hubs.xml')
_HOME_XML = os.path.join('1080i', 'Includes_Home.xml')
_LISTS_ANCHOR = re.compile(r'(<list name="all">\s*<value name="positions">01234567</value>\s*</list>)')
_LISTS_DONE = '<list name="abkl1">'
# one hub include site: an AF3 original, or one this module wrote (tagged)
_SITE_RE = re.compile(
    r'(?P<indent>[ \t]*)'
    r'(?:<include content="skinvariables-hubs-(?P<side>left|right)">'
    r'(?P<params>(?:\s*<param name="[^"]+">[^<]*</param>)+)\s*</include>'
    r'|<!-- ABUKARIM: hub positions (?P<tside>left|right) -->'
    r'(?:\s*<include content="skinvariables-hubs-[a-z0-9]+"(?: condition="[^"]*")?>'
    r'(?P<tparams>(?:\s*<param name="[^"]+">[^<]*</param>)+)\s*</include>)?)')


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools HubPositions] %s' % msg, level)


def get_left():
    try:
        with open(_STATE, 'r', encoding='utf-8') as f:
            n = int(json.load(f).get('left', DEFAULT))
        return n if 0 <= n <= SLOTS else DEFAULT
    except Exception:
        return DEFAULT


def set_left(n):
    try:
        os.makedirs(os.path.dirname(_STATE), exist_ok=True)
        with open(_STATE, 'w', encoding='utf-8') as f:
            json.dump({'left': int(n)}, f)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def label(n):
    if n >= SLOTS:
        return T(32622)                                   # all on the left
    if n <= 0:
        return T(32623)                                   # all on the right
    s = T(32624) % n                                      # first N on the left
    return '%s %s' % (s, T(32625)) if n == DEFAULT else s


def mode_label():
    return label(get_left())


def _include_for(side, n):
    """Generated include name for one side, or None for an empty side."""
    if side == 'left':
        if n <= 0:
            return None
        return 'skinvariables-hubs-' + ('all' if n >= SLOTS else 'left' if n == DEFAULT else 'abkl%d' % n)
    if n >= SLOTS:
        return None
    return 'skinvariables-hubs-' + ('all' if n <= 0 else 'right' if n == DEFAULT else 'abkr%d' % n)


def _skin_dir():
    try:
        from resources.lib import patcher
        d = patcher._resolve_addon_dir(SKIN_ID)
        if d:
            return d
    except Exception:
        pass
    d = xbmcvfs.translatePath('special://home/addons/%s/' % SKIN_ID)
    return d if os.path.isdir(d) else None


def _read(path):
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def _write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)


def _ensure_lists(skin_dir):
    """home_hubs.xml: add the abkl/abkr lists. Returns (ok, wrote)."""
    path = os.path.join(skin_dir, _HUBS_XML)
    if not os.path.isfile(path):
        return False, False
    text = _read(path)
    if _LISTS_DONE in text:
        return True, False
    if not _LISTS_ANCHOR.search(text):
        return False, False
    digits = ''.join(str(i) for i in range(SLOTS))
    parts = []
    for n in range(1, SLOTS):
        if n == DEFAULT:
            continue
        parts.append('\n        <list name="abkl%d">\n            <value name="positions">%s</value>\n        </list>'
                     '\n        <list name="abkr%d">\n            <value name="positions">%s</value>\n        </list>'
                     % (n, digits[:n], n, digits[n:]))
    text = _LISTS_ANCHOR.sub(lambda m: m.group(1) + '\n        ' + TAG + ''.join(parts), text, count=1)
    _write(path, text)
    return True, True


def _generated(skin_dir):
    """Include names in the generated files (None when there is none)."""
    names, found = set(), False
    for p in glob.glob(os.path.join(skin_dir, '1080i', 'script-skinvariables-generator-includes*.xml')):
        found = True
        try:
            names.update(re.findall(r'<include name="(skinvariables-hubs-[a-z0-9]+)"', _read(p)))
        except Exception:
            pass
    return names if found else None


def _rebuild_and_wait(skin_dir, need, timeout=40):
    """Run AF3's template build (active skin only) and wait for `need`."""
    if xbmc.getSkinDir() != SKIN_ID:
        return False
    xbmc.executebuiltin('Skin.SetString(Shortcuts.RebuildDateTime,abk_hubs_%d)' % int(time.time()))
    xbmc.executebuiltin('RunScript(script.skinvariables,"run_executebuiltin=special://skin/shortcuts/'
                        'skinvariables-build-templates.json",use_rules)')
    monitor = xbmc.Monitor()
    end = time.time() + timeout
    while time.time() < end:
        if monitor.waitForAbort(1):
            return False
        have = _generated(skin_dir) or set()
        if need <= have:
            monitor.waitForAbort(1)                    # let the writer finish
            return True
    return False


def _apply_sites(skin_dir, n, have):
    """Point the Includes_Home.xml hub sites at the split. Returns (sites, wrote)."""
    path = os.path.join(skin_dir, _HOME_XML)
    if not os.path.isfile(path):
        return 0, False
    text = _read(path)
    count = [0]

    def repl(m):
        count[0] += 1
        side = m.group('side') or m.group('tside')
        params = m.group('params') or m.group('tparams')
        indent = m.group('indent')
        if not params:                                  # unexpected form: leave it
            return m.group(0)
        want = _include_for(side, n)
        if want and want not in ('skinvariables-hubs-left', 'skinvariables-hubs-right', 'skinvariables-hubs-all') \
                and want not in have:
            want = 'skinvariables-hubs-' + side       # not generated yet: AF3's split
        if want == 'skinvariables-hubs-' + side:
            return '%s<include content="%s">%s\n%s</include>' % (indent, want, params, indent)
        if not want:
            # keep the params in a disabled include so the site can come back
            return ('%s<!-- ABUKARIM: hub positions %s -->\n%s<include content="skinvariables-hubs-%s" condition="false">%s\n%s</include>'
                    % (indent, side, indent, side, params, indent))
        return ('%s<!-- ABUKARIM: hub positions %s -->\n%s<include content="%s">%s\n%s</include>'
                % (indent, side, indent, want, params, indent))

    new = _SITE_RE.sub(repl, text)
    # the right icon row is 500 px wide (4 hubs + Power); more hubs there
    # need room or the grouplist drops them
    wide = _include_for('right', n) in have and n < DEFAULT
    plain = '<include>Home_Right_Group_Definition</include>'
    widened = ('<include content="Home_Right_Group_Definition">%s\n'
               '                <param name="width">%d</param>\n'
               '            </include>' % (_WIDTH_TAG, (SLOTS + 1) * 100))
    if wide and plain in new:
        new = new.replace(plain, widened, 1)
    elif not wide and widened in new:
        new = new.replace(widened, plain, 1)
    if new != text:
        _write(path, new)
        return count[0], True
    return count[0], False


def reconcile(skin_dir=None, wait_build=True):
    """Put the chosen split on AF3. Returns (ok, msg, wrote)."""
    try:
        skin_dir = skin_dir or _skin_dir()
        if not skin_dir:
            return True, '[hub positions] AF3 not installed - skipping.', False
        n = get_left()
        ok, wrote_lists = _ensure_lists(skin_dir)
        if not ok:
            return True, '[hub positions] home_hubs.xml not in the expected form - skipping.', False
        need = {x for x in (_include_for('left', n), _include_for('right', n)) if x}
        have = _generated(skin_dir) or set()
        built = False
        if n != DEFAULT and not need <= have and wait_build:
            built = _rebuild_and_wait(skin_dir, need)
            have = _generated(skin_dir) or set()
        sites, wrote = _apply_sites(skin_dir, n, have)
        pending = n != DEFAULT and not need <= have
        msg = '[%s] %s hub positions: %s (%d site(s))%s' % (
            SKIN_ID, 'Patched OK:' if wrote else 'Already', 'left %d / right %d' % (n, SLOTS - n), sites,
            ' - waiting for the skin template build (open Arctic Fuse 3)' if pending else '')
        return True, msg, bool(wrote or wrote_lists or built)
    except Exception as e:
        return False, '[hub positions] reconcile failed: %s' % e, False


def run():
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))              # AF3 is not installed
        return
    current = get_left()
    order = [SLOTS, 7, 6, 5, 4, 3, 2, 1, 0]
    pick = xbmcgui.Dialog().select(T(32621), [label(k) for k in order], preselect=order.index(current))
    if pick < 0:
        return
    n = order[pick]
    if n != DEFAULT and xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(32627))             # switch to AF3 first
        return
    set_left(n)
    if n != current:
        xbmcgui.Dialog().notification(TITLE, T(32626), xbmcgui.NOTIFICATION_INFO, 4000)   # building
    ok, msg, wrote = reconcile()
    _log('%d -> %s' % (n, msg))
    skin_dir = _skin_dir()
    need = {x for x in (_include_for('left', n), _include_for('right', n)) if x}
    if not ok or (n != DEFAULT and skin_dir and not need <= (_generated(skin_dir) or set())):
        xbmcgui.Dialog().ok(TITLE, T(32628))              # build did not finish
        xbmc.executebuiltin('Container.Refresh')
        return
    if xbmc.getSkinDir() == SKIN_ID and wrote:
        try:                                              # reloading now: no second reload later
            from resources.lib import patcher
            if os.path.exists(patcher._SKIN_RELOAD_MARKER):
                os.remove(patcher._SKIN_RELOAD_MARKER)
        except Exception:
            pass
        xbmc.sleep(300)
        from resources.lib.settings_engine import safe_reload_skin
        safe_reload_skin()
    else:
        xbmc.executebuiltin('Container.Refresh')
