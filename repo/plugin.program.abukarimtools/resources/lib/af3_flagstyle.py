# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""
af3_flagstyle.py - ABUKARIM TOOLS (4.8.68, Lucent + samples 4.8.69, Black & White replaces Neon 4.8.73,
                    the remaining FR-Badges sets 4.8.75)

Toggles entry "AF3: OSD Flags Style" - a selection dialog with a sample
picture of every option (resources/flagstyle_samples/<style>.png):

    auto        (default) follows "AF3: Lucent Look": Lucent badges while the
                Lucent Look is on, the classic colour badges otherwise
    colorful    the classic colour badges (resource.images.af3.classicflags)
    retro       Retro Logos: the old glossy brand logos of the classic Kodi
                media-flags pack (Dolby, dts, DivX, Blu-ray ...) - 5.2.24
    aeonmq      Aeon MQ 9: the media flags of MarcosQui's skin (CC BY-SA 4.0,
                resource.images.af3.frbadges 1.0.26) - 5.2.74
    lucent      white glass pills like the Lucent info pills  \
    glass       FR-Badges Glass          \
    blackwhite  FR-Badges Black & White   |  resource.images.af3.frbadges
    whiteblack  FR-Badges White & Black   |  (MIT, farizmohd70/FR-Badges,
    tinted      drawn for AB Tools: one colour per quality tier (5.2.55)
    vincent     Badges-Nuvio by Vincent Grimond, downloaded from his own
                repository when picked (flagstyle_remote.py, 5.2.55)
    minimal     FR-Badges Minimal         |   mapped onto the classic layout:
    light       FR-Badges Light          /    audio/ channels/ source/ ...)

The Piers AF3 reads every OSD / footer badge through the skin variable
Flags_Badge_Directory (Includes_Colors.xml), which already holds full
resource:// paths. reconcile() puts ONE marked <value> line first in that
variable for the chosen FR style, gated on the add-on being enabled:

  <value condition="System.AddonIsEnabled(resource.images.af3.frbadges)">
      resource://resource.images.af3.frbadges/<style></value>  <!-- ABUKARIM: flag style -->

so with the add-on missing or disabled the skin falls straight back to the
classic colourful / monochrome lines below it. "Classic" removes the line.
patcher.apply_set runs reconcile() after every patch pass, so an AF3 update
gets the chosen style back. The skin still gates the OSD extras row and the
footer codec row on resource.images.af3.classicflags (AF3: Classic OSD
Flags), so picking an FR style also switches that toggle on.

4.8.69 - the AF3 Lucent Player draws its own pills (media/abk_lp/flags) in
the OSD, the pause card and the footer row. Those now go through the skin
variable ABK_LP_FlagDir (Includes_ABK_LucentPlayer.xml,
tools/lucent_player/af3_flagstyle.py), which reads Skin.String(abk.flagstyle):
empty = the Lucent pills (Automatic / Lucent), otherwise
resource://resource.images.af3.frbadges/<style>/lucent_player/ (same file
names as the Lucent pills). sync_skin_string() keeps that string in step.

Any explicit pick (Classic included) overrides the Lucent Look: only "auto"
lets the Lucent Look choose. resource.images.af3.frbadges is a hard
requirement of AB Tools (4.8.69), and start_boot_ensure() puts it back when
it is missing or disabled whatever the style.

