"""Looks at every channel of a group and marks the ones that are off. Runs in the service, so it goes on when AB Live
is closed. Asked for with the property ABLive.Test; ABLive.Testing says that one is under way."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import xbmc
import xbmcgui

from resources.lib import common as c, library, play, store

WORKERS = 6


def can(ch):
    """Plain streams are not asked: many providers allow one connection at a time."""
    link = ch['url'].split('|')[0].split('?')[0].lower()
    return link.startswith('http') and play.web_page(ch['url']) is None and (link.endswith('.m3u8') or play.unnamed(ch))


def start(gid):
    c.home().setProperty('ABLive.Test', gid)


def stop():
    c.home().setProperty('ABLive.Test', '-')


def running():
    return bool(c.home().getProperty('ABLive.Testing'))


class Checkup(threading.Thread):
    def __init__(self, gid, online):
        super().__init__(daemon=True)
        self.gid, self.online, self.halt = gid, online, False

    def run(self):
        c.home().setProperty('ABLive.Testing', '1')
        bar = xbmcgui.DialogProgressBG()
        try:
            self.go(bar)
        except Exception as e:
            c.warn('checkup: %r' % e)
        finally:
            bar.close()
            c.home().clearProperty('ABLive.Testing')

    def look(self, ch):
        while xbmc.getCondVisibility('Player.Caching') and not self.halt:       # what is being watched comes first
            time.sleep(.5)
        if self.halt:
            return None
        return bool(play.alive(ch, 5, True, True) or play.alive(ch, 8, True, True))         # twice before it is called off

    def go(self, bar):
        found = [ch for ch in library._channels(self.gid) if can(ch)]
        if not found:
            return c.notify(c.T(30487))
        if not self.online():
            return c.notify(c.T(30476), xbmcgui.NOTIFICATION_WARNING)
        bar.create('AB Live', c.T(30484) % (0, len(found)))
        news, done, off, saved = {}, 0, 0, time.time()
        known = store.health()
        with ThreadPoolExecutor(WORKERS) as pool:
            jobs = {pool.submit(self.look, ch): ch['key'] for ch in found}
            for job in as_completed(jobs):
                good, key = job.result(), jobs[job]
                if good is None:
                    continue
                done += 1
                off += not good
                if not good:
                    news[key] = {'off': int(time.time())}
                elif known.get(key, {}).get('off'):
                    news[key] = {'off': 0}
                bar.update(done * 100 // len(found), 'AB Live', c.T(30484) % (done, len(found)))
                if time.time() - saved > 8 and off < done:
                    store.seen_all(news)
                    news, saved = {}, time.time()
        if not done:
            return None
        if off == done and done > 2 or not self.online():       # all of them: the line, not the channels
            return c.notify(c.T(30476), xbmcgui.NOTIFICATION_WARNING)
        store.seen_all(news)
        c.touch('Live')
        c.log('checkup of %s: %d of %d work' % (self.gid, done - off, done))
        return c.notify(c.T(30485) % (done - off, off), ms=7000)
