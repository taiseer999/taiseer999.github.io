# -*- coding: utf-8 -*-
"""
	AB Scrapers - non-English release mark (v1.2.2, from Gears Scrapers 1.6.8).

	The Gears engine reduces release names to plain ASCII, which throws away
	the proof that a release is Russian, Arabic, Asian... Gears 1.6.8 keeps it
	as a ".NONENG" mark on the name (source_utils.tag_foreign / clean_name)
	for the Gears add-on's English-only filter. The calling add-ons here
	(Fen Light, Umbrella, Red Light, POV...) do not know the mark, so:

	  filter.foreign.releases  false (default): the mark is removed, nothing dropped
	                           true: marked releases are dropped, then the mark removed

	Off by default: the mark also catches Arabic releases.
	Never raises; returns the input unchanged on error.
"""

from abscrapers.common import setting, log, trace_enabled

MARK = 'NONENG'


def _marked(item):
	name = str(item.get('name') or '')
	return name.endswith('.' + MARK) or name.endswith(MARK)


def _strip(item):
	for k in ('name', 'name_info', 'url'):
		v = item.get(k)
		if isinstance(v, str) and MARK.lower() in v.lower():
			item[k] = v.replace('.' + MARK, '').replace('.' + MARK.lower(), '')
	return item


def apply(results, provider=''):
	try:
		if not results: return results
		hide = setting('filter.foreign.releases') == 'true'
		out, dropped = [], 0
		for item in results:
			if not isinstance(item, dict):
				out.append(item); continue
			if _marked(item):
				if hide:
					dropped += 1; continue
				_strip(item)
			out.append(item)
		if dropped and trace_enabled():
			log('%s: non-English filter dropped %d, kept %d' % (provider, dropped, len(out)))
		return out
	except Exception as e:
		log('non-English filter error (%s): %s' % (provider, e))
		return results
