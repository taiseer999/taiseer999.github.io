# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
disc_menu.py - ABUKARIM TOOLS (4.7.36)

The runtime half of Toggles > "AF3: Disc Menu for ISO Streams" (skin bool
abk.discmenu, af3_discmenu_toggle.py). Two AF3 OSD buttons call it while a
Blu-ray ISO plays from a stream (http... .iso):

  go=menu    the ISO plays as the main movie (normal AF3 player): reopen the
             same ISO in disc-menu mode (HDMV / BD-J menus).
  go=normal  the ISO plays in disc-menu mode: back to the main movie in the
             normal player, at the same point.

Kodi paths (xbmc/utils/URIUtils.cpp, GetBlurayPath / GetBlurayMenuPath):
  udf://<enc iso url>/                       the ISO opened as a disc
  bluray://<enc udf path>/menu               disc-menu mode
  bluray://<enc udf path>/root/main          directory: the main movie playlist
  bluray://<enc udf path>/BDMV/PLAYLIST/00800.mpls   one playlist = main movie
The new item carries the ListItem property playlist_chosen=true, so Kodi's own
"Blu-ray playback mode" setting (Settings > Player > Discs) does not turn the
path into something else again (ApplicationPlay GetMenuDecisions).
"""
import hashlib
import os
import stat
import time
import urllib.request
from urllib.parse import unquote

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

TITLE = 'ABUKARIM TOOLS'
_HOME = 10000
_POS_PROP = 'abk.discmenu.pos.%s'
_RFC1738 = '-._!()'                 # what Kodi's URIUtils::URLEncode leaves alone
_MAIN_MIN = 40 * 60                 # a title this long is the movie, not a menu loop
_EXTRA_MIN = 3 * 60                 # 4.12.109: a disc extra (featurette) - longer than a menu loop


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools DiscMenu] %s' % msg, level)


def _enc(text):
    """Kodi's URIUtils::URLEncode (RFC1738 set, lower-case hex)."""
    out = []
    for b in text.encode('utf-8'):
        c = chr(b)
        if c.isascii() and (c.isalnum() or c in _RFC1738):
            out.append(c)
        else:
            out.append('%%%02x' % b)
    return ''.join(out)


def _host(url, proto):
    """Decoded host part of proto://<host>/... (Kodi encodes nested URLs there)."""
    rest = url[len(proto):]
    return unquote(rest.split('/', 1)[0])


def _iso_url(path):
    """The stream URL of the ISO behind a raw / udf:// / bluray:// path, or a
    disc served by disc_stream (4.8.79: also links with no .iso in them that
    the rescue opened as a disc - Home abk.disc.source)."""
    from resources.lib import disc_stream
    key = disc_stream.key_of(path)
    if key:
        disc = disc_stream.disc_for(key)
        return (disc or {}).get('link', '')
    source = xbmcgui.Window(_HOME).getProperty(disc_stream.SOURCE_PROP)
    for _ in range(3):
        low = path.lower()
        if low.startswith('bluray://'):
            path = _host(path, 'bluray://')
        elif low.startswith('udf://'):
            path = _host(path, 'udf://')
        else:
            break
    low = path.lower()
    if low.startswith('http') and '.iso' in low:
        return path
    if source and low.startswith('http') and path.split('|', 1)[0] == source.split('|', 1)[0]:
        return source
    return ''


def _bluray_base(iso):
    """bluray://<enc udf://<enc iso>/>/ - as URIUtils::GetBlurayPath builds it."""
    return 'bluray://%s/' % _enc('udf://%s/' % _enc(iso))


def _playing_path():
    for label in ('Player.Filenameandpath',):
        p = xbmc.getInfoLabel(label)
        if p and _iso_url(p):
            return p
    try:
        p = xbmc.Player().getPlayingFile()
        if p and _iso_url(p):
            return p
    except Exception:
        pass
    return ''


def _key(iso):
    return hashlib.md5(iso.encode('utf-8')).hexdigest()[:12]


