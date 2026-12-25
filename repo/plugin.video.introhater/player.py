# SPDX-License-Identifier: GPL-3.0-or-later
#
# Subclasses xbmc.Player: tracks playback state and extracts the playing
# item's identity (series IMDb id, season, episode) for the IntroHater API.
#
# Identity strategy, mirroring the reference Kodi add-on's player module:
# JSON-RPC Player.GetItem first (add-ons and scrapers set ids there), then
# the VideoInfoTag as a fallback.
#
# One IntroHater-specific wrinkle: the API is keyed by the *series* IMDb id,
# but an episode item's own uniqueid/IMDb number usually names the episode,
# not the series. So for episodes we ask VideoLibrary.GetTVShowDetails for
# the show's uniqueid and prefer that. The item-level IMDb id is only a
# fallback (some scrapers and streaming add-ons do store the series id on
# episodes, but not all).

import json

import xbmc

import introhater_api


class IntroHaterPlayer(xbmc.Player):

    def __init__(self):
        super(IntroHaterPlayer, self).__init__()
        self._playback_started = False
        self._filename = None

    @property
    def playback_started(self):
        return self._playback_started

    @property
    def filename(self):
        return self._filename

    # ── xbmc.Player callbacks ─────────────────────────────────────────────

    def onAVStarted(self):
        self._playback_started = True
        try:
            self._filename = self.getPlayingFile()
        except Exception:
            self._filename = None
        xbmc.log('[IntroHater] Playback started: {}'.format(self._filename),
                 xbmc.LOGDEBUG)

    def onPlayBackStopped(self):
        self._reset()

    def onPlayBackEnded(self):
        self._reset()

    def onPlayBackError(self):
        self._reset()

    def _reset(self):
        self._playback_started = False
        self._filename = None

    # ── Identity extraction ───────────────────────────────────────────────

    def get_media_ids(self):
        """Return {'imdb_id', 'season', 'episode', 'is_movie'} for the item.

        imdb_id is the *series* IMDb id for episodes (see module docstring).
        Any field may be None when Kodi does not expose it.
        """
        ids = {
            'imdb_id': None,
            'season': None,
            'episode': None,
            'is_movie': False,
        }
        self._ids_from_jsonrpc(ids)
        self._ids_from_infotag(ids)
        xbmc.log('[IntroHater] Extracted media IDs: {}'.format(ids), xbmc.LOGDEBUG)
        return ids

    def _ids_from_jsonrpc(self, ids):
        item = self._get_current_player_item()
        if not item:
            return

        if ids['season'] is None:
            ids['season'] = self._positive_int(item.get('season'), allow_zero=True)
        if ids['episode'] is None:
            ids['episode'] = self._positive_int(item.get('episode'))

        item_type = item.get('type')
        if item_type == 'movie':
            ids['is_movie'] = True

        if item_type == 'episode':
            # Prefer the series IMDb id from the TV show record.
            tvshowid = item.get('tvshowid')
            if tvshowid:
                show = self._jsonrpc('VideoLibrary.GetTVShowDetails', {
                    'tvshowid': int(tvshowid),
                    'properties': ['uniqueid'],
                })
                details = (show or {}).get('result', {}).get('tvshowdetails') or {}
                series_imdb = self._imdb_from_uniqueid(details.get('uniqueid'))
                if series_imdb:
                    ids['imdb_id'] = series_imdb
                    return

        if not ids['imdb_id']:
            ids['imdb_id'] = self._imdb_from_uniqueid(item.get('uniqueid'))

    def _ids_from_infotag(self, ids):
        try:
            tag = self.getVideoInfoTag()
        except Exception:
            return
        if tag is None:
            return

        if ids['season'] is None:
            try:
                season = tag.getSeason()
                if season is not None and int(season) >= 0:
                    ids['season'] = int(season)
            except Exception:
                pass
        if ids['episode'] is None:
            try:
                episode = tag.getEpisode()
                if episode is not None and int(episode) > 0:
                    ids['episode'] = int(episode)
            except Exception:
                pass
        if not ids['is_movie']:
            try:
                if tag.getMediaType() == 'movie':
                    ids['is_movie'] = True
            except Exception:
                pass
        if not ids['imdb_id']:
            imdb = None
            try:
                imdb = tag.getIMDBNumber()
            except Exception:
                pass
            if not introhater_api.is_imdb_id(imdb):
                try:
                    imdb = tag.getUniqueID('imdb')
                except Exception:
                    imdb = None
            if introhater_api.is_imdb_id(imdb):
                ids['imdb_id'] = str(imdb).strip()

    # ── JSON-RPC helpers ──────────────────────────────────────────────────

    def _get_current_player_item(self):
        response = self._jsonrpc('Player.GetItem', {
            'playerid': self._active_video_player_id(),
            'properties': ['uniqueid', 'season', 'episode', 'type', 'tvshowid'],
        })
        return (response or {}).get('result', {}).get('item') or {}

    def _active_video_player_id(self):
        try:
            result = json.loads(xbmc.executeJSONRPC(
                '{"jsonrpc":"2.0","method":"Player.GetActivePlayers","id":1}'))
            for player in result.get('result') or []:
                if player.get('type') == 'video':
                    return int(player.get('playerid', 0))
        except Exception:
            pass
        return 1

    def _jsonrpc(self, method, params=None):
        try:
            payload = {'jsonrpc': '2.0', 'method': method, 'id': 1}
            if params is not None:
                payload['params'] = params
            return json.loads(xbmc.executeJSONRPC(json.dumps(payload)))
        except Exception:
            return None

    # ── Small parsing helpers ─────────────────────────────────────────────

    @staticmethod
    def _positive_int(value, allow_zero=False):
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        if number > 0 or (allow_zero and number == 0):
            return number
        return None

    @staticmethod
    def _imdb_from_uniqueid(unique):
        """Pull an IMDb id out of a Kodi uniqueid dict, or None."""
        if not isinstance(unique, dict):
            return None
        candidate = unique.get('imdb')
        if introhater_api.is_imdb_id(candidate):
            return str(candidate).strip()
        # Some scrapers file the IMDb id under a different key; accept any
        # value that is plainly an IMDb id.
        for value in unique.values():
            if introhater_api.is_imdb_id(value):
                return str(value).strip()
        return None
