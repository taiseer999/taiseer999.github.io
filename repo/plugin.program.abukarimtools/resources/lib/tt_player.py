# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""tt_player.py - ABUKARIM TOOLS 5.2.34 (5.2.37: OK in place of the OSD, keymap guard)

"YouTube: TizenTube player" - TizenTube's player (reisxd/TizenTube, TizenTubeCobalt)
for plugin.video.youtube 8 videos in Kodi.

TizenTube Cobalt is an Android TV app (a Cobalt browser runtime) and cannot run
inside Kodi or on CoreELEC, so this is its player rebuilt on Kodi's VideoPlayer,
with nothing inside YouTube's own files changed:

  bar        a TizenTube-style player bar over a playing YouTube video (abk_ttplayer.xml):
             title, channel, the red progress bar with SponsorBlock's coloured
             segments on it, and round buttons - previous, play/pause, next,
             speed, chapters, subtitles, audio, quality, comments, related,
             rate, SponsorBlock, stats. Up on the buttons is the seek bar
             (Left / Right = 10 s). Opened by the button the page names
             (long-press OK by default); on anything that is not a YouTube
             video that button keeps its normal job. Hides itself after a
             few seconds without a key.
  SponsorBlock  TizenTube's: each category skipped automatically, offered
             with a Skip button (TizenTube's manual skips: intro and outro by
             default), or left alone; a notice for each skip; "Jump to
             highlight" near the start. YouTube's own SponsorBlock is turned
             off while this one is on (no double skips) and put back after.
  speed      TizenTube's video speed: chosen once, kept for every YouTube
             video (Kodi tempo 0.8-1.5; needs "Sync playback to display").

