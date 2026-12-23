# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. GPL-3.0-or-later (port of Moonrise by jamal2362), see resources/licenses/GPL-3.0.txt
"""Moonrise -> AF3 "Moonrise Player" port generator (AB Tools 4.12.136, 4.12.137).

    python3 port.py <skin.moonrise checkout> <out dir>

Takes Moonrise's Video OSD (VideoOSD.xml) and seek bar / pause screen
(DialogSeekBar.xml), follows every include / variable / expression / constant
they use, and writes them as one AF3 include file with everything renamed
ABK_MR_* (fonts abk_mr_*, textures abk_mr/..., skin settings and window
properties abk.mr.*, skin strings -> AB Tools strings). Textures are pulled
out of Moonrise's media/Textures.xbt (xbt.py). Writes:

    Includes_ABK_MoonrisePlayer.xml   the includes
    media/...                         textures (go to AF3 media/abk_mr/)
    media.txt, fonts.txt, strings.json
"""
import json
import os
import re
import sys

from lxml import etree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xbt  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
X = os.path.join(SRC, '1080i')
ALL = {f: open(os.path.join(X, f), encoding='utf-8').read() for f in os.listdir(X) if f.endswith('.xml')}
TOP = ('VideoOSD.xml', 'DialogSeekBar.xml')
KINDS = ('include', 'variable', 'expression', 'constant')
DEFS = {k: {} for k in KINDS}
for fn, s in ALL.items():
    for k in KINDS:
        for m in re.finditer(r'<%s name="([^"]+)"' % k, s):
            DEFS[k].setdefault(m.group(1), fn)


def body(kind, name):
    fn = DEFS[kind].get(name)
    if not fn:
        return None
    s = ALL[fn]
    i = s.index('<%s name="%s"' % (kind, name))
    if kind == 'include':
        depth = 0
        for m in re.finditer(r'<include\b[^>]*?(/?)>|</include>', s[i:]):
            if m.group(0).startswith('</'):
                depth -= 1
            elif not m.group(1):
                depth += 1
            if depth == 0:
                return s[i:i + m.end()]
    if kind == 'constant':
        return s[i:s.index('</constant>', i) + 11]
    return s[i:s.index('</%s>' % kind, i) + len(kind) + 3]


SEEN = {k: [] for k in KINDS}


def _want(kind, n, dynamic=False):
    """n, or every defined name starting with n ($VAR[Name$PARAM[x]])."""
    if not dynamic:
        return [n] if n in DEFS[kind] else []
    return [d for d in DEFS[kind] if d.startswith(n)]


def scan(s):
    incs = re.findall(r'<include(?: [^>]*?)?>([A-Za-z0-9_]+)</include>', s) + \
        re.findall(r'<include content="([A-Za-z0-9_]+)"', s)
    for kind, names in (('include', incs),
                        ('variable', re.findall(r'\$VAR\[([A-Za-z0-9_]+)(\$PARAM)?', s)),
                        ('expression', re.findall(r'\$EXP\[([A-Za-z0-9_]+)(\$PARAM)?', s))):
        for n in names:
            n, dyn = (n if isinstance(n, tuple) else (n, ''))
            found = _want(kind, n, bool(dyn))
            for d in found:
                if d not in SEEN[kind]:
                    SEEN[kind].append(d)
                    scan(body(kind, d))
            if not found:
                print('UNDEFINED', kind, n)
    # names handed over as a parameter and used as $EXP[$PARAM[x]] / $VAR[$PARAM[x]]
    for n in re.findall(r'<param name="[^"]+" value="([A-Za-z][A-Za-z0-9_]*)"', s):
        for kind in ('expression', 'variable'):
            if n in DEFS[kind] and n not in SEEN[kind]:
                SEEN[kind].append(n)
                scan(body(kind, n))
    for n in set(re.findall(r'\b([a-z][a-z0-9_]*)\b', s)):
        if n in DEFS['constant'] and n not in SEEN['constant']:
            SEEN['constant'].append(n)


# ---------- window bodies ----------
parser = ET.XMLParser(remove_blank_text=False, strip_cdata=False)


def window(fname):
    return ET.fromstring(ALL[fname].encode('utf-8'), parser)


osd = window('VideoOSD.xml')
seek = window('DialogSeekBar.xml')
# the seek bar's slider id 401 is Kodi's own seek slider - AF3 keeps it
for c in seek.find('controls').iter('control'):
    if c.get('id') == '401':
        c.getparent().remove(c)
        break


