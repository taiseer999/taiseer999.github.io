# -*- coding: utf-8 -*-
"""مِرقاب (Mirqab) - AI movie & TV search for Kodi.

Supports Gemini, OpenRouter, OpenAI, DeepSeek, and Grok with user-defined
priority failover, persistent search history, TMDB metadata resolution,
and playback via TMDb Helper.
"""
import sys
import os
import re
import json
import time
import math
import hashlib
import traceback
import threading
import socket
import random
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, wait as concurrent_wait, FIRST_COMPLETED

import xbmc
import xbmcgui
import xbmcplugin
import xbmcaddon
import xbmcvfs

# Some TV boxes have a broken IPv6 route: try IPv4 addresses first.
_orig_getaddrinfo = socket.getaddrinfo


def _ipv4_first(*args, **kwargs):
    res = _orig_getaddrinfo(*args, **kwargs)
    return sorted(res, key=lambda r: 0 if r[0] == socket.AF_INET else 1)


socket.getaddrinfo = _ipv4_first

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo('id')
HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 else -1
BASE_URL = sys.argv[0] if sys.argv else 'plugin://%s/' % ADDON_ID
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo('profile'))
NAME = 'مِرقاب'

PAGE_SIZE = 15
WORKERS = 16
GEMINI = 'https://generativelanguage.googleapis.com/v1beta'
TMDB = 'https://api.themoviedb.org/3'
IMG = 'https://image.tmdb.org/t/p/'
HELPER = 'plugin://plugin.video.themoviedb.helper/'

PATH = ADDON.getAddonInfo('path')
ICON = os.path.join(PATH, 'icon.png')
FANART = os.path.join(PATH, 'fanart.jpg')
MEDIA = os.path.join(PATH, 'resources', 'media')

SMART_DESC = 'أجب عن بضعة أسئلة قصيرة، ويقترح لك مِرقاب أعمالًا تناسبك.'
SEARCH_DESC = 'صِف الفيلم أو المسلسل الذي في بالك، ويجد لك مِرقاب العناوين المطابقة.'
HISTORY_DESC = 'يعرض عمليات البحث السابقة للوصول السريع للنتائج المحفوظة ومسح السجل.'
RECALL_DESC = 'اسم العمل غاب عن ذاكرتك؟ أجب عن أسئلة بسيطة عمّا تتذكره منه، ويبحث لك مِرقاب عنه.'
SETTINGS_DESC = 'أدخل مفاتيح الخدمة واضبط خيارات البحث.'

HISTORY_FILE = os.path.join(PROFILE, 'search_history.json')
try:
    CACHE_VER = ADDON.getAddonInfo('version')
except Exception:
    CACHE_VER = '0'
FAV_FLAG_FILE = os.path.join(PROFILE, '.fav_added')

PROVIDERS = ('gemini', 'groq', 'cerebras', 'openrouter', 'openai', 'deepseek', 'grok')
OLD_DEFAULT_ORDER = 'gemini,openrouter,openai,deepseek,grok'
NEW_DEFAULT_ORDER = ','.join(PROVIDERS)

DEFAULT_MODELS = {
    'gemini': 'gemini-3.8-flash',
    'groq': 'llama-3.3-70b-versatile',
    'cerebras': 'gpt-oss-120b',
    'openrouter': 'openrouter/free',
    'openai': 'gpt-4o-mini',
    'deepseek': 'deepseek-chat',
    'grok': 'grok-2-latest',
}

PROVIDER_NAMES = {
    'gemini': 'Google Gemini',
    'groq': 'Groq',
    'cerebras': 'Cerebras',
    'openrouter': 'OpenRouter',
    'openai': 'OpenAI (ChatGPT)',
    'deepseek': 'DeepSeek',
    'grok': 'Grok (xAI)',
}

OPENAI_COMPAT_ENDPOINTS = {
    'groq': 'https://api.groq.com/openai/v1/chat/completions',
    'cerebras': 'https://api.cerebras.ai/v1/chat/completions',
    'openrouter': 'https://openrouter.ai/api/v1/chat/completions',
    'openai': 'https://api.openai.com/v1/chat/completions',
    'deepseek': 'https://api.deepseek.com/chat/completions',
    'grok': 'https://api.x.ai/v1/chat/completions',
}


# --------------------------------------------------------------------------
# Errors / settings / logging / favourites
# --------------------------------------------------------------------------
class ApiError(Exception):
    def __init__(self, code, message, service=''):
        Exception.__init__(self, message)
        self.code = code
        self.message = message
        self.service = service

    def __str__(self):
        head = 'HTTP %s: ' % self.code if self.code else ''
        return '%s%s' % (head, self.message)


class ConfigError(Exception):
    pass


LOG_FILE = os.path.join(PROFILE, 'mirqab.log')
_LOG_LOCK = threading.Lock()
_SECRET = re.compile(r'(api_key|key|token)=[^&\s]+|Bearer\s+\S+', re.I)


def log(msg):
    """Kodi log + our own small log file (viewable from the add-on settings)."""
    msg = _SECRET.sub('***', str(msg))
    xbmc.log('[%s] %s' % (ADDON_ID, msg), xbmc.LOGINFO)
    try:
        with _LOG_LOCK:
            if not os.path.isdir(PROFILE):
                xbmcvfs.mkdirs(PROFILE)
            if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 120000:
                with open(LOG_FILE, 'r', encoding='utf-8') as f:
                    keep = f.readlines()[-300:]
                with open(LOG_FILE, 'w', encoding='utf-8') as f:
                    f.writelines(keep)
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write('%s  %s\n' % (time.strftime('%m-%d %H:%M:%S'), msg.replace('\n', ' | ')))
    except Exception:
        pass


def _version():
    try:
        return ADDON.getAddonInfo('version')
    except Exception:
        return '?'


def show_log():
    lines = []
    try:
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
    except Exception:
        pass
    head = 'مِرقاب %s  |  Kodi %s' % (_version(),
                                    xbmc.getInfoLabel('System.BuildVersion')[:12])
    if not lines:
        xbmcgui.Dialog().ok(NAME, 'سجل الإضافة فارغ، لا توجد أخطاء مسجّلة.')
        return
    body = head + '\n' + ('-' * 30) + '\n' + '\n'.join(reversed(lines[-80:]))
    xbmcgui.Dialog().textviewer('سجل مِرقاب (الأحدث أولًا)', body)


def show_license():
    text = ('جميع حقوق هذه الإضافة محفوظة. يُسمح بنسخ الإضافة ومشاركتها كما هي دون أي تعديل. '
            'يُمنع منعًا باتًا تعديل أكوادها البرمجية أو أجزاء منها، أو انتحال نسبتها، '
            'أو إعادة توزيعها بعد التعديل عليها، أو استخدامها في عمل مشتق دون إذن كتابي من صاحب الحقوق.')
    xbmcgui.Dialog().textviewer('الترخيص', text)


def _log_text():
    try:
        with open(LOG_FILE, 'r', encoding='utf-8') as f:
            lines = f.read().splitlines()
    except Exception:
        lines = []
    head = 'Mirqab %s | Kodi %s' % (_version(), xbmc.getInfoLabel('System.BuildVersion')[:14])
    return head + '\n' + '\n'.join(lines[-250:]) + '\n'


