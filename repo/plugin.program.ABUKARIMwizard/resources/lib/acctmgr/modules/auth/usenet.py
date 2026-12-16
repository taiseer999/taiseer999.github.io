# -*- coding: utf-8 -*-
"""Usenet for the built-in Account Manager: one NNTP provider (news server
login) and the Newznab indexers (NZBGeek, NZBFinder, DrunkenSlug ... or a
Prowlarr's Newznab feed), entered once, checked live, then pushed by
sync/usenet_sync.py to AB Tools (Search All: Usenet) and Dex Hub.

Kept in the wizard's settings as JSON:
  usenet.provider  {"host", "port", "ssl", "user", "password", "conns"}
  usenet.indexers  [{"name", "url", "key"}]      url always ends with /api
"""
import os
import re
import ssl
import json
import socket
import urllib.error
import urllib.parse
import urllib.request

import xbmc
import xbmcgui

from acctmgr.modules import control
from acctmgr.modules import log_utils

joinPath = os.path.join
nzb_icon = joinPath(control.iconsPath(), 'usenet.png')
ADDON_NAME = 'Usenet'
TIMEOUT = 20
SETTING_KEYS = ('usenet.provider', 'usenet.indexers')


def master():
    """(provider dict or {}, [indexers])."""
    try:
        prov = json.loads(control.setting('usenet.provider') or '{}')
    except Exception:
        prov = {}
    try:
        idxs = json.loads(control.setting('usenet.indexers') or '[]')
    except Exception:
        idxs = []
    return (prov if isinstance(prov, dict) and prov.get('host') else {},
            [i for i in idxs if isinstance(i, dict) and i.get('url')])


def authorized():
    prov, idxs = master()
    return bool(prov or idxs)


def _save(prov=None, idxs=None):
    if prov is not None:
        control.setSetting('usenet.provider', json.dumps(prov) if prov else '')
    if idxs is not None:
        control.setSetting('usenet.indexers', json.dumps(idxs) if idxs else '')


def api_url(text):
    u = (text or '').strip()
    if u and not re.match(r'^https?://', u, re.I):
        u = 'https://' + u
    u = u.rstrip('/')
    if u and not re.search(r'/api$', u):
        u += '/api'
    return u


# ------------------------------------------------------------------ checks
def check_nntp(host, port, use_ssl, user, password):
    """(ok, message). Greeting 200/201, AUTHINFO USER 381 (or 281), AUTHINFO PASS 281."""
    sock = None
    try:
        sock = socket.create_connection((host, int(port)), timeout=TIMEOUT)
        if use_ssl:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
        f = sock.makefile('rb')

        def line():
            return f.readline().decode('utf-8', 'ignore').strip()

        def send(cmd):
            sock.sendall((cmd + '\r\n').encode('utf-8'))
            return line()

        hello = line()
        if not hello[:3] in ('200', '201'):
            return False, 'The server answered: %s' % (hello or 'nothing')
        if user:
            ans = send('AUTHINFO USER %s' % user)
            if ans[:3] == '381':
                ans = send('AUTHINFO PASS %s' % password)
            if ans[:3] != '281':
                return False, 'Login rejected (%s)' % ans[:3]
        try:
            send('QUIT')
        except Exception:
            pass
        return True, 'Login works'
    except ssl.SSLError:
        return False, 'SSL failed - check the port (563 is SSL, 119 is not)'
    except Exception as e:
        log_utils.error('NNTP check failed: %s' % e)
        return False, 'Could not reach %s:%s' % (host, port)
    finally:
        try:
            if sock:
                sock.close()
        except Exception:
            pass


def check_indexer(url, key):
    """(ok, message, reachable)."""
    q = urllib.parse.urlencode({'t': 'caps', 'apikey': key})
    try:
        req = urllib.request.Request('%s?%s' % (url, q), headers={'User-Agent': 'AB Wizard (Kodi)'})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            body = r.read(200000).decode('utf-8', 'ignore')
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, 'API key rejected', True
        return False, 'Server error %s' % e.code, False
    except Exception:
        return False, 'Could not reach the indexer', False
    m = re.search(r'<error[^>]*code="(\d+)"[^>]*description="([^"]*)"', body)
    if m:
        return False, 'Indexer says: %s' % m.group(2), True
    if '<caps' not in body:
        return False, 'That is not a Newznab API (try the address that ends with /api)', True
    return True, 'Indexer works', True


