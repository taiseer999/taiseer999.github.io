# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the screens read: groups, channels, and the guide for the rows on screen."""
import re
import sqlite3
import threading
import time

from resources.lib import common as c, store
from resources.lib.countries import NAMES as COUNTRIES
from resources.lib.views import ADULT, in_order, visible

FLAG = 'special://home/addons/%s/resources/ui/flags/%%s.png' % c.ID
SWITCH = '#by'          # the row that turns the list from kinds to countries and back
ICON = 'special://home/addons/%s/resources/ui/i_%%s.png' % c.ID
KINDS = (('sports', r'sport|رياض|bein|ssc|football|soccer|كرة|kora|nba|ufc'), ('film', r'movie|film|cinema|أفلام|افلام|سينما|osn'), ('kids', r'kid|child|cartoon|أطفال|اطفال|كرتون'),
         ('news', r'news|أخبار|اخبار|الإخبارية'), ('music', r'music|موسيق|أغاني|اغاني|طرب|radio|راديو|إذاع'), ('mosque', r'islam|quran|relig|إسلام|اسلام|قرآن|قران|ديني'),
         ('series', r'series|مسلسل|drama|دراما|vod'), ('info', r'docu|وثائق'))
KINDS = [(icon, re.compile(words, re.I)) for icon, words in KINDS]


NAMES = {'General': 'عامة', 'News': 'أخبار', 'Religious': 'دينية', 'Sports': 'رياضة', 'Undefined': 'متنوعة', 'Music': 'موسيقى', 'Movies': 'أفلام', 'Entertainment': 'ترفيه',
         'Kids': 'أطفال', 'Series': 'مسلسلات', 'Culture': 'ثقافة', 'Documentary': 'وثائقية', 'Animation': 'رسوم متحركة', 'Family': 'عائلية', 'Education': 'تعليمية', 'Cooking': 'طبخ',
         'Business': 'اقتصاد', 'Comedy': 'كوميديا', 'Classic': 'كلاسيكية', 'Lifestyle': 'نمط الحياة', 'Weather': 'الطقس', 'Travel': 'سفر', 'Outdoor': 'هواء طلق', 'Auto': 'سيارات',
         'Science': 'علوم', 'Legislative': 'برلمانية', 'Shop': 'تسوق', 'Relax': 'استرخاء', 'Interactive': 'تفاعلية'}


def group_name(title):
    """iptv-org names its groups in English."""
    if (title or '').strip() == '★ Favorites':   # free-us-tv's own picks: not to be taken for yours
        return c.T(30500)
    return NAMES.get(title, title) if c.arabic() else title


def group_icon(title):
    for icon, words in KINDS:
        if words.search(title or ''):
            return ICON % icon
    return ICON % 'channels'


_whole = {'at': 0, 'src': {}}


def land(ch):
    cc = c.country(ch['tvg_id'])
    if cc in COUNTRIES:
        return cc
    if time.time() - _whole['at'] > 5:          # a list of one country whose channels do not say so
        _whole.update(at=time.time(), src={s['id']: 'us' for s in store.sources() if '/free-us-tv/' in s.get('url', '')})
    return _whole['src'].get(ch['src'], '')


def by_country():
    """The Arab countries first, the most channels leading, then the others by name."""
    count = {}
    for ch in visible():
        cc = land(ch)
        count[cc] = count.get(cc, 0) + 1
    name = lambda cc: COUNTRIES[cc][1 if c.arabic() else 0]
    found = [cc for cc in count if cc]
    order = sorted((cc for cc in found if cc in c.ARAB), key=lambda cc: -count[cc]) + sorted((cc for cc in found if cc not in c.ARAB), key=lambda cc: c.norm(name(cc)))
    out = [{'id': 'cc|' + cc, 'title': name(cc), 'icon': FLAG % cc, 'flag': '1', 'n': count[cc], 'src': ''} for cc in order]
    return out + ([{'id': 'cc|', 'title': c.T(30473), 'icon': ICON % 'globe', 'n': count[''], 'src': ''}] if out and count.get('') else [])