The choice is saved in addon_data (af3_flagstyle.json).
"""
import json
import os
import re
import threading

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib.i18n import T

SKIN_ID = 'skin.arctic.fuse.3'
# 4.10.4: skins that ship the Lucent Player and read Skin.String(abk.flagstyle)
LP_SKINS = (SKIN_ID, 'skin.arctic.zephyr.rounded', 'skin.plexux')     # 5.2.93: PlexUX, ABUKARIM build
RES_ID = 'resource.images.af3.frbadges'
TITLE = 'ABUKARIM TOOLS'
DEFAULT = 'auto'
CLASSIC = 'colorful'
# (style, label id, description id shown under the label in the picker)
# 4.12.54: Glass Vibrant, Pastel, Glow Bar, Pixel (resource.images.af3.frbadges 1.0.18)
# 5.2.24: Retro Logos - the classic Kodi media-flags logos (resource.images.af3.frbadges 1.0.20)
STYLES = (('auto', 32242, 32243), ('colorful', 32231, 32244), ('tinted', 32860, 32861), ('vincent', 32862, 32863),
          ('aeonmq', 32866, 32867), ('retro', 32751, 32752), ('lucent', 32241, 32245),
          ('glass', 32232, 32246), ('glassvibrant', 32385, 32386), ('solid', 32251, 32252),
          ('frost', 32253, 32254), ('whiteblack', 32234, 32248), ('blackwhite', 32233, 32247),
          ('minimal', 32235, 32249), ('pastel', 32387, 32388), ('light', 32236, 32250),
          ('icondark', 32255, 32256), ('iconlight', 32257, 32258), ('split', 32259, 32260),
          ('neonicon', 32261, 32262), ('textwhite', 32263, 32264), ('textblack', 32265, 32266),
          ('glowbar', 32389, 32390), ('pixel', 32391, 32392),
          ('off', 32267, 32268))
OFF = 'off'
_GATE_RE = re.compile(r'(<expression name="Exp_ABK_ClassicFlags">)(.*?)(</expression>)', re.S)
_GATE_ADD = ' + !String.IsEqual(Skin.String(abk.flagstyle),off)'
# 4.12.166: the same expression gates the footer codec row of Home / the hubs;
# outside the player it shows only with "Codec badges on Home" (abk.hubcodecs);
# Skin Settings keeps its four flag entries (gated on the same expression)
_HUB_ADD = (' + [Window.IsActive(fullscreenvideo) | Window.IsActive(skinsettings)'
            ' | Skin.HasSetting(abk.hubcodecs)]')
_LABEL = {k: l for k, l, _d in STYLES}
_PREVIEWS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                         'resources', 'flagstyle_previews')
_SAMPLES = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        'resources', 'flagstyle_samples')
MARK = '<!-- ABUKARIM: flag style -->'
_VAR_RE = re.compile(r'(<variable name="Flags_Badge_Directory">)(.*?)(</variable>)', re.S)
_MARK_LINE_RE = re.compile(r'\n[ \t]*<value[^\n]*' + re.escape(MARK) + r'[^\n]*')
_STATE = os.path.join(xbmcvfs.translatePath('special://profile/addon_data/'),
                      'plugin.program.abukarimtools', 'af3_flagstyle.json')
_ADDONS = xbmcvfs.translatePath('special://home/addons/')
_LOCK = threading.Lock()


def _log(msg, level=xbmc.LOGINFO):
    xbmc.log('[AbukarimTools FlagStyle] %s' % msg, level)


def get_style():
    try:
        with open(_STATE, 'r', encoding='utf-8') as f:
            st = json.load(f).get('style')
        return st if st in _LABEL else DEFAULT
    except Exception:
        return DEFAULT


def set_style(style):
    try:
        os.makedirs(os.path.dirname(_STATE), exist_ok=True)
        with open(_STATE, 'w', encoding='utf-8') as f:
            json.dump({'style': style}, f)
    except Exception as e:
        _log('state not saved: %s' % e, xbmc.LOGWARNING)


def _shown(style):
    """The style folder to use: Badges-Nuvio is built on the box, so it falls
    back to metal (its base) while it is not there."""
    if style == 'vincent':
        from resources.lib import flagstyle_remote
        if not flagstyle_remote.ready():
            return flagstyle_remote.BASE
    if style == 'aeonmq' and _is_local(RES_ID) and not os.path.isdir(os.path.join(_ADDONS, RES_ID, 'resources', style)):
        return 'retro'                    # badge add-on older than 1.0.26: the nearest look
    return style


def mode_label(style=None):
    return T(_LABEL[style or get_style()])


def _is_local(addon_id):
    return os.path.isfile(os.path.join(_ADDONS, addon_id, 'addon.xml'))


def res_ready():
    return bool(xbmc.getCondVisibility('System.AddonIsEnabled(%s)' % RES_ID))


def _repo_id():
    try:
        from resources.lib import origin_fix
        return origin_fix.AF3_REPO
    except Exception:
        return 'repository.taiseer'


def ensure():
    """Install + enable resource.images.af3.frbadges from AF3's repository
    (same path as AF3: Classic OSD Flags). Silent, never raises."""
    if res_ready():
        return True
    if not _LOCK.acquire(False):
        return False
    repo = _repo_id()
    try:
        from resources.lib import addon_portal as ap
        if _is_local(RES_ID):
            return ap._enable(RES_ID)
        try:
            from resources.lib import origin_fix
            origin_fix.ensure_repo_installed(repo)
        except Exception as e:
            _log('repo check failed: %s' % e, xbmc.LOGWARNING)
        ok = False
        if _is_local(repo):
            zip_url, ver = ap._resolve_zip_in_repo(repo, RES_ID)
            if zip_url:
                _log('%s %s <- %s' % (RES_ID, ver, zip_url))
                ok = ap._install_zip(zip_url, RES_ID)
        if not ok:
            _log('%s: falling back to InstallAddon' % RES_ID, xbmc.LOGWARNING)
            ok = ap._kodi_install(RES_ID)
        if not ok:
            _log('%s could not be installed' % RES_ID, xbmc.LOGWARNING)
            return False
        enabled = ap._enable(RES_ID)
        ap._force_origin(RES_ID, repo)
        _log('%s installed from %s (enabled=%s)' % (RES_ID, repo, enabled))
        return enabled
    except Exception as e:
        _log('install failed: %s' % e, xbmc.LOGWARNING)
        return False
    finally:
        _LOCK.release()


def _skin_dir():
    try:
        from resources.lib import patcher
        d = patcher._resolve_addon_dir(SKIN_ID)
        if d:
            return d
    except Exception:
        pass
    d = xbmcvfs.translatePath('special://home/addons/%s/' % SKIN_ID)
    return d if os.path.isdir(d) else None


def apply_to_text(content, style):
    """Pure text step (unit-testable). Returns (new_content, status) where
    status is 'ok', 'novar' (variable missing) or 'oldskin' (folder-name
    layout from before 50.11.68 - FR styles need the resource:// layout)."""
    m = _VAR_RE.search(content)
    if not m:
        return content, 'novar'
    body = _MARK_LINE_RE.sub('', m.group(2))
    if style not in (CLASSIC, OFF):
        if 'resource://' not in body:
            return content[:m.start(2)] + body + content[m.end(2):], 'oldskin'
        indent = re.search(r'\n([ \t]*)<value', body)
        indent = indent.group(1) if indent else ' ' * 8
        if style == DEFAULT:          # follow the Lucent Look
            cond, folder = 'Skin.HasSetting(abk.lucent) + System.AddonIsEnabled(%s)' % RES_ID, 'lucent'
        else:                         # explicit pick: wins over the Lucent Look
            cond, folder = 'System.AddonIsEnabled(%s)' % RES_ID, style
        line = ('\n%s<value condition="%s">resource://%s/%s</value>  %s'
                % (indent, cond, RES_ID, folder, MARK))
        body = line + body
    return content[:m.start(2)] + body + content[m.end(2):], 'ok'


def lp_style(style=None):
    """Value of Skin.String(abk.flagstyle) for the Lucent Player pills."""
    style = _shown(style or get_style())
    return '' if style in (DEFAULT, 'lucent') else style     # 'off' is kept: the skin gates on it


def gate_text(content):
    """4.8.77: AF3's badge rows (OSD extras + footer codecs) are gated on
    Exp_ABK_ClassicFlags; add "+ not Off" to it once. """
    m = _GATE_RE.search(content)
    if not m:
        return content, False
    body, changed = m.group(2).strip(), False
    for add in (_GATE_ADD, _HUB_ADD):          # 4.12.166: + only in the player
        if add.strip() not in body:
            body = '[%s]%s' % (body, add)
            changed = True
    if not changed:
        return content, False
    return content[:m.start(2)] + body + content[m.end(2):], True


def _migrate():
    """The retired "AF3: Classic OSD Flags" switch: an Off there becomes the
    Off style (only when no style was ever picked), then the old id goes."""
    try:
        from resources.lib import patcher
        disabled = set(patcher._load_disabled())
        if 'af3_classicflags' in disabled:
            if not os.path.exists(_STATE):
                set_style(OFF)
                _log('migrated: Classic OSD Flags was off -> style Off')
            disabled.discard('af3_classicflags')
            patcher._save_disabled(disabled)
    except Exception as e:
        _log('migrate: %s' % e, xbmc.LOGWARNING)


def sync_skin_string(style=None):
    """Skin strings belong to the active skin: only while AF3 or Arctic Zephyr
    Rounded (3.5.69+, its own Lucent Player copy) is active.
    Returns True when the value changed."""
    if xbmc.getSkinDir() not in LP_SKINS:
        return False
    want = lp_style(style)
    if xbmc.getInfoLabel('Skin.String(abk.flagstyle)') == want:
        return False
    if want:
        xbmc.executebuiltin('Skin.SetString(abk.flagstyle,%s)' % want)
    else:
        xbmc.executebuiltin('Skin.Reset(abk.flagstyle)')
    _log('Skin.String(abk.flagstyle) -> %r' % want)
    return True


def reconcile(skin_dir=None):
    """Put the chosen style on Flags_Badge_Directory. Returns (ok, msg, wrote)."""
    skin_dir = skin_dir or _skin_dir()
    if not skin_dir:
        return True, '[flag style] AF3 not installed - skipping.', False
    path = os.path.join(skin_dir, '1080i', 'Includes_Colors.xml')
    if not os.path.isfile(path):
        return True, '[flag style] Includes_Colors.xml not found - skipping.', False
    _migrate()
    style = get_style()
    if style == 'vincent':           # an update of the badge add-on removes the built folder
        from resources.lib import flagstyle_remote
        flagstyle_remote.restore()
    gate_wrote = False
    try:
        gpath = os.path.join(skin_dir, '1080i', 'Includes_Expressions.xml')
        if os.path.isfile(gpath):
            with open(gpath, 'r', encoding='utf-8') as f:
                g = f.read()
            g2, gate_wrote = gate_text(g)
            if gate_wrote:
                with open(gpath, 'w', encoding='utf-8') as f:
                    f.write(g2)
    except Exception as e:
        _log('gate: %s' % e, xbmc.LOGWARNING)
    try:
        sync_skin_string(style)
    except Exception as e:
        _log('skin string: %s' % e, xbmc.LOGWARNING)
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
        new, status = apply_to_text(content, _shown(style))
        if status == 'novar':
            return True, '[flag style] Flags_Badge_Directory not in this AF3 - skipping.', gate_wrote
        wrote = new != content
        if wrote:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(new)
        wrote = wrote or gate_wrote
        if status == 'oldskin':
            return True, '[flag style] %s: this AF3 has no resource:// flags (pre-50.11.68) - classic kept.' % style, wrote
        return True, ('[flag style] Patched OK: %s.' if wrote else '[flag style] %s - nothing to change.') % style, wrote
    except Exception as e:
        return False, '[flag style] %s' % e, False


def _reload_af3():
    if xbmc.getSkinDir() != SKIN_ID:
        xbmc.executebuiltin('Container.Refresh')
        return
    try:
        from resources.lib import patcher
        if os.path.exists(patcher._SKIN_RELOAD_MARKER):
            os.remove(patcher._SKIN_RELOAD_MARKER)
    except Exception:
        pass
    xbmc.sleep(300)
    from resources.lib.settings_engine import safe_reload_skin   # 4.8.72: never under the page
    safe_reload_skin()


def _choose(current):
    """Index of the picked style, -1 = cancelled: a grid of preview cards
    (grid_ui, 4.9.1; the plain list if the window cannot be shown)."""
    from resources.lib import grid_ui
    keys = [k for k, _l, _d in STYLES]
    items = []
    for k, l, d in STYLES:
        img = os.path.join(_PREVIEWS, '%s.png' % k)
        if not os.path.isfile(img):
            img = os.path.join(_SAMPLES, '%s.png' % k)
        items.append({'label': T(l), 'desc': T(d), 'art': img, 'current': k == current})
    return grid_ui.pick(T(32230), items, keys.index(current) if current in keys else 0)


def _fetch_remote():
    """Badges-Nuvio: download the set from its author's repository once."""
    from resources.lib import flagstyle_remote
    if flagstyle_remote.restore():
        return True
    bar = xbmcgui.DialogProgress()
    bar.create(TITLE, T(32864))

    def step(done, total):
        bar.update(int(done * 95 / total), T(32864))
        return not bar.iscanceled()

    try:
        res = flagstyle_remote.install(step)
    finally:
        bar.close()
    if res == 'error':
        xbmcgui.Dialog().ok(TITLE, T(32865))
    return res == 'ok'


def run():
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        xbmcgui.Dialog().ok(TITLE, T(30440))          # AF3 is not installed
        return
    current = get_style()
    keys = [k for k, _l, _d in STYLES]
    pick = _choose(current)
    if pick < 0:
        return
    style = keys[pick]
    # every style needs the add-on now (Classic too: its Lucent Player copy)
    if not res_ready():
        xbmcgui.Dialog().notification(TITLE, T(32130), xbmcgui.NOTIFICATION_INFO, 6000)  # installing...
    if not ensure():
        xbmcgui.Dialog().ok(TITLE, T(32238))
        return
    # the OSD extras row and footer codec row are gated on the classic add-on (+ not Off)
    try:
        from resources.lib import af3_classicflags_toggle as cf
        if not cf.res_ready():          # required add-on; make sure it is there
            cf.ensure()
    except Exception as e:
        _log('classic flags switch-on failed: %s' % e, xbmc.LOGWARNING)
    if style == 'vincent' and not _fetch_remote():
        return
    set_style(style)
    before = xbmc.getInfoLabel('Skin.String(abk.flagstyle)')
    ok, msg, wrote = reconcile()
    try:
        sync_skin_string(style)          # 4.10.4: Arctic Zephyr Rounded too (live, no reload)
    except Exception as e:
        _log('skin string: %s' % e, xbmc.LOGWARNING)
    changed = wrote or (xbmc.getSkinDir() == SKIN_ID and before != lp_style(style))
    _log('%s -> %s' % (style, msg))
    if not ok or 'pre-50.11.68' in msg:
        xbmcgui.Dialog().ok(TITLE, T(32239))
        xbmc.executebuiltin('Container.Refresh')
        return
    xbmcgui.Dialog().notification(TITLE, T(32237) % mode_label(style), xbmcgui.NOTIFICATION_INFO, 3000)
    if changed:
        _reload_af3()
    else:
        xbmc.executebuiltin('Container.Refresh')


def start_boot_ensure(monitor, delay=110):
    """Once per boot: the add-on is a must (4.8.69) - put it back in the
    background when it is missing or disabled, whatever the style."""
    remote = False
    if get_style() == 'vincent':          # 5.2.55: built on the box, see flagstyle_remote
        from resources.lib import flagstyle_remote
        remote = not flagstyle_remote.ready()
    if res_ready() and not remote:
        return
    if not xbmc.getCondVisibility('System.HasAddon(%s)' % SKIN_ID):
        return

    def _run():
        if monitor.waitForAbort(delay):
            return
        try:
            from resources.lib import patcher
            lock = patcher._FIRST_RUN_LOCK_FILE
        except Exception:
            patcher, lock = None, ''
        for _ in range(60):
            if not ((lock and patcher.first_run_lock_active()) or xbmc.getCondVisibility('Player.HasMedia')):
                break
            if monitor.waitForAbort(30):
                return
        done = False
        if not res_ready():
            _log('boot: %s missing for style %s - installing' % (RES_ID, get_style()))
            done = ensure()
        if remote and res_ready() and get_style() == 'vincent':
            from resources.lib import flagstyle_remote
            if flagstyle_remote.install() == 'ok':
                done = reconcile()[2] or sync_skin_string() or done
        if done and patcher and xbmc.getSkinDir() == SKIN_ID:
            patcher._mark_skin_reload()
            patcher.reload_skin_if_pending()

    t = threading.Thread(target=_run, name='abk-flagstyle-ensure')
    t.daemon = True
    t.start()


def toggle_hub_codecs():
    """4.12.166: "Codec badges on Home" - the footer codec row of Home / the
    hubs (off by default; the player keeps its rows). The gate is written by
    reconcile(); a skin that did not have it yet is reloaded once."""
    if xbmc.getSkinDir() != SKIN_ID:
        xbmcgui.Dialog().ok(TITLE, T(30602))          # switch to AF3 first
        return
    xbmc.executebuiltin('Skin.ToggleSetting(abk.hubcodecs)', True)
    _ok, _msg, wrote = reconcile()
    if wrote:
        from resources.lib.settings_engine import safe_reload_skin
        safe_reload_skin()
