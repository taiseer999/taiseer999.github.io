# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-3.0-or-later
"""The weather that the add-on chosen in Kodi has left in Kodi's weather window, in the app's own words."""
import re
import time

import xbmc
import xbmcgui

from resources.lib import common as c, layout as L

WINDOW = 12600
# by the code every weather add-on for Kodi gives with a picture
CODES = {0: 'إعصار قمعي', 1: 'عاصفة مدارية', 2: 'إعصار', 3: 'عواصف رعدية شديدة', 4: 'عواصف رعدية', 5: 'مطر وثلج', 6: 'مطر متجمد', 7: 'ثلج ومطر متجمد', 8: 'رذاذ متجمد', 9: 'رذاذ',
         10: 'مطر متجمد', 11: 'زخات مطر', 12: 'مطر', 13: 'ثلج خفيف', 14: 'زخات ثلج خفيفة', 15: 'ثلج مع رياح', 16: 'ثلج', 17: 'بَرَد', 18: 'مطر ثلجي', 19: 'غبار', 20: 'ضباب',
         21: 'ضباب خفيف', 22: 'دخان', 23: 'رياح شديدة', 24: 'رياح', 25: 'بارد', 26: 'غائم', 27: 'غائم غالبًا', 28: 'غائم غالبًا', 29: 'غائم جزئيًا', 30: 'غائم جزئيًا', 31: 'صافٍ',
         32: 'مشمس', 33: 'صافٍ غالبًا', 34: 'صحو غالبًا', 35: 'مطر وبَرَد', 36: 'حار', 37: 'عواصف رعدية متفرقة', 38: 'عواصف رعدية متفرقة', 39: 'عواصف رعدية متفرقة',
         40: 'زخات متفرقة', 41: 'ثلج كثيف', 42: 'زخات ثلج متفرقة', 43: 'ثلج كثيف', 44: 'غائم جزئيًا', 45: 'زخات رعدية', 46: 'زخات ثلج', 47: 'زخات رعدية متفرقة'}
NIGHT = (27, 29, 31, 33)
LIGHT = (((3, 4, 37, 38, 39, 45, 47, 0, 1, 2), 'FFA98BFF'), ((5, 6, 7, 8, 13, 14, 15, 16, 17, 18, 25, 41, 42, 43, 46), 'FFBFD9F2'), ((9, 10, 11, 12, 35, 40), 'FF5FA3E6'),
         (NIGHT, 'FF7C8BE0'), ((32, 34, 36), 'FFF0B54F'), ((19, 21, 22), 'FFCDB48A'))
WEEK = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')


def light(code):
    """The colour of the page."""
    return next((col for codes, col in LIGHT if code in codes), 'FF8FA6BF')


def number(text):
    m = re.search(r'-?\d+(?:[.,]\d+)?', str(text or ''))
    return float(m.group(0).replace(',', '.')) if m else None


def amount(text):
    """'40' and '40 %' as '40%', '' for nothing."""
    n = number(text)
    return '' if n is None else '%d%%' % round(n)


def picture(code, other=''):
    if code is not None and c.has(L.WHITE_ICONS):
        return 'resource://%s/%d.png' % (L.WHITE_ICONS, code)
    return other if '/' in other else ''