The engine runs in AB Tools' service (start()); the bar and the setting page
read the same settings file as "YouTube: TV look" (youtube_tv_look.json).
Never raises out of the service.
"""
import hashlib
import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON_ID = 'plugin.program.abukarimtools'
try:
    ADDON_PATH = xbmcvfs.translatePath(xbmcaddon.Addon(ADDON_ID).getAddonInfo('path'))
except Exception:
    ADDON_PATH = xbmcvfs.translatePath('special://home/addons/%s/' % ADDON_ID)
if ADDON_PATH not in sys.path:          # RunScript by path: make resources.lib importable
    sys.path.insert(0, ADDON_PATH)

YT = 'plugin.video.youtube'
YT_BASE = 'plugin://%s/' % YT
VIDEO_PROP = 'plugin.video.youtube.video_id'
LIVE_PROP = 'plugin.video.youtube.live'
LIKE_PROP = 'plugin.video.youtube.like_status'
SEG_PROP = 'abk.tt.segments'                 # Home: {"v": id, "segs": [[start, end, category], ...]}
OPEN_PROP = 'abk.tt.bar_open'
OPENING_PROP = 'abk.tt.bar_opening'         # engine: time it asked for the bar (OK in place of the OSD)
OSD_PASS_PROP = 'abk.tt.osd_pass'           # the bar's Player controls button: let the skin OSD through once
CONFIG = xbmcvfs.translatePath('special://profile/addon_data/%s/youtube_tv_look.json' % ADDON_ID)
API = 'https://sponsor.ajay.app/api/skipSegments/'
ICON = os.path.join(ADDON_PATH, 'icon.png')
TV_WINDOW = 'youtube-tv.xml'                 # YouTube 8's TV window: its previews are left alone

OFF, AUTO, ASK = 0, 1, 2
CATEGORIES = ('sponsor', 'selfpromo', 'interaction', 'intro', 'outro', 'preview', 'hook', 'filler',
              'music_offtopic', 'poi_highlight')
CAT_LABEL = {c: 32773 + i for i, c in enumerate(CATEGORIES)}
CAT_FALLBACK = {'sponsor': 'Sponsor', 'selfpromo': 'Self-promotion', 'interaction': 'Interaction reminder',
                'intro': 'Intro', 'outro': 'Outro', 'preview': 'Preview / recap', 'hook': 'Hook',
                'filler': 'Filler', 'music_offtopic': 'Non-music section', 'poi_highlight': 'Highlight'}
# SponsorBlock's own category colours (as TizenTube draws them on the seek bar)
CAT_COLOR = {'sponsor': 'FF00D400', 'selfpromo': 'FFFFFF00', 'interaction': 'FFCC00FF', 'intro': 'FF00FFFF',
             'outro': 'FF0202ED', 'preview': 'FF008FD6', 'hook': 'FF395699', 'filler': 'FF7300FF',
             'music_offtopic': 'FFFF9900', 'poi_highlight': 'FFFF1684'}
# TizenTube's defaults: these skipped, intro / outro offered with a button, filler and hook left alone
DEFAULT_CATS = {'sponsor': AUTO, 'selfpromo': AUTO, 'interaction': AUTO, 'intro': ASK, 'outro': ASK,
                'preview': AUTO, 'hook': OFF, 'filler': OFF, 'music_offtopic': AUTO, 'poi_highlight': ASK}
SPEEDS = (0.8, 0.9, 1.0, 1.1, 1.2, 1.25, 1.3, 1.4, 1.5)
HIDES = (4, 6, 8, 12)
# tt_button -> keymap entries and what the button does when no YouTube video plays
BUTTONS = {
    1: ((('keyboard', 'return', 'longpress'), ('keyboard', 'enter', 'longpress'),
         ('remote', 'select', 'longpress')), 'Action(OSD)'),
    2: ((('keyboard', 'down', ''), ('remote', 'down', '')), 'Action(ChapterOrBigStepBack)'),
    3: ((('remote', 'red', ''),), ''),
}
BUTTON_LABELS = ((0, 32760), (1, 32757), (2, 32758), (3, 32759))
KEYMAP_DIR = 'special://profile/keymaps/'
KEYMAP_PATH = KEYMAP_DIR + 'abk-tizentube-player.xml'
SCRIPT = 'special://home/addons/%s/resources/lib/tt_player.py' % ADDON_ID
# 5.2.37: keys taken over only while a YouTube video plays (written when it starts, removed when it
# ends). Named to load after every other keymap (Kodi reads them alphabetically; later wins).
YT_KEYMAP_PATH = KEYMAP_DIR + 'zzzzz-abk-tizentube-youtube.xml'
YT_KEYS = ((('keyboard', 'return'), ('keyboard', 'enter'), ('keyboard', 'up'), ('keyboard', 'down'),
            ('remote', 'select'), ('remote', 'enter'), ('remote', 'up'), ('remote', 'down')))

DEFAULTS = {'tt_on': True, 'tt_keys': True, 'tt_osd': True, 'tt_button': 1, 'tt_speed': 1.0, 'tt_sb': True, 'tt_sb_cats': dict(DEFAULT_CATS),
            'tt_toasts': True, 'tt_hide': 6, 'tt_yt_sb_saved': None}


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools TizenTube] %s' % msg, level)


def T(sid, fallback=''):
    try:
        from resources.lib.i18n import T as _t
        return _t(sid) or fallback
    except Exception:
        return fallback


def cat_name(cat):
    return T(CAT_LABEL.get(cat, 0), CAT_FALLBACK.get(cat, cat))


def _rpc(method, params=None):
    try:
        return json.loads(xbmc.executeJSONRPC(json.dumps(
            {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}))).get('result')
    except Exception:
        return None


def _is(cond):
    return bool(xbmc.getCondVisibility(cond))


def _home():
    return xbmcgui.Window(10000)


# ---- settings (shared file with "YouTube: TV look") --------------------------------------------------

def load():
    data = {}
    try:
        with open(CONFIG, encoding='utf-8') as handle:
            data = json.load(handle) or {}
    except Exception:
        pass
    cfg = {k: data.get(k, v) for k, v in DEFAULTS.items()}
    cats = dict(DEFAULT_CATS)
    if isinstance(cfg['tt_sb_cats'], dict):
        cats.update({k: int(v) for k, v in cfg['tt_sb_cats'].items() if k in cats})
    cfg['tt_sb_cats'] = cats
    return cfg


def save_keys(changes):
    """Write only the TizenTube keys, keeping whatever the TV look page wrote."""
    data = {}
    try:
        with open(CONFIG, encoding='utf-8') as handle:
            data = json.load(handle) or {}
    except Exception:
        pass
    data.update(changes)
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, 'w', encoding='utf-8') as handle:
        json.dump(data, handle, indent=1)


def sb_active(cfg):
    return bool(cfg['tt_on'] and cfg['tt_sb'])


def sync_youtube_sponsorblock(cfg=None):
    """Ours on: YouTube's own SponsorBlock off (no double skips), its old value kept.
    Ours off: YouTube's put back as it was."""
    cfg = cfg or load()
    try:
        yt = xbmcaddon.Addon(YT)
        current = yt.getSettingBool('sponsorblock')
    except Exception:
        return
    if sb_active(cfg):
        if current:
            if cfg['tt_yt_sb_saved'] is None:
                save_keys({'tt_yt_sb_saved': True})
            yt.setSettingBool('sponsorblock', False)
            _log("YouTube's own SponsorBlock turned off (AB Tools' TizenTube SponsorBlock is on)")
    elif cfg['tt_yt_sb_saved'] is not None:
        try:
            yt.setSettingBool('sponsorblock', bool(cfg['tt_yt_sb_saved']))
        finally:
            save_keys({'tt_yt_sb_saved': None})
        _log("YouTube's own SponsorBlock put back")


