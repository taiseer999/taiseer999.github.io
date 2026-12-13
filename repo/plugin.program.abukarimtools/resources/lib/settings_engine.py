# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""settings_engine.py - ABUKARIM TOOLS (4.8.26, 4.8.27)

A settings page like the skin's own settings, for any add-on: categories in
a column on one side, the entries of the chosen one on the other, a switch
or the current value on each entry, and a description of the focused entry
at the bottom (abk_settings.xml; mirrored for Arabic; Arctic Fuse 3 shows
its own copy in the theme colours).

Used by AB Tools (settings_window.py) and by AB Wizard. SELF-CONTAINED on
purpose - only xbmc / xbmcgui / xbmcaddon / xbmcvfs - because the wizard
loads it by file path: both add-ons have a package called "resources", so
a normal import from the wizard would find the wizard's own.

    from <path to this file> import open_page
    open_page(model)

The model (any object):
    title            "ABUKARIM TOOLS" - window title
    version          shown at the top
    key              short id: remembers the last category, one page open
    categories()     [{'key', 'label', 'icon', 'desc', 'run'?}]
                     with 'run' the category is an action (Support, ...)
    entries(key)     [{'id', 'label', 'icon', 'desc',
                       'switch'?: callable -> True/False/None,
                       'value'?:  str or callable -> str,
                       'slow'?:   True = read the callables in the
                                  background (folder sizes, ...),
                       'run':     callable(page) or a Kodi builtin string}]
                     Called again while the page refreshes, so it must be
                     cheap; when the ids change the list is rebuilt
                     (an entry that only shows when a switch is on).

