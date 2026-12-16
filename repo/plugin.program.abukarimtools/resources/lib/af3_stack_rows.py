# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_stack_rows.py - 5.2.17: Arctic Fuse 3 hub widgets with a Stacked row under
them (Stacked_Folder / Stacked_* "follows the row above").

Stock behaviour (Standard hub layout): the focused row sits at a fixed spot,
the stacked row under it is cut off by the bottom of the screen, and when the
stacked row is focused the parent row stays half-visible above it.

Wanted:
  * parent row focused -> both rows rise, the stacked row is fully on screen
  * stacked row focused -> the parent row above disappears

How (no Python at run time, all skin conditions):
  generator  base/home_widgets_standard.xml     two lists built from the menu:
                                                abk_stack_parents  = OR of Control.HasFocus(<parent id>)
                                                abk_stack_children = OR of Control.HasFocus(<stacked id>)
             base/home_widgets_combined_info.xml  abk_stack_parents for the info panels
             parts/widgets_grouplist.xmltemplate  param abk_stackrise -> grouplist
             parts/widgets_row.xmltemplate        each row fades out while the row
                                                under it is a focused stacked row
             parts/widgets_combined_info.xmltemplate  param abk_rise -> info panel
                                                (Control.IsVisible(602): Standard layout only)
  1080i/Includes_Hubs.xml  Hub_Widgets_Grouplist: slide up ABK_RISE while a
                           stack parent has focus; Hub_Combined_Info: that
                           row's info panel fades (the risen row covers it).
