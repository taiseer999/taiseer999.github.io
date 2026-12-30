# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""tt_player.py - ABUKARIM TOOLS 5.2.34 (5.2.37: OK in place of the OSD, keymap guard;
5.2.41: the bar in the look and with the buttons of YouTube's TV app)

"YouTube: TizenTube player" - TizenTube's player (reisxd/TizenTube, TizenTubeCobalt)
for plugin.video.youtube 8 videos in Kodi.

TizenTube Cobalt is an Android TV app (a Cobalt browser runtime) and cannot run
inside Kodi or on CoreELEC, so this is its player rebuilt on Kodi's VideoPlayer,
with nothing inside YouTube's own files changed:

  bar        a player bar over a playing YouTube video (abk_ttplayer.xml), as YouTube's
             TV app draws it (5.2.41): title and channel  •  views  •  age at the
             top, a white seek bar cut at the chapters with SponsorBlock's
             coloured segments on it, and YouTube's buttons - channel avatar,
             Description, Subscribe | previous, play/pause, next | like,
             dislike, comments, Ask (key moments), save, Super Thanks | CC,
             settings (quality, speed, audio, subtitles, SponsorBlock, related,
             stats, player controls, stop). Mirrored for an Arabic Kodi. Up on the buttons is the seek bar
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
import re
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
# 5.2.83: a name of its own, loaded after the old one. kodi.log 2026-12-27 07:49-07:54 (AM9): AB Tools updated
# without a restart, so the engine of 5.2.81 was still alive and wrote its keymap (no Back) into the same file
# within the same millisecond; whichever came last decided what Back did.
YT_KEYMAP_PATH = KEYMAP_DIR + 'zzzzzz-abk-youtube-keys.xml'
YT_KEYMAP_OLD = KEYMAP_DIR + 'zzzzz-abk-tizentube-youtube.xml'
YT_KEYS = ((('keyboard', 'return'), ('keyboard', 'enter'), ('keyboard', 'up'), ('keyboard', 'down'),
            ('remote', 'select'), ('remote', 'enter'), ('remote', 'up'), ('remote', 'down')))
# 5.2.82: Back over a playing YouTube video closes it, as in YouTube's TV app (Kodi's own Back leaves the video
# playing behind the menus). Plain keymap actions, so there is no script to wait for.
BACK_KEYS = (('keyboard', 'backspace'), ('keyboard', 'browser_back'), ('keyboard', 'escape'), ('keyboard', 'exit'),
             ('remote', 'back'))
BACK_OFF, BACK_ONCE, BACK_TWICE = 0, 1, 2
BACK_LABELS = ((BACK_ONCE, 32880), (BACK_TWICE, 32881), (BACK_OFF, 32882))
BACK_PROP = 'abk.tt.back'                    # Home: set by the keymap at each Back (two presses to close)
BACK_WINDOW = 3.0                            # seconds the second Back has