# ---- speed -------------------------------------------------------------------------------------------

def sync_to_display_on(ask=True):
    """Kodi tempo needs videoplayer.usedisplayasclock. Asks once to turn it on."""
    if (_rpc('Settings.GetSettingValue', {'setting': 'videoplayer.usedisplayasclock'}) or {}).get('value'):
        return True
    if not ask:
        return False
    if xbmcgui.Dialog().yesno('YouTube', T(32772, 'Speed needs Kodi\'s "Sync playback to display". Turn it on now?')):
        _rpc('Settings.SetSettingValue', {'setting': 'videoplayer.usedisplayasclock', 'value': True})
        return True
    return False


def set_tempo(speed):
    xbmc.executebuiltin('PlayerControl(tempo(%.2f))' % float(speed))


def speed_label(speed):
    return T(32762, 'Normal') if abs(speed - 1.0) < 0.01 else ('%gx' % speed)


def pick_speed(current):
    labels = [speed_label(s) for s in SPEEDS]
    pre = min(range(len(SPEEDS)), key=lambda i: abs(SPEEDS[i] - current))
    pick = xbmcgui.Dialog().select(T(32761, 'Playback speed'), labels, preselect=pre)
    return SPEEDS[pick] if pick >= 0 else None


# ---- SponsorBlock ------------------------------------------------------------------------------------

def fetch_segments(video_id, cats):
    """[(start, end, category, action)] for the categories not left alone; [] when none or on failure."""
    wanted = [c for c in CATEGORIES if cats.get(c, OFF) != OFF]
    if not wanted:
        return []
    prefix = hashlib.sha256(video_id.encode('utf-8')).hexdigest()[:4]    # the server never learns the video
    url = API + prefix + '?' + urllib.parse.urlencode({'categories': json.dumps(wanted),
                                                       'actionTypes': json.dumps(['skip', 'poi'])})
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'AB Tools (Kodi)'})
        with urllib.request.urlopen(req, timeout=6) as resp:
            videos = json.loads(resp.read().decode('utf-8'))
    except Exception as e:                      # 404 = no segments
        if '404' not in str(e):
            _log('SponsorBlock lookup failed for %s: %s' % (video_id, e), xbmc.LOGWARNING)
        return []
    out = []
    for video in videos or ():
        if video.get('videoID') != video_id:
            continue
        for seg in video.get('segments', ()):
            try:
                start, end = float(seg['segment'][0]), float(seg['segment'][1])
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            cat, action = seg.get('category', ''), seg.get('actionType', 'skip')
            if cat in wanted and (action == 'skip' or (action == 'poi' and cat == 'poi_highlight')):
                out.append((start, end, cat, action))
    out.sort()
    return out


class SkipPrompt(xbmcgui.WindowXMLDialog):
    """TizenTube's manual skip button, bottom right. OK = skip; Left / Right still seek; Back closes."""

    def __init__(self, *args, **kwargs):
        self.label = kwargs.get('label', '')
        self.chosen = False
        self.closed = False

    def onInit(self):  # noqa: N802
        self.setProperty('label', self.label)
        try:
            self.setFocusId(10)
        except Exception:
            pass

    def onClick(self, control_id):  # noqa: N802
        if control_id == 10:
            self.chosen = True
            self.shut()

    def onAction(self, action):  # noqa: N802
        aid = action.getId()
        if aid in (7, 100):                     # select / left click
            self.chosen = True
            self.shut()
        elif aid in (9, 10, 92):                # back
            self.shut()
        elif aid in (1, 2):                     # left / right: seek as full screen would
            self.shut()
            xbmc.executebuiltin('Action(%s)' % ('StepBack' if aid == 1 else 'StepForward'))
        elif aid in (3, 4):
            self.shut()

    def shut(self):
        if not self.closed:
            self.closed = True
            self.close()