A value missing from the generator (skin updated, not rebuilt yet) formats to
'' -> "[ false]", so every new condition is simply false until the rebuild.
The generator files are not part of skinvariables' hash: when they change,
skin_rebuild.force() regenerates the menus.
"""

import os
import re
import threading

import xbmc
import xbmcvfs

AF3_ID = 'skin.arctic.fuse.3'
RISE = 300          # px the two rows rise (stacked Card/Poster row fully on screen)
_TAG = '[AbukarimTools StackRows]'
_LOCK = threading.Lock()

GEN = 'shortcuts/generator/data/'
F_STANDARD = GEN + 'base/home_widgets_standard.xml'
F_INFO = GEN + 'base/home_widgets_combined_info.xml'
F_GROUPLIST = GEN + 'parts/widgets_grouplist.xmltemplate'
F_ROW = GEN + 'parts/widgets_row.xmltemplate'
F_INFO_T = GEN + 'parts/widgets_combined_info.xmltemplate'
F_HUBS = '1080i/Includes_Hubs.xml'
GEN_FILES = (F_STANDARD, F_INFO, F_GROUPLIST, F_ROW, F_INFO_T)

MARK = 'ABUKARIM: stacked rows'


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('%s %s' % (_TAG, msg), level)


class PatchError(Exception):
    pass


def _items_value(name, template):
    return (
        '        <!-- %s -->\n'
        '        <value name="%s">\n'
        '            <items menu="{item}">\n'
        '                <item>\n'
        '                    <template><![CDATA[%s]]></template>\n'
        '                    <datafile>generator/data/setup/widgets_row.xml</datafile>\n'
        '                    <condition>{item_disabled}!=True</condition>\n'
        '                    <condition>{item_widget_combined}!=True</condition>\n'
        '                    <condition>{item_path}&lt;&lt;Stacked_</condition>\n'
        '                </item>\n'
        '            </items>\n'
        '        </value>\n' % (MARK, name, template))


_PARENTS = _items_value('abk_stack_parents', 'Control.HasFocus({widget_prev_id}) |')
_CHILDREN = _items_value('abk_stack_children', 'Control.HasFocus({widget_id}) |')


# ── pure text transforms (old text -> new text, or None when already done) ──

def t_standard(src):
    if 'name="abk_stack_parents"' in src:
        return None
    m = re.search(r'\n([ \t]*)<value name="all_widgets">', src)
    if not m:
        raise PatchError('home_widgets_standard.xml: all_widgets not found')
    return src[:m.start() + 1] + _PARENTS + _CHILDREN + src[m.start() + 1:]


def t_info(src):
    if 'name="abk_stack_parents"' in src:
        return None
    m = re.search(r'\n([ \t]*)<value name="includes_part">', src)
    if not m:
        raise PatchError('home_widgets_combined_info.xml: includes_part not found')
    # top level: computed before includes_part, so every info item sees it
    block = '\n'.join(l[4:] if l.startswith('    ') else l for l in _PARENTS.split('\n'))
    return src[:m.start() + 1] + block + src[m.start() + 1:]


def t_grouplist(src):
    if 'abk_stackrise' in src:
        return None
    m = re.search(r'(<include content="Hub_Widgets_Grouplist">[^\n]*\n)', src)
    if not m:
        raise PatchError('widgets_grouplist.xmltemplate: Hub_Widgets_Grouplist not found')
    line = '    <param name="abk_stackrise">[{abk_stack_parents} false]</param>  <!-- %s -->\n' % MARK
    return src[:m.end()] + line + src[m.end():]


def t_row(src):
    if MARK in src:
        return None
    m = re.search(r'\n([ \t]*)<description>\{description\}</description>', src)
    if not m:
        raise PatchError('widgets_row.xmltemplate: description not found')
    ind = m.group(1)
    anim = ('\n%s<!-- %s: this row fades while the stacked row under it has focus -->\n'
            '%s<animation effect="fade" start="100" end="0" time="200" '
            'condition="Control.HasFocus({widget_next_id}) + [{abk_stack_children} false]">Conditional</animation>'
            % (ind, MARK, ind))
    return src[:m.start()] + anim + src[m.start():]


def t_info_t(src):
    if 'abk_rise' in src:
        return None
    m = re.search(r'(<include content="Hub_Combined_Info">[^\n]*\n)', src)
    if not m:
        raise PatchError('widgets_combined_info.xmltemplate: Hub_Combined_Info not found')
    line = ('    <param name="abk_rise">[Control.HasFocus({widget_id}) + Control.IsVisible(602) + [{abk_stack_parents} false]]</param>'
            '  <!-- %s -->\n' % MARK)
    return src[:m.end()] + line + src[m.end():]


def t_hubs(src):
    out = src
    done = 0
    # Hub_Widgets_Grouplist: default param + rise animation
    if 'abk_stackrise' not in out:
        m = re.search(r'(<include name="Hub_Widgets_Grouplist">\s*\n)([ \t]*)<param ', out)
        if not m:
            raise PatchError('Includes_Hubs.xml: Hub_Widgets_Grouplist not found')
        ind = m.group(2)
        out = out[:m.end(1)] + '%s<param name="abk_stackrise">false</param>  <!-- %s -->\n' % (ind, MARK) + out[m.end(1):]
        g = re.search(r'(<include name="Hub_Widgets_Grouplist">.*?<control type="grouplist" id="602">[^\n]*\n)([ \t]*)',
                      out, re.S)
        if not g:
            raise PatchError('Includes_Hubs.xml: grouplist 602 not found')
        ind = g.group(2)
        anim = ('%s<!-- %s: stack parent focused -> both rows rise -->\n'
                '%s<animation effect="slide" start="0,0" end="0,-%d" time="300" tween="cubic" easing="out" '
                'condition="$PARAM[abk_stackrise]">Conditional</animation>\n' % (ind, MARK, ind, RISE))
        out = out[:g.end(1)] + anim + out[g.end(1):]
        done += 1
    # Hub_Combined_Info: param + definition + fade of the risen row's info
    if 'abk_rise' not in out:
        m = re.search(r'<include name="Hub_Combined_Info">[ \t]*\n', out)
        if not m:
            raise PatchError('Includes_Hubs.xml: Hub_Combined_Info not found')
        body_start = m.end()
        end = out.find('\n    </include>', body_start)
        if end < 0:
            raise PatchError('Includes_Hubs.xml: Hub_Combined_Info end not found')
        body = out[body_start:end]
        if '<definition>' in body:
            raise PatchError('Includes_Hubs.xml: Hub_Combined_Info already has a definition')
        g = re.match(r'([ \t]*)<control type="group">[ \t]*\n', body)
        if not g:
            raise PatchError('Includes_Hubs.xml: Hub_Combined_Info group not found')
        ind = g.group(1)
        fade = ('%s    <!-- %s: the risen parent row covers this panel -->\n'
                '%s    <animation effect="fade" start="100" end="0" time="200" '
                'condition="$PARAM[abk_rise]">Conditional</animation>\n' % (ind, MARK, ind))
        body = body[:g.end()] + fade + body[g.end():]
        head = ('        <param name="abk_rise">false</param>  <!-- %s -->\n'
                '        <definition>\n' % MARK)
        out = out[:body_start] + head + body + '\n        </definition>' + out[end:]
        done += 1
    return out if done else None


TRANSFORMS = (
    (F_STANDARD, t_standard),
    (F_INFO, t_info),
    (F_GROUPLIST, t_grouplist),
    (F_ROW, t_row),
    (F_INFO_T, t_info_t),
    (F_HUBS, t_hubs),
)


def plan(root):
    """{rel: new_text} for every file that needs the change."""
    changes = {}
    for rel, fn in TRANSFORMS:
        path = os.path.join(root, *rel.split('/'))
        if not os.path.isfile(path):
            raise PatchError('%s missing' % rel)
        with open(path, 'r', encoding='utf-8') as f:
            src = f.read()
        new = fn(src)
        if new is not None and new != src:
            changes[rel] = new
    return changes


def _write(path, text):
    tmp = path + '.abk_tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def _skin_root():
    p = xbmcvfs.translatePath('special://home/addons/%s/' % AF3_ID)
    return p if os.path.isdir(p) else None


def apply():
    """(ok, msg, wrote, regen) - regen: a generator file changed."""
    with _LOCK:
        root = _skin_root()
        if not root:
            return True, '[%s] not installed - stacked rows skipped.' % AF3_ID, False, False
        try:
            changes = plan(root)
        except PatchError as e:
            return False, '[%s] stacked rows not patched: %s' % (AF3_ID, e), False, False
        except Exception as e:
            return False, '[%s] stacked rows failed: %s' % (AF3_ID, e), False, False
        if not changes:
            return True, '[%s] Stacked rows (rise / hide parent) already in place.' % AF3_ID, False, False
        for rel, text in changes.items():
            _write(os.path.join(root, *rel.split('/')), text)
        regen = any(rel in GEN_FILES for rel in changes)
        msg = '[%s] Patched OK: stacked rows rise / parent hides (%s)' % (AF3_ID, ', '.join(sorted(changes)))
        _log(msg)
        return True, msg, True, regen
