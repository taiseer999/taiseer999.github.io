# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
# Injected into plugin.video.youtube (resources/lib/youtube/tv/abk_tvlook.py) by AB Tools.
# AB Tools puts it back after every YouTube update; editing it here is pointless.
"""ABK TV look: TizenTube's look and previews in the YouTube TV window, on any YouTube 8.x version.

Loaded by abk_tvfix's hook (end of tv/__init__.py) and applied at run time: nothing in YouTube's own files is
edited. Its settings are AB Tools' (YouTube TV look page), kept in
addon_data/plugin.program.abukarimtools/youtube_tv_look.json and read every time the window is laid out.

  colours   the page background and the side menu in a colour of the viewer's choice (TizenTube's Main
            Content and Navigation Bar colours)
  tiles     tiles per row (3-6, or YouTube's own setting) and how much the focused tile grows (100-115%,
            TizenTube's Disable enlarging thumbnails is 100%)
  previews  the focused video plays where its picture is once its tile keeps the focus a moment, with sound,
            for a while (TizenTube's video previews); picking it, or letting the preview run its whole length,
            goes on full screen from there
  autoplay  a video played to its end goes on to the first of its related videos after a short countdown
            (any key cancels), as YouTube's autoplay

Every part is optional: when a YouTube version changed what a part relies on, that part is skipped and logged and
the window still opens. A preview asks the play route with preview=1; AB Tools' small router.py patch makes that
tell YouTube nothing (no watch history). Without it a preview counts as a view."""
import json
import os
import re
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

VERSION = '6'
CONFIG = 'special://profile/addon_data/plugin.program.abukarimtools/youtube_tv_look.json'
DEFAULTS = {'bg': '', 'rail': '', 'columns': 0, 'zoom': 105, 'previews': True, 'delay': 3, 'length': 40,
            'sound': True, 'fullscreen': True, 'autoplay': True}
ZOOMS = (100, 105, 110, 115)
COLUMNS = (3, 4, 5, 6)
PROPERTY = 'abk.preview'  # the window's, while a preview is asked for or plays (the template shows it then)
HOME_PROPERTY = 'youtube.preview'  # Home window's, for the service (no subtitles on a preview)
KEEP_PLAYING = (0, 7, 88, 89, 91, 100, 107)  # select (onClick takes over), volume, mute, mouse
START_WAIT = 20
UP_NEXT_WAIT = 6  # seconds the next video is announced before it plays (any key cancels)
POLL = 0.25
NO_DIALOG = 9999
_state = {'applied': False, 'mtime': None, 'cfg': dict(DEFAULTS), 'laid_out': None}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[plugin.video.youtube] ABK TV look: %s' % msg, level)


# ---- settings ---------------------------------------------------------------------------------------

def _color(value):
    text = (value or '').strip().lstrip('#').upper()
    if re.fullmatch(r'[0-9A-F]{6}', text):
        return 'FF' + text
    if re.fullmatch(r'[0-9A-F]{8}', text):
        return text
    return ''


def config():
    """The look chosen in AB Tools, re-read when the file changed."""
    path = xbmcvfs.translatePath(CONFIG)
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return dict(DEFAULTS)
    if mtime != _state['mtime']:
        cfg = dict(DEFAULTS)
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
            if isinstance(data, dict):
                cfg['bg'], cfg['rail'] = _color(data.get('bg')), _color(data.get('rail'))
                cfg['columns'] = data.get('columns') if data.get('columns') in COLUMNS else 0
                cfg['zoom'] = data.get('zoom') if data.get('zoom') in ZOOMS else DEFAULTS['zoom']
                cfg['previews'] = bool(data.get('previews', DEFAULTS['previews']))
                cfg['sound'] = bool(data.get('sound', DEFAULTS['sound']))
                cfg['fullscreen'] = bool(data.get('fullscreen', DEFAULTS['fullscreen']))
                cfg['autoplay'] = bool(data.get('autoplay', DEFAULTS['autoplay']))
                cfg['delay'] = min(max(int(data.get('delay', 3)), 1), 10)
                cfg['length'] = min(max(int(data.get('length', 40)), 0), 600)
        except (OSError, ValueError, TypeError) as exc:
            _log('settings unreadable (%s) - defaults' % exc, xbmc.LOGWARNING)
        _state['mtime'], _state['cfg'] = mtime, cfg
    return dict(_state['cfg'])