class Engine(object):
    def __init__(self, monitor):
        self.monitor = monitor
        self.player = xbmc.Player()
        self.cfg = load()
        self.cfg_mtime = 0
        self.video = ''
        self.segs = []
        self.done = set()
        self.tempo_done = False
        self.prompt = None
        self.prompt_key = None
        self.prompt_until = 0.0
        self.prompt_from = 0.0
        self.prompt_yes = None
        self.guard_at = 0.0
        self.keys_on = None                     # None: remove a keymap left by a crash at the first tick

    # settings: read again when the file changed
    def refresh_cfg(self):
        try:
            mtime = os.path.getmtime(CONFIG)
        except OSError:
            mtime = 0
        if mtime != self.cfg_mtime:
            self.cfg_mtime = mtime
            old = sb_active(self.cfg), self.cfg.get('tt_sb_cats')
            self.cfg = load()
            if (sb_active(self.cfg), self.cfg['tt_sb_cats']) != old:
                sync_youtube_sponsorblock(self.cfg)
                if self.video:              # look up again with the new categories
                    self._lookup(self.video)

    def _lookup(self, video_id):
        def run():
            segs = fetch_segments(video_id, self.cfg['tt_sb_cats']) if sb_active(self.cfg) else []
            if video_id != self.video:
                return
            self.segs = segs
            _home().setProperty(SEG_PROP, json.dumps({'v': video_id, 'segs': [[s, e, c] for s, e, c, _a in segs]}))
            if sb_active(self.cfg):              # 5.2.35: logged for every video, none found too
                _log('%s: %d SponsorBlock segment(s)%s' % (
                    video_id, len(segs), (' - ' + ', '.join('%s %d-%ds' % (c, s, e) for s, e, c, _a in segs))
                    if segs else ''))
        threading.Thread(target=run, name='abk-tt-sponsorblock', daemon=True).start()

    def _reset(self):
        self._close_prompt()
        self.video, self.segs, self.done, self.tempo_done = '', [], set(), False
        _home().clearProperty(SEG_PROP)

    def _close_prompt(self):
        if self.prompt is not None:
            try:
                self.prompt.shut()
            except Exception:
                pass
        self.prompt, self.prompt_key = None, None

    def _toast(self, text):
        if self.cfg['tt_toasts']:
            xbmcgui.Dialog().notification('YouTube', text, ICON, 2500, False)

    def _skip_to(self, end, cat):
        try:
            total = self.player.getTotalTime()
        except RuntimeError:
            return
        target = min(end, total - 0.5) if total > 0 else end
        self.player.seekTime(target)
        self._toast('%s %s' % (T(32769, 'Skipped:'), cat_name(cat)))

    def _offer(self, key, label, until, on_yes, pos=0.0):
        self._close_prompt()
        try:
            prompt = SkipPrompt('abk_ttskip.xml', ADDON_PATH, 'Default', '1080i', label=label)
            prompt.show()
        except Exception as e:
            _log('skip button failed: %s' % e, xbmc.LOGWARNING)
            return
        self.prompt, self.prompt_key, self.prompt_until = prompt, key, until
        self.prompt_from, self.prompt_yes = pos, on_yes

    def _watch_prompt(self, now_pos):
        if self.prompt is None:
            return
        if self.prompt.chosen:
            on_yes = self.prompt_yes
            self._close_prompt()
            on_yes()
        elif self.prompt.closed or now_pos >= self.prompt_until or now_pos < self.prompt_from - 2:
            self._close_prompt()

    def tick(self):
        self.refresh_cfg()
        video = _home().getProperty(VIDEO_PROP)
        playing = bool(self.cfg['tt_on'] and video and _is('Player.HasVideo'))
        want_keys = playing and self.cfg['tt_keys'] and not _is('Window.IsActive(%s)' % TV_WINDOW)
        if want_keys != self.keys_on:
            self.keys_on = want_keys
            youtube_keys(want_keys)
        if not playing:
            if self.video:
                self._reset()
            return
        if video != self.video:
            self._reset()
            self.video = video
            _log('YouTube video %s playing (speed %s, SponsorBlock %s)' % (
                video, self.cfg['tt_speed'], 'on' if sb_active(self.cfg) else 'off'))
            if not _home().getProperty(LIVE_PROP):
                self._lookup(video)
        try:
            pos = self.player.getTime()
        except RuntimeError:
            return
        if _is('Window.IsActive(%s)' % TV_WINDOW):      # a preview in YouTube's TV window
            return
        self._osd_takeover()
        # TizenTube keeps the chosen speed for every video
        if not self.tempo_done and pos > 0.5:
            self.tempo_done = True
            speed = float(self.cfg['tt_speed'] or 1.0)
            if abs(speed - 1.0) > 0.01 and sync_to_display_on(ask=False):
                set_tempo(speed)
        self._watch_prompt(pos)
        if _is('Player.Paused') or _is('Player.Seeking'):
            return
        cats = self.cfg['tt_sb_cats']
        for start, end, cat, action in self.segs:
            key = (start, cat)
            if key in self.done:
                continue
            mode = cats.get(cat, OFF)
            if action == 'poi':                 # highlight: offered once while it is still ahead
                if mode != OFF and pos < start - 5 and pos < 120:
                    self.done.add(key)
                    self._offer(key, T(32771, 'Jump to highlight'), min(start, pos + 10),
                                lambda s=start: self.player.seekTime(s), pos)
                continue
            if start <= pos < end - 0.4:
                self.done.add(key)
                if mode == AUTO:
                    self._skip_to(end, cat)
                    return
                if mode == ASK:
                    self._offer(key, T(32770, 'Skip %s') % cat_name(cat), end,
                                lambda e=end, c=cat: self._skip_to(e, c), pos)
            elif pos >= end:
                self.done.add(key)              # passed by (seeked over / started after it)

    def _osd_takeover(self):
        """5.2.37: TizenTube's OK - the skin's OSD opened over a YouTube video becomes the bar.
        kodi.log 2026-12-18 21:04 (AM9): long-pressing OK on the Ugoos remote never reached the keymap."""
        home = _home()
        if not self.cfg['tt_osd'] or not _is('Window.IsActive(videoosd)'):
            if home.getProperty(OSD_PASS_PROP) and not _is('Window.IsActive(videoosd)') \
                    and time.time() - float(home.getProperty(OSD_PASS_PROP) or 0) > 2:
                home.clearProperty(OSD_PASS_PROP)        # the OSD it let through has closed
            return
        if home.getProperty(OSD_PASS_PROP) or home.getProperty(OPEN_PROP):
            return
        try:
            asked = float(home.getProperty(OPENING_PROP) or 0)
        except ValueError:
            asked = 0
        if time.time() - asked < 3:
            return
        home.setProperty(OPENING_PROP, str(time.time()))
        xbmc.executebuiltin('Dialog.Close(videoosd,true)')
        xbmc.executebuiltin('RunScript(%s,bar)' % SCRIPT)

    def _guard_keymaps(self):
        """5.2.37: put AB Tools' keymaps back when something removed them (kodi.log 2026-12-18 21:08:
        after Keymap Editor saved, Kodi loaded gen.xml only)."""
        if time.time() - self.guard_at < 20:
            return
        self.guard_at = time.time()
        sync_keymap(self.cfg)
        try:
            from resources.lib import invoker_rescue
            invoker_rescue.sync_keymap()
        except Exception:
            pass

    def loop(self):
        sync_youtube_sponsorblock(self.cfg)
        _log('engine started')
        while not self.monitor.abortRequested():
            try:
                self.tick()
                self._guard_keymaps()
            except Exception as e:
                _log('tick failed (ignored): %s' % e, xbmc.LOGWARNING)
            fast = self.video and self.cfg['tt_osd']     # catch the OSD before it is seen
            if self.monitor.waitForAbort(0.15 if fast else 0.4):
                break
        self._close_prompt()
        youtube_keys(False)


