# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The trailer of the title the highlight rests on, in place of the picture behind the page.

IMDb's own file comes first, looked up by the module AB Tools has for it: Kodi opens it directly and the remote stays
free. YouTube's comes second: its add-on has to find the stream first, and Kodi holds the keys back while it does.
Everything here runs on a thread of its own. Only a trailer started here is ever stopped here."""
import importlib.util
import os
import re
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import common as c, data

REST = 4.0                      # seconds on a title before its trailer starts
LOOK_UP = 1.2                   # the link is looked for from then on, so that it is at hand
QUIET = 20.0                    # after a real video Kodi's player is left alone for this long
TUBE = 'plugin.video.youtube'
BUSY = 'Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'
_ID = re.compile(r'(?:video_id=|[?&]v=|youtu\.be/|/embed/)([A-Za-z0-9_-]{11})')


def cond(text):
    return bool(xbmc.getCondVisibility(text))


def base(url):
    return (url or '').split('?', 1)[0].split('|', 1)[0]


class Director(threading.Thread):
    def __init__(self, show):
        """show(True or False): the picture gives way to the video, or comes back."""
        super().__init__(daemon=True)
        self.tell, self.shown, self.lock = show, False, threading.Lock()
        self.wish, self.since, self.window = None, 0.0, 0
        self.player = xbmc.Player()
        self.links, self.imdb = {}, None
        self.state, self.now, self.url, self.video, self.begun, self.paused = 'idle', '', '', '', 0.0, 0.0
        self.done, self.busy_at, self.late = '', 0.0, ('', 0.0)
        self.gone = False
        self.start()

    # ---- from the window's thread

    def want(self, x):
        k = data.key(x) if x and x['kind'] in data.KINDS else ''
        with self.lock:
            if k != (data.key(self.wish) if self.wish else ''):
                self.wish, self.since = x if k else None, time.time()
                if k != self.done:
                    self.done = ''

    def stop(self):
        self.want(None)
        self.gone = True

    # ---- its own thread

    def run(self):
        while True:
            try:
                self.turn()
            except Exception as e:                  # a player that closes at this very moment
                c.log('trailer: %s %s' % (type(e).__name__, e))
            if self.gone and self.state == 'idle':
                return
            time.sleep(.1)

    def show(self, on):
        if on != self.shown:
            self.shown = on
            self.tell(on)

    def file(self):
        try:
            return self.player.getPlayingFile() if self.player.isPlaying() else ''
        except RuntimeError:
            return ''

    def ours(self, name):
        if not name:
            return False
        if self.url.startswith('plugin://'):
            return bool(self.video) and self.video.lower() in name.lower()
        return base(name) == base(self.url)

    def free(self):
        """Nothing stands over the page."""
        return xbmcgui.getCurrentWindowId() == self.window and not cond('System.HasActiveModalDialog | System.ScreenSaverActive')

    def turn(self):
        now = time.time()
        with self.lock:
            x, since = self.wish, self.since
        k = data.key(x) if x else ''
        name = self.file()
        if self.late[0]:                            # a YouTube trailer nobody waits for any more
            if now > self.late[1]:
                self.late = ('', 0.0)
            elif self.state == 'idle' and name and self.late[0].lower() in name.lower():
                self.late = ('', 0.0)
                self.player.stop()
                return
        if self.state == 'idle':
            if name or cond('Player.HasMedia | ' + BUSY):
                self.busy_at = now
                return
            if not k or self.gone or k == self.done:
                return
            if now - since > LOOK_UP and k not in self.links:
                self.links[k] = self.find(x)
            if now - since < REST or now - self.busy_at < QUIET or not self.links.get(k) or not self.free():
                return
            with self.lock:
                if self.wish is not x:
                    return
            return self.open(k, x)
        if name and not self.ours(name):
            return self.let_go(now)                 # a real video has taken the player
        if self.state == 'paused':
            if now - max(since, self.paused) > .7 or self.gone or now - self.paused > 5:
                self.close()
            return
        if k != self.now or self.gone or (self.state == 'on' and not self.free()):
            if name and cond('Window.IsActive(fullscreenvideo)'):
                return self.let_go(now)             # somebody made it full screen: it is theirs
            self.show(False)
            if name and self.state == 'on' and not self.gone:
                xbmc.executeJSONRPC('{"jsonrpc":"2.0","id":1,"method":"Player.PlayPause","params":{"playerid":1,"play":false}}')
                self.state, self.paused = 'paused', now       # closing the player can hold the page up: that waits until the keys rest
                return
            return self.close()
        if self.state == 'opening':
            if name and cond(BUSY) or (not self.video and cond(BUSY)):
                xbmc.executebuiltin('Action(Back,busydialog)')          # only the spinner closes, the trailer goes on loading
            if name and self.player.isPlayingVideo() and self.player.getTime() > .25:
                self.state = 'on'
                return self.show(True)
            waited = now - self.begun
            if waited > (25 if self.video else 12) or (self.video and waited > 6 and not name and not cond(BUSY + ' | Player.HasMedia')):
                c.log('trailer: nothing came from %s' % self.url[:80])
                if cond('Window.IsActive(okdialog)'):
                    xbmc.executebuiltin('Dialog.Close(okdialog)')
                self.links[k] = self.links[k][1:]
                self.close()
        elif not name:                              # played to its end
            self.done = k
            self.show(False)
            self.clear()

    def open(self, k, x):
        url, mime = self.links[k][0]
        found = _ID.search(url) if url.startswith('plugin://') else None
        self.state, self.now, self.url, self.video, self.begun = 'opening', k, url, found.group(1) if found else '', time.time()
        title = '%s - Trailer' % (x['show'] or x['name'])
        row = xbmcgui.ListItem(title, path=url, offscreen=True)
        tag = row.getVideoInfoTag()                 # no ids, so that nothing takes it for the film itself
        tag.setTitle(title)
        tag.setMediaType('video')
        if mime:
            row.setMimeType(mime)
            row.setContentLookup(False)
        else:
            row.setProperty('IsPlayable', 'true')
        row.setProperty('abk.trailer', '1')
        home = c.home()
        home.setProperty('abk.trailer', '1')        # the build knows its trailers by these
        home.setProperty('abk.trailer.last', str(time.time()))
        self.player.play(url, row, True)

    def close(self):
        """Stops the trailer, and nothing else."""
        name = self.file()
        if name and self.ours(name):
            self.player.stop()
            end = time.time() + 3
            while self.player.isPlaying() and time.time() < end:
                time.sleep(.05)
        elif not name and self.video:
            self.late = (self.video, time.time() + 25)
        elif not name and self.state == 'opening' and time.time() - self.begun < 8:
            return                                  # still on its way: it is stopped when it is there
        self.clear()

    def let_go(self, now):
        self.show(False)
        self.busy_at = now
        self.clear()

    def clear(self):
        self.state, self.now, self.url, self.video = 'idle', '', '', ''
        c.home().clearProperty('abk.trailer')

    # ---- where it is

    def find(self, x):
        """[(address, type of file or '')], the best first."""
        out = []
        try:
            d = data.details(x) or {}
            imdb = d.get('imdb') or (x['imdb'] if x['kind'] in ('movie', 'tvshow') else '')
            if imdb:
                out += self.from_imdb(imdb)
            if c.has(TUBE):
                found = _ID.search(d.get('trailer') or '')
                if not found:
                    kind, tmdb = data.key(x).split('/')
                    found = next((m for m in (_ID.search(v['path'] or '') for v in data.listing(data.helper('videos', tmdb_type=kind, tmdb_id=tmdb, nextpage='false'), 5)[0]) if m), None)
                if found:
                    out.append(('plugin://%s/play/?video_id=%s' % (TUBE, found.group(1)), ''))
        except OSError as e:
            c.log('trailer: %s' % e)
        return out

    def from_imdb(self, imdb):
        try:
            if self.imdb is None:
                self.imdb = False
                root = xbmcvfs.translatePath('special://home/addons/plugin.program.abukarimtools/resources/lib/af3_trailers/imdb.py')
                if os.path.isfile(root):
                    spec = importlib.util.spec_from_file_location('abcinema_imdb', root)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    self.imdb = module.TrailerResolver(c.profile('trailers'), quality=720, log=c.log)
            got = self.imdb.resolve(imdb, timeout=5.0) if self.imdb else None
            return [(got['url'], got.get('mime') or 'video/mp4')] if got and got.get('url') else []
        except Exception as e:
            c.log('trailer at IMDb: %s %s' % (type(e).__name__, e))
            return []