def _look(cfg):
    return cfg['bg'], cfg['rail'], cfg['columns'], cfg['zoom'], cfg['previews']


# ---- colours, tiles, the preview's place: the template ----------------------------------------------

_FANART = re.compile(r'(<control type="image">)((?:(?!</control>).)*?\$INFO\[Container\(200\)\.ListItem\.Art\(fanart\)\]'
                     r'(?:(?!</control>).)*?</control>)', re.S)
_FIRST_VIDEO = re.compile(r'(<control type="videowindow">(?:(?!</control>).)*?<visible>)(Player\.HasVideo)(</visible>)',
                          re.S)


def _num(block, tag, default):
    m = re.search(r'<%s>(\d+)</%s>' % (tag, tag), block)
    return m.group(1) if m else str(default)


def transform(template, cfg):
    """The window template with the chosen colours, zoom and the preview's video window."""
    if cfg['bg']:
        template = re.sub(r'@color:background:[0-9A-Fa-f]{8}@', cfg['bg'], template)
    if cfg['rail']:
        # The side menu is the full-height plates coloured 'surface' (tiles' own plates keep theirs).
        template = re.sub(r'(<height>1080</height>\s*(?:<visible>[^<]*</visible>\s*)?(?:<animation[^>]*>[^<]*'
                          r'</animation>\s*)?<texture colordiffuse=")@color:surface:[0-9A-Fa-f]{8}@',
                          r'\g<1>' + cfg['rail'], template)
    zoom = cfg['zoom']
    template = re.sub(r'(<animation effect="zoom" start="100" end=")\d+(" center="@g:zoom_x@)',
                      r'\g<1>%d\g<2>' % zoom, template)
    if cfg['previews']:
        fanart = _FANART.search(template)
        first = _FIRST_VIDEO.search(template)
        if fanart and first:
            block = fanart.group(2)
            hero = ('<control type="videowindow"><left>%s</left><top>%s</top><width>%s</width><height>%s</height>'
                    '<visible>Player.HasVideo + !String.IsEmpty(Window.Property(%s))</visible></control>\n'
                    % (_num(block, 'left', 0), _num(block, 'top', 0), _num(block, 'width', 1060),
                       _num(block, 'height', 596), PROPERTY))
            shown = '<visible>!Player.HasVideo | String.IsEmpty(Window.Property(%s))</visible>' % PROPERTY
            template = (template[:fanart.start()] + hero + fanart.group(1) + shown + block
                        + template[fanart.end():])
            template = _FIRST_VIDEO.sub(r'\g<1>\g<2> + String.IsEmpty(Window.Property(%s))\g<3>' % PROPERTY,
                                        template, count=1)
        else:
            _state['no_hero'] = True
            _log('previews: the window has no place for them in this version - off', xbmc.LOGWARNING)
    return template


def _patch_skin(skin):
    if hasattr(skin, 'COLUMNS') and 6 not in skin.COLUMNS:
        skin.COLUMNS = tuple(skin.COLUMNS) + (6,)
    columns_setting = skin.columns_setting

    def columns():
        return config()['columns'] or columns_setting()

    skin.columns_setting = columns
    geometry = skin.geometry

    def measures(*args, **kwargs):
        if hasattr(skin, 'FOCUS_ZOOM'):
            skin.FOCUS_ZOOM = config()['zoom'] / 100.0  # room for the grown tile
        return geometry(*args, **kwargs)

    skin.geometry = measures
    render = skin.render

    def rendered(template, *args, **kwargs):
        cfg = config()
        _state['laid_out'] = _look(cfg)
        _log('laid out: tiles %s, zoom %d%%, page %s, side menu %s, previews %s'
             % (cfg['columns'] or "YouTube's", cfg['zoom'], cfg['bg'] or 'default', cfg['rail'] or 'default',
                'on' if cfg['previews'] else 'off'))
        try:
            template = transform(template, cfg)
        except Exception as exc:
            _log('template: %s' % exc, xbmc.LOGWARNING)
        return render(template, *args, **kwargs)

    skin.render = rendered

    # Two TV windows opened at once (an add-on tab firing twice) write the same file: one read it half
    # written ("Unable to load window XML ... Failed to open file", then "Non-Existent Control 100").
    # Write it to a file of its own and move that into place, which is atomic.
    write_window = getattr(skin, 'write_window', None)
    if write_window and getattr(skin, 'MEDIA', None):
        def written(template_path, xml_name, folder, fonts, measures=None, *args, **kwargs):
            try:
                with open(template_path, encoding='utf-8') as handle:
                    template = handle.read()
                target = os.path.join(folder, 'resources', 'skins', 'Default', '1080i')
                os.makedirs(target, exist_ok=True)
                xml = skin.render(template, fonts, skin.MEDIA, os.path.join(skin.MEDIA, 'icon.png'), measures,
                                  skin.skin_colors(), *args, **kwargs)
                temp = os.path.join(target, '.%s.%d.tmp' % (xml_name, os.getpid() ^ threading.get_ident()))
                with open(temp, 'w', encoding='utf-8') as handle:
                    handle.write(xml)
                os.replace(temp, os.path.join(target, xml_name))
                return folder
            except TypeError:
                return write_window(template_path, xml_name, folder, fonts, measures, *args, **kwargs)

        skin.write_window = written


