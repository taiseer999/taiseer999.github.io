# -*- coding: utf-8 -*-
"""Push the Usenet login (news server + Newznab indexers) saved in the
Account Manager to:

  AB Tools  (plugin.program.abukarimtools)  addon_data/.../usenet.json
            providers [{name, host, port, ssl, user, pass, conns}],
            indexers  [{name, url, key}]      - Search All: Usenet, NZB server
  Dex Hub   (plugin.video.dexhub)           addon_data/.../usenet.json
            providers [{host, port, ssl, user, password, connections}],
            indexers  [{name, url, key}]      - via dexhub_sync

The server is matched by host, an indexer by its address: entries the
wizard does not hold stay as they are. Revoke removes an entry only while it
still holds the wizard's login.
"""
import os
import json

import xbmc
import xbmcvfs

from acctmgr.modules import log_utils
from acctmgr.modules.auth import usenet
from acctmgr.modules.sync import dexhub_sync

ABT = 'plugin.program.abukarimtools'
SUPPORTED = (('AB Tools (Search All)', ABT), ('Dex Hub', dexhub_sync.DEX))


def installed(addon_id):
    return xbmcvfs.exists(xbmcvfs.translatePath('special://home/addons/%s/' % addon_id))


def _abt_path():
    return xbmcvfs.translatePath('special://profile/addon_data/%s/usenet.json' % ABT)


def _abt_read():
    try:
        with open(_abt_path(), 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _abt_write(data):
    path = _abt_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def _abt_row(prov):
    return {'name': prov['host'], 'host': prov['host'], 'port': int(prov.get('port') or 563),
            'ssl': bool(prov.get('ssl', True)), 'user': prov.get('user') or '',
            'pass': prov.get('password') or '', 'conns': max(1, min(50, int(prov.get('conns') or 20)))}


def _same_host(a, b):
    return str(a or '').lower() == str(b or '').lower()


def _same_url(a, b):
    """https://api.nzbgeek.info and https://api.nzbgeek.info/api are one indexer."""
    return usenet.api_url(a).lower() == usenet.api_url(b).lower()


def _abt_push(prov, idxs):
    data = _abt_read()
    provs = [p for p in (data.get('providers') or []) if isinstance(p, dict)]
    rows = [i for i in (data.get('indexers') or []) if isinstance(i, dict)]
    changed = False
    if prov:
        row = _abt_row(prov)
        old = next((p for p in provs if _same_host(p.get('host'), row['host'])), None)
        if not old or any(old.get(k) != v for k, v in row.items() if k != 'name'):
            provs = [dict(old or {}, **row)] + [p for p in provs if not _same_host(p.get('host'), row['host'])]
            changed = True
    for idx in idxs:
        old = next((i for i in rows if _same_url(i.get('url'), idx['url'])), None)
        if old is None:
            rows.append({'name': idx.get('name') or '', 'url': idx['url'], 'key': idx['key']})
            changed = True
        elif old.get('key') != idx['key']:
            old['key'] = idx['key']
            changed = True
    if changed:
        data['providers'], data['indexers'] = provs, rows
        _abt_write(data)


def _abt_revoke(prov, idxs):
    data = _abt_read()
    if not data:
        return
    provs = [p for p in (data.get('providers') or []) if isinstance(p, dict)
             and not (prov and _same_host(p.get('host'), prov.get('host'))
                      and (p.get('pass') or '') == (prov.get('password') or ''))]
    rows = [i for i in (data.get('indexers') or []) if isinstance(i, dict)
            and not any(_same_url(i.get('url'), x['url']) and i.get('key') == x['key'] for x in idxs)]
    if len(provs) != len(data.get('providers') or []) or len(rows) != len(data.get('indexers') or []):
        data['providers'], data['indexers'] = provs, rows
        _abt_write(data)


def _abt_ok(prov, idxs):
    data = _abt_read()
    ok = True
    if prov:
        ok = any(_same_host(p.get('host'), prov['host']) and (p.get('pass') or '') == (prov.get('password') or '')
                 for p in data.get('providers') or [] if isinstance(p, dict))
    for idx in idxs:
        ok = ok and any(_same_url(i.get('url'), idx['url']) and i.get('key') == idx['key']
                        for i in data.get('indexers') or [] if isinstance(i, dict))
    return ok


class Auth:

    def usenet_auth(self):
        prov, idxs = usenet.master()
        if not (prov or idxs):
            return
        if installed(ABT):
            try:
                _abt_push(prov, idxs)
            except Exception as e:
                log_utils.error('AB Tools Usenet sync failed: %s' % e)
        dexhub_sync.push_usenet(prov, idxs)

    def revoke_parts(self, provider=None, indexers=None):
        """Remove one server / some indexers (they are leaving the wizard)."""
        if installed(ABT):
            try:
                _abt_revoke(provider or {}, indexers or [])
            except Exception as e:
                log_utils.error('AB Tools Usenet revoke failed: %s' % e)
        dexhub_sync.revoke_usenet(provider or {}, indexers or [])

    def usenet_revoke(self):
        prov, idxs = usenet.master()
        self.revoke_parts(prov, idxs)

    def status_lines(self):
        prov, idxs = usenet.master()
        lines = ['[B]News server:[/B]  %s' % (('%s:%s%s' % (prov['host'], prov.get('port'), ' SSL' if prov.get('ssl') else ''))
                                           if prov else '-'),
                 '[B]Indexers:[/B]  %s' % (', '.join(i.get('name') or i['url'] for i in idxs) or '-'), '']
        for label, addon_id in SUPPORTED:
            if not installed(addon_id):
                lines.append('%s:  [COLOR FF8F9BA6]not installed[/COLOR]' % label)
                continue
            try:
                ok = _abt_ok(prov, idxs) if addon_id == ABT else dexhub_sync.usenet_status(prov, idxs)
            except Exception:
                ok = False
            lines.append('%s:  %s' % (label, '[COLOR FF3FD17A]synced[/COLOR]' if ok
                                      else '[COLOR FFE05252]not synced[/COLOR]'))
        return '\n'.join(lines)
