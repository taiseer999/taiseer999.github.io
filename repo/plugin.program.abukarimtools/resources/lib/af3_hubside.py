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

4.12.169 - the menu positions are read from home_hubs.xml's "all" list
(addon_tabs.py adds 8 and 9 for the YouTube / Dex Hub tabs), the abkl/abkr
lists sit between begin/end markers and are rebuilt whenever "all" changes
(a stale build re-runs the template build), and the entry lists the user's
enabled hubs by name: "Left side ends at <hub>" (a count of menu slots that
counts disabled hubs too was unreadable).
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
SLOTS = 8                     # AF3's own; the real count comes from _all_positions()
TAG = '<!-- ABUKARIM: hub positions -->'
_BEGIN = '<!-- ABUKARIM: hub positions begin -->'
_END = '<!-- ABUKARIM: hub positions end -->'
_BLOCK = re.compile(r'\n?[ \t]*' + re.escape(_BEGIN) + r'.*?' + re.escape(_END), re.S)
_OLD_BLOCK = re.compile(r'\n[ \t]*<!-- ABUKARIM: hub positions -->(?:\s*<list name="abk[lr]\d+">\s*<value name="positions">\d*</value>\s*</list>)+')
_ALL_RE = re.compile(r'<list name="all">\s*<value name="positions">([0-9]+)</value>\s*</list>')
_HUBS_JSON = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'), 'script.skinvariables',
                          'nodes', 'skin.arctic.fuse.3', 'skinvariables-shortcut-hubs.json')
_WIDTH_TAG = '  <!-- ABUKARIM: hub positions width -->'
_STATE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                      'plugin.program.abukarimtools', 'af3_hubside.json')
_HUBS_XML = os.path.join('shortcuts', 'generator', 'data', 'base', 'home_hubs.xml')
_HOME_XML = os.path.join('1080i', 'Includes_Home.xml')
_LISTS_ANCHOR = re.compile(r'(<list name="all">\s*<value name="positions">[0-9]+</value>\s*</list>)')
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
        return n if 0 <= n <= 10 else DEFAULT
    except Exception:
        return DEFAULT


def set_left(n):
    _save_state(left=int(n))


def _resolve_label(text):
    """$LOCALIZE[n] / $ADDON[id n] / $INFO[...] in a hub label -> text."""
    def loc(m):
        try:
            return xbmc.getLocalizedString(int(m.group(1)))
        except Exception:
            return ''
    out = re.sub(r'\$LOCALIZE\[(\d+)\]', loc, text or '')
    if '$' in out:
        try:
            out = xbmc.getInfoLabel(out) or out
        except Exception:
            pass
    return out.strip()


