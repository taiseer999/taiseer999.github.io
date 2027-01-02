# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""menu_model.py - ABUKARIM TOOLS (4.8.23)

What the AB Tools menu holds, shared by the two ways of showing it:

  * the settings window (settings_window.py, abk_settings.xml): categories
    on one side, the entries of the chosen one on the other, like a skin's
    own settings page - what a plain launch of the add-on opens;
  * the classic plugin listing (default.py main_menu / category_menu),
    kept for ?view=list, shortcuts and widgets.

Moved out of default.py so both read the same list, the same on/off state
and the same value text.
"""
import xbmc

# Grouped menu: each category is (cat_key, category_label_id, icon_key, [items])
# where each item is (mode, label_id).
CATEGORIES = [
    ('setup',  30014, 'cat_setup', [
        ('first_run',      30001),
        ('phone_setup',    30730),
        ('backup',         30002),
        ('skin_install',   30003),
        ('addon_portal',   30021),
        ('binary_install', 30004),
        ('bootstrap',      30590),
        ('hw_tuning',      30591),
        ('net_boost',      32802),          # 5.2.40: Network Boost
        ('webserver',      30592),
    ]),
    ('patch',  30015, 'cat_patch', [
        ('patcher',        30005),
        ('origin_fix',     30007),
        ('remote_refresh', 30594),
        ('players_update', 30023),
    ]),
    ('maint',  30016, 'cat_maint', [
        ('abukarimwizard', 30008),
        ('total_clean',    30012),
        ('old_thumbs',     30013),
        ('build_cleanup',  30780),
        ('rebuild_addons33', 30018),
        ('settings_v4',    30900),
        ('speedtest',      30019),
        ('cpu_benchmark',  30620),
        ('log_share',      30593),
        # 5.2.73: Repair Menus & Widgets dropped - it runs by itself at every start
    ]),
    # 4.12.112: Customizations grouped by the screen a change shows on
    # (player / home / look / content pages / sources); nothing loose. A
    # group opens in place on the settings page (settings_engine) or as a
    # folder in the classic list (default.py ?cat=<group>)
    ('toggle', 30017, 'cat_toggle', [
        # 4.12.114: Look, Home screen, Player, Sources; Content pages folded
        # into Home screen
        ('grp_look',       32467),
        ('grp_home',       32465),
        ('grp_player',     32463),
        ('grp_sources',    32471),
    ]),
    # 4.12.112: "Skin Profiles" -> "Skins": the skin-level tools (switch,
    # Lucent widgets from AF3, profiles) moved here out of Customizations
    ('profiles', 32473, 'cat_profiles', [
        ('skin_switch',     30009),
        ('lucent_from_af3', 32089),
        ('profile_export',  30596),
        ('profile_restore', 30597),
    ]),
]

# 4.9.3: groups inside a category - key: (label id, description id, entries)
# 4.12.112: regrouped by screen; menu labels without the "AF3:" prefix
# (32475-32487) - the dialogs keep their full titles
GROUPS = {
    # 4.12.165: the style first, then ONLY the options of that player (the
    # others hide - visible()), then the options every player shares
    'grp_player':  (32463, 32652, [('af3_lucentplayer', 32580),
                                   ('af3_defaultosd', 32643),                    # Arctic Fuse 3
                                   ('mr_colours', 32640), ('mr_ratings', 32641),  # Moonrise
                                   ('mr_logo', 32642),
                                   ('af3_discmenu', 32479),                      # Arctic Fuse 3 + Lucent
                                   ('af3_flagstyle', 32477), ('af3_osdpanel', 32482),
                                   ('af3_stats', 32868),                         # every player (5.2.75)
                                   ('seek_preview', 30024),                      # every player
                                   ('xray_setup', 32674)]),                      # 5.1.2: Kodi X-Ray
    # 4.12.113: the home-screen setups (widgets layout, my lists, streaming
    # services) moved here from Setup & Install, beside the tabs
    'grp_home':    (32465, 32466, [('cinema_home', 32981),                       # 5.4.0
                                   ('af3_shortcuts', 30630), ('af3_hubside', 32621),
                                   ('af3_mwhubs', 32873),                        # 5.2.81   # 4.12.168
                                   ('trakt_hubs', 30660), ('ready_libs', 32900),     # 5.2.95
                                   ('hide_shortcuts', 32918),                    # 5.2.96
                                   ('widget_keep', 32938),                       # 5.3.0
                                   ('streaming_rows', 32488), ('korean_toggle', 32487), ('arabic_hub', 32539),
                                   ('youtube_tab', 32475),
                                   ('dexhub_tab', 32476), ('dexhub_dexworld', 32414),
                                   # 4.12.114: from the old Content pages group
                                   ('af3_plotsize', 32478), ('af3_percent', 32481),
                                   ('af3_hubcodecs', 32654),                     # 4.12.166
                                   ('af3_trailers', 32483)]),
    # 5.2.73: New Look is the "Light" choice of Widgets Layout (5.2.71) and no longer an
    # entry of its own; "After an Arctic Fuse 3 update" is gone too - only the black-and-white
    # node icons were left for it to keep, and they now always come back by themselves
    'grp_look':    (32467, 32468, [('af3_lucent', 32484), ('font_scale', 32594),
                                   ('icons_toggle', 30020), ('af3_waves', 32486),
                                   ('ab_glass', 32216),
                                   ('skin_icons', 32732),               # 5.2.16
                                   ('yt_look', 32702)]),                # 5.2.4: YouTube TV look
    'grp_sources': (32471, 32472, [('search_autonext', 32489),          # 4.12.115
                                   ('search_folders', 32293), ('search_usenet', 32314),
                                   ('najd_subs', 32348), ('lucent_theme', 30800)]),
}


# 5.2.0: the AB Tools page on Arctic Fuse 3 (settings_window, view 'af3')
# lists every section in its left column - the four groups of
# Customizations are sections of their own, the Home screen group is split
# into its layout and its tabs - so a setting is one click away and shows
# its state on its own picture card; no group dialog in between. "Start"
# comes first: a card per section (AF3's own Settings landing page).
# (key, label id, icon key, description id, [(mode, label id)] or None)
HOME_TABS = ('arabic_hub', 'korean_toggle', 'youtube_tab', 'dexhub_tab', 'dexhub_dexworld')


def _cat(key):
    for k, _l, _i, items in CATEGORIES:
        if k == key:
            return list(items)
    return []


SECTIONS = [
    ('start',       32688, 'start',       32689, None),
    ('grp_look',    32467, 'grp_look',    32468, list(GROUPS['grp_look'][2])),
    ('sec_home',    32465, 'sec_home',    32692,
     [i for i in GROUPS['grp_home'][2] if i[0] not in HOME_TABS]),
    ('sec_tabs',    32690, 'sec_tabs',    32691,
     sorted([i for i in GROUPS['grp_home'][2] if i[0] in HOME_TABS],
            key=lambda i: HOME_TABS.index(i[0]))),
    ('grp_player',  32463, 'grp_player',  32652, list(GROUPS['grp_player'][2])),
    ('grp_sources', 32471, 'grp_sources', 32472, list(GROUPS['grp_sources'][2])),
    ('setup',       30014, 'cat_setup',   32140, _cat('setup')),
    ('patch',       30015, 'cat_patch',   32141, _cat('patch')),
    ('maint',       30016, 'cat_maint',   32142, _cat('maint')),
    ('profiles',    32473, 'cat_profiles', 32474, _cat('profiles')),
]


def section_items(key):
    for k, _l, _i, _d, items in SECTIONS:
        if k == key:
            return list(items or [])
    return None


def group_items(key):
    g = GROUPS.get(key)
    return list(g[2]) if g else []


# Icon of every entry, relative to the add-on folder.
ICON_FILES = {
    'skin_install':   'resources/icons/skin_installer.png',
    'skin_switch':    'resources/icons/skin_switcher.png',
    'backup':         'resources/icons/backup.png',
    'abukarimwizard': 'resources/icons/abukarimwizard.png',
    'patcher':        'resources/icons/patcher.png',
    'binary_install': 'resources/icons/binary_install.png',
    'first_run':      'resources/icons/first_run.png',
    'dplex_toggle':   'resources/icons/dplex_toggle.png',
    'korean_toggle':  'resources/icons/korean_toggle.png',
    'youtube_tab':    'resources/icons/youtube_tab.png',     # 5.2.0: own icons (gen_menu_icons.py)
    'arabic_hub':     'resources/icons/arabic_hub.png',
    'dexhub_tab':     'resources/icons/dexhub_tab.png',
    'dexhub_dexworld': 'resources/icons/dexhub_dexworld.png',
    'icons_toggle':   'resources/icons/icons_toggle.png',
    'af3_newlook':    'resources/icons/icons_toggle.png',
    'af3_lookkeep':   'resources/icons/af3_lookkeep.png',     # 5.0.5
    'ab_glass':       'resources/icons/ab_glass.png',
    'skin_icons':     'resources/icons/skin_icons.png',
    'lucent_theme':   'resources/icons/lucent_theme.png',
    'af3_trailers':   'resources/icons/af3_trailers.png',
    'af3_waves':      'resources/icons/af3_waves.png',
    'af3_lucent':     'resources/icons/af3_lucent.png',
    'af3_lucentplayer': 'resources/icons/af3_lucentplayer.png',
    'lucent_from_af3': 'resources/icons/lucent_from_af3.png',
    'yt_look':        'resources/icons/yt_look.png',          # 5.2.4
    'af3_plotsize':   'resources/icons/af3_plotsize.png',
    'af3_hubside':    'resources/icons/af3_hubside.png',      # 4.12.168
    'af3_mwhubs':     'resources/icons/af3_hubside.png',      # 5.2.81
    'af3_discmenu':   'resources/icons/af3_discmenu.png',
    'af3_defaultosd': 'resources/icons/af3_defaultosd.png',
    'mr_colours':     'resources/icons/mr_colours.png',
    'af3_hubcodecs':  'resources/icons/af3_hubcodecs.png',
    'mr_ratings':     'resources/icons/mr_ratings.png',
    'mr_logo':        'resources/icons/mr_logo.png',
    'af3_percent':    'resources/icons/af3_percent.png',
    'af3_osdpanel':   'resources/icons/af3_osdpanel.png',
    'af3_flagstyle':  'resources/icons/af3_flagstyle.png',
    'seek_preview':   'resources/icons/seek_preview.png',
    'af3_stats':      'resources/icons/af3_stats.png',      # 5.2.75
    'xray_setup':     'resources/icons/xray_setup.png',     # 5.1.2
    'search_folders': 'resources/icons/search_folders.png',
    'search_autonext': 'resources/icons/search_autonext.png',
    'search_usenet':  'resources/icons/search_usenet.png',
    'najd_subs':      'resources/icons/najd_subs.png',
    'font_scale':     'resources/icons/font_scale.png',
    'origin_fix':     'resources/icons/sources.png',
    'rebuild_addons33': 'resources/icons/rebuild_addons33.png',
    'settings_v4':    'resources/icons/clear_cache.png',
    'total_clean':    'resources/icons/total_clean.png',
    'old_thumbs':     'resources/icons/old_thumbs.png',
    'build_cleanup':  'resources/icons/build_cleanup.png',
    'speedtest':      'resources/icons/speedtest.png',
    'cpu_benchmark':  'resources/icons/cpu_benchmark.png',
    'addon_portal':   'resources/icons/addon_portal.png',
    'af3_shortcuts':  'resources/icons/af3_shortcuts.png',
    'trakt_hubs':     'resources/icons/trakt_hubs.png',
    'streaming_rows': 'resources/icons/streaming_rows.png',
    'ready_libs':     'resources/icons/ready_libs.png',      # 5.2.95
    'hide_shortcuts': 'resources/icons/hide_shortcuts.png',  # 5.2.96
    'cinema_home':    'resources/icons/cinema_home.png',     # 5.4.0
    'widget_keep':    'resources/icons/widget_keep.png',     # 5.3.0
    'phone_setup':    'resources/icons/phone_setup.png',
    'bootstrap':      'resources/icons/bootstrap.png',
    'hw_tuning':      'resources/icons/hw_tuning.png',
    'net_boost':      'resources/icons/speedtest.png',      # 5.2.40
    'webserver':      'resources/icons/webserver.png',
    'log_share':      'resources/icons/log_share.png',
    'remote_refresh': 'resources/icons/remote_refresh.png',
    'players_update': 'resources/icons/players_update.png',
    'menu_reconcile': 'resources/icons/menu_reconcile.png',
    'profile_export': 'resources/icons/profile_export.png',
    'profile_restore': 'resources/icons/profile_restore.png',
    'cat_profiles':   'resources/icons/cat_profiles.png',
    'cat_setup':      'resources/icons/install_setup.png',
    'cat_patch':      'resources/icons/cat_patch.png',
    'cat_maint':      'resources/icons/maintenance.png',
    'cat_toggle':     'resources/icons/cat_toggle.png',
    'support':        'resources/icons/support.png',
    'grp_player':     'resources/icons/af3_lucentplayer.png',
    'grp_home':       'resources/icons/grp_tabs.png',
    'grp_look':       'resources/icons/grp_fonts.png',
    'grp_sources':    'resources/icons/sources.png',
    # 5.2.0: sections of the Arctic Fuse 3 page
    'sec_home':       'resources/icons/sec_home.png',
    'sec_tabs':       'resources/icons/grp_tabs.png',
    'start':          'resources/icons/cat_toggle.png',
}

# Settings-window description of each entry / category (strings 32140-32199).
CATEGORY_DESC = {
    'setup': 32140, 'patch': 32141, 'maint': 32142, 'toggle': 32143,
    'profiles': 32474, 'support': 32145,
}
DESC = {
    'first_run': 32146, 'phone_setup': 32147, 'backup': 32148,
    'skin_install': 32149, 'addon_portal': 32150, 'af3_shortcuts': 32151,
    'trakt_hubs': 32152, 'streaming_rows': 32153, 'binary_install': 32154,
    'bootstrap': 32155, 'hw_tuning': 32156, 'webserver': 32157,
    'patcher': 32158, 'origin_fix': 32159, 'remote_refresh': 32160,
    'players_update': 32161, 'abukarimwizard': 32162, 'total_clean': 32163,
    'old_thumbs': 32164, 'build_cleanup': 32165, 'rebuild_addons33': 32166,
    'settings_v4': 32167, 'speedtest': 32168, 'cpu_benchmark': 32169,
    'log_share': 32170, 'menu_reconcile': 32171, 'skin_switch': 32172,
    'dplex_toggle': 32173, 'korean_toggle': 32174, 'youtube_tab': 32404, 'arabic_hub': 32540, 'dexhub_tab': 32413, 'dexhub_dexworld': 32415, 'icons_toggle': 32175,
    'lucent_theme': 32176, 'af3_trailers': 32177, 'af3_waves': 32178,
    'af3_lucent': 32179, 'af3_lucentplayer': 32180, 'lucent_from_af3': 32181,
    'af3_plotsize': 32183, 'af3_discmenu': 32184,
    'seek_preview': 32186, 'font_scale': 32187, 'search_folders': 32294,
    'search_usenet': 32315, 'search_autonext': 32493, 'najd_subs': 32349,
    'profile_export': 32188, 'profile_restore': 32189,
    'ab_glass': 32217, 'skin_icons': 32733, 'af3_flagstyle': 32240, 'af3_defaultosd': 32310, 'af3_percent': 32372, 'af3_osdpanel': 32442,
    'grp_player': 32652, 'grp_home': 32466, 'grp_look': 32468,
    'grp_sources': 32472, 'af3_newlook': 32495,
    'mr_colours': 32644, 'mr_ratings': 32645, 'mr_logo': 32646,
    'af3_hubcodecs': 32655,
    'af3_hubside': 32620,
    'af3_mwhubs': 32874,                    # 5.2.81
    'af3_lookkeep': 32665,                  # 5.0.5
    'af3_stats': 32869,                     # 5.2.75
    'xray_setup': 32675,                    # 5.1.2
    'ready_libs': 32915,                    # 5.2.95
    'hide_shortcuts': 32919,                # 5.2.96
    'cinema_home': 32982,                   # 5.4.0
    'widget_keep': 32939,                   # 5.3.0
    'yt_look': 32729,                       # 5.2.4
    'net_boost': 32840,                     # 5.2.40
}

# 4.12.165: which players an entry of the Player page acts on - a line put
# before its description (desc_text)
SCOPE = {
    'af3_defaultosd': 32647, 'af3_discmenu': 32648,
    'mr_colours': 32649, 'mr_ratings': 32649, 'mr_logo': 32649,
    'af3_flagstyle': 32651, 'af3_osdpanel': 32648, 'seek_preview': 32650,
    'xray_setup': 32650, 'af3_stats': 32650,
}

# entries shown only with these player styles (af3_playerstyle.current())
_FOR_STYLE = {
    'af3_defaultosd': ('af3',),
    'af3_discmenu': ('af3', 'lucent'),
    'af3_flagstyle': ('af3', 'lucent'), 'af3_osdpanel': ('af3', 'lucent'),   # 4.12.166
    'mr_colours': ('moonrise',), 'mr_ratings': ('moonrise',), 'mr_logo': ('moonrise',),
}


def desc_text(mode, T):
    """Description of an entry, with its player scope first (4.12.165)."""
    d = T(DESC[mode]) if mode in DESC else ''
    if mode in SCOPE:
        d = '[B]%s[/B]  %s' % (T(SCOPE[mode]), d) if d else T(SCOPE[mode])
    return d


def icon_rel(key):
    """Icon of an entry relative to the add-on folder; the glass copy while
    AB Tools' glass look is on (4.8.57)."""
    rel = ICON_FILES.get(key, '')
    try:
        from resources.lib import glass_look
        return glass_look.icon(rel)
    except Exception:
        return rel