def inner(el):
    return '\n'.join(ET.tostring(e, encoding='unicode') for e in el if isinstance(e.tag, str))


OSD_CONTROLS = inner(osd.find('controls'))
SEEK_CONTROLS = inner(seek.find('controls'))
OSD_ROOT = [ET.tostring(e, encoding='unicode') for e in osd
            if isinstance(e.tag, str) and e.tag in ('include', 'onload', 'onunload')
            and not (e.tag == 'include' and (e.text or '').startswith('Anim_'))]
# 5.0.2: the seek bar's own window-level includes (Moonrise 5fd10cd: the
# bedtime tick position, MROSD_BedTickOnload) - includes only, no Anim_*
SEEK_ROOT = [ET.tostring(e, encoding='unicode') for e in seek
             if isinstance(e.tag, str) and e.tag == 'include'
             and not (e.text or '').startswith('Anim_')]
# 5.0.8: Moonrise 01a2ccb fetches the OSD's cast and crew ahead, in the full
# screen video (VideoFullScreen.xml): the window's preload on/unload actions
# and its MROSD_Preload include. Nothing else of that window is taken.
fs = window('VideoFullScreen.xml')
FS_ROOT = [ET.tostring(e, encoding='unicode') for e in fs
           if isinstance(e.tag, str) and e.tag in ('onload', 'onunload')
           and 'osdpreload' in (e.text or '') + ' ' + (e.text or '').replace('.', '')]
FS_CONTROLS = '\n'.join(ET.tostring(e, encoding='unicode') for e in fs.find('controls')
                        if isinstance(e.tag, str) and e.tag == 'include' and (e.text or '') == 'MROSD_Preload')
assert len(FS_ROOT) == 5 and FS_CONTROLS, (len(FS_ROOT), FS_CONTROLS)
scan(OSD_CONTROLS + SEEK_CONTROLS + '\n'.join(OSD_ROOT + SEEK_ROOT + FS_ROOT) + FS_CONTROLS + ALL['Defaults.xml'])
print({k: len(v) for k, v in SEEN.items()})

DEF_TXT = '\n'.join(body(k, n) for k in ('expression', 'variable', 'include') for n in SEEN[k])

# ---------- Moonrise control defaults (Defaults.xml), appended to every control ----------
DEFAULTS = {}
for d in ET.fromstring(ALL['Defaults.xml'].encode('utf-8'), parser).iter('default'):
    DEFAULTS[d.get('type')] = [e for e in d if isinstance(e.tag, str)]


def apply_defaults(root):
    for el in root.iter('control'):
        for dflt in DEFAULTS.get(el.get('type'), []):
            if el.find(dflt.tag) is None:
                el.append(ET.fromstring(ET.tostring(dflt)))


def with_defaults(xml_text):
    root = ET.fromstring(('<r>' + xml_text + '</r>').encode('utf-8'), parser)
    apply_defaults(root)
    return ''.join(ET.tostring(e, encoding='unicode') if isinstance(e.tag, str) else '' for e in root)


OSD_CONTROLS = with_defaults(OSD_CONTROLS)
SEEK_CONTROLS = with_defaults(SEEK_CONTROLS)
DEF_TXT = with_defaults(DEF_TXT)

# ---------- names ----------
COLORS = dict(re.findall(r'<color name="([^"]+)">([0-9A-Fa-f]{8})</color>',
                         open(os.path.join(SRC, 'colors', 'defaults.xml'), encoding='utf-8').read()))
FONTS = {}
for m in re.finditer(r'<font>\s*<name>([^<]+)</name>(.*?)</font>', ALL['Font.xml'], re.S):
    FONTS.setdefault(m.group(1), m.group(2))
PO = open(os.path.join(SRC, 'language', 'resource.language.en_gb', 'strings.po'), encoding='utf-8').read()
EN = dict((int(k), v) for k, v in re.findall(r'msgctxt "#(\d+)"\nmsgid "((?:[^"\\]|\\.)*)"', PO))
# 4.12.161: fixed ids (strings_ids.json) - a new Moonrise string used to
# renumber every string after it
_IDS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'strings_ids.json')))
used_fonts, used_tex = set(), set()