def _listitem(path, start=0.0, chosen=True):
    """A ListItem for path that keeps what the OSD shows (title, art, ids)."""
    gi = xbmc.getInfoLabel
    title = gi('VideoPlayer.Title') or gi('Player.Title')
    li = xbmcgui.ListItem(label=title, path=path, offscreen=True)
    try:
        src = xbmc.Player().getVideoInfoTag()
    except Exception:
        src = None
    tag = li.getVideoInfoTag()

    def _set(fn, *val):
        try:
            if all(v not in (None, '', -1, 0) for v in val):
                fn(*val)
        except Exception:
            pass

    if src is not None:
        _set(tag.setTitle, src.getTitle() or title)
        _set(tag.setOriginalTitle, src.getOriginalTitle())
        _set(tag.setMediaType, src.getMediaType())
        _set(tag.setYear, src.getYear())
        _set(tag.setPlot, src.getPlot())
        _set(tag.setTvShowTitle, src.getTVShowTitle())
        _set(tag.setSeason, src.getSeason())
        _set(tag.setEpisode, src.getEpisode())
        _set(tag.setIMDBNumber, src.getIMDBNumber())
        _set(tag.setGenres, src.getGenres())
        _set(tag.setDuration, src.getDuration())
        try:
            ids = {}
            for k in ('tmdb', 'imdb', 'tvdb', 'trakt'):
                v = src.getUniqueID(k)
                if v:
                    ids[k] = v
            if ids:
                tag.setUniqueIDs(ids, 'tmdb' if 'tmdb' in ids else list(ids)[0])
        except Exception:
            pass
    else:
        _set(tag.setTitle, title)
    art = {}
    for k in ('poster', 'fanart', 'thumb', 'clearlogo', 'landscape', 'banner',
              'keyart', 'discart', 'tvshow.poster', 'tvshow.fanart', 'tvshow.clearlogo'):
        v = gi('Player.Art(%s)' % k)
        if v:
            art[k] = v
    if art:
        li.setArt(art)
    # Kodi's "Blu-ray playback mode" must not rewrite the path we chose
    if chosen:
        li.setProperty('playlist_chosen', 'true')
    if start > 1:
        li.setProperty('StartOffset', '%.3f' % start)
    return li


def _main_playlist(base):
    """bluray://.../BDMV/PLAYLIST/xxxxx.mpls of the main movie, or ''."""
    for sub in ('root/main', 'root/titles'):
        try:
            _dirs, files = xbmcvfs.listdir(base + sub)
        except Exception as e:
            _log('listdir %s failed: %s' % (sub, e), xbmc.LOGWARNING)
            continue
        for f in files:
            if f.lower().endswith('.mpls'):
                _log('main movie playlist (%s): %s' % (sub, f))
                return base + 'BDMV/PLAYLIST/' + f
    return ''


def _play(path, li):
    xbmc.executebuiltin('Dialog.Close(videoosd,true)')
    # 4.12.89: the stream came through a playlist item (TMDb Helper's play
    # link); left there, Kodi went back to it when the disc title changed,
    # resolved it again and stopped the film (kodi.log 2026-11-30 18:35:33
    # "Playlist Player: skipping unplayable item: 0")
    try:
        xbmc.PlayList(xbmc.PLAYLIST_VIDEO).clear()
    except Exception:
        pass
    xbmc.Player().play(path, li)


# 4.12.89: a disc menu that never starts (the second try at 18:37:45 stopped
# at "Creating Demuxer" with no picture for minutes) goes back to the film.
_MENU_WAIT = 90                       # 4.12.90: was 120


