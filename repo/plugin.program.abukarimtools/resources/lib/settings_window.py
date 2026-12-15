# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""settings_window.py - ABUKARIM TOOLS (4.8.23, engine split in 4.8.26)

The AB Tools menu as a settings page (settings_engine.py draws and runs it;
this file only says what is on it): the categories of menu_model.CATEGORIES,
each entry with its switch or value and its description, then Support and
"Classic list view".

Every entry runs exactly as from the classic list - RunPlugin(...?mode=X) -
except ABUKARIM Wizard, which opens its own settings page when the wizard
has one (4.2+), else its maintenance listing on top of this page.

Classic list: ?view=list, or "Classic list view" at the end of the
categories (remembered in addon_data/menu_view.txt; the classic list has
"Settings view" to come back).
"""
import os
import re

import xbmc
import xbmcaddon
import xbmcvfs

from resources.lib import menu_model
from resources.lib import settings_engine as engine
from resources.lib.i18n import T

ADDON_ID = 'plugin.program.abukarimtools'

S_SUPPORT = 32192               # "Support ABUKARIM" (short)
S_CLASSIC = 32190               # "Classic list view"
S_CLASSIC_DESC = 32194


S_VIEW = 32660                  # "View" (4.12.174)
S_VIEW_DESC = 32661
S_AF3VIEW = 32672               # "Skin settings style" (5.1.0)
VIEWS = (('af3', S_AF3VIEW, 'af3.png'), ('tiles', 32662, 'tiles.png'), ('page', 32663, 'page.png'),
         ('list', S_CLASSIC, 'list.png'))
XMLS = {'tiles': 'abk_tiles.xml', 'page': 'abk_settings.xml', 'af3': engine.CARDS_XML}
AF3_ID = 'skin.arctic.fuse.3'


def af3_view_ok():
    """5.1.0: the skin-settings layout exists only inside Arctic Fuse 3
    (abk_af3.xml / abk_af3_group.xml in its 1080i, put there by the patcher)."""
    if xbmc.getSkinDir() != AF3_ID:
        return False
    d = xbmcvfs.translatePath('special://skin/1080i/')
    if not all(os.path.exists(os.path.join(d, f)) for f in (engine.CARDS_XML, engine.GROUP_XML)):
        return False
    try:                                # its includes came with AF3 55.12.53 (upstream 3.7.x)
        with open(os.path.join(d, 'Includes_Settings.xml'), 'r', encoding='utf-8') as f:
            return 'name="Settings_GroupDialog"' in f.read()
    except Exception:
        return False
_next = []                      # view picked on the open page: opened after it closes


def enabled():
    return engine.page_enabled(ADDON_ID)


def set_enabled(on):
    engine.set_page_enabled(ADDON_ID, on)


def view_mode():
    """4.12.174: 'tiles' (pictures, the default), 'page' (the detailed
    settings page of 4.8.23) or 'list' (the classic folders). menu_view.txt
    'window' (written before 4.12.174) means the default now."""
    try:
        with open(engine.view_file(ADDON_ID), 'r') as f:
            v = f.read().strip()
    except Exception:
        v = ''
    if v in ('page', 'list', 'tiles'):
        return v
    # 5.1.0: on Arctic Fuse 3 the skin-settings layout is the default
    return 'af3' if af3_view_ok() else 'tiles'


def set_view(mode):
    if mode == 'list':
        set_enabled(False)
        return
    try:
        path = engine.view_file(ADDON_ID)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write(mode if mode in ('page', 'tiles', 'af3') else 'tiles')
    except Exception as e:
        xbmc.log('[AbukarimTools Settings] cannot save the view: %s' % e, xbmc.LOGWARNING)


def _pick_view(page):
    """The "View" card: three pictures - Pictures / Detailed page / Classic list."""
    from resources.lib import grid_ui
    cur = view_mode()
    views = [v for v in VIEWS if v[0] != 'af3' or af3_view_ok()]
    base = os.path.join(xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo('path')),
                        'resources', 'media', 'views')
    items = [{'label': T(lid), 'art': os.path.join(base, img), 'fit': 'fill', 'current': key == cur}
             for key, lid, img in views]
    keys = [v[0] for v in views]
    i = grid_ui.pick(T(S_VIEW), items, preselect=keys.index(cur) if cur in keys else 0)
    if i < 0 or views[i][0] == cur:
        return
    set_view(views[i][0])
    _next[:] = [views[i][0]]
    page.close()


def _plugin(mode):
    return 'RunPlugin(plugin://%s/?mode=%s)' % (ADDON_ID, mode)


def _wizard_has_page():
    """AB Wizard 4.2+ opens as a settings page of its own (mode 500)."""
    try:
        v = xbmcaddon.Addon('plugin.program.ABUKARIMwizard').getAddonInfo('version')
        nums = tuple(int(''.join(c for c in x if c.isdigit()) or 0) for x in v.split('.'))
        return nums >= (4, 2)
    except Exception:
        return False


def _run_wizard(page):
    try:
        from resources.lib import wizard_runner
        if wizard_runner.wizard_installed() and _wizard_has_page():
            xbmc.executebuiltin('RunPlugin(%s?mode=500&cat=clean)' % wizard_runner.WIZARD_URL)
            return
        if wizard_runner.wizard_installed():
            url = wizard_runner.wizard_url(wizard_runner.MODE_MAINTENANCE)
            page.close()                # 4.8.27: a listing replaces the page
            xbmc.executebuiltin('ActivateWindow(Programs,"%s",return)' % url)
            return
    except Exception as e:
        xbmc.log('[AbukarimTools Settings] wizard link failed: %s' % e, xbmc.LOGWARNING)
    xbmc.executebuiltin(_plugin('abukarimwizard'))


def _classic(page):
    set_enabled(False)
    page.close()
    xbmc.executebuiltin('ActivateWindow(Programs,"plugin://%s/?view=list",return)' % ADDON_ID)


# 5.2.0: name prefixes a card of the AF3 page leaves out (the section says it)
_CARD_PREFIXES = ('Search All', '\u0627\u0644\u0628\u062d\u062b \u0627\u0644\u0634\u0627\u0645\u0644',
                  'Arctic Fuse 3', 'Light Player',
                  '\u0627\u0644\u0645\u0634\u063a\u0651\u0644 \u0627\u0644\u062e\u0641\u064a\u0641')


class ToolsModel(object):
    title = 'ABUKARIM TOOLS'
    key = 'tools'

    def __init__(self, short=False, flat=False):
        self.short = short              # 4.12.174: picture view - shorter names
        # 5.2.0: Arctic Fuse 3 page - menu_model.SECTIONS in the left column,
        # each setting a picture card of its own (no group dialogs)
        self.flat = flat
        addon = xbmcaddon.Addon(ADDON_ID)
        self.version = addon.getAddonInfo('version')
        p = xbmcvfs.translatePath(addon.getAddonInfo('path'))
        self.path = p if p.endswith(('/', '\\')) else p + os.sep

    def _name(self, label_id):
        """The entry name; on a picture card without its "(...)" tail."""
        t = T(label_id)
        if self.short:
            t = re.sub(r'\s*[(（][^()（）]*[)）]\s*$', '', t).strip() or t
        if self.flat:
            # 5.2.0: the section already says where - "Search All: my
            # folders" is "my folders" on its card in Sources and subtitles
            for pre in _CARD_PREFIXES:
                if t.startswith(pre + ':') and len(t) > len(pre) + 2:
                    t = t[len(pre) + 1:].strip()
                    break
        return t

    def _icon(self, key):
        rel = menu_model.icon_rel(key)
        return self.path + rel if rel else ''

    def _card_icon(self, key):
        """5.1.0: the white glyph AF3 tints like its own setting icons
        (resources/icons_glass, copied by the patcher to AF3 extras/icons/abk/)."""
        rel = menu_model.ICON_FILES.get(key, '')
        name = os.path.basename(rel)
        if name and os.path.exists(os.path.join(self.path, 'resources', 'icons_glass', name)):
            return 'special://skin/extras/icons/abk/' + name
        return ''

    @staticmethod
    def glass_on():
        from resources.lib import glass_look
        return glass_look.is_on()

    def categories(self):
        if self.flat:
            return self._sections() + self._tail()
        out = [{'key': key, 'label': T(label_id), 'icon': self._icon(icon_key),
                'desc': T(menu_model.CATEGORY_DESC[key]) if key in menu_model.CATEGORY_DESC else ''}
               for key, label_id, icon_key, _items in menu_model.CATEGORIES]
        return out + self._tail()

    def _tail(self):
        return [{'key': 'support', 'label': T(S_SUPPORT), 'icon': self._icon('support'),
                 'desc': T(menu_model.CATEGORY_DESC['support']), 'run': _plugin('support')},
                {'key': 'view', 'label': T(S_VIEW), 'icon': self._icon('cat_toggle'),
                 'desc': T(S_VIEW_DESC), 'run': _pick_view}]

    def _sections(self):
        return [{'key': key, 'label': T(label_id), 'icon': self._icon(icon_key), 'desc': T(desc_id)}
                for key, label_id, icon_key, desc_id, _items in menu_model.SECTIONS]

    def _start_cards(self):
        """5.2.0: "Start" - a picture card per section; under its name the
        first few settings inside (as AF3's Settings landing page shows
        "Edit menu / Setup wizard"). A click opens the section."""
        out = []
        for key, label_id, icon_key, desc_id, items in menu_model.SECTIONS:
            if items is None:
                continue
            names = [self._name(lid) for mode, lid in items if menu_model.visible(mode)]
            out.append({'id': 'sec:' + key, 'label': T(label_id), 'icon': self._icon(icon_key),
                        'card_icon': self._card_icon(icon_key), 'desc': T(desc_id),
                        'label2': ' / '.join(names[:3]) + (' …' if len(names) > 3 else ''),
                        'jump': key})
        return out

    back_label = property(lambda self: T(32285))

    def group(self, key):
        """Label of a group (4.9.3), '' if key is not one."""
        g = menu_model.GROUPS.get(key)
        return T(g[0]) if g else ''

    def entries(self, key):
        if self.flat:
            if key == 'start':
                return self._start_cards()
            items = menu_model.section_items(key)
            if items is not None:
                return self._rows(items)
        cats = list(menu_model.CATEGORIES) + [(k, g[0], k, g[2]) for k, g in menu_model.GROUPS.items()]
        for cat_key, _label, _icon, items in cats:
            if cat_key != key:
                continue
            return self._rows(items)
        return []

    def _rows(self, items):
        out = []
        for mode, label_id in items:
            if not menu_model.visible(mode):
                continue
            if mode in menu_model.GROUPS:
                out.append({'id': mode, 'label': self._name(label_id), 'icon': self._icon(mode),
                            'card_icon': self._card_icon(mode),
                            'desc': T(menu_model.DESC[mode]) if mode in menu_model.DESC else '',
                            'open': mode,
                            'value': (lambda m=mode: menu_model.group_summary(m))})
                continue
            e = {'id': mode, 'label': self._name(label_id), 'icon': self._icon(mode),
                 'card_icon': self._card_icon(mode),
                 'desc': menu_model.desc_text(mode, T),
                 'run': _run_wizard if mode == 'abukarimwizard' else
                        _toggle_glass if mode == 'ab_glass' else
                        _toggle_skin_icons if mode == 'skin_icons' else _plugin(mode)}
            if menu_model.switch_state(mode) is not None:
                e['switch'] = (lambda m=mode: menu_model.switch_state(m))
            else:
                e['value'] = (lambda m=mode: menu_model.mode_label2(m) or '')
            out.append(e)
        return out


def _toggle_skin_icons(page):
    """5.2.16: flip the skin-style icon set and redraw the page in place."""
    from resources.lib import glass_look
    glass_look.toggle_skin_icons()
    page.restyle()


def _toggle_glass(page):
    """4.8.57: flip AB Tools' glass look and redraw the page in place."""
    from resources.lib import glass_look
    glass_look.toggle()
    page.restyle()


def open_window(start_cat=None, from_settings=False):
    # 4.12.174: the picture view by default; a view picked on the page opens
    # here once the page has closed (same process - no second launch racing
    # the page's open-guard)
    for _ in range(3):
        del _next[:]
        mode = view_mode()
        if mode == 'list':
            mode = 'tiles'              # asked for the page itself (?mode=settings_window)
        if mode == 'af3' and not af3_view_ok():
            mode = 'tiles'
        if from_settings and not start_cat and mode == 'af3':
            start_cat = 'start'         # 5.2.0: from Settings > Customisation: the section cards
        engine.open_page(ToolsModel(short=(mode in ('tiles', 'af3')), flat=(mode == 'af3')),
                         start_cat, xml=XMLS[mode])
        if not _next:
            return
        if _next[0] == 'list':
            xbmc.executebuiltin('ActivateWindow(Programs,"plugin://%s/?view=list",return)' % ADDON_ID)
            return
        start_cat = None