def rename(t):
    for kind, pfx in (('include', 'ABK_MR_'), ('variable', 'ABK_MR_'), ('expression', 'ABK_MR_')):
        for n in sorted(SEEN[kind], key=len, reverse=True):
            q = re.escape(n)
            if kind == 'include':
                t = re.sub(r'(<include name="|<include content="|<include>|<include condition="[^"]*">)%s(?=["<])' % q,
                           r'\g<1>' + pfx + n, t)
            else:
                tag, ref = ('variable', 'VAR') if kind == 'variable' else ('expression', 'EXP')
                t = t.replace('<%s name="%s"' % (tag, n), '<%s name="%s%s"' % (tag, pfx, n))
                t = re.sub(r'\$%s\[%s(?=[\]$,])' % (ref, q), '$%s[%s%s' % (ref, pfx, n), t)
    # 4.12.139: expression / variable names passed as parameter values
    if '$EXP[$PARAM[' in t or '$VAR[$PARAM[' in t or '<param name=' in t:
        names = set(SEEN['expression']) | set(SEEN['variable'])
        t = re.sub(r'(<param name="[^"]+" value=")([A-Za-z][A-Za-z0-9_]*)(")',
                   lambda m: m.group(1) + ('ABK_MR_' + m.group(2) if m.group(2) in names else m.group(2)) + m.group(3), t)
    # dynamic $VAR[Prefix$PARAM[x]] names (defs already renamed above)
    for kind, ref in (('variable', 'VAR'), ('expression', 'EXP')):
        for n in set(re.findall(r'\$%s\[([A-Za-z0-9_]+)\$PARAM' % ref, t)):
            if not n.startswith('ABK_MR_'):
                t = t.replace('$%s[%s$PARAM' % (ref, n), '$%s[ABK_MR_%s$PARAM' % (ref, n))
    # 4.12.138: constants written in as numbers - AF3 did not resolve them
    # through $PARAM (the OSD panel came out full width, shifted right)
    for n in SEEN['constant']:
        v = re.search(r'>([^<]*)<', body('constant', n)).group(1).strip()
        t = re.sub(r'(?<=[>"\s(,])%s(?=[<"\s),])' % re.escape(n), v, t)

    def font(m):
        used_fonts.add(m.group(1))
        return 'abk_mr_' + m.group(1)
    names = '|'.join(sorted((re.escape(f) for f in FONTS), key=len, reverse=True))
    t = re.sub(r'(?<=[>"])(%s)(?=[<"])' % names, font, t)
    cols = '|'.join(sorted((re.escape(c) for c in COLORS), key=len, reverse=True))
    t = re.sub(r'(?<=[>"])(%s)(?=[<"])' % cols, lambda m: COLORS[m.group(1)], t)
    return t


# ---------- textures ----------
XD, XF = xbt.read(os.path.join(SRC, 'media', 'Textures.xbt'))
LOOSE = {}
for r, _d, fs in os.walk(os.path.join(SRC, 'media')):
    for f in fs:
        if f.endswith('.png'):
            p = os.path.relpath(os.path.join(r, f), os.path.join(SRC, 'media')).replace(os.sep, '/')
            LOOSE[p] = os.path.join(r, f)
ALLTEX = set(XF) | set(LOOSE)
TOPDIRS = sorted({p.split('/')[0] for p in ALLTEX if '/' in p}, key=len, reverse=True)


def textures(t):
    pat = r'(?<=[>"])((?:%s)/(?:[^<"]*?\.png|[A-Za-z0-9_/]*/))(?=[<"])' % '|'.join(map(re.escape, TOPDIRS))

    def rep(m):
        p = m.group(1)
        if p.endswith('/'):                  # a folder ($VAR[...]name.png after it)
            used_tex.update(x for x in ALLTEX if x.startswith(p))
            return 'abk_mr/' + p
        rx = '^' + re.sub(r'\\\$(?:INFO|VAR|PARAM|ESCINFO)\\\[.*?\\\]', '.*', re.escape(p)) + '$'
        hits = [x for x in ALLTEX if re.match(rx, x)]
        if not hits:
            print('texture not found:', p)
        used_tex.update(hits)
        return 'abk_mr/' + p
    return re.sub(pat, rep, t)


# ---------- strings, settings, properties, scripts ----------
STRMAP = {}