def _menu_watch(iso, playing, path, started):
    """4.12.90: "running" = the play time moves on in two samples in a row.
    4.12.89 compared with the FIRST time read - the film left at 515 s, then
    the menu at 0 s: never "1 s later" - and stopped a film started from the
    menu 45 s into it (kodi.log 2026-11-30 18:54:43 -> 18:55:28)."""
    player = xbmc.Player()
    mon = xbmc.Monitor()
    prev, moving, idle = None, 0, 0
    try:
        while not mon.abortRequested() and time.time() - started < _MENU_WAIT:
            if mon.waitForAbort(2):
                return
            try:
                now_path = player.getPlayingFile() if player.isPlaying() else ''
            except Exception:
                now_path = ''
            if now_path and now_path != path and 'bluray://' not in now_path:
                return                          # something else plays now
            idle = 0 if now_path else idle + 1
            if idle >= 3:
                return                          # stopped (by the user) - leave it so
            try:
                t = player.getTime() if player.isPlayingVideo() else None
            except Exception:
                t = None
            if t is not None and prev is not None and 0.5 <= t - prev <= 10:
                moving += 1
            else:
                moving = 0
            prev = t
            if moving >= 2:
                _log('disc menu running after %.0fs' % (time.time() - started))
                _film_handover(iso, playing, path, player, mon)
                return
        if mon.abortRequested():
            return
        _log('disc menu did not start in %ds - back to the movie' % _MENU_WAIT, xbmc.LOGWARNING)
        xbmcgui.Dialog().notification(TITLE, T(32424), xbmcgui.NOTIFICATION_WARNING, 5000)
        try:
            player.stop()
            xbmc.sleep(1500)
        except Exception:
            pass
        _to_normal(iso, playing)
    finally:
        del mon


def _film_handover(iso, playing, path, player, mon):
    """4.12.93: the film started from a Java (BD-J) menu plays in Kodi's menu
    mode - the disc keeps a graphics layer, Kodi thinks the menu is still on
    and sends OK / Back / arrows to the disc: no OSD, no pause, no stop
    (kodi.log 2026-11-30 19:23:49). Once a film-length title runs, it goes to
    the normal player at the same place - same title, full OSD; the Disc Menu
    button there opens the menu again."""
    moving, prev = 0, None
    menu_total, xmoving, tried = None, 0, set()
    while not mon.abortRequested():
        if mon.waitForAbort(2):
            return
        try:
            if not player.isPlayingVideo():
                return
            now_path = player.getPlayingFile()
            t, total = player.getTime(), player.getTotalTime()
        except Exception:
            return
        if now_path != path:
            return                              # something else plays now
        # 4.12.102: and with film sound (5.1 and up) - the disc's menu
        # background is a 238 min playlist with 2.0 AC3 (00003, John Wick 4):
        # it was taken for the film and the menu was left by itself
        # (kodi.log 2026-12-01 06:31:20 "0 of 238 min")
        try:
            chans = int(xbmc.getInfoLabel('VideoPlayer.AudioChannels') or 0)
        except ValueError:
            chans = 0
        advancing = prev is not None and 0.5 <= t - prev <= 10
        film = total >= _MAIN_MIN and chans >= 6
        if film and advancing:
            moving += 1
        else:
            moving = 0
        # 4.12.109: an extra started from the menu (kodi.log 2026-12-01
        # 08:10:14, John Wick 4 special features: H.264, 2.0) plays in menu
        # mode too - no OSD. A title of another length than the menu's own
        # loop, 3 min and longer, goes to the normal player like the film.
        if menu_total is None and total > 0:
            menu_total = total
        extra = (not film and menu_total is not None and total >= _EXTRA_MIN
                 and abs(total - menu_total) > 3 and round(total) not in tried)
        xmoving = xmoving + 1 if extra and advancing else 0
        prev = t
        if xmoving >= 3:
            tried.add(round(total))
            if _extra_to_normal(iso, playing, total, t):
                return
            xmoving = 0
            continue
        if moving >= 3:
            _log('film from the disc menu (%.0f of %.0f min) - to the normal player for the OSD'
                 % (t / 60.0, total / 60.0))
            xbmcgui.Dialog().notification(TITLE, T(32425), xbmcgui.NOTIFICATION_INFO, 4000)
            _to_normal(iso, playing, total)
            return