def groups():
    """[{id, title, icon, n}]: favourites, recent, all, then the playlists' own."""
    user = store.user()
    hidden, adult = set(user['hidden']), c.flag('hide_adult', True)
    srcs = [s for s in store.sources() if s.get('on', True)]
    names = {s['id']: s['name'] for s in srcs}
    out, total, titles = [], 0, set()
    for r in store.rows('SELECT src, grp, COUNT(*) n, MIN(idx) i FROM channels GROUP BY src, grp ORDER BY src, i'):
        gid = '%s|%s' % (r['src'], r['grp'])
        if r['src'] not in names or gid in hidden or (adult and ADULT.search(r['grp'] or '')):
            continue
        total += r['n']
        title = group_name(r['grp']) or c.T(30124)
        if title in titles:                     # two playlists with a "News": the second says whose it is
            title = '%s • %s' % (title, names[r['src']])
        titles.add(title)
        out.append({'id': gid, 'title': title, 'icon': group_icon(r['grp']), 'n': r['n'], 'src': names[r['src']] if len(srcs) > 1 else ''})
    if len(srcs) > 1:                           # what is in two playlists counts once, as "all" shows it
        shown = {g['id'] for g in out}
        total = len({r['url'] for r in store.rows('SELECT url, src, grp FROM channels') if '%s|%s' % (r['src'], r['grp']) in shown})
    here = {r['key'] for r in store.rows('SELECT key FROM channels WHERE key IN (%s)' % store.marks(user['favs'] + user['recent']), user['favs'] + user['recent'])}
    lead = [{'id': 'favs', 'title': c.T(30100), 'icon': ICON % 'star', 'star': '1', 'n': sum(k in here for k in user['favs']), 'src': ''},
            {'id': 'recent', 'title': c.T(30102), 'icon': ICON % 'history', 'n': sum(k in here for k in user['recent']), 'src': ''},
            {'id': 'all', 'title': c.T(30407), 'icon': ICON % 'grid', 'n': total, 'src': ''}]
    lands = by_country() if user['by'] == 'cc' else []
    if lands:
        return lead + [{'id': SWITCH, 'title': c.T(30472), 'icon': ICON % 'list', 'n': 0, 'src': ''}] + arrange(lands, user['order'].get('lands'), 'id')
    if any(c.country(r['tvg_id']) in COUNTRIES for r in store.rows("SELECT DISTINCT tvg_id FROM channels WHERE tvg_id LIKE '%.%'")):
        lead.append({'id': SWITCH, 'title': c.T(30471), 'icon': ICON % 'globe', 'n': 0, 'src': ''})
    return lead + arrange(out, user['order'].get('groups'), 'id')


def arrange(found, moved, key='key'):
    """The places somebody chose for a few of them; the rest keep the list's own order around those."""
    if not moved:
        return found
    out = [x for x in found if x[key] not in moved]
    for x in sorted((x for x in found if x[key] in moved), key=lambda x: moved[x[key]]):
        out.insert(moved[x[key]], x)
    return out


def channels(gid, query=''):
    found = _channels(gid, query)
    if gid in ('favs', 'recent', 'search'):
        return found
    if c.flag('hide_off', False):
        found = [ch for ch in found if not store.off(ch['key'])]
    return arrange(found, store.user()['order'].get(gid))


def _channels(gid, query=''):
    if gid == 'favs':
        return in_order(store.user()['favs'])
    if gid == 'recent':
        return in_order(store.user()['recent'])
    if gid == 'search':
        n = c.norm(query).strip()
        if not n:
            return []
        shown = visible()
        by_name = [ch for ch in shown if n in c.norm(ch['name']) or (n.isdigit() and str(number(ch)) == n)]
        # then the channels with a show by that name, now or in the next day
        now, have = time.time(), {ch['key'] for ch in by_name}
        eids = {r['eid'] for r in store.rows('SELECT DISTINCT eid FROM epg WHERE stop>? AND start<? AND instr(norm(title), ?)>0', (now, now + 86400, n))}
        return by_name + [ch for ch in shown if ch['eid'] in eids and ch['key'] not in have]
    if gid == 'all' or '|' not in gid:
        return guided_first(visible())
    src, grp = gid.split('|', 1)
    if src == 'cc':
        return guided_first([ch for ch in visible() if land(ch) == grp])
    return guided_first(visible(src, grp))


