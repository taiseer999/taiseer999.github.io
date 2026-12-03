# -*- coding: utf-8 -*-
"""Setup wizard — everything is done from inside Kodi.
Run from: Add-ons → Program add-ons → ترجمة نجد الذكية  (also opens on first start)."""
import json
import os
import sys

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib.common import ADDON_ID, ADDON_NAME, log
from resources.lib import checks, audiosync

ADDON = xbmcaddon.Addon(ADDON_ID)
DLG = xbmcgui.Dialog()

KEYS = [
    # id, title, where to get it, url
    ('subdl_key', 'SubDL', 'سجّل في subdl.com ثم افتح صفحة API وانسخ المفتاح', 'https://subdl.com/panel/api'),
    ('subsource_key', 'SubSource', 'سجّل في subsource.net ثم افتح تبويب API وأنشئ مفتاحاً', 'https://subsource.net/api-docs'),
    ('os_key', 'OpenSubtitles', 'سجّل في opensubtitles.com ثم Consumers ← New consumer وانسخ API key', 'https://www.opensubtitles.com/consumers'),
    ('gemini_key', 'Gemini (الذكاء الاصطناعي)', 'سجّل بحساب Google في aistudio.google.com ثم Create API key', 'https://aistudio.google.com/apikey'),
]

AI_EXTRA = [
    ('deepseek_key', 'DeepSeek', 'رخيص جداً — platform.deepseek.com ثم API keys', 'https://platform.deepseek.com/api_keys'),
    ('openai_key', 'ChatGPT', 'platform.openai.com ثم API keys (مدفوع)', 'https://platform.openai.com/api-keys'),
    ('claude_key', 'Claude', 'console.anthropic.com ثم API keys (مدفوع)', 'https://console.anthropic.com/settings/keys'),
    ('grok_key', 'Grok', 'console.x.ai ثم API keys', 'https://console.x.ai'),
    ('openrouter_key', 'OpenRouter', 'مفتاح واحد لعشرات النماذج، وبعضها مجاني', 'https://openrouter.ai/keys'),
    ('groq_key', 'Groq', 'سريع جداً، وتتوفر خطة مجانية', 'https://console.groq.com/keys'),
    ('mistral_key', 'Mistral', 'تتوفر خطة مجانية', 'https://console.mistral.ai/api-keys'),
]


def rpc(method, params):
    q = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    return json.loads(xbmc.executeJSONRPC(q))


def set_defaults():
    """Make this add-on Kodi's default subtitle service and add Arabic to search languages."""
    ok = True
    for sid in ('subtitles.movie', 'subtitles.tv'):
        r = rpc('Settings.SetSettingValue', {'setting': sid, 'value': ADDON_ID})
        ok = ok and 'error' not in r
    langs = rpc('Settings.GetSettingValue', {'setting': 'subtitles.languages'}).get('result', {}).get('value') or []
    if 'Arabic' not in langs:
        rpc('Settings.SetSettingValue', {'setting': 'subtitles.languages', 'value': ['Arabic'] + list(langs)})
    return ok


def open_url(url):
    try:
        if sys.platform.startswith('win'):
            os.startfile(url)
            return True
        if sys.platform == 'darwin':
            os.system('open "%s"' % url)
            return True
        if not xbmc.getCondVisibility('System.Platform.Android'):
            os.system('xdg-open "%s" >/dev/null 2>&1 &' % url)
            return True
        xbmc.executebuiltin('StartAndroidActivity("","android.intent.action.VIEW","","%s")' % url)
        return True
    except Exception as e:
        log('open url failed: %s' % e)
        return False


def ask_key(kid, title, how, url):
    cur = ADDON.getSetting(kid)
    while True:
        opts = ['اكتب المفتاح أو الصقه', 'افتح موقع المفتاح في المتصفح', 'تخطَّ']
        if cur:
            opts = ['أبقِ المفتاح الحالي (••••%s)' % cur[-4:]] + opts
        head = '%s — %s' % (title, how)
        sel = DLG.select(head, opts)
        if sel < 0 or opts[sel] == 'تخطَّ':
            return cur
        if opts[sel].startswith('أبقِ'):
            return cur
        if opts[sel].startswith('افتح'):
            if open_url(url):
                DLG.ok(ADDON_NAME, 'فُتح الموقع في المتصفح.\nانسخ المفتاح ثم ارجع إلى كودي والصقه (Ctrl+V).')
            else:
                DLG.ok(ADDON_NAME, 'افتح هذا الرابط من جوالك أو حاسوبك:\n[B]%s[/B]' % url)
            continue
        val = DLG.input('الصق مفتاح %s' % title, cur).strip()
        if val:
            ADDON.setSetting(kid, val)
            return val