def _extra_to_normal(iso, playing, total, at):
    """4.12.109: the disc extra that plays now, in the normal player at the
    same place. False = its playlist was not found (left in the menu)."""
    disc = _served(iso, playing)
    name = _title_by_length(disc, total) if disc else ''
    if not name:
        _log('disc extra of %.0f min: no playlist of that length - left in the menu' % (total / 60.0))
        return False
    path = disc['base'] + 'BDMV/PLAYLIST/' + name
    _log('disc extra from the menu (%.0f of %.0f min, %s) - to the normal player for the OSD'
         % (at / 60.0, total / 60.0, name))
    xbmcgui.Dialog().notification(TITLE, T(32462), xbmcgui.NOTIFICATION_INFO, 4000)
    _play(path, _listitem(path, at))
    return True


def _title_by_length(disc, total):
    """The disc's playlist as long as the title that plays (within 3 s), or ''."""
    try:
        from resources.lib import disc_stream
        number = disc_stream.port()
        info = disc_stream.disc_for(disc.get('key') or '') or {}
        names = [k.rsplit('/', 1)[-1] for k, v in (info.get('files') or {}).items()
                 if k.lower().startswith('bdmv/playlist/') and k.lower().endswith('.mpls') and not v.get('dir')]
        best = ('', 3.0)
        for n in names:
            url = 'http://127.0.0.1:%d/abkdisc/%s/BDMV/PLAYLIST/%s' % (number, disc['key'], n)
            with urllib.request.urlopen(url, timeout=10) as r:
                secs = disc_stream.playlist_seconds(r.read())
            if abs(secs - total) < best[1]:
                best = (n, abs(secs - total))
        return best[0]
    except Exception as e:
        _log('title by length: %s' % e, xbmc.LOGWARNING)
        return ''


def _busy(on):
    xbmc.executebuiltin('ActivateWindow(busydialognocancel)' if on
                        else 'Dialog.Close(busydialognocancel,true)')


# ── Java for BD-J menus (4.7.38) ──
# Most UHD and many newer Blu-rays have Java (BD-J) menus; libbluray runs them
# with the JRE from Team CoreELEC's "JRE for BD-J menus" (tools.jre.zulu).
# HDMV menus need nothing. The add-on's profile.d/jre.profile sets JAVA_HOME
# and LIBBLURAY_CP at boot only, so right after an install libbluray would
# not find Java until a reboot - the same two variables are put into Kodi's
# process environment here (os.environ -> putenv), which libbluray reads
# when it starts BD-J.
_JRE = 'tools.jre.zulu'
_JRE_REPO = 'repository.taiseer'          # fallback source: Taiseer repo zip
_JRE_ASKED = 'abk.discmenu.jre_asked'


def _jre_dir():
    return os.path.join(xbmcvfs.translatePath('special://home/addons/'), _JRE)


def _jre_present():
    return os.path.isfile(os.path.join(_jre_dir(), 'addon.xml'))


def _jre_install():
    """Kodi's installer (enabled repos) first, then the repository.taiseer zip."""
    from resources.lib import addon_portal as ap
    _busy(True)
    try:
        if ap._kodi_install(_JRE, timeout_ms=180000):
            return True
        _log('%s not in the enabled repos - trying %s' % (_JRE, _JRE_REPO), xbmc.LOGWARNING)
        try:
            url, ver = ap._resolve_zip_in_repo(_JRE_REPO, _JRE)
        except Exception as e:
            url, ver = None, ''
            _log('repo lookup failed: %s' % e, xbmc.LOGWARNING)
        if url and ap._install_zip(url, _JRE):
            _log('%s %s installed from %s' % (_JRE, ver, _JRE_REPO))
            return True
        return _jre_present()
    finally:
        _busy(False)


