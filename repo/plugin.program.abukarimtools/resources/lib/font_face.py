# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
font_face.py - ABUKARIM TOOLS (4.12.151)

"Font & Size" entry, font half: pick one fontset of the active skin and make
it the skin's DEFAULT font.

How
---
Every Font.xml of the active skin has a <fontset id="Default">. Its first
<include> (AF3: <include content="Font_Default"> with the font files and
sizes as <param>s) is replaced by a copy of the chosen fontset's include, and
Kodi's own font setting (lookandfeel.font) is set to "Default". So the chosen
typeface is what Kodi loads at boot, after a skin switch, or after anything
that puts the font setting back to Default.

The edit is stateless and exactly reversible, the same style as font_scale:
the skin's original Default include is kept right beside the copy, base64
encoded inside one marker comment (base64 has no "--", so it is a valid XML
comment and no other regex of ours - <size>, <param name="size_*">,
font_regular - ever matches inside it):

    <!--abk-ff:Inter|u=false|PGluY2x1ZGUgY29udGVudD0iRm9udF9EZWZhdWx0Ij4...-->
    <include content="Font_Default"> ...the chosen fontset's params... </include>

u= keeps the Default fontset's own unicode attribute: while a font is chosen
the Default set says unicode="true" (every fontset we copy from is unicode),
so Kodi never skips it for a language that needs a unicode font.

"Skin's own font" puts the original include and attribute back and drops the
marker. A skin update brings the stock Font.xml back, which simply looks
"not chosen" and gets the choice again from reconcile() (called early in
patcher.apply_set, before the per-fontset font patches read font_regular).
Font Size (font_scale) runs after this and scales the copied sizes too; the
copy keeps their <!--abk-fs:N--> originals, so nothing compounds.

