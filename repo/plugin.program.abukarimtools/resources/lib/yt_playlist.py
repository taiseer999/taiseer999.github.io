# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. GPL-3.0-or-later, see resources/licenses/GPL-3.0.txt
"""YouTube items left in Kodi's video playlist (5.0.9).

The YouTube add-on's TV window queues what it plays in the video playlist. A
queued item keeps the inputstream.adaptive properties of the moment it was
queued, so playing it again from the playlist (or from the Prev / Play / Next
row AF3's menu shows while the playlist holds more than one item) hands
inputstream.adaptive a stale stream - "Permanent failure during instance
creation" (kodi.log 2026-12-11 09:45-09:53, seven failures in a row).

clear() removes the YouTube items once the YouTube window has closed and
nothing is playing; other items in the playlist stay. Never raises.
"""
import json

import xbmc

YT = 'plugin://plugin.video.youtube/'
VIDEO = 1


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools YTPlaylist] %s' % msg, level)


def _rpc(method, **params):
    q = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}
    return json.loads(xbmc.executeJSONRPC(json.dumps(q)))


def clear():
    """Remove YouTube items from the video playlist; the number removed."""
    try:
        if xbmc.getCondVisibility('Player.HasMedia'):
            return 0
        res = _rpc('Playlist.GetItems', playlistid=VIDEO, properties=['file'])
        items = (res.get('result') or {}).get('items') or []
        yt = [i for i, it in enumerate(items) if (it.get('file') or '').startswith(YT)]
        if not yt:
            return 0
        if len(yt) == len(items):
            _rpc('Playlist.Clear', playlistid=VIDEO)
        else:
            for pos in reversed(yt):        # from the end, positions stay valid
                _rpc('Playlist.Remove', playlistid=VIDEO, position=pos)
        _log('%d YouTube item(s) removed from the video playlist (%d left)'
             % (len(yt), len(items) - len(yt)))
        return len(yt)
    except Exception as e:
        _log('not cleared: %s' % e, xbmc.LOGWARNING)
        return 0