def _jre_fix_modes(root):
    """Python's zip extract drops the exec bits; Java needs them on its binaries."""
    jre = os.path.join(root, 'jre')
    for base, _dirs, files in os.walk(jre):
        for f in files:
            if base.endswith(os.sep + 'bin') or '.so' in f or f == 'jexec':
                fp = os.path.join(base, f)
                try:
                    mode = os.stat(fp).st_mode
                    if not mode & stat.S_IXUSR:
                        os.chmod(fp, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass


def _jre_env(root):
    root = root.rstrip('/\\')
    if os.environ.get('JAVA_HOME') != root:
        os.environ['JAVA_HOME'] = root
        _log('JAVA_HOME=%s (process env, no reboot needed)' % root)
    if not os.environ.get('LIBBLURAY_CP'):
        os.environ['LIBBLURAY_CP'] = root + '/'


def _ensure_jre():
    """Java ready for BD-J menus, or a clear note why not. Never blocks the
    menu itself - HDMV discs open without Java."""
    win = xbmcgui.Window(_HOME)
    if not _jre_present():
        if win.getProperty(_JRE_ASKED):
            return False                      # asked this session - no nagging
        win.setProperty(_JRE_ASKED, '1')
        if not xbmcgui.Dialog().yesno(TITLE, T(32110)):
            return False
        if not _jre_install():
            xbmcgui.Dialog().ok(TITLE, T(32111))
            return False
        xbmcgui.Dialog().notification(TITLE, T(32112), xbmcgui.NOTIFICATION_INFO, 3000)
    try:
        from resources.lib import addon_portal as ap
        ap._wait_registered(_JRE, timeout_ms=10000)
        ap._enable(_JRE)
    except Exception as e:
        _log('enable %s: %s' % (_JRE, e), xbmc.LOGWARNING)
    root = _jre_dir()
    _jre_fix_modes(root)
    _jre_env(root)
    return True


def _free_ad_slots(limit):
    """4.9.7: AllDebrid is full of unfinished transfers - say so plainly and,
    if the user agrees, remove them. True when a slot was freed."""
    from resources.lib import disc_debrid
    _busy(False)
    try:
        stalled = disc_debrid.ad_stalled()
    except Exception as e:
        _log('AllDebrid active list: %s' % e, xbmc.LOGWARNING)
        stalled = []
    if not stalled:
        xbmcgui.Dialog().ok(TITLE, T(32287) % limit)
        return False
    if not xbmcgui.Dialog().yesno(TITLE, T(32288) % (limit, len(stalled)),
                                  nolabel=T(32290), yeslabel=T(32289)):
        return False
    _busy(True)
    gone = disc_debrid.ad_delete([m['id'] for m in stalled])
    if not gone:
        xbmcgui.Dialog().notification(TITLE, T(32287) % limit, xbmcgui.NOTIFICATION_WARNING, 6000)
        return False
    xbmcgui.Dialog().notification(TITLE, T(32291) % gone, xbmcgui.NOTIFICATION_INFO, 3000)
    return True


def _served(iso, playing=''):
    """4.8.79: away from CoreELEC / LibreELEC, Kodi hangs on a streamed udf://
    image - the disc is served as a folder by disc_stream instead.
    {'base', 'java', 'main', ...} or None."""
    from resources.lib import disc_stream
    key = disc_stream.key_of(playing)
    if key:
        disc = disc_stream.disc_info(key)
        if disc:
            return disc
    _busy(True)
    try:
        if iso.startswith('debrid:'):
            # 4.8.81: a whole disc in a debrid torrent (disc_debrid)
            from resources.lib import disc_debrid
            try:
                try:
                    return disc_debrid.open_disc(disc_debrid.current_pick(), playing)
                except disc_debrid.SlotsFull as e:
                    # 4.9.7: offer to clear the stalled transfers, then try once more
                    _log('debrid disc: %s' % e, xbmc.LOGWARNING)
                    if not _free_ad_slots(e.arg):
                        return False
                    return disc_debrid.open_disc(disc_debrid.current_pick(), playing)
            except disc_debrid.DebridError as e:
                _log('debrid disc: %s' % e, xbmc.LOGWARNING)
                text = T(e.sid)
                if '%s' in text:
                    text = text % e.arg
                xbmcgui.Dialog().notification(TITLE, text, xbmcgui.NOTIFICATION_WARNING, 6000)
                return False
            except Exception as e:
                _log('debrid disc failed: %s' % e, xbmc.LOGWARNING)
                return None
        return disc_stream.open_image(iso)
    finally:
        _busy(False)


def _kodi_reads(iso):
    """CoreELEC opens a streamed image itself (udf://) - but not one from
    AB Tools' Usenet server: every scattered read there is a whole article,
    and Kodi hung for minutes (4.12.108). Those go through the disc server."""
    return _on_coreelec() and not iso.startswith('debrid:') and '/abknzb/' not in iso


def _on_coreelec():
    from resources.lib import disc_stream
    return disc_stream.on_coreelec()


# 4.12.94: Java discs keep a "Resume?" bookmark in BD-J persistent storage
# when they are left; on the next menu, Yes hangs Kodi's Blu-ray player
# (kodi.log 2026-11-30 19:34:30 -> 19:35:57: no picture, no new stream). The
# place in the film is kept by AB Tools itself (Disc Menu button = back to
# where you were), so the disc's own bookmark is cleared before each menu.
_BDJ_STORES = ('special://userdata/cache/bluray/persistent/',
               'special://masterprofile/cache/bluray/persistent/',
               'special://envhome/.local/share/bluray/dvb.persistent.root/')


# 4.12.102: a title played from a Java menu (extras, trailers - not handed
# to the normal player) keeps Kodi in menu mode: OK / Back go to the disc and
# the OSD never opens. A long press of OK opens it (Kodi runs a keymap's
# built-in before the player's menu handling).
_OSD_KEYMAP = 'special://profile/keymaps/abk-discmenu-osd.xml'
_OSD_KEYMAP_XML = '''<keymap>
    <!-- AB Tools - disc menus: a long press of OK opens the OSD (Kodi's menu
         mode sends a short press to the disc) -->
    <FullscreenVideo>
        <keyboard>
            <return mod="longpress">ActivateWindow(VideoOSD)</return>
            <enter mod="longpress">ActivateWindow(VideoOSD)</enter>
        </keyboard>
        <remote>
            <select mod="longpress">ActivateWindow(VideoOSD)</select>
        </remote>
    </FullscreenVideo>
</keymap>
'''


def _osd_keymap():
    path = xbmcvfs.translatePath(_OSD_KEYMAP)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            if f.read() == _OSD_KEYMAP_XML:
                return
    except OSError:
        pass
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(_OSD_KEYMAP_XML)
        xbmc.executebuiltin('Action(reloadkeymaps)')
        _log('disc menus: long press of OK opens the OSD (%s)' % path)
    except OSError as e:
        _log('OSD keymap: %s' % e, xbmc.LOGWARNING)


def _forget_disc_resume():
    import shutil
    for store in _BDJ_STORES:
        gone = []
        root = xbmcvfs.translatePath(store)
        try:
            names = os.listdir(root)
        except OSError:
            continue
        for n in names:
            p = os.path.join(root, n)
            try:
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p)
                else:
                    os.remove(p)
                gone.append(n)
            except OSError as e:
                _log('BD-J storage %s: %s' % (p, e), xbmc.LOGWARNING)
        if gone:
            _log('disc bookmarks cleared in %s (%s)' % (root, ', '.join(gone)))


