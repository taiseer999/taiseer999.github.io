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
                pct += 1
            try:
                self.bg.update(pct, MODE_NAME, self.message)
            except Exception:
                pass
            if self._stop.wait(1.0):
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
            d = tmdb('/movie/%d' % item['id'], {'append_to_response': 'release_dates,external_ids,keywords'})
            item['runtime'] = int(d.get('runtime') or 0)
            item['mpaa'] = _us_cert_movie(d)
            item['countries'] = [c.get('iso_3166_1') for c in (d.get('production_countries') or [])
                                 if c.get('iso_3166_1')]
        else:
            d = tmdb('/tv/%d' % item['id'], {'append_to_response': 'content_ratings,external_ids,keywords'})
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
            item['status'] = d.get('status') or ''
            item['last_year'] = to_year(d.get('last_air_date'))
            item['countries'] = list(d.get('origin_country') or []) or [
                c.get('iso_3166_1') for c in (d.get('production_countries') or [])
                if c.get('iso_3166_1')]
        item['genre_names'] = [g.get('name') for g in (d.get('genres') or []) if g.get('name')]
        if d.get('genres'):
            item['genres'] = [g.get('id') for g in d['genres'] if g.get('id')]
        kw = d.get('keywords') or {}
        item['kw'] = [str(k.get('name', '')).lower() for k in (kw.get('keywords') or kw.get('results') or [])]
        item['studios'] = [str(c.get('name', '')).lower() for c in
                           (d.get('production_companies') or []) + (d.get('networks') or [])]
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
# Fixed colour per option position (never repeated); recurring options keep their own colour.
OPTION_COLORS = ['FF4FC3F7', 'FFFFA726', 'FFB388FF', 'FFF48FB1', 'FFFFEE58', 'FF4DB6AC',
                 'FFFF8A65', 'FFD4E157', 'FFFFCCBC', 'FFEA80FC', 'FFBCAAA4', 'FF9FA8DA']
ANY_LIKE = (ANY, 'لا أذكر', 'لا أتذكر')


def colorize(labels):
    out, n = [], 0
    for l in labels:
        if l == SEARCH_NOW_LABEL:
            out.append('[B][COLOR FF00E676]%s[/COLOR][/B]' % l)
        elif l == BACK_LABEL:
            out.append('[COLOR FF78909C]%s[/COLOR]' % l)
        elif l in ANY_LIKE:
            out.append('[COLOR FFCFD8DC]%s[/COLOR]' % l)
        else:
            out.append('[COLOR %s]%s[/COLOR]' % (OPTION_COLORS[n], l) if n < len(OPTION_COLORS) else l)
            n += 1
    return out


def _confirm_search_now():
    return xbmcgui.Dialog().yesno(
        'تنبيه',
        'يمكنك إكمال الأسئلة المتبقية الآن، أو البحث مباشرة بالمعلومات المتوفرة حاليًا. '
        'وإذا بحثت الآن ولم تظهر النتيجة المطلوبة، يمكنك إكمال الأسئلة لاحقًا من خلال '
        'رابط «استكمال الأسئلة» في صفحة النتائج.',
        nolabel='استكمال الأسئلة', yeslabel='ابحث')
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
        shown = colorize(labels + ([BACK_LABEL] if extra_back else [])
                         + ([SEARCH_NOW_LABEL] if extra_search else []))
        idx = None
        if any(descs):                      # two-line rows: the explanation under each choice
            try:
                items = [xbmcgui.ListItem(label=l, label2=d)
                         for l, d in zip(shown, descs + [''] * (len(shown) - len(descs)))]
                idx = xbmcgui.Dialog().select(head, items, useDetails=True)
            except Exception as e:
                log('details select failed: %s' % e)
                idx = None
        if idx is None:
            idx = xbmcgui.Dialog().select(head, shown)
        if idx < 0:
            return None
        n = len(options)
        if extra_back and idx == n:
            return BACK
        if extra_search and idx == (n + 1 if extra_back else n):
            if _confirm_search_now():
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
        sn = steps[i][3] if len(steps[i]) > 3 else False
        f.allow_search_now = bool(sn(a) if callable(sn) else sn)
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



def _pick_genres(heading, labels, surprise_idx, can_back=False, preselect=None, warn=True,
                 search_now=False, icons=None):
    """Multi-select (coloured). With `warn`, more than 3 picks asks to continue or re-pick.
    Returns the selected indexes, BACK, SEARCH_NOW or None (cancelled)."""
    dialog = xbmcgui.Dialog()
    prev = [i for i in (preselect or []) if 0 <= i < len(labels)]
    extra = ([BACK_LABEL] if can_back else []) + ([SEARCH_NOW_LABEL] if search_now else [])
    ls = colorize(list(labels) + extra)
    back_idx = len(labels) if can_back else -1
    sn_idx = len(labels) + (1 if can_back else 0) if search_now else -1
    items = None
    if icons and any(icons):
        try:
            items = []
            for i, l in enumerate(ls):
                li = xbmcgui.ListItem(label=l)
                ic = icons[i] if i < len(icons) else ''
                if ic:
                    li.setArt({'icon': ic, 'thumb': ic})
                items.append(li)
        except Exception as e:
            log('icon items failed: %s' % e)
            items = None
    while True:
        sel = None
        if items is not None:
            try:
                sel = dialog.multiselect(heading, items, 0, prev or [], True)
            except Exception as e:
                log('multiselect with icons failed: %s' % e)
                items = None
                continue
        else:
            try:
                sel = dialog.multiselect(heading, ls, 0, prev) if prev else dialog.multiselect(heading, ls)
            except TypeError:
                sel = dialog.multiselect(heading, ls)
        if sel is None:
            return None
        if back_idx in sel:
            return BACK
        if sn_idx in sel:
            if _confirm_search_now():
                return SEARCH_NOW
            prev = [i for i in sel if i != sn_idx]
            continue
        if warn and sel and surprise_idx not in sel and len(sel) > 3:
            if dialog.yesno(NAME, 'كلما زاد عدد التصنيفات، قلّت دقة الاقتراحات.',
                            nolabel='إعادة اختيار التصنيفات', yeslabel='موافق'):
                return sel
            prev = list(sel)
            continue
        return sel


def _step_kind(f, a):
    v = f.ask('ماذا تودّ أن تشاهد الآن؟',
              [('فيلم', 'movie'), ('مسلسل', 'tv'), ('أنمي (رسوم متحركة يابانية)', 'anime'),
               ('رسوم متحركة (كرتون غير ياباني)', 'cartoon'),
               ('أتحفني (مِرقاب سيختار لك)', 'surprise')])
    if v is None or v is BACK:
        return v
    a.clear()
    a['path'] = v
    a['anim'] = v if v in ('anime', 'cartoon') else ''
    if v in ('movie', 'tv'):
        a['kind'] = v
    if v != 'surprise':
        a['mode'] = 'v2'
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


def _step_anime_kind(f, a):
    v = f.ask('ماذا تفضّل من الأنمي؟',
              [('مسلسل أنمي (حلقات)', 'tv'), ('فيلم أنمي', 'movie'),
               ('أتحفني (مِرقاب سيختار لك)', 'any')])
    if v is None or v is BACK:
        return v
    a['kind'] = random.choice(['tv', 'movie']) if v == 'any' else v
    return True


def _step_cartoon_kind(f, a):
    v = f.ask('هل تريد فيلمًا أم مسلسلًا؟', [('فيلم', 'movie'), ('مسلسل', 'tv'), (ANY, 'any')])
    if v is None or v is BACK:
        return v
    a['kind'] = random.choice(['tv', 'movie']) if v == 'any' else v
    return True