def strings(t):
    def s(m):
        sid = int(m.group(1))
        if sid not in STRMAP:
            if str(sid) in _IDS['map']:
                STRMAP[sid] = _IDS['map'][str(sid)]
            else:
                STRMAP[sid] = _IDS['free'].pop(0)
                _IDS['map'][str(sid)] = STRMAP[sid]
                print('NEW STRING %d -> %d: %s' % (sid, STRMAP[sid], EN.get(sid)))
        return '$ADDON[plugin.program.abukarimtools %d]' % STRMAP[sid]
    return re.sub(r'\$LOCALIZE\[(3[1-9]\d{3})\]', s, t)


def settings(t):
    # ratings: TMDb Helper's own player properties instead of moonrise_home.py
    for k in re.findall(r'moonrise\.rt\.([a-z0-9_]+)', t):
        if k not in ('src', 'tmdb_id', 'osdpath', 'path', 'nextpath'):
            t = t.replace('Property(moonrise.rt.%s)' % k, 'Property(TMDbHelper.Player.%s)' % k)
    # the OSD's cast / crew rows: TMDb Helper's window manager needs a base
    # window (call_auto) - without one activate_base times out and nothing
    # opens (5.0.3). Moonrise's 1171 is an empty dialog over the video; AF3's
    # 1171 is its views dialog and its 1190 a full window with a background,
    # so the port ships its own empty dialog 1188 (Custom_1188_ABK_MR_InfoBase).
    t = t.replace(',call_auto=1171', ',call_auto=1188')
    t = re.sub(r'\bmoonrise\.(?=[a-z])', 'abk.mr.', t)
    return t


AWARDS_ONLOAD = (
    '<!-- ABK: ratings come from TMDb Helper\'s player properties (no moonrise_home.py) -->\n'
    '        <onload>SetProperty(abk.mr.rt.src,player,home)</onload>\n'
    '        <onload>SetProperty(abk.mr.rt.tmdb_id,player,home)</onload>\n'
    '        <onload>ClearProperty(abk.mr.rt.osdpath,home)</onload>')


def convert(t):
    t = rename(t)
    t = textures(t)
    t = strings(t)
    t = settings(t)
    return t


defs = convert(DEF_TXT)
# 4.12.137: Stats opens TinyPPI (AF3's PPI button does the same)
# (Moonrise 2.01.0 does this itself: $VAR[MROSD_StatsAction] = RunAddon(script.tinyppi)
# when TinyPPI is enabled, else Action(PlayerProcessInfo))
defs = defs.replace('value="Action(PlayerProcessInfo)"', 'value="RunScript(script.tinyppi)"')
# 5.2.75: "Statistics Window: Aeon MQ 9" (af3_statsstyle.py) wins over both
defs = defs.replace('<variable name="ABK_MR_MROSD_StatsAction">\n', '<variable name="ABK_MR_MROSD_StatsAction">\n'
                    '\t\t<value condition="Skin.HasSetting(abk.stats.aeon)">RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/aeon_stats.py)</value>'
                    '  <!-- ABUKARIM: Aeon MQ 9 statistics -->\n')
defs = re.sub(r'(<include name="ABK_MR_MROSD_AwardsOnload">)[\s\S]*?(</include>)',
              lambda m: m.group(1) + '\n        ' + AWARDS_ONLOAD + '\n    ' + m.group(2), defs)
