# -*- coding: utf-8 -*-
"""AB Wizard 4.3.4 - the Account Viewer as one dialog (abk_acctview.xml).

The old viewer was a Kodi file list in Programs: "Name - Authorized" rows,
"Open Name Settings" rows in blue and dashed separators. The same menus
(gui/menu.py) now fill a list that is shown as cards: the add-on's icon and
name, a status pill (green / red / grey), OK opens its settings, the context
menu offers its other actions (e.g. Change Scraper Package).

The text overviews (subtitles, AI servers, Usenet, Dex Hub) use the same
dialog: their "Name:  [COLOR ..]state[/COLOR]" lines become cards.
"""
import os
import re
import threading
from urllib.parse import quote_plus

import xbmc
import xbmcgui
import xbmcaddon
import xbmcvfs

from acctvwr.common import directory

WIZARD = 'plugin.program.ABUKARIMwizard'
XML = 'abk_acctview.xml'
LIST = 100
ACTION_CONTEXT = (117, 101)          # context menu, right mouse
ACTION_BACK = (9, 10, 92, 216, 247, 257, 275, 61467, 61448)

_TAG = re.compile(r'\[/?(?:COLOR[^\]]*|B|I|UPPERCASE|LOWERCASE)\]', re.I)

# mode -> (title, icon in resources/media/icons)
SERVICES = {
    'trakt': ('Trakt', 'svc_trakt.png'),
    'mdblist': ('MDBList', 'svc_mdblist.png'),
    'realdebrid': ('Real-Debrid', 'svc_realdebrid.png'),
    'premiumize': ('Premiumize', 'svc_premiumize.png'),
    'alldebrid': ('AllDebrid', 'svc_alldebrid.png'),
    'torbox': ('TorBox', 'svc_torbox.png'),
    'easydebrid': ('Easy Debrid', 'svc_easydebrid.png'),
    'offcloud': ('OffCloud', 'svc_offcloud.png'),
    'easynews': ('Easynews', 'svc_easynews.png'),
    'aiostreams': ('AIOStreams', 'svc_aiostreams.png'),
    'extscrapers': (None, 'accounts.png'),           # title: string 30446
}


def _addon():
    return xbmcaddon.Addon(WIZARD)


def S(sid):
    try:
        return _addon().getLocalizedString(sid) or ''
    except Exception:
        return ''


def _path():
    return xbmcvfs.translatePath(_addon().getAddonInfo('path'))


def _icon(name):
    return os.path.join(_path(), 'resources', 'media', 'icons', name)


def plain(text):
    return _TAG.sub('', str(text or '')).strip()


# ------------------------------------------------------------------ states
_OK_WORDS = ('authorized', 'synced', 'linked', 'added', 'set')


def _state_of(colored, text):
    """'ok' | 'no' | 'na' from the colour the menus used (or the words)."""
    low = (colored or '').lower()
    t = text.lower()
    if 'springgreen' in low or '3fd17a' in low:
        return 'ok'
    if 'red' in low or 'e05252' in low:
        return 'no'
    if '8f9ba6' in low or 'grey' in low or 'gray' in low:
        return 'na'
    if t.startswith('not ') or t.startswith('no '):
        return 'no'
    return 'ok' if any(w in t for w in _OK_WORDS) else 'na'


def _status_word(state, text):
    t = text.strip().lower()
    if t in ('authorized', 'synced', 'linked'):
        return S(30405) or text
    if t == 'not authorized':
        return S(30407) or text
    if t in ('not synced', 'not linked', 'not added'):
        return S(30443) or text
    if t == 'not installed':
        return S(30442) or text
    if t in ('-', 'not set'):
        return S(30447) or text
    if t == 'set':
        return S(30448) or text
    if t == 'added':
        return S(30405) or text
    if t == 'not in the wizard':
        return S(30449) or text
    return text


PILL_MAX = 20