def _mk_multi(key, text, options, warn=False, none_code=None, icons=None):
    """Multi-select step. options: [(label, code)]; an (ANY, ...) entry or `none_code`
    means no constraint. Stores the list of picked codes (empty = no constraint)."""
    def fn(f, a):
        opts = options(a) if callable(options) else options
        labels = [o[0] for o in opts]
        any_idx = labels.index(ANY) if ANY in labels else -1
        sel = _pick_genres(f.head(text(a) if callable(text) else text), labels, any_idx,
                           f.can_back, f.sel.get(key), warn=warn, search_now=f.allow_search_now,
                           icons=icons([o[1] for o in opts]) if icons else None)
        if sel is None or sel is BACK or sel is SEARCH_NOW:
            return sel
        f.sel[key] = list(sel)
        codes = [opts[i][1] for i in sel if i != any_idx]
        if (any_idx >= 0 and any_idx in sel) or (none_code and none_code in codes):
            codes = []
        a[key] = codes
        return True
    return fn


def _step_genres(f, a):
    """Anime categories (multi-select)."""
    src = ANIME_GENRES
    labels = [g[1] for g in src] + [ANY]
    sel = _pick_genres(f.head('ما التصنيفات التي تفضّلها؟ (يمكنك اختيار أكثر من تصنيف)'),
                       labels, len(src), f.can_back, f.sel.get('genres'))
    if sel is None or sel is BACK:
        return sel
    none = (not sel) or len(src) in sel
    f.sel['genres'] = list(sel)
    a['genres'] = []
    a['anime_genres'] = [] if none else [src[i][2] for i in sel]
    return True


def _step_liked(f, a):
    anime = a.get('anim') == 'anime'
    v = f.ask('هل يوجد أنمي أعجبك مؤخرًا؟' if anime else 'هل يوجد عمل أعجبك وتريد ما يشبهه؟',
              [('نعم، سأكتب اسمه', 'yes'), (ANY, 'no')])
    if v is None or v is BACK or v is SEARCH_NOW:
        return v
    a['liked'] = (ask_text('اكتب اسم الأنمي الذي أعجبك' if anime else 'اكتب اسم العمل الذي أعجبك')
                  if v == 'yes' else '')
    return True


# ---- shared option lists ------------------------------------------------------
ERA_OPTS = [('جديد (آخر سنتين)', 'new'), ('حديث (من 2015)', 'recent'),
            ('الألفينات (2000–2014)', '2000s'), ('التسعينيات', '90s'),
            ('كلاسيكي (قبل 1990)', 'classic'), (ANY, 'any')]
MAIN_COUNTRY_OPTS = [('أمريكي', 'us'), ('أوروبي', 'eu'), ('آسيوي (كوري، ياباني، صيني...)', 'asia'),
                     ('تركي', 'tr'), ('عربي', 'ar'), ('هندي', 'in'), (ANY, 'any')]
ASIA_SUB_OPTS = [('كوري', 'kr'), ('ياباني', 'jp'), ('صيني', 'cn'), ('تايلندي', 'th'),
                 ('تايواني', 'tw'), (ANY, 'any')]
EU_SUB_OPTS = [('بريطاني', 'gb'), ('فرنسي', 'fr'), ('إسباني', 'es'), ('إيطالي', 'it'),
               ('ألماني', 'de'), ('إسكندنافي (السويد والنرويج والدنمارك)', 'nordic'),
               ('روسي وأوروبا الشرقية', 'east'), (ANY, 'any')]
CART_COUNTRY_OPTS = [('أمريكي', 'us'), ('أوروبي', 'eu'), ('آسيوي (غير ياباني)', 'asia'), (ANY, 'any')]

MOOD_OPTS = [
    ('ضحك وراحة', 'laugh', 'مواقف مضحكة من البداية للنهاية، بلا حزن ولا خوف'),
    ('تشويق وتوتر', 'tense', 'مطاردات وألغاز وخطر، ولا يُعرف ما سيحدث بعد المشهد التالي'),
    ('تأثّر وعمق عاطفي', 'moved', 'قصص إنسانية عن الحب والفقد والعائلة، قد تُبكي'),
    ('تفكير وتأمل', 'think', 'قصة تطرح أسئلة كبيرة عن الحياة والمجتمع وتبقى في البال بعد المشاهدة'),
    ('مشاهدة خفيفة', 'light', 'قصة بسيطة وسهلة المتابعة، تناسب وقت الأكل أو الاسترخاء'),
    (ANY, 'any')]
MOOD_AR = dict((o[1], o[0]) for o in MOOD_OPTS if o[1] != 'any')
MOOD_EN = {
    'laugh': 'wants to laugh and feel good: funny from start to finish, no sadness, no fear',
    'tense': 'wants suspense and tension: chases, mysteries and danger, never knowing what comes next',
    'moved': 'wants to be emotionally moved: human stories about love, loss and family',
    'think': 'wants something thought-provoking: big questions about life and society that stay '
             'with you after watching',
    'light': 'wants light, easy viewing: a simple story that is easy to follow while eating or relaxing',
}
MOOD_AVOID = {
    'laugh': 'Avoid horror, war, heavy or dark crime and tragedies.',
    'tense': 'Avoid pure comedies and pure romances.',
    'moved': 'Avoid horror, loud action-driven titles and slapstick comedy.',
    'think': 'Avoid slapstick comedy and mindless action.',
    'light': 'Avoid horror, violence, complicated plots and sad stories.',
}

WHO_OPTS = [('أنا وحدي', 'alone'), ('العائلة', 'family'), ('الأصدقاء', 'friends')]


def _kids_opts(a):
    adult_desc = ('بلا برامج أطفال' if a.get('anim') == 'cartoon'
                  else 'بلا رسوم متحركة ولا برامج أطفال')
    return [('لا، للكبار فقط', 'adults', adult_desc),
            ('أعمال عائلية فقط', 'family_only', 'مثل «كيف تروّض تنينك»، بلا برامج الصغار'),
            ('نعم، الكل', 'all', 'حتى برامج الصغار مثل «ماشا والدب»')]


EDU_EX_OPTS = [('الأغاني والمقاطع الموسيقية الكثيرة', 'music'), ('قصص الحب والإعجاب', 'love'),
               ('الرقص', 'dance'), ('اللباس غير المحتشم', 'clothing'), ('السحر والشعوذة', 'magic'),
               ('الألفاظ السيئة', 'language')]
EDU_EX_EN = {'music': 'frequent songs or musical numbers (musicals)',
             'love': 'romance, love stories or crushes',
             'dance': 'dancing scenes', 'clothing': 'immodest clothing (swimwear, revealing outfits)',
             'magic': 'magic, witchcraft or sorcery', 'language': 'bad language or swearing'}
PLATFORM_OPTS = [('نتفليكس (Netflix)', 'netflix'), ('ديزني (Disney)', 'disney'),
                 ('أبل تي في (Apple TV)', 'apple'), ('أمازون برايم (Amazon Prime)', 'amazon'),
                 ('إتش بي أو (HBO)', 'hbo'), ('لا أريد استبعاد شيء', 'none')]
PLATFORM_EN = {'netflix': 'Netflix', 'disney': 'Disney (incl. Pixar)', 'apple': 'Apple TV+',
               'amazon': 'Amazon (Prime Video, Amazon Studios)', 'hbo': 'HBO'}
PLATFORM_MARKS = {'netflix': ('netflix',), 'disney': ('disney', 'pixar'),
                  'apple': ('apple tv', 'apple studios', 'apple original'),
                  'amazon': ('amazon', 'prime video'), 'hbo': ('hbo',)}