def test_all(show=True):
    a = xbmcaddon.Addon(ADDON_ID)
    rows = []
    prog = xbmcgui.DialogProgress()
    prog.create(ADDON_NAME, 'جارٍ الفحص...')
    tests = []
    if a.getSetting('subdl_key'):
        tests.append(('SubDL', lambda: checks.check_subdl(a.getSetting('subdl_key'))))
    if a.getSetting('subsource_key'):
        tests.append(('SubSource', lambda: checks.check_subsource(a.getSetting('subsource_key'))))
    if a.getSetting('os_key'):
        tests.append(('OpenSubtitles', lambda: checks.check_opensubtitles(
            a.getSetting('os_key'), a.getSetting('os_user'), a.getSetting('os_pass'))))
    if not a.getSetting('os_key') and (a.getSetting('os_user') or a.getSetting('os_pass')):
        # a login alone does nothing: OpenSubtitles needs its API key to be used at all
        rows.append('[COLOR red]●[/COLOR]  OpenSubtitles: أدخلت اسم المستخدم/كلمة المرور لكن بلا مفتاح API، فلا يعمل '
                    'ولا يُسجَّل الدخول. أضف المفتاح (مجاني من opensubtitles.com ← API consumers) في الإعدادات.')
    from resources.lib import llm
    for pid in llm.configured():
        tests.append((llm.name(pid), (lambda p: (lambda: llm.check(p)))(pid)))
    try:
        from resources.lib.providers import kodiaddons
        names = [n for _i, n in kodiaddons.installed()]
    except Exception:
        names = []
    if names and a.getSetting('use_kodi_addons') != 'false':
        rows.append('[COLOR lime]●[/COLOR]  إضافات ترجمة مثبتة تُستخدم بلا مفاتيح: %s' % '، '.join(names))
        if any('opensubtitles' in n.lower() for n in names):
            rows.append('[COLOR yellow]●[/COLOR]  إضافة OpenSubtitles.com المثبتة في كودي لها تسجيل دخول مستقل في '
                        'إعداداتها (غير إعدادات نجد)؛ إن ظهرت منها رسالة «download limit» فسجّل دخولك فيها.')
    tests.append(('قراءة الصوت', lambda: checks.check_audio(a.getSetting('ffmpeg_path'))))
    for n, (name, fn) in enumerate(tests):
        prog.update(int(n * 100 / len(tests)), 'فحص %s...' % name)
        ok, msg = fn()
        rows.append('[COLOR %s]%s[/COLOR]  %s: %s' % ('lime' if ok else 'red', '●', name, msg))
    prog.close()
    if not names and not any(a.getSetting(k) for k in ('subdl_key', 'subsource_key', 'os_key')):
        rows.insert(0, '[COLOR red]●[/COLOR]  لا يوجد أي مصدر للترجمة؛ يلزم مفتاح واحد على الأقل')
    if show:
        DLG.textviewer(ADDON_NAME + ' — نتيجة الفحص', '\n'.join(rows))
    return rows


def wizard():
    DLG.ok(ADDON_NAME, 'مرحباً! هذا معالج الإعداد، وسيجهّز لك كل شيء من داخل كودي:\n'
                       '١) يجعل الإضافة خدمة الترجمة الأساسية\n٢) تضع مفاتيح المواقع (اختياري — إن كانت لديك إضافات ترجمة أخرى فسيستخدمها)\n٣) يتحقق من أن كل شيء يعمل')
    if set_defaults():
        xbmcgui.Dialog().notification(ADDON_NAME, 'أصبحت خدمة الترجمة الأساسية ✓', time=3000)
    for kid, title, how, url in KEYS:
        ask_key(kid, title, how, url)
        if kid == 'os_key' and ADDON.getSetting('os_key'):
            if DLG.yesno(ADDON_NAME, 'هل لديك حساب في OpenSubtitles وتريد إدخاله؟ (يزيد عدد التنزيلات اليومية)'):
                u = DLG.input('اسم المستخدم', ADDON.getSetting('os_user')).strip()
                p = DLG.input('كلمة المرور', option=xbmcgui.ALPHANUM_HIDE_INPUT).strip()
                if u and p:
                    ADDON.setSetting('os_user', u)
                    ADDON.setSetting('os_pass', p)
    from resources.lib import connect
    if not ADDON.getSetting('groq_key') and DLG.yesno(
            ADDON_NAME, 'هل تريد أن تضبط الإضافة الترجمة على كلام الفيلم نفسه (Whisper)؟\n'
                        'مجاني: تصوّر رمزاً بجوالك وتلصق مفتاح Groq، في دقيقة واحدة.'):
        connect.groq_qr()
    choice = DLG.select('ذكاء اصطناعي احتياطي (يعمل إذا نفد حد Gemini)', [
        'سجّل الدخول إلى OpenRouter بضغطة (مجاني، بلا نسخ مفاتيح)',
        'الصق المفاتيح من الجوال أو المتصفح (ChatGPT، Claude، DeepSeek، Grok...)',
        'اكتب المفاتيح هنا بجهاز التحكم',
        'تخطَّ'])
    if choice == 0:
        connect.openrouter_login()
    elif choice == 1:
        connect.key_form()
    elif choice == 2:
        sel = DLG.multiselect('اختر ما لديك مفاتيحه', ['%s — %s' % (t, h) for _k, t, h, _u in AI_EXTRA])
        for i in (sel or []):
            ask_key(*AI_EXTRA[i])
    ADDON.setSetting('wizard_done', 'true')
    test_all()
    DLG.ok(ADDON_NAME, 'انتهى الإعداد ✓\nشغّل أي فيلم أو حلقة وستصلك الترجمة تلقائياً.\n'
                       'يمكنك العودة إلى هذا المعالج من: الإضافات ← إضافات البرامج ← %s' % ADDON_NAME)