def _with_short_status(card):
    """A long status ("no key for it yet (Gemini, Groq ...)") goes to the second
    line; the pill keeps a short word."""
    text = card['status']
    if len(text) <= PILL_MAX:
        return card
    short = text.split('(')[0].strip()
    if len(short) > PILL_MAX or not short:
        short = {'ok': S(30405), 'no': S(30443)}.get(card['state'], '-')
    card['detail'] = text
    card['status'] = short
    return card


# ------------------------------------------------------------------ rows from gui/menu.py
def _menu_rows(mode):
    from acctvwr.gui import menu
    fn = {
        'trakt': menu.trakt_menu, 'mdblist': menu.mdblist_menu, 'realdebrid': menu.debrid_menu,
        'premiumize': menu.premiumize_menu, 'alldebrid': menu.alldebrid_menu, 'torbox': menu.torbox_menu,
        'easydebrid': menu.easydebrid_menu, 'offcloud': menu.offcloud_menu, 'easynews': menu.easynews_menu,
        'aiostreams': menu.aiostreams_menu, 'extscrapers': menu.ext_menu,
    }.get(mode)
    if fn is None:
        return [], ''
    directory.CAPTURE = []
    try:
        fn()
        raw = list(directory.CAPTURE)
    finally:
        directory.CAPTURE = None

    cards, info, cur = [], '', None
    for r in raw:
        if r.get('sep'):
            cur = None
            continue
        params = r.get('params') or {}
        label = r.get('display') or ''
        pmode = params.get('mode', '')
        if pmode == 'aiostreams' and not cards:          # the server line above the cards
            info = plain(label)
            continue
        if not pmode and ' - ' in plain(label):
            name, _sep, rest = label.partition(' - ')
            text = plain(rest)
            state = _state_of(rest, text)
            cur = _with_short_status({'name': plain(name), 'status': _status_word(state, text), 'state': state,
                                      'icon': r.get('icon') or '', 'actions': []})
            cards.append(cur)
            continue
        if pmode and cur is not None:
            url = 'RunPlugin(plugin://%s/?avmode=%s&name=%s)' % (WIZARD, pmode, quote_plus(params.get('name', '')))
            cur['actions'].append((plain(label), url))
    return cards, info


# ------------------------------------------------------------------ rows from status_lines()
# add-on names the status_lines() use -> add-on id (for its icon)
_ADDON_OF = {
    'AI Search': 'plugin.video.aisearch', 'Najd Smart Subtitles': 'service.subtitles.najdsmart',
    'a4kSubtitles': 'service.subtitles.a4ksubtitles', 'TMDbHelper - Gemini': 'script.module.tmdbhelper.sync.gemini',
    'SubDL.com': 'service.subtitles.subdl-com', 'Dex Hub': 'plugin.video.dexhub',
    'AB Tools (Search All)': 'plugin.program.abukarimtools', 'AIOStreams': 'plugin.video.aiostreams',
    'POV': 'plugin.video.pov', 'Red Light': 'plugin.video.redlight', 'AB Scrapers': 'script.module.abscrapers',
}


def _addon_icon(name, default):
    aid = _ADDON_OF.get(name)
    if not aid:
        return default
    try:
        icon = xbmcaddon.Addon(aid).getAddonInfo('icon')
        return icon or default
    except Exception:
        return default


def _line_rows(text, default_icon):
    cards, info = [], []
    for line in (text or '').split('\n'):
        if not line.strip():
            continue
        if '[COLOR' in line and ':' in line:
            name, colored = line.split(':', 1)
            name = plain(name)
            text_ = plain(colored)
            state = _state_of(colored, text_)
            cards.append(_with_short_status({'name': name, 'status': _status_word(state, text_), 'state': state,
                                             'icon': _addon_icon(name, default_icon), 'actions': []}))
        elif ':' in plain(line):                         # "SubDL API key:  set" - facts, not section titles
            info.append(plain(line))
    return cards, '   ·   '.join(i for i in info if i)