PLATFORM_NETWORK_IDS = {'netflix': 213, 'disney': 2739, 'apple': 2552, 'amazon': 1024, 'hbo': 49}
_LOGOS = {'thread': None, 'urls': {}}


def _fetch_platform_logos():
    cached = cache_get('platform_logos', 30 * 86400)
    if cached:
        _LOGOS['urls'] = cached
        return
    urls = {}

    def one(item):
        code, nid = item
        try:
            path = tmdb('/network/%d' % nid, lang='en-US').get('logo_path') or ''
            return code, (IMG + 'w154' + path) if path else ''
        except Exception as e:
            log('logo FAIL %s: %s' % (code, str(e)[:60]))
            return code, ''
    with ThreadPoolExecutor(max_workers=5) as ex:
        for code, url in ex.map(one, PLATFORM_NETWORK_IDS.items()):
            if url:
                urls[code] = url
    _LOGOS['urls'] = urls
    if len(urls) == len(PLATFORM_NETWORK_IDS):
        _cache_force('platform_logos', urls)


def prefetch_platform_logos():
    """Started with the questionnaire, so the logos are ready long before that question."""
    if _LOGOS['thread'] is None:
        t = threading.Thread(target=_fetch_platform_logos)
        t.daemon = True
        _LOGOS['thread'] = t
        t.start()


def _platform_icons(codes):
    t = _LOGOS['thread']
    if t is not None:
        t.join(3)                      # never keep the question waiting more than 3 seconds
    return [_LOGOS['urls'].get(c, '') for c in codes]


SEX_EX_OPTS = [('الأعمال التي تدور حول المحتوى الجنسي', 'theme'),
               ('المشاهد الجنسية الصريحة', 'explicit'), ('مشاهد العُري', 'nudity'),
               ('الإيحاءات والألفاظ الجنسية', 'innuendo'), ('لا أريد استبعاد شيء', 'none')]
SEX_EX_EN = {'theme': 'titles centred on sexual content', 'explicit': 'explicit sex scenes',
             'nudity': 'nudity', 'innuendo': 'sexual innuendo or sexual language'}
SEX_EX_KW = {'theme': {'erotic', 'erotica', 'sexuality', 'sex', 'sexual obsession', 'prostitution',
                       'sex worker', 'erotic movie'},
             'explicit': {'sex scene', 'explicit sex', 'softcore', 'erotic thriller'},
             'nudity': {'nudity', 'female nudity', 'male nudity', 'full frontal nudity', 'topless'},
             'innuendo': {'sexual humor', 'innuendo', 'sex comedy'}}
EDU_EX_KW = {'dance': {'dance', 'dancing', 'dancer', 'dance performance'},
             'magic': {'magic', 'witch', 'witchcraft', 'sorcery', 'wizard', 'sorcerer', 'magician'},
             'clothing': {'bikini', 'nudity', 'lingerie', 'swimsuit'}}


def _runtime_text(a):
    return 'كم من الوقت لديك؟' if _movie(a) else 'كم مدة الحلقة التي تناسبك؟'


def _runtime_opts(a):
    if _movie(a):
        return [('حتى ساعة و45 دقيقة', '105'), ('حتى ساعتين وربع', '135'), (ANY, '0')]
    return [('حتى 30 دقيقة', '30'), ('حتى ساعة', '60'), (ANY, '0')]


FAME_OPTS = [('مشهورة ومتداولة', 'well-known, popular titles'),
             ('جواهر مخفية', 'hidden gems that few people have heard of'),
             (ANY, 'a mix, surprise me')]
CART_WANT_OPTS = [('ضحك ومرح', 'comedy and fun'), ('مغامرة وحماس', 'adventure and excitement'),
                  ('قصة مؤثرة', 'a touching, emotional story'), ('خيال وسحر', 'fantasy and magic'),
                  (ANY, 'any')]
ART_OPTS = [('مجسّم ثلاثي الأبعاد (3D)، مثل بيكسار', '3D computer animation (CGI, like Pixar)'),
            ('مرسوم باليد (2D)، مثل ديزني القديمة',
             'traditional hand-drawn 2D animation (like classic Disney)'),
            (ANY, 'any')]


def _appeal_opts(a):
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
    return [('فيلم مستقل', 'a standalone film with a complete story'),
            ('جزء من سلسلة', 'part of a film series or franchise'), (ANY, 'any')]


def _status_text(a):
    return ('هل تريد أن يكون الأنمي منتهيًا أم مستمرًا؟' if a.get('anim') == 'anime'
            else 'هل تريد مسلسلًا منتهيًا أم مستمرًا؟')


def _status_opts(a):
    if a.get('anim') == 'anime':
        return [('منتهٍ (اكتملت جميع حلقاته)', 'ended', 'يمكنك مشاهدته كاملًا الآن'),
                ('مستمر (ما زالت حلقاته تُعرض)', 'ongoing',
                 'تصدر حلقات جديدة، وقد يلزم انتظار الباقي'), (ANY, 'any')]
    return [('منتهٍ', 'ended'), ('مستمر', 'ongoing'), (ANY, 'any')]


def _trend_opts(a):
    return [('نعم، الأنمي الذي يتحدث عنه الناس الآن', 'yes'), (ANY, 'no')]