# ------------------------------------------------------------------ UI
class Usenet:

    def _notify(self, message):
        control.notification(ADDON_NAME, message, icon=nzb_icon)

    def _kb(self, heading, default='', hidden=False):
        kb = xbmc.Keyboard(default, heading, hidden)
        kb.doModal()
        if not kb.isConfirmed():
            return None
        return (kb.getText() or '').strip()

    def _long_entry(self, label, current):
        """Phone entry when possible (keys are long), else the remote keyboard."""
        try:
            from acctmgr.modules.auth.remote_entry import RemoteKeyEntry
            if RemoteKeyEntry.available():
                pick = xbmcgui.Dialog().select('%s - how to enter it?' % label,
                                               ['Paste from my phone', 'Type with the remote'])
                if pick < 0:
                    return None
                if pick == 0:
                    res = RemoteKeyEntry(label, lambda v: (bool(v.strip()), 'Empty', None), icon=nzb_icon,
                                         field_label=label).run()
                    if res:
                        return (res.get('value') or '').strip()
        except Exception as e:
            log_utils.error('Usenet phone entry failed: %s' % e)
        return self._kb(label, current)

    def auth(self):
        """Provider / indexers menu. True when anything changed."""
        changed = False
        while True:
            prov, idxs = master()
            rows = ['News server (provider)   [%s]' % (prov.get('host') or 'not set')]
            rows += ['Indexer: %s   [%s]' % (i.get('name') or i['url'], urllib.parse.urlsplit(i['url']).hostname or '')
                     for i in idxs]
            rows += ['Add an indexer', '[B]Done[/B]']
            pick = xbmcgui.Dialog().select('Usenet', rows)
            if pick < 0 or pick == len(rows) - 1:
                break
            if pick == 0:
                changed = self._edit_provider(prov) or changed
            elif pick == len(rows) - 2:
                changed = self._edit_indexer(None) or changed
            else:
                changed = self._edit_indexer(pick - 1) or changed
        return changed

    def _edit_provider(self, prov):
        if prov:
            act = xbmcgui.Dialog().select(prov['host'], ['Change', 'Remove'])
            if act < 0:
                return False
            if act == 1:
                from acctmgr.modules.sync import usenet_sync
                usenet_sync.Auth().revoke_parts(provider=prov)
                _save(prov={})
                self._notify('News server removed')
                return True
        host = self._kb('News server address (e.g. news.eweka.nl)', prov.get('host', ''))
        if not host:
            return False
        host = re.sub(r'^\w+://', '', host).strip().strip('/')
        use_ssl = xbmcgui.Dialog().yesno(ADDON_NAME, 'Use SSL (port 563)?', nolabel='No (119)', yeslabel='Yes (563)')
        port = self._kb('Port', str(prov.get('port') or (563 if use_ssl else 119)))
        if not port or not port.isdigit():
            return False
        user = self._kb('Username', prov.get('user', ''))
        if user is None:
            return False
        password = self._kb('Password', '', hidden=True) if user else ''
        if user and not password:
            return False
        conns = self._kb('Connections (your plan allows how many?)', str(prov.get('conns') or 20))
        conns = int(conns) if conns and conns.isdigit() else 20
        progress = xbmcgui.DialogProgress()
        progress.create(ADDON_NAME, 'Checking %s ...' % host)
        try:
            ok, msg = check_nntp(host, int(port), use_ssl, user, password)
        finally:
            progress.close()
        if not ok:
            xbmcgui.Dialog().ok(ADDON_NAME, msg)
            return False
        _save(prov={'host': host, 'port': int(port), 'ssl': bool(use_ssl), 'user': user,
                    'password': password, 'conns': max(1, min(100, conns))})
        self._notify('%s: %s' % (host, msg))
        return True

    def _edit_indexer(self, index):
        prov, idxs = master()
        cur = idxs[index] if index is not None else {}
        if cur:
            act = xbmcgui.Dialog().select(cur.get('name') or cur['url'], ['Change the API key', 'Remove'])
            if act < 0:
                return False
            if act == 1:
                from acctmgr.modules.sync import usenet_sync
                usenet_sync.Auth().revoke_parts(indexers=[cur])
                del idxs[index]
                _save(idxs=idxs)
                self._notify('Indexer removed')
                return True
            url = cur['url']
            name = cur.get('name') or ''
        else:
            url = self._kb('Indexer API address (e.g. https://api.nzbgeek.info)', 'https://')
            if not url or url in ('https://', 'http://'):
                return False
            url = api_url(url)
            name = self._kb('Name for it', (urllib.parse.urlsplit(url).hostname or '').replace('api.', '')) or ''
        key = self._long_entry('%s API key' % (name or 'Indexer'), cur.get('key', ''))
        if not key:
            return False
        progress = xbmcgui.DialogProgress()
        progress.create(ADDON_NAME, 'Checking %s ...' % (name or url))
        try:
            ok, msg, reachable = check_indexer(url, key)
        finally:
            progress.close()
        if not ok:
            if reachable or not control.yesnoDialog('%s.\nSave it anyway?' % msg, ADDON_NAME, 'No', 'Yes'):
                if reachable:
                    xbmcgui.Dialog().ok(ADDON_NAME, msg)
                return False
            msg = 'Saved without checking'
        row = {'name': name or (urllib.parse.urlsplit(url).hostname or 'Newznab'), 'url': url, 'key': key}
        if index is not None:
            idxs[index] = row
        else:
            idxs = [i for i in idxs if i['url'].rstrip('/') != url.rstrip('/')] + [row]
        _save(idxs=idxs)
        self._notify('%s: %s' % (row['name'], msg))
        return True

    def revoke_am(self):
        for k in SETTING_KEYS:
            control.setSetting(k, '')
