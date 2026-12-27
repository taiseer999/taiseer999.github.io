# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the add-on keeps: library.db (can always be downloaded again) and user.json (yours)."""
import contextlib
import json
import os
import sqlite3
import threading
import time
import uuid

from resources.lib import common as c

SCHEMA = '''
CREATE TABLE IF NOT EXISTS channels(key TEXT PRIMARY KEY, src TEXT, idx INT, name TEXT, base TEXT, tvg_id TEXT,
  tvg_name TEXT, logo TEXT, grp TEXT, chno INT, url TEXT, headers TEXT, props TEXT, cu_type TEXT, cu_src TEXT,
  cu_days INT, cu_corr REAL, shift INT, eid TEXT);
CREATE INDEX IF NOT EXISTS ch_grp ON channels(src, grp);
CREATE INDEX IF NOT EXISTS ch_base ON channels(base);
CREATE INDEX IF NOT EXISTS ch_eid ON channels(eid);
CREATE TABLE IF NOT EXISTS guide_ch(eid TEXT PRIMARY KEY, guide TEXT, id TEXT, base TEXT, icon TEXT);
CREATE TABLE IF NOT EXISTS epg(eid TEXT, start INT, stop INT, title TEXT, sub TEXT, descr TEXT, cat TEXT, icon TEXT,
  PRIMARY KEY(eid, start)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS epg_time ON epg(start, stop);
CREATE TABLE IF NOT EXISTS vod(src TEXT, kind TEXT, id TEXT, name TEXT, norm TEXT, icon TEXT, cat TEXT, ext TEXT,
  tmdb TEXT, year INT, rating REAL, added INT, plot TEXT, url TEXT, PRIMARY KEY(src, kind, id));
CREATE INDEX IF NOT EXISTS vod_cat ON vod(kind, src, cat);
CREATE INDEX IF NOT EXISTS vod_added ON vod(kind, added);
CREATE INDEX IF NOT EXISTS vod_tmdb ON vod(kind, tmdb);
CREATE TABLE IF NOT EXISTS vod_cats(src TEXT, kind TEXT, id TEXT, name TEXT, ord INT, PRIMARY KEY(src, kind, id));
'''


_made = []


@contextlib.contextmanager
def db():
    where = c.profile('library.db')
    if not os.path.exists(where):
        _made.clear()
    con = sqlite3.connect(where, timeout=30)
    try:
        con.row_factory = sqlite3.Row
        con.create_function('norm', 1, c.norm, deterministic=True)
        con.execute('PRAGMA synchronous=NORMAL')
        if not _made:                  # once for each start of the add-on is enough
            con.execute('PRAGMA journal_mode=WAL')
            con.executescript(SCHEMA)
            _made.append(1)
        yield con
        con.commit()
    finally:
        con.close()


def shrink():
    """A guide that is read again leaves the room of the old one empty in the file, and the file never gets smaller by
    itself. Only when most of it is empty: it takes some seconds."""
    with db() as con:
        size, pages, free = (con.execute('PRAGMA ' + x).fetchone()[0] for x in ('page_size', 'page_count', 'freelist_count'))
    if free * size < 40 << 20 or free * 2 < pages:
        return False
    con = sqlite3.connect(c.profile('library.db'), timeout=10, isolation_level=None)
    try:
        con.execute('VACUUM')
        con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    except sqlite3.Error as e:                  # in use, or no room for the copy: next time
        c.log('shrink: %r' % e)
        return False
    finally:
        con.close()
    c.log('library.db: %d MB given back' % (free * size >> 20))
    return True


def read(con, sql, args=()):
    """[{column: value}], everything in one step. Python's sqlite lets go of the interpreter at each row, and all the
    add-ons in Kodi share one: next to two or three busy ones a list of 12,000 channels took minutes, row by row."""
    try:
        names = [d[0] for d in con.execute('SELECT * FROM (%s) LIMIT 0' % sql, args).description]
        if len({n.lower() for n in names}) == len(names) <= 60:
            whole = con.execute('SELECT json_group_array(json_array(%s)) FROM (%s)' % (','.join('"%s"' % n for n in names), sql), args).fetchone()[0]
            return [dict(zip(names, r)) for r in json.loads(whole)]
    except (sqlite3.Error, ValueError) as e:
        c.log('read row by row: %r' % e)
    return [dict(r) for r in con.execute(sql, args)]


def rows(sql, args=()):
    with db() as con:
        return [c.known(r) for r in read(con, sql, args)]


def channel(key):
    found = rows('SELECT * FROM channels WHERE key=?', (key,))
    return found[0] if found else None