def _hubs():
    """The user's hubs menu: [(position, label, enabled)] in menu order."""
    data = None
    for path in (_HUBS_JSON,):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            data = None
    if not isinstance(data, list):
        try:
            d = _skin_dir()
            with open(os.path.join(d, 'shortcuts', 'skinvariables-shortcut-hubs.json'), 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception:
            data = []
    out = []
    for x, item in enumerate(data if isinstance(data, list) else []):
        if not isinstance(item, dict):
            continue
        enabled = str(item.get('disabled', '')).lower() != 'true'
        out.append((x, _resolve_label(item.get('label', '')) or item.get('window', '?'), enabled))
    return out


def label(n, slots=SLOTS):
    if n == DEFAULT:
        return '%s %s' % (T(32629), T(32625))             # AF3's own split
    if n >= slots:
        return T(32622)                                   # all on the left
    if n <= 0:
        return T(32623)                                   # all on the right
    last = [lab for x, lab, en in _hubs() if en and x < n]
    return T(32624) % last[-1] if last else T(32623)    # left side ends at <hub>


def mode_label():
    d = _skin_dir()
    digits = _all_positions(d) if d else None
    return label(get_left(), len(digits) if digits else SLOTS)


def _include_for(side, n, slots=SLOTS):
    """Generated include name for one side, or None for an empty side."""
    if side == 'left':
        if n <= 0:
            return None
        return 'skinvariables-hubs-' + ('all' if n >= slots else 'left' if n == DEFAULT else 'abkl%d' % n)
    if n >= slots:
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


def _all_positions(skin_dir):
    """The digits of home_hubs.xml's "all" list (01234567, or 0123456789 with
    the add-on tabs), or None."""
    try:
        m = _ALL_RE.search(_read(os.path.join(skin_dir, _HUBS_XML)))
        return m.group(1) if m else None
    except Exception:
        return None


def _ensure_lists(skin_dir):
    """home_hubs.xml: (re)write the abkl/abkr lists for the current "all".
    Returns (ok, wrote)."""
    path = os.path.join(skin_dir, _HUBS_XML)
    if not os.path.isfile(path):
        return False, False
    text = _read(path)
    m = _ALL_RE.search(text)
    if not m:
        return False, False
    digits = m.group(1)
    parts = []
    for n in range(1, len(digits)):
        if n == DEFAULT:
            continue
        parts.append('\n        <list name="abkl%d">\n            <value name="positions">%s</value>\n        </list>'
                     '\n        <list name="abkr%d">\n            <value name="positions">%s</value>\n        </list>'
                     % (n, digits[:n], n, digits[n:]))
    block = '\n        ' + _BEGIN + ''.join(parts) + '\n        ' + _END
    base = _OLD_BLOCK.sub('', _BLOCK.sub('', text))
    new = _LISTS_ANCHOR.sub(lambda mm: mm.group(1) + block, base, count=1)
    if new == text:
        return True, False
    _write(path, new)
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


def _gen_mtime(skin_dir):
    t = 0
    for p in glob.glob(os.path.join(skin_dir, '1080i', 'script-skinvariables-generator-includes*.xml')):
        try:
            t = max(t, os.path.getmtime(p))
        except Exception:
            pass
    return t


def _apply_sites(skin_dir, n, have, slots):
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
        want = _include_for(side, n, slots)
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
    wide = _include_for('right', n, slots) in have and n < DEFAULT
    plain = '<include>Home_Right_Group_Definition</include>'
    widened = ('<include content="Home_Right_Group_Definition">%s\n'
               '                <param name="width">%d</param>\n'
               '            </include>' % (_WIDTH_TAG, (slots + 1) * 100))
    if wide and plain in new:
        new = new.replace(plain, widened, 1)
    elif not wide and widened in new:
        new = new.replace(widened, plain, 1)
    if new != text:
        _write(path, new)
        return count[0], True
    return count[0], False


_LAST = {'forced': False}


def _state():
    try:
        with open(_STATE, 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_state(**kw):
    d = _state()
    d.update(kw)
    try:
        os.makedirs(os.path.dirname(_STATE), exist_ok=True)
        with open(_STATE, 'w', encoding='utf-8') as f:
            json.dump(d, f)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def reconcile(skin_dir=None, wait_build=True):
    """Put the chosen split on AF3. Returns (ok, msg, wrote).

    The split's includes come from AF3's template build (script.skinvariables
    via skin_rebuild.force - also arms it for the next load when AF3 is not
    the active skin). The include sites are written right away, so the
    build's own skin reload already shows the new split. If a build ran for
    this split and still left the includes out, the sites go back to AF3's
    split instead of asking for a build on every pass."""
    _LAST['forced'] = False
    try:
        skin_dir = skin_dir or _skin_dir()
        if not skin_dir:
            return True, '[hub positions] AF3 not installed - skipping.', False
        ok, wrote_lists = _ensure_lists(skin_dir)
        if not ok:
            return True, '[hub positions] home_hubs.xml not in the expected form - skipping.', False
        digits = _all_positions(skin_dir) or '01234567'
        slots = len(digits)
        n = min(get_left(), slots)
        need = {x for x in (_include_for('left', n, slots), _include_for('right', n, slots)) if x}
        have = _generated(skin_dir) or set()
        note = ''
        if n != DEFAULT:
            key = '%s/%d' % (digits, n)
            st = _state()
            stale = wrote_lists or not need <= have
            if stale and st.get('built_for') == key and _gen_mtime(skin_dir) > float(st.get('built_at') or 0) \
                    and not need <= have:
                note = ' - the template build left them out: AF3 split kept'
            elif stale and st.get('built_for') == key and time.time() - float(st.get('built_at') or 0) < 180:
                have = have | need                           # the build started for it is still running
                note = ' - template build running'
            elif stale and wait_build:
                from resources.lib import skin_rebuild
                if skin_rebuild.force(SKIN_ID):
                    _save_state(built_for=key, built_at=time.time())
                    _LAST['forced'] = True
                    have = have | need                       # written by that build
                    note = ' - template build started'
                else:
                    note = ' - template build could not start: AF3 split kept'
            elif stale:
                note = ' - waiting for the template build'
        sites, wrote = _apply_sites(skin_dir, n, have, slots)
        msg = '[%s] %s hub positions: left %d / right %d of %d slot(s) (%d site(s))%s' % (
            SKIN_ID, 'Patched OK:' if wrote else 'Already', n, slots - n, slots, sites, note)
        return True, msg, bool(wrote)
    except Exception as e:
        return False, '[hub positions] reconcile failed: %s' % e, False


def run():
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))              # AF3 is not installed
        return
    skin_dir = _skin_dir()
    _ensure_lists(skin_dir) if skin_dir else None
    slots = len((_all_positions(skin_dir) if skin_dir else None) or '01234567')
    current = min(get_left(), slots)
    # one row per enabled hub: "left side ends at <hub>" = every menu slot up
    # to and including it goes left; plus all right
    choices, labels = [0], [T(32623)]
    for x, lab, en in _hubs():
        if en and x < slots:
            n = x + 1
            choices.append(n)
            labels.append((T(32624) % lab) + (' %s' % T(32625) if n == DEFAULT else ''))
    if DEFAULT not in choices:                            # AF3's split, even if slot 3 is a disabled hub
        choices.append(DEFAULT)
        labels.append('%s %s' % (T(32629), T(32625)))
    order = sorted(range(len(choices)), key=lambda i: choices[i])
    choices = [choices[i] for i in order]
    labels = [labels[i] for i in order]
    pre = 0
    for i, c in enumerate(choices):                       # the row showing the current split
        if c <= current:
            pre = i
    pick = xbmcgui.Dialog().select(T(32621), labels, preselect=pre)
    if pick < 0:
        return
    n = choices[pick]
    set_left(n)
    if n != current:
        xbmcgui.Dialog().notification(TITLE, T(32626), xbmcgui.NOTIFICATION_INFO, 4000)   # building
    ok, msg, wrote = reconcile()
    _log('%d -> %s' % (n, msg))
    if not ok:
        xbmcgui.Dialog().ok(TITLE, T(32628))
        xbmc.executebuiltin('Container.Refresh')
        return
    if _LAST['forced']:
        # skinvariables rebuilds the menu (30-60 s on a box) and reloads the
        # skin itself - no reload of ours on top
        try:
            from resources.lib import patcher
            if os.path.exists(patcher._SKIN_RELOAD_MARKER):
                os.remove(patcher._SKIN_RELOAD_MARKER)
        except Exception:
            pass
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
