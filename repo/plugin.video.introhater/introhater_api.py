# SPDX-License-Identifier: GPL-3.0-or-later
#
# Keyless IntroHater API client.
#
# IntroHater's public read API is keyless (since Dec 16, 2026): a plain GET
# with no account, no API key and no Authorization header returns the
# segments for an episode. The API is IMDb-keyed only: the videoId is
# "<series IMDb id>:<season>:<episode>", e.g. "tt0212671:4:7".
#
# There is no TMDB (or TVDB) lookup route in the IntroHater API, so this
# client speaks IMDb only. Callers must hand it a series IMDb id; when the
# playing item has none, the add-on simply does nothing.

import json
import re
import urllib.error
import urllib.request

import xbmc

API_BASE = 'https://introhater.com/api/v1'
USER_AGENT = 'Kodi-IntroHater/1.0.0'

IMDB_ID_RE = re.compile(r'^tt\d+$')

# IntroHater segment labels -> the add-on's per-type setting keys.
LABEL_TO_TYPE = {
    'intro': 'intro',
    'recap': 'recap',
    'credits': 'credits',
    'credit': 'credits',
    'outro': 'credits',
    'preview': 'preview',
}


def is_imdb_id(value):
    return bool(value) and bool(IMDB_ID_RE.match(str(value).strip()))


def build_video_id(imdb_id, season, episode):
    """Build the API videoId for an episode: "tt0212671:4:7"."""
    return '{}:{}:{}'.format(str(imdb_id).strip(), int(season), int(episode))


def segments_url(video_id):
    return '{}/segments/{}'.format(API_BASE, video_id)


def parse_segments(payload):
    """Normalise an API payload into a sorted list of segment dicts.

    Accepts the decoded JSON (a list of segment objects) and returns
    [{'start': float, 'end': float|None, 'type': str, 'label': str}, ...]
    sorted by start. Entries without a numeric start are dropped. An end of
    None means "runs to the end of the file" (open-ended credits).
    """
    segments = []
    if not isinstance(payload, list):
        return segments
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        start = entry.get('start')
        if not isinstance(start, (int, float)) or isinstance(start, bool):
            continue
        end = entry.get('end')
        if not isinstance(end, (int, float)) or isinstance(end, bool):
            end = None
        label = str(entry.get('label') or 'Intro')
        seg_type = LABEL_TO_TYPE.get(label.strip().lower(), 'intro')
        segments.append({
            'start': float(start),
            'end': float(end) if end is not None else None,
            'type': seg_type,
            'label': label,
        })
    segments.sort(key=lambda seg: seg['start'])
    return segments


def fetch_segments(imdb_id, season, episode, timeout=10):
    """Fetch segments for one episode, keylessly. Returns [] on any failure.

    No API key, account or Authorization header is sent — reads are public.
    """
    if not is_imdb_id(imdb_id):
        return []
    try:
        season = int(season)
        episode = int(episode)
    except (TypeError, ValueError):
        return []
    if season < 0 or episode < 0:
        return []

    url = segments_url(build_video_id(imdb_id, season, episode))
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except (urllib.error.URLError, ValueError, OSError) as err:
        xbmc.log('[IntroHater] Segment lookup failed for {}: {}'.format(url, err),
                 xbmc.LOGDEBUG)
        return []
    return parse_segments(payload)


def segment_at(segments, position):
    """Return the segment covering playback position (seconds), or None.

    A segment covers [start, end): the position must be at/after the start
    and strictly before the end. An open-ended segment (end None) covers
    everything from its start onward.
    """
    for segment in segments:
        if position < segment['start']:
            continue
        if segment['end'] is None or position < segment['end']:
            return segment
    return None
