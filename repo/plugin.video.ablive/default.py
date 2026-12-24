# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
import re
import sys
import traceback
from urllib.parse import parse_qsl

import xbmcgui
import xbmcplugin

from resources.lib import common as c


def main():
    handle = int(sys.argv[1]) if len(sys.argv) > 1 else -1
    p = dict(parse_qsl((sys.argv[2] if len(sys.argv) > 2 else '').lstrip('?')))
    p.pop('reload', None)
    action = p.get('action', 'root')
    listings = ('root', 'setup', 'favs', 'recent', 'groups', 'group', 'copies', 'schedule', 'search', 'vod', 'vod_cats',
                'series', 'games', 'leagues', 'now')
    if action == 'root' and p.get('lists') != '1' and p.get('widget') != '1':       # opened by hand: the app itself
        import xbmc
        xbmcplugin.endOfDirectory(handle, False)
        xbmc.executebuiltin('RunScript(%s,tab=%s)' % (c.ID, re.sub('[^a-z]', '', p.get('tab') or 'guide')))
        return
    if action in listings:
        from resources.lib import views
        ls = views.Listing(handle, p)
        try:
            (views.on_now if action == 'now' else getattr(views, action))(ls)
        except Exception:
            c.warn(traceback.format_exc())
            xbmcplugin.endOfDirectory(handle, False)
        return
    from resources.lib import actions, play
    if action == 'live':
        play.live(handle, p['key'])
    elif action == 'past':
        play.past(handle, p['key'], p['start'], p['stop'])
    elif action == 'movie':
        play.movie(handle, p['src'], p['id'])
    elif action == 'episode':
        play.episode(handle, p['src'], p['id'], p.get('ext', ''), p.get('series', ''), p.get('season', 0), p.get('episode', 0), p.get('name', ''))
    elif action == 'player':
        play.from_player(handle, p.get('kind', 'movie'), p.get('tmdb', ''), p.get('title', ''), p.get('year', 0), p.get('season', 0), p.get('episode', 0))
    elif action == 'game':
        actions.game(handle, p['id'])
    elif action == 'remind':
        actions.remind(p['start'], p.get('title', ''), p.get('key', ''), p.get('game', ''))
    elif action == 'af3':
        from resources.lib import af3_hub
        af3_hub.menu()
    elif action == 'settings':
        c.addon().openSettings()
    elif action == 'refresh':
        actions.run_refresh()
    elif action in ('fav', 'assign'):
        getattr(actions, action)(p['key'])
    elif action == 'hide':
        actions.hide(p['group'])
    elif action in ('team', 'edit_source'):
        getattr(actions, action)(p['id'])
    elif action in ('add_source', 'choose_groups', 'pick_leagues', 'tmdb_player'):
        getattr(actions, action)()


if __name__ == '__main__':
    try:
        main()
    except Exception:
        c.warn(traceback.format_exc())
        c.notify(c.T(30156), xbmcgui.NOTIFICATION_ERROR)
        if len(sys.argv) > 1 and int(sys.argv[1]) >= 0:
            xbmcplugin.setResolvedUrl(int(sys.argv[1]), False, xbmcgui.ListItem())