# ---- mood branches: (key, question, options, multi, when) --------------------
# options: (label, code, english) ; code 'any' = no preference
_ANYO = (ANY, 'any', '')
BRANCHES = {
    'laugh': [
        ('standup', 'هل تريد عرضًا كوميديًا حيًا على المسرح؟', [
            ('نعم، عرض مسرحي (ستاند أب، مسرحية...)', 'yes',
             'a live comedy show on stage: a stand-up comedy special or a filmed comedy play '
             '(not a scripted film or series)'),
            ('لا، فيلم أو مسلسل بقصة', 'no', 'a scripted film or series with a story, not a stage show'),
            _ANYO], False, None),
        ('source', 'من أين يأتيك الضحك أكثر؟', [
            ('من الكلام والردود السريعة', 'talk', 'humour driven by dialogue, wit and quick comebacks'),
            ('من الحركات والمواقف', 'acts', 'humour driven by physical comedy and situations'),
            _ANYO], False, lambda a: a.get('b_standup') != 'yes'),
        ('message', 'هل تحب أن يحمل الضحك فكرة أو رسالة؟', [
            ('نعم، ضحك وفكرة معًا', 'yes', 'comedy that also carries an idea or a message'),
            ('لا، ضحك للضحك فقط', 'no', 'pure comedy just for laughs, no message'),
            _ANYO], False, lambda a: a.get('b_standup') != 'yes'),
        ('local', 'هل تحب الكوميديا المحلية بنكاتها الخاصة أم العالمية؟', [
            ('محلية، تعتمد على ثقافة البلد ولهجته', 'local',
             'local comedy rooted in its own country\'s culture and dialect'),
            ('عالمية، يفهمها أي شخص', 'global', 'universal comedy that anyone can understand'),
            _ANYO], False, lambda a: a.get('b_standup') != 'yes'),
        ('with', 'تريد الضحك مع ماذا؟', [
            ('مع قصة حب', 'love', 'comedy combined with a love story (romantic comedy)'),
            ('مع أكشن ومغامرة', 'action', 'comedy combined with action and adventure'),
            ('مع دراما خفيفة', 'drama', 'comedy combined with light drama'),
            ('ضحك فقط', 'pure', 'pure comedy only'),
            _ANYO], False, lambda a: a.get('b_standup') != 'yes'),
    ],
    'tense': [
        ('source', 'من أين يأتيك التشويق أكثر؟', [
            ('من لغز أحاول حلّه مع البطل', 'puzzle', 'a mystery or puzzle to solve along with the hero'),
            ('من مطاردة وخطر مستمر', 'chase', 'chases and constant danger'),
            ('من ألعاب العقل ومفاجآت لا أتوقعها', 'mind', 'mind games and twists you never see coming'),
            _ANYO], True, None),
        ('worlds', 'ما عالم التشويق الذي يشدّك؟', [
            ('جرائم وتحقيقات', 'crime', 'crime and investigations'),
            ('تجسس ومخابرات', 'spy', 'espionage and intelligence agencies'),
            ('محاكم وقضايا', 'court', 'courtrooms and legal cases'),
            ('سرقات كبرى', 'heist', 'big heists'),
            ('عالم الإنترنت والاختراق', 'cyber', 'the internet and hacking'),
            _ANYO], True, None),
        ('killer', 'هل تريد أن يبقى المجرم مجهولًا؟', [
            ('نعم، حتى النهاية', 'hidden', 'a whodunit: the culprit stays unknown until the end'),
            ('لا، أعرفه من البداية', 'known',
             'the culprit is known from the start; the tension is how he gets caught'),
            _ANYO], False,
         lambda a: 'puzzle' in (a.get('b_source') or []) or 'crime' in (a.get('b_worlds') or [])),
        ('hero', 'من تحب أن يكون البطل؟', [
            ('محقق أو شرطي', 'cop', 'the hero is a detective or police officer'),
            ('مجرم أو لص', 'crook', 'the hero is a criminal or thief'),
            ('شخص عادي', 'ordinary', 'the hero is an ordinary person'),
            _ANYO], False, None),
        ('danger', 'ما حجم الخطر الذي تريده؟', [
            ('خطر على شخص واحد', 'one', 'the danger threatens one person'),
            ('خطر على عائلة', 'family', 'the danger threatens a family'),
            ('خطر على مدينة أو العالم كله', 'world', 'the danger threatens a whole city or the world'),
            _ANYO], False, None),
        ('deceive', 'هل تحب أن يخدعك العمل؟', [
            ('نعم، لا أثق بأي شخصية', 'yes',
             'full of deception: you cannot trust any character'),
            ('لا، أريد أن أعرف من الطيب ومن الشرير', 'no',
             'clear sides: you know who is good and who is bad'),
            _ANYO], False, None),
        ('intensity', 'ما شدة التوتر التي تريدها؟', [
            ('توتر خفيف ممتع', 'light', 'light, enjoyable tension'),
            ('توتر شديد يحبس الأنفاس', 'heavy', 'intense, breath-holding tension'),
            _ANYO], False, None),
        ('horror', 'هل تريد أن يكون فيه رعب؟', [
            ('لا، تشويق بلا رعب', 'no', 'no horror at all'),
            ('رعب خفيف', 'light', 'light horror elements are welcome'),
            ('رعب حقيقي', 'full', 'real horror'),
            _ANYO], False, None),
    ],
    'moved': [
        ('touch', 'ما الذي تريد أن يحرّك مشاعرك؟', [
            ('قصة حب', 'love', 'a love story'), ('علاقة عائلية', 'family', 'a family relationship'),
            ('صداقة ووفاء', 'friendship', 'friendship and loyalty'),
            ('كفاح ونجاح رغم الصعاب', 'struggle', 'struggle and success against the odds'),
            ('فقد وفراق', 'loss', 'loss and separation'),
            _ANYO], True, None),
        ('ending', 'أي نهاية تريد؟', [
            ('سعيدة تعوّض المعاناة', 'happy', 'a happy ending that makes up for the suffering'),
            ('حزينة مؤثرة', 'sad', 'a sad, moving ending'),
            ('مفتوحة', 'open', 'an open ending'),
            _ANYO], False, None),
        ('social', 'هل تحب أن تتناول القصة قضية اجتماعية؟', [
            ('نعم، قضية تمسّ المجتمع', 'yes', 'the story tackles a social issue'),
            ('لا، قصة شخصية بحتة', 'no', 'a purely personal story, no social issue'),
            _ANYO], False, None),
    ],
    'think': [
        ('doc', 'هل تريد وثائقيًا أم قصة؟', [
            ('وثائقي عن أحداث حقيقية', 'yes', 'a documentary about real events'),
            ('فيلم أو مسلسل بقصة', 'no', 'a scripted film or series with a story (not a documentary)'),
            _ANYO], False, None),
        ('doc_topic', 'عن ماذا تريد الوثائقي؟', [
            ('الطبيعة والحيوان', 'nature', 'nature and wildlife'),
            ('الجرائم الحقيقية', 'crime', 'true crime'),
            ('التاريخ والحضارات', 'history', 'history and civilisations'),
            ('العلم والكون', 'science', 'science and the universe'),
            ('شخصيات مشهورة', 'people', 'famous people'),
            _ANYO], True, lambda a: a.get('b_doc') == 'yes'),
        ('topic', 'ما الموضوع الذي يشدّك؟', [
            ('الإنسان ونفسه', 'self', 'the human being and the self'),
            ('المجتمع والعدالة', 'society', 'society and justice'),
            ('العلم والمستقبل', 'future', 'science and the future'),
            ('الحياة والموت', 'life', 'life and death'),
            ('التاريخ وأحداثه', 'history', 'history and its events'),
            _ANYO], True, lambda a: a.get('b_doc') != 'yes'),
        ('tone', 'ما الطابع الذي تفضّله؟', [
            ('غموض ولغز', 'mystery', 'mystery and puzzle'),
            ('خيال علمي', 'scifi', 'science fiction'),
            ('دراما إنسانية', 'drama', 'human drama'),
            ('هادئ وبسيط', 'quiet', 'quiet and simple, no extra genre elements'),
            _ANYO], False, lambda a: a.get('b_doc') != 'yes'),
        ('moments', 'أي لحظات تحبها في العمل؟', [
            ('حوار عميق بين الشخصيات', 'dialogue', 'deep conversations between the characters'),
            ('أحداث تقلب ما كنت أظنه', 'twist', 'events that overturn what you assumed'),
            ('أسئلة تبقى بلا إجابة', 'open', 'questions that remain unanswered'),
            _ANYO], False, lambda a: a.get('b_doc') != 'yes'),
        ('debate', 'هل تريد عملًا أثار نقاشًا بين الناس؟', [
            ('نعم، عمل اختلف حوله الناس', 'yes', 'a title that sparked wide debate and divided people'),
            ('لا، عمل هادئ بلا جدل', 'no', 'a calm title that was not controversial'),
            _ANYO], False, lambda a: a.get('b_doc') != 'yes'),
        ('strange', 'ما مدى غرابة العمل الذي تريده؟', [
            ('مألوف وقريب', 'familiar', 'familiar and relatable'),
            ('غريب ومختلف عن أي شيء رأيته', 'strange', 'strange and unlike anything else'),
            _ANYO], False, lambda a: a.get('b_doc') != 'yes'),
    ],
    'light': [
        ('program', 'هل تريد قصة أم برنامجًا خفيفًا؟', [
            ('فيلم أو مسلسل بقصة', 'no', 'a scripted series with a story'),
            ('برنامج طبخ أو سفر أو مسابقات', 'yes',
             'a light unscripted show (cooking, travel, competition or reality programme)'),
            _ANYO], False, lambda a: a.get('kind') == 'tv'),
        ('program_type', 'أي برنامج تريد؟', [
            ('طبخ', 'cooking', 'cooking'), ('سفر واستكشاف', 'travel', 'travel and exploration'),
            ('مسابقات', 'contest', 'competitions'), ('تجديد البيوت', 'homes', 'home makeovers'),
            _ANYO], True, lambda a: a.get('b_program') == 'yes'),
        ('with', 'تريد الاسترخاء مع ماذا؟', [
            ('مع ضحك خفيف', 'comedy', 'light comedy'),
            ('مع قصة حب بسيطة', 'love', 'a simple love story'),
            ('مع مغامرة لطيفة', 'adventure', 'a gentle adventure'),
            ('مع يوميات هادئة', 'daily', 'calm slice-of-life'),
            _ANYO], False, lambda a: a.get('b_program') != 'yes'),
        ('screen', 'ما الذي تحب أن تراه على الشاشة؟', [
            ('طبيعة ومناظر خلابة', 'nature', 'nature and beautiful scenery'),
            ('بيوت جميلة وديكورات', 'homes', 'beautiful homes and interiors'),
            ('مدن وشوارع حيّة', 'cities', 'lively cities and streets'),
            _ANYO], False, None),
        ('rewatch', 'هل تريد عملًا من الأعمال التي يعيد الناس مشاهدتها مرارًا؟', [
            ('نعم، عمل مضمون يرتاح له الجميع', 'yes',
             'a well-known comfort title that people rewatch again and again'),
            ('لا، أريد شيئًا مختلفًا', 'no', 'not the usual comfort rewatches; something different'),
            _ANYO], False, None),
    ],
}