DEFAULTS = {'tt_on': True, 'tt_keys': True, 'tt_osd': True, 'tt_back': BACK_ONCE, 'tt_button': 1, 'tt_speed': 1.0, 'tt_sb': True, 'tt_sb_cats': dict(DEFAULT_CATS),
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
    if cfg['tt_back'] not in (BACK_OFF, BACK_ONCE, BACK_TWICE):
        cfg['tt_back'] = BACK_ONCE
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


def _lucent_player():
    """AF3's Lucent Player is on (its Back also closes the seek bar, see lucent_back.py)."""
    try:
        from resources.lib import lucent_back
        return bool(lucent_back.lucent_player_on())
    except Exception:
        return False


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
        self.back_at = 0.0                      # when Back was pressed once (two presses to close)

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
        self.back_at = 0.0
        _home().clearProperty(SEG_PROP)
        _home().clearProperty(BACK_PROP)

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
        want_keys = (False, BACK_OFF, False)    # (OK / Up / Down open the bar, what Back does, asked here first)
        if playing and not _is('Window.IsActive(%s)' % TV_WINDOW):
            want_keys = (bool(self.cfg['tt_keys']), self.cfg['tt_back'], _lucent_player())
        if want_keys != self.keys_on:
            self.keys_on = want_keys
            youtube_keys(*want_keys)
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
        self._watch_back()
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

    def _watch_back(self):
        """5.2.82: the Back presses the keymap leaves to the engine. "Two presses" - the first says so, the second
        within BACK_WINDOW closes the video. With AF3's Lucent Player, Back first ends fast-forward, rewind and
        the seek bar (lucent_back.py's rule, whose keymap this one covers)."""
        home = _home()
        if not home.getProperty(BACK_PROP):
            return
        home.clearProperty(BACK_PROP)
        mode = self.cfg['tt_back']
        if mode == BACK_OFF:
            return
        if _lucent_player():
            if _is('Player.Forwarding') or _is('Player.Rewinding'):
                xbmc.executebuiltin('PlayerControl(Play)')
                return
            if _is('Player.Seeking') or _is('Player.HasPerformedSeek(3)'):
                xbmc.executebuiltin('Dialog.Close(seekbar)')
                return
        now = time.time()
        if mode == BACK_ONCE or now - self.back_at <= BACK_WINDOW:
            self.back_at = 0.0
            _log('Back: video closed')
            xbmc.executebuiltin('PlayerControl(Stop)')
        else:
            self.back_at = now
            xbmcgui.Dialog().notification('YouTube', T(32883, 'Press Back again to close the video'), ICON,
                                          int(BACK_WINDOW * 1000), False)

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
        if self.keys_on is not None:
            youtube_keys(*self.keys_on)          # does nothing while the file is as it should be
        try:
            from resources.lib import invoker_rescue
            invoker_rescue.sync_keymap()
        except Exception:
            pass

    def loop(self):
        from resources.lib import svc_state
        sync_youtube_sponsorblock(self.cfg)
        _remove_old_keymap()
        _log('engine started')
        while not self.monitor.abortRequested():
            if not svc_state.still_mine():       # 5.2.83: AB Tools was updated - the new version's engine has it
                _log('a newer AB Tools service is live - this engine stops')
                self._close_prompt()
                return                           # the keymap is the new engine's now
            try:
                self.tick()
                self._guard_keymaps()
            except Exception as e:
                _log('tick failed (ignored): %s' % e, xbmc.LOGWARNING)
            # catch the OSD before it is seen, and answer Back at once
            fast = self.video and (self.cfg['tt_osd'] or self.cfg['tt_back'] != BACK_OFF)
            if self.monitor.waitForAbort(0.15 if fast else 0.4):
                break
        self._close_prompt()
        youtube_keys(False, BACK_OFF)


# ---- the player bar ----------------------------------------------------------------------------------
# 5.2.41: the buttons and look of YouTube's TV app (December 2026) - see abk_ttplayer.xml.

SEEK = 300
# 5.2.97: the bar takes about a second to come up, and a second OK pressed meanwhile lands on play / pause,
# which has the focus - the video paused "by itself" (kodi.log 2026-12-30 15:16:44)
OPEN_GUARD = 1.5
L_CHANNEL, L_TEXT, L_TRANSPORT, L_ACTIONS, L_TOOLS = 101, 105, 102, 103, 104
CAPSULES = {L_ACTIONS: 203, L_TOOLS: 204}
LISTS = (L_CHANNEL, L_TEXT, L_TRANSPORT, L_ACTIONS, L_TOOLS)       # left to right
# the centre list (abk_ttplayer.xml 102, items 112 wide): [prev, play, next] from x 792, play / pause on the
# middle of the screen (5.2.67: Stop moved to the gear's menu - Right, Right, OK from play stopped the video)
TRANSPORT_X = {False: 792, True: 792}
BAR_X, BAR_W, BAR_Y, BAR_H = 96, 1728, 878, 6
CHAPTER_GAP = 4
RTL_LANGS = ('ar', 'he', 'fa', 'ur')
YT_DATA = 'special://profile/addon_data/%s/' % YT
YT_PORT_PROP = 'youtube.port'               # plugin.video.youtube's local service (serves channel avatars)
MEDIA = os.path.join(ADDON_PATH, 'resources', 'skins', 'Default', 'media')
STAMP = re.compile(r'^\s*[\[(]?((?:\d{1,2}:)?\d{1,2}:\d{2})[\])]?\s*[-–—:|.]*\s*(.+?)\s*$')

# (key, icon, label id) per list, left to right
GROUPS = {
    L_CHANNEL: (('channel', '', 32850),),
    L_TEXT: (('description', '', 32849), ('subscribe', '', 32847)),
    L_TRANSPORT: (('prev', 'yt_prev', 32783), ('play', 'yt_pause', 32784), ('next', 'yt_next', 32785)),
    L_ACTIONS: (('like', 'yt_like', 32846), ('dislike', 'yt_dislike', 32845), ('comments', 'yt_comments', 32791),
                ('ask', 'yt_ask', 32844), ('save', 'yt_save', 32843), ('thanks', 'yt_thanks', 32842)),
    L_TOOLS: (('captions', 'yt_cc', 32788), ('settings', 'yt_settings', 32841)),
}


def is_rtl():
    try:
        return xbmc.getLanguage(xbmc.ISO_639_1) in RTL_LANGS
    except Exception:
        return False


def count_label(n):
    """12345 -> '12K' / '12 ألف' (YouTube's short counts)."""
    if n >= 1000000:
        value, sid, fb = n / 1000000.0, 32853, '%sM'
    elif n >= 1000:
        value, sid, fb = n / 1000.0, 32852, '%sK'
    else:
        return str(n)
    text = ('%.1f' % value).rstrip('0').rstrip('.') if value < 10 else str(int(value))
    return T(sid, fb) % text


def video_facts(video_id):
    """What plugin.video.youtube kept about the playing video when it started it: {'c': channel id,
    't': age text, 's': subscribers, 'd': description}. {} when not known."""
    try:
        with open(xbmcvfs.translatePath(YT_DATA + 'descriptions.json'), encoding='utf-8') as handle:
            return (json.load(handle).get('videos') or {}).get(video_id) or {}
    except Exception:
        return {}


def chapters_from(description, total):
    """YouTube's chapters are the description's timestamps: [(start s, title)], or [] when it has fewer
    than three or they don't start at 0:00 (YouTube's own rule)."""
    out = []
    for line in (description or '').splitlines():
        match = STAMP.match(line)
        if not match:
            continue
        secs = 0
        for part in match.group(1).split(':'):
            secs = secs * 60 + int(part)
        if (not out or secs > out[-1][0]) and (total <= 0 or secs < total):
            out.append((secs, match.group(2)))
    if len(out) < 3 or out[0][0] != 0:
        return []
    return out


def _subtitle_state():
    """Kodi's subtitle state for the playing video: subtitleenabled, currentsubtitle, subtitles."""
    return _rpc('Player.GetProperties', {'playerid': 1,
                                         'properties': ['subtitleenabled', 'currentsubtitle', 'subtitles']}) or {}


def _pick_subtitle(tracks):
    """The track CC turns on when none is chosen: Arabic, else Kodi's language, else the first."""
    try:
        gui = (xbmc.getLanguage(xbmc.ISO_639_2) or '').lower()
    except Exception:
        gui = ''
    for wanted in ('ara', 'ar', gui):
        for t in tracks:
            lang = str(t.get('language') or '').lower()
            if wanted and (lang == wanted or lang.startswith(wanted + '-')):
                return t.get('index', 0)
    return tracks[0].get('index', 0)


class Bar(xbmcgui.WindowXMLDialog):

    def __init__(self, *args, **kwargs):
        self.video = kwargs.get('video', '')
        self.cfg = load()
        self.last_key = time.time()
        self.alive = True
        self.ready_at = None                     # when the bar could first take a press (OPEN_GUARD)
        self.rtl = is_rtl()
        self.facts = {}
        self.chapters = []
        self.total = 0.0
        self.markers = []                        # SponsorBlock segments
        self.segments = []                       # [(x, w, background, played)] per chapter
        self.knob = None
        self.like = None
        self.subscribed = False
        self.lock = threading.Lock()

    # -- layout
    def onInit(self):  # noqa: N802
        _home().setProperty(OPEN_PROP, '1')
        _home().clearProperty(OPENING_PROP)
        self.setProperty('rtl', '1' if self.rtl else '')
        speed = float(self.cfg['tt_speed'] or 1.0)
        self.setProperty('speed', '' if abs(speed - 1.0) < 0.01 else speed_label(speed))
        try:
            self.total = xbmc.Player().getTotalTime()
        except RuntimeError:
            self.total = 0.0
        self.facts = video_facts(self.video)
        self.chapters = chapters_from(self.facts.get('d') or xbmc.getInfoLabel('VideoPlayer.Plot'), self.total)
        self.setProperty('meta', self._meta())
        try:
            ctl = self.getControl(L_TRANSPORT)
            ctl.setPosition(TRANSPORT_X[self.rtl], ctl.getY())
        except Exception:
            pass
        if self.rtl:
            self._mirror()
        self._fill()
        self._draw_bar()
        self._draw_segments()
        self._tick_bar()
        try:
            self.setFocusId(L_TRANSPORT)
            self.getControl(L_TRANSPORT).selectItem(self._play_index())   # play / pause first, as YouTube
        except Exception:
            pass
        self.ready_at = time.monotonic()
        threading.Thread(target=self._timer, name='abk-tt-bar', daemon=True).start()

    def _meta(self):
        """channel  •  12K views  •  5 hours ago, as YouTube writes it under the title."""
        parts = [xbmc.getInfoLabel('VideoPlayer.Studio') or xbmc.getInfoLabel('VideoPlayer.Artist')]
        digits = ''.join(ch for ch in xbmc.getInfoLabel('VideoPlayer.Votes') if ch.isdigit())
        if digits and int(digits):
            parts.append(T(32851, '%s views') % count_label(int(digits)))
        parts.append(self.facts.get('t') or '')
        parts = [p for p in parts if p]
        if self.rtl:        # right-to-left marks: Kodi's bidi otherwise moves "131" out of "131 ألف مشاهدة"
            return '\u200f' + '\u200f  •  \u200f'.join(parts) + '\u200f'
        return '  •  '.join(parts)

    def _play_index(self):
        return 1

    def _mirror(self):
        """Right-to-left: the row mirrored (YouTube's Arabic player), each list's items reversed in _fill."""
        for cid in [c for c in LISTS if c != L_TRANSPORT] + list(CAPSULES.values()):
            try:
                ctl = self.getControl(cid)
                ctl.setPosition(1920 - ctl.getX() - ctl.getWidth(), ctl.getY())
            except Exception:
                pass
        order = tuple(reversed(LISTS))           # left to right on screen now
        try:
            for i, cid in enumerate(order):
                ctl = self.getControl(cid)
                ctl.controlLeft(self.getControl(order[i - 1] if i else cid))
                ctl.controlRight(self.getControl(order[i + 1] if i + 1 < len(order) else cid))
        except Exception as e:
            _log('mirror navigation failed: %s' % e, xbmc.LOGWARNING)

    def _items(self, cid):
        items = []
        like = _home().getProperty(LIKE_PROP)
        channel = xbmc.getInfoLabel('VideoPlayer.Studio') or xbmc.getInfoLabel('VideoPlayer.Artist')
        for key, icon, sid in GROUPS[cid]:
            li = xbmcgui.ListItem(T(sid))
            li.setProperty('key', key)
            kind = 'icon'
            if key == 'play':
                kind, icon = 'big', ('yt_play' if _is('Player.Paused') else 'yt_pause')
            elif key == 'channel':
                kind = 'avatar'
                li.setLabel(channel or T(sid))
                li.setLabel2((channel or '?')[:1].upper())
                port, cid_ = _home().getProperty(YT_PORT_PROP), self.facts.get('c', '')
                if port and cid_.startswith('UC'):
                    li.setProperty('avatar', 'http://127.0.0.1:%s/avatar/%s' % (port, cid_))
            elif key in ('description', 'subscribe'):
                kind = 'text'
                if key == 'subscribe' and self.subscribed:
                    li.setLabel(T(32848, 'Subscribed'))
            elif key == 'like' and like == 'LIKE':
                icon = 'yt_like_on'
            elif key == 'dislike' and like == 'DISLIKE':
                icon = 'yt_dislike_on'
            elif key == 'captions' and _is('VideoPlayer.SubtitlesEnabled'):
                li.setProperty('active', '1')
            li.setProperty('kind', kind)
            if icon:
                li.setProperty('icon', 'abk_tt_%s.png' % icon)
            items.append(li)
        if cid == L_TRANSPORT:
            # YouTube's Arabic player mirrors the row but keeps previous / play / next as they are
            return items
        return items[::-1] if self.rtl else items

    def _fill(self, only=None):
        self.like = _home().getProperty(LIKE_PROP)
        for cid in ([only] if only else LISTS):
            try:
                ctl = self.getControl(cid)
            except Exception:
                continue
            pos = ctl.getSelectedPosition() if ctl.size() else -1
            ctl.reset()
            items = self._items(cid)
            ctl.addItems(items)
            if pos < 0:                           # first fill: the item nearest the middle of the screen
                inner = 0 if cid in (L_ACTIONS, L_TOOLS) else len(items) - 1
                pos = (len(items) - 1 - inner) if self.rtl else inner
                if cid == L_TRANSPORT:
                    pos = self._play_index()
            ctl.selectItem(max(0, min(pos, len(items) - 1)))

    # -- the seek bar: one piece per chapter (YouTube's gaps), played part white, the rest dimmed
    def _draw_bar(self):
        white = os.path.join(MEDIA, 'white.png')
        cuts = [s for s, _t in self.chapters[1:]] if self.total > 0 else []
        edges = [0] + [int(BAR_W * s / self.total) for s in cuts] + [BAR_W]
        new = []
        for i in range(len(edges) - 1):
            x0 = edges[i] + (CHAPTER_GAP // 2 if i else 0)
            x1 = edges[i + 1] - (CHAPTER_GAP // 2 if i + 1 < len(edges) - 1 else 0)
            if x1 - x0 < 2:
                continue
            bg = xbmcgui.ControlImage(BAR_X + x0, BAR_Y, x1 - x0, BAR_H, white, colorDiffuse='59FFFFFF')
            fg = xbmcgui.ControlImage(BAR_X + x0, BAR_Y, 1, BAR_H, white, colorDiffuse='FFFFFFFF')
            self.segments.append((x0, x1 - x0, bg, fg))
            new += [bg, fg]
        self.knob = xbmcgui.ControlImage(BAR_X - 13, BAR_Y + BAR_H // 2 - 13, 26, 26,
                                         os.path.join(MEDIA, 'abk_tt_dot.png'))
        new.append(self.knob)
        self.addControls(new)
        self.knob.setVisible(False)

    def _tick_bar(self):
        """Move the played part and the knob; name the chapter playing."""
        player = xbmc.Player()
        try:
            pos = player.getTime()
            self.total = player.getTotalTime() or self.total
        except RuntimeError:
            return
        if self.total <= 0:
            return
        px = int(BAR_W * min(1.0, max(0.0, pos / self.total)))
        with self.lock:
            for x, w, _bg, fg in self.segments:
                done = max(0, min(w, px - x))
                fg.setVisible(done > 0)
                if done > 0:
                    fg.setWidth(done)
            if self.knob is not None:
                self.knob.setPosition(BAR_X + px - 13, BAR_Y + BAR_H // 2 - 13)
                self.knob.setVisible(self.getFocusId() == SEEK)
        name = ''
        for start, title in self.chapters:
            if start <= pos:
                name = title
        if name != self.getProperty('chapter'):
            self.setProperty('chapter', name)

    def _draw_segments(self):
        """SponsorBlock's coloured segments, over the seek bar."""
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
                w = 6
            img = xbmcgui.ControlImage(x, BAR_Y, min(w, BAR_X + BAR_W - x), BAR_H, os.path.join(MEDIA, 'white.png'),
                                       colorDiffuse=CAT_COLOR.get(cat, 'FFFFFFFF'))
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
            try:
                self._tick_bar()
                if _home().getProperty(LIKE_PROP) != self.like:     # a like / dislike went through
                    self._fill(L_ACTIONS)
                if tick % 4 == 0 and not self.markers:
                    self._draw_segments()         # segments that came in after the bar opened
            except Exception as e:
                _log('bar tick failed (ignored): %s' % e, xbmc.LOGDEBUG)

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
            xbmc.sleep(120)
            self._tick_bar()
            return
        if aid in (3, 4):                        # up / down: the knob shows only on the seek bar
            xbmc.sleep(40)
            if self.knob is not None:
                self.knob.setVisible(self.getFocusId() == SEEK)
        if aid in (12, 79):                      # pause / play keys on the remote
            xbmc.executebuiltin('PlayerControl(Play)')
            xbmc.sleep(250)
            self._fill(L_TRANSPORT)

    def onClick(self, control_id):  # noqa: N802
        self.last_key = time.time()
        if control_id == SEEK:
            xbmc.executebuiltin('PlayerControl(Play)')
            xbmc.sleep(250)
            self._fill(L_TRANSPORT)
            return
        if control_id not in LISTS:
            return
        item = self.getControl(control_id).getSelectedItem()
        if item is not None:
            key = item.getProperty('key')
            if key == 'play' and self._just_opened() and not _is('Player.Paused'):
                _log('bar: play ignored - pressed while the bar was opening')
                return
            self.do(key)

    def _just_opened(self):
        return self.ready_at is None or time.monotonic() - self.ready_at < OPEN_GUARD

    def _url(self, route, **params):
        return YT_BASE + route + '/' + ('?' + urllib.parse.urlencode(params) if params else '')

    def do(self, key):
        _log('bar: %s' % key)
        player = xbmc.Player()
        url = self._url
        channel = xbmc.getInfoLabel('VideoPlayer.Studio') or xbmc.getInfoLabel('VideoPlayer.Artist')
        if key == 'play':
            xbmc.executebuiltin('PlayerControl(Play)')
            xbmc.sleep(250)
            self._fill(L_TRANSPORT)
        elif key == 'stop':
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
        elif key in ('like', 'dislike'):         # YouTube's one-press buttons: again takes it away
            xbmc.executebuiltin('RunPlugin(%s)' % url('rate', v=self.video, status=key.upper()))
        elif key == 'comments':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % url('overlay/comments'))
        elif key == 'ask':
            self._key_moments()
        elif key == 'save':
            pick = xbmcgui.Dialog().select(T(32843, 'Save'), [T(32854, 'Watch later'), T(32855, 'Save to playlist')])
            if pick == 0:
                xbmc.executebuiltin('RunPlugin(%s)' % url('watch_later', v=self.video))
            elif pick == 1:
                xbmc.executebuiltin('RunPlugin(%s)' % url('playlist/save', v=self.video))
        elif key == 'thanks':                   # sent from the YouTube app: the video on the phone
            self.shut()
            try:
                from resources.lib import qr_view
                link = 'https://www.youtube.com/watch?v=%s' % self.video
                qr_view.show(T(32842, 'Super Thanks'), T(32856, 'Scan to open this video on your phone.'), link)
            except Exception as e:
                _log('Super Thanks QR failed: %s' % e, xbmc.LOGWARNING)
        elif key == 'captions':
            self._captions()
        elif key == 'settings':
            self._settings()
        elif key == 'channel':
            cid = self.facts.get('c', '')
            if not cid:
                xbmcgui.Dialog().notification('YouTube', T(32857, 'Channel not known yet'), ICON, 2500, False)
                return
            self.shut()
            xbmc.executebuiltin('ActivateWindow(Videos,"%s",return)' % url('browse', id=cid, title=channel))
        elif key == 'description':
            plot = xbmc.getInfoLabel('VideoPlayer.Plot') or self.facts.get('d') or ''
            if plot:
                xbmcgui.Dialog().textviewer(xbmc.getInfoLabel('Player.Title'), plot)
        elif key == 'subscribe':
            cid = self.facts.get('c', '')
            if not cid:
                xbmcgui.Dialog().notification('YouTube', T(32857, 'Channel not known yet'), ICON, 2500, False)
                return
            params = {'id': cid, 'name': channel}
            if self.subscribed:
                params['remove'] = 1
            xbmc.executebuiltin('RunPlugin(%s)' % url('subscribe', **params))
            self.subscribed = not self.subscribed
            self._fill(L_CHANNEL)
        self.last_key = time.time()

    def _captions(self):
        """CC: subtitles on / off, as YouTube's button (5.2.66: through Kodi's JSON-RPC, with a track chosen when
        none is - Arabic, else Kodi's language, else the first - checked afterwards, shown and logged); no track at
        all - Kodi's subtitle menu."""
        state = _subtitle_state()
        tracks = state.get('subtitles') or []
        current = state.get('currentsubtitle') or {}
        enabled = bool(state.get('subtitleenabled'))
        index = None
        _log('CC: %d track(s), on=%s, current=%s' % (len(tracks), enabled,
                                                     current.get('language') or current.get('name') or '-'))
        if not tracks:
            self.shut()
            xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
            return
        if enabled:
            _rpc('Player.SetSubtitle', {'playerid': 1, 'subtitle': 'off'})
        else:
            index = current.get('index')
            if not isinstance(index, int) or not any(t.get('index') == index for t in tracks):
                index = _pick_subtitle(tracks)
            _rpc('Player.SetSubtitle', {'playerid': 1, 'subtitle': index, 'enable': True})
        xbmc.sleep(300)
        after = _subtitle_state()
        if bool(after.get('subtitleenabled')) == enabled:  # JSON-RPC didn't take: Kodi's player call
            _log('CC: JSON-RPC left subtitles %s - using the player call' % ('on' if enabled else 'off'),
                 xbmc.LOGWARNING)
            player = xbmc.Player()
            try:
                if not enabled and isinstance(index, int):
                    player.setSubtitleStream(index)
                player.showSubtitles(not enabled)
            except Exception as e:
                _log('CC: player call failed: %s' % e, xbmc.LOGWARNING)
            xbmc.sleep(300)
            after = _subtitle_state()
        on = bool(after.get('subtitleenabled'))
        now = after.get('currentsubtitle') or {}
        name = now.get('name') or now.get('language') or ''
        _log('CC: subtitles now %s%s' % ('on' if on else 'off', (' (%s)' % name) if on and name else ''))
        xbmcgui.Dialog().notification(T(32788, 'Subtitles'),
                                      (name or T(32724, 'On')) if on else T(32725, 'Off'), ICON, 1800, False)
        self._fill(L_TOOLS)

    def _key_moments(self):
        """Ask: the video's key moments (its chapters) - picked one is played from its start."""
        if not self.chapters:
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % self._url('chapters', v=self.video))
            return
        try:
            pos = xbmc.Player().getTime()
        except RuntimeError:
            pos = 0
        rows = ['%s   %s' % (fmt_time(s), t) for s, t in self.chapters]
        now = max([i for i, (s, _t) in enumerate(self.chapters) if s <= pos] or [0])
        pick = xbmcgui.Dialog().select(T(32858, 'Key moments'), rows, preselect=now)
        if pick >= 0:
            xbmc.Player().seekTime(self.chapters[pick][0])
            xbmc.sleep(150)
            self._tick_bar()

    def _settings(self):
        """YouTube's gear: quality, speed, audio, subtitles - and the rest of TizenTube's buttons."""
        speed = float(self.cfg['tt_speed'] or 1.0)
        rows = [('quality', T(32790, 'Quality')),
                ('speed', '%s: %s' % (T(32786, 'Speed'), speed_label(speed))),
                ('audio', T(32789, 'Audio')),
                ('subs', T(32788, 'Subtitles')),
                ('sponsorblock', '%s: %s' % (T(32794, 'SponsorBlock'),
                                             T(32724, 'On') if sb_active(self.cfg) else T(32725, 'Off'))),
                ('related', T(32792, 'Related videos')),
                ('info', T(32795, 'Stats')),
                ('osd', T(32797, 'Player controls')),
                ('stop', T(32801, 'Stop'))]
        pick = xbmcgui.Dialog().select(T(32841, 'Settings'), [r[1] for r in rows])
        if pick < 0:
            return
        key = rows[pick][0]
        player = xbmc.Player()
        if key == 'quality':
            self.shut()
            try:
                at = int(player.getTime())
            except RuntimeError:
                at = 0
            xbmc.executebuiltin('PlayMedia(%s)' % self._url('play', v=self.video, choose=1, t=at))
        elif key == 'speed':
            new = pick_speed(speed)
            if new is not None and (abs(new - 1.0) < 0.01 or sync_to_display_on(ask=True)):
                set_tempo(new)
                self.cfg['tt_speed'] = new
                save_keys({'tt_speed': new})
                self.setProperty('speed', '' if abs(new - 1.0) < 0.01 else speed_label(new))
        elif key == 'audio':
            self.shut()
            xbmc.executebuiltin('ActivateWindow(osdaudiosettings)')
        elif key == 'subs':
            self.shut()
            xbmc.executebuiltin('ActivateWindow(osdsubtitlesettings)')
        elif key == 'sponsorblock':
            on = not self.cfg['tt_sb']
            self.cfg['tt_sb'] = on
            save_keys({'tt_sb': on})
            sync_youtube_sponsorblock(load())
            self._draw_segments()
        elif key == 'related':
            self.shut()
            xbmc.executebuiltin('RunPlugin(%s)' % self._url('overlay/related'))
        elif key == 'info':
            self.shut()
            xbmc.executebuiltin('Action(PlayerProcessInfo)')
        elif key == 'osd':                       # the skin's own player controls, once
            _home().setProperty(OSD_PASS_PROP, str(time.time()))
            self.shut()
            xbmc.executebuiltin('ActivateWindow(videoosd)')
        elif key == 'stop':
            self.shut()
            xbmc.executebuiltin('PlayerControl(Stop)')

    def shut(self):
        if self.alive:
            self.alive = False
            _home().clearProperty(OPEN_PROP)
            self.close()


def fmt_time(secs):
    secs = int(secs)
    h, m, s = secs // 3600, secs % 3600 // 60, secs % 60
    return '%d:%02d:%02d' % (h, m, s) if h else '%d:%02d' % (m, s)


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


def youtube_keymap_xml(bar=True, back=BACK_OFF, ask=False):
    devices = {}

    def add(keys, action, mod=''):
        for device, key in keys:
            devices.setdefault(device, []).append(
                '            <%s%s>%s</%s>\n' % (key, (' mod="%s"' % mod) if mod else '', action, key))

    if bar:
        add(YT_KEYS, 'RunScript(%s,bar,Action(OSD))' % SCRIPT)   # not a YouTube video after all: Kodi's own OSD
    if back != BACK_OFF:
        # to the engine (_watch_back) when there is something to decide first, Kodi's Stop otherwise
        add(BACK_KEYS, 'SetProperty(%s,1,home)' % BACK_PROP if ask or back == BACK_TWICE else 'Stop')
    if back == BACK_ONCE:
        add(BACK_KEYS, 'Fullscreen', 'longpress')     # Kodi's two jobs of Back swapped: held = to the menus
    if not devices:
        return None
    body = ''.join('        <%s>\n%s        </%s>\n' % (d, ''.join(k), d) for d, k in devices.items())
    return ('<keymap>\n'
            '    <!-- AB Tools - YouTube: TizenTube player. Only while a YouTube video plays: OK, Up and\n'
            '         Down open the player bar (Left / Right still seek), Back closes the video - each as\n'
            '         set in AB Tools. Removed when it ends. -->\n'
            '    <FullscreenVideo>\n%s    </FullscreenVideo>\n'
            '</keymap>\n') % body


def youtube_keys(bar, back, ask=False):
    """Write the while-YouTube-plays keymap (bar: OK / Up / Down open the bar; back: what Back does; ask: the engine answers it), or remove
    it when neither is wanted; Kodi reads its keymaps again on a change."""
    try:
        wanted = youtube_keymap_xml(bar, back, ask)
        current = None
        if xbmcvfs.exists(YT_KEYMAP_PATH):
            fh = xbmcvfs.File(YT_KEYMAP_PATH)
            try:
                current = fh.read()
            finally:
                fh.close()
        if wanted == current:
            return
        if wanted:
            xbmcvfs.mkdirs(KEYMAP_DIR)
            fh = xbmcvfs.File(YT_KEYMAP_PATH, 'w')
            try:
                fh.write(wanted)
            finally:
                fh.close()
        else:
            xbmcvfs.delete(YT_KEYMAP_PATH)
        xbmc.executebuiltin('Action(reloadkeymaps)')
        taken = (['OK / Up / Down = bar'] if bar else []) + {
            BACK_ONCE: ['Back = close'], BACK_TWICE: ['Back twice = close']}.get(back, [])
        _log('YouTube keys %s' % ('taken over (%s)' % ', '.join(taken) if wanted else 'given back'))
    except Exception as e:
        _log('YouTube keys failed (ignored): %s' % e, xbmc.LOGWARNING)


def _remove_old_keymap():
    """The while-YouTube-plays keymap under its name before 5.2.83 (left by a crash or an older engine)."""
    try:
        if xbmcvfs.exists(YT_KEYMAP_OLD):
            xbmcvfs.delete(YT_KEYMAP_OLD)
            xbmc.executebuiltin('Action(reloadkeymaps)')
    except Exception as e:
        _log('old YouTube keymap not removed (ignored): %s' % e, xbmc.LOGWARNING)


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
                ('tt_back', '%s: %s' % (T(32879, 'Back button closes the video'),
                                        T(dict(BACK_LABELS)[cfg['tt_back']]))),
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
        elif key == 'tt_back':
            values = [v for v, _l in BACK_LABELS]
            p = xbmcgui.Dialog().select(T(32879, 'Back button closes the video'), [T(l) for _v, l in BACK_LABELS],
                                        preselect=values.index(cfg['tt_back']))
            if p < 0:
                continue
            cfg[key] = values[p]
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