# 4.12.141: with a next-up title on the info row the ratings only had 540 px
# and the sixth rating lost its number; ratings 760, next-up title max 300
assert '<param name="withnext_w" value="540"/>' in OSD_CONTROLS
OSD_CONTROLS = OSD_CONTROLS.replace('<param name="withnext_w" value="540"/>', '<param name="withnext_w" value="760"/>')
_i = defs.index('<include name="ABK_MR_MROSD_InfoRow">')
_j = defs.index('</definition>', _i)
assert defs.count('<width max="480">auto</width>', _i, _j) == 1
defs = defs[:_i] + defs[_i:_j].replace('<width max="480">auto</width>', '<width max="300">auto</width>') + defs[_j:]
# 4.12.161: the "Sleep after this" pill becomes AB Tools' Subtitle Look
# button (the Aa button of the Lucent / AF3 player: sub_quick.py panel)
SUBLOOK = 'RunPlugin(plugin://plugin.program.abukarimtools/?mode=subtitle_style)'
_sl = re.compile(r'(\s*<onclick condition="[^"]*abk\.mr\.sleepafter[^"]*">[^<]*</onclick>){3}')
assert len(_sl.findall(defs)) == 1
defs = _sl.sub('\n\t\t\t\t\t\t<onclick>CancelAlarm(osd_timeout,true)</onclick>\n\t\t\t\t\t\t<onclick>%s</onclick>' % SUBLOOK, defs)
_ic = re.compile(r'<left>22</left>(\s*)<top>20</top>(\s*)<width>24</width>(\s*)<height>24</height>(\s*<texture colordiffuse="[^"]+">)abk_mr/moonrise/icons/sleep\.png')
assert len(_ic.findall(defs)) == 2
defs = _ic.sub(r'<left>18</left>\1<top>16</top>\2<width>32</width>\3<height>32</height>\4abk_mr/abk/substyle.png', defs)
for _v, _val in (('ABK_MR_MROSD_SleepRest', '$VAR[ABK_MR_MR_Raised]'),
                 ('ABK_MR_MROSD_SleepInk', '$VAR[ABK_MR_MR_Ink]'),
                 ('ABK_MR_MROSD_SleepLabel', '$ADDON[plugin.program.abukarimtools 32227]')):
    defs, _n = re.subn(r'(<variable name="%s">)[\s\S]*?(</variable>)' % _v, r'\1<value>%s</value>\2' % _val.replace('$', '$'), defs)
    assert _n == 1, _v
osd_c = convert(OSD_CONTROLS)
seek_c = convert(SEEK_CONTROLS)
root_items = convert('\n'.join(OSD_ROOT))
seek_root_items = convert('\n'.join(SEEK_ROOT))
fs_root_items = convert('\n'.join(FS_ROOT))
fs_c = convert(FS_CONTROLS)

ON = 'Skin.HasSetting(abk.moonriseplayer)'
# 4.12.138: the film's colour (AB Tools' resources/lib/moonrise_colours.py)
COLOURS = ('<onload condition="!Skin.HasSetting(abk.mr.noartcolour) + Player.HasVideo + !Pvr.IsPlayingTV">'
           'RunScript(special://home/addons/plugin.program.abukarimtools/resources/lib/moonrise_colours.py,player)</onload>')
RUN = '!Pvr.IsPlayingTV'
head = ('<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!-- AB Tools "AF3: Moonrise Player" - the player of the Moonrise skin by jamal2362\n'
        '     (github.com/CE-Repo/skin.moonrise, GPL-2.0-or-later), ported to Arctic Fuse 3:\n'
        '     Video OSD and the seek bar / pause screen. Shown while the skin bool\n'
        '     abk.moonriseplayer is set; live TV keeps the AF3 player.\n'
        '     Generated by tools/moonrise_player/port.py - do not hand-edit. -->\n<includes>\n')
win = ('    <include name="ABK_MR_VideoOSD_Window">\n'
       '        %s\n'
       '        <onload condition="%s + !Player.PauseEnabled">SetFocus(603)</onload>\n'
       '        <onload condition="%s + Player.PauseEnabled">SetFocus(602)</onload>\n'
       '        %s\n'
       '    </include>\n'
       '    <include name="ABK_MR_SeekBar_Window">\n'
       '        %s\n'
       '    </include>\n') % (root_items.replace('\n', '\n        '), RUN, RUN, COLOURS,
                          ((seek_root_items.replace('\n', '\n        ') + '\n        ')
                           if seek_root_items.strip() else '') + COLOURS)


# 4.12.137: Moonrise draws its OSD 1760 px wide (80..1840); on AF3 it is
# scaled down from the bottom centre so it sits narrower on the screen.
# 4.12.141: back to full size on the AM9 (the 4.12.137 "too wide" came from
# the Mac window cutting the GUI's right side); 100 = no zoom element
ZOOM = 100
ZOOM_ANIM = ('            <animation effect="zoom" start="%d" end="%d" center="960,1080" time="0" '
             'condition="true">Conditional</animation>\n' % (ZOOM, ZOOM)) if ZOOM != 100 else ''


def group(name, inner_xml, visible):
    return ('    <include name="%s">\n        <control type="group">\n            <visible>%s</visible>\n%s%s\n'
            '        </control>\n    </include>\n' % (name, visible, ZOOM_ANIM, inner_xml))


# 5.0.8: full screen video - the cast / crew preload (Moonrise 01a2ccb)
fs_win = ('    <include name="ABK_MR_FullScreen_Window">\n'
          '        %s\n'
          '    </include>\n') % fs_root_items.replace('\n', '\n        ')
