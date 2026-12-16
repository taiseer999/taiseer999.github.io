"""What this Kodi remembers, in the add-on's profile folder: Continue watching, My list and the search history.
Nothing is sent to kisskh.co (no account is used). Watched ticks and resume points are Kodi's own."""
import time
from .common import read_json, write_json

HISTORY, MYLIST, SEARCHES = 'history.json', 'mylist.json', 'searches.json'
HISTORY_MAX, SEARCHES_MAX = 40, 15

def _show_entry(show):
	return {'id': int(show['id']), 'title': show['title'], 'thumb': show.get('thumb', '')}

# ---- Continue watching: the last episode started of each show, newest first
def history():
	return sorted(read_json(HISTORY, {}).values(), key=lambda h: -h.get('at', 0))

def record(show, number):
	entries = read_json(HISTORY, {})
	entries[str(show['id'])] = dict(_show_entry(show), number=number, at=int(time.time()))
	for key in sorted(entries, key=lambda k: -entries[k].get('at', 0))[HISTORY_MAX:]: del entries[key]
	write_json(HISTORY, entries)

def forget(show_id=None):
	"""One show, or everything when show_id is None."""
	entries = read_json(HISTORY, {})
	if show_id is None: entries = {}
	else: entries.pop(str(show_id), None)
	write_json(HISTORY, entries)

# ---- My list
def mylist():
	return sorted(read_json(MYLIST, {}).values(), key=lambda s: -s.get('at', 0))

def in_mylist(show_id):
	return str(show_id) in read_json(MYLIST, {})

def mylist_add(show):
	entries = read_json(MYLIST, {})
	entries[str(show['id'])] = dict(_show_entry(show), at=int(time.time()))
	write_json(MYLIST, entries)

def mylist_remove(show_id):
	entries = read_json(MYLIST, {})
	if entries.pop(str(show_id), None) is not None: write_json(MYLIST, entries)

# ---- search history, newest first
def searches():
	return read_json(SEARCHES, [])

def remember_search(query):
	queries = [q for q in searches() if q.lower() != query.lower()]
	write_json(SEARCHES, [query] + queries[:SEARCHES_MAX - 1])

def clear_searches():
	write_json(SEARCHES, [])