def _to_menu(iso, playing=''):
    player = xbmc.Player()
    try:
        pos = player.getTime()
    except Exception:
        pos = 0.0
    if _kodi_reads(iso):
        _ensure_jre()
        path = _bluray_base(iso) + 'menu'
    else:
        disc = _served(iso, playing)
        if disc is False:                   # already said why
            return
        if not disc:
            xbmcgui.Dialog().notification(TITLE, T(32271), xbmcgui.NOTIFICATION_WARNING, 4000)
            return
        if _on_coreelec():
            _ensure_jre()
        elif disc['java']:
            # libbluray without Java stops at the first Java title
            _log('Java (BD-J) menus - only CoreELEC / LibreELEC run them')
            xbmcgui.Dialog().notification(TITLE, T(32270), xbmcgui.NOTIFICATION_WARNING, 5000)
            return
        path = disc['base'] + 'menu'
    xbmcgui.Window(_HOME).setProperty(_POS_PROP % _key(iso), '%.3f' % pos)
    _forget_disc_resume()
    _osd_keymap()
    _log('to disc menu (left the main movie at %.0fs): %s' % (pos, path))
    xbmcgui.Dialog().notification(TITLE, T(32107), xbmcgui.NOTIFICATION_INFO, 2500)
    _play(path, _listitem(path))
    _menu_watch(iso, playing, path, time.time())