# ---- previews ---------------------------------------------------------------------------------------

class Previews(object):
    def __init__(self, window, ns):
        self.window, self.ns = window, ns
        self._timer = None
        self._token = 0
        self._playing = None
        self._item = None  # the tile whose video previews (for going on full screen)
        self._muted = False
        self._lock = threading.RLock()

    def active(self):
        return self._playing is not None

    def schedule(self):
        if self._timer:
            self._timer.cancel()
            self._timer = None
        cfg = config()
        if not cfg['previews'] or _state.get('no_hero'):
            return
        self._token += 1
        self._timer = threading.Timer(cfg['delay'], self._fire, (self._token,))
        self._timer.daemon = True
        self._timer.start()

    def _focused(self):
        window, rows = self.window, self.ns['ROWS']
        if window.getFocusId() != rows[0]:
            return None
        row = window._row(0)
        position = window.getControl(rows[0]).getSelectedPosition()
        if not row or not 0 <= position < len(row.items):
            return None
        item = row.items[position]
        if item.get('kind') != 'video' or item.get('live') or item.get('upcoming'):
            return None
        video_id = self.ns['router'].video_id_of(item)
        return (video_id, item) if video_id else None

    def _fire(self, token):
        router = self.ns['router']
        with self._lock:
            if token != self._token or self._playing:
                return
            try:
                if xbmcgui.getCurrentWindowId() != getattr(self.window, '_abk_window_id', None):
                    return
                if xbmcgui.getCurrentWindowDialogId() != NO_DIALOG or xbmc.Player().isPlaying():
                    return  # a menu is up, or something plays: never cut off what the viewer started
                focused = self._focused()
            except (RuntimeError, AttributeError, KeyError):
                return
            if not focused:
                return
            video_id, item = focused
            start = None
            duration, pct = item.get('duration') or 0, item.get('watched_pct') or 0
            if duration and 0 < pct < getattr(self.window, 'threshold', 90):
                start = duration * pct // 100  # on from where it was left
            self._playing, self._item = video_id, item
            self.window.setProperty(PROPERTY, video_id)
            xbmcgui.Window(10000).setProperty(HOME_PROPERTY, video_id)
            if not config()['sound'] and not xbmc.getCondVisibility('Player.Muted'):
                xbmc.executebuiltin('Mute')
                self._muted = True
            _log('previewing %s' % video_id)
            xbmc.executebuiltin('PlayMedia(%s,1,noresume)' % router.url_for('play', v=video_id, t=start, preview=1))
        threading.Thread(target=self._watch, args=(token, video_id), name='abk-yt-preview').start()

    def _watch(self, token, video_id):
        monitor, player = xbmc.Monitor(), xbmc.Player()

        def ours():
            try:
                return player.isPlaying() and video_id in player.getPlayingFile()
            except RuntimeError:
                return False

        waited = 0.0
        while not ours():
            if token != self._token or self._playing != video_id or waited > START_WAIT:
                if self._playing == video_id and token == self._token:
                    self._end()
                return
            if monitor.waitForAbort(POLL):
                return
            waited += POLL
        length, started = config()['length'], time.time()
        while ours() and token == self._token and self._playing == video_id:
            if length and time.time() - started >= length:
                if config()['fullscreen']:
                    self._go_full_screen(token, video_id)  # watched the whole preview: on with the video
                else:
                    self.stop()
                return
            if monitor.waitForAbort(POLL):
                return
        if token == self._token and self._playing == video_id:
            self._end()

    def stop(self):
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self._token += 1
            video_id = self._playing
            if not video_id:
                return
            player = xbmc.Player()
            try:
                if player.isPlaying() and video_id in player.getPlayingFile():
                    player.stop()
            except RuntimeError:
                pass
            self._end()

    def _go_full_screen(self, token, video_id):
        """The preview played its length with nobody moving on: the video goes on full screen from there, as
        picking it would (watch history, resume point, what follows it)."""
        with self._lock:
            if token != self._token or self._playing != video_id:
                return
            item = self._item
            at = self.take_over(video_id)
        if item and at:
            _log('preview of %s watched to its end - on full screen from %ds' % (video_id, at))
            try:
                self.window._guarded(self.window._play, item, at)
            except (RuntimeError, AttributeError) as exc:
                _log('full screen: %s' % exc, xbmc.LOGWARNING)

    def take_over(self, video_id):
        at = None
        if video_id and video_id == self._playing:
            try:
                player = xbmc.Player()
                if player.isPlaying() and video_id in player.getPlayingFile():
                    at = int(player.getTime()) or None
            except RuntimeError:
                pass
        self.stop()
        return at

    def _end(self):
        self._playing = None
        xbmcgui.Window(10000).clearProperty(HOME_PROPERTY)
        if self._muted:
            self._muted = False
            if xbmc.getCondVisibility('Player.Muted'):
                xbmc.executebuiltin('Mute')
        try:
            self.window.clearProperty(PROPERTY)
        except RuntimeError:
            pass


