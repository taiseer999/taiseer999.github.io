"""Menus and playback."""
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl, urlencode
import xbmc, xbmcgui, xbmcplugin
from . import api, library, proxy, subs
from .common import ADDON, FANART, ICON, NAME, USER_AGENT, log, notify, ok, setting_int

SITE_PAGES = 3 # site pages (10 shows each) per Kodi page
SUB_LANGS = ('en', 'all', '', 'ar', 'id', 'km', 'ms', 'fil', 'th') # setting "subtitles" by index; '' = off
FEED_TITLES = (('latest', 'Latest updates', 'Shows with new episodes.'), ('popular', 'Most popular', 'The most watched shows on kisskh.co.'),
	('top', 'Top rated', 'The best rated shows.'), ('upcoming', 'Coming soon', 'Announced shows; most have no episodes yet.'))

class Router:
	def __init__(self, argv):
		# items that are neither folders nor playable (actions) are run by Kodi as a script: handle -1
		self.base = argv[0]
		self.handle = int(argv[1]) if len(argv) > 1 and argv[1].lstrip('-').isdigit() else -1
		self.params = dict(parse_qsl(argv[2].lstrip('?'))) if len(argv) > 2 else {}

	def url(self, **params):
		return '%s?%s' % (self.base, urlencode(params))

	def run(self):
		action = self.params.get('action', 'root')
		handler = getattr(self, 'do_' + action, None)
		if not handler: return log('unknown action %s' % action)
		try: handler()
		except api.ApiError as e:
			log('%s: %s' % (action, e), xbmc.LOGERROR)
			ok('%s.[CR]Check the internet connection and try again.' % e)
			if self.handle >= 0: xbmcplugin.endOfDirectory(self.handle, succeeded=False)

	def int_param(self, key, default=0):
		try: return int(self.params.get(key, default))
		except ValueError: return default

	# ---- listing helpers
	def folder(self, label, plot='', icon=None, folder=True, menu=None, **params):
		li = xbmcgui.ListItem(label)
		li.setArt({'icon': icon or ICON, 'thumb': icon or ICON, 'fanart': FANART})
		if plot: _set_info(li, {'plot': plot})
		if menu: li.addContextMenuItems(menu)
		xbmcplugin.addDirectoryItem(self.handle, self.url(**params), li, isFolder=folder)

	def end(self, content='', cache=True):
		xbmcplugin.addSortMethod(self.handle, xbmcplugin.SORT_METHOD_UNSORTED) # keep the add-on's order
		if content: xbmcplugin.setContent(self.handle, content)
		xbmcplugin.endOfDirectory(self.handle, cacheToDisc=cache)

	def show_items(self, shows, history=False):
		saved = {s['id'] for s in library.mylist()}
		for show in shows:
			label, plot = show['title'], ''
			if history:
				label = '%s  [COLOR grey]%s[/COLOR]' % (show['title'], _episode_label(show.get('number')))
				plot = 'Last played: %s.' % _episode_label(show.get('number'))
			else:
				if show.get('label'): label += '  [COLOR grey]%s[/COLOR]' % show['label']
				if show.get('episodes'): plot = '%d episode%s' % (show['episodes'], '' if show['episodes'] == 1 else 's')
			li = xbmcgui.ListItem(label)
			thumb = show.get('thumb') or ICON
			li.setArt({'thumb': thumb, 'icon': thumb, 'landscape': thumb, 'fanart': show.get('thumb') or FANART})
			_set_info(li, {'title': show['title'], 'plot': plot, 'mediatype': 'tvshow'})
			entry = urlencode({'id': show['id'], 'title': show['title'], 'thumb': show.get('thumb', '')})
			menu = [('Remove from My list', 'RunPlugin(%s?action=mylist_remove&id=%d)' % (self.base, show['id']))] if show['id'] in saved \
				else [('Add to My list', 'RunPlugin(%s?action=mylist_add&%s)' % (self.base, entry))]
			if history: menu.append(('Remove from Continue watching', 'RunPlugin(%s?action=history_remove&id=%d)' % (self.base, show['id'])))
			li.addContextMenuItems(menu)
			xbmcplugin.addDirectoryItem(self.handle, self.url(action='show', id=show['id']), li, isFolder=True)

	# ---- menus
	def do_root(self):
		self.folder('Search', 'Find a show or movie by title.', action='search')
		if library.history(): self.folder('Continue watching', 'Shows you played on this Kodi, most recent first.', action='history')
		if library.mylist(): self.folder('My list', 'Shows you saved (long-press a show: Add to My list).', action='mylist')
		for name, title, plot in FEED_TITLES[:3]: self.folder(title, plot, action='feed', name=name)
		self.folder('Browse by country', 'South Korea, China, Japan, Thailand and more.', action='regions')
		self.folder('Movies', 'Movies, sorted as chosen in the settings.', action='explore', kind=2)
		self.folder(FEED_TITLES[3][1], FEED_TITLES[3][2], action='feed', name='upcoming')
		self.folder('Settings', 'Subtitle language, episode order, sort order.', folder=False, action='settings')
		self.end(cache=False)

	def do_feed(self):
		name = self.params.get('name', '')
		if name not in api.FEEDS: return log('unknown feed %s' % name)
		self.show_items(api.feed(name))
		self.end('tvshows', cache=False)

	def do_regions(self):
		for value, title in api.REGIONS: self.folder(title, action='explore', region=value)
		self.end()

	def do_explore(self):
		region, kind, page = self.int_param('region'), self.int_param('kind'), max(1, self.int_param('page', 1))
		order = api.ORDERS[min(setting_int('order'), len(api.ORDERS) - 1)][0]
		first = (page - 1) * SITE_PAGES + 1
		with ThreadPoolExecutor(max_workers=SITE_PAGES) as pool:
			pages = list(pool.map(lambda p: api.explore(p, region, kind, order), range(first, first + SITE_PAGES)))
		shows, seen = [], set()
		for found, _total in pages: # a show can move between site pages while they load
			for show in found:
				if show['id'] not in seen:
					seen.add(show['id'])
					shows.append(show)
		self.show_items(shows)
		total = max(t for _found, t in pages)
		if total > (first + SITE_PAGES - 1) * api.PAGE_SIZE:
			last = -(-total // (SITE_PAGES * api.PAGE_SIZE))
			self.folder('Next page  [COLOR grey](%d of %d)[/COLOR]' % (page + 1, last), action='explore', region=region, kind=kind, page=page + 1)
		self.end('tvshows', cache=False)

	def do_search(self):
		self.folder('New search', 'Type a title, or part of one.', folder=False, action='search_new')
		for query in library.searches(): self.folder(query, action='results', q=query)
		if library.searches(): self.folder('Clear search history', folder=False, action='search_clear')
		self.end(cache=False)

	def do_search_new(self):
		query = xbmcgui.Dialog().input('Title of a show or movie').strip()
		if not query: return
		library.remember_search(query)
		xbmc.executebuiltin('Container.Update(%s)' % self.url(action='results', q=query))

	def do_search_clear(self):
		library.clear_searches()
		xbmc.executebuiltin('Container.Refresh')

	def do_results(self):
		query = self.params.get('q', '').strip()
		shows = api.search(query) if query else []
		if not shows: notify('Nothing found for "%s"' % query)
		self.show_items(shows)
		self.end('tvshows', cache=False)

	def do_history(self):
		self.show_items(library.history(), history=True)
		if library.history(): self.folder('Clear Continue watching', folder=False, action='history_clear')
		self.end('tvshows', cache=False)

	def do_mylist(self):
		self.show_items(library.mylist())
		self.end('tvshows', cache=False)

	def do_show(self):
		show = api.show(self.int_param('id'))
		episodes = show['episodes'] if setting_int('episode_order') == 0 else list(reversed(show['episodes']))
		movie = _is_movie(show)
		for ep in episodes:
			li = xbmcgui.ListItem(show['title'] if movie else _episode_label(ep['number']))
			li.setArt({'thumb': show['thumb'] or ICON, 'icon': show['thumb'] or ICON, 'fanart': show['thumb'] or FANART})
			li.setProperty('IsPlayable', 'true')
			_set_info(li, _episode_info(show, ep))
			xbmcplugin.addDirectoryItem(self.handle, self.url(action='play', id=show['id'], ep=ep['id']), li, isFolder=False)
		if not episodes: notify('No episodes on kisskh.co yet')
		self.end('movies' if movie else 'episodes', cache=False)

	# ---- actions (not folders)
	def do_mylist_add(self):
		show = {'id': self.int_param('id'), 'title': self.params.get('title', ''), 'thumb': self.params.get('thumb', '')}
		if not show['id']: return
		library.mylist_add(show)
		notify('Added to My list: %s' % show['title'])
		xbmc.executebuiltin('Container.Refresh')

	def do_mylist_remove(self):
		library.mylist_remove(self.int_param('id'))
		xbmc.executebuiltin('Container.Refresh')

	def do_history_remove(self):
		library.forget(self.int_param('id'))
		xbmc.executebuiltin('Container.Refresh')

	def do_history_clear(self):
		if xbmcgui.Dialog().yesno(NAME, 'Clear the Continue watching list?'):
			library.forget()
			xbmc.executebuiltin('Container.Refresh')

	def do_settings(self):
		ADDON.openSettings()
		xbmc.executebuiltin('Container.Refresh')

	def do_play(self):
		show_id, ep_id = self.int_param('id'), self.int_param('ep')
		item, server = playable(show_id, ep_id)
		xbmcplugin.setResolvedUrl(self.handle, item is not None, item or xbmcgui.ListItem())
		if server: server.serve_until_stopped() # the proxy lives in this process: keep it up while the episode plays

def playable(show_id, ep_id):
	"""(ListItem Kodi should play for this episode, or None after telling the user why not; the running proxy.Proxy
	for an HLS stream, else None)."""
	return _playable(show_id, ep_id) or (None, None)

def _playable(show_id, ep_id):
	try: stream = api.stream(ep_id)
	except api.SiteChanged as e:
		log('stream %d: %s' % (ep_id, e), xbmc.LOGERROR)
		return ok('kisskh.co changed how its video links work, so this version of the add-on can no longer open them.[CR]'
			'Check for an update of the add-on.')
	except api.ApiError as e:
		log('stream %d: %s' % (ep_id, e), xbmc.LOGERROR)
		return ok('%s.[CR]Check the internet connection and try again.' % e)
	if not stream['url']:
		log('episode %d has no direct video (embed: %s)' % (ep_id, bool(stream['embed'])))
		return ok('kisskh.co only has this episode in a player from another site, which Kodi cannot open.' if stream['embed']
			else 'kisskh.co has no video for this episode (yet).')
	headers = {'User-Agent': USER_AGENT, 'Referer': api.BASE}
	try: api.check_video(stream['url'], stream['hls'], headers)
	except api.VideoUnavailable as e:
		log('episode %d: %s' % (ep_id, e), xbmc.LOGERROR)
		return ok('The video server kisskh.co uses for this episode is not working right now: %s.[CR]'
			'Other episodes may be fine. This one may work again later.' % e)
	try: show = api.show(show_id)
	except api.ApiError: show = {'id': show_id, 'title': '', 'thumb': '', 'plot': '', 'type': '', 'date': '', 'episodes': []}
	ep = next((e for e in show['episodes'] if e['id'] == ep_id), None) or {'id': ep_id, 'number': 0, 'subs': 1}

	server = None
	if stream['hls']: # through the local proxy: Kodi's FFmpeg refuses the servers' *.png segment names
		try:
			server = proxy.Proxy(headers)
			path = server.url(stream['url'])
		except OSError as e:
			log('proxy could not start (%r): playing directly' % e, xbmc.LOGWARNING)
			server, path = None, '%s|%s' % (stream['url'], urlencode(headers))
	else: path = '%s|%s' % (stream['url'], urlencode(headers))
	li = xbmcgui.ListItem(path=path)
	li.setArt({'thumb': show['thumb'] or ICON, 'icon': show['thumb'] or ICON, 'fanart': show['thumb'] or FANART})
	_set_info(li, _episode_info(show, ep))
	li.setContentLookup(False)
	if stream['hls']: li.setMimeType('application/vnd.apple.mpegurl')
	wanted = SUB_LANGS[min(setting_int('subtitles'), len(SUB_LANGS) - 1)]
	if wanted and ep['subs']:
		try:
			paths = subs.download(api.subtitles(ep_id), wanted)
			if paths: li.setSubtitles(paths)
		except api.ApiError as e: # the episode still plays
			log('subtitles %d: %s' % (ep_id, e), xbmc.LOGWARNING)
			notify('Subtitles could not be loaded')
	if show['title']: library.record(show, ep['number'])
	return li, server

def _is_movie(show):
	return show.get('type') == 'Movie' and len(show['episodes']) <= 1

def _episode_label(number):
	return 'Episode %s' % number if number else 'Episode'

def _episode_info(show, ep):
	if _is_movie(show): info = {'title': show['title'], 'mediatype': 'movie'}
	else: info = {'title': _episode_label(ep['number']), 'tvshowtitle': show['title'], 'mediatype': 'episode'}
	if isinstance(ep['number'], int) and ep['number'] and info['mediatype'] == 'episode': info.update(episode=ep['number'], season=1)
	notes = ' · '.join(n for n in (show.get('country'), show.get('status'),
		'no subtitles on the site' if not ep['subs'] else 'subtitles: %d language%s' % (ep['subs'], '' if ep['subs'] == 1 else 's')) if n)
	info['plot'] = '%s[CR][CR]%s' % (notes, show.get('plot', '')) if show.get('plot') else notes
	if show.get('date'): info.update(premiered=show['date'], year=int(show['date'][:4]))
	return info

def _set_info(li, info):
	try: tag = li.getVideoInfoTag() # Kodi 20+
	except AttributeError: return li.setInfo('video', info)
	setters = {'title': tag.setTitle, 'tvshowtitle': tag.setTvShowTitle, 'episode': tag.setEpisode, 'season': tag.setSeason,
		'plot': tag.setPlot, 'mediatype': tag.setMediaType, 'premiered': tag.setPremiered, 'year': tag.setYear}
	for key, value in info.items():
		if key in setters: setters[key](value)

def main():
	Router(sys.argv).run()