The choice lives in addon_data/plugin.program.abukarimtools/font_face.json
({"fontset": "<id>"}, "" = the skin's own) and applies to whichever skin is
active; a skin without that fontset keeps its own Default.
"""
import base64
import json
import os
import re

import xbmc

from resources.lib import paths as _paths

STATE_FILE = os.path.join(_paths.PROFILE, 'font_face.json')
DEFAULT_ID = 'Default'

_FONTSET_RE = re.compile(r'(<fontset\b[^>]*>)(.*?)(</fontset>)', re.S)
_ID_RE = re.compile(r'''\bid\s*=\s*(["'])(.*?)\1''', re.S)
_UNI_RE = re.compile(r'''\bunicode\s*=\s*(["'])(.*?)\1''', re.I)
# one <include> element: <include .../>, or <include ...>...</include>
_INC = r'<include\b(?:[^>]*?/>|[^>]*>.*?</include>)'
_INC_RE = re.compile(_INC, re.S)
_MARK_RE = re.compile(r'<!--abk-ff:([^|>]*)\|u=([^|>]*)\|([A-Za-z0-9+/=]*)-->'
                      r'(\s*)(' + _INC + r')', re.S)
_COMMENT_RE = re.compile(r'<!--.*?-->', re.S)


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools FontFace] %s' % msg, level)


# ---------------------------------------------------------------- state
def get_choice():
    try:
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            v = json.load(f).get('fontset', '')
        return v if isinstance(v, str) else ''
    except Exception:
        return ''


def set_choice(fontset_id):
    fontset_id = fontset_id or ''
    if fontset_id == DEFAULT_ID:
        fontset_id = ''
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'fontset': fontset_id}, f, ensure_ascii=False)
    except Exception as e:
        _log('cannot save choice: %s' % e, xbmc.LOGWARNING)


# ---------------------------------------------------------------- files
def font_xmls(skin_dir):
    """Every Font.xml of skin_dir (one per <res> folder)."""
    from resources.lib import font_scale
    return [p for p in font_scale._skin_font_files(skin_dir)
            if os.path.basename(p).lower() == 'font.xml']


def _b64(s):
    return base64.b64encode(s.encode('utf-8')).decode('ascii')


def _unb64(s):
    return base64.b64decode(s.encode('ascii')).decode('utf-8')


def _fontset_id(open_tag):
    m = _ID_RE.search(open_tag)
    return m.group(2).strip() if m else ''


def _set_unicode(open_tag, value):
    if _UNI_RE.search(open_tag):
        return _UNI_RE.sub('unicode="%s"' % value, open_tag, count=1)
    return open_tag[:-1].rstrip() + ' unicode="%s">' % value


def list_fontsets(text):
    """[(id, regular font file or '')] of one Font.xml, Default left out."""
    out = []
    for m in _FONTSET_RE.finditer(_strip_marker(text)):
        fid = _fontset_id(m.group(1))
        if not fid or fid == DEFAULT_ID or any(fid == o for o, _f in out):
            continue
        inner = _COMMENT_RE.sub('', m.group(2))
        reg = re.search(r'<param\s+name="font_regular"\s*>\s*([^<]+?)\s*</param>', inner)
        out.append((fid, reg.group(1) if reg else ''))
    return out


def _chosen_include(text, fontset_id):
    """The first <include> of fontset `fontset_id` (marker-free text)."""
    for m in _FONTSET_RE.finditer(text):
        if _fontset_id(m.group(1)) == fontset_id:
            inc = _INC_RE.search(_COMMENT_RE.sub(lambda c: ' ' * len(c.group(0)), m.group(2)))
            if inc:
                return m.group(2)[inc.start():inc.end()]
    return None


def _strip_marker(text):
    """Put the skin's original Default include (and unicode attr) back."""
    def _fontset(m):
        if _fontset_id(m.group(1)) != DEFAULT_ID:
            return m.group(0)
        mk = _MARK_RE.search(m.group(2))
        if not mk:
            return m.group(0)
        try:
            orig = _unb64(mk.group(3))
        except Exception:
            return m.group(0)       # damaged marker: leave it alone
        inner = m.group(2)[:mk.start()] + orig + m.group(2)[mk.end():]
        open_tag = m.group(1)
        if mk.group(2):
            open_tag = _set_unicode(open_tag, mk.group(2))
        return open_tag + inner + m.group(3)
    return _FONTSET_RE.sub(_fontset, text)


def face_text(text, fontset_id):
    """Return text with the Default fontset using `fontset_id`'s include
    ('' or an unknown id = the skin's own Default)."""
    clean = _strip_marker(text)
    if not fontset_id or fontset_id == DEFAULT_ID:
        return clean
    chosen = _chosen_include(clean, fontset_id)
    if not chosen:
        return clean
    done = [False]

    def _fontset(m):
        if done[0] or _fontset_id(m.group(1)) != DEFAULT_ID:
            return m.group(0)
        inner = m.group(2)
        masked = _COMMENT_RE.sub(lambda c: ' ' * len(c.group(0)), inner)
        inc = _INC_RE.search(masked)
        if not inc:
            return m.group(0)
        orig = inner[inc.start():inc.end()]
        uni = _UNI_RE.search(m.group(1))
        mark = '<!--abk-ff:%s|u=%s|%s-->' % (fontset_id.replace('|', ' ').replace('-->', ''),
                                            uni.group(2) if uni else '', _b64(orig))
        done[0] = True
        return (_set_unicode(m.group(1), 'true') + inner[:inc.start()] + mark
                + chosen + inner[inc.end():] + m.group(3))

    return _FONTSET_RE.sub(_fontset, clean)


def apply(skin_dir, fontset_id):
    """Bring every Font.xml of skin_dir to `fontset_id`.
    Returns (files_written, errors, applied) - applied False when the skin has
    no such fontset (its own Default stays)."""
    written, errors, applied = 0, [], not fontset_id
    for path in font_xmls(skin_dir):
        try:
            with open(path, 'rb') as f:
                text = f.read().decode('utf-8')
        except Exception as e:
            errors.append('%s: %s' % (os.path.basename(path), e))
            continue
        new = face_text(text, fontset_id)
        if fontset_id and '<!--abk-ff:' in new:
            applied = True
        if new == text:
            continue
        try:
            tmp = path + '.abk_tmp'
            with open(tmp, 'wb') as f:
                f.write(new.encode('utf-8'))
            os.replace(tmp, path)
            written += 1
            _log('%s -> %s' % (path, fontset_id or 'skin default'))
        except Exception as e:
            errors.append('%s: %s' % (os.path.basename(path), e))
            try:
                os.remove(path + '.abk_tmp')
            except OSError:
                pass
    return written, errors, applied


def skin_fontsets(skin_dir):
    for path in font_xmls(skin_dir):
        try:
            with open(path, 'rb') as f:
                sets = list_fontsets(f.read().decode('utf-8'))
            if sets:
                return sets
        except Exception:
            continue
    return []


# ---------------------------------------------------------------- Kodi setting
def kodi_font():
    try:
        r = json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.GetSettingValue',
            'params': {'setting': 'lookandfeel.font'}})))
        return r.get('result', {}).get('value', '')
    except Exception:
        return ''


def use_default_fontset():
    """lookandfeel.font -> Default (the set we just rewrote). Idempotent."""
    if kodi_font() == DEFAULT_ID:
        return False
    try:
        xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue',
            'params': {'setting': 'lookandfeel.font', 'value': DEFAULT_ID}}))
        _log('lookandfeel.font -> Default')
        return True
    except Exception as e:
        _log('cannot set lookandfeel.font: %s' % e, xbmc.LOGWARNING)
        return False


# ---------------------------------------------------------------- sweep
def reconcile():
    """Keep the active skin's Default fontset at the saved choice.
    Returns (ok, msg, wrote). Never raises."""
    try:
        from resources.lib import font_scale
        skin_dir = font_scale._active_skin_dir()
        if not skin_dir:
            return True, '[font] no active skin folder - skipping.', False
        choice = get_choice()
        written, errors, applied = apply(skin_dir, choice)
        skin = os.path.basename(skin_dir)
        if errors:
            return False, '[%s] font (%s) failed: %s' % (
                skin, choice or 'skin default', '; '.join(errors)), written > 0
        if choice and applied:
            use_default_fontset()
        if written:
            return True, '[%s] Patched OK: default font set to %s (%d file(s)).' % (
                skin, choice if applied else 'skin default', written), True
        return True, '[%s] Default font already %s.' % (
            skin, choice if applied else 'skin default'), False
    except Exception as e:
        return False, '[font] reconcile failed: %s' % e, False