def _previews(window):
    found = window.__dict__.get('_abk_previews')
    if found is None:
        found = window.__dict__['_abk_previews'] = Previews(window, _NS)
    return found


_NS = {}


def _patch_window(window_mod, router):
    cls = window_mod.TVWindow
    for name in ('onAction', 'onClick', 'onInit', '_row', '_play', '_guarded', '_show_now_playing', 'close'):
        if not hasattr(cls, name):
            raise AttributeError('TVWindow.%s missing' % name)
    rows = getattr(window_mod, 'ROWS')
    _NS.update(ROWS=rows, router=router)
    on_init, on_action, on_click = cls.onInit, cls.onAction, cls.onClick
    now_playing, close = cls._show_now_playing, cls.close
    columns_changed = getattr(cls, '_columns_changed', None)
    show_related = getattr(cls, '_show_related_after', None)
    related = getattr(window_mod, 'related', None)
    if show_related and related and hasattr(related, 'wanted'):
        # Autoplay: a video played to its end goes on to a related one, as YouTube does. The window only looks
        # for related videos after a video when YouTube's "related after playback" setting is on: on with
        # autoplay too.
        wanted = related.wanted
        related.wanted = lambda: config()['autoplay'] or wanted()

    def onInit(self):  # noqa: N802 (Kodi API)
        self._abk_window_id = xbmcgui.getCurrentWindowId()
        on_init(self)
        _previews(self).schedule()

    def onAction(self, action):  # noqa: N802
        self.__dict__['_abk_key_at'] = time.time()  # a key cancels the next video's countdown
        keep = action.getId() in KEEP_PLAYING
        if not keep:
            _previews(self).stop()  # moving on, going back, a menu: the preview ends
        on_action(self, action)
        if not keep:
            _previews(self).schedule()

    def onClick(self, control_id):  # noqa: N802
        previews = _previews(self)
        if control_id == rows[0] and previews.active():
            try:
                row = self._row(0)
                position = self.getControl(rows[0]).getSelectedPosition()
                item = row.items[position] if row and 0 <= position < len(row.items) else None
            except (RuntimeError, AttributeError):
                item = None
            video_id = router.video_id_of(item) if item and item.get('kind') == 'video' else None
            at = previews.take_over(video_id)
            if at:
                row.pos = position
                self._guarded(self._play, item, at)  # on full screen from where the preview got to
                return
        else:
            previews.stop()
        on_click(self, control_id)

    def _show_now_playing(self):
        if _previews(self).active():
            return  # a preview isn't what the viewer chose to play: no Now playing entry for it
        now_playing(self)

    def close_(self):
        _previews(self).stop()
        close(self)

    def _show_related_after(self, video_id, title):
        show_related(self, video_id, title)  # the related videos, as a screen of their own
        if config()['autoplay']:
            _up_next(self, video_id, router, related)

    # A subclass, not assignments on TVWindow: on Kodi 23 (Python 3.15) setting attributes on the window class
    # fails ("cannot modify read-only attribute"). open_window imports window.TVWindow when it opens the window,
    # so it gets this one.
    members = {'onInit': onInit, 'onAction': onAction, 'onClick': onClick,
               **({'_show_related_after': _show_related_after} if show_related else {}),
               '_show_now_playing': _show_now_playing, 'close': close_,
               '__module__': cls.__module__, '__doc__': cls.__doc__}
    if columns_changed:
        def _columns_changed(self):
            # The look chosen in AB Tools changed while the window was behind: lay it out again.
            return columns_changed(self) or (_state['laid_out'] is not None and
                                              _look(config()) != _state['laid_out'])
        members['_columns_changed'] = _columns_changed
    LookWindow = type('TVWindow', (cls,), members)
    window_mod.TVWindow = LookWindow


