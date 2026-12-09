AF3: Moonrise Player (ABUKARIM TOOLS 4.12.136)

The Video OSD (title row, plot, pills, ratings, cast row, audio / subtitle
lists, controls), the seek bar / pause screen and "Sleep after this" are
ported from the Moonrise skin by jamal2362 -
https://github.com/CE-Repo/skin.moonrise (version 2.11.0, main 5fd10cd). Moonrise is
licensed GPL-2.0-or-later (LICENSE-Moonrise.txt); these derived files
(Includes_ABK_MoonrisePlayer.xml, Custom_1187_ABK_MR_SleepAfter.xml,
Custom_1188_ABK_MR_InfoBase.xml, media/) and the tools that make them (tools/moonrise_player/) are
distributed under GPL-3.0-or-later, as GPL-2.0-or-later allows - they are
NOT covered by AB Tools' own licence.

Differences from Moonrise: fonts are the active AF3 fontset's own files
(Arabic-safe) at Moonrise's sizes; ratings come from TMDb Helper's player
properties (no moonrise_home.py); no borrowed poster colour (moonrise_artcolour.py),
so the OSD uses Moonrise's Day / Night palette by the clock (or AB Tools'
own poster / AMOLED / Lucent colours, moonrise_colours.py). The bedtime
tick on the seek bar is worked out in the skin itself (Moonrise 2.11).
Skin settings and window properties are abk.mr.*; textures media/abk_mr/.

Regenerate from a Moonrise checkout:
    python3 tools/moonrise_player/port.py <skin.moonrise> <out>
then copy Includes_ABK_MoonrisePlayer.xml, Custom_1187_ABK_MR_SleepAfter.xml,
Custom_1188_ABK_MR_InfoBase.xml and media/ here (needs lxml, Pillow and liblzo2 for Textures.xbt).