def visible(mode):
    """False for an entry this box should not list."""
    if mode in _FOR_STYLE:                  # 4.12.165: options of the chosen player only
        try:
            from resources.lib import af3_playerstyle
            return af3_playerstyle.current() in _FOR_STYLE[mode]
        except Exception:
            return mode in ('af3_defaultosd', 'af3_discmenu', 'af3_flagstyle', 'af3_osdpanel')
    if mode == 'settings_v4':
        # 4.12.145: Kodi 21 only (was: only where Kodi rejected newer addon_data
        # settings.xml files (see settings_downgrade.py)
        try:
            from resources.lib import settings_downgrade
            return bool(settings_downgrade.applicable())
        except Exception:
            return False
    return True


def switch_state(mode):
    """True/False for entries that are an on/off switch, None otherwise."""
    try:
        if mode == 'cinema_home':                   # 5.4.0
            from resources.lib import cinema_home
            return cinema_home.is_on()
        if mode in ('arabic_hub', 'dplex_toggle', 'korean_toggle', 'dexhub_dexworld'):
            from resources.lib import cinema_home
            if cinema_home.is_on():                 # the menus in use are not the ones these are about
                return None
        if mode == 'ab_glass':
            from resources.lib import glass_look
            return glass_look.is_on()
        if mode == 'skin_icons':
            from resources.lib import glass_look
            return glass_look.skin_icons_on()
        if mode == 'af3_waves':
            from resources.lib import af3_waves_toggle
            return bool(af3_waves_toggle.waves_on())
        if mode == 'af3_discmenu':
            from resources.lib import af3_discmenu_toggle
            return af3_discmenu_toggle.disc_menu_on()
        if mode == 'af3_defaultosd':
            from resources.lib import af3_defaultosd_toggle
            return af3_defaultosd_toggle.default_osd_on()
        if mode == 'seek_preview':
            from resources.lib.seek_preview import engine as _sp
            # 4.12.134: shown off on Android - it cannot run there
            return (bool(_sp.load_config()['enabled'])
                    and not xbmc.getCondVisibility('System.Platform.Android'))
        if mode == 'af3_lucentplayer':              # 4.12.136: Player Style - a value, not a switch
            return None
        if mode == 'af3_mwhubs':                    # 5.2.81
            from resources.lib import af3_mwhubs
            return af3_mwhubs.is_on()
        if mode == 'af3_hubcodecs':                 # 4.12.166
            return bool(xbmc.getCondVisibility('Skin.HasSetting(abk.hubcodecs)'))
        if mode in ('mr_ratings', 'mr_logo'):       # 4.12.165
            from resources.lib import af3_playerstyle as _ps
            return bool(xbmc.getCondVisibility('Skin.HasSetting(%s)' %
                                               (_ps.RATINGS if mode == 'mr_ratings' else _ps.LOGO)))
        if mode == 'af3_trailers':
            from resources.lib.af3_trailers import config as _tcfg
            return bool(_tcfg.load()['enabled'])
        if mode == 'search_autonext':
            from resources.lib import search_autonext
            return search_autonext.is_on()
        if mode == 'dexhub_dexworld':
            from resources.lib import dexhub_dexworld_tab
            return dexhub_dexworld_tab.is_on()
        if mode == 'arabic_hub':                  # 4.12.135
            from resources.lib import arabic_hub
            return arabic_hub.is_on()
        if mode in ('youtube_tab', 'dexhub_tab'):
            from resources.lib import addon_tabs
            return addon_tabs.is_on(mode[:-4])
        if mode in ('dplex_toggle', 'korean_toggle'):
            from resources.lib import tab_toggle
            st = tab_toggle._current_state('1104' if mode == 'dplex_toggle' else '1103')
            return None if st is None else bool(st)
    except Exception:
        return None
    return None