# ---- the player bar ----------------------------------------------------------------------------------

LIST, SEEK = 100, 300
BAR_X, BAR_W, BAR_Y = 96, 1728, 906


class Bar(xbmcgui.WindowXMLDialog):
    ITEMS = (('prev', 'prev', 32783), ('play', 'pause', 32784), ('stop', 'stop', 32801), ('next', 'next', 32785),
             ('speed', 'speed', 32786), ('chapters', 'chapters', 32787), ('captions', 'captions', 32788),
             ('audio', 'audio', 32789), ('quality', 'quality', 32790), ('comments', 'comments', 32791),
             ('related', 'related', 32792), ('like', 'like', 32793), ('sponsorblock', 'sponsorblock', 32794),
             ('info', 'info', 32795), ('osd', 'more', 32797))

    def __init__(self, *args, **kwargs):
        self.video = kwargs.get('video', '')
        self.cfg = load()
        self.last_key = time.time()
        self.alive = True
        self.markers = []

    # -- layout
    def onInit(self):  # noqa: N802
        _home().setProperty(OPEN_PROP, '1')
        _home().clearProperty(OPENING_PROP)
        speed = float(self.cfg['tt_speed'] or 1.0)
        self.setProperty('speed', '' if abs(speed - 1.0) < 0.01 else speed_label(speed))
        self._fill()
        self._draw_segments()
        try:
            self.setFocusId(LIST)
            self.getControl(LIST).selectItem(1)        # play / pause first, as TizenTube
        except Exception:
            pass
        threading.Thread(target=self._timer, name='abk-tt-bar', daemon=True).start()

    def _fill(self):
        ctl = self.getControl(LIST)
        pos = ctl.getSelectedPosition() if ctl.size() else 1
        ctl.reset()
        items = []
        like = _home().getProperty(LIKE_PROP)
        for key, icon, sid in self.ITEMS:
            if key == 'play':
                icon = 'play' if _is('Player.Paused') else 'pause'
            label = T(sid)
            li = xbmcgui.ListItem(label)
            li.setProperty('key', key)
            li.setProperty('icon', 'abk_tt_%s.png' % icon)
            if key == 'speed':
                li.setLabel2(speed_label(float(self.cfg['tt_speed'] or 1.0)))
                if abs(float(self.cfg['tt_speed'] or 1.0) - 1.0) > 0.01:
                    li.setProperty('active', 'FF3EA6FF')
            elif key == 'like' and like == 'LIKE':
                li.setProperty('active', 'FF3EA6FF')
            elif key == 'sponsorblock':
                li.setLabel2(T(32724, 'On') if sb_active(self.cfg) else T(32725, 'Off'))
                if sb_active(self.cfg):
                    li.setProperty('active', 'FF00D400')
            items.append(li)
        ctl.addItems(items)
        ctl.selectItem(max(0, min(pos, len(items) - 1)))

    def _draw_segments(self):
        for m in self.markers:
            try:
                self.removeControl(m)
            except Exception:
                pass
        self.markers = []
        try:
            data = json.loads(_home().getProperty(SEG_PROP) or '{}')
            total = xbmc.Player().getTotalTime()
        except Exception:
            return
        if data.get('v') != self.video or total <= 0:
            return
        for start, end, cat in data.get('segs', ()):
            x = BAR_X + int(BAR_W * max(0.0, start) / total)
            w = max(4, int(BAR_W * max(0.0, end - start) / total))
            if cat == 'poi_highlight':
                w = 8
            img = xbmcgui.ControlImage(x, BAR_Y, min(w, BAR_X + BAR_W - x), 8,
                                       os.path.join(ADDON_PATH, 'resources', 'skins', 'Default', 'media',
                                                    'white.png'), colorDiffuse=CAT_COLOR.get(cat, 'FFFFFFFF'))
            self.markers.append(img)
        if self.markers:
            self.addControls(self.markers)

    def _timer(self):
        monitor = xbmc.Monitor()
        tick = 0
        while self.alive and not monitor.abortRequested():
            if monitor.waitForAbort(0.5):
                break
            tick += 1
            if not _is('Player.HasVideo') or _home().getProperty(VIDEO_PROP) != self.video:
                self.shut()
                break
            if time.time() - self.last_key > float(self.cfg['tt_hide'] or 6) and not _is('Player.Paused'):
                self.shut()
                break
            if tick % 4 == 0 and not self.markers:
                self._draw_segments()             # segments that came in after the bar opened

    # -- input
    def onAction(self, action):  # noqa: N802
        self.last_key = time.time()
        aid = action.getId()
        if aid in (9, 10, 92):                   # back
            self.shut()
            return
        if self.getFocusId() == SEEK and aid in (1, 2):
            player = xbmc.Player()
            try:
                player.seekTime(max(0.0, player.getTime() + (10 if aid == 2 else -10)))
            except RuntimeError:
                pass
            return
        if aid in (12, 79):                      # pause / play keys on the remote
            xbmc.executebuiltin('PlayerControl(Play)')
            xbmc.sleep(250)
            self._fill()

    def onClick(self, control_id):  # noqa: N802
        self.last_key = time.time()
        if control_id == SEEK:
            xbmc.executebuiltin('PlayerControl(Play)')
            return
        if control_id != LIST:
            return
        key = self.getControl(LIST).getSelectedItem().getProperty('key')
        player = xbmc.Player()
        url = lambda route, **p: YT_BASE + route + '/' + ('?' + urllib.parse.urlencode(p) if p else '')  # noqa: E731
        if key == 'play':
            xbmc.executebuiltin('PlayerControl(Play)')
            xbmc.sleep(250)
            self._fill()
        elif key == 'stop':                      # 5.2.38
            self.shut()
            xbmc.executebuiltin('PlayerControl(Stop)')
        elif key == 'prev':
            try:
                if player.getTime() > 5 or not _is('Playlist.HasPrevious'):
                    player.seekTime(0)
                else:
                    xbmc.executebuiltin('PlayerControl(Previous)')
            except RuntimeError:
                pass
        elif key == 'next':
            self.shut()
            if _is('Playlist.HasNext'):
                xbmc.executebuiltin('PlayerControl(Next)')
            else:
                xbmc.executebuiltin('RunPlugin(%s)' % url('overlay/related'))
        elif key == 'speed':
            current = float(self.cfg['tt_speed'] or 1.0)
            speed = pick_speed(current)
            if speed is not None and (abs(speed - 1.0) < 0.01 or sync_to_display_on(ask=True)):
                set_tempo(speed)
                self.cfg['tt_speed'] = speed
                save_keys({'tt_speed': speed})
                self.setProperty('speed', '' if abs(speed - 1.0) < 0.01 else speed_label(speed))
                self._fill()
        elif key == 'chapters':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % url('chapters', v=self.video))
        elif key == 'captions':
            self.shut()
            xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
        elif key == 'audio':
            self.shut()
            xbmc.executebuiltin('ActivateWindow(osdaudiosettings)')
        elif key == 'quality':
            self.shut()
            try:
                at = int(player.getTime())
            except RuntimeError:
                at = 0
            xbmc.executebuiltin('PlayMedia(%s)' % url('play', v=self.video, choose=1, t=at))
        elif key == 'comments':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % url('overlay/comments'))
        elif key == 'related':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % url('overlay/related'))
        elif key == 'like':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % url('rate', v=self.video))
        elif key == 'sponsorblock':
            on = not self.cfg['tt_sb']
            self.cfg['tt_sb'] = on
            save_keys({'tt_sb': on})
            sync_youtube_sponsorblock(load())
            self._fill()
            self._draw_segments()
        elif key == 'info':
            self.shut()
            xbmc.executebuiltin('Action(PlayerProcessInfo)')
        elif key == 'osd':                       # the skin's own player controls, once
            _home().setProperty(OSD_PASS_PROP, str(time.time()))
            self.shut()
            xbmc.executebuiltin('ActivateWindow(videoosd)')

    def shut(self):
        if self.alive:
            self.alive = False
            _home().clearProperty(OPEN_PROP)
            self.close()