# ------------------------------------------------------------------ dialog
class ViewerDialog(xbmcgui.WindowXMLDialog):

    def __init__(self, *args, **kwargs):
        self.title = kwargs.get('title', '')
        self.icon = kwargs.get('icon', '')
        self.loader = kwargs.get('loader')
        self.cards = []
        self.info = ''

    def onInit(self):
        self.setProperty('title', self.title)
        self.setProperty('icon', self.icon)
        self.setProperty('empty', S(30444))
        self._fill()

    def _fill(self):
        try:
            self.cards, self.info = self.loader()
        except Exception as e:
            xbmc.log('[AB Wizard] Account Viewer: %s' % e, xbmc.LOGERROR)
            self.cards, self.info = [], ''
        ok = sum(1 for c in self.cards if c['state'] == 'ok')
        self.setProperty('count', ('%d / %d' % (ok, len(self.cards))) if self.cards else '')
        sub = (S(30440) % (ok, len(self.cards))) if self.cards else ''
        if self.info:
            sub = ('%s   ·   %s' % (self.info, sub)) if sub else self.info
        self.setProperty('subtitle', sub)
        has_actions = any(c['actions'] for c in self.cards)
        self.setProperty('hint', S(30441) if has_actions else S(30445))
        lst = self.getControl(LIST)
        pos = max(0, lst.getSelectedPosition())
        lst.reset()
        items = []
        for c in self.cards:
            li = xbmcgui.ListItem(c['name'])
            li.setLabel2(c.get('detail') or (c['actions'][-1][0] if c['actions'] else ''))
            li.setArt({'icon': c['icon'] or self.icon, 'thumb': c['icon'] or self.icon})
            li.setProperty('status', c['status'])
            li.setProperty('state', c['state'])
            items.append(li)
        lst.addItems(items)
        if items:
            lst.selectItem(min(pos, len(items) - 1))
        self.setFocusId(LIST)

    def _card(self):
        try:
            pos = self.getControl(LIST).getSelectedPosition()
            return self.cards[pos] if 0 <= pos < len(self.cards) else None
        except Exception:
            return None

    def _run(self, builtin):
        xbmc.executebuiltin(builtin)

        def _refresh():
            mon = xbmc.Monitor()
            mon.waitForAbort(1.0)
            busy = 'Window.IsActive(addonsettings) | Window.IsActive(selectdialog) | ' \
                   'Window.IsActive(yesnodialog) | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel)'
            for _ in range(600):
                if not xbmc.getCondVisibility(busy) or mon.waitForAbort(0.5):
                    break
            try:
                self._fill()
            except Exception:
                pass
        threading.Thread(target=_refresh, daemon=True).start()

    def onClick(self, control_id):
        if control_id != LIST:
            return
        card = self._card()
        if card and card['actions']:
            # the settings action is the last one each card lists
            self._run(card['actions'][-1][1])

    def onAction(self, action):
        aid = action.getId()
        if aid in ACTION_BACK:
            self.close()
            return
        if aid in ACTION_CONTEXT:
            card = self._card()
            if card and card['actions']:
                pick = xbmcgui.Dialog().contextmenu([a[0] for a in card['actions']])
                if pick >= 0:
                    self._run(card['actions'][pick][1])


def _open(title, icon, loader):
    win = ViewerDialog(XML, _path(), 'Default', '1080i', title=title, icon=icon, loader=loader)
    win.doModal()
    del win


def show(mode):
    """The add-ons of one account (gui/menu.py)."""
    title, icon = SERVICES.get(mode, (mode, 'accounts.png'))
    _open(title or S(30446), _icon(icon), lambda: _menu_rows(mode))


def show_lines(title, icon_name, text_func):
    """An overview made of status_lines() text."""
    icon = icon_name if os.path.isabs(icon_name or '') else _icon(icon_name)
    _open(title, icon, lambda: _line_rows(text_func(), icon))