body_xml = (defs + '\n' + win + fs_win
            + group('ABK_MR_VideoOSD', osd_c, RUN)
            + group('ABK_MR_SeekBar', seek_c, RUN)
            + group('ABK_MR_FullScreen', fs_c, RUN))
out = head + body_xml + '</includes>\n'
ET.fromstring(out.encode('utf-8'))           # well-formed
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'Includes_ABK_MoonrisePlayer.xml'), 'w', encoding='utf-8').write(out)

# "Sleep after this" (Moonrise Custom_1155_SleepAfter.xml) as AF3 custom window 1187
sl = settings(ALL['Custom_1155_SleepAfter.xml']).replace('id="1155"', 'id="1187"')
sl = sl.replace('<!-- "Sleep after this"', '<!-- AB Tools "AF3: Moonrise Player" - from Moonrise by jamal2362 (GPL-2.0-or-later). "Sleep after this"')
ET.fromstring(sl.encode('utf-8'))
open(os.path.join(OUT, 'Custom_1187_ABK_MR_SleepAfter.xml'), 'w', encoding='utf-8').write(sl)
# 5.0.3: base window for TMDb Helper's window manager during playback (Moonrise's
# Custom_1171_InfoBaseOSD.xml), so a person opened from the OSD cast / crew row
# shows its info dialog over the video.
open(os.path.join(OUT, 'Custom_1188_ABK_MR_InfoBase.xml'), 'w', encoding='utf-8').write(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<!-- AB Tools Moonrise Player: base window for TMDb Helper\'s window manager\n'
    '     during playback (Moonrise Custom_1171_InfoBaseOSD.xml). Generated by\n'
    '     tools/moonrise_player/port.py - do not hand-edit. -->\n'
    '<window type="dialog" id="1188">\n'
    '\t<controls/>\n'
    '</window>\n')

# media
for p in sorted(used_tex):
    dst = os.path.join(OUT, 'media', *p.split('/'))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if p in LOOSE:
        open(dst, 'wb').write(open(LOOSE[p], 'rb').read())
    else:
        xbt.extract(XD, XF[p], dst)
# 4.12.161: AB Tools' Subtitle Look icon for the former sleep pill
_sub = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'resources', 'af3_substyle', 'substyle.png')
os.makedirs(os.path.join(OUT, 'media', 'abk'), exist_ok=True)
open(os.path.join(OUT, 'media', 'abk', 'substyle.png'), 'wb').write(open(_sub, 'rb').read())
used_tex.add('abk/substyle.png')
open(os.path.join(OUT, 'media.txt'), 'w').write('\n'.join(sorted(used_tex)))

# fonts: Moonrise's sizes, the AF3 fontset's own files (Arabic-safe)
fl = []
for n in sorted(used_fonts):
    b = FONTS[n]
    fn = re.search(r'<filename>([^<]+)</filename>', b).group(1)
    sz = re.search(r'<size>([^<]+)</size>', b).group(1)
    ls = re.search(r'<linespacing>([^<]+)</linespacing>', b)
    weight = 'font_regular' if re.search(r'Regular|Medium', fn) and 'Display' not in fn and 'Serif' not in fn else 'font_bold'
    fl.append('<font><name>abk_mr_%s</name><filename>$PARAM[%s]</filename><size>%s</size>%s</font>'
              % (n, weight, sz, '<linespacing>%s</linespacing>' % ls.group(1) if ls else ''))
open(os.path.join(OUT, 'fonts.txt'), 'w').write('\n'.join(fl))
json.dump({str(v): [k, EN.get(k, '??')] for k, v in STRMAP.items()},
          open(os.path.join(OUT, 'strings.json'), 'w'), ensure_ascii=False, indent=0)

rest = re.sub(r'abk_mr\w*|ABK_MR_\w+|abk\.mr\.', '', out)
print('fonts', len(fl), 'textures', len(used_tex), 'strings', len(STRMAP))
print('leftover moonrise:', sorted(set(re.findall(r'moonrise[^\s"<]{0,30}', rest)))[:20])
print('leftover LOCALIZE 31xxx:', re.findall(r'\$LOCALIZE\[3[1-9]\d{3}\]', out)[:5])
print('scripts:', sorted(set(re.findall(r'RunScript\(([^,)]+)', out))))
