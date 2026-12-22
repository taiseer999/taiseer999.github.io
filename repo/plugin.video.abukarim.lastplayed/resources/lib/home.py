# -*- coding: utf-8 -*-
"""Home screen (1.1.2): ArabLite-style window - header tabs, hero backdrop of
the focused title, poster rows.  Opened when the add-on itself is launched;
widget paths (?list=...) are untouched and still return plain lists.

`app` is default.py's module (helpers: L, url, _filter, _pct, _when, _hms,
_saved_link, _is_library)."""

import os
import threading
import time

import xbmc
import xbmcaddon
import xbmcgui

import store

ACTION_BACK = (9, 10, 92)
ACTION_CONTEXT = (101, 117)
LISTS = (201, 202, 203, 204)
BTN_CLEAR, BTN_SETTINGS = 101, 102
OPEN_PROP = 'abk.lastplayed.home'

# the classic menu's lists, same names and order: (filter, string id)
# (1.2.5: no "In progress" row - it only repeated the episodes)
ALWAYS = {'movies': 30101, 'episodes': 30100}   # shown even when empty
ROWS = (('all', 30010), ('movies', 30011), ('episodes', 30012), ('other', 30014))


def _cut(text, n):
    text = ' '.join((text or '').split())
    return text if len(text) <= n else text[:n - 1].rstrip() + '…'