Entries run as their own RunPlugin / RunScript / dialog. Nothing tells the
page when they finish, so for a while after a click it re-reads the states
(every second; slow ones every 5 s) and the entry list itself.
"""
import os
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

XML = 'abk_settings.xml'
CARDS_XML = 'abk_af3.xml'           # 5.1.0: AF3 skin-settings layout (in AF3's 1080i only)
TOOLS_ID = 'plugin.program.abukarimtools'
IDS = {'ltr': (9000, 9001), 'rtl': (9100, 9101)}
ACTION_PREVIOUS_MENU = 10
ACTION_NAV_BACK = 92
REFRESH_AFTER_CLICK = 180
SLOW_EVERY = 5.0
WAIT = '…'
PYTHON_WINDOWS = 13000          # script windows get ids from here (other pages)
AWAY_CLOSE = 1.5                # s on a non-page window before the page closes
BEAT_STALE = 6.0                # s without a heartbeat = the page is gone
# 4.8.72: ReloadSkin under the open page crashed Kodi (its worker thread kept
# touching the page's controls while the skin was torn down; kodi.log ends on
# "Control 9101 in window 13002 has been asked to focus"). An entry that needs
# a reload calls safe_reload_skin(): the page closes first, the skin reloads,
# then the page opens again on the same category.
RELOAD_REQ = 'abk.page.reload_req'
# 4.12.55: one shared heartbeat for EVERY page built on this engine (AB Tools
# 'tools', AB Wizard 'wizard', ...). The guards above were per page and
# _page_open() / safe_reload_skin() only looked at 'tools', so a ReloadSkin()
# under the AB Wizard page went through and crashed Kodi (macOS Kodi 22 RC2,
# 2026-11-28: SIGSEGV in ControlList::getSelectedPosition on thread
# abk-settings-page). Kodi's Python Window keeps the old control wrappers
# after a skin reload, so ANY control call afterwards uses freed memory.
ANY_BEAT = 'abk.page.any.open'
ANY_REOPEN = 'abk.page.any.reopen'
ANY_CLOSING = 'abk.page.any.closing'   # set the moment the page stops touching its controls
REOPEN = {
    'tools': 'RunPlugin(plugin://%s/?mode=settings_window)' % TOOLS_ID,
    'wizard': 'RunPlugin(plugin://plugin.program.ABUKARIMwizard/?mode=500)',
}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AB Settings Page] %s' % msg, level)


class _PageGone(Exception):
    """4.12.120: raised by Page._ctl() once the page's controls must not be
    touched any more (closing, or the skin was reloaded under it)."""


class _SkinReloadWatch(object):
    """4.12.110: a ReloadSkin that is NOT ours (script.skinvariables reloads
    the skin by itself after rebuilding its includes - "update_xml: 61 sec")
    crashed Kodi under the open page twice (crash logs 2026-12-01 08:35:12
    SIGABRT and 08:36:30 SIGSEGV, both in ControlList::getSelectedPosition):
    Kodi put the page back after the reload, but its Python control
    wrappers still pointed at the freed controls. Kodi tells no add-on about
    a skin reload, so the page watches its own log for "Unloaded skin" and
    stops touching its controls at once."""

    MARK = b'Unloaded skin'

    def __init__(self):
        self.path = xbmcvfs.translatePath('special://logpath/kodi.log')
        try:
            self.pos = os.path.getsize(self.path)
        except OSError:
            self.pos = -1

    def reloaded(self):
        if self.pos < 0:
            return False
        try:
            size = os.path.getsize(self.path)
            if size < self.pos:            # a new log: look from its start
                self.pos = 0
            if size == self.pos:
                return False
            with open(self.path, 'rb') as f:
                f.seek(max(0, self.pos - len(self.MARK)))
                chunk = f.read(size - self.pos + len(self.MARK))
            self.pos = size
            return self.MARK in chunk
        except OSError:
            return False


def tools_path():
    """AB Tools folder: the window file lives there (any add-on's page)."""
    p = xbmcvfs.translatePath(xbmcaddon.Addon(TOOLS_ID).getAddonInfo('path'))
    return p if p.endswith(('/', '\\')) else p + os.sep


def direction():
    try:
        lang = (xbmc.getLanguage(xbmc.ISO_639_1) or '').lower()
    except Exception:
        lang = ''
    return 'rtl' if lang in ('ar', 'he', 'fa', 'ur') else 'ltr'


def _call(fn, default=None):
    if not callable(fn):
        return fn if fn is not None else default
    try:
        return fn()
    except Exception as e:
        _log('state: %s' % e, xbmc.LOGDEBUG)
        return default


def _switch_text(fn):
    st = _call(fn)
    return '' if st is None else ('on' if st else 'off')


class Page(xbmcgui.WindowXML):

    def __init__(self, *args, **kwargs):
        # Kodi's WindowXML takes its file / path in __new__; the base
        # __init__ is not called with our keyword (usual add-on pattern).
        self.model = kwargs.get('model')
        self.start_cat = kwargs.get('start_cat')
        self.back_to_tabs = bool(kwargs.get('back_to_tabs'))   # 4.12.174 picture view
        # 5.1.0: the Arctic Fuse 3 skin-settings layout (abk_af3.xml): cards
        # of the category on the right, a group opens as a dialog; the skin's
        # own layout, not mirrored for Arabic
        self.cards = bool(kwargs.get('cards'))
        self.dir = 'ltr' if self.cards else direction()
        self.cat_id, self.item_id = IDS[self.dir]
        self.cats = []
        self.cat_pos = -1
        self.rows = []              # [(entry, ListItem)] of the shown category
        self.sub = None             # 4.9.3: open group of the category (or None)
        self.sub_pos = 0            # its row in the category, to come back to
        self.lock = threading.Lock()
        self.closing = False
        self.refresh_until = 0.0
        self.slow_due = 0.0
        self.worker = None
        self.wid = 0
        self.skin_reloaded = False
        self.inited = False             # 4.12.120: a 2nd onInit = the skin was reloaded
        self.reload_watch = _SkinReloadWatch()
        self.reload_lock = threading.Lock()
        key = getattr(self.model, 'key', 'page')
        self.home_cat = 'abk.page.%s.cat' % key
        self.beat = 'abk.page.%s.open' % key

    # ── controls ──────────────────────────────────────────────────────────
    def _ctl(self, control_id):
        """4.12.120: getControl() that checks for a skin reload right before
        every use. Crash log 2026-12-01 23:35:52 (AM9 Pro, 4.12.111): the
        worker checked once at the top of its loop, then read the menu
        entries (slow while AddonTabs/SkinRebuild was rewriting the skin),
        the skin was reloaded meanwhile, and the next getSelectedPosition()
        used the freed list - SIGSEGV. Checking right before each control
        call leaves a window of milliseconds instead of seconds."""
        if self._gone():
            raise _PageGone()
        return self.getControl(control_id)

    # ── building ──────────────────────────────────────────────────────────
    def _cat_items(self):
        out = []
        for c in self.cats:
            li = xbmcgui.ListItem(c.get('label', ''))
            icon = c.get('icon', '')
            li.setArt({'icon': icon, 'thumb': icon})
            li.setProperty('desc', c.get('desc', '') or '')
            out.append(li)
        return out

    def _entry_item(self, e):
        li = xbmcgui.ListItem(e.get('label', ''))
        # 5.2.0: the AF3 page shows pictures - the entry's own (colour)
        # icon; the white glyph AF3 tints stays at hand as 'glyph'
        icon = e.get('icon', '')
        li.setArt({'icon': icon, 'thumb': icon})
        if e.get('card_icon'):
            li.setProperty('glyph', e['card_icon'])
        li.setProperty('desc', e.get('desc', '') or '')
        if self.cards:
            return self._card_item(e, li)
        if e.get('slow'):
            li.setProperty('switch', '')
            li.setLabel2(WAIT if (e.get('value') is not None or e.get('switch') is not None) else '')
        else:
            self._apply_state(e, li)
        return li

    # ── 5.1.0: cards (abk_af3.xml) ────────────────────────────────────────
    def _card_item(self, e, li):
        """A card as AF3 draws its skin-settings groups: the name, under it
        what is inside (a group) or what it does, and on the right the value
        or a check mark (SettingLabel2 / SettingType radiobutton).
        5.2.0: picture cards (abk_af3.xml) read 'switch' (on / off) and
        SettingLabel2 (the value); a section card of "Start" ('jump') shows
        what is inside it under its name (Label2, 'kind' = section)."""
        if e.get('jump'):
            li.setLabel2(e.get('label2', '') or '')
            li.setProperty('kind', 'section')
            return li
        if e.get('open'):
            names = [x.get('label', '') for x in self._entries(e['open'])]
            li.setLabel2(' / '.join(n for n in names if n))
        else:
            li.setLabel2((e.get('desc', '') or '').split('\n')[0])
            li.setProperty('SettingEnabled', '1')
            li.setProperty('card', '1')
            if e.get('slow'):
                li.setProperty('SettingLabel2', WAIT if e.get('value') is not None else '')
            else:
                self._apply_state(e, li)
        return li

    @staticmethod
    def _apply_state(e, li):
        if e.get('jump'):                   # 5.2.0: a section card has no state
            return
        if li.getProperty('card'):
            Page._apply_card_state(e, li)
            return
        sw = _switch_text(e.get('switch')) if e.get('switch') is not None else ''
        value = '' if sw else (_call(e.get('value'), '') or '')
        if li.getProperty('switch') != sw:
            li.setProperty('switch', sw)
        if li.getLabel2() != value:
            li.setLabel2(value)

    @staticmethod
    def _apply_card_state(e, li):
        if e.get('switch') is not None:
            st = _call(e.get('switch'))
            typ, sel, value = ('radiobutton', '1' if st else '', '') if st is not None else ('', '', '')
        else:
            typ, sel, value = '', '', _call(e.get('value'), '') or ''
        sw = ('on' if sel else 'off') if typ else ''
        for k, v in (('SettingType', typ), ('SettingSelected', sel), ('SettingLabel2', value),
                     ('switch', sw)):
            if li.getProperty(k) != v:
                li.setProperty(k, v)

    def _fill(self, entries, keep_pos=False):
        # 4.12.120: the rows first - _entry_item() reads the model and can
        # take a while - then the control, checked right before it is used.
        rows = [(e, self._entry_item(e)) for e in entries]
        lst = self._ctl(self.item_id)
        pos = lst.getSelectedPosition() if keep_pos else 0
        with self.lock:
            self.rows = rows
        lst.reset()
        lst.addItems([li for _e, li in rows])
        if keep_pos and rows:
            lst.selectItem(max(0, min(pos, len(rows) - 1)))
        if any(e.get('slow') for e, _li in rows):
            self.slow_due = 0.0                 # read the slow ones now

    def _entries(self, key):
        try:
            return list(self.model.entries(key) or [])
        except Exception as e:
            _log('entries of %s: %s' % (key, e), xbmc.LOGWARNING)
            return []

    # ── 4.9.3: groups (an entry with 'open') open in place, Back returns ──
    def _back_entry(self):
        arrow = 'abk_back_rtl.png' if self.dir == 'rtl' else 'abk_back_ltr.png'
        path = getattr(self.model, 'path', '')
        glass = _call(getattr(self.model, 'glass_on', None), False)
        icon = os.path.join(path, 'resources', 'icons_glass' if glass else 'icons', arrow) if path else arrow
        return {'id': '__back', 'label': getattr(self.model, 'back_label', '') or '<', 'icon': icon,
                'desc': '', 'back': True}

    def _current_entries(self):
        if self.sub:
            return [self._back_entry()] + self._entries(self.sub)
        cat = self.cats[self.cat_pos] if 0 <= self.cat_pos < len(self.cats) else None
        return self._entries(cat['key']) if cat and not cat.get('run') else []

    def _title(self):
        cat = self.cats[self.cat_pos] if 0 <= self.cat_pos < len(self.cats) else {}
        t = cat.get('label', '')
        if self.sub:
            fn = getattr(self.model, 'group', None)
            g = _call(lambda: fn(self.sub), '') if fn else ''
            t = '%s  ›  %s' % (t, g) if g else t
        self.setProperty('cat.title', t)

    def _open_group(self, entry, pos):
        self.sub = entry['open']
        self.sub_pos = pos
        self._title()
        self._fill(self._current_entries())
        lst = self._ctl(self.item_id)
        if lst.size() > 1:
            lst.selectItem(1)
        self.setFocusId(self.item_id)

    def _close_group(self):
        self.sub = None
        self._title()
        self._fill(self._current_entries())
        lst = self._ctl(self.item_id)
        if lst.size():
            lst.selectItem(min(self.sub_pos, lst.size() - 1))

    def _show_category(self, pos):
        if pos < 0 or pos >= len(self.cats):
            return
        cat = self.cats[pos]
        self.cat_pos = pos
        self.sub = None
        self.setProperty('cat.title', cat.get('label', ''))
        if cat.get('run'):
            # an action "category" (Support, ...): nothing to list
            self._fill([])
            return
        self._fill(self._entries(cat['key']))
        xbmcgui.Window(10000).setProperty(self.home_cat, cat['key'])

    def _set_glass(self):
        fn = getattr(self.model, 'glass_on', None)
        self.setProperty('glass', '1' if fn and _call(fn, False) else '')

    def restyle(self):
        """Look changed (4.8.57 glass): new icons, same place."""
        self._set_glass()
        try:
            self.cats = list(self.model.categories() or [])
        except Exception:
            return
        items = self._cat_items()
        cl = self._ctl(self.cat_id)
        pos = max(0, cl.getSelectedPosition())
        cl.reset()
        cl.addItems(items)
        cl.selectItem(min(pos, len(self.cats) - 1))
        cat = self.cats[self.cat_pos] if 0 <= self.cat_pos < len(self.cats) else None
        if cat and not cat.get('run'):
            self._fill(self._current_entries(), keep_pos=True)

    # ── Kodi callbacks ────────────────────────────────────────────────────
    def onInit(self):
        # 4.12.120: Kodi runs onInit again when it puts the page back after
        # a ReloadSkin (crash log 2026-12-01 23:35:52: a 2nd onInit was
        # rebuilding the lists while the worker crashed on the freed one).
        # The Python control wrappers still point at the old controls, so
        # touch nothing: close, open_page() opens a fresh page.
        if self.inited or self._gone():
            if not self.skin_reloaded:
                self.skin_reloaded = True
                _log('the page was set up again (skin reload) - closing it, then opening it again',
                     xbmc.LOGWARNING)
            self._close_quiet()
            return
        self.inited = True
        try:
            self.wid = xbmcgui.getCurrentWindowId()
        except Exception:
            self.wid = 0
        self.setProperty('dir', self.dir)
        self.setProperty('title', getattr(self.model, 'title', ''))
        self.setProperty('version', getattr(self.model, 'version', ''))
        self._set_glass()
        try:
            self.cats = list(self.model.categories() or [])
        except Exception as e:
            _log('categories: %s' % e, xbmc.LOGWARNING)
            self.cats = []
        want = self.start_cat or xbmcgui.Window(10000).getProperty(self.home_cat)
        pos = next((i for i, c in enumerate(self.cats) if c.get('key') == want and not c.get('run')), 0)
        try:
            items = self._cat_items()
            cl = self._ctl(self.cat_id)
            cl.reset()
            cl.addItems(items)
            cl.selectItem(pos)
            self._show_category(pos)
            if self._gone():
                return
            self.setFocusId(self.cat_id)
        except _PageGone:
            return
        if self.worker is None:
            self.worker = threading.Thread(target=self._watch, name='abk-settings-page')
            self.worker.daemon = True
            self.worker.start()

    def _gone(self):
        """True once the controls must not be touched (closing / skin reloaded)."""
        if self.closing or self.skin_reloaded:
            return True
        with self.reload_lock:              # GUI callbacks and the worker both ask
            if not self.skin_reloaded and self.reload_watch.reloaded():
                self.skin_reloaded = True
                hit = True
            else:
                hit = False
        if hit:
            _log('the skin was reloaded under the page (not by AB Tools) - closing it, then opening it again',
                 xbmc.LOGWARNING)
            self.close()
        return self.skin_reloaded or self.closing

    def onAction(self, action):
        if self._gone():
            if action.getId() in (ACTION_PREVIOUS_MENU, ACTION_NAV_BACK):
                try:
                    super().close()
                except Exception:
                    pass
            return
        if action.getId() in (ACTION_PREVIOUS_MENU, ACTION_NAV_BACK):
            if self.sub:                    # 4.9.3: Back leaves the group first
                try:
                    self._close_group()
                except _PageGone:
                    return
                if not self._gone():
                    self.setFocusId(self.item_id)
                return
            if self.back_to_tabs:           # 4.12.174: cards -> the section tabs first
                try:
                    if self.getFocusId() == self.item_id:
                        self.setFocusId(self.cat_id)
                        return
                except Exception:
                    pass
            self.close()
            return
        self._follow_category()

    def onFocus(self, control_id):
        if self._gone():
            return
        if control_id == self.item_id:
            self._follow_category()

    def onClick(self, control_id):
        if self._gone():
            return
        try:
            self._on_click(control_id)
        except _PageGone:
            pass

    def _on_click(self, control_id):
        if control_id == self.cat_id:
            pos = self._ctl(self.cat_id).getSelectedPosition()
            cat = self.cats[pos] if 0 <= pos < len(self.cats) else None
            if cat and cat.get('run'):
                self._run(cat['run'])
                return
            self._follow_category()
            if self._ctl(self.item_id).size():
                self.setFocusId(self.item_id)
            return
        if control_id == self.item_id:
            pos = self._ctl(self.item_id).getSelectedPosition()
            with self.lock:
                row = self.rows[pos] if 0 <= pos < len(self.rows) else None
            if row and row[0].get('back'):
                self._close_group()
                return
            if row and row[0].get('jump'):          # 5.2.0: a section card of "Start"
                self._jump(row[0]['jump'])
                return
            if row and row[0].get('open'):
                if self.cards:
                    self._group_dialog(row[0])
                else:
                    self._open_group(row[0], pos)
                return
            if row and row[0].get('run'):
                self._run(row[0]['run'])

    def _jump(self, key):
        """5.2.0: open a section from its card - selected in the left
        column, its cards shown and focused."""
        pos = next((i for i, c in enumerate(self.cats)
                    if c.get('key') == key and not c.get('run')), -1)
        if pos < 0:
            return
        self._ctl(self.cat_id).selectItem(pos)
        self._show_category(pos)
        if self._ctl(self.item_id).size():
            self.setFocusId(self.item_id)

    def _group_dialog(self, entry):
        """5.1.0: a group as AF3 opens one - a dialog over the page."""
        fn = getattr(self.model, 'group', None)
        title = _call(lambda: fn(entry['open']), '') if fn else ''
        dlg = GroupDialog(GROUP_XML, tools_path(), 'Default', '1080i', page=self,
                          key=entry['open'], title=title or entry.get('label', ''))
        dlg.doModal()
        dlg.closing = True
        del dlg
        if not self._gone():
            self.refresh_until = time.time() + REFRESH_AFTER_CLICK
            self._refresh(False)

    def close(self):
        self.closing = True
        try:
            xbmcgui.Window(10000).setProperty(ANY_CLOSING, '1')
        except Exception:
            pass
        super().close()

    def _close_quiet(self):
        """close() that never raises (called from callbacks after a reload)."""
        try:
            self.close()
        except Exception:
            self.closing = True

    # ── running ───────────────────────────────────────────────────────────
    def _run(self, run):
        # 4.8.27: a listing (ActivateWindow) replaces the page. Opened on top
        # of it, Kodi brings the Programs window the page was opened from back
        # to the top - Back then never reaches the page, which stayed open
        # hidden and blocked the add-on ("already open"; AB Wizard 4.2,
        # Build Menu, 2026-11-12). Close first; reopening the add-on
        # brings the page back.
        if isinstance(run, str) and run.lstrip().lower().startswith('activatewindow('):
            self.close()
            xbmc.executebuiltin(run)
            return
        try:
            if callable(run):
                run(self)
            elif run:
                xbmc.executebuiltin(run)
        except Exception as e:
            _log('run failed: %s' % e, xbmc.LOGWARNING)
        self.refresh_until = time.time() + REFRESH_AFTER_CLICK
        self.slow_due = 0.0

    def _follow_category(self):
        try:
            pos = self._ctl(self.cat_id).getSelectedPosition()
        except Exception:               # _PageGone included
            return
        if pos != self.cat_pos and 0 <= pos < len(self.cats):
            try:
                self._show_category(pos)
            except _PageGone:
                pass

    def _refresh(self, slow):
        # entries that come and go (a sub-option of a switch)
        cat = self.cats[self.cat_pos] if 0 <= self.cat_pos < len(self.cats) else None
        if cat and not cat.get('run'):
            fresh = self._current_entries()
            with self.lock:
                old_ids = [e.get('id') for e, _li in self.rows]
            if [e.get('id') for e in fresh] != old_ids:
                self._fill(fresh, keep_pos=True)
                return
        with self.lock:
            rows = list(self.rows)
        for e, li in rows:
            if self.closing:
                return
            if e.get('slow') and not slow:
                continue
            self._apply_state(e, li)

    def _away(self):
        """True while Kodi shows a window that is not this page, not a dialog
        over it and not another settings page."""
        try:
            cur = xbmcgui.getCurrentWindowId()
        except Exception:
            return False
        return bool(self.wid) and cur != self.wid and cur < PYTHON_WINDOWS

    def _visible(self):
        try:
            if not self.wid:
                return True
            if xbmc.getCondVisibility('Window.IsActive(busydialog) | '
                                      'Window.IsActive(busydialognocancel)'):
                return False
            return bool(xbmc.getCondVisibility('Window.IsVisible(%d)' % self.wid))
        except Exception:
            return False

    def _watch(self):
        monitor = xbmc.Monitor()
        home = xbmcgui.Window(10000)
        last = 0.0
        away = 0.0
        while not self.closing and not monitor.abortRequested():
            if monitor.waitForAbort(0.3) or self.closing:
                break
            if self._gone():
                break
            stamp = '%.1f' % time.time()
            home.setProperty(self.beat, stamp)
            home.setProperty(ANY_BEAT, stamp)
            if home.getProperty(RELOAD_REQ):
                _log('skin reload requested - closing the page first')
                self.close()
                break
            # 4.8.27: navigated elsewhere (an entry or a shortcut opened
            # another window) -> close instead of waiting hidden forever
            if self._away():
                away += 0.3
                if away >= AWAY_CLOSE:
                    _log('another window took over - closing the page')
                    self.close()
                    break
                continue
            away = 0.0
            # 4.12.55: touch the controls only while Kodi really shows this
            # page - not while the skin is unloading/reloading under it.
            if not self._visible():
                continue
            if self._gone():                # 4.12.120: again, right before the controls
                break
            try:
                if self.getFocusId() == self.cat_id:
                    self._follow_category()
                now = time.time()
                slow = now >= self.slow_due
                if slow:
                    with self.lock:
                        has_slow = any(e.get('slow') for e, _li in self.rows)
                    if has_slow:
                        self.slow_due = now + (SLOW_EVERY if now < self.refresh_until else 3600)
                        self._refresh(True)
                        continue
                    self.slow_due = now + SLOW_EVERY
                if now < self.refresh_until and now - last >= 1.0:
                    last = now
                    self._refresh(False)
            except _PageGone:
                break
            except Exception:
                pass


GROUP_XML = 'abk_af3_group.xml'
ROWS = 9200


class GroupDialog(xbmcgui.WindowXMLDialog):
    """5.1.0: the settings of a group (abk_af3_group.xml) - a row each with
    its value or check mark, the description of the focused row at the
    bottom. Back closes it. Runs entries the way the page does."""

    def __init__(self, *args, **kwargs):
        self.page = kwargs.get('page')
        self.key = kwargs.get('key')
        self.title = kwargs.get('title', '')
        self.rows = []
        self.closing = False
        self.lock = threading.Lock()
        self.worker = None

    def _items(self):
        out = []
        for e in self.page._entries(self.key):
            li = xbmcgui.ListItem(e.get('label', ''))
            li.setProperty('desc', e.get('desc', '') or '')
            li.setProperty('SettingEnabled', '1')
            li.setProperty('card', '1')
            if e.get('slow'):
                li.setProperty('SettingLabel2', WAIT if e.get('value') is not None else '')
            else:
                Page._apply_card_state(e, li)
            out.append((e, li))
        return out

    def _fill(self, keep_pos=False):
        rows = self._items()
        lst = self.getControl(ROWS)
        pos = lst.getSelectedPosition() if keep_pos else 0
        with self.lock:
            self.rows = rows
        lst.reset()
        lst.addItems([li for _e, li in rows])
        if rows:
            lst.selectItem(max(0, min(pos, len(rows) - 1)))

    def onInit(self):
        if self.page._gone():
            self.close()
            return
        self.setProperty('group.title', self.title)
        try:
            self._fill()
            self.setFocusId(ROWS)
        except Exception as e:
            _log('group %s: %s' % (self.key, e), xbmc.LOGWARNING)
        if self.worker is None:
            self.worker = threading.Thread(target=self._watch, name='abk-settings-group')
            self.worker.daemon = True
            self.worker.start()

    def onAction(self, action):
        if action.getId() in (ACTION_PREVIOUS_MENU, ACTION_NAV_BACK) or self.page._gone():
            self.close()

    def onClick(self, control_id):
        if control_id != ROWS or self.page._gone():
            return
        pos = self.getControl(ROWS).getSelectedPosition()
        with self.lock:
            row = self.rows[pos] if 0 <= pos < len(self.rows) else None
        if not row or not row[0].get('run'):
            return
        run = row[0]['run']
        if isinstance(run, str) and run.lstrip().lower().startswith('activatewindow('):
            self.close()
        self.page._run(run)

    def close(self):
        self.closing = True
        super().close()

    def _watch(self):
        monitor = xbmc.Monitor()
        while not self.closing and not monitor.waitForAbort(1.0):
            if self.closing or self.page.closing:
                break
            if self.page._gone():
                try:
                    self.close()
                except Exception:
                    pass
                break
            try:
                if not xbmc.getCondVisibility('Window.IsVisible(%s)' % GROUP_XML):
                    continue
                fresh = self.page._entries(self.key)
                with self.lock:
                    rows = list(self.rows)
                if [e.get('id') for e in fresh] != [e.get('id') for e, _li in rows]:
                    self._fill(keep_pos=True)
                    continue
                for e, li in rows:
                    if self.closing:
                        return
                    if not e.get('slow'):
                        Page._apply_card_state(e, li)
            except Exception:
                pass


def view_file(addon_id):
    return os.path.join(xbmcvfs.translatePath('special://profile/addon_data/%s/' % addon_id), 'menu_view.txt')


def page_enabled(addon_id):
    """False when the user picked the classic list for this add-on."""
    try:
        with open(view_file(addon_id), 'r') as f:
            return f.read().strip() != 'list'
    except Exception:
        return True


def set_page_enabled(addon_id, on):
    try:
        path = view_file(addon_id)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as f:
            f.write('window' if on else 'list')
    except Exception as e:
        _log('cannot save the menu view: %s' % e, xbmc.LOGWARNING)


def open_page(model, start_cat=None, xml=None):
    """xml (4.12.174): another layout of the same page - abk_tiles.xml, the
    picture view - with the same control ids. None = abk_settings.xml."""
    # 4.8.27: the guard is a heartbeat the page refreshes while it is open; a
    # page that stopped (crash, hidden window) no longer blocks the add-on
    guard = 'abk.page.%s.open' % getattr(model, 'key', 'page')
    home = xbmcgui.Window(10000)
    try:
        beat = float(home.getProperty(guard) or 0)
    except ValueError:
        beat = 0.0
    if beat and time.time() - beat < BEAT_STALE:
        _log('already open')
        return
    key = getattr(model, 'key', 'page')
    home.setProperty(guard, '%.1f' % time.time())
    home.setProperty(ANY_BEAT, '%.1f' % time.time())
    home.clearProperty(ANY_CLOSING)
    home.setProperty(ANY_REOPEN, getattr(model, 'reopen', '') or REOPEN.get(key, ''))
    try:
        # back_to_tabs: Back on the cards goes to the sections first (picture
        # view 4.12.174; the AF3 page too since 5.2.0)
        win = Page(xml or XML, tools_path(), 'Default', '1080i', model=model, start_cat=start_cat,
                   back_to_tabs=bool(xml and xml != XML), cards=(xml == CARDS_XML))
        win.doModal()
        win.closing = True
        if win.worker is not None:
            win.worker.join(2)
        reloaded = win.skin_reloaded
        del win
        if reloaded:
            # 4.12.110: the page again, once the new skin is up
            monitor = xbmc.Monitor()
            for _ in range(40):
                if monitor.waitForAbort(0.3):
                    return
                if xbmcgui.getCurrentWindowId() != 9999 and not xbmc.getCondVisibility(
                        'Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'):
                    break
            monitor.waitForAbort(1.0)
            again = home.getProperty(ANY_REOPEN) or REOPEN.get(key, '')
            home.clearProperty(guard)
            home.clearProperty(ANY_BEAT)
            if again:
                xbmc.executebuiltin(again)
    finally:
        home.clearProperty(guard)
        home.clearProperty(ANY_BEAT)
        home.clearProperty(ANY_CLOSING)


def _page_open(key=None):
    """True while a page is open. key=None (4.12.55): ANY engine page -
    AB Tools, AB Wizard, ... (it used to check 'tools' only)."""
    prop = ANY_BEAT if key is None else 'abk.page.%s.open' % key
    try:
        beat = float(xbmcgui.Window(10000).getProperty(prop) or 0)
    except ValueError:
        beat = 0.0
    return bool(beat) and time.time() - beat < BEAT_STALE


def close_pages(monitor=None):
    """Close whatever engine page is open and wait until it is really gone.
    Returns the builtin that reopens it ('' when none was open). Call it
    before anything that reloads the skin (ReloadSkin, lookandfeel.*)."""
    home = xbmcgui.Window(10000)
    monitor = monitor or xbmc.Monitor()
    if not _page_open():
        return ''
    reopen = home.getProperty(ANY_REOPEN)
    home.setProperty(RELOAD_REQ, '1')
    # Gone, or at least closing (its worker has stopped; this also ends the
    # wait when we are called from inside one of the page's own callbacks,
    # where doModal cannot return before we do).
    for _ in range(40):                 # up to 8 s
        if not home.getProperty(ANY_BEAT) or home.getProperty(ANY_CLOSING) \
                or monitor.waitForAbort(0.2):
            break
    monitor.waitForAbort(0.4)           # let doModal return and the window go
    home.clearProperty(RELOAD_REQ)
    return reopen or REOPEN['tools']


def safe_reload_skin(reopen=True, key=None):
    """ReloadSkin() that never runs under an open engine page (4.8.72; any
    page since 4.12.55). Closes the page, waits until it is really gone,
    reloads, then opens the same page again (on the category it showed)."""
    monitor = xbmc.Monitor()
    again = close_pages(monitor)
    _log('ReloadSkin (page was %s)' % ('open' if again else 'closed'))
    xbmc.executebuiltin('ReloadSkin()')
    if again and reopen:
        for _ in range(30):                 # wait for the new skin's first window
            if monitor.waitForAbort(0.3):
                return
            if xbmcgui.getCurrentWindowId() != 9999 and \
                    not xbmc.getCondVisibility('Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'):
                break
        monitor.waitForAbort(1.0)
        xbmc.executebuiltin(again)