def group_summary(key):
    """'3 / 5' = switches on / entries of a group (4.9.3)."""
    items = [m for m, _l in group_items(key) if visible(m)]
    sw = [switch_state(m) for m in items]
    sw = [x for x in sw if x is not None]
    return '%d / %d' % (sum(1 for x in sw if x), len(sw)) if sw else '%d' % len(items)


def mode_label2(mode):
    """Value text for multi-state entries (3.4.6: Font Size shows its mode)."""
    if mode in GROUPS:
        return group_summary(mode)
    try:
        if mode == 'lucent_theme':
            from resources.lib import lucent_toggle
            return lucent_toggle.summary()
        if mode == 'af3_hubside':                   # 4.12.168
            from resources.lib import af3_hubside
            return af3_hubside.mode_label()
        if mode == 'af3_stats':                     # 5.2.75
            from resources.lib import af3_statsstyle
            return af3_statsstyle.mode_label()
        if mode == 'xray_setup':                    # 5.1.2
            from resources.lib import xray_setup
            return xray_setup.mode_label()
        if mode == 'net_boost':                     # 5.2.40
            from resources.lib import net_boost
            return net_boost.mode_label()
        if mode == 'yt_look':                       # 5.2.4
            from resources.lib import youtube_tv_look
            return youtube_tv_look.mode_label()
        if mode == 'widget_keep':                   # 5.3.0
            from resources.lib import widget_keep
            return widget_keep.mode_label()
        if mode == 'af3_lookkeep':                  # 5.0.5
            from resources.lib import af3_look_keep
            return af3_look_keep.mode_label()
        if mode == 'af3_plotsize':
            from resources.lib import af3_plotsize
            return af3_plotsize.mode_label()
        if mode == 'af3_percent':
            from resources.lib import af3_percent_toggle
            return af3_percent_toggle.mode_label()
        if mode == 'af3_osdpanel':
            from resources.lib import af3_osdpanel
            return af3_osdpanel.mode_label()
        if mode == 'af3_lucentplayer':              # 4.12.136
            from resources.lib import af3_playerstyle
            return af3_playerstyle.mode_label()
        if mode == 'mr_colours':                    # 4.12.165
            from resources.lib import af3_playerstyle
            return af3_playerstyle.colours_label()
        if mode == 'af3_flagstyle':
            from resources.lib import af3_flagstyle
            return af3_flagstyle.mode_label()
        if mode == 'font_scale':
            from resources.lib import font_scale, font_face
            from resources.lib.i18n import T
            return '%s  |  %s' % (font_face.get_choice() or T(32599),
                                  font_scale.mode_label())
        if mode == 'af3_lucent':
            from resources.lib import af3_lucent_toggle
            return af3_lucent_toggle.mode_label()
        if mode == 'search_folders':
            from resources.lib import local_folders
            return local_folders.summary()
        if mode == 'search_usenet':
            from resources.lib import usenet_stream
            return usenet_stream.summary()
        if mode == 'najd_subs':
            from resources.lib import najd_subs
            return najd_subs.summary()
    except Exception as e:
        xbmc.log('[AbukarimTools Menu] value of %s: %s' % (mode, e), xbmc.LOGDEBUG)
    return None