def _to_normal(iso, playing='', title_len=0.0):
    player = xbmc.Player()
    win = xbmcgui.Window(_HOME)
    key = _POS_PROP % _key(iso)
    # Started the movie from the disc menu? Then keep its place; otherwise
    # go back to where the main movie was left for the menu.
    start = 0.0
    try:
        cur, total = player.getTime(), player.getTotalTime()
        if total >= _MAIN_MIN and cur > 5:
            start = cur
    except Exception:
        pass
    if not start:
        try:
            start = float(win.getProperty(key) or 0)
        except ValueError:
            start = 0.0
    win.clearProperty(key)
    if _kodi_reads(iso):
        base = _bluray_base(iso)
        _busy(True)
        try:
            path = _main_playlist(base)
        finally:
            _busy(False)
    else:
        disc = _served(iso, playing)
        # 4.12.93: the film the menu started may be another playlist than the
        # disc's longest one (John Wick 4: menu plays 00800, longest is 00003)
        name = _title_by_length(disc, title_len) if disc and title_len else ''
        if name:
            _log('title of %.0f min: %s' % (title_len / 60.0, name))
        name = name or (disc.get('main') if disc else '')
        path = (disc['base'] + 'BDMV/PLAYLIST/' + name) if name else ''
        if not path and iso.startswith('debrid:'):
            xbmcgui.Dialog().notification(TITLE, T(32109), xbmcgui.NOTIFICATION_WARNING, 4000)
            return
    if not path:
        # Not readable here: the plain ISO as the stream add-on played it
        # (Kodi's own Blu-ray playback mode decides; no resume point).
        _log('main movie playlist not found - plain ISO', xbmc.LOGWARNING)
        xbmcgui.Dialog().notification(TITLE, T(32109), xbmcgui.NOTIFICATION_WARNING, 4000)
        _play(iso, _listitem(iso, chosen=False))
        return
    _log('to normal player at %.0fs: %s' % (start, path))
    xbmcgui.Dialog().notification(TITLE, T(32108), xbmcgui.NOTIFICATION_INFO, 2500)
    _play(path, _listitem(path, start))


def run(go):
    if not xbmc.getCondVisibility('Player.HasVideo'):
        return
    path = _playing_path()
    iso = _iso_url(path) if path else ''
    if not iso:
        # 4.8.81: one .m2ts of a whole disc in a debrid torrent picked in Search All
        from resources.lib import disc_debrid
        try:
            raw = xbmc.Player().getPlayingFile() or ''
        except Exception:
            raw = ''
        pick = disc_debrid.current_pick()
        if go == 'menu' and pick and disc_debrid.is_disc_part(raw):
            path, iso = raw, disc_debrid.source_id(pick)
    if not iso:
        _log('not an ISO stream: %r' % path)
        xbmcgui.Dialog().notification(TITLE, T(32106), xbmcgui.NOTIFICATION_WARNING, 3000)
        return
    if go == 'normal':
        _to_normal(iso, path)
    else:
        _to_menu(iso, path)