def guided_first(found):
    """Public lists have a guide for some channels only: those lead, the rest follow in the list's own order."""
    have = sum(1 for ch in found if ch['eid'])
    if not have or have * 2 > len(found) or not c.flag('guide_first', True):
        return found
    return sorted(found, key=lambda ch: not ch['eid'])


def number(ch):
    return ch['chno'] or ch['idx'] + 1


def quality(ch):
    """From the picture itself once it has played, else from the name."""
    h = store.health().get(ch['key'], {}).get('h', 0)
    if h:
        return '4K' if h > 1440 else 'FHD' if h > 800 else 'HD' if h > 650 else 'SD'
    return {4: '4K', 3: 'FHD', 2: 'HD', 0: 'SD'}.get(c.quality(ch['name']), '')


def catchup(ch, start):
    from resources.lib import catchup as cu
    return cu.available(ch['cu_type'], ch['cu_days'], start)


class Guide:
    """Programmes of the channels on screen, read once per channel and kept."""
    PAD = 6 * 3600

    def __init__(self):
        self.lock = threading.Lock()
        self.con = sqlite3.connect(c.profile('library.db'), timeout=20, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.kept = {}

    def close(self):
        with self.lock:
            self.con.close()

    def forget(self):
        self.kept = {}

    def shows(self, ch, start, stop):
        """Every programme of a channel that touches the time asked for, in order."""
        if not ch.get('eid'):
            return []
        old = self.kept.get(ch['key'])
        if not old or start < old[0] or stop > old[1]:
            a, b = (min(start - self.PAD, old[0]), max(stop + self.PAD, old[1])) if old else (start - self.PAD, stop + self.PAD)
            shift = store.shift_seconds() + (ch.get('shift') or 0) * 60
            with self.lock:
                try:
                    found = [store.moved(dict(r), shift) for r in self.con.execute(
                        'SELECT * FROM epg WHERE eid=? AND stop>? AND start<? ORDER BY start', (ch['eid'], a - shift, b - shift))]
                except sqlite3.Error as e:
                    c.warn('guide: %r' % e)
                    return []
            clean, last = [], 0
            for p in found:                     # some guides list shows that overlap: the later one gives way
                if p['start'] < last:
                    if p['stop'] - last < 300:
                        continue
                    p['start'] = last
                last = p['stop']
                clean.append(p)
            if len(self.kept) > 600:
                self.kept = {}
            old = self.kept[ch['key']] = (a, b, clean)
        return [p for p in old[2] if p['stop'] > start and p['start'] < stop]

    def at(self, ch, when):
        found = self.shows(ch, when, when + 43200)
        on = found[0] if found and found[0]['start'] <= when else None
        after = found[1:2] if on else found[:1]
        return on, after[0] if after else None

    def blocks(self, ch, start, stop):
        """The row as it is drawn: programmes, with something to stand on where the guide says nothing."""
        out, at = [], start
        for p in self.shows(ch, start, stop):
            if p['start'] - at > 60:
                out += self._gap(at, p['start'], True)
            out.append(p)
            at = p['stop']
        return out + (self._gap(at, stop) if stop - at > 60 else [])

    @staticmethod
    def _gap(a, b, closed=False):
        out = []
        while a < b:
            end = min(b, (int(a) // 7200 + 1) * 7200)
            if closed and b - end < 1800:        # no sliver before the next show
                end = b
            out.append({'start': int(a), 'stop': int(end), 'title': '', 'sub': '', 'descr': '', 'cat': '', 'icon': '', 'gap': True})
            a = end
        return out


_NEW = re.compile(r'\s*[\[(]\s*(new|live)\s*[\])]\s*$|^\s*[\[(]?\s*(new|live)\s*[\])]?\s*[:|\-–]\s*|ᴺᵉʷ|ᴸᶦᵛᵉ', re.I)


def tidy(title):
    """(title without its (New) / Live: mark, 'new' | 'live' | '')"""
    m = _NEW.search(title or '')
    if not m:
        return title, ''
    rest = (title[:m.start()] + title[m.end():]).strip()
    word = (m.group(1) or m.group(2) or ('new' if 'ᴺ' in m.group(0) else 'live')).lower()
    return (rest, word) if rest else (title, '')