def read():
    """None while there is none, else what the page shows. The plain values an add-on leaves are in Celsius; Kodi
    writes the temperature now in the user's unit as well, and that tells whether they are still to be changed."""
    if not xbmc.getCondVisibility('Weather.IsFetched'):
        return None
    w = xbmcgui.Window(WINDOW)
    p = lambda name: (w.getProperty(name) or '').strip()
    label, plain = number(xbmc.getInfoLabel('Weather.Temperature')), number(p('Current.Temperature'))
    if label is None and plain is None:
        return None
    change = 'F' in xbmc.getRegion('tempunit').upper() and label is not None and plain is not None and abs(label - plain) > 1

    def degrees(text, raw=True):
        n = number(text)
        return '' if n is None else '%d°' % round(n * 9 / 5 + 32 if change and raw else n)

    def code(name):
        n = number(p(name))
        return int(n) if n is not None and 0 <= n <= 47 else None

    def words(n, text):
        return CODES.get(n, text) if c.arabic() else text
    at = code('Current.FanartCode')
    now = {'place': p('Current.Location') or xbmc.getInfoLabel('Weather.Location'), 'temp': '%d°' % round(label if label is not None else plain),
           'words': words(at, xbmc.getInfoLabel('Weather.Conditions') or p('Current.Condition')), 'icon': picture(at, xbmc.getInfoLabel('Weather.ConditionsIcon')),
           'feels': degrees(p('Current.FeelsLike')), 'light': light(at)}
    wind, blow = p('Current.Wind'), number(p('Current.Wind'))
    unit = re.search(r'\d\s*(km/h|mph|m/s|m/min|kts?|ft/\w+|Beaufort|yard/s)', wind, re.I)
    if blow is not None:                        # '12' in km/h, or Kodi's 'From North at 12 km/h'
        speed = unit.group(1) if unit else xbmc.getRegion('speedunit')
        part = 1 if unit else {'mph': .6214, 'm/s': .2778, 'kts': .54}.get(speed)
        wind = '%d %s' % (round(blow * (part or 1)), speed if part and speed != 'km/h' else c.T('kmh'))
    chance = next((amount(p(n)) for n in ('Current.ChancePrecipitation', 'Today.ChancePrecipitation', 'Daily.1.ChancePrecipitation', 'Hourly.1.ChancePrecipitation') if p(n)), '')
    facts = [('w_humid', 'water_drop', amount(p('Current.Humidity'))), ('w_wind', 'air', wind), ('w_rain', 'rainy', chance),
             ('w_uv', 'sunny', p('Current.UVIndex')), ('w_rise', 'wb_twilight', p('Today.Sunrise') or p('Current.Sunrise')), ('w_set', 'wb_twilight', p('Today.Sunset') or p('Current.Sunset'))]
    hours = []
    for i in range(1, 25):
        when, temp = p('Hourly.%d.Time' % i), degrees(p('Hourly.%d.Temperature' % i), False)
        if when and temp:
            n = code('Hourly.%d.FanartCode' % i)
            hours.append({'name': when, 'icon': picture(n, p('Hourly.%d.OutlookIcon' % i)), 'temp': temp,
                          'rain': amount(p('Hourly.%d.ChancePrecipitation' % i) or (p('Hourly.%d.Precipitation' % i) if '%' in p('Hourly.%d.Precipitation' % i) else ''))})
    days = []
    for i in range(10):
        # the longer forecast where the add-on has one, else the seven days every add-on gives
        far = 'Daily.%d.' % (i + 1)
        if p('Daily.1.HighTemperature'):
            name, high, low = p(far + 'LongDay') or p(far + 'ShortDay'), degrees(p(far + 'HighTemperature'), False), degrees(p(far + 'LowTemperature'), False)
            n, text, other = code(far + 'FanartCode'), p(far + 'Outlook'), p(far + 'OutlookIcon')
        else:
            far = 'Day%d.' % i
            name, high, low = p(far + 'Title'), degrees(p(far + 'HighTemp')), degrees(p(far + 'LowTemp'))
            n, text, other = code(far + 'FanartCode'), p(far + 'Outlook'), p(far + 'OutlookIcon')
        if name and high:
            days.append({'name': day(name), 'high': high, 'low': low, 'icon': picture(n, other), 'words': words(n, text)})
    now['facts'] = [(k, icon, v) for k, icon, v in facts if v and v.upper() not in ('N/A', 'NA', '-')]
    return dict(now, hours=hours, days=days)


def day(name):
    """A day's name in Kodi's language; Kodi has changed those it knows already."""
    names = [xbmc.getLocalizedString(11 + n) for n in range(7)]
    short = name.strip().lower()[:3]
    n = names.index(name) if name in names else WEEK.index(short) if short in WEEK else -1
    return name if n < 0 else c.T('today') if n == time.localtime().tm_wday else names[n]