def open_bar(fallback=''):
    """The keymap's button: the bar over a YouTube video, the button's normal job otherwise."""
    video = _home().getProperty(VIDEO_PROP)
    cfg = load()
    _log('bar button: video=%r has_video=%s' % (video, _is('Player.HasVideo')))
    if not cfg['tt_on'] or not video or not _is('Player.HasVideo') or _home().getProperty(OPEN_PROP):
        _home().clearProperty(OPENING_PROP)
        if fallback:
            xbmc.executebuiltin(fallback)
        return
    bar = Bar('abk_ttplayer.xml', ADDON_PATH, 'Default', '1080i', video=video)
    bar.doModal()
    del bar


# ---- keymap + service --------------------------------------------------------------------------------

def keymap_xml(button):
    spec = BUTTONS.get(button)
    if not spec:
        return None
    keys, fallback = spec
    devices = {}
    for device, key, mod in keys:
        action = 'RunScript(%s,bar%s)' % (SCRIPT, (',' + fallback) if fallback else '')
        devices.setdefault(device, []).append(
            '            <%s%s>%s</%s>\n' % (key, (' mod="%s"' % mod) if mod else '', action, key))
    body = ''.join('        <%s>\n%s        </%s>\n' % (d, ''.join(k), d) for d, k in devices.items())
    return ('<keymap>\n'
            '    <!-- AB Tools - YouTube: TizenTube player. Opens the player bar over a YouTube video;\n'
            '         on anything else the button does its normal job. -->\n'
            '    <FullscreenVideo>\n%s    </FullscreenVideo>\n'
            '</keymap>\n') % body