def _subtitle_files_summary():
    """For each subtitle made recently: line count and where it has long empty stretches,
    so 'no subtitles at minute 7' can be seen in the report."""
    out = []
    try:
        from resources.lib.common import TEMP_DIR
        from resources.lib import subtitle, arabic
        found = [os.path.join(r, n) for r, _d, fs in os.walk(TEMP_DIR) for n in fs if n.endswith('.srt')]
        names = sorted(found, key=os.path.getmtime)[-8:]
        for full in names:
            # the folder is the video's own: show its name with the file's
            n = os.path.relpath(full, TEMP_DIR)
            with open(full, 'rb') as f:
                cues = subtitle.parse(arabic.decode(f.read()))
            gaps = ['%d:%02d+%ds' % (cues[i].end // 60000, cues[i].end // 1000 % 60,
                                     (cues[i + 1].start - cues[i].end) // 1000)
                    for i in range(len(cues) - 1) if cues[i + 1].start - cues[i].end > 60000]
            first = cues[0].start // 1000 if cues else 0
            out.append('file %s: %d lines, first %d:%02d, empty >60s at %s' % (
                n[-40:], len(cues), first // 60, first % 60, ', '.join(gaps[:12]) or '-'))
    except Exception as e:
        out.append('files: %s' % e)
    return out + ([''] if out else [])


def report():
    """Collect this add-on's log lines (keys/links hidden) into a file on the Desktop."""
    import xbmcvfs
    text = build_report_text()
    desk = os.path.join(os.environ.get('USERPROFILE', os.path.expanduser('~')), 'Desktop')
    if not os.path.isdir(desk):
        desk = xbmcvfs.translatePath('special://profile')   # CoreELEC/LibreELEC: \\<box>\Userdata
    out = os.path.join(desk, 'najd-report.txt')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(text)
    try:
        from resources.lib import sharereport
        if sharereport.share(text, out):
            return
    except Exception as e:
        log('report QR failed: %s' % e)
    DLG.ok(ADDON_NAME, 'أُنشئ التقرير ✓ (بلا مفاتيح أو روابط)\n[B]%s[/B]\n'
                       'أرسل هذا الملف في المحادثة.' % out)


def build_report_text():
    """The report text (keys and links hidden): the same one the problem report sends."""
    import re
    import time
    import xbmcvfs
    from resources.lib.common import redact
    logdir = xbmcvfs.translatePath('special://logpath')
    lines = []
    # the last two days from Najd's own log, up to where kodi.old.log begins (that part
    # follows below with Kodi's own errors around it)
    first = ''
    for name in ('kodi.old.log', 'kodi.log'):
        p = os.path.join(logdir, name)
        try:
            with open(p, encoding='utf-8', errors='replace') as f:
                head_line = f.readline()
            if re.match(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d', head_line):
                first = head_line[:19]
                break
        except OSError:
            continue
    try:
        from resources.lib.common import history_lines, history_events
        older = [l for l in history_lines(before=first)
                 if not l.startswith('    | ') and l[19:22] != ' ★ '][-3000:]
        events = history_events()[-2500:]
    except Exception:
        older, events = [], []
    if older:
        lines += older + ['---- end of earlier days (Najd log) ----']
    for name in ('kodi.old.log', 'kodi.log'):
        p = os.path.join(logdir, name)
        if not os.path.exists(p):
            continue
        with open(p, encoding='utf-8', errors='replace') as f:
            keep = 0
            for line in f:
                hit = ADDON_ID in line
                if hit or (keep and (line.startswith((' ', '\t', 'Traceback')) or 'Error' in line)):
                    lines.append(redact(line.rstrip()))
                    keep = 25 if ('Traceback' in line or 'ERROR' in line) else max(0, keep - 1)
                    if hit and ('ERROR' in line or 'failed' in line):
                        keep = 25
                elif keep:
                    keep -= 1
        lines.append('---- end of %s ----' % name)
    a = xbmcaddon.Addon(ADDON_ID)
    head = ['Najd Smart Subs %s | Kodi %s | %s' % (a.getAddonInfo('version'),
            xbmc.getInfoLabel('System.BuildVersion'), sys.platform),
            'settings: sync=%s ai=%s | subtitle keys: subdl=%s subsource=%s os=%s' % (
                a.getSetting('sync_method'), a.getSetting('ai_fix'),
                bool(a.getSetting('subdl_key')), bool(a.getSetting('subsource_key')),
                bool(a.getSetting('os_key'))),
            'AI keys: %s | order: %s' % (
                ', '.join(p for p in ('gemini', 'deepseek', 'openai', 'claude', 'grok', 'openrouter',
                                      'groq', 'mistral') if a.getSetting(p + '_key')) or 'none',
                a.getSetting('ai_order') or 'default'), '']
    head += _subtitle_files_summary()
    if events:
        crashes = sum(1 for l in events if 'DID NOT CLOSE NORMALLY' in l)
        head += ['==== سجل الجهاز: تشغيل كودي وإطفاؤه، ونبض كل 5 دقائق (آخر 3 أيام) ====',
                 'انقفال غير طبيعي: %d' % crashes] + events + ['']
    tail = []
    try:
        from resources.lib import trace
        summ = trace.summary_lines()
        if summ:
            head += ['', '==== ملخص آخر الحلقات ===='] + summ + ['']
        b = trace.blob()
        if b:
            tail = ['', '==== sync data (for replay) ====', b, '==== end sync data ====']
    except Exception as e:
        head.append('trace failed: %s' % e)
    return '\n'.join(head + lines[-4500:] + tail)


def menu():
    opts = ['معالج الإعداد (المفاتيح والخدمة الأساسية)',
            'ربط Whisper برمز QR (مزامنة على كلام الفيلم — مجاني)',
            'تسجيل الدخول إلى OpenRouter بضغطة (ذكاء اصطناعي مجاني)',
            'إدخال المفاتيح من الجوال أو المتصفح', 'فحص المفاتيح والاتصال',
            'فتح الإعدادات', 'مسح الذاكرة المؤقتة (ترجمات وأصوات محفوظة)',
            'إنشاء تقرير مشكلة (ملف على سطح المكتب)']
    sel = DLG.select(ADDON_NAME, opts)
    from resources.lib import connect
    if sel == 1:
        connect.groq_qr()
        return
    if sel == 2:
        connect.openrouter_login()
        return
    if sel == 3:
        connect.key_form()
        return
    if sel > 3:
        sel -= 3
    if sel == 0:
        wizard()
    elif sel == 1:
        test_all()
    elif sel == 2:
        ADDON.openSettings()
    elif sel == 3:
        from resources.lib.common import CACHE_DIR
        for f in os.listdir(CACHE_DIR):
            try:
                os.remove(os.path.join(CACHE_DIR, f))
            except OSError:
                pass
        DLG.notification(ADDON_NAME, 'تم المسح ✓', time=2500)
    elif sel == 4:
        report()


if __name__ == '__main__':
    arg = sys.argv[1] if len(sys.argv) > 1 else ''
    if arg == 'osdsync':
        # Piers edition: the player's sync button (AB Tools / AF3 OSD)
        from resources.lib import osdsync
        osdsync.run()
    elif arg == 'guide':
        from resources.lib import guide
        guide.show()
    elif arg == 'wizard':
        wizard()
    elif arg == 'clearcache':
        from resources.lib.common import CACHE_DIR
        for f in os.listdir(CACHE_DIR):
            try:
                os.remove(os.path.join(CACHE_DIR, f))
            except OSError:
                pass
        DLG.notification(ADDON_NAME, 'تم المسح ✓', time=2500)
    elif arg == 'test':
        test_all()
    elif arg == 'report':
        report()
    elif arg == 'news':
        from resources.lib import whatsnew
        whatsnew.mark_seen()
        whatsnew.show()
    elif arg == 'openrouter':
        from resources.lib import connect
        connect.openrouter_login()
    elif arg == 'groqqr':
        from resources.lib import connect
        connect.groq_qr()
    elif arg == 'keyform':
        from resources.lib import connect
        connect.key_form()
    elif arg == 'defaults':
        if set_defaults():
            DLG.notification(ADDON_NAME, 'أصبحت خدمة الترجمة الأساسية ✓', time=3000)
    else:
        menu()