def _branch_step(mood, key, text, opts, multi, cond):
    k = 'b_' + key
    when = (lambda a: _is_main(a) and a.get('mood') == mood and (cond is None or cond(a)))
    if multi:
        fn = _mk_multi(k, text, [(o[0], o[1]) for o in opts])
    else:
        fn = _mk(k, text, [(o[0], o[1]) for o in opts])
    return (when, fn, True, True)


def _branch_en(a):
    """English lines for every answered branch question (for the AI prompt)."""
    out = []
    for key, text, opts, multi, cond in BRANCHES.get(a.get('mood'), []):
        v = a.get('b_' + key)
        if not v or v == 'any':
            continue
        en = dict((o[1], o[2]) for o in opts)
        if multi:
            vals = [en[c] for c in v if en.get(c)]
            if vals:
                out.append(' / '.join(vals))
        elif en.get(v):
            out.append(en[v])
    return out


# ---- path predicates ----------------------------------------------------------
def _is_main(a):
    return a.get('path') in ('movie', 'tv') and bool(a.get('kind'))


def _is_anime(a):
    return a.get('path') == 'anime' and bool(a.get('kind'))


def _is_cart(a):
    return a.get('path') == 'cartoon' and bool(a.get('kind'))


def _main_or_cart(a):
    return _is_main(a) or _is_cart(a)


def _any_path(a):
    return _is_main(a) or _is_cart(a) or _is_anime(a)


def _tv(a):
    return a.get('kind') == 'tv'


def _movie(a):
    return a.get('kind') == 'movie'


def _sn_side(a):
    """«ابحث الآن» in the anime and cartoon paths (they have no mood branch)."""
    return _is_anime(a) or _is_cart(a)


def _set_maxrun(v):
    try:
        return int(v)
    except Exception:
        return 0


SMART_STEPS = [
    (lambda a: True, _step_kind, False),
    (lambda a: a.get('path') == 'surprise', _step_surprise, False),
    (lambda a: a.get('path') == 'anime', _step_anime_kind, False),
    (lambda a: a.get('path') == 'cartoon', _step_cartoon_kind, False),
    # ---- السؤال المحوري ----
    (_is_main, _mk('mood', 'ما الشعور الذي تريده الآن؟', MOOD_OPTS), True),
    (_is_cart, _mk('want', 'ما الذي تريده من العمل؟', CART_WANT_OPTS), True),
    # ---- الأسئلة العامة ----
    (_is_main, _mk_multi('countries', 'من أي بلد تفضّل أن يكون العمل؟ (يمكنك اختيار أكثر من بلد)',
                         MAIN_COUNTRY_OPTS), True),
    (lambda a: _is_main(a) and 'asia' in (a.get('countries') or []),
     _mk_multi('asia_sub', 'أي بلد آسيوي تفضّل؟', ASIA_SUB_OPTS), True),
    (lambda a: _is_main(a) and 'eu' in (a.get('countries') or []),
     _mk_multi('eu_sub', 'أي بلد أوروبي تفضّل؟', EU_SUB_OPTS), True),
    (_is_cart, _mk_multi('countries', 'من أي بلد تفضّل أن يكون العمل؟ (يمكنك اختيار أكثر من بلد)',
                         CART_COUNTRY_OPTS), True),
    (_any_path, _mk_multi('era', 'أي زمن تفضّل؟', ERA_OPTS), True),
    (_is_anime, _step_genres, True),
    (_main_or_cart, _mk('who', 'من سيشاهد؟', WHO_OPTS), True),
    (lambda a: _main_or_cart(a) and a.get('who') in ('family', 'friends'),
     _mk('kids', 'هل تريد تضمين أعمال الأطفال؟', _kids_opts), True),
    (lambda a: _main_or_cart(a) and a.get('who') == 'family',
     _mk('edu', 'هل تريد مراعاة ضوابط تربوية في الاقتراحات؟',
         [('نعم، أريد تحديدها', 'yes'), (ANY, 'any')]), True),
    (lambda a: _main_or_cart(a) and a.get('who') == 'family' and a.get('edu') == 'yes',
     _mk_multi('edu_ex', 'ما الذي تريد استبعاده؟', EDU_EX_OPTS), True),
    (lambda a: _main_or_cart(a) and a.get('who') == 'family' and a.get('edu') == 'yes',
     _mk_multi('platforms', 'هل تريد استبعاد منصات أو استوديوهات؟', PLATFORM_OPTS,
               none_code='none', icons=_platform_icons), True),
    (lambda a: _main_or_cart(a) and a.get('who') == 'friends',
     _mk_multi('sex_ex', 'هل تريد استبعاد المشاهد المخلّة؟', SEX_EX_OPTS, none_code='none'), True),
    (_is_main, _mk('maxrun', _runtime_text, _runtime_opts, conv=_set_maxrun), True),
    (_any_path, _mk('fame', 'هل تفضّل أعمالًا مشهورة؟', FAME_OPTS), True, _sn_side),
    (_is_anime, _step_liked, True, True),
    (_is_anime, _mk('appeal', 'ما الذي يجذبك أكثر في الأنمي؟', _appeal_opts), True, True),
    (_is_cart, _mk('art', 'أي أسلوب رسم تفضّل؟', ART_OPTS), True, True),
    (_is_cart, _step_liked, True, True),
    (lambda a: _any_path(a) and _movie(a),
     _mk('standalone', _standalone_text, _standalone_opts), True, _sn_side),
    (lambda a: _is_main(a) and _tv(a),
     _mk('seasons', 'كم موسمًا تريد أن يكون المسلسل؟', [
         ('موسم واحد', 'one'), ('من موسمين إلى ثلاثة', 'few'),
         ('أربعة مواسم فأكثر', 'many'), (ANY, 'any')]), True),
    (lambda a: _is_anime(a) and _tv(a),
     _mk('episodes', 'كم حلقة تريد أن يكون الأنمي؟', [
         ('قصير (12 إلى 13 حلقة تقريبًا)', 'short'), ('متوسط (من 24 إلى 50 حلقة)', 'medium'),
         ('طويل (أكثر من 50 حلقة)', 'long'), (ANY, 'any')]), True, True),
    (lambda a: _any_path(a) and _tv(a), _mk('status', _status_text, _status_opts), True, _sn_side),
    (_is_main, _step_liked, True),
    (_is_anime, _mk('trending', 'هل تريد أنمي رائجًا هذه الأيام؟', _trend_opts,
                    conv=lambda v: v == 'yes'), True, True),
]
for _mood_key in ('laugh', 'tense', 'moved', 'think', 'light'):
    for _b in BRANCHES[_mood_key]:
        SMART_STEPS.append(_branch_step(_mood_key, *_b))