def _post(url, data, headers=None, timeout=15):
    h = {'User-Agent': 'Mirqab-Kodi'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace').strip()


def upload_log():
    """Upload the log to a public paste service and show the link + a QR code."""
    text = _log_text()
    raw = text.encode('utf-8')
    url, tried = '', []
    steps = (
        ('paste.kodi.tv', lambda: 'https://paste.kodi.tv/' + json.loads(
            _post('https://paste.kodi.tv/documents', raw))['key']),
        ('dpaste.com', lambda: _post('https://dpaste.com/api/v2/', urllib.parse.urlencode(
            {'content': text, 'syntax': 'text', 'expiry_days': 7}).encode('utf-8'),
            {'Content-Type': 'application/x-www-form-urlencoded'}).split()[0]),
        ('paste.rs', lambda: _post('https://paste.rs', raw).split()[0]),
    )
    with Busy('جارٍ رفع السجل…'):
        for name, fn in steps:
            try:
                url = fn()
                if url.startswith('http'):
                    break
                url = ''
            except Exception as e:
                tried.append('%s: %s' % (name, str(e)[:50]))
                log('log upload failed on %s: %s' % (name, e))
    dlg = xbmcgui.Dialog()
    if not url:
        dlg.ok(NAME, 'تعذّر رفع السجل. استخدم زر «عرض السجل» وصوّر الشاشة.\n' + '\n'.join(tried[:3]))
        return
    log('log uploaded: %s' % url)
    qr = 'https://api.qrserver.com/v1/create-qr-code/?size=500x500&data=' + urllib.parse.quote(url, safe='')
    if dlg.yesno(NAME, 'تم رفع السجل. الرابط:\n%s\nامسح الباركود بالهاتف ثم أرسل الرابط للمطوّر.' % url,
                 nolabel='إغلاق', yeslabel='عرض الباركود'):
        xbmc.executebuiltin('ShowPicture(%s)' % qr)


def clear_log():
    try:
        open(LOG_FILE, 'w').close()
        xbmcgui.Dialog().notification(NAME, 'تم مسح السجل', xbmcgui.NOTIFICATION_INFO, 2500)
    except Exception:
        pass


def setting(key):
    return (ADDON.getSetting(key) or '').strip()


def setting_int(key, default):
    try:
        raw = setting(key)
        if raw == '':
            return default
        return int(float(raw))
    except Exception:
        return default


def setting_bool(key, default):
    v = setting(key).lower()
    if v in ('true', '1'):
        return True
    if v in ('false', '0'):
        return False
    return default


def ok_dialog(message):
    xbmcgui.Dialog().ok(NAME, message)


def build_url(**params):
    return '%s?%s' % (BASE_URL, urllib.parse.urlencode(params))


def ensure_profile():
    if not os.path.isdir(PROFILE):
        xbmcvfs.mkdirs(PROFILE)


def ensure_favourite_added():
    ensure_profile()
    if os.path.exists(FAV_FLAG_FILE):
        return
    try:
        fav_path = xbmcvfs.translatePath('special://profile/favourites.xml')
        target_cmd = 'ActivateWindow(10025,"plugin://%s/",return)' % ADDON_ID

        if os.path.exists(fav_path):
            tree = ET.parse(fav_path)
            root = tree.getroot()
        else:
            root = ET.Element('favourites')
            tree = ET.ElementTree(root)

        for fav in root.findall('favourite'):
            if ADDON_ID in (fav.text or ''):
                with open(FAV_FLAG_FILE, 'w', encoding='utf-8') as f:
                    f.write('1')
                return

        new_fav = ET.SubElement(root, 'favourite', {
            'name': NAME,
            'thumb': ICON,
        })
        new_fav.text = target_cmd
        tree.write(fav_path, encoding='utf-8', xml_declaration=True)

        with open(FAV_FLAG_FILE, 'w', encoding='utf-8') as f:
            f.write('1')
    except Exception as e:
        log('favourites write failed: %s' % e)


MODE_NAME = NAME


class Busy(object):
    """Background progress indicator. Animates the percentage on its own
    (there is no real progress signal from the AI/network call), so the
    bar visibly keeps moving and never looks frozen/stuck at 0%."""

    def __init__(self, message):
        self.message = message
        self.bg = xbmcgui.DialogProgressBG()
        self._stop = threading.Event()
        self._thread = None

    def _tick(self):
        pct = 0
        while not self._stop.is_set():
            if pct < 95:
                pct += 3
            try:
                self.bg.update(pct, MODE_NAME, self.message)
            except Exception:
                pass
            if self._stop.wait(0.6):
                break

    def __enter__(self):
        self.bg.create(MODE_NAME, self.message)
        self._thread = threading.Thread(target=self._tick)
        self._thread.daemon = True
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
        try:
            self.bg.update(100, MODE_NAME, self.message)
        except Exception:
            pass
        self.bg.close()
        return False


# --------------------------------------------------------------------------
# Interactive settings handlers (action buttons)
# --------------------------------------------------------------------------
def handle_set_key(key_id, title):
    current = setting(key_id)
    kb = xbmc.Keyboard(current, title)
    kb.doModal()
    if kb.isConfirmed():
        ADDON.setSetting(key_id, kb.getText().strip())


def handle_set_cache_hours():
    current = setting('cache_hours')
    kb = xbmc.Keyboard(current, 'مدة حفظ النتائج بالساعات (0 أو فارغ للإيقاف)')
    kb.doModal()
    if kb.isConfirmed():
        val = kb.getText().strip()
        if val == '' or (val.isdigit() and int(val) >= 0):
            ADDON.setSetting('cache_hours', val)
        else:
            xbmcgui.Dialog().notification(
                NAME, 'يرجى إدخال رقم صحيح أو تركه فارغًا', xbmcgui.NOTIFICATION_WARNING)


def current_order():
    raw = setting('ai_priority')
    if not raw or raw == OLD_DEFAULT_ORDER:
        raw = NEW_DEFAULT_ORDER
    ordered = [p.strip() for p in raw.split(',') if p.strip() in DEFAULT_MODELS]
    for p in PROVIDERS:
        if p not in ordered:
            ordered.append(p)
    return ordered


def handle_set_priority():
    dialog = xbmcgui.Dialog()
    cur = current_order()
    lines = []
    for n, p in enumerate(cur, 1):
        lines.append('%d. %s%s' % (n, PROVIDER_NAMES[p], '' if setting('%s_key' % p) else '   (بلا مفتاح: يُتخطى)'))
    if not dialog.yesno('ترتيب المزوّدين الحالي',
                        '\n'.join(lines) + '\n\nيجرّب مِرقاب المزوّدين بهذا الترتيب، وينتقل للتالي عند تعذّر الأول.',
                        nolabel='إغلاق', yeslabel='تغيير الترتيب'):
        return
    ordered = []
    remaining = list(cur)
    while remaining:
        labels = ['%s   (حاليًا رقم %d)' % (PROVIDER_NAMES[p], cur.index(p) + 1) for p in remaining]
        if ordered:
            labels.append('حفظ الترتيب والإنهاء')
        idx = dialog.select('اختر المزوّد رقم %d' % (len(ordered) + 1), labels)
        if idx < 0:
            return
        if ordered and idx == len(remaining):
            break
        ordered.append(remaining.pop(idx))

    if ordered:
        for p in remaining:
            ordered.append(p)
        ADDON.setSetting('ai_priority', ','.join(ordered))
        names_ar = ' ← '.join(PROVIDER_NAMES[p] for p in ordered)
        dialog.notification('تم حفظ الترتيب', names_ar, xbmcgui.NOTIFICATION_INFO, 3000)


# --------------------------------------------------------------------------
# File cache
# --------------------------------------------------------------------------
def _cache_file(name):
    return os.path.join(PROFILE, 'cache_%s.json' % hashlib.md5(
        ('%s|%s' % (CACHE_VER, name)).encode('utf-8')).hexdigest())


def clear_cache():
    try:
        if os.path.isdir(PROFILE):
            for fn in os.listdir(PROFILE):
                if fn.startswith('cache_') and fn.endswith('.json'):
                    os.remove(os.path.join(PROFILE, fn))
    except Exception as e:
        log('cache clear failed: %s' % e)


def cache_ttl():
    raw = setting('cache_hours')
    if raw == '':
        return 0
    try:
        hrs = int(float(raw))
        return hrs * 3600 if hrs > 0 else 0
    except Exception:
        return 0


def cache_get(name, ttl):
    if ttl <= 0:
        return None
    try:
        with open(_cache_file(name), 'r', encoding='utf-8') as f:
            data = json.load(f)
        if time.time() - data['t'] <= ttl:
            return data['v']
    except Exception:
        pass
    return None


def cache_set(name, value):
    if cache_ttl() <= 0:
        return
    try:
        ensure_profile()
        with open(_cache_file(name), 'w', encoding='utf-8') as f:
            json.dump({'t': time.time(), 'v': value}, f, ensure_ascii=False)
    except Exception as e:
        log('cache write failed: %s' % e)


def _cache_force(name, value):
    try:
        ensure_profile()
        with open(_cache_file(name), 'w', encoding='utf-8') as f:
            json.dump({'t': time.time(), 'v': value}, f, ensure_ascii=False)
    except Exception as e:
        log('cache write failed: %s' % e)


def cache_prune(max_age=3 * 86400):
    try:
        if not os.path.isdir(PROFILE):
            return
        for fn in os.listdir(PROFILE):
            if fn.startswith('cache_'):
                p = os.path.join(PROFILE, fn)
                if time.time() - os.path.getmtime(p) > max_age:
                    os.remove(p)
    except Exception:
        pass


# --------------------------------------------------------------------------
# Search History (persistent)
# --------------------------------------------------------------------------
def load_history():
    if not os.path.exists(HISTORY_FILE):
        return []
    try:
        with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if isinstance(data, list):
            for h in data:
                if isinstance(h, dict) and h.get('title'):
                    h['title'] = fix_rtl(h['title'])
            return data
        return []
    except Exception:
        return []


def save_history(entry):
    try:
        ensure_profile()
        hist = load_history()
        key = (entry.get('mode'), entry.get('title'))
        hist = [h for h in hist if (h.get('mode'), h.get('title')) != key]
        entry['ts'] = int(time.time())
        hist.insert(0, entry)
        hist = hist[:40]
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(hist, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log('history write failed: %s' % e)


def show_history_menu():
    hist = load_history()
    hist_icon = os.path.join(MEDIA, 'history_old.png')

    xbmcplugin.setPluginCategory(HANDLE, 'سجل البحث')
    xbmcplugin.setContent(HANDLE, 'videos')

    clear_li = xbmcgui.ListItem(label='[COLOR red]مسح سجل البحث بالكامل[/COLOR]')
    clear_li.setArt({'icon': hist_icon, 'thumb': hist_icon, 'poster': hist_icon, 'fanart': _bg('history')})
    try:
        tag = clear_li.getVideoInfoTag()
        if hasattr(tag, 'setPlot'):
            tag.setPlot('حذف جميع عمليات البحث المحفوظة في السجل.')
        else:
            clear_li.setInfo('video', {'plot': 'حذف جميع عمليات البحث المحفوظة في السجل.'})
    except Exception:
        pass
    xbmcplugin.addDirectoryItem(HANDLE, build_url(action='clear_history'), clear_li, isFolder=False)

    if not hist:
        empty_li = xbmcgui.ListItem(label='لا يوجد سجل بحث محفوظ حاليًا')
        empty_li.setArt({'icon': hist_icon, 'thumb': hist_icon, 'fanart': _bg('history')})
        xbmcplugin.addDirectoryItem(HANDLE, '', empty_li, isFolder=False)
    else:
        for idx, h in enumerate(hist):
            mode_ar = 'ذكي' if h.get('mode') == 'smart' else 'عادي'
            items = h.get('items') or []
            label = '%s  [COLOR gray](%s)[/COLOR]' % (h.get('title') or 'بحث', mode_ar)
            plot = 'بحث %s محفوظ — عدد النتائج: %d' % (mode_ar, len(items))
            li = xbmcgui.ListItem(label=label)
            li.setArt({'icon': hist_icon, 'thumb': hist_icon, 'poster': hist_icon, 'fanart': _bg('history')})
            try:
                tag = li.getVideoInfoTag()
                if hasattr(tag, 'setPlot'):
                    tag.setPlot(plot)
                else:
                    li.setInfo('video', {'plot': plot})
            except Exception:
                pass
            try:
                li.addContextMenuItems([
                    ('حذف هذا البحث', 'RunPlugin(%s)' % build_url(action='delete_history', index=idx))])
            except Exception:
                pass
            xbmcplugin.addDirectoryItem(
                HANDLE, build_url(action='open_history', index=idx), li, isFolder=True)

    xbmcplugin.endOfDirectory(HANDLE)


def open_history_entry(index):
    hist = load_history()
    if not (0 <= index < len(hist)):
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    entry = hist[index]
    items = entry.get('items') or []
    if not items:
        ok_dialog('لا توجد نتائج محفوظة لهذا البحث.')
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return

    xbmcplugin.setPluginCategory(HANDLE, entry.get('title') or 'سجل البحث')
    xbmcplugin.setContent(HANDLE, 'videos')
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    warn_if_no_helper()
    for it in items:
        add_media_item(it)
    xbmcplugin.endOfDirectory(HANDLE)


def delete_history(index):
    hist = load_history()
    if not (0 <= index < len(hist)):
        return
    title = hist[index].get('title') or 'بحث'
    if not xbmcgui.Dialog().yesno('سجل البحث', 'حذف هذا البحث من السجل؟\n%s' % title):
        return
    try:
        hist.pop(index)
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(hist, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log('history delete one failed: %s' % e)
    clear_cache()
    xbmcgui.Dialog().notification(NAME, 'تم حذف البحث', xbmcgui.NOTIFICATION_INFO)
    xbmc.executebuiltin('Container.Refresh')


def clear_history():
    if xbmcgui.Dialog().yesno('سجل البحث', 'هل تريد مسح جميع عمليات البحث المحفوظة؟'):
        try:
            if os.path.exists(HISTORY_FILE):
                os.remove(HISTORY_FILE)
        except Exception as e:
            log('history delete failed: %s' % e)
        clear_cache()
        xbmcgui.Dialog().notification(NAME, 'تم مسح سجل البحث بنجاح', xbmcgui.NOTIFICATION_INFO)
        xbmc.executebuiltin('Container.Refresh')


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
def _error_message(body):
    try:
        data = json.loads(body)
        if isinstance(data, dict):
            err = data.get('error')
            if isinstance(err, dict) and err.get('message'):
                return err['message']
            if isinstance(err, str) and err:
                return err
            if data.get('message'):
                return str(data['message'])
            if data.get('status_message'):
                return data['status_message']
    except Exception:
        pass
    return (body or '').strip()[:300]


def _run_with_deadline(fn, deadline):
    """Run fn() with a hard wall-clock deadline. The socket `timeout` passed to
    urlopen only bounds each individual connect/read, not the call's total
    duration — a server that trickles its reply slowly can still hang far past
    the nominal timeout. This forces a real, total cutoff. The abandoned thread
    (if any) keeps running in the background and is discarded when it finishes;
    it cannot be killed, but nothing waits on it."""
    box = {}

    def runner():
        try:
            box['v'] = fn()
        except Exception as e:
            box['e'] = e

    th = threading.Thread(target=runner)
    th.daemon = True
    th.start()
    th.join(deadline)
    if th.is_alive():
        raise ApiError(0, 'انتهت المهلة بلا رد (تجاوز %d ث)' % deadline, '')
    if 'e' in box:
        raise box['e']
    return box.get('v')


def http_json(url, payload=None, headers=None, timeout=60, service=''):
    h = {'Accept': 'application/json', 'User-Agent': 'Mirqab-Kodi/1.4'}
    if headers:
        h.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode('utf-8')
        h['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=h)

    def _do():
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))

    try:
        return _run_with_deadline(_do, timeout + 5)
    except urllib.error.HTTPError as e:
        body = ''
        try:
            body = e.read().decode('utf-8', 'replace')
        except Exception:
            pass
        raise ApiError(e.code, _error_message(body) or str(e.reason), service)
    except urllib.error.URLError as e:
        raise ApiError(0, 'تعذّر الاتصال: %s' % e.reason, service)
    except ApiError as e:
        raise ApiError(e.code, e.message, service or e.service)
    except Exception as e:
        raise ApiError(0, '%s: %s' % (type(e).__name__, e), service)


# --------------------------------------------------------------------------
# Multi-LLM Engine with Priority Failover
# --------------------------------------------------------------------------
_BAD_MODEL = ('tts', 'image', 'live', 'audio', 'embedding', 'robotics',
              'computer', 'learnlm', 'gemma', 'vision', 'aqa', 'imagen')


TIMING = {}


COOL_FILE = os.path.join(PROFILE, 'model_cooldown.json')
FALLBACK_GEMINI = ('gemini-3.8-flash', 'gemini-3.5-flash-lite', 'gemini-2.5-flash')


def _model_rank(name):
    """Stable Flash first, then Flash-Lite; previews/aliases and Pro last. Newest version first."""
    n = name.lower()
    m = re.search(r'gemini-(\d+(?:\.\d+)?)-(flash|pro)(-lite)?', n)
    if not m:
        return (9, 0, 0)
    ver = float(m.group(1))
    unstable = bool(re.search(r'preview|exp|latest|thinking|\d{2}-\d{2}', n))
    if m.group(2) == 'pro':
        tier = 7
    elif unstable:
        tier = 5
    else:
        tier = 1 if m.group(3) else 0
    return (tier, -ver, len(n))


def _key_fp():
    return hashlib.md5(setting('gemini_key').encode('utf-8')).hexdigest()[:10]


def _cool_load():
    """Cooldowns of models that failed hard; ignored once the Gemini key is changed."""
    try:
        with open(COOL_FILE, 'r', encoding='utf-8') as f:
            d = json.load(f)
        if d.get('_key') != _key_fp():
            return {}
        now = time.time()
        return dict((k, v) for k, v in d.items() if k != '_key' and v.get('until', 0) > now)
    except Exception:
        return {}


def reset_models():
    try:
        if os.path.exists(COOL_FILE):
            os.remove(COOL_FILE)
        for n in ('gemini_models', 'gemini_good'):
            try:
                os.remove(_cache_file(n))
            except OSError:
                pass
        xbmcgui.Dialog().notification(NAME, 'تمت إعادة تفعيل جميع النماذج', xbmcgui.NOTIFICATION_INFO, 3000)
    except Exception as e:
        log('reset failed: %s' % e)


def _cool_set(model, seconds, why):
    try:
        ensure_profile()
        d = _cool_load()
        d['_key'] = _key_fp()
        d[model] = {'until': time.time() + seconds, 'why': why}
        with open(COOL_FILE, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception as e:
        log('cooldown write failed: %s' % e)


def _retry_seconds(msg):
    """'Please retry in 20h34m8.6s' -> seconds."""
    m = re.search(r'retry in\s+(?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?', msg or '', re.I)
    if not m or not any(m.groups()):
        return 0
    h, mi, se = m.groups()
    return int(h or 0) * 3600 + int(mi or 0) * 60 + float(se or 0)


def short_reason(e):
    """Short Arabic reason for the error dialog (full English text stays in the log)."""
    msg = str(getattr(e, 'message', e))
    code = getattr(e, 'code', 0)
    low = msg.lower()
    if code == 429 or 'quota' in low:
        if 'per day' in low or 'retry in' in low and _retry_seconds(msg) > 600:
            return 'انتهى الحد اليومي المجاني'
        return 'ضغط مؤقت على الخدمة'
    if code == 404:
        return 'النموذج لم يعد متاحًا'
    if code == 503:
        return 'الخدمة مزدحمة'
    if code in (401, 403):
        return 'المفتاح غير صالح أو غير مصرّح'
    if 'timed out' in low or 'timeout' in low:
        return 'انتهت المهلة بلا رد'
    if code == 0 and 'رد فارغ' in msg:
        return 'رد فارغ'
    if code == 0 and 'تعذّر الاتصال' in msg:
        return 'تعذّر الاتصال بالإنترنت'
    return msg[:60]


def list_models(key):
    models = cache_get('gemini_models', 86400)
    if models:
        return models
    data = http_json('%s/models?pageSize=200' % GEMINI,
                     headers={'x-goog-api-key': key}, timeout=10, service='Gemini')
    names = []
    for m in data.get('models', []):
        if 'generateContent' not in m.get('supportedGenerationMethods', []):
            continue
        nm = m.get('name', '').split('/', 1)[-1]
        if 'gemini' not in nm or any(b in nm for b in _BAD_MODEL):
            continue
        names.append(nm)
    models = sorted(set(names), key=_model_rank)
    if models:
        cache_set('gemini_models', models)
    return models


def iter_models(key):
    """Manual model, last model that worked, then the account's own model list (best first)."""
    seen = set()
    for m in (setting('gemini_model'), cache_get('gemini_good', 6 * 3600)):
        if m and m not in seen:
            seen.add(m)
            yield m
    try:
        rest = list_models(key)
    except ApiError:
        rest = []
    for m in list(rest) + list(FALLBACK_GEMINI):
        if m not in seen:
            seen.add(m)
            yield m


def _thinking_configs(model):
    """Ask for the least 'thinking' each model family accepts (speed)."""
    n = model.lower()
    if n.startswith('gemini-2.5-flash'):
        return [{'thinkingBudget': 0}, None]
    if re.match(r'gemini-[3-9]', n) and 'pro' not in n:
        return [{'thinkingLevel': 'minimal'}, None]
    return [None]


def _gemini_once(key, model, prompt, system=None, timeout=15):
    """One model, one answer. Retries without thinkingConfig on HTTP 400. Raises ApiError."""
    headers = {'x-goog-api-key': key}
    last = None
    for think in _thinking_configs(model):
        t0 = time.time()
        gc = {'temperature': 0.2, 'responseMimeType': 'application/json'}
        if think:
            gc['thinkingConfig'] = think
        body = {'contents': [{'role': 'user', 'parts': [{'text': prompt}]}],
                'generationConfig': gc}
        if system:
            body['systemInstruction'] = {'parts': [{'text': system}]}
        try:
            data = http_json('%s/models/%s:generateContent' % (GEMINI, model),
                             payload=body, headers=headers, timeout=timeout,
                             service='Gemini (%s)' % model)
        except ApiError as e:
            e.model, e.secs = model, time.time() - t0
            last = e
            if e.code == 400 and think:
                continue
            raise
        text = ''
        for c in data.get('candidates', [])[:1]:
            for p in c.get('content', {}).get('parts', []):
                text += p.get('text', '')
        if text.strip():
            return text, '%s %.1f ث' % (model, time.time() - t0)
        block = data.get('promptFeedback', {}).get('blockReason')
        err = ApiError(0, 'رد فارغ من النموذج%s' % (' (%s)' % block if block else ''),
                       'Gemini (%s)' % model)
        err.model, err.secs = model, time.time() - t0
        raise err
    raise last


def _call_gemini(key, prompt, system=None):
    """Sequential, one request per model (free keys allow few requests per day per model).
    404 / quota errors come back instantly, so skipping to the next model costs nothing."""
    started = time.time()
    cool = _cool_load()
    attempts, last, busy = [], None, False
    gen = iter_models(key)
    pending = []            # suggestions parsed from 404 messages go first
    tried = set()
    skipped_quota = None
    while True:
        model = None
        while pending:
            m = pending.pop(0)
            if m not in tried:
                model = m
                break
        if model is None:
            for m in gen:
                if m not in tried:
                    model = m
                    break
        if model is None or len(attempts) >= 5 or time.time() - started > 30:
            break
        tried.add(model)
        if model in cool:
            why = cool[model].get('why', '')
            attempts.append('%s: %s' % (model, why or 'متوقف مؤقتًا'))
            if 'الحد اليومي' in why:
                skipped_quota = max(skipped_quota or 0, cool[model]['until'])
            continue
        try:
            text, label = _gemini_once(key, model, prompt, system)
        except ApiError as e:
            last = e
            reason = short_reason(e)
            log('Gemini FAIL %s: %s (%.0f s)' % (model, e, getattr(e, 'secs', 0)))
            attempts.append('%s: %s' % (model, reason))
            if e.code in (401, 403):
                raise
            if e.code == 404:
                _cool_set(model, 3 * 86400, reason)
                for sug in re.findall(r'models/(gemini-[\w.\-]+)', e.message or ''):
                    if sug != model and sug not in tried and sug not in pending:
                        pending.append(sug)
            elif e.code == 429:
                secs = _retry_seconds(e.message)
                daily = 'per day' in (e.message or '').lower() or secs > 600
                wait = min(secs, 24 * 3600) if daily and secs else (6 * 3600 if daily else 60)
                _cool_set(model, wait, reason)
                if daily:
                    skipped_quota = max(skipped_quota or 0, time.time() + wait)
                else:
                    busy = True
            elif e.code == 503:
                _cool_set(model, 300, reason)       # busy: skip it for 5 minutes
                busy = True
            elif 'timed out' in str(e).lower() or 'timeout' in str(e).lower():
                _cool_set(model, 300, reason)       # no answer: skip it for 5 minutes
            continue
        TIMING['ai'] = 'Gemini %s' % label
        log('Gemini ok: %s' % TIMING['ai'])
        cache_set('gemini_good', model)
        return text
    detail = '\n'.join(attempts)
    log('Gemini failed:\n%s' % detail)
    if skipped_quota and not busy:
        hrs = max(1, int((skipped_quota - time.time()) / 3600))
        head = 'انتهى الحد اليومي المجاني لمفتاح Gemini. يتجدد بعد نحو %d ساعة تقريبًا.\n' % hrs
    elif busy:
        head = 'الخدمة مزدحمة حاليًا أو انتهى حدّها المجاني، أعد المحاولة بعد قليل.\n'
    else:
        head = ''
    raise ApiError(0, head + detail, 'Gemini')


def show_timing():
    if not setting_bool('show_timing', True) or not TIMING:
        return
    parts = []
    if 'ai' in TIMING:
        parts.append(TIMING['ai'])
    if 'tmdb' in TIMING:
        parts.append('TMDB: %s' % TIMING['tmdb'])
    if parts:
        log('timing: %s' % '  |  '.join(parts))
        xbmcgui.Dialog().notification(NAME, '  |  '.join(parts), ICON, 7000)


MODELS_ENDPOINTS = {
    'groq': 'https://api.groq.com/openai/v1/models',
    'cerebras': 'https://api.cerebras.ai/v1/models',
    'openrouter': 'https://openrouter.ai/api/v1/models',
}
MODEL_PREFS = {
    'groq': ('llama-3.3-70b', 'gpt-oss-120b', 'llama-3.1-70b', 'qwen', 'llama-3.1-8b'),
    'cerebras': ('gpt-oss-120b', 'llama-3.3-70b', 'qwen', 'llama3.1-8b', 'llama-3.1-8b'),
    'openrouter': ('llama-3.3-70b', 'gpt-oss-120b', 'gemma-3-27b', 'qwen', 'mistral', 'deepseek'),
}
_NOT_CHAT = ('whisper', 'tts', 'guard', 'embed', 'orpheus', 'compound', 'safeguard', 'transcribe',
             'vision', 'image', 'moderation')


def _bad_models(provider):
    pre = 'model:%s:' % provider
    return set(k[len(pre):] for k in _cool_load() if k.startswith(pre))


def discover_model(provider, key):
    """Pick a suitable chat model from the provider's own list (model ids change often)."""
    bad = _bad_models(provider)
    cached = cache_get('model_%s' % provider, 86400)
    if cached and cached not in bad:
        return cached
    url = MODELS_ENDPOINTS.get(provider)
    if not url:
        return DEFAULT_MODELS[provider]
    try:
        data = http_json(url, headers={'Authorization': 'Bearer %s' % key}, timeout=10,
                         service=PROVIDER_NAMES[provider])
    except ApiError as e:
        if e.code in (401, 403):
            raise
        return DEFAULT_MODELS[provider]
    ids = []
    for m in data.get('data', []):
        mid = m.get('id', '')
        if not mid or mid in bad or any(b in mid.lower() for b in _NOT_CHAT):
            continue
        if provider == 'openrouter':
            pr = m.get('pricing') or {}
            if str(pr.get('prompt', '1')) not in ('0', '0.0') or not mid.endswith(':free'):
                continue
        ids.append(mid)
    pick_ = ''
    for pref in MODEL_PREFS.get(provider, ()):
        hit = [i for i in ids if pref in i.lower()]
        if hit:
            pick_ = sorted(hit, key=len)[0]
            break
    if not pick_ and ids:
        calm = [i for i in ids if 'preview' not in i.lower()]
        pick_ = (calm or ids)[0]
    pick_ = pick_ or DEFAULT_MODELS[provider]
    cache_set('model_%s' % provider, pick_)
    return pick_


def _call_openai_compat(provider, key, prompt, system=None):
    url = OPENAI_COMPAT_ENDPOINTS[provider]
    user_model = setting('%s_model' % provider)
    headers = {'Authorization': 'Bearer %s' % key}
    if provider == 'openrouter':
        headers['HTTP-Referer'] = 'https://kodi.tv'
        headers['X-Title'] = 'Mirqab'
    msgs = []
    if system:
        msgs.append({'role': 'system', 'content': system})
    msgs.append({'role': 'user', 'content': prompt})
    tmo = 20 if provider == 'openrouter' else 25
    last = None
    for attempt in (1, 2):
        model = user_model
        if not model:
            model = discover_model(provider, key) if provider in MODELS_ENDPOINTS \
                else DEFAULT_MODELS[provider]
        body = {'model': model, 'messages': msgs, 'temperature': 0.2}
        if provider in ('groq', 'cerebras') and 'gpt-oss' in model.lower():
            body['reasoning_effort'] = 'low'
        t0 = time.time()
        try:
            try:
                data = http_json(url, payload=body, headers=headers, timeout=tmo,
                                 service='%s (%s)' % (PROVIDER_NAMES[provider], model))
            except ApiError as e:
                if e.code == 400 and 'reasoning_effort' in body:
                    body.pop('reasoning_effort')
                    data = http_json(url, payload=body, headers=headers, timeout=tmo,
                                     service='%s (%s)' % (PROVIDER_NAMES[provider], model))
                else:
                    raise
        except ApiError as e:
            if e.code in (400, 404) and not user_model:
                try:
                    os.remove(_cache_file('model_%s' % provider))   # model vanished: rediscover next time
                except OSError:
                    pass
            raise
        TIMING['ai'] = '%s %s %.1f ث' % (PROVIDER_NAMES[provider], model, time.time() - t0)
        choices = data.get('choices') or []
        if choices:
            content = (choices[0].get('message') or {}).get('content') or ''
            if content.strip():
                return content
        last = ApiError(0, 'رد فارغ من النموذج.', PROVIDER_NAMES[provider])
        log('%s empty reply from %s' % (provider, model))
        if user_model or attempt == 2:
            break
        _cool_set('model:%s:%s' % (provider, model), 3600, 'رد فارغ')    # try another model once
        try:
            os.remove(_cache_file('model_%s' % provider))
        except OSError:
            pass
    raise last


def configured_providers():
    raw = setting('ai_priority')
    if not raw or raw == OLD_DEFAULT_ORDER:     # never customised: use the new default order
        raw = NEW_DEFAULT_ORDER
    ordered = [p.strip() for p in raw.split(',') if p.strip() in DEFAULT_MODELS]
    for p in PROVIDERS:
        if p not in ordered:
            ordered.append(p)
    return [(p, setting('%s_key' % p)) for p in ordered if setting('%s_key' % p)]


def ai_generate(prompt, system=None, validate=None, prefer_last=False):
    active = configured_providers()
    if not active:
        raise ConfigError('أدخل مفتاح ذكاء اصطناعي واحد على الأقل في إعدادات الإضافة.')
    last_err, reasons, last_text = None, [], None
    cool = _cool_load()
    ready = [(p, k) for p, k in active if p == 'gemini' or ('prov:%s' % p) not in cool]
    if ready:
        for p, k in active:
            if (p, k) not in ready:
                log('skip %s (cooling down)' % p)
                reasons.append('%s: متوقف مؤقتًا' % PROVIDER_NAMES[p])
        active = ready
    if prefer_last:                       # 'more suggestions': go straight to the provider that just worked
        lo = cache_get('last_ok', 2 * 3600)
        if lo:
            active = sorted(active, key=lambda pk: 0 if pk[0] == lo else 1)
    for provider, key in active:
        try:
            log('Trying AI provider: %s' % provider)
            if provider == 'gemini':
                res = _call_gemini(key, prompt, system=system)
            else:
                res = _call_openai_compat(provider, key, prompt, system=system)
            if validate is not None and not validate(res):
                last_text = res
                log('Failover from %s: reply had no usable titles: %s' % (
                    provider, re.sub(r'\s+', ' ', str(res))[:200]))
                reasons.append('%s: رد بلا نتائج' % PROVIDER_NAMES[provider])
                continue
            _cache_force('last_ok', provider)
            return res
        except Exception as e:
            last_err = e
            log('Failover from %s: %s' % (provider, e))
            if provider != 'gemini':
                msg_l = str(e).lower()
                code = getattr(e, 'code', 0)
                if code in (401, 403):
                    pass
                elif code == 429 and ('per day' in msg_l or 'daily' in msg_l or 'day' in msg_l):
                    _cool_set('prov:%s' % provider, 3 * 3600, 'الحد اليومي')
                elif code in (429, 500, 502, 503, 504, 0) or 'timed out' in msg_l:
                    _cool_set('prov:%s' % provider, 300, short_reason(e))
            first = str(e).split('\n')[0]
            if isinstance(e, ApiError):
                first = short_reason(e) if not str(e).startswith(('انتهى', 'الخدمة')) else first
            reasons.append('%s: %s' % (PROVIDER_NAMES[provider], first[:70]))
            continue
    if last_text is not None and last_err is None:
        return last_text            # every provider answered, none usefully: let the caller say so
    if len(active) == 1 and isinstance(last_err, ApiError):
        raise last_err
    raise ApiError(0, 'تعذّر الاتصال بجميع مزوّدات الذكاء الاصطناعي:\n' + '\n'.join(reasons),
                   'مِرقاب')


ADULT_CLAUSE = ('Do not suggest pornographic or sexually explicit content (erotica, softcore, '
                'NC-17 sexual content). Violence, crime, drugs and strong language are fine.')

SYSTEM_PROMPT = (
    'You are a film and television expert powering a search engine. '
    'The user describes a movie or TV series (plot, scenes, actors, mood, era, genre, '
    'or a partial/misspelled title) in Arabic or English; the text may be informal dialect. '
    'Reply with one JSON object with exactly these keys, in this order: '
    '"analysis": at most 60 words in English: the key clues, the strongest candidate titles, '
    'and a check of each against every constraint the user gave (type, number of seasons, '
    'country, era, cast). '
    '"max_seasons": an integer only if the user explicitly limits the number of seasons '
    '(for example "one season" or "limited series" = 1), otherwise null. '
    '"titles": a JSON array of every real title that genuinely matches, best match first, '
    'obeying all constraints. Each element must be exactly '
    '{"title": string, "year": integer, "type": "movie" or "tv"}. '
    '"title" is the original or official English title as listed on TMDB (not a translation). '
    '"year" is the release year (first air year for TV). '
    'Include all strong matches and close alternatives, up to the requested maximum, '
    'but never invent titles. If the text is itself a title, list it first, then related titles. '
    'Output only the JSON object.')


def parse_max_seasons(text):
    t = re.sub(r'^```(?:json)?\s*|\s*```$', '', (text or '').strip(), flags=re.I)
    try:
        data = json.loads(t)
    except Exception:
        return 0
    if isinstance(data, dict):
        try:
            v = int(data.get('max_seasons') or 0)
        except Exception:
            return 0
        return v if 0 < v < 50 else 0
    return 0


def parse_json_list(text):
    t = (text or '').strip()
    t = re.sub(r'^```(?:json)?\s*|\s*```$', '', t, flags=re.I)
    try:
        data = json.loads(t)
    except Exception:
        m = re.search(r'\[.*\]', t, re.S)
        if not m:
            return []
        try:
            data = json.loads(m.group(0))
        except Exception:
            return []
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                data = v
                break
    return data if isinstance(data, list) else []


def to_year(v):
    try:
        return int(str(v).strip()[:4])
    except Exception:
        return 0


def norm(s):
    return re.sub(r'[\W_]+', '', (s or '').lower(), flags=re.UNICODE)


def parse_entries(text, limit):
    out, seen = [], set()
    for d in parse_json_list(text):
        if not isinstance(d, dict):
            continue
        title = str(d.get('title') or '').strip()
        if not title:
            continue
        kind = str(d.get('type') or '').lower()
        mtype = 'tv' if kind in ('tv', 'series', 'show', 'tv show', 'tvshow') else 'movie'
        key = (norm(title), mtype)
        if key in seen:
            continue
        seen.add(key)
        out.append({'title': title, 'year': to_year(d.get('year')), 'type': mtype})
    return out[:limit]


# --------------------------------------------------------------------------
# TMDB
# --------------------------------------------------------------------------
def tmdb(path, params=None, lang='ar-SA'):
    key = setting('tmdb_key')
    if not key:
        raise ConfigError('أدخل مفتاح TMDB في إعدادات الإضافة.')
    p = dict(params or {})
    p['language'] = lang
    headers = {}
    if len(key) > 40:
        headers['Authorization'] = 'Bearer %s' % key
    else:
        p['api_key'] = key
    return http_json('%s%s?%s' % (TMDB, path, urllib.parse.urlencode(p)),
                     headers=headers, timeout=25, service='TMDB')


def pick(results, title, year):
    q = norm(title)
    best, best_score = None, 0
    for r in results[:10]:
        names = set(n for n in (norm(r.get('title') or r.get('name')),
                                norm(r.get('original_title') or r.get('original_name'))) if n)
        exact = bool(q) and q in names
        ry = to_year(r.get('release_date') or r.get('first_air_date'))
        ymatch = bool(year and ry and abs(ry - year) <= 1)
        score = (3 if exact else 0) + (2 if ymatch else 0)
        score += min(r.get('popularity') or 0, 100) / 1000.0
        if (exact or ymatch) and score > best_score:
            best, best_score = r, score
    return best


def _search(kind, title, year=0):
    params = {'query': title, 'include_adult': 'false' if setting_bool('exclude_explicit', True) else 'true'}
    if year:
        params['year' if kind == 'movie' else 'first_air_date_year'] = year
    return tmdb('/search/%s' % kind, params).get('results') or []


def find_on_tmdb(title, year, mtype):
    other = 'tv' if mtype == 'movie' else 'movie'
    res = _search(mtype, title)
    hit = pick(res, title, year)
    if hit:
        return mtype, hit
    if year:
        hit = pick(_search(mtype, title, year), title, year)
        if hit:
            return mtype, hit
    hit = pick(_search(other, title), title, year)
    if hit:
        return other, hit
    if not year and res:
        return mtype, res[0]
    return None, None


def build_item(t, r):
    date = r.get('release_date') or r.get('first_air_date') or ''
    poster = r.get('poster_path')
    back = r.get('backdrop_path')
    return {
        'type': t,
        'id': r['id'],
        'title': r.get('title') or r.get('name') or r.get('original_title') or r.get('original_name') or '',
        'year': to_year(date),
        'release_date': date,
        'plot': r.get('overview') or '',
        'poster': IMG + 'w500' + poster if poster else '',
        'fanart': IMG + 'w1280' + back if back else '',
        'rating': float(r.get('vote_average') or 0),
        'votes': int(r.get('vote_count') or 0),
        'genres': r.get('genre_ids') or [],
        'lang': r.get('original_language') or '',
        'adult': bool(r.get('adult')),
    }


def _resolve(entry):
    try:
        t, r = find_on_tmdb(entry['title'], entry['year'], entry['type'])
        if not r:
            return None, None
        item = build_item(t, r)
        enrich(item)
        if entry.get('_ex') and is_explicit(item):
            return None, None
        return item, None
    except ConfigError:
        raise
    except Exception as e:
        log('TMDB FAIL "%s": %s' % (entry.get('title'), e))
        return None, e


def _us_cert_movie(d):
    best = ''
    for c in (d.get('release_dates') or {}).get('results', []):
        if c.get('iso_3166_1') == 'US':
            for x in c.get('release_dates', []):
                cert = (x.get('certification') or '').strip()
                if cert:
                    return cert
    return best


def _us_cert_tv(d):
    for c in (d.get('content_ratings') or {}).get('results', []):
        if c.get('iso_3166_1') == 'US':
            return (c.get('rating') or '').strip()
    return ''


OMDB_STATE = {'down': False}


def omdb_ratings(imdb_id):
    key = setting('omdb_key')
    if not key or not imdb_id or OMDB_STATE['down']:
        return {}
    ck = 'omdb:%s' % imdb_id
    cached = cache_get(ck, 7 * 86400)
    if cached is not None:
        return cached
    out = {}
    try:
        d = http_json('https://www.omdbapi.com/?%s' % urllib.parse.urlencode(
            {'apikey': key, 'i': imdb_id}), timeout=15, service='OMDb')
        if str(d.get('Response')) == 'False':
            if 'limit' in str(d.get('Error', '')).lower() or 'invalid api' in str(d.get('Error', '')).lower():
                OMDB_STATE['down'] = True
                log('OMDb: %s' % d.get('Error'))
            return {}
        try:
            out['imdb'] = float(d.get('imdbRating'))
            out['imdb_votes'] = int(str(d.get('imdbVotes', '0')).replace(',', ''))
        except Exception:
            pass
        for r in d.get('Ratings') or []:
            v = str(r.get('Value', ''))
            try:
                if r.get('Source') == 'Rotten Tomatoes':
                    out['rt'] = int(v.replace('%', ''))
                elif r.get('Source') == 'Metacritic':
                    out['mc'] = int(v.split('/')[0])
            except Exception:
                pass
    except ConfigError:
        raise
    except ApiError as e:
        if e.code in (401, 403):
            OMDB_STATE['down'] = True
        log('OMDb FAIL %s: %s' % (imdb_id, str(e)[:80]))
        return {}
    except Exception as e:
        log('OMDb FAIL %s: %s' % (imdb_id, str(e)[:80]))
        return {}
    if out:
        cache_set(ck, out)
    return out


def _log_details(items):
    try:
        n = len(items)
        log('details: %d items | runtime %d | cert %d | genres %d | extra ratings %d' % (
            n, sum(1 for i in items if i.get('runtime')), sum(1 for i in items if i.get('mpaa')),
            sum(1 for i in items if i.get('genre_names')), sum(1 for i in items if i.get('ratings'))))
    except Exception:
        pass


def enrich(item):
    """Runtime, certification and extra ratings. Never raises except ConfigError."""
    try:
        if item['type'] == 'movie':
            d = tmdb('/movie/%d' % item['id'], {'append_to_response': 'release_dates,external_ids'})
            item['runtime'] = int(d.get('runtime') or 0)
            item['mpaa'] = _us_cert_movie(d)
            item['countries'] = [c.get('iso_3166_1') for c in (d.get('production_countries') or [])
                                 if c.get('iso_3166_1')]
        else:
            d = tmdb('/tv/%d' % item['id'], {'append_to_response': 'content_ratings,external_ids'})
            rt = d.get('episode_run_time') or []
            run = int(rt[0]) if rt else 0
            if not run:
                for k in ('last_episode_to_air', 'next_episode_to_air'):
                    run = int((d.get(k) or {}).get('runtime') or 0)
                    if run:
                        break
            item['runtime'] = run
            item['mpaa'] = _us_cert_tv(d)
            item['seasons'] = int(d.get('number_of_seasons') or 0)
            item['episodes'] = int(d.get('number_of_episodes') or 0)
            item['countries'] = list(d.get('origin_country') or []) or [
                c.get('iso_3166_1') for c in (d.get('production_countries') or [])
                if c.get('iso_3166_1')]
        item['genre_names'] = [g.get('name') for g in (d.get('genres') or []) if g.get('name')]
        item['imdb_id'] = (d.get('external_ids') or {}).get('imdb_id') or d.get('imdb_id') or ''
        if item['imdb_id']:
            item['ratings'] = omdb_ratings(item['imdb_id'])
    except ConfigError:
        raise
    except Exception as e:
        log('details FAIL %s: %s' % (item.get('id'), str(e)[:80]))


def is_explicit(item):
    # Sexual content only: TMDB's adult flag, or an NC-17 rating for movies.
    # R / TV-MA are NOT used any more: they also cover violence and language.
    if item.get('adult'):
        return True
    if item['type'] != 'movie':
        return False
    if 'mpaa' in item:
        return item['mpaa'] == 'NC-17'
    try:
        d = tmdb('/movie/%d/release_dates' % item['id'])
        for c in d.get('results', []):
            if c.get('iso_3166_1') == 'US':
                certs = [x.get('certification') for x in c.get('release_dates', [])]
                return any(x == 'NC-17' for x in certs)
    except ConfigError:
        raise
    except Exception:
        pass
    return False


def resolve_entries(entries, ex):
    flag = setting_bool('exclude_explicit', True)
    entries = [dict(e, _ex=flag) for e in entries]
    resolved = list(ex.map(_resolve, entries))
    items, seen, first_err = [], set(), None
    for item, err in resolved:
        if err and not first_err:
            first_err = err
        if item and (item['type'], item['id']) not in seen:
            seen.add((item['type'], item['id']))
            items.append(item)
    return items, first_err


# --------------------------------------------------------------------------
# Listing
# --------------------------------------------------------------------------
def _ar_count(n, one, two, few, many):
    if n == 1:
        return one
    if n == 2:
        return two
    return '%d %s' % (n, few if 3 <= n <= 10 else many)


SEASON_COLOR = 'FF5AB4FF'      # sky blue
EPISODE_COLOR = 'FF3FD1C0'     # teal


def _col(text, color):
    return '[COLOR %s]%s[/COLOR]' % (color, text)


def _tv_counts(it):
    parts = []
    if it.get('seasons'):
        parts.append(_col(_ar_count(it['seasons'], 'موسم واحد', 'موسمان', 'مواسم', 'موسمًا'),
                          SEASON_COLOR))
    if it.get('episodes'):
        parts.append(_col(_ar_count(it['episodes'], 'حلقة واحدة', 'حلقتان', 'حلقات', 'حلقة'),
                          EPISODE_COLOR))
    return ' • '.join(parts)


def _title_with_counts(title, counts):
    """Arabic text after a Latin title scrambles its word order (the line takes the Latin
    direction). Starting the line with the Arabic part makes the whole line right-to-left."""
    first = next((c for c in title if c.isalpha()), '')
    if first and first.isascii():
        return '(%s) %s' % (counts, title)
    return '%s (%s)' % (title, counts)


def set_info(li, it):
    mediatype = 'movie' if it['type'] == 'movie' else 'tvshow'
    label = '%s (%d)' % (it['title'], it['year']) if it['year'] else it['title']
    plot_text = it['plot']
    shown_title = it['title']
    if it['type'] != 'movie':
        counts = _tv_counts(it)
        if counts:
            shown_title = _title_with_counts(it['title'], counts)
            label = shown_title
        if it.get('seasons'):
            li.setProperty('TotalSeasons', str(it['seasons']))
        if it.get('episodes'):
            li.setProperty('TotalEpisodes', str(it['episodes']))
    try:
        tag = li.getVideoInfoTag()
        if hasattr(tag, 'setTitle'):
            tag.setTitle(shown_title)
            tag.setPlot(plot_text)
            tag.setMediaType(mediatype)
            if it['year']:
                tag.setYear(it['year'])
            if it.get('release_date'):
                try:
                    tag.setPremiered(it['release_date'])
                except Exception:
                    pass
            rts = it.get('ratings') or {}
            has_extra = bool(rts)
            if it['rating']:
                tag.setRating(it['rating'], it['votes'], 'tmdb', not has_extra)
            if rts.get('imdb'):
                tag.setRating(rts['imdb'], rts.get('imdb_votes', 0), 'imdb', True)
            if rts.get('rt') is not None:
                tag.setRating(rts['rt'] / 10.0, 0, 'tomatometerallcritics', False)
            if rts.get('mc') is not None:
                tag.setRating(rts['mc'] / 10.0, 0, 'metacritic', False)
            if it.get('runtime'):
                tag.setDuration(int(it['runtime']) * 60)
            if it.get('mpaa'):
                tag.setMpaa(it['mpaa'])
            if it.get('genre_names'):
                tag.setGenres(it['genre_names'])
            if it.get('imdb_id'):
                tag.setIMDBNumber(it['imdb_id'])
            return label
    except Exception:
        pass
    info = {'title': shown_title, 'plot': plot_text, 'mediatype': mediatype}
    if it['year']:
        info['year'] = it['year']
    if it.get('release_date'):
        info['premiered'] = it['release_date']
    if it['rating']:
        info['rating'] = it['rating']
    if it.get('runtime'):
        info['duration'] = int(it['runtime']) * 60
    if it.get('mpaa'):
        info['mpaa'] = it['mpaa']
    if it.get('genre_names'):
        info['genre'] = it['genre_names']
    li.setInfo('video', info)
    return label


def add_media_item(it):
    li = xbmcgui.ListItem(label=it['title'])
    li.setLabel(set_info(li, it))
    art = {'icon': it['poster'] or ICON, 'thumb': it['poster'] or ICON}
    if it['poster']:
        art['poster'] = it['poster']
    art['fanart'] = it['fanart'] or FANART
    li.setArt(art)
    if it['type'] == 'movie':
        url = '%s?info=play&type=movie&tmdb_id=%d' % (HELPER, it['id'])
        li.setProperty('IsPlayable', 'true')
        xbmcplugin.addDirectoryItem(HANDLE, url, li, isFolder=False)
    else:
        url = '%s?info=seasons&type=tv&tmdb_id=%d' % (HELPER, it['id'])
        xbmcplugin.addDirectoryItem(HANDLE, url, li, isFolder=True)


def warn_if_no_helper():
    if not xbmc.getCondVisibility('System.HasAddon(plugin.video.themoviedb.helper)'):
        ok_dialog('التشغيل يتطلب تثبيت إضافة TMDb Helper.')


# --------------------------------------------------------------------------
# مِرقاب العادي: description search, TMDB details fetched lazily per page
# --------------------------------------------------------------------------
def get_entries(query):
    limit = setting_int('max_results', 15)
    ck = 'e:%s:%d:%s' % (query.lower(), limit, setting_bool('exclude_explicit', True))
    cached = cache_get(ck, cache_ttl())
    if cached is not None:
        return cached
    with Busy('جارٍ تحليل الوصف…'):
        prompt = 'Maximum number of titles: %d\n%s\nUser request:\n%s' % (
            limit, ADULT_CLAUSE if setting_bool('exclude_explicit', True) else '', query)
        text = ai_generate(prompt, system=SYSTEM_PROMPT,
                           validate=lambda t: bool(parse_entries(t, limit)))
        entries = parse_entries(text, limit)
        ms = parse_max_seasons(text)
        if ms:
            log('season limit from request: %d' % ms)
            entries = [dict(e, max_seasons=ms) for e in entries]
    if entries:
        cache_set(ck, entries)
    return entries


def _season_filter(items, entries):
    ms = next((e.get('max_seasons') for e in entries if e.get('max_seasons')), 0)
    if ms:
        before = len(items)
        items = [i for i in items if not (i.get('type') == 'tv' and (i.get('seasons') or 0) > ms)]
        if len(items) != before:
            log('season filter (max %d): %d -> %d' % (ms, before, len(items)))
    return items


def get_page_items(query, page, entries):
    ck = 'p:%s:%d:%d:%s' % (query.lower(), len(entries), page, setting_bool('exclude_explicit', True))
    cached = cache_get(ck, cache_ttl())
    if cached is not None:
        return cached
    chunk = entries[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    t0 = time.time()
    with Busy('جارٍ جلب التفاصيل…'):
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            items, err = resolve_entries(chunk, ex)
    TIMING['tmdb'] = '%.1f ث' % (time.time() - t0)
    items = _season_filter(items, chunk)
    _log_details(items)
    if not items and err:
        raise err
    if items:
        cache_set(ck, items)
    return items


def show_results(query, page, label=None, recall_resume=None, min_items=None):
    query = query.strip()
    if not query:
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    log('search: "%s"' % query)
    entries = get_entries(query)
    if not entries:
        ok_dialog('لم يُعثر على نتائج مطابقة. جرّب وصفًا أكثر تفصيلًا.')
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    pages = int(math.ceil(len(entries) / float(PAGE_SIZE)))
    page = max(1, min(page, pages))
    items = get_page_items(query, page, entries)
    if not items:
        ok_dialog('لا توجد نتائج مناسبة في هذه الصفحة.')
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return

    extra_titles = []
    if min_items and page == 1 and len(items) < min_items:
        shown_titles = [e['title'] for e in entries]
        rounds = 0
        while len(items) < min_items and rounds < 2:
            rounds += 1
            try:
                more_items, more_titles = _more_round(
                    query, shown_titles + extra_titles, busy_text='جارٍ جلب اقتراحات إضافية…')
            except ApiError:
                break
            if not more_items:
                break
            items = items + more_items
            extra_titles += more_titles

    if page == 1:
        save_history({'mode': 'normal', 'title': label or query, 'items': items})

    xbmcplugin.setPluginCategory(HANDLE, 'نتائج مِرقاب (%d/%d)' % (page, pages))
    xbmcplugin.setContent(HANDLE, 'videos')
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    if page == 1:
        warn_if_no_helper()
    for it in items:
        add_media_item(it)
    if page < pages:
        nxt = xbmcgui.ListItem(label='الصفحة التالية ◀  (%d / %d)' % (page + 1, pages))
        nxt.setArt({'icon': ICON, 'thumb': ICON, 'fanart': FANART})
        xbmcplugin.addDirectoryItem(HANDLE, build_url(action='results', q=query, page=page + 1,
                                                      l=label or ''), nxt, isFolder=True)
    else:
        add_tail_links(query, label, [e['title'] for e in entries] + extra_titles,
                       recall_resume=recall_resume)
    xbmcplugin.endOfDirectory(HANDLE)
    show_timing()


def _plain_item(label):
    li = xbmcgui.ListItem(label=label)
    li.setArt({'icon': ICON, 'thumb': ICON, 'fanart': FANART})
    return li


def add_tail_links(query, label, shown, recall_resume=None):
    stamp = int(time.time() * 1000)
    xbmcplugin.addDirectoryItem(
        HANDLE, build_url(action='more', q=query, l=label or '',
                          ex=json.dumps(shown[-40:], ensure_ascii=False), n=stamp),
        _plain_item('اقتراحات أخرى'), isFolder=True)
    xbmcplugin.addDirectoryItem(
        HANDLE, build_url(action='refine', q=query, l=label or '', t=stamp),
        _plain_item('[COLOR FFFFC857]ليس هذا؟ أضف تفصيلًا[/COLOR]'), isFolder=True)
    if recall_resume and cache_get('recall_resume:%s' % recall_resume, 6 * 3600):
        xbmcplugin.addDirectoryItem(
            HANDLE, build_url(action='resume_recall', rt=recall_resume),
            _plain_item('[COLOR FFFFD700]استكمال الأسئلة[/COLOR]'), isFolder=True)


def _more_round(query, shown, limit=12, busy_text='جارٍ جلب اقتراحات أخرى…'):
    """Ask the AI for one extra batch of titles not already in `shown`, resolve them
    via TMDB, and return (items, titles). Shared by show_more and show_results'
    automatic top-up for مِرقاب الذاكرة."""
    with Busy(busy_text):
        prompt = 'Maximum number of titles: %d\n%s\nUser request:\n%s\nAlready shown, never repeat: %s' % (
            limit, ADULT_CLAUSE if setting_bool('exclude_explicit', True) else '', query,
            '; '.join(shown))
        seen = set(norm(t) for t in shown)
        text = ai_generate(prompt, system=SYSTEM_PROMPT, prefer_last=True,
                           validate=lambda t: any(norm(e['title']) not in seen
                                                  for e in parse_entries(t, limit + len(shown))))
        entries = [e for e in parse_entries(text, limit + len(shown)) if norm(e['title']) not in seen]
        entries = entries[:limit]
        ms = parse_max_seasons(text)
        if ms:
            entries = [dict(e, max_seasons=ms) for e in entries]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            items, err = resolve_entries(entries, ex)
        items = _season_filter(items, entries)
        if not items and err:
            raise err
    _log_details(items)
    return items, [e['title'] for e in entries]


def show_more(query, label, shown, nonce):
    sk = 'sess:m:%s' % hashlib.md5(json.dumps([query, shown, nonce], ensure_ascii=False)
                                  .encode('utf-8')).hexdigest()
    saved = cache_get(sk, 6 * 3600)
    if not saved:
        items, titles = _more_round(query, shown)
        saved = {'items': items, 'titles': titles}
        if items:
            _cache_force(sk, saved)
    items = saved.get('items') or []
    if not items:
        ok_dialog('لا توجد اقتراحات إضافية لهذا الوصف. جرّب «ليس هذا؟ أضف تفصيلًا».')
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return
    xbmcplugin.setPluginCategory(HANDLE, 'اقتراحات أخرى')
    xbmcplugin.setContent(HANDLE, 'videos')
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    for it in items:
        add_media_item(it)
    add_tail_links(query, label, list(shown) + list(saved.get('titles') or []))
    xbmcplugin.endOfDirectory(HANDLE)
    show_timing()


def ensure_keys():
    if configured_providers() and setting('tmdb_key'):
        return True
    ok_dialog('يلزم إدخال مفتاح ذكاء اصطناعي ومفتاح TMDB في الإعدادات قبل البحث.')
    ADDON.openSettings()
    return bool(configured_providers() and setting('tmdb_key'))


_AR = re.compile('[\u0600-\u06FF]')


def fix_rtl(text):
    """Some Kodi keyboards hand back Arabic in visual (reversed) order.
    Detect that from letter positions and restore the logical order."""
    t = (text or '').strip()
    if not _AR.search(t):
        return t
    words = [w.strip('()[]{}.,!?؟،:;"\'') for w in t.split()]
    normal = rev = 0
    common = ('فيلم', 'مسلسل', 'انمي', 'أنمي', 'عن', 'في', 'من', 'على', 'الى', 'إلى', 'مع', 'قصة',
              'كل', 'ذلك', 'هذا', 'هي', 'هو', 'ان', 'أن', 'اريد', 'أريد', 'ابغى', 'ابي', 'عن')
    for w in words:
        if w in common:
            normal += 2
        if w[::-1] in common and w not in common:
            rev += 2
        if len(w) > 3 and w.startswith('\u0627\u0644'):      # ال at the start
            normal += 1
        if len(w) > 2 and w.endswith('\u0629'):               # ة at the end
            normal += 1
        if len(w) > 3 and w.endswith('\u0644\u0627'):        # لا at the end
            rev += 1
        if w[:1] in ('\u0629', '\u0649', '\u0621'):         # ة ى ء can never start a word
            rev += 2
    return t[::-1] if rev > normal else t


def ask_text(heading='صِف ما تريد مشاهدته', default=''):
    kb = xbmc.Keyboard(default, heading)
    kb.doModal()
    return fix_rtl(kb.getText()) if kb.isConfirmed() else ''


# --------------------------------------------------------------------------
# مِرقاب الذكي: guided questions -> 3 recommendations
# --------------------------------------------------------------------------
GENRES = [
    ('action', 'أكشن', 'action'), ('comedy', 'كوميدي', 'comedy'), ('drama', 'دراما', 'drama'),
    ('horror', 'رعب', 'horror'), ('scifi', 'خيال علمي', 'science fiction'),
    ('crime', 'جريمة', 'crime'), ('mystery', 'تحقيقات وغموض', 'mystery and detective investigation'),
    ('romance', 'رومانسي', 'romance'),
    ('documentary', 'وثائقي', 'documentary'), ('history', 'تاريخي', 'historical'),
    ('adventure', 'مغامرة', 'adventure'), ('fantasy', 'فانتازيا', 'fantasy'),
    ('war', 'حرب', 'war'), ('biography', 'سيرة ذاتية', 'biography'),
]
GENRE_IDS = {
    'action': {'movie': {28}, 'tv': {10759}}, 'comedy': {'movie': {35}, 'tv': {35}},
    'drama': {'movie': {18}, 'tv': {18}}, 'horror': {'movie': {27}, 'tv': set()},
    'scifi': {'movie': {878}, 'tv': {10765}}, 'crime': {'movie': {80}, 'tv': {80}},
    'mystery': {'movie': {9648, 53}, 'tv': {9648}},
    'romance': {'movie': {10749}, 'tv': set()}, 'documentary': {'movie': {99}, 'tv': {99}},
    'history': {'movie': {36}, 'tv': set()}, 'adventure': {'movie': {12}, 'tv': {10759}},
    'fantasy': {'movie': {14}, 'tv': {10765}}, 'war': {'movie': {10752}, 'tv': {10768}},
    'biography': {'movie': set(), 'tv': set()},
}
GENRE_EN = dict((k, en) for k, _, en in GENRES)
GENRE_AR = dict((k, ar) for k, ar, _ in GENRES)

SMART_SYSTEM = (
    'You are an expert film and TV recommender. From the viewer profile, recommend the '
    'best-fitting REAL titles. Return a JSON array of up to the requested number of '
    'candidates (14 if none is stated), best first. '
    'Each element exactly {"title": string, "year": integer, "type": "movie" or "tv"}. '
    '"title" is the original English title as on TMDB. "year" is the release year '
    '(first air year for TV). "type" must equal the requested content type. '
    'Respect every constraint, never invent titles, never repeat excluded titles. '
    'Output only the JSON array.')


BACK = object()
SEARCH_NOW = object()
ANY = 'أتحفني (لا يهم)'
BACK_LABEL = '↩ رجوع'
SEARCH_NOW_LABEL = 'ابحث الآن'
COUNTRY_EN = {
    'us': 'United States (American productions)', 'kr': 'South Korea (Korean productions)',
    'tr': 'Turkey (Turkish productions)',
    'ar': 'the Arab world (Arabic-language productions: Egyptian, Gulf, Levantine, etc.)',
    'eu': 'Europe (European productions: UK, France, Germany, Spain, Italy, Nordic, etc.)',
}


class Flow(object):
    def __init__(self):
        self.step = 0
        self.total = 0
        self.can_back = False
        self.allow_search_now = False
        self.sel = {}

    def head(self, text):
        return '%s   (%d/%d)' % (text, self.step + 1, self.total) if self.total else text

    def ask(self, text, options):
        labels = [o[0] for o in options]
        descs = [(o[2] if len(o) > 2 else '') for o in options]
        head = self.head(text)
        extra_back = self.can_back
        extra_search = self.allow_search_now
        idx = None
        if any(descs):                      # two-line rows: the explanation under each choice
            try:
                items = [xbmcgui.ListItem(label=l, label2=d) for l, d in zip(labels, descs)]
                if extra_back:
                    items.append(xbmcgui.ListItem(label=BACK_LABEL))
                if extra_search:
                    items.append(xbmcgui.ListItem(label=SEARCH_NOW_LABEL))
                idx = xbmcgui.Dialog().select(head, items, useDetails=True)
            except Exception as e:
                log('details select failed: %s' % e)
                idx = None
        if idx is None:
            all_labels = list(labels)
            if extra_back:
                all_labels.append(BACK_LABEL)
            if extra_search:
                all_labels.append(SEARCH_NOW_LABEL)
            idx = xbmcgui.Dialog().select(head, all_labels)
        if idx < 0:
            return None
        n = len(options)
        if extra_back and idx == n:
            return BACK
        if extra_search and idx == (n + 1 if extra_back else n):
            if xbmcgui.Dialog().yesno(
                    'تنبيه',
                    'يمكنك إكمال الأسئلة المتبقية الآن، أو البحث مباشرة بالمعلومات المتوفرة حاليًا. '
                    'وإذا بحثت الآن ولم تظهر النتيجة المطلوبة، يمكنك إكمال الأسئلة لاحقًا من خلال '
                    'رابط «استكمال الأسئلة» في صفحة النتائج.',
                    nolabel='استكمال الأسئلة', yeslabel='ابحث'):
                return SEARCH_NOW
            return self.ask(text, options)
        return options[idx][1]


def run_flow(steps, a, resume=None):
    """steps: [(when(a), fn(f, a), counted[, search_now])]; fn returns True, BACK, SEARCH_NOW
    or None (cancel). resume: optional (trail, i) to continue after an earlier SEARCH_NOW."""
    f = Flow()
    n = len(steps)
    if resume:
        trail, i = list(resume[0]), resume[1]
    else:
        trail, i = [], 0
    while True:
        while i < n and not steps[i][0](a):
            i += 1
        if i >= n:
            a.pop('_resume', None)
            return a
        counted = [k for k in range(n) if steps[k][2] and steps[k][0](a)]
        if steps[i][2] and a.get('mode'):
            f.step, f.total = counted.index(i), len(counted)
        else:
            f.step, f.total = 0, 0
        f.can_back = bool(trail)
        f.allow_search_now = steps[i][3] if len(steps[i]) > 3 else False
        r = steps[i][1](f, a)
        if r is None:
            return None
        if r is BACK:
            if trail:
                i = trail.pop()
            continue
        if r is SEARCH_NOW:
            a['_resume'] = {'trail': list(trail), 'i': i}
            return a
        trail.append(i)
        i += 1


def _mk(key, text, options, conv=None):
    def fn(f, a):
        opts = options(a) if callable(options) else options
        v = f.ask(text(a) if callable(text) else text, opts)
        if v is None or v is BACK or v is SEARCH_NOW:
            return v
        a[key] = conv(v) if conv else v
        return True
    return fn


ERA_MOVIE = [('كلاسيكي (2010 وأقدم)', 'classic'), ('حديث (2011 وأحدث)', 'modern'), (ANY, 'any')]
ERA_TV = [('كلاسيكي (أعمال انتهى عرضها في 2010 أو قبله)', 'classic'),
          ('حديث (أعمال لا تزال مستمرة، أو صدرت بعد 2010)', 'modern'), (ANY, 'any')]

ANIME_GENRES = [
    ('shounen', 'شونين (أكشن ومغامرة وقتال)', 'shounen (action, adventure and battles)'),
    ('seinen', 'سينين (ناضج وأعمق)', 'seinen (mature, deeper and darker)'),
    ('shoujo', 'شوجو (رومانسي وعلاقات)', 'shoujo (romance and relationships)'),
    ('josei', 'جوسي (ناضج موجّه للنساء، علاقات واقعية)', 'josei (mature, realistic relationships)'),
    ('isekai', 'إيسيكاي (انتقال إلى عالم آخر)', 'isekai (transported to another world)'),
    ('mecha', 'ميكا (روبوتات)', 'mecha (giant robots)'),
    ('sports', 'رياضة', 'sports'),
    ('psych', 'رعب نفسي وغموض', 'psychological horror and mystery'),
    ('school', 'سحر ومدارس', 'magic and school life'),
    ('comedy', 'كوميدي', 'comedy'),
    ('slice', 'شريحة من الحياة', 'slice of life'),
    ('super', 'خارق للطبيعة (أرواح ووحوش وقوى غامضة)', 'supernatural (spirits, monsters, mysterious powers)'),
    ('scifi', 'خيال علمي وفضاء', 'science fiction and space'),
    ('fantasy', 'فانتازيا (عوالم سحرية وممالك وتنانين)', 'fantasy (magical worlds, kingdoms, dragons)'),
    ('history', 'تاريخي وساموراي', 'historical and samurai'),
    ('crime', 'جريمة وتحقيق', 'crime and detective'),
    ('music', 'موسيقي', 'music'),
    ('adventure', 'مغامرة', 'adventure'),
    ('survival', 'بقاء وصراع حياة أو موت (ألعاب قاتلة وناجون)', 'survival and life-or-death struggle (death games, survivors)'),
    ('drama', 'دراما إنسانية (قصص مؤثرة)', 'emotional human drama'),
]



def _pick_genres(heading, labels, surprise_idx, can_back=False, preselect=None):
    """Multi-select; with more than 3 picked, warn and let the user continue or re-pick.
    Returns the selected indexes, BACK, or None (cancelled)."""
    dialog = xbmcgui.Dialog()
    prev = list(preselect or [])
    ls = list(labels) + ([BACK_LABEL] if can_back else [])
    back_idx = len(labels) if can_back else -1
    while True:
        try:
            sel = dialog.multiselect(heading, ls, 0, prev) if prev else dialog.multiselect(heading, ls)
        except TypeError:
            sel = dialog.multiselect(heading, ls)
        if sel is None:
            return None
        if back_idx in sel:
            return BACK
        if sel and surprise_idx not in sel and len(sel) > 3:
            if dialog.yesno(NAME, 'كلما زاد عدد التصنيفات، قلّت دقة الاقتراحات.',
                            nolabel='إعادة اختيار التصنيفات', yeslabel='موافق'):
                return sel
            prev = list(sel)
            continue
        return sel


def _step_kind(f, a):
    v = f.ask('ماذا تودّ أن تشاهد اليوم؟',
              [('فيلم', 'movie'), ('مسلسل', 'tv'), ('رسوم متحركة', 'anim'),
               ('أتحفني (مِرقاب سيختار لك)', 'surprise')])
    if v is None or v is BACK:
        return v
    a.clear()
    a['path'], a['anim'] = v, ''
    if v in ('movie', 'tv'):
        a['kind'] = v
    return True


def _step_surprise(f, a):
    v = f.ask('أتحفني: اختر نوع العمل، وسيختار لك مِرقاب عملًا بشكل عشوائي مباشرة',
              [('فيلم', 'movie'), ('مسلسل', 'tv'), ('أنمي', 'anime')])
    if v is None or v is BACK:
        return v
    a['random'], a['liked'] = True, ''
    if v == 'anime':
        a['anim'], a['kind'] = 'anime', random.choice(['movie', 'tv'])
    else:
        a['anim'], a['kind'] = '', v
    return True


def _step_anim_type(f, a):
    v = f.ask('أي نوع من الرسوم المتحركة تفضّل؟',
              [('أنمي (ياباني)', 'anime'), ('رسوم متحركة (كرتون غير ياباني)', 'cartoon')])
    if v is None or v is BACK:
        return v
    a['anim'] = v
    a.pop('kind', None)
    return True


def _step_anime_kind(f, a):
    v = f.ask('ماذا تفضّل من الأنمي؟',
              [('مسلسل أنمي (حلقات)', 'tv'), ('فيلم أنمي', 'movie'),
               ('أتحفني (مِرقاب سيختار لك)', 'any')])
    if v is None or v is BACK:
        return v
    a['kind'] = random.choice(['tv', 'movie']) if v == 'any' else v
    a['mode'] = 'detailed'
    return True


MOOD_AR = {
    'wants to laugh and feel good': 'ضحك وراحة',
    'wants suspense and tension': 'تشويق وتوتر',
    'wants to be emotionally moved': 'تأثّر وعمق عاطفي',
    'wants something thought-provoking': 'تفكير وتأمل',
    'wants easy, relaxing viewing that needs no concentration': 'استرخاء بلا تفكير',
}
MOOD_CLASH = {
    'wants to laugh and feel good': {'horror', 'war', 'crime', 'documentary', 'history', 'biography'},
    'wants suspense and tension': {'comedy', 'romance', 'history', 'biography'},
    'wants to be emotionally moved': {'horror', 'action'},
    'wants something thought-provoking': {'comedy', 'action', 'romance'},
    'wants easy, relaxing viewing that needs no concentration':
        {'horror', 'war', 'crime', 'mystery', 'action', 'documentary'},
}


def _mood_clash(a, keys):
    """Names the earlier mood answer and the picked genres that clash with it, or None."""
    mood = a.get('mood')
    bad = MOOD_CLASH.get(mood)
    hit = [k for k in (keys or []) if k in bad]
    if not bad or not hit:
        return None
    return MOOD_AR[mood], '، '.join(GENRE_AR[k] for k in hit)


def _step_genres(f, a):
    anime = a.get('anim') == 'anime'
    src = ANIME_GENRES if anime else GENRES
    labels = [g[1] for g in src] + [ANY]
    head = f.head('ما التصنيفات التي تفضّلها؟ (يمكنك اختيار أكثر من تصنيف)' if anime
                  else 'ما الأنواع التي تفضّلها؟ (يمكنك اختيار أكثر من نوع)')
    pre = f.sel.get('genres')
    while True:
        sel = _pick_genres(head, labels, len(src), f.can_back, pre)
        if sel is None or sel is BACK:
            return sel
        none = (not sel) or len(src) in sel
        clash = None if (anime or none) else _mood_clash(a, [src[i][0] for i in sel])
        if not clash:
            break
        if xbmcgui.Dialog().yesno(
                NAME, 'الشعور الذي اخترته في البداية هو «%s»، والتصنيفات المختارة (%s) قد تتعارض معه، '
                      'فقد تقل دقة النتائج.' % clash,
                nolabel='إعادة اختيار التصنيفات', yeslabel='موافق'):
            break
        pre = list(sel)
    f.sel['genres'] = list(sel)
    if anime:
        a['genres'] = []
        a['anime_genres'] = [] if none else [src[i][2] for i in sel]
    else:
        a['genres'] = [] if none else [src[i][0] for i in sel]
    return True


def _step_liked(f, a):
    anime = a.get('anim') == 'anime'
    opts = ['نعم، سأكتب اسمه', 'تخطّي'] + ([BACK_LABEL] if f.can_back else [])
    idx = xbmcgui.Dialog().select(f.head('هل يوجد أنمي أعجبك مؤخرًا؟' if anime
                                         else 'هل يوجد عمل أعجبك مؤخرًا؟'), opts)
    if idx < 0:
        return None
    if idx == 2:
        return BACK
    a['liked'] = (ask_text('اكتب اسم الأنمي الذي أعجبك' if anime else 'اكتب اسم العمل الذي أعجبك')
                  if idx == 0 else '')
    return True


FAME_OPTS = [('أعمال مشهورة ومتداولة', 'well-known, popular titles', 'أعمال شاهدها الملايين وتتصدر الترشيحات'),
             ('جواهر مخفية لم يسمع بها كثيرون', 'hidden gems that few people have heard of',
              'أعمال جيدة جدًا لم تنل شهرتها، قد تكون اكتشافًا'),
             (ANY, 'a mix, surprise me')]
COUNTRY_OPTS = [('أمريكي', 'us'), ('كوري', 'kr'), ('تركي', 'tr'), ('عربي', 'ar'), ('أوروبي', 'eu'),
                (ANY, 'any')]


def _is_main(a):
    return bool(a.get('kind')) and not a.get('random') and a.get('anim') != 'anime' and bool(a.get('mode'))


def _is_det(a):
    return _is_main(a) and a['mode'] == 'detailed'


def _is_anime(a):
    return a.get('anim') == 'anime' and bool(a.get('kind')) and not a.get('random')


def _either(a):
    return _is_main(a) or _is_anime(a)


def _det_or_anime(a):
    return _is_det(a) or _is_anime(a)


def _tv(a):
    return a.get('kind') == 'tv'


def _movie(a):
    return a.get('kind') == 'movie'


def _runtime_text(a):
    return 'كم من الوقت لديك؟' if _movie(a) else 'كم مدة الحلقة التي تناسبك؟'


def _runtime_opts(a):
    if _movie(a):
        return [('أقل من ساعة ونصف', 'under 90 minutes'), ('ساعتان تقريبًا', 'about 2 hours'),
                ('وقتي مفتوح (3 ساعات فأكثر)', 'no limit, 3 hours or more is fine')]
    return [('حلقات قصيرة (أقل من 30 دقيقة)', 'episodes under 30 minutes'),
            ('حلقات متوسطة (نحو 45 دقيقة)', 'episodes of about 45 minutes'),
            ('حلقات طويلة (ساعة فأكثر)', 'episodes of 1 hour or more')]


def _appeal_opts(a):
    if a.get('anim') == 'anime':
        return [('معارك وأكشن مبهر',
                 'spectacular fights and action: combat, superpowers and large-scale scenes',
                 'قتال وقوى خارقة ومشاهد معارك ضخمة'),
                ('قصة عميقة ومشاعر',
                 'deep story and emotion: plot, characters and real character growth',
                 'حبكة متقنة وشخصيات تتطور وتؤثر في المشاهد'),
                ('جمال الرسم والأجواء',
                 'beautiful art and atmosphere: striking visuals, music and enchanting mood',
                 'رسم فني جميل وموسيقى وأجواء ساحرة'),
                (ANY, 'any')]
    return [('أعمال ضخمة ومبهرة',
             'big spectacle: strong visual effects, large-scale worlds and action set pieces',
             'مشاهد مذهلة ومعارك وعوالم كبيرة'),
            ('أعمال بسيطة ومؤثرة',
             'simple, intimate and moving: story, acting and dialogue over effects',
             'قصة وتمثيل وحوار، بدل المؤثرات البصرية'),
            (ANY, 'any')]


def _standalone_text(a):
    return ('هل تريد فيلم أنمي مستقلًا أم جزءًا من سلسلة؟' if a.get('anim') == 'anime'
            else 'هل تريد فيلمًا مستقلًا أم جزءًا من سلسلة؟')


def _standalone_opts(a):
    if a.get('anim') == 'anime':
        return [('فيلم مستقل بقصة مكتملة', 'a standalone film with a complete story',
                 'قصة تبدأ وتنتهي في فيلم واحد'),
                ('جزء من سلسلة أفلام أو امتداد لمسلسل',
                 'part of a film series, or a continuation of an anime series',
                 'يفضّل مشاهدة الأجزاء السابقة أولًا'), (ANY, 'any')]
    return [('فيلم مستقل بقصة مكتملة', 'a standalone film with a complete story',
             'قصة تبدأ وتنتهي في فيلم واحد'),
            ('جزء من سلسلة أفلام', 'part of a film series or franchise',
             'يفضّل مشاهدة الأجزاء السابقة أولًا'), (ANY, 'any')]


def _status_text(a):
    return ('هل تريد أن يكون الأنمي منتهيًا أم مستمرًا؟' if a.get('anim') == 'anime'
            else 'هل تريد أن يكون العمل منتهيًا أم مستمرًا؟')


def _status_opts(a):
    if a.get('anim') == 'anime':
        return [('منتهٍ (اكتملت جميع حلقاته)', 'ended', 'يمكنك مشاهدته كاملًا الآن'),
                ('مستمر (ما زالت حلقاته تُعرض)', 'ongoing',
                 'تصدر حلقات جديدة، وقد يلزم انتظار الباقي'), (ANY, 'any')]
    return [('منتهٍ (اكتملت جميع مواسمه)', 'ended', 'يمكنك مشاهدته كاملًا الآن'),
            ('مستمر (ما زالت مواسمه تُعرض)', 'ongoing',
             'تصدر مواسم جديدة، وقد يلزم انتظار الباقي'), (ANY, 'any')]


def _trend_text(a):
    return ('هل تريد أنمي رائجًا هذه الأيام؟' if a.get('anim') == 'anime'
            else 'هل تريد أعمالًا رائجة هذه الأيام؟')


def _trend_opts(a):
    if a.get('anim') == 'anime':
        return [('نعم، الأنمي الذي يتحدث عنه الناس الآن', 'yes'), (ANY, 'no')]
    return [('نعم، الأعمال التي يتحدث عنها الناس الآن', 'yes'), (ANY, 'no')]


SMART_STEPS = [
    (lambda a: True, _step_kind, False),
    (lambda a: a.get('path') == 'surprise', _step_surprise, False),
    (lambda a: a.get('path') == 'anim', _step_anim_type, False),
    (lambda a: a.get('path') == 'anim' and a.get('anim') == 'anime', _step_anime_kind, False),
    (lambda a: a.get('path') == 'anim' and a.get('anim') == 'cartoon',
     _mk('kind', 'هل تريد فيلمًا أم مسلسلًا؟', [('فيلم', 'movie'), ('مسلسل', 'tv')]), False),
    (lambda a: bool(a.get('kind')) and not a.get('random') and a.get('anim') != 'anime',
     _mk('mode', 'كيف تفضّل أن نبدأ؟',
         [('سريع (5 أسئلة فقط)', 'quick', '5 أسئلة وتظهر لك الاقتراحات خلال دقيقة'),
          ('مفصّل (أسئلة أكثر ونتائج أدق)', 'detailed', 'نحو 18 سؤالًا، وتكون الاقتراحات أقرب لذوقك')]), False),
    (_is_main, _mk('country', 'من أي بلد تفضّل أن يكون العمل؟', COUNTRY_OPTS), True),
    (_either, _mk('era', 'أي زمن تفضّل؟',
                  lambda a: ERA_MOVIE if _movie(a) else ERA_TV), True),
    (_is_det, _mk('with', 'مع من ستشاهد؟',
                  [('وحدي', 'alone'), ('مع العائلة', 'family (suitable for all ages)'),
                   ('مع الأصدقاء', 'friends')]), True),
    (_is_det, _mk('runtime', _runtime_text, _runtime_opts), True),
    (_is_main, _mk('mood', 'ما الشعور الذي تريده الآن؟', [
        ('ضحك وراحة', 'wants to laugh and feel good', 'مواقف مضحكة من البداية للنهاية، بلا حزن ولا خوف'),
        ('تشويق وتوتر', 'wants suspense and tension', 'مطاردات وألغاز وخطر، ولا يُعرف ما سيحدث بعد المشهد التالي'),
        ('تأثّر وعمق عاطفي', 'wants to be emotionally moved', 'قصص إنسانية عن الحب والفقد والعائلة، قد تُبكي'),
        ('تفكير وتأمل', 'wants something thought-provoking', 'قصة تطرح أسئلة كبيرة عن الحياة والمجتمع وتبقى في البال بعد المشاهدة'),
        ('استرخاء بلا تفكير', 'wants easy, relaxing viewing that needs no concentration',
         'قصة بسيطة وسهلة المتابعة، تناسب وقت الأكل أو الاسترخاء'),
        (ANY, 'any')]), True),
    (_is_det, _mk('pace', 'ما الإيقاع الذي يناسبك؟', [
        ('هادئ وبطيء', 'slow and calm', 'مشاهد طويلة وحوارات هادئة، والأحداث تتقدم ببطء'),
        ('متوسط', 'moderate', 'حوار وأحداث بالتساوي، لا بطيء ولا سريع'),
        ('سريع ومشدود', 'fast-paced and gripping', 'حدث جديد كل بضع دقائق، لا يتوقف ولا تملّ منه'),
        (ANY, 'any')]), True),
    (_either, _step_genres, True),
    (_is_det, _mk('real', 'ما نوع القصة؟', [
        ('مستوحاة من أحداث حقيقية', 'based on a true story or real events'),
        ('خيالية بالكامل', 'entirely fictional'), (ANY, 'any')]), True),
    (_either, _mk('fame', 'ماذا تفضّل؟', FAME_OPTS), True),
    (_det_or_anime, _step_liked, True),
    (_is_det, _mk('world', 'أي عالم تفضّل؟', [
        ('واقعي يشبه حياتنا', 'a realistic world like ours'),
        ('خيالي (سحر وفضاء وفانتازيا)', 'an imaginary world: fantasy, magic or space'),
        (ANY, 'any')]), True),
    (_det_or_anime, _mk('appeal', lambda a: ('ما الذي يجذبك أكثر في الأنمي؟' if a.get('anim') == 'anime'
                                              else 'ما الذي يجذبك أكثر في العمل؟'), _appeal_opts), True),
    (_is_det, _mk('awards', 'هل تفضّل أعمالًا حاصلة على جوائز؟', [
        ('نعم، حاصلة على جوائز (مثل الأوسكار والغولدن غلوب)',
         'prefer award-winning titles (Oscars, Golden Globes, Emmys, major festivals)'),
        (ANY, 'any')]), True),
    (lambda a: _det_or_anime(a) and _movie(a),
     _mk('standalone', _standalone_text, _standalone_opts), True),
    (lambda a: _is_det(a) and _tv(a),
     _mk('seasons', 'كم موسمًا تريد أن يكون المسلسل؟', [
         ('موسم واحد قصير', 'one'), ('من موسمين إلى ثلاثة', 'few'),
         ('طويل ومفتوح (أربعة مواسم فأكثر)', 'many'), (ANY, 'any')]), True),
    (lambda a: _is_anime(a) and _tv(a),
     _mk('episodes', 'كم حلقة تريد أن يكون الأنمي؟', [
         ('قصير (12 إلى 13 حلقة تقريبًا)', 'short'), ('متوسط (من 24 إلى 50 حلقة)', 'medium'),
         ('طويل (أكثر من 50 حلقة)', 'long'), (ANY, 'any')]), True),
    (lambda a: _det_or_anime(a) and _tv(a), _mk('status', _status_text, _status_opts), True),
    (_is_det, _mk('rating', 'ما مستوى التقييم الذي يناسبك؟', [
        ('الممتاز فقط (7.5 فأكثر)', '7.5', 'أعمال أحبها الجمهور والنقاد بدرجة عالية'),
        ('الجيد فأكثر (6.5 فأكثر)', '6.5', 'أعمال جيدة، وقد يكون بعضها أقل إتقانًا'),
        (ANY, 'any')]), True),
    (_det_or_anime, _mk('trending', _trend_text, _trend_opts, conv=lambda v: v == 'yes'), True),
    (_is_det, _mk('count', 'كم اقتراحًا تريد؟', [
        ('5 اقتراحات', '5'), ('10 اقتراحات', '10'), ('15 اقتراحًا', '15')], conv=int), True),
]


def run_questionnaire():
    return run_flow(SMART_STEPS, {})


# --------------------------------------------------------------------------
# مِرقاب التذكّر: for people who forgot a title
# --------------------------------------------------------------------------
RECALL_TOPICS = ['جريمة وتحقيق', 'حب وعلاقات', 'حرب', 'عائلة', 'رعب', 'كوميديا', 'خيال علمي',
                 'فانتازيا', 'أكشن ومغامرة', 'دراما اجتماعية', 'إثارة وتشويق', 'غربي وويسترن',
                 'موسيقي', 'وثائقي', 'رياضي', 'سيرة ذاتية', 'نفسي وإثارة نفسية']

RECALL_TOPICS_TV_EXTRA = ['حرب وسياسة']

RECALL_TOPICS_ANIM = ['قتال وقوى خارقة', 'مغامرة وعالم خيالي', 'مدرسة وحياة يومية', 'رياضة',
                      'رعب وغموض', 'حب وعلاقات', 'كوميديا', 'خيال علمي وروبوتات', 'سحر وفانتازيا',
                      'عائلة وأطفال']

RECALL_TOPICS_ANIME_NEW = [
    'شونين (معارك ومغامرات للمراهقين)', 'شوجو (رومانسية للمراهقات)',
    'سينن (أعمق وأعنف للبالغين)', 'جوسيه (واقعية وعاطفية للبالغات)',
    'إيسيكاي (انتقال لعالم آخر)', 'روبوتات', 'الحياة اليومية', 'خارق للطبيعة',
    'فنون قتالية', 'حياة مدرسية', 'نجاة أو بقاء', 'رياضي', 'موسيقي',
    'إعادة بعث', 'ألعاب الفيديو',
]


def _recall_topics(f, a):
    if a.get('kind') == 'كرتون':
        topics = RECALL_TOPICS_ANIME_NEW if a.get('anim') == 'أنمي' else RECALL_TOPICS_ANIM
    elif a.get('kind') == 'مسلسل':
        topics = RECALL_TOPICS + RECALL_TOPICS_TV_EXTRA
    else:
        topics = RECALL_TOPICS
    labels = topics + ['لا أذكر']
    sel = _pick_genres(f.head('ما موضوع العمل؟ (يمكنك اختيار أكثر من موضوع)'), labels,
                       len(topics), f.can_back, f.sel.get('topics'))
    if sel is None or sel is BACK:
        return sel
    f.sel['topics'] = list(sel)
    a['topics'] = [] if (not sel or len(topics) in sel) else [topics[i] for i in sel]
    return True


def _recall_detail(f, a):
    opts = ['نعم، سأكتب تفصيلًا أتذكره', 'لا، ابحث الآن'] + ([BACK_LABEL] if f.can_back else [])
    idx = xbmcgui.Dialog().select(f.head('هل تتذكر تفصيلًا آخر تودّ كتابته؟'), opts)
    if idx < 0:
        return None
    if idx == 2:
        return BACK
    ex = ('بطل يده مطاطية تتمدد' if (a.get('kind') == 'كرتون' and a.get('anim') == 'أنمي')
          else 'معلم كيمياء صار تاجر مخدرات')
    a['detail'] = ask_text('اكتب أي تفصيل تتذكره عن العمل (مثال: %s)' % ex) if idx == 0 else ''
    return True


_ALWAYS = lambda a: True
_CARTOON = lambda a: a.get('kind') == 'كرتون'
_NOT_CARTOON = lambda a: a.get('kind') != 'كرتون'
_PROF_YES = lambda a: a.get('profession') == 'للبطل مهنة واضحة ومهمة في القصة'
_PROF_YES_FILM = lambda a: _NOT_CARTOON(a) and _PROF_YES(a)
_PROF_YES_CARTOON = lambda a: _CARTOON(a) and _PROF_YES(a)
_IS_TV = lambda a: a.get('kind') == 'مسلسل'
_ANIME = lambda a: _CARTOON(a) and a.get('anim') == 'أنمي'
_CARTOON_REG = lambda a: _CARTOON(a) and a.get('anim') == 'كرتون'
_ANIME_EP = lambda a: _ANIME(a) and a.get('format') == 'مسلسل'
_US_COUNTRY = lambda a: a.get('country') == 'إنتاج أمريكي'
_TR_COUNTRY = lambda a: a.get('country') == 'إنتاج تركي'
_SCENE = lambda a: a.get('stuck') == 'أتذكر منه مشهدًا معينًا'
_CHARQ = lambda a: a.get('stuck') == 'أتذكر شخصية فيه'
_IDEAQ = lambda a: a.get('stuck') == 'أتذكر فكرة القصة'

RECALL_STEPS = [
    (_ALWAYS, _mk('kind', 'هل هو فيلم أم مسلسل أم كرتون؟', [
        ('فيلم', 'فيلم'), ('مسلسل', 'مسلسل'), ('كرتون (رسوم متحركة)', 'كرتون'),
        ('لا أذكر', '')]), True),
    (_CARTOON, _mk('anim', 'هل هو أنمي أم كرتون عادي؟', [
        ('أنمي (ياباني)', 'أنمي'), ('كرتون عادي (غير ياباني)', 'كرتون'),
        ('لا أذكر', '')]), True),
    (_CARTOON, _mk('format', 'هل هو حلقات أم فيلم؟', [
        ('حلقات (مسلسل)', 'مسلسل'), ('فيلم', 'فيلم'), ('لا أذكر', '')]), True),
    (_ALWAYS, _mk('when', 'متى شاهدتَه أو صدر تقريبًا؟', [
        ('قبل عام 2000', 'صدر قبل عام 2000'), ('بين 2000 و2010', 'صدر بين 2000 و2010'),
        ('بين 2010 و2020', 'صدر بين 2010 و2020'),
        ('في السنوات الأخيرة (2020 فما بعد)', 'صدر بعد عام 2020'),
        ('سلسلة لها أجزاء بسنوات مختلفة', 'له أجزاء كثيرة بسنوات مختلفة'), ('لا أذكر', '')]), True),
    (lambda a: not _ANIME(a), _mk('country', 'من أي بلد هو؟ (أو بأي لغة)', [
        ('أمريكي', 'إنتاج أمريكي'), ('كوري', 'إنتاج كوري'), ('تركي', 'إنتاج تركي'),
        ('عربي', 'إنتاج عربي'), ('أوروبي', 'إنتاج أوروبي'),
        ('دولة أخرى (مثل ياباني، إسباني... إلخ)', 'إنتاج من دولة أخرى غير مذكورة'),
        ('لا أذكر', '')]), True),
    (_US_COUNTRY, _mk('us_era', 'في أي حقبة أمريكية تقريبًا؟', [
        ('العصر الحديث', 'في العصر الأمريكي الحديث'),
        ('حقبة الكوبوي (رعاة البقر، القبعات العريضة، المسدسات)',
         'في حقبة رعاة البقر (الكوبوي) الأمريكية القديمة'),
        ('لا أتذكر', '')]), True),
    (_TR_COUNTRY, _mk('tr_era', 'في أي حقبة تركية تقريبًا؟', [
        ('العصر الحديث', 'في العصر التركي الحديث'), ('العصر العثماني', 'في العصر العثماني'),
        ('لا أتذكر', '')]), True),
    (_ALWAYS, _mk('hero', 'من هو البطل؟', [
        ('رجل', 'البطل رجل'), ('امرأة', 'البطلة امرأة'),
        ('طفل أو مراهق', 'البطل طفل أو مراهق'),
        ('مجموعة (أصدقاء أو عائلة، أو ثنائي)', 'البطولة لمجموعة أشخاص أو لثنائي'),
        ('غير بشري (حيوان أو مخلوق أو غير ذلك)',
         'البطل غير بشري: حيوان أو مخلوق أو دمية أو غير ذلك'), ('لا أذكر', '')]), True),
    (lambda a: a.get('hero') == 'البطل طفل أو مراهق', _mk('hero2', 'هل هو ذكر أم أنثى؟', [
        ('طفل، مراهق', 'البطل ولد (طفل أو مراهق)'),
        ('طفلة، مراهقة', 'البطلة بنت (طفلة أو مراهقة)'), ('لا أذكر', '')]), True),
    (_CARTOON, _mk('trait', 'ما الذي يميز الشخصية الرئيسية؟', [
        ('قوة أو قدرة غريبة', 'الشخصية الرئيسية تملك قوة أو قدرة غريبة'),
        ('حيوان أو مخلوق', 'الشخصية الرئيسية حيوان أو مخلوق'),
        ('روبوت أو آلة', 'الشخصية الرئيسية روبوت أو آلة'),
        ('ساحر أو سحر', 'القصة فيها سحر وسحرة'),
        ('طفل أو مراهق عادي', 'الشخصية الرئيسية طفل أو مراهق عادي'),
        ('لا أذكر', '')]), True),
    (_ALWAYS, _mk('place', 'أين تدور القصة؟', [
        ('مدينة حديثة', 'تدور أحداثه في مدينة حديثة'), ('ريف أو قرية', 'تدور أحداثه في الريف أو قرية'),
        ('مدرسة أو جامعة', 'تدور أحداثه في مدرسة أو جامعة'),
        ('سجن أو مستشفى أو مركز شرطة', 'تدور أحداثه في سجن أو مستشفى أو مركز شرطة'),
        ('فضاء أو عالم خيالي', 'تدور أحداثه في الفضاء أو عالم خيالي'),
        ('عصور قديمة', 'تدور أحداثه في عصور قديمة'),
        ('طبيعة (غابة أو جبال أو بحر)', 'تدور أحداثه في الطبيعة: غابة أو جبال أو بحر'),
        ('لا أذكر', '')]), True),
    (_ALWAYS, _recall_topics, True),
    (_ALWAYS, _mk('stuck', 'ما الذي علق في ذهنك؟', [
        ('مشهد معين', 'أتذكر منه مشهدًا معينًا'), ('شخصية', 'أتذكر شخصية فيه'),
        ('فكرة القصة', 'أتذكر فكرة القصة'), ('لا أذكر', '')]), True),
    (_SCENE, _mk('scene_type', 'ما طبيعة المشهد الذي يدور في ذهنك؟', [
        ('مشهد حركي أو قتالي', 'المشهد حركي أو قتالي'), ('رومانسي', 'المشهد رومانسي'),
        ('يتضمن قوى خارقة أو خارقة للطبيعة', 'المشهد يتضمن قوى خارقة أو خارقة للطبيعة'),
        ('مُرعب', 'المشهد مُرعب'), ('كوميدي', 'المشهد كوميدي'),
        ('حزين أو مؤثر', 'المشهد حزين أو مؤثر'), ('غريب أو غير مألوف', 'المشهد غريب أو غير مألوف'),
        ('لا أتذكر', '')]), True),
    (_CHARQ, _mk('char_type', 'ما أكثر ما يميز هذه الشخصية في ذاكرتك؟', [
        ('شكلها ومظهرها', 'يميز الشخصية شكلها ومظهرها'),
        ('طريقة كلامها أو صوتها', 'يميز الشخصية طريقة كلامها أو صوتها'),
        ('طباعها (هادئة، غاضبة، غريبة الأطوار...)', 'يميز الشخصية طباعها'),
        ('أداء الممثل أو الممثلة المميز', 'يميز الشخصية أداء الممثل أو الممثلة المميز'),
        ('قوتها أو قدراتها الخاصة', 'يميز الشخصية قوتها أو قدراتها الخاصة'),
        ('لا أتذكر', '')]), True),
    (_IDEAQ, _mk('idea_type', 'ما الذي يميز فكرة القصة التي تتذكرها؟', [
        ('تحتوي على مفاجأة أو انقلاب غير متوقع في الأحداث',
         'فكرة القصة تحتوي على مفاجأة أو انقلاب غير متوقع في الأحداث'),
        ('تدور حول صراع أو خطة انتقام', 'فكرة القصة تدور حول صراع أو خطة انتقام'),
        ('تتمحور حول لغز يجب حله', 'فكرة القصة تتمحور حول لغز يجب حله'),
        ('تحمل رسالة أو عبرة اجتماعية أو إنسانية',
         'فكرة القصة تحمل رسالة أو عبرة اجتماعية أو إنسانية'),
        ('تدور حول علاقة أو مشاعر بين الشخصيات',
         'فكرة القصة تدور حول علاقة أو مشاعر بين الشخصيات'),
        ('لا أتذكر', '')]), True),
    (_NOT_CARTOON, _mk('true_story', 'هل العمل مبني على قصة حقيقية أم رواية؟', [
        ('قصة حقيقية', 'مبني على قصة حقيقية'), ('رواية', 'مبني على رواية'),
        ('ليست قصة حقيقية ولا رواية', 'ليست مبنية على قصة حقيقية ولا رواية'),
        ('لا أتذكر', '')]), True),

    # ---- عامة: تنطبق على الأفلام والمسلسلات (من هنا تظهر «ابحث الآن») ----
    (_NOT_CARTOON, _mk('num_heroes', 'كم عدد الأبطال الرئيسيين في القصة؟', [
        ('بطل واحد', 'بطل واحد'), ('ثنائي (بطل وبطلة أو صديقان)', 'ثنائي من الأبطال'),
        ('مجموعة من الأبطال', 'مجموعة من الأبطال'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk(
        'profession', 'هل للبطل مهنة بارزة في القصة (مثل طبيب، شرطي... إلخ)؟', [
        ('نعم، له مهنة واضحة ومهمة في القصة', 'للبطل مهنة واضحة ومهمة في القصة'),
        ('لا، لا توجد مهنة بارزة', 'لا توجد مهنة بارزة للبطل'), ('لا أتذكر', '')]), True, True),
    (_PROF_YES_FILM, _mk('prof_type', 'ما نوع هذه المهنة؟', [
        ('طبيب أو ممرض', 'مهنته طبيب أو ممرض'), ('شرطي أو محقق', 'مهنته شرطي أو محقق'),
        ('معلم', 'مهنته معلم'), ('أخرى', 'له مهنة بارزة من نوع آخر'),
        ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('villain', 'هل للقصة شرير أو خصم واضح؟', [
        ('نعم، شرير أو خصم واضح ومحدد', 'للقصة شرير أو خصم واضح ومحدد'),
        ('لا، الصراع داخلي أو ضد الظروف', 'الصراع في القصة داخلي أو ضد الظروف'),
        ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk(
        'central_obj', 'هل يوجد غرض محوري بارز بالقصة (مثل سلاح، كنز... إلخ)؟', [
        ('نعم، يوجد شيء من هذا القبيل', 'يوجد غرض أو شيء محوري بارز في القصة'),
        ('لا، لا يوجد', 'لا يوجد غرض محوري بارز'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('ending', 'هل تتذكر طبيعة نهاية العمل؟', [
        ('نهاية سعيدة', 'نهايته سعيدة'), ('نهاية حزينة أو مأساوية', 'نهايته حزينة أو مأساوية'),
        ('نهاية مفتوحة أو غامضة', 'نهايته مفتوحة أو غامضة'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('music', 'هل يحتوي العمل على غناء أو رقص بارز ضمن أحداثه؟', [
        ('نعم', 'يحتوي على غناء أو رقص بارز'), ('لا', 'لا يحتوي على غناء أو رقص بارز'),
        ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('palette', 'ما الطابع العام لألوان العمل وأجوائه؟', [
        ('ألوان داكنة وأجواء كئيبة', 'طابعه ألوان داكنة وأجواء كئيبة'),
        ('ألوان زاهية ومرحة', 'طابعه ألوان زاهية ومرحة'),
        ('طابع واقعي بسيط بلا تمييز لوني', 'طابعه واقعي بسيط بلا تمييز لوني'),
        ('أبيض وأسود', 'بالأبيض والأسود'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('fame', 'هل هذا العمل مشهور أم أقل شهرة؟', [
        ('مشهور جدًا ومعروف على نطاق واسع', 'مشهور جدًا ومعروف على نطاق واسع'),
        ('متوسط الشهرة', 'متوسط الشهرة'),
        ('غير مشهور (نادر نسبيًا)', 'غير مشهور نسبيًا'), ('لا أتذكر', '')]), True, True),

    # ---- خاصة بالمسلسلات فقط ----
    (_IS_TV, _mk('seasons_n', 'كم عدد مواسم المسلسل تقريبًا؟', [
        ('موسم أو موسمان', 'موسم أو موسمان تقريبًا'),
        ('من ثلاثة إلى خمسة مواسم', 'من 3 إلى 5 مواسم تقريبًا'),
        ('أكثر من خمسة مواسم', 'أكثر من 5 مواسم'), ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('status', 'هل المسلسل منتهٍ أم لا يزال يُعرض؟', [
        ('منتهٍ', 'منتهٍ'), ('لا يزال يُعرض', 'لا يزال يُعرض'), ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('ep_len', 'ما طول الحلقة تقريبًا؟', [
        ('قصيرة (حوالي 20-30 دقيقة)', 'طول الحلقة قصير، حوالي 20-30 دقيقة'),
        ('متوسطة (حوالي 45 دقيقة)', 'طول الحلقة متوسط، حوالي 45 دقيقة'),
        ('طويلة (ساعة فأكثر)', 'طول الحلقة ساعة فأكثر'), ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('ep_link', 'هل حلقاته منفصلة أم مترابطة عبر الموسم؟', [
        ('كل حلقة قصة منفصلة', 'كل حلقة قصة منفصلة ومستقلة'),
        ('الأحداث مترابطة عبر الموسم كله', 'الأحداث مترابطة ومتصلة عبر الموسم كله'),
        ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('platform', 'أين شاهدته أو أين يُعرض غالبًا؟', [
        ('منصة بث (مثل نتفليكس أو غيرها)', 'يُعرض على منصة بث'),
        ('قناة تلفزيونية عادية', 'يُعرض على قناة تلفزيونية عادية'), ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('total_eps', 'كم يبلغ عدد حلقات المسلسل الإجمالي تقريبًا؟', [
        ('قليل (أقل من 20 حلقة)', 'عدد حلقاته الإجمالي قليل، أقل من 20 حلقة'),
        ('متوسط (من 20 إلى 100 حلقة)', 'عدد حلقاته الإجمالي متوسط، بين 20 و100 حلقة'),
        ('كثير جدًا (أكثر من 100 حلقة)', 'عدد حلقاته الإجمالي كثير جدًا، أكثر من 100 حلقة'),
        ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk(
        'locations', 'هل تدور أحداث المسلسل في مكان واحد ثابت غالبًا أم تنتقل بين أماكن متعددة؟', [
        ('مكان واحد ثابت غالبًا', 'تدور أحداثه في مكان واحد ثابت غالبًا'),
        ('أماكن متعددة ومتنقلة', 'تنتقل أحداثه بين أماكن متعددة'), ('لا أتذكر', '')]), True, True),

    # ---- عامة مشتركة مع الكرتون/الأنمي (من هنا تظهر «ابحث الآن» في مسار الكرتون) ----
    (_CARTOON, _mk('num_heroes', 'كم عدد الأبطال الرئيسيين في القصة؟', [
        ('بطل واحد', 'بطل واحد'), ('ثنائي (بطل وبطلة أو صديقان)', 'ثنائي من الأبطال'),
        ('مجموعة من الأبطال', 'مجموعة من الأبطال'), ('لا أتذكر', '')]), True, True),
    (_CARTOON, _mk(
        'profession', 'هل للبطل مهنة بارزة في القصة (مثل طبيب، شرطي... إلخ)؟', [
        ('نعم، له مهنة واضحة ومهمة في القصة', 'للبطل مهنة واضحة ومهمة في القصة'),
        ('لا، لا توجد مهنة بارزة', 'لا توجد مهنة بارزة للبطل'), ('لا أتذكر', '')]), True, True),
    (_PROF_YES_CARTOON, _mk('prof_type', 'ما نوع هذه المهنة؟', [
        ('طبيب أو ممرض', 'مهنته طبيب أو ممرض'), ('شرطي أو محقق', 'مهنته شرطي أو محقق'),
        ('معلم', 'مهنته معلم'), ('أخرى', 'له مهنة بارزة من نوع آخر'),
        ('لا أتذكر', '')]), True, True),
    (_CARTOON, _mk('villain', 'هل للقصة شرير أو خصم واضح؟', [
        ('نعم، شرير أو خصم واضح ومحدد', 'للقصة شرير أو خصم واضح ومحدد'),
        ('لا، الصراع داخلي أو ضد الظروف', 'الصراع في القصة داخلي أو ضد الظروف'),
        ('لا أتذكر', '')]), True, True),
    (_CARTOON, _mk('fame', 'هل هذا العمل مشهور أم أقل شهرة؟', [
        ('مشهور جدًا ومعروف على نطاق واسع', 'مشهور جدًا ومعروف على نطاق واسع'),
        ('متوسط الشهرة', 'متوسط الشهرة'),
        ('غير مشهور (نادر نسبيًا)', 'غير مشهور نسبيًا'), ('لا أتذكر', '')]), True, True),

    # ---- خاصة بالأنمي ----
    (_ANIME, _mk('art_style', 'ما أسلوب الرسم في العمل؟', [
        ('قديم (كلاسيكي)', 'أسلوب الرسم قديم كلاسيكي'), ('حديث', 'أسلوب الرسم حديث'),
        ('كلاسيكي ثم تغيّر إلى حديث', 'أسلوب الرسم كان كلاسيكيًا ثم تغيّر إلى حديث مع الوقت'),
        ('لا أتذكر', '')]), True, True),
    (_ANIME_EP, _mk('total_eps', 'كم يبلغ عدد حلقات العمل الإجمالي تقريبًا؟', [
        ('أقل من 26 حلقة', 'عدد حلقاته الإجمالي أقل من 26 حلقة'),
        ('من 26 إلى 100 حلقة', 'عدد حلقاته الإجمالي بين 26 و100 حلقة'),
        ('أكثر من 100 حلقة', 'عدد حلقاته الإجمالي أكثر من 100 حلقة'),
        ('لا أتذكر', '')]), True, True),
    (_ANIME, _mk('studio', 'هل تتذكر استوديو الإنتاج؟', [
        ('استوديو جيبلي', 'من إنتاج استوديو جيبلي'),
        ('استوديو تويي أنيميشن', 'من إنتاج استوديو تويي أنيميشن'),
        ('استوديو مابا (MAPPA)', 'من إنتاج استوديو مابا (MAPPA)'),
        ('استوديو آخر', 'من إنتاج استوديو آخر غير معروف تحديدًا'), ('لا أتذكر', '')]), True, True),

    # ---- خاصة بالكرتون غير الياباني ----
    (_CARTOON_REG, _mk(
        'cartoon_animals', 'هل شخصيات الكرتون حيوانات مجسّمة تتصرف كالبشر أم شخصيات بشرية؟', [
        ('حيوانات مجسّمة', 'شخصياته حيوانات مجسّمة تتصرف كالبشر'),
        ('شخصيات بشرية', 'شخصياته بشرية'), ('لا أتذكر', '')]), True, True),

    (_ALWAYS, _recall_detail, True),
]


def run_recall():
    return run_flow(RECALL_STEPS, {'mode': 'recall'})


_RECALL_EXTRA_KEYS = (
    'stuck', 'scene_type', 'char_type', 'idea_type', 'true_story', 'num_heroes', 'profession',
    'prof_type', 'villain', 'central_obj', 'ending', 'music', 'palette', 'fame', 'seasons_n', 'status',
    'ep_len', 'ep_link', 'platform', 'total_eps', 'locations', 'art_style', 'studio',
    'cartoon_animals')


def recall_query(a):
    kind = a.get('kind') or 'فيلم أو مسلسل'
    if kind == 'كرتون':
        kind = {'أنمي': 'أنمي ياباني', 'كرتون': 'كرتون (رسوم متحركة غير يابانية)'}.get(
            a.get('anim'), 'عمل رسوم متحركة (أنمي أو كرتون)')
        if a.get('format'):
            kind += ' (%s)' % a['format']
    hero = a.get('hero')
    if hero == 'البطل طفل أو مراهق' and a.get('hero2'):
        hero = a['hero2']
    bits = [v for v in (a.get('when'), a.get('country'), a.get('us_era'), a.get('tr_era'),
                        hero, a.get('trait'), a.get('place')) if v]
    if a.get('topics'):
        bits.append('الموضوع: ' + '، '.join(a['topics']))
    for k in _RECALL_EXTRA_KEYS:
        if a.get(k):
            bits.append(a[k])
    q = 'نسيت اسم %s%s' % (kind, (': ' + '، '.join(bits)) if bits else '')
    if a.get('detail'):
        q += '. تفصيل أتذكره: ' + a['detail']
    short = [a.get('kind') or 'عمل'] + [x for x in (a.get('country', '').replace('إنتاج ', ''),) if x] \
        + (a.get('topics') or [])[:2]
    if a.get('kind') == 'كرتون' and a.get('anim') in ('أنمي', 'كرتون'):
        short[0] = a['anim']
    return q, 'الذاكرة: ' + ' - '.join(short)


def _smart_summary_title(a):
    if a.get('random'):
        return 'أتحفني - %s' % ('أنمي' if a.get('anim') == 'anime'
                               else 'مسلسل' if a.get('kind') == 'tv' else 'فيلم')
    parts = ['مسلسل' if a.get('kind') == 'tv' else 'فيلم']
    if a.get('anim') == 'anime':
        parts.append('أنمي')
    elif a.get('anim') == 'cartoon':
        parts.append('كرتون')
    if a.get('genres'):
        parts.append('، '.join(GENRE_AR.get(g, g) for g in a['genres'][:2]))
    if a.get('liked'):
        parts.append('مشابه لـ %s' % a['liked'])
    return ' - '.join(parts)


def trending_titles(kind):
    try:
        d = tmdb('/trending/%s/week' % kind, lang='en-US')
        return [r.get('title') or r.get('name') for r in (d.get('results') or [])[:20]
                if (r.get('title') or r.get('name'))]
    except ConfigError:
        raise
    except Exception:
        return []


def smart_prompt(a, exclude):
    L = []
    if a.get('anim'):
        L.append('Requested content type: %s %s' % (
            'anime (Japanese animation)' if a['anim'] == 'anime'
            else 'Western / non-Japanese animation (cartoon)',
            'TV series' if a['kind'] == 'tv' else 'movie'))
    else:
        L.append('Requested content type: %s' % ('TV series' if a['kind'] == 'tv' else 'movie'))
    if a['kind'] == 'tv':
        L.append({'classic': 'Era: only series that FINISHED airing in 2010 or earlier',
                  'modern': 'Era: series that started in 2011 or later, OR long-running series that '
                            'are still airing new episodes today',
                  'any': 'Era: any'}[a['era']])
    else:
        L.append({'classic': 'Era: released in 2010 or earlier',
                  'modern': 'Era: released in 2011 or later',
                  'any': 'Era: any'}[a['era']])
    if a.get('with'):
        L.append('Watching: %s' % a['with'])
    if a.get('runtime'):
        L.append('Time available: %s' % a['runtime'])
    if a.get('anim') == 'anime':
        if a.get('anime_genres'):
            L.append('Anime genres / demographics (prefer titles combining several, otherwise '
                     'matching at least one): %s' % ', '.join(a['anime_genres']))
        else:
            L.append('Anime genre: any, surprise me')
        if a.get('episodes') in ('short', 'medium', 'long'):
            L.append({'short': 'Length: about 12-13 episodes in total',
                      'medium': 'Length: between 24 and 50 episodes in total',
                      'long': 'Length: more than 50 episodes in total'}[a['episodes']])
    if a.get('anim') == 'anime':
        pass
    elif a.get('genres'):
        L.append('Genres (prefer titles combining several, otherwise matching at least one): %s'
                 % ', '.join(GENRE_EN[g] for g in a['genres']))
    else:
        L.append('Genre: any, surprise me')
    L.append('Popularity: %s' % a.get('fame', 'any'))
    if a.get('world'):
        L.append('World: %s' % a['world'])
    if a.get('appeal'):
        L.append('Main appeal: %s' % a['appeal'])
    if a.get('awards'):
        L.append('Awards: %s' % a['awards'])
    if a['kind'] == 'movie' and a.get('standalone'):
        L.append('Franchise: %s' % a['standalone'])
    if a.get('liked'):
        L.append('Recently enjoyed (recommend similar, do not repeat it): %s' % a['liked'])
    if a['kind'] == 'tv':
        st_line = {'ended': 'Series status: must be finished, all seasons released',
                   'ongoing': 'Series status: must still be ongoing / returning'}.get(a.get('status'))
        if st_line:
            L.append(st_line)
        if a.get('seasons'):
            L.append({'one': 'Seasons: exactly 1', 'few': 'Seasons: 2 to 3',
                      'many': 'Seasons: 4 or more', 'any': 'Seasons: any'}[a['seasons']])
    if a.get('country') in COUNTRY_EN:
        L.append('Country / region of origin (strict, every title must come from here): %s'
                 % COUNTRY_EN[a['country']])
    if a.get('mood'):
        L.append('Viewer mood right now: %s' % a['mood'])
        if a.get('genres'):
            L.append('Priority rule: the requested genres are mandatory and come first; the viewer '
                     'mood only adjusts the tone within those genres. If they clash, follow the genres.')
    if a.get('pace'):
        L.append('Pacing: %s' % a['pace'])
    if a.get('real'):
        L.append('Story basis: %s' % a['real'])
    if a.get('rating') in ('7.5', '6.5'):
        L.append('Quality: only well-reviewed titles, average rating %s/10 or higher' % a['rating'])
    L.append('Requested number of candidates: %d' % (int(a.get('count') or 10) + 4))
    if a.get('trending'):
        tr = trending_titles(a['kind'])
        if tr:
            L.append('Currently trending (prefer these when they fit): %s' % '; '.join(tr))
    if setting_bool('exclude_explicit', True):
        L.append(ADULT_CLAUSE)
    if exclude:
        L.append('Excluded titles (already suggested): %s' % '; '.join(exclude))
    return '\n'.join(L)


def _tv_details(item):
    try:
        d = tmdb('/tv/%d' % item['id'])
        item['status'] = d.get('status') or ''
        item['seasons'] = int(d.get('number_of_seasons') or 0)
        item['episodes'] = int(d.get('number_of_episodes') or 0)
        item['last_year'] = to_year(d.get('last_air_date'))
    except ConfigError:
        raise
    except Exception:
        item['status'] = ''
        item['seasons'] = 0
        item['episodes'] = 0
        item['last_year'] = 0
    return item


def _genre_ok(item, a):
    keys = a.get('genres') or []
    if not keys:
        return True
    ids = set()
    for k in keys:
        m = GENRE_IDS[k][item['type']]
        if not m:
            return True
        ids |= m
    return bool(ids & set(item.get('genres') or []))


def _era_ok(item, era):
    if era not in ('classic', 'modern'):
        return True
    first = item.get('year') or 0
    if item.get('type') != 'tv':
        if era == 'classic':
            return not (first and first > 2010)
        return not (first and first < 2011)
    st = item.get('status', '')
    ongoing = st in ('Returning Series', 'In Production')
    if era == 'classic':
        if st:
            return st in ('Ended', 'Canceled') and (item.get('last_year') or first) <= 2010
        return not (first and first > 2010)
    return (first >= 2011) or ongoing or not first


ARAB = {'SA', 'AE', 'EG', 'KW', 'QA', 'BH', 'OM', 'JO', 'LB', 'SY', 'IQ', 'PS', 'MA', 'DZ', 'TN',
        'LY', 'SD', 'YE', 'MR', 'SO', 'DJ', 'KM'}
EUROPE = {'GB', 'FR', 'DE', 'ES', 'IT', 'SE', 'DK', 'NO', 'FI', 'IS', 'NL', 'BE', 'LU', 'AT', 'CH',
          'IE', 'PT', 'GR', 'PL', 'CZ', 'SK', 'HU', 'RO', 'BG', 'HR', 'RS', 'SI', 'BA', 'ME', 'MK',
          'AL', 'EE', 'LV', 'LT', 'UA', 'BY', 'MD', 'CY', 'MT', 'XK'}
EU_LANGS = {'fr', 'de', 'es', 'it', 'sv', 'da', 'no', 'nb', 'fi', 'is', 'nl', 'pt', 'el', 'pl', 'cs',
            'sk', 'hu', 'ro', 'bg', 'hr', 'sr', 'sl', 'et', 'lv', 'lt', 'uk', 'ga'}


def _country_ok(item, c):
    if c in (None, '', 'any'):
        return True
    codes = set(item.get('countries') or [])
    lang = item.get('lang') or ''
    if c == 'us':
        return ('US' in codes) if codes else lang == 'en'
    if c == 'kr':
        return 'KR' in codes or lang == 'ko'
    if c == 'tr':
        return 'TR' in codes or lang == 'tr'
    if c == 'ar':
        return bool(codes & ARAB) or lang == 'ar'
    if c == 'eu':
        return bool(codes & EUROPE) if codes else lang in EU_LANGS
    return True


def _smart_ok(item, a, level=0):
    if item['type'] != a['kind']:
        return False
    if not _era_ok(item, a['era']):
        return False
    if not _country_ok(item, a.get('country')):
        return False
    if level < 2 and a.get('rating') in ('7.5', '6.5') and (item.get('rating') or 0) < float(a['rating']):
        return False
    if a.get('anim'):
        if 16 not in (item.get('genres') or []):
            return False
        japanese = item.get('lang') == 'ja'
        if (a['anim'] == 'anime') != japanese:
            return False
    if level < 1 and not _genre_ok(item, a):
        return False
    if a['kind'] == 'tv':
        st = item.get('status', '')
        if a.get('status') == 'ended' and st not in ('Ended', 'Canceled'):
            return False
        if a.get('status') == 'ongoing' and st not in ('Returning Series', 'In Production'):
            return False
    if a['kind'] == 'tv' and level < 2:
        ne = item.get('episodes', 0)
        er = a.get('episodes', 'any')
        if ne and ((er == 'short' and ne > 15) or (er == 'medium' and not 16 <= ne <= 50)
                   or (er == 'long' and ne <= 50)):
            return False
        n = item.get('seasons', 0)
        rule = a.get('seasons', 'any')
        if (rule == 'one' and n != 1) or (rule == 'few' and not 2 <= n <= 3) or (rule == 'many' and n < 4):
            return False
    return True


def random_recommend(a, exclude):
    """Surprise mode: no AI call, a random popular title from TMDB discover."""
    t0 = time.time()
    kind = a['kind']
    params = {'sort_by': 'popularity.desc', 'include_adult': 'false' if setting_bool('exclude_explicit', True) else 'true',
              'vote_count.gte': 400, 'vote_average.gte': 6.5,
              'page': random.randint(1, 15)}
    if a.get('anim') == 'anime':
        params['with_genres'] = 16
        params['with_original_language'] = 'ja'
    with Busy('مِرقاب يختار لك…'):
        results = tmdb('/discover/%s' % kind, params).get('results') or []
        random.shuffle(results)
        items = []
        for r in results:
            it = build_item(kind, r)
            if it['title'] and it['title'] not in exclude and it['poster']:
                items.append(it)
        items = items[:12]
        if items:
            with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                list(ex.map(enrich, items))
                if setting_bool('exclude_explicit', True):
                    flags = list(ex.map(is_explicit, items))
                    items = [it for it, bad in zip(items, flags) if not bad]
        _log_details(items)
    TIMING.pop('ai', None)
    TIMING['tmdb'] = '%.1f ث' % (time.time() - t0)
    return items[:10]


def smart_recommend(a, exclude, prefer_last=False):
    if a.get('random'):
        return random_recommend(a, exclude)
    n = int(a.get('count') or 10)
    with Busy('مِرقاب يختار لك…'):
        text = ai_generate(smart_prompt(a, exclude), system=SMART_SYSTEM, prefer_last=prefer_last)
        entries = parse_entries(text, n + 4)
        for e in entries:
            e['type'] = a['kind']
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            pool, err = resolve_entries(entries, ex)
            if not pool and err:
                raise err
            if a['kind'] == 'tv':
                pool = list(ex.map(_tv_details, [p for p in pool if p['type'] == 'tv']))
    _log_details(pool)
    chosen = []
    for level in (0, 1, 2):
        for p in pool:
            if p not in chosen and _smart_ok(p, a, level):
                chosen.append(p)
        if len(chosen) >= 4:
            break
    return chosen[:n]


def show_smart(a, exclude, nonce='', more=False):
    sk = 'sess:%s' % hashlib.md5(json.dumps([a, exclude, nonce], ensure_ascii=False,
                                           sort_keys=True).encode('utf-8')).hexdigest()
    picks = cache_get(sk, 6 * 3600)           # re-entering the same page must not ask the AI again
    from_cache = bool(picks)
    if not picks:
        picks = smart_recommend(a, exclude, prefer_last=more)
    if picks and not from_cache:
        _cache_force(sk, picks)
    if not picks:
        ok_dialog('لم يجد مِرقاب أعمالًا مطابقة. جرّب تغيير بعض إجاباتك.')
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        return

    if not from_cache:
        save_history({'mode': 'smart', 'title': _smart_summary_title(a), 'items': picks})

    xbmcplugin.setPluginCategory(HANDLE, 'اقتراحات مِرقاب')
    xbmcplugin.setContent(HANDLE, 'videos')
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    warn_if_no_helper()
    shown = list(exclude)
    for it in picks:
        add_media_item(it)
        shown.append(it['title'])
    more = xbmcgui.ListItem(label='اقتراحات أخرى')
    more.setArt({'icon': ICON, 'thumb': ICON, 'fanart': FANART})
    xbmcplugin.addDirectoryItem(
        HANDLE, build_url(action='smart_more', a=json.dumps(a, ensure_ascii=False),
                          ex=json.dumps(shown[-30:], ensure_ascii=False), n=int(time.time())),
        more, isFolder=True)
    xbmcplugin.endOfDirectory(HANDLE)
    show_timing()


# --------------------------------------------------------------------------
# Router
# --------------------------------------------------------------------------
def _bg(name):
    p = os.path.join(MEDIA, 'bg_%s.jpg' % name)
    return p if os.path.exists(p) else FANART


def _menu_item(label, params, image, plot, folder=True, bg=None):
    li = xbmcgui.ListItem(label=label)
    li.setArt({'icon': image, 'thumb': image, 'poster': image, 'fanart': bg or FANART})
    try:
        tag = li.getVideoInfoTag()
        if hasattr(tag, 'setPlot'):
            tag.setPlot(plot)
        else:
            li.setInfo('video', {'plot': plot})
    except Exception:
        pass
    if not folder:
        li.setProperty('IsPlayable', 'false')
    xbmcplugin.addDirectoryItem(HANDLE, build_url(**params), li, isFolder=folder)


def main_menu():
    ensure_favourite_added()
    xbmcplugin.setPluginCategory(HANDLE, NAME)
    stamp = int(time.time() * 1000)        # new on every visit of the menu: tells a fresh entry from a re-open
    _menu_item('[COLOR FFFFC857]مِرقاب الذكي[/COLOR]', {'action': 'smart', 't': stamp},
               os.path.join(MEDIA, 'smart_old.png'), SMART_DESC,
               bg=_bg('smart'))
    _menu_item('[COLOR FF5AB4FF]مِرقاب العادي[/COLOR]', {'action': 'search', 't': stamp},
               os.path.join(MEDIA, 'search_old.png'), SEARCH_DESC,
               bg=_bg('search'))
    _menu_item('[COLOR FFB794F6]مِرقاب الذاكرة[/COLOR]', {'action': 'recall', 't': stamp},
               os.path.join(MEDIA, 'icon_recall_old.png'), RECALL_DESC,
               bg=_bg('recall'))
    _menu_item('[COLOR FF3FD1C0]سجل البحث[/COLOR]', {'action': 'history'},
               os.path.join(MEDIA, 'history_old.png'), HISTORY_DESC,
               bg=_bg('history'))
    _menu_item('[COLOR FFB0BEC5]الإعدادات[/COLOR]', {'action': 'settings'},
               os.path.join(MEDIA, 'settings_old.png'), SETTINGS_DESC, folder=False,
               bg=_bg('settings'))
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


def _set_mode(action, params):
    global MODE_NAME
    lab = params.get('l') or ''
    if action in ('smart', 'smart_more'):
        MODE_NAME = 'مِرقاب الذكي'
    elif action == 'recall' or (action in ('results', 'more', 'refine') and lab.startswith('الذاكرة')):
        MODE_NAME = 'مِرقاب الذاكرة'
    elif action in ('search', 'results', 'more', 'refine'):
        MODE_NAME = 'مِرقاب العادي'
    else:
        MODE_NAME = NAME


def router(paramstring):
    params = dict(urllib.parse.parse_qsl(paramstring.lstrip('?')))
    action = params.get('action')
    _set_mode(action, params)
    cache_prune()
    if action not in ('show_log', 'upload_log', 'clear_log', 'reset_models', 'clear_cache', 'show_license', 'set_key', 'set_priority', None):
        log('--- %s  v%s' % (action, _version()))
    try:
        if action == 'show_log':
            show_log()
        elif action == 'upload_log':
            upload_log()
        elif action == 'clear_log':
            clear_log()
        elif action == 'reset_models':
            reset_models()
        elif action == 'clear_cache':
            clear_cache()
            xbmcgui.Dialog().notification(NAME, 'تم مسح الذاكرة المؤقتة', xbmcgui.NOTIFICATION_INFO)
        elif action == 'show_license':
            show_license()
        elif action == 'set_key':
            handle_set_key(params.get('key_id', ''), params.get('title', 'إدخال القيمة'))
        elif action == 'set_priority':
            handle_set_priority()
        elif action == 'set_cache_hours':
            handle_set_cache_hours()
        elif action == 'history':
            show_history_menu()
        elif action == 'open_history':
            open_history_entry(int(params.get('index', -1)))
        elif action == 'clear_history':
            clear_history()
        elif action == 'delete_history':
            delete_history(int(params.get('index', -1)))
        elif action == 'search':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            tkey = 'run:search:%s' % params.get('t', '')
            saved = cache_get(tkey, 6 * 3600) if params.get('t') else None
            if saved:                              # same page re-opened (Back / refresh): no new question
                return show_results(saved['q'], 1)
            q = ask_text('صِف ما تريد مشاهدته (مثال: مسلسل عن معلم كيمياء صار تاجر مخدرات)').strip()
            show_results(q, 1)
            if params.get('t') and q:
                _cache_force(tkey, {'q': q})
            return
        elif action == 'recall':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            stamp = params.get('t', '')
            tkey = 'run:recall:%s' % stamp
            saved = cache_get(tkey, 6 * 3600) if stamp else None
            if saved:
                return show_results(saved['q'], 1, saved.get('l') or None,
                                    recall_resume=saved.get('rt'), min_items=10)
            ans = run_recall()
            if not ans:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            resume = ans.pop('_resume', None)
            if resume and stamp:
                cache_set('recall_resume:%s' % stamp,
                         {'a': ans, 'trail': resume['trail'], 'i': resume['i']})
            q, lab = recall_query(ans)
            show_results(q, 1, lab, recall_resume=(stamp if resume else None), min_items=10)
            if stamp:
                _cache_force(tkey, {'q': q, 'l': lab, 'rt': stamp if resume else ''})
            return
        elif action == 'resume_recall':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            rt = params.get('rt', '')
            saved = cache_get('recall_resume:%s' % rt, 6 * 3600) if rt else None
            if not saved:
                ok_dialog('انتهت صلاحية استكمال هذه الأسئلة. ابدئي بحثًا جديدًا من مِرقاب الذاكرة.')
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            ans = run_flow(RECALL_STEPS, dict(saved['a']), resume=(saved['trail'], saved['i']))
            if not ans:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            resume2 = ans.pop('_resume', None)
            new_stamp = str(int(time.time() * 1000))
            if resume2:
                cache_set('recall_resume:%s' % new_stamp,
                         {'a': ans, 'trail': resume2['trail'], 'i': resume2['i']})
            q, lab = recall_query(ans)
            return show_results(q, 1, lab, recall_resume=(new_stamp if resume2 else None),
                               min_items=10)
        elif action == 'refine':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            tkey = 'run:refine:%s' % params.get('t', '')
            saved = cache_get(tkey, 6 * 3600) if params.get('t') else None
            if saved:
                return show_results(saved['q'], 1, saved.get('l') or None)
            extra = ask_text('أضف تفصيلًا جديدًا تتذكره عن العمل').strip()
            if not extra:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            q2 = '%s - %s' % (params.get('q', ''), extra)
            lab = (params.get('l') + ' + تفصيل') if params.get('l') else None
            show_results(q2, 1, lab)
            if params.get('t'):
                _cache_force(tkey, {'q': q2, 'l': lab or ''})
            return
        elif action == 'more':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            show_more(params.get('q', ''), params.get('l') or None,
                      json.loads(params.get('ex', '[]')), params.get('n', ''))
        elif action == 'smart':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            tkey = 'run:smart:%s' % params.get('t', '')
            saved = cache_get(tkey, 6 * 3600) if params.get('t') else None
            if saved:                              # same page re-opened (Back / refresh): no new questions
                return show_smart(saved['a'], saved['ex'], saved['n'])
            answers = run_questionnaire()
            if not answers:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            ex = [answers['liked']] if answers.get('liked') else []
            nonce = str(int(time.time()))
            show_smart(answers, ex, nonce)
            if params.get('t'):
                _cache_force(tkey, {'a': answers, 'ex': ex, 'n': nonce})
        elif action == 'smart_more':
            show_smart(json.loads(params.get('a', '{}')), json.loads(params.get('ex', '[]')),
                       params.get('n', ''), more=True)
        elif action == 'results':
            show_results(params.get('q', ''), int(params.get('page', 1) or 1), params.get('l') or None)
        elif action == 'settings':
            ADDON.openSettings()
        else:
            main_menu()
    except ConfigError as e:
        ok_dialog(str(e))
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    except ApiError as e:
        log('API error: [%s] %s' % (e.service, e))
        ok_dialog('تعذّر إكمال الطلب.\n[%s] %s' % (e.service or 'الشبكة', e))
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    except Exception as e:
        tb = traceback.format_exc().strip().splitlines()[-6:]
        log('Unexpected error: %s: %s | %s' % (type(e).__name__, e, ' / '.join(t.strip() for t in tb)))
        ok_dialog('حدث خطأ غير متوقع.\n%s: %s' % (type(e).__name__, e))
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)


if __name__ == '__main__':
    router(sys.argv[2] if len(sys.argv) > 2 else '')