def _up_next(window, ended, router, related):
    """After `ended` played to its end and its related videos show: announce the first of them, then play it
    unless a key was pressed meanwhile (the viewer stays on the related videos then)."""
    try:
        screen = window.stack[-1] if window.stack else None
        items = [i for row in (screen.rows if screen else []) for i in row.items]
    except (AttributeError, IndexError):
        return
    nxt = next((i for i in items if i.get('kind') == 'video' and not i.get('live') and not i.get('upcoming')
                and router.video_id_of(i) not in (None, ended)), None)
    if not nxt:
        return
    arabic = xbmc.getLanguage(xbmc.ISO_639_1) == 'ar'
    heading = 'التالي خلال %d ث' % UP_NEXT_WAIT if arabic else 'Up next in %d s' % UP_NEXT_WAIT
    hint = 'اضغط أي زر للإلغاء' if arabic else 'Press any key to cancel'
    xbmcgui.Dialog().notification(heading, '%s - %s' % (nxt.get('title') or '', hint), xbmcgui.NOTIFICATION_INFO,
                                  UP_NEXT_WAIT * 1000, False)
    asked = time.time()
    monitor = xbmc.Monitor()
    while time.time() - asked < UP_NEXT_WAIT:
        if monitor.waitForAbort(0.25):
            return
        if window.__dict__.get('_abk_key_at', 0) > asked or xbmc.Player().isPlaying():
            _log('up next cancelled')
            return
    if hasattr(related, 'tv_open') and not related.tv_open():
        return  # the TV window closed meanwhile
    _log('up next after %s: %s' % (ended, router.video_id_of(nxt)))
    duration, pct = nxt.get('duration') or 0, nxt.get('watched_pct') or 0
    start = duration * pct // 100 if duration and 0 < pct < getattr(window, 'threshold', 90) else 0
    window._guarded(window._play, nxt, start)


# ---- wiring -----------------------------------------------------------------------------------------

def apply():
    if _state['applied']:
        return
    _state['applied'] = True
    import importlib
    tv = __name__.rpartition('.')[0]
    yt = tv.rpartition('.')[0]
    try:
        skin = importlib.import_module(tv + '.skin')
    except Exception as exc:
        _log('no tv.skin (%s) - nothing done' % exc, xbmc.LOGWARNING)
        return
    if hasattr(skin, 'color_settings') or hasattr(skin, 'ZOOMS'):
        _log('this YouTube version has its own look settings - nothing done')
        return
    parts = []
    for name, fn, mods in (('colours+tiles', _patch_skin, ('.skin',)),
                           ('previews', _patch_window, ('.window', '..router'))):
        try:
            args = [importlib.import_module((yt + m[1:]) if m.startswith('..') else (tv + m)) for m in mods]
            fn(*args)
            parts.append(name)
        except Exception as exc:
            if name == 'previews':
                _state['no_hero'] = True
            _log('%s skipped: %s' % (name, exc), xbmc.LOGWARNING)
    _log('v%s applied: %s' % (VERSION, ', '.join(parts) or 'nothing'))
