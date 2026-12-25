# SPDX-License-Identifier: GPL-3.0-or-later
#
# Kodi service entry point: watch playback, look up IntroHater segments for
# the playing episode, and offer a skip when playback reaches one.
#
# Structure mirrors the reference Kodi add-on's service: a monitor loop plus a
# per-file playback session. IntroHater differences: lookups are keyless
# (no API key setting at all) and identity is the series IMDb id only.

import xbmc
import xbmcaddon

import addon_settings
import introhater_api
import overlay as overlay_mod
from player import IntroHaterPlayer

ADDON = xbmcaddon.Addon()
ADDON_NAME = ADDON.getAddonInfo('name')

SEGMENT_TYPES = ('intro', 'recap', 'credits', 'preview')

# IDs can lag a moment behind the AV start; retry briefly before giving up.
ID_RETRY_COUNT = 10
ID_RETRY_DELAY = 0.5


def _log(message, level=xbmc.LOGINFO):
    if level == xbmc.LOGDEBUG and not addon_settings.setting_bool('debug_logging'):
        return
    xbmc.log('[{}] {}'.format(ADDON_NAME, message), level)


class PlaybackSession:
    """All mutable state for one file's playback."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.current_file = None
        self.resolved = False
        self.segments = []
        self.handled = set()


def _enabled_segments(segments):
    """Drop segment types the viewer has disabled in settings."""
    return [seg for seg in segments
            if addon_settings.setting_bool('enable_{}'.format(seg['type']))]


def _resolve_bounds(segment, player):
    """Normalise a segment to (start, end); None when it cannot be skipped.

    An open-ended segment (end None, e.g. credits that run to the end of
    the file) resolves to just before the total time, like the reference add-on's
    add-on does; without a known total time it cannot be offered.
    """
    start = segment['start']
    end = segment['end']
    if end is None:
        try:
            end = player.getTotalTime() - 10
        except Exception:
            return None
        if end <= start:
            return None
    return start, end


def _execute_skip(player, end):
    """Seek to the segment end plus the viewer's configured offset."""
    target = end + addon_settings.setting_float('skip_offset', 0.0)
    try:
        total = player.getTotalTime()
        if total and target > total - 1:
            target = total - 1
    except Exception:
        pass
    if target > 0:
        player.seekTime(target)
    _log('Skipped to {:.1f}s'.format(target))


def _handle_segment(segment, index, player, monitor, session):
    """Offer (or perform) the skip for one segment. Returns 'break' when
    the service loop should exit (Kodi is shutting down)."""
    bounds = _resolve_bounds(segment, player)
    if bounds is None:
        return None
    start, end = bounds
    segment_type = segment['type']

    session.handled.add(index)

    if addon_settings.setting_bool('auto_skip_{}'.format(segment_type)):
        _execute_skip(player, end)
        _log('Auto-skipped {} segment'.format(segment_type))
        return None

    _log('Showing skip button for {} segment'.format(segment_type))
    pressed = overlay_mod.SkipOverlay(
        overlay_mod.skip_label(segment_type)).show_and_wait(player, monitor, end)
    if pressed:
        _execute_skip(player, end)
    else:
        _log('Skip not taken for {} segment'.format(segment_type))
    if monitor.abortRequested():
        return 'break'
    return None


def _resolve_session(session, player, monitor):
    """Identify the playing episode and fetch its segments (once per file)."""
    session.resolved = True
    if not addon_settings.setting_bool('introhater_enabled'):
        return

    ids = {}
    for _ in range(ID_RETRY_COUNT):
        if monitor.abortRequested() or not player.isPlaying():
            return
        ids = player.get_media_ids()
        if ids.get('imdb_id') and ids.get('season') is not None \
                and ids.get('episode') is not None:
            break
        monitor.waitForAbort(ID_RETRY_DELAY)
    else:
        ids = player.get_media_ids()

    if ids.get('is_movie'):
        _log('Movies have no IntroHater episode lookup; doing nothing.',
             xbmc.LOGDEBUG)
        return
    if not ids.get('imdb_id'):
        # No IMDb id -> the IMDb-keyed API cannot match this item. This is
        # the graceful no-op path: no dialog, no error, just a debug log.
        _log('No IMDb id for playing item; IntroHater lookup skipped.',
             xbmc.LOGDEBUG)
        return
    if ids.get('season') is None or ids.get('episode') is None:
        _log('No season/episode for playing item; lookup skipped.',
             xbmc.LOGDEBUG)
        return

    segments = introhater_api.fetch_segments(
        ids['imdb_id'], ids['season'], ids['episode'])
    session.segments = _enabled_segments(segments)
    _log('Found {} segment(s) for {} S{}E{}'.format(
        len(session.segments), ids['imdb_id'], ids['season'], ids['episode']))


def run():
    monitor = xbmc.Monitor()
    player = IntroHaterPlayer()
    session = PlaybackSession()
    _log('Service started')

    while not monitor.abortRequested():
        try:
            playing_file = player.getPlayingFile() if player.isPlaying() else None
        except Exception:
            playing_file = None

        if playing_file != session.current_file:
            session.reset()
            session.current_file = playing_file

        if playing_file and player.playback_started and not session.resolved:
            _resolve_session(session, player, monitor)

        if playing_file and session.segments and player.isPlaying():
            try:
                position = player.getTime()
            except Exception:
                position = None
            if position is not None:
                current = introhater_api.segment_at(session.segments, position)
                if current is not None:
                    index = session.segments.index(current)
                    if index not in session.handled:
                        if _handle_segment(current, index, player, monitor,
                                           session) == 'break':
                            break

        if monitor.waitForAbort(0.25):
            break

    _log('Service stopped')


if __name__ == '__main__':
    run()