class Home(xbmcgui.WindowXML):

    def __init__(self, *args, **kwargs):
        super().__init__()
        self.app = kwargs['app']
        self.L = self.app.L
        self.addon = xbmcaddon.Addon(store.ADDON_ID)
        self.items = []
        # 1.2.10: getSelectedItem() is unsafe while another thread resets the
        # list (Kodi hands back a freed ListItem -> SIGSEGV), so the keys of
        # every row are kept here, only the position is asked from Kodi, and
        # rebuilding / reading the rows never overlap.
        self.lock = threading.RLock()
        self.keys = {}
        self.closing = False
        self.reload_at = 0
        self.last_sig = None
        self.watcher = None
        self.focus_ok = False

    # ---------------------------------------------------------------- data
    def _card(self, e):
        app = self.app
        li = xbmcgui.ListItem(app._label(e), offscreen=True)
        art = dict(e.get('art') or {})
        # landscape cards: landscape art carries its own title, a plain
        # fanart / episode still gets the name written on it
        land = art.get('landscape') or art.get('tvshow.landscape') or ''
        still = (art.get('thumb') if e.get('type') == 'episode' else '') or ''
        fan = art.get('fanart') or art.get('tvshow.fanart') or ''
        pic = land or still or fan or art.get('thumb') or art.get('poster') or art.get('icon', '')
        li.setArt({'card': pic, 'fanart': fan or pic})
        if not land:
            li.setProperty('cardlabel', _cut(app._label(e), 60))
        tag = li.getVideoInfoTag()
        tag.setTitle(e.get('title') or '')
        try:
            pos, tot = float(e.get('position') or 0), float(e.get('total') or 0)
            if tot > 0 and app._pct(e) > 0:
                tag.setResumePoint(pos, tot)
        except (TypeError, ValueError):
            pass
        li.setProperty('key', e.get('key', ''))
        return li

    def _placeholder(self, sid):
        li = xbmcgui.ListItem('', offscreen=True)
        fan = os.path.join(self.addon.getAddonInfo('path'), 'resources', 'media', 'fanart.jpg')
        li.setArt({'card': fan, 'fanart': fan})
        li.setProperty('cardlabel', self.L(sid))
        li.setProperty('key', '')
        return li

    def _hero(self, e):
        if not e:
            return
        app, L = self.app, self.L
        art = e.get('art') or {}
        fan = (art.get('fanart') or art.get('tvshow.fanart') or art.get('landscape')
               or art.get('thumb') or art.get('poster') or '')
        meta = []
        if app._is_episode(e) and e.get('show'):
            title = e['show']
            try:
                s, ep = int(e.get('season', -1)), int(e.get('episode', -1))
                if s >= 0 and ep > 0:
                    meta.append('S%02dE%02d' % (s, ep))
            except (TypeError, ValueError):
                pass
            if e.get('title') and e['title'] != e['show']:
                meta.append(e['title'])
        else:
            title = e.get('title') or ''
            if e.get('year'):
                meta.append(str(e['year']))
        if e.get('total'):
            meta.append(app._hms(e['total']))
        if e.get('source'):
            meta.append(e['source'])
        when = app._when(e.get('played_at'))
        if when:
            meta.append(when)
        self.setProperty('hero.fanart', fan or os.path.join(
            self.addon.getAddonInfo('path'), 'resources', 'media', 'fanart.jpg'))
        self.setProperty('hero.title', title)
        self.setProperty('hero.meta', '  ·  '.join(meta))
        self.setProperty('hero.plot', _cut(e.get('plot') or '', 700))
        pct = app._pct(e)
        prog = ''
        if pct > 92:
            prog = L(30104)
        elif pct > 0:
            prog = L(30102) % pct
            try:
                left = float(e.get('total') or 0) - float(e.get('position') or 0)
                if left > 0:
                    prog += '  ·  ' + L(30103) % app._hms(left)
            except (TypeError, ValueError):
                pass
        self.setProperty('hero.progress', prog)

    def _entry(self, key):
        for e in self.items:
            if e.get('key') == key:
                return e
        return None

    def _fill(self):
        with self.lock:
            return self._fill_rows()

    def _fill_rows(self):
        app, L = self.app, self.L
        try:
            store.purge_tmdbh_identifiers(quiet=True)
        except Exception:
            pass
        self.items = store.load()
        slot = 0
        for which, sid in ROWS:
            rows = app._filter(self.items, which)
            if not rows and which not in ALWAYS:
                continue
            slot += 1
            lst = self.getControl(200 + slot)
            self.keys[200 + slot] = [e.get('key', '') for e in rows]
            lst.reset()
            if rows:
                lst.addItems([self._card(e) for e in rows])
            else:                               # empty row stays visible
                lst.addItem(self._placeholder(ALWAYS[which]))
            self.setProperty('row%d.label' % slot, L(sid))
        for n in range(slot + 1, len(LISTS) + 1):
            self.keys[200 + n] = []
            self.getControl(200 + n).reset()
            self.setProperty('row%d.label' % n, '')
        self.setProperty('empty', '' if self.items else L(30096))
        self._hero(self.items[0] if self.items else None)
        if not self.items:
            for k in ('hero.title', 'hero.meta'):
                self.setProperty(k, '')
        self.last_sig = None
        try:
            fid = self.getFocusId()
        except Exception:
            fid = 0
        if fid in LISTS and fid - 200 > slot:      # its row just emptied
            self._focus_start(slot)
        return slot

    def _clear_all(self):
        if xbmcgui.Dialog().yesno(self.addon.getAddonInfo('name'), self.L(30053)):
            store.clear()
            self._fill()
            self.setFocusId(BTN_CLEAR)

    def _settings(self):
        self.addon.openSettings()
        self.addon = xbmcaddon.Addon(store.ADDON_ID)

    def stop(self):
        """Window closed: end the watcher before the window is released."""
        self.closing = True
        if self.watcher and self.watcher.is_alive():
            self.watcher.join(3)

    # ---------------------------------------------------------------- kodi
    def onInit(self):
        self.setProperty('version', self.addon.getAddonInfo('version'))
        self.setProperty('lbl.clear', self.L(30051))
        self.setProperty('lbl.settings', self.L(30052))
        self._focus_start(self._fill())
        if not self.watcher:
            self.watcher = threading.Thread(target=self._watch, daemon=True)
            self.watcher.start()

    def _focus_start(self, rows):
        self.setFocusId(201 if rows else BTN_CLEAR)

    def _selected_key(self, cid):
        """Key of the selected card of a row ('' = none / placeholder)."""
        with self.lock:
            try:
                pos = self.getControl(cid).getSelectedPosition()
            except Exception:
                return ''
            keys = self.keys.get(cid) or []
            return keys[pos] if 0 <= pos < len(keys) else ''

    def _watch(self):
        """Hero follows focus; rows reload after playback (the service has
        just written the new position/entry)."""
        mon = xbmc.Monitor()
        player = xbmc.Player()
        was_playing = False
        pending, since = None, 0.0
        while not self.closing and not mon.abortRequested():
            try:
                playing = player.isPlayingVideo()
                if was_playing and not playing:
                    self.reload_at = time.time() + 2.5
                was_playing = playing
                if self.reload_at and time.time() >= self.reload_at and not playing:
                    self.reload_at = 0
                    self._fill()
                with self.lock:
                    if self.closing:
                        break
                    fid = self.getFocusId()
                    if fid not in LISTS and fid not in (BTN_CLEAR, BTN_SETTINGS):
                        # nothing of ours holds focus (Kodi refused the first
                        # setFocusId while the window was still opening)
                        self._focus_start(self.getControl(201).size())
                        fid = self.getFocusId()
                    if fid in LISTS:
                        key = self._selected_key(fid)
                        sig = (fid, key)
                        if sig != self.last_sig:
                            # wait until the focus rests a moment: no backdrop
                            # reloads while scrolling (that was the stutter)
                            if sig != pending:
                                pending, since = sig, time.time()
                            elif time.time() - since >= 0.25:
                                self.last_sig = sig
                                self._hero(self._entry(key))
            except Exception as ex:
                store.debug('home watcher: %r' % ex)
            if mon.waitForAbort(0.1):
                break

    def onClick(self, cid):
        if cid == BTN_CLEAR:
            return self._clear_all()
        if cid == BTN_SETTINGS:
            return self._settings()
        if cid in LISTS:
            key = self._selected_key(cid)
            if key:
                xbmc.executebuiltin('RunPlugin(%s)' % self.app.url(action='play', key=key))

    def _context(self, cid):
        key = self._selected_key(cid)
        # fresh copy: a download may have finished since the rows were built
        e = (store.get(key) or self._entry(key)) if key else None
        if not e:
            return
        app, L = self.app, self.L
        opts, acts = [], []
        if e.get('local') and not app._is_library(e):
            opts.append(L(30112))
            acts.append('local')
        if app._saved_link(e) and not app._is_library(e):
            opts.append(L(30088))
            acts.append('saved')
        if e.get('path') and not app._is_library(e):
            opts.append(L(30089))
            acts.append('sources')
        dl = app._download_option(e)
        if dl:
            opts.append(dl[0])
            acts.append(dl[1])
        opts += [L(30050), L(30051), L(30052)]
        acts += ['remove', 'clear', 'settings']
        c = xbmcgui.Dialog().contextmenu(opts)
        if c < 0:
            return
        act = acts[c]
        if act in ('saved', 'local', 'sources'):
            xbmc.executebuiltin('RunPlugin(%s)' % app.url(action='play', key=key, mode=act))
        elif act in ('download', 'dl_cancel'):
            xbmc.executebuiltin('RunPlugin(%s)' % app.url(action=act, key=key))
        elif act == 'remove':
            store.remove(key)
            self._fill()
        elif act == 'clear':
            self._clear_all()
        else:
            self._settings()

    def onAction(self, action):
        aid = action.getId()
        if aid in ACTION_CONTEXT:
            fid = self.getFocusId()
            if fid in LISTS:
                self._context(fid)
            return
        if aid in ACTION_BACK:
            if xbmcgui.Dialog().yesno(self.addon.getAddonInfo('name'), self.L(30097)):
                self.closing = True
                self.close()


def open_home(app):
    win = xbmcgui.Window(10000)
    if win.getProperty(OPEN_PROP) == 'true':
        return
    win.setProperty(OPEN_PROP, 'true')
    try:
        path = xbmcaddon.Addon(store.ADDON_ID).getAddonInfo('path')
        w = Home('abk_home.xml', path, 'Default', '1080i', app=app)
        try:
            w.doModal()
        finally:
            w.stop()
        del w
    finally:
        win.clearProperty(OPEN_PROP)