def marks(items):
    return ','.join('?' * len(items))


# ---- sources ----------------------------------------------------------------

def sources():
    return c.read_json('sources.json', [])


def source(sid):
    return next((s for s in sources() if s['id'] == sid), None)


def save_source(src):
    src.setdefault('id', uuid.uuid4().hex[:8])
    everything = sources()
    for i, s in enumerate(everything):
        if s['id'] == src['id']:
            everything[i] = src
            break
    else:
        everything.append(src)
    c.write_json('sources.json', everything)
    return src


def drop_source(sid):
    c.write_json('sources.json', [s for s in sources() if s['id'] != sid])
    with db() as con:
        for table in ('channels', 'vod', 'vod_cats'):
            con.execute('DELETE FROM %s WHERE src=?' % table, (sid,))


# ---- your own things --------------------------------------------------------

EMPTY = {'favs': [], 'recent': [], 'hidden': [], 'reminders': [], 'teams': [], 'leagues': None, 'picks': {}, 'epg': {}, 'titles': [], 'by': '', 'order': {}}


def user():
    return {**json.loads(json.dumps(EMPTY)), **c.read_json('user.json', {})}


def save_user(data):
    c.write_json('user.json', data)


def toggle(name, value):
    data = user()
    if value in data[name]:
        data[name].remove(value)
        on = False
    else:
        data[name].append(value)
        on = True
    save_user(data)
    return on


def watched(key):
    data = user()
    data['recent'] = ([key] + [k for k in data['recent'] if k != key])[:30]
    save_user(data)


# ---- which channels work ----------------------------------------------------

OFF_FOR = 12 * 3600                             # public links come back: an old "off" says nothing
_health_lock = threading.RLock()
_health = {'at': 0, 'mark': None, 'data': {}}


def health():
    """{channel key: {'ok': when it last played, 'off': when it was last found off, 'h': height of its picture}}"""
    now = time.time()
    if now - _health['at'] > 1:
        try:
            mark = os.stat(c.profile('health.json')).st_mtime_ns
        except OSError:
            mark = 0
        if mark != _health['mark']:
            _health.update(mark=mark, data=c.read_json('health.json', {}))
        _health['at'] = now
    return _health['data']


def off(key):
    h = health().get(key)
    return bool(h and h.get('off', 0) > max(h.get('ok', 0), time.time() - OFF_FOR))


def seen(key, **what):
    seen_all({key: what})


def seen_all(found):
    """Only the service writes this."""
    with _health_lock:
        _health.update(at=0)
        data = dict(health())
        for key, what in found.items():
            data[key] = dict(data.get(key, {}), **what)
        if len(data) > 9000:
            data = dict(sorted(data.items(), key=lambda x: -max(x[1].get('ok', 0), x[1].get('off', 0)))[:7000])
        c.write_json('health.json', data)
        _health.update(at=0, mark=None)


def forgive(keys):
    with _health_lock:
        c.write_json('health.json', {k: ({x: y for x, y in v.items() if x != 'off'} if k in keys else v) for k, v in health().items()})
        _health.update(at=0, mark=None)


# ---- the guide --------------------------------------------------------------

def shift_seconds():
    return c.number('epg_shift', 0) * 1800


def now_next(channels, at=None):
    """{channel key: [programme on now, next one]} for a list of channels, in one search."""
    at = int(at or time.time())
    base = shift_seconds()
    by_eid = {}
    for ch in channels:
        if ch.get('eid'):
            by_eid.setdefault((ch['eid'], base + (ch.get('shift') or 0) * 60), []).append(ch['key'])
    out = {}
    with db() as con:
        for (eid, shift), keys in by_eid.items():
            found = [moved(dict(r), shift) for r in con.execute(
                'SELECT * FROM epg WHERE eid=? AND stop>? AND start<? ORDER BY start LIMIT 3',
                (eid, at - shift, at - shift + 43200))]
            on = found[0] if found and found[0]['start'] <= at else None
            after = found[1:2] if on else found[:1]
            for key in keys:
                out[key] = [on, after[0] if after else None]
    return out


def moved(p, shift):
    p['start'] += shift
    p['stop'] += shift
    return c.known(p)


def schedule(ch, start, stop):
    if not ch.get('eid'):
        return []
    shift = shift_seconds() + (ch.get('shift') or 0) * 60
    return [moved(p, shift) for p in rows('SELECT * FROM epg WHERE eid=? AND stop>? AND start<? ORDER BY start',
                                          (ch['eid'], start - shift, stop - shift))]