def run_questionnaire():
    prefetch_platform_logos()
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
    opts = colorize(['نعم، سأكتب تفصيلًا أتذكره', 'لا، ابحث الآن'] + ([BACK_LABEL] if f.can_back else []))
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
    (_ALWAYS, _mk('when', 'متى شاهدته أو صدر تقريبًا؟', [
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
        'profession', 'هل للبطل مهنة بارزة؟', [
        ('نعم (مثل طبيب أو شرطي أو معلم...)', 'للبطل مهنة واضحة ومهمة في القصة'),
        ('لا', 'لا توجد مهنة بارزة للبطل'), ('لا أتذكر', '')]), True, True),
    (_PROF_YES_FILM, _mk('prof_type', 'ما نوع هذه المهنة؟', [
        ('طبيب أو ممرض', 'مهنته طبيب أو ممرض'), ('شرطي أو محقق', 'مهنته شرطي أو محقق'),
        ('معلم', 'مهنته معلم'), ('أخرى', 'له مهنة بارزة من نوع آخر'),
        ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('villain', 'هل للقصة شرير أو خصم واضح؟', [
        ('نعم، شرير أو خصم واضح ومحدد', 'للقصة شرير أو خصم واضح ومحدد'),
        ('لا، الصراع داخلي أو ضد الظروف', 'الصراع في القصة داخلي أو ضد الظروف'),
        ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk(
        'central_obj', 'هل يوجد غرض مهم في القصة؟', [
        ('نعم (مثل سلاح أو كنز أو خاتم...)', 'يوجد غرض أو شيء محوري بارز في القصة'),
        ('لا', 'لا يوجد غرض محوري بارز'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('ending', 'هل تتذكر طبيعة نهاية العمل؟', [
        ('نهاية سعيدة', 'نهايته سعيدة'), ('نهاية حزينة أو مأساوية', 'نهايته حزينة أو مأساوية'),
        ('نهاية مفتوحة أو غامضة', 'نهايته مفتوحة أو غامضة'), ('لا أتذكر', '')]), True, True),
    (_NOT_CARTOON, _mk('music', 'هل فيه غناء أو رقص؟', [
        ('نعم، في أغلب العمل', 'يحتوي على غناء أو رقص في أغلب أحداثه (عمل موسيقي)'),
        ('نعم، في بعض المشاهد', 'يحتوي على غناء أو رقص في بعض المشاهد فقط'),
        ('لا', 'لا يحتوي على غناء أو رقص'), ('لا أتذكر', '')]), True, True),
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
    (_IS_TV, _mk('ep_link', 'هل حلقاته منفصلة أم مترابطة؟', [
        ('كل حلقة قصة منفصلة', 'كل حلقة قصة منفصلة ومستقلة'),
        ('الأحداث مترابطة', 'الأحداث مترابطة ومتصلة عبر الموسم كله'),
        ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('platform', 'أين شاهدته أو أين يُعرض غالبًا؟', [
        ('منصة بث (مثل نتفليكس أو غيرها)', 'يُعرض على منصة بث'),
        ('قناة تلفزيونية عادية', 'يُعرض على قناة تلفزيونية عادية'), ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk('total_eps', 'كم عدد حلقاته تقريبًا؟', [
        ('قليل (أقل من 20 حلقة)', 'عدد حلقاته الإجمالي قليل، أقل من 20 حلقة'),
        ('متوسط (من 20 إلى 100 حلقة)', 'عدد حلقاته الإجمالي متوسط، بين 20 و100 حلقة'),
        ('كثير جدًا (أكثر من 100 حلقة)', 'عدد حلقاته الإجمالي كثير جدًا، أكثر من 100 حلقة'),
        ('لا أتذكر', '')]), True, True),
    (_IS_TV, _mk(
        'locations', 'هل تدور الأحداث في مكان واحد؟', [
        ('مكان واحد ثابت غالبًا', 'تدور أحداثه في مكان واحد ثابت غالبًا'),
        ('أماكن متعددة ومتنقلة', 'تنتقل أحداثه بين أماكن متعددة'), ('لا أتذكر', '')]), True, True),

    # ---- عامة مشتركة مع الكرتون/الأنمي (من هنا تظهر «ابحث الآن» في مسار الكرتون) ----
    (_CARTOON, _mk('num_heroes', 'كم عدد الأبطال الرئيسيين في القصة؟', [
        ('بطل واحد', 'بطل واحد'), ('ثنائي (بطل وبطلة أو صديقان)', 'ثنائي من الأبطال'),
        ('مجموعة من الأبطال', 'مجموعة من الأبطال'), ('لا أتذكر', '')]), True, True),
    (_CARTOON, _mk(
        'profession', 'هل للبطل مهنة بارزة؟', [
        ('نعم (مثل طبيب أو شرطي أو معلم...)', 'للبطل مهنة واضحة ومهمة في القصة'),
        ('لا', 'لا توجد مهنة بارزة للبطل'), ('لا أتذكر', '')]), True, True),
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
    (_ANIME_EP, _mk('total_eps', 'كم عدد حلقاته تقريبًا؟', [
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
        'cartoon_animals', 'هل الشخصيات حيوانات أم بشر؟', [
        ('حيوانات تتصرف كالبشر', 'شخصياته حيوانات مجسّمة تتصرف كالبشر'),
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
    if a.get('mode') == 'v2':
        if a.get('anim') == 'anime':
            parts.append('أنمي')
        elif a.get('anim') == 'cartoon':
            parts.append('كرتون')
        if a.get('mood') in MOOD_AR:
            parts.append(MOOD_AR[a['mood']])
        if a.get('liked'):
            parts.append('مشابه لـ %s' % a['liked'])
        return ' - '.join(parts)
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


# ---- v2 (2.0.0) answers: prompt + checks ----------------------------------------
def _year_now():
    return time.localtime().tm_year


def _era_range(era):
    y = _year_now()
    return {'new': (y - 1, y), 'recent': (2015, y - 2), '2000s': (2000, 2014),
            '90s': (1990, 1999), 'classic': (0, 1989)}.get(era)


def _era_ranges(era):
    """Merged (lo, hi) ranges for one era code or a list of codes (multi-select)."""
    codes = era if isinstance(era, list) else ([era] if era else [])
    rngs = sorted(r for r in (_era_range(c) for c in codes) if r)
    merged = []
    for lo, hi in rngs:
        if merged and lo <= merged[-1][1] + 1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        else:
            merged.append((lo, hi))
    return merged


def _era_ok_v2(item, era):
    rngs = _era_ranges(era)
    if not rngs:
        return True
    first = item.get('year') or 0
    if not first:
        return True
    if item.get('type') != 'tv':
        return any(lo <= first <= hi for lo, hi in rngs)
    st = item.get('status', '')
    if st in ('Returning Series', 'In Production'):
        last = _year_now()
    else:
        last = item.get('last_year') or first
    return any(first <= hi and last >= lo for lo, hi in rngs)


def _span_en(lo, hi):
    if lo == 0:
        return 'before %d' % (hi + 1)
    if hi >= _year_now():
        return 'from %d until now' % lo
    return 'between %d and %d' % (lo, hi)


def _era_line(a):
    rngs = _era_ranges(a.get('era'))
    if not rngs:
        return 'Era: any'
    span = ' or '.join(_span_en(lo, hi) for lo, hi in rngs)
    if a.get('kind') == 'tv':
        return ('Era: series that aired at some point %s (a series that started earlier or ended '
                'later but was on air during that period also counts)' % span)
    return 'Era: released %s' % span


ASIA_CODES = {'kr': ({'KR'}, {'ko'}), 'jp': ({'JP'}, {'ja'}), 'cn': ({'CN', 'HK'}, {'zh', 'cn'}),
              'th': ({'TH'}, {'th'}), 'tw': ({'TW'}, set())}
ASIA_ALL = {'KR', 'JP', 'CN', 'HK', 'TH', 'TW', 'PH', 'VN', 'ID', 'MY', 'SG'}
ASIA_LANGS = {'ko', 'ja', 'zh', 'cn', 'th', 'tl', 'vi', 'id', 'ms'}
EU_SUB_CODES = {'gb': ({'GB'}, set()), 'fr': ({'FR'}, {'fr'}), 'es': ({'ES'}, set()),
                'it': ({'IT'}, {'it'}), 'de': ({'DE', 'AT'}, {'de'}),
                'nordic': ({'SE', 'NO', 'DK', 'FI', 'IS'}, {'sv', 'no', 'nb', 'da', 'fi', 'is'}),
                'east': ({'RU', 'UA', 'PL', 'CZ', 'SK', 'HU', 'RO', 'BG', 'RS', 'HR', 'BY', 'SI', 'BA',
                          'EE', 'LV', 'LT', 'MD', 'GE', 'AM'},
                         {'ru', 'uk', 'pl', 'cs', 'sk', 'hu', 'ro', 'bg', 'sr', 'hr'})}
INDIA_LANGS = {'hi', 'ta', 'te', 'ml', 'kn', 'bn', 'mr', 'pa'}
COUNTRY_V2_EN = {'us': 'the United States', 'tr': 'Turkey',
                 'ar': 'the Arab world (Arabic-language productions)', 'in': 'India'}
ASIA_EN = {'kr': 'South Korea', 'jp': 'Japan', 'cn': 'China / Hong Kong', 'th': 'Thailand',
           'tw': 'Taiwan'}
EU_EN = {'gb': 'the United Kingdom', 'fr': 'France', 'es': 'Spain', 'it': 'Italy',
         'de': 'Germany / Austria', 'nordic': 'Scandinavia (Sweden, Norway, Denmark)',
         'east': 'Russia and Eastern Europe'}


def _match(codes, lang, pair):
    cs, ls = pair
    return bool(codes & cs) or lang in ls


def _countries_ok(item, a):
    picked = a.get('countries') or []
    if not picked:
        return True
    codes = set(item.get('countries') or [])
    lang = item.get('lang') or ''
    cart = a.get('path') == 'cartoon'
    for c in picked:
        if c == 'us' and (('US' in codes) if codes else lang == 'en'):
            return True
        if c == 'tr' and ('TR' in codes or lang == 'tr'):
            return True
        if c == 'ar' and (bool(codes & ARAB) or lang == 'ar'):
            return True
        if c == 'in' and ('IN' in codes or lang in INDIA_LANGS):
            return True
        if c == 'asia':
            subs = [] if cart else (a.get('asia_sub') or [])
            if subs:
                if any(_match(codes, lang, ASIA_CODES[s]) for s in subs if s in ASIA_CODES):
                    return True
            elif (codes & ASIA_ALL) or lang in ASIA_LANGS:
                return True
        if c == 'eu':
            subs = [] if cart else (a.get('eu_sub') or [])
            if subs:
                if any(_match(codes, lang, EU_SUB_CODES[s]) for s in subs if s in EU_SUB_CODES):
                    return True
            elif (codes & (EUROPE | {'RU'})) if codes else (lang in EU_LANGS or lang == 'ru'):
                return True
    return False


def _countries_line(a):
    picked = a.get('countries') or []
    if not picked:
        return ''
    names = []
    for c in picked:
        if c == 'asia':
            subs = [] if a.get('path') == 'cartoon' else (a.get('asia_sub') or [])
            names.append(', '.join(ASIA_EN[s] for s in subs) if subs else
                         ('East Asia except Japan' if a.get('path') == 'cartoon' else 'East Asia'))
        elif c == 'eu':
            subs = [] if a.get('path') == 'cartoon' else (a.get('eu_sub') or [])
            names.append(', '.join(EU_EN[s] for s in subs) if subs else 'Europe')
        elif c in COUNTRY_V2_EN:
            names.append(COUNTRY_V2_EN[c])
    return ('Country / region of origin (strict, every title must come from one of these): %s'
            % '; '.join(names))


KIDS_CERTS = ('TV-Y', 'TV-Y7', 'TV-Y7-FV')


def _kw_hit(item, words):
    kws = set(item.get('kw') or [])
    return bool(kws & set(words))


def _studio_hit(item, plat):
    names = item.get('studios') or []
    return any(m in n for n in names for m in PLATFORM_MARKS.get(plat, ()))


def _hard_rules_ok(item, a):
    """User exclusions: always enforced, never relaxed."""
    g = set(item.get('genres') or [])
    kids = a.get('kids')
    is_kids = 10762 in g or (item.get('mpaa') or '') in KIDS_CERTS
    if kids in ('adults', 'family_only') and is_kids:
        return False
    if kids == 'adults' and not a.get('anim') and 16 in g:
        return False
    ex = a.get('edu_ex') or []
    if 'music' in ex and (10402 in g or _kw_hit(item, {'musical'})):
        return False
    if 'love' in ex and 10749 in g:
        return False
    for k in ('dance', 'magic', 'clothing'):
        if k in ex and _kw_hit(item, EDU_EX_KW[k]):
            return False
    for plat in a.get('platforms') or []:
        if _studio_hit(item, plat):
            return False
    sx = a.get('sex_ex') or []
    if sx:
        if item.get('adult') or (item.get('mpaa') or '') == 'NC-17':
            return False
        for k in sx:
            if _kw_hit(item, SEX_EX_KW.get(k, ())):
                return False
    return True


def _mood_ok(item, a, level):
    g = set(item.get('genres') or [])
    mood = a.get('mood')
    if level < 2:
        if mood in ('laugh', 'moved', 'light') and 27 in g:
            return False
        if mood in ('laugh', 'light') and g & {10752, 10768}:
            return False
        if mood == 'tense' and a.get('b_horror') == 'no' and 27 in g:
            return False
        if mood == 'think' and a.get('b_doc') == 'no' and 99 in g:
            return False
    if level < 1:
        if mood == 'think' and a.get('b_doc') == 'yes' and 99 not in g:
            return False
        if mood == 'light' and a.get('b_program') == 'yes' and not (g & {10764, 10767, 99}):
            return False
    return True


def _smart_ok_v2(item, a, level=0):
    if item['type'] != a['kind']:
        return False
    if a.get('anim'):
        if 16 not in (item.get('genres') or []):
            return False
        if (a['anim'] == 'anime') != (item.get('lang') == 'ja'):
            return False
    if not _era_ok_v2(item, a.get('era')):
        return False
    if not _countries_ok(item, a):
        return False
    if not _hard_rules_ok(item, a):
        return False
    if not _mood_ok(item, a, level):
        return False
    mx = int(a.get('maxrun') or 0)
    if level < 2 and mx and item.get('runtime') and item['runtime'] > mx + 5:
        return False
    if a['kind'] == 'tv':
        st = item.get('status', '')
        if a.get('status') == 'ended' and st and st not in ('Ended', 'Canceled'):
            return False
        if a.get('status') == 'ongoing' and st and st not in ('Returning Series', 'In Production'):
            return False
        if level < 2:
            ne = item.get('episodes', 0)
            er = a.get('episodes', 'any')
            if ne and ((er == 'short' and ne > 15) or (er == 'medium' and not 16 <= ne <= 50)
                       or (er == 'long' and ne <= 50)):
                return False
            n = item.get('seasons', 0)
            rule = a.get('seasons', 'any')
            if n and ((rule == 'one' and n != 1) or (rule == 'few' and not 2 <= n <= 3)
                      or (rule == 'many' and n < 4)):
                return False
    return True


def smart_prompt_v2(a, exclude):
    L = []
    kind_en = 'TV series' if a['kind'] == 'tv' else 'movie'
    if a.get('anim') == 'anime':
        L.append('Requested content type: anime (Japanese animation) %s' % kind_en)
    elif a.get('anim') == 'cartoon':
        L.append('Requested content type: Western / non-Japanese animation (cartoon) %s' % kind_en)
    else:
        L.append('Requested content type: %s (live action)' % kind_en)
    L.append(_era_line(a))
    cl = _countries_line(a)
    if cl:
        L.append(cl)
    if a.get('mood') in MOOD_EN:
        L.append('Viewer mood right now: %s' % MOOD_EN[a['mood']])
        br = _branch_en(a)
        if br:
            L.append('Viewer preferences for this mood (follow them closely):')
            L.extend('- ' + x for x in br)
        L.append(MOOD_AVOID[a['mood']])
    if a.get('want') and a['want'] != 'any':
        L.append('What the viewer wants from it: %s' % a['want'])
    if a.get('art') and a['art'] != 'any':
        L.append('Animation style: %s' % a['art'])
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
        if a.get('appeal') and a['appeal'] != 'any':
            L.append('Main appeal: %s' % a['appeal'])
    who = a.get('who')
    if who == 'alone':
        L.append('Watching: alone')
    elif who == 'family':
        L.append('Watching: with family members who are adults (a couple or relatives). This does '
                 'NOT mean children: recommend normal titles for adults unless a rule below says otherwise.')
    elif who == 'friends':
        L.append('Watching: with a group of friends')
    kids = a.get('kids')
    if kids == 'adults':
        L.append('No children\'s content at all%s.' % (
            '' if a.get('anim') else ' and no animated titles'))
    elif kids == 'family_only':
        L.append('No content made for young children (preschool and kids shows such as Masha and '
                 'the Bear, Peppa Pig, Cocomelon). Family titles that adults also enjoy are fine '
                 '(e.g. How to Train Your Dragon, Pixar, Studio Ghibli, major Disney animated films).')
    if a.get('edu_ex'):
        L.append('Parental standards, strictly avoid titles with: %s'
                 % '; '.join(EDU_EX_EN[k] for k in a['edu_ex'] if k in EDU_EX_EN))
    if a.get('platforms'):
        L.append('Do not suggest titles produced by or original to: %s'
                 % ', '.join(PLATFORM_EN[k] for k in a['platforms'] if k in PLATFORM_EN))
    if a.get('sex_ex'):
        L.append('Strictly avoid: %s' % '; '.join(SEX_EX_EN[k] for k in a['sex_ex'] if k in SEX_EX_EN))
    mx = int(a.get('maxrun') or 0)
    if mx:
        L.append(('Runtime: at most %d minutes' if a['kind'] == 'movie'
                  else 'Episode length: at most %d minutes') % mx)
    L.append('Popularity: %s' % a.get('fame', 'any'))
    if a['kind'] == 'movie' and a.get('standalone') and a['standalone'] != 'any':
        L.append('Franchise: %s' % a['standalone'])
    if a['kind'] == 'tv':
        st_line = {'ended': 'Series status: must be finished, all seasons released',
                   'ongoing': 'Series status: must still be ongoing / returning'}.get(a.get('status'))
        if st_line:
            L.append(st_line)
        if a.get('seasons') in ('one', 'few', 'many'):
            L.append({'one': 'Seasons: exactly 1', 'few': 'Seasons: 2 to 3',
                      'many': 'Seasons: 4 or more'}[a['seasons']])
    if a.get('liked'):
        L.append('Recently enjoyed (recommend similar, do not repeat it): %s' % a['liked'])
    L.append('Prefer well-reviewed titles.')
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
    v2 = a.get('mode') == 'v2'
    prompt = smart_prompt_v2(a, exclude) if v2 else smart_prompt(a, exclude)
    ok = _smart_ok_v2 if v2 else _smart_ok
    log('smart answers: %s' % json.dumps(a, ensure_ascii=False))
    with Busy('مِرقاب يختار لك…'):
        text = ai_generate(prompt, system=SMART_SYSTEM, prefer_last=prefer_last)
        entries = parse_entries(text, n + 4)
        for e in entries:
            e['type'] = a['kind']
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            pool, err = resolve_entries(entries, ex)
            if not pool and err:
                raise err
            if a['kind'] == 'tv':
                pool = [p for p in pool if p['type'] == 'tv']
                missing = [p for p in pool if 'status' not in p]
                if missing:
                    list(ex.map(_tv_details, missing))
    _log_details(pool)
    chosen = []
    for level in (0, 1, 2):
        for p in pool:
            if p not in chosen and ok(p, a, level):
                chosen.append(p)
        if len(chosen) >= 4:
            break
    return chosen[:n]


def show_smart(a, exclude, nonce='', more=False, resume=None):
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
    if resume and cache_get('smart_resume:%s' % resume, 6 * 3600):
        xbmcplugin.addDirectoryItem(
            HANDLE, build_url(action='resume_smart', rt=resume),
            _plain_item('[COLOR FFFFD700]استكمال الأسئلة[/COLOR]'), isFolder=True)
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
    if action in ('smart', 'smart_more', 'resume_smart'):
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
                _cache_force('recall_resume:%s' % stamp,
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
                ok_dialog('انتهت صلاحية استكمال هذه الأسئلة. يمكنك بدء بحث جديد من مِرقاب الذاكرة.')
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            ans = run_flow(RECALL_STEPS, dict(saved['a']), resume=(saved['trail'], saved['i']))
            if not ans:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            resume2 = ans.pop('_resume', None)
            new_stamp = str(int(time.time() * 1000))
            if resume2:
                _cache_force('recall_resume:%s' % new_stamp,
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
                return show_smart(saved['a'], saved['ex'], saved['n'], resume=saved.get('rt') or None)
            answers = run_questionnaire()
            if not answers:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            resume = answers.pop('_resume', None)
            rt = str(int(time.time() * 1000)) if resume else ''
            if resume:
                _cache_force('smart_resume:%s' % rt, {'a': answers, 'trail': resume['trail'], 'i': resume['i']})
            ex = [answers['liked']] if answers.get('liked') else []
            nonce = str(int(time.time()))
            show_smart(answers, ex, nonce, resume=rt or None)
            if params.get('t'):
                _cache_force(tkey, {'a': answers, 'ex': ex, 'n': nonce, 'rt': rt})
        elif action == 'resume_smart':
            if not ensure_keys():
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            rt = params.get('rt', '')
            saved = cache_get('smart_resume:%s' % rt, 6 * 3600) if rt else None
            if not saved:
                ok_dialog('انتهت صلاحية استكمال هذه الأسئلة. يمكنك بدء بحث جديد من مِرقاب الذكي.')
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            prefetch_platform_logos()
            answers = run_flow(SMART_STEPS, dict(saved['a']), resume=(saved['trail'], saved['i']))
            if not answers:
                return xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
            resume2 = answers.pop('_resume', None)
            rt2 = str(int(time.time() * 1000)) if resume2 else ''
            if resume2:
                _cache_force('smart_resume:%s' % rt2, {'a': answers, 'trail': resume2['trail'], 'i': resume2['i']})
            ex = [answers['liked']] if answers.get('liked') else []
            show_smart(answers, ex, str(int(time.time())), resume=rt2 or None)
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