def youtube_keymap_xml():
    action = 'RunScript(%s,bar,Action(OSD))' % SCRIPT      # not a YouTube video after all: Kodi's own OSD
    devices = {}
    for device, key in YT_KEYS:
        devices.setdefault(device, []).append('            <%s>%s</%s>\n' % (key, action, key))
    body = ''.join('        <%s>\n%s        </%s>\n' % (d, ''.join(k), d) for d, k in devices.items())
    return ('<keymap>\n'
            '    <!-- AB Tools - YouTube: TizenTube player. Only while a YouTube video plays: OK, Up and\n'
            '         Down open the player bar (Left / Right still seek). Removed when it ends. -->\n'
            '    <FullscreenVideo>\n%s    </FullscreenVideo>\n'
            '</keymap>\n') % body


def youtube_keys(on):
    """Write (on) or remove (off) the while-YouTube-plays keymap; Kodi reads its keymaps again on a change."""
    try:
        exists = xbmcvfs.exists(YT_KEYMAP_PATH)
        if on and not exists:
            xbmcvfs.mkdirs(KEYMAP_DIR)
            fh = xbmcvfs.File(YT_KEYMAP_PATH, 'w')
            try:
                fh.write(youtube_keymap_xml())
            finally:
                fh.close()
        elif not on and exists:
            xbmcvfs.delete(YT_KEYMAP_PATH)
        else:
            return
        xbmc.executebuiltin('Action(reloadkeymaps)')
        _log('YouTube keys %s' % ('taken over (OK / Up / Down = bar)' if on else 'given back'))
    except Exception as e:
        _log('YouTube keys failed (ignored): %s' % e, xbmc.LOGWARNING)


def sync_keymap(cfg=None):
    cfg = cfg or load()
    wanted = keymap_xml(int(cfg['tt_button'])) if cfg['tt_on'] else None
    current = None
    if xbmcvfs.exists(KEYMAP_PATH):
        fh = xbmcvfs.File(KEYMAP_PATH)
        try:
            current = fh.read()
        finally:
            fh.close()
    if wanted == current:
        return
    if wanted:
        xbmcvfs.mkdirs(KEYMAP_DIR)
        fh = xbmcvfs.File(KEYMAP_PATH, 'w')
        try:
            fh.write(wanted)
        finally:
            fh.close()
    else:
        xbmcvfs.delete(KEYMAP_PATH)
    xbmc.executebuiltin('Action(reloadkeymaps)')
    _log('keymap %s' % ('written' if wanted else 'removed'))


def start(monitor=None):
    """service.py: once per service start."""
    try:
        sync_keymap()
    except Exception as e:
        _log('keymap failed (ignored): %s' % e, xbmc.LOGWARNING)
    engine = Engine(monitor or xbmc.Monitor())
    threading.Thread(target=engine.loop, name='abk-tizentube', daemon=True).start()


# ---- the setting page (YouTube: TV look > TizenTube player) ------------------------------------------

def settings_page():
    cfg = load()
    while True:
        on = lambda flag: T(32724, 'On') if flag else T(32725, 'Off')  # noqa: E731
        rows = [('tt_on', '%s: %s' % (T(32755, 'TizenTube player'), on(cfg['tt_on'])))]
        if cfg['tt_on']:
            rows += [
                ('tt_keys', '%s: %s' % (T(32800, 'Take over OK / Up / Down while YouTube plays'), on(cfg['tt_keys']))),
                ('tt_osd', '%s: %s' % (T(32798, 'OK opens the bar (in place of the OSD)'), on(cfg['tt_osd']))),
                ('tt_button', '%s: %s' % (T(32799), T(dict(BUTTON_LABELS).get(int(cfg['tt_button']), 32760)))),
                ('tt_speed', '%s: %s' % (T(32761), speed_label(float(cfg['tt_speed'] or 1.0)))),
                ('tt_sb', '%s: %s' % (T(32763), on(cfg['tt_sb']))),
            ]
            if cfg['tt_sb']:
                rows += [('tt_sb_cats', T(32764)), ('tt_toasts', '%s: %s' % (T(32767), on(cfg['tt_toasts'])))]
            rows.append(('tt_hide', '%s: %d %s' % (T(32768), int(cfg['tt_hide']), T(32726, 's'))))
        pick = xbmcgui.Dialog().select(T(32755, 'TizenTube player'), [r[1] for r in rows])
        if pick < 0:
            break
        key = rows[pick][0]
        if key in ('tt_on', 'tt_keys', 'tt_osd', 'tt_sb', 'tt_toasts'):
            cfg[key] = not cfg[key]
        elif key == 'tt_button':
            values = [v for v, _l in BUTTON_LABELS]
            labels = [T(l) for _v, l in BUTTON_LABELS]
            p = xbmcgui.Dialog().select(T(32756), labels, preselect=values.index(int(cfg['tt_button']))
                                        if int(cfg['tt_button']) in values else 0)
            if p < 0:
                continue
            cfg[key] = values[p]
        elif key == 'tt_speed':
            speed = pick_speed(float(cfg['tt_speed'] or 1.0))
            if speed is None or (abs(speed - 1.0) > 0.01 and not sync_to_display_on(ask=True)):
                continue
            cfg[key] = speed
        elif key == 'tt_hide':
            p = xbmcgui.Dialog().select(T(32768), ['%d %s' % (h, T(32726, 's')) for h in HIDES],
                                        preselect=HIDES.index(int(cfg['tt_hide'])) if int(cfg['tt_hide']) in HIDES
                                        else 1)
            if p < 0:
                continue
            cfg[key] = HIDES[p]
        elif key == 'tt_sb_cats':
            _categories_page(cfg)
        save_keys({k: cfg[k] for k in DEFAULTS if k != 'tt_yt_sb_saved'})
        sync_keymap(cfg)
        sync_youtube_sponsorblock(load())


def _categories_page(cfg):
    modes = {OFF: T(32725, 'Off'), AUTO: T(32765, 'Skip automatically'), ASK: T(32766, 'Ask (Skip button)')}
    order = (AUTO, ASK, OFF)
    while True:
        cats = cfg['tt_sb_cats']
        rows = ['%s: %s' % (cat_name(c), modes[cats.get(c, OFF)]) for c in CATEGORIES]
        p = xbmcgui.Dialog().select(T(32764), rows)
        if p < 0:
            return
        cat = CATEGORIES[p]
        current = cats.get(cat, OFF)
        choices = (ASK, OFF) if cat == 'poi_highlight' else order     # a highlight is jumped to, not skipped
        labels = [T(32771, 'Jump to highlight') if (cat == 'poi_highlight' and m == ASK) else modes[m]
                  for m in choices]
        q = xbmcgui.Dialog().select(cat_name(cat), labels,
                                    preselect=choices.index(current) if current in choices else 0)
        if q >= 0:
            cats[cat] = choices[q]


if __name__ == '__main__':
    args = sys.argv[1:]
    if args and args[0] == 'bar':
        open_bar(','.join(args[1:]))
    elif args and args[0] == 'settings':
        settings_page()
