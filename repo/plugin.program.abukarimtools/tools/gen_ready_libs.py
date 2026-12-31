# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""5.2.95 / 5.2.96 / 5.2.98: Ready Libraries - the data of resources/lib/ready_libs.py.

    python3 tools/gen_ready_libs.py /path/to/fa-solid-900.ttf   nodes + cards
    python3 tools/gen_ready_libs.py /path/to/fa-solid-900.ttf new   nodes + the cards that are missing
    python3 tools/gen_ready_libs.py                             nodes only

Writes resources/ready_libs/index.json (every library: names, group, kind,
path, what it doubles in the build), <library>_<movie|tv>.json (TMDb Helper
custom nodes of the tile rows) and cards/<name>.jpg for the libraries and for
the tiles that have no picture in resource.images.abk.landscape. The cards are our own: a gradient,
the name and a Font Awesome glyph (CC BY 4.0) - no logos, no artwork of others.
"""
import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'resources', 'ready_libs')
CARDS = os.path.join(OUT, 'cards')
RES = 'special://home/addons/resource.images.abk.landscape/resources/%s.png'
OWN = 'special://home/addons/plugin.program.abukarimtools/resources/ready_libs/cards/%s.jpg'
MOVIE, TV = 'movie', 'tv'

# ('=name' = our own card, else a picture of resource.images.abk.landscape)
# name, picture, movie filter, series filter (None = not in that hub)
SERVICES = [                             # provider ids of the US region
    ('Netflix', 'netflix1', '8|1796|175', '8|1796|175', 50),
    ('Disney+', 'disney', '337', '337', 50),
    ('Prime Video', 'prime', '9|613|2100', '9|613|2100', 50),
    ('Apple TV+', 'Aptv', '350|2243', '350|2243', 25),
    ('HBO Max', 'hbo', '1899|1825', '1899|1825', 50),
    ('Hulu', 'hulu', '15', '15', 50),
    ('Paramount+', 'paramount', '2303|2616|582|633', '2303|2616|582|633|1853', 50),
    ('Peacock', 'pea', '386|387', '386|387', 25),
    ('Crunchyroll', '=crunchyroll', '283|1968', '283|1968', 25),
    ('Discovery+', '=discovery', '520|584', '520|584', 0),
    ('CuriosityStream', '=curiosity', '190|603|2060', '190|603|2060', 0),
    ('JioHotstar', '=hotstar', '2336', '2336', 25),
    ('Starz', 'starz', '43|1794|1855|634', '43|1794|1855|634', 25),
    ('Shudder', '=shudder', '99|204|2049', '99|204|2049', 10),
]
GENRES = [                               # name, picture, movie genre, votes, series genre, votes
    ('حركة', 'Action', '28', 50, None, 0),
    ('مغامرات', 'Adventure', '12', 50, None, 0),
    ('حركة ومغامرات', 'Action', None, 0, '10759', 25),
    ('رسوم متحركة', 'Animation', '16', 50, '16', 25),
    ('أنمي', 'Anime', 'anime', 10, 'anime', 10),
    ('كوميديا', 'Comedy', '35', 50, '35', 25),
    ('جريمة', 'Crime', '80', 50, '80', 25),
    ('وثائقي', 'Documentary', '99', 25, '99', 10),
    ('دراما', 'Drama', '18', 50, '18', 25),
    ('عائلي', 'Family', '10751', 50, None, 0),
    ('أطفال', 'Family', None, 0, '10762', 10),
    ('فانتازيا', 'Fantasy', '14', 50, None, 0),
    ('خيال علمي', 'Science Fiction', '878', 50, None, 0),
    ('خيال علمي وفانتازيا', 'Science Fiction', None, 0, '10765', 25),
    ('تاريخ', 'History', '36', 25, None, 0),
    ('حرب', 'War', '10752', 25, None, 0),
    ('حرب وسياسة', 'War', None, 0, '10768', 10),
    ('رعب', 'Horror', '27', 50, None, 0),
    ('موسيقى', '=music', '10402', 25, None, 0),
    ('غموض', 'Mystery', '9648', 50, '9648', 25),
    ('رومانسية', 'Romance', '10749', 50, None, 0),
    ('إثارة', 'Thriller', '53', 50, None, 0),
    ('برامج حوارية', '=talk', None, 0, '10767', 10),
    ('أخبار', '=news', None, 0, '10763', 10),
    ('تلفزيون الواقع', '=reality', None, 0, '10764', 10),
    ('دراما يومية', '=soap', None, 0, '10766', 10),
    ('أفلام تلفزيونية', '=tvmovie', '10770', 0, None, 0),
    ('غرب أمريكي', 'Western', '37', 25, '37', 10),
]
STUDIOS = [
    ('Marvel', 'Mar', '420|13252|7505', 10, '420|38679|13252|7505', 5),
    ('DC', 'Dc', '184898|9993|429', 10, '184898|9993|429', 5),
    ('Pixar', '=pixar', '3', 10, '3', 5),
    ('DreamWorks', '=dreamworks', '521', 10, '42141', 5),
    ('Studio Ghibli', '=ghibli', '10342', 10, '10342', 1),
    ('Lucasfilm', '=lucasfilm', '1|108270', 1, '1|108270', 1),
    ('A24', '=a24', '41077', 10, '41077', 5),
    ('Warner Bros.', '=warner', '174', 50, '174', 5),
    ('Universal', '=universal', '33', 50, '33', 5),
    ('Paramount', '=paramount', '4', 50, '4', 5),
    ('Columbia', '=columbia', '5', 50, '5', 5),
    ('20th Century', '=fox', '25|127928', 50, '25|127928', 5),
    ('Walt Disney', '=waltdisney', '2', 50, '2', 5),
    ('Illumination', '=illumination', '6704', 10, None, 0),
    ('Blumhouse', '=blumhouse', '3172', 10, '3172', 5),
    ('Legendary', '=legendary', '923', 10, '923', 5),
    ('Lionsgate', '=lionsgate', '1632', 20, '1632', 5),
    ('New Line', '=newline', '12', 20, None, 0),
    ('MGM', '=mgm', '21', 50, None, 0),
    ('Cartoon Network', '=cartoon', '176067|7899|274991', 10, '176067|7899|67225', 5),
    ('Nickelodeon', '=nickelodeon', '2348|4859|5371', 5, '4859|5371|287101', 5),
]
_LATIN = 'AR|MX|CO|CL|PE|UY|PY|EC|VE|BO|CR|DO|GT|HN|NI|PA|SV|CU|PR'
WORLD = [
    ('كوري', '=korean', 'with_original_language', 'ko'),
    ('تركي', '=turkish', 'with_original_language', 'tr'),
    ('هندي', '=indian', 'with_origin_country', 'IN'),
    ('ياباني', '=japanese', 'with_original_language', 'ja'),
    ('صيني', '=chinese', 'with_original_language', 'zh|cn'),
    ('فرنسي', '=french', 'with_original_language', 'fr'),
    ('إسباني', '=spanish', 'with_origin_country', 'ES'),
    ('ألماني', '=german', 'with_original_language', 'de'),
    ('إيطالي', '=italian', 'with_original_language', 'it'),
    ('إسكندنافي', '=nordic', 'with_origin_country', 'SE|NO|DK|FI|IS'),
    ('روسي', '=russian', 'with_original_language', 'ru'),
    ('برازيلي', '=brazilian', 'with_origin_country', 'BR'),
    ('أمريكا اللاتينية', '=latin', 'with_origin_country', _LATIN),
]

# our cards of 5.2.95 (names kept): text, glyph, gradient (light, dark)
CARD = {
    'crunchyroll': ('Crunchyroll', 'dragon', 'E0702A', '8A3A0C'),
    'discovery': ('Discovery+', 'compass', '2F6FD6', '14306B'),
    'curiosity': ('Curiosity\nStream', 'flask', 'D9A227', '7A5608'),
    'hotstar': ('JioHotstar', 'star', '3B4FC4', '161F5C'),
    'shudder': ('Shudder', 'ghost', 'A52A2A', '3D0A0A'),
    'pixar': ('Pixar', 'lightbulb', '3E8ED0', '174A78'),
    'dreamworks': ('DreamWorks', 'moon', '4B62B8', '1B2553'),
    'ghibli': ('Studio\nGhibli', 'leaf', '3FA37A', '13543B'),
    'lucasfilm': ('Lucasfilm', 'rocket', '4A5568', '171C26'),
    'cartoon': ('Cartoon\nNetwork', 'shapes', '7A4BD0', '35187A'),
    'nickelodeon': ('Nickelodeon', 'face-laugh-beam', 'E8822A', '9A4508'),
    'music': ('موسيقى', 'music', 'C2408F', '5E1244'),
    'talk': ('برامج\nحوارية', 'microphone', '1E9A9A', '0B4B50'),
    'news': ('أخبار', 'newspaper', '3A72C0', '163463'),
    'reality': ('تلفزيون\nالواقع', 'video', 'C0504A', '661B18'),
    'soap': ('دراما\nيومية', 'masks-theater', '9A4FC9', '451A66'),
    'tvmovie': ('أفلام\nتلفزيونية', 'tv', '6B4BC8', '2E1B70'),
    'korean': ('كوري', 'earth-asia', 'D1466B', '6B1531'),
    'turkish': ('تركي', 'earth-europe', 'C73A3A', '5F1010'),
    'indian': ('هندي', 'earth-asia', 'DE8A2C', '824505'),
    'japanese': ('ياباني', 'earth-asia', 'C94F7C', '5E1A3A'),
    'chinese': ('صيني', 'earth-asia', 'C9452F', '641708'),
    'french': ('فرنسي', 'earth-europe', '3C67C4', '152E68'),
    'spanish': ('إسباني', 'earth-europe', 'D9A227', '7A4F05'),
    'german': ('ألماني', 'earth-europe', '5A6474', '1E242E'),
    'italian': ('إيطالي', 'earth-europe', '3A9D62', '114F2B'),
    'nordic': ('إسكندنافي', 'snowflake', '3A93BF', '124560'),
    'russian': ('روسي', 'earth-europe', '5B6FC0', '212C62'),
    'brazilian': ('برازيلي', 'earth-americas', '2FA05A', '0D5128'),
    'latin': ('أمريكا\nاللاتينية', 'earth-americas', '1E9A8E', '0A4C46'),
    'a24': ('A24', 'film', '4A5568', '171C26'),
    'warner': ('Warner\nBros.', 'shield-halved', '2F6FD6', '14306B'),
    'universal': ('Universal', 'globe', '1E7FA8', '0A3550'),
    'paramount': ('Paramount', 'mountain', '3C67C4', '152E68'),
    'columbia': ('Columbia', 'landmark', 'D9A227', '7A4F05'),
    'fox': ('20th\nCentury', 'star', 'C9862F', '643408'),
    'waltdisney': ('Walt Disney', 'wand-magic-sparkles', '5B6FC0', '212C62'),
    'illumination': ('Illumination', 'lightbulb', 'D9A227', '7A5608'),
    'blumhouse': ('Blumhouse', 'ghost', '8E2A2A', '300A0A'),
    'legendary': ('Legendary', 'dragon', '6B4BC8', '2E1B70'),
    'lionsgate': ('Lionsgate', 'paw', 'C9652F', '641F08'),
    'newline': ('New Line', 'film', '1E9A8E', '0A4C46'),
    'mgm': ('MGM', 'crown', 'B8902A', '5C4206'),
}
PALETTE = [('C73A3A', '5F1010'), ('3C67C4', '152E68'), ('2FA05A', '0D5128'), ('9A4FC9', '451A66'), ('DE8A2C', '824505'),
           ('1E9A9A', '0B4B50'), ('C2408F', '5E1244'), ('5A6474', '1E242E'), ('D9A227', '7A4F05'), ('6B4BC8', '2E1B70'),
           ('C9652F', '641F08'), ('3A93BF', '124560')]
_AUTO = {}                               # card name -> (text, glyph, light, dark)


def _wrap(text):
    if len(text) <= 13 or ' ' not in text:
        return text
    words, best = text.split(' '), None
    for i in range(1, len(words)):
        two = (' '.join(words[:i]), ' '.join(words[i:]))
        if best is None or max(map(len, two)) < max(map(len, best)):
            best = two
    return '\n'.join(best)


def auto_card(name, text, glyph, colour):
    _AUTO[name] = (_wrap(text), glyph) + PALETTE[colour % len(PALETTE)]
    return '=' + name


def _pic(p):
    return OWN % p[1:] if p.startswith('=') else RES % p


HELPER = 'plugin://plugin.video.themoviedb.helper/?'


def url(**kw):
    return HELPER + urllib.parse.urlencode([(k.replace('__', '.'), v) for k, v in kw.items() if v not in (None, '')])


def _path(kind, flt, votes, extra=(), released=True):
    q = [('info', 'discover'), ('tmdb_type', kind)] + list(flt)
    if not any(k == 'sort_by' for k, _v in flt):
        q.append(('sort_by', 'popularity.desc'))
    if votes:
        q.append(('vote_count.gte', str(votes)))
    if released:
        # out at home / on TV already; planned and in-production titles left out
        q.append(('with_release_type', '4|5|6') if kind == MOVIE else ('with_status', '0|3|4|5'))
    q += list(extra) + [('with_id', 'True')]
    return HELPER + urllib.parse.urlencode(q)


def _date(kind):
    return 'primary_release_date' if kind == MOVIE else 'first_air_date'


def _today(kind):
    return (_date(kind) + '.lte', 't-0')                 # TMDb Helper: t-0 = today


def mdb(lid, name):
    return url(info='mdblist_userlist', list_id=str(lid), list_name=name, plugin_category=name, tmdb_type='both')


def trakt(user, slug, name):
    return url(info='trakt_userlist', list_name=name, list_slug=slug, plugin_category=name, tmdb_type='both', user_slug=user)


# ------------------------------------------------------------------ data
G = [                                    # name, picture, TMDb movie genre, series genre
    ('حركة', 'Action', '28', None), ('مغامرات', 'Adventure', '12', None), ('حركة ومغامرات', 'Action', None, '10759'),
    ('كوميديا', 'Comedy', '35', '35'), ('دراما', 'Drama', '18', '18'), ('جريمة', 'Crime', '80', '80'),
    ('غموض', 'Mystery', '9648', '9648'), ('إثارة', 'Thriller', '53', None), ('رعب', 'Horror', '27', None),
    ('خيال علمي', 'Science Fiction', '878', None), ('فانتازيا', 'Fantasy', '14', None),
    ('خيال علمي وفانتازيا', 'Science Fiction', None, '10765'), ('رومانسية', 'Romance', '10749', None),
    ('عائلي', 'Family', '10751', '10751'), ('رسوم متحركة', 'Animation', '16', '16'),
    ('تاريخ', 'History', '36', None), ('حرب', 'War', '10752', None), ('حرب وسياسة', 'War', None, '10768'),
    ('وثائقي', 'Documentary', '99', '99'), ('غرب أمريكي', 'Western', '37', '37')]
MIX = [                                  # two genres at once
    ('رومانسية كوميدية', 'Romance', '10749,35', None), ('حركة كوميدية', 'Action', '28,35', '10759,35'),
    ('رعب كوميدي', 'Horror', '27,35', None), ('جريمة كوميدية', 'Crime', '80,35', '80,35'),
    ('خيال علمي وحركة', 'Science Fiction', '878,28', '10765,10759'), ('خيال علمي ورعب', 'Science Fiction', '878,27', None),
    ('غموض وجريمة', 'Mystery', '9648,80', '9648,80'), ('إثارة وغموض', 'Thriller', '53,9648', None),
    ('فانتازيا ومغامرات', 'Fantasy', '14,12', None), ('دراما تاريخية', 'History', '18,36', None),
    ('دراما رومانسية', 'Drama', '18,10749', None), ('دراما وجريمة', 'Crime', None, '18,80'),
    ('دراما كوميدية', 'Comedy', '18,35', '18,35'), ('حرب وتاريخ', 'War', '10752,36', None),
    ('غموض وخيال علمي', 'Mystery', '9648,878', '9648,10765'), ('مغامرات عائلية', 'Family', '12,10751', None)]
DOC = [('جريمة', 'Crime', '99,80', '99,80'), ('تاريخ', 'History', '99,36', None), ('حرب', 'War', '99,10752', '99,10768'),
       ('موسيقى', '=music', '99,10402', None), ('غموض', 'Mystery', '99,9648', '99,9648'), ('عائلي', 'Family', '99,10751', '99,10751'),
       ('كوميديا', 'Comedy', '99,35', '99,35'), ('دراما', 'Drama', '99,18', '99,18')]
THEMES = [                               # name, keywords, movie genres, series genres
    ('السفر عبر الزمن', 'hourglass-half', '4379|10854|186760', '878', '10765'),
    ('الانتقام', 'bolt', '9748|232766|155244', '28|53', '18|80'),
    ('الجواسيس', 'user-secret', '470|5265|4289|4654|3637', '28|53', '10759|80'),
    ('السحر', 'hat-wizard', '2343|177912|5147|40931|10821', '14', '10765'),
    ('البحث عن الكنز', 'gem', '6956|208278|11088|215470|41586', '12|28', '10759'),
    ('كوميديا رومانسية', 'heart', '371534|9799|169993|165301', '35|10749', '35'),
    ('النضوج والشباب', 'seedling', '10683|2796|704|10049', '18', '18'),
    ('الأبطال الخارقون', 'mask', '9715|155030|33637|158456', '28|878', '10759|10765'),
    ('الفضاء', 'shuttle-space', '9882|3801|252937|14626|161176', '878|12', '10765|10759'),
    ('فنون القتال', 'hand-fist', '779|780|3436|156159|156162|14731', '28', '10759'),
    ('مصاصو الدماء', 'droplet', '3133|9259|342966|4978|185629', '27|14', '10765|18'),
    ('السخرية', 'face-laugh', '8201|169086|11514|252201|362329', '35', '35')]
ARAB = [('مصر', 'EG'), ('السعودية', 'SA'), ('سوريا', 'SY'), ('لبنان', 'LB'), ('الكويت', 'KW'), ('الإمارات', 'AE'),
        ('الأردن', 'JO'), ('العراق', 'IQ'), ('فلسطين', 'PS'), ('المغرب', 'MA'), ('تونس', 'TN'), ('الجزائر', 'DZ')]
# first and last day of Ramadan (Umm al-Qura; +-1 day elsewhere)
RAMADAN = [(2026, '02-18', '03-19'), (2025, '03-01', '03-29'), (2024, '03-11', '04-09'), (2023, '03-23', '04-20'), (2022, '04-02', '05-01'),
           (2021, '04-13', '05-12'), (2020, '04-24', '05-23'), (2019, '05-06', '06-03'), (2018, '05-17', '06-14'), (2017, '05-27', '06-24'),
           (2016, '06-06', '07-05'), (2015, '06-18', '07-16'), (2014, '06-28', '07-27'), (2013, '07-09', '08-07'), (2012, '07-20', '08-18')]
# looked up by name in TMDb (no id known here), so the names are TMDb's
STARS = [('عادل إمام', 'Adel Emam'), ('أحمد زكي', 'Ahmed Zaki'), ('عمر الشريف', 'Omar Sharif'), ('فاتن حمامة', 'Faten Hamama'),
         ('سعاد حسني', 'Soad Hosny'), ('نور الشريف', 'Nour El-Sherif'), ('محمود عبد العزيز', 'Mahmoud Abdel Aziz'),
         ('يحيى الفخراني', 'Yehia El-Fakharany'), ('يسرا', 'Yousra'), ('كريم عبد العزيز', 'Karim Abdel Aziz'), ('أحمد عز', 'Ahmed Ezz'),
         ('أحمد حلمي', 'Ahmed Helmy'), ('أحمد السقا', 'Ahmed El Sakka'), ('محمد هنيدي', 'Mohamed Henedy'), ('محمد رمضان', 'Mohamed Ramadan'),
         ('منى زكي', 'Mona Zaki'), ('هند صبري', 'Hend Sabry'), ('أمير كرارة', 'Amir Karara'), ('دريد لحام', 'Duraid Lahham'),
         ('تيم حسن', 'Taim Hasan')]
ARAB_NET = [('MBC 1', '963'), ('شاهد', '3626'), ('MBC مصر', '1054'), ('MBC دراما', '1887|2554|8075'), ('MBC 4', '2556'),
            ('MBC العراق', '4893'), ('WATCH IT', '4786'), ('ON', '1928|8076'), ('DMC', '3070|1939'), ('CBC', '2548|1952'),
            ('النهار', '1710|1948'), ('الحياة', '1929|8072'), ('المصرية الأولى', '7834'), ('OSN', '1675|2555'),
            ('روتانا', '967|8073|6746'), ('تلفزيون دبي', '545'), ('أبوظبي', '988'), ('تلفزيون الكويت', '1041'),
            ('شاشا', '7324'), ('LBCI', '468'), ('MTV لبنان', '1173'), ('الشرقية', '4899'), ('وياك', '5369'), ('TOD', '7262'),
            ('الجزيرة الوثائقية', '8111'), ('الجزيرة 360', '7962|8091'), ('التلفزة التونسية', '2165'), ('الأولى المغربية', '5305|3215')]
NETS = [('NBC', '6'), ('CBS', '16'), ('ABC', '2'), ('FOX', '19'), ('The CW', '71'), ('Showtime', '67'), ('AMC', '174'),
        ('STARZ', '318'), ('TNT', '41'), ('USA Network', '30'), ('Syfy', '77'), ('TBS', '68'), ('Comedy Central', '47'),
        ('MTV', '33'), ('BBC One', '4'), ('BBC Two', '332'), ('ITV', '9'), ('Channel 4', '26')]
NETS_KIDS = [('Cartoon Network', '56'), ('Nickelodeon', '13'), ('Disney Channel', '54'), ('Adult Swim', '80')]
NETS_DOC = [('National Geographic', '43'), ('PBS', '14'), ('A&E', '129'), ('TLC', '84'), ('HGTV', '210'), ('Bravo', '74')]
DIRECTORS = [('كريستوفر نولان', 159441), ('كوينتن تارانتينو', 159453), ('مارتن سكورسيزي', 159467), ('ستيفن سبيلبرغ', 159455),
             ('ديفيد فينشر', 159463), ('ستانلي كوبريك', 159469), ('ألفرد هيتشكوك', 159462), ('ريدلي سكوت', 159454),
             ('جيمس كاميرون', 159456), ('دوني فيلنوف', 159458), ('بيتر جاكسون', 159468), ('فرانسيس كوبولا', 159465),
             ('ويس أندرسون', 159471), ('غييرمو ديل تورو', 159466), ('ديفيد لينش', 159451), ('بول توماس أندرسون', 159464),
             ('سبايك لي', 159452), ('جون كاربنتر', 159457), ('براين دي بالما', 159449), ('غريتا غيرويغ', 159472)]
ACTORS = [('ليوناردو دي كابريو', 6193), ('توم كروز', 500), ('براد بيت', 287), ('دينزل واشنطن', 5292), ('مورغان فريمان', 192),
          ('كريستيان بيل', 3894), ('مات ديمون', 1892), ('روبرت داوني جونيور', 3223), ('جوني ديب', 85), ('جيسون ستاثام', 976),
          ('دوين جونسون', 18918), ('رايان رينولدز', 10859), ('كلينت إيستوود', 190), ('هاريسون فورد', 3),
          ('أرنولد شوارزنيغر', 1100), ('سيلفستر ستالون', 16483), ('جاكي شان', 18897), ('صامويل جاكسون', 2231),
          ('نيكولاس كيج', 2963), ('جورج كلوني', 1461), ('ماثيو ماكونهي', 10297), ('جيك جيلنهال', 131), ('دانيال كريغ', 8784),
          ('جيم كاري', 206), ('آدم ساندلر', 19292), ('روبن ويليامز', 2157), ('توم هولاند', 1136406), ('تيموثي شالاميه', 1190668)]
ACTRESSES = [('مارغو روبي', 234352), ('جينيفر لورانس', 72129), ('إيما ستون', 54693), ('أنجلينا جولي', 11701), ('ساندرا بولوك', 18277),
             ('ميريل ستريب', 5064), ('نيكول كيدمان', 2227), ('جوليا روبرتس', 1204), ('آن هاثاواي', 1813), ('ريس ويذرسبون', 368),
             ('جينيفر أنيستون', 4491), ('زندايا', 505710), ('فلورنس بيو', 1373737), ('سيدني سويني', 115440),
             ('جينا أورتيغا', 974169), ('ميلي بوبي براون', 1356210)]
SERIES = {                               # film series: TMDb collection ids
    'series_action': [('جيمس بوند', 645), ('مهمة مستحيلة', 87359), ('السرعة والغضب', 9485), ('جون ويك', 404609), ('بورن', 31562),
                      ('داي هارد', 1570), ('رامبو', 5039), ('المعادل', 523855), ('كينغزمان', 391860), ('المرتزقة', 126125),
                      ('السلاح الفتاك', 945), ('الناقل', 9518), ('باد بويز', 14890), ('ساعة الذروة', 90863), ('توب غان', 531330),
                      ('روكي', 1575), ('كريد', 553717), ('إكس إكس إكس', 52785)],
    'series_scifi': [('حرب النجوم', 10), ('ماتريكس', 2344), ('ديون', 726871), ('المدمر', 528), ('الفضائي', 8091), ('المفترس', 399),
                     ('الحديقة الجوراسية', 328), ('العودة إلى المستقبل', 264), ('بليد رانر', 422837), ('ماد ماكس', 8945),
                     ('المتحولون', 8650), ('رجال بالأسود', 86055), ('ستار تريك', 115575), ('ألعاب الجوع', 131635),
                     ('عداء المتاهة', 295130), ('غودزيلا', 535313), ('حافة المحيط الهادئ', 363369), ('ترون', 63043), ('روبوكوب', 5547)],
    'series_fantasy': [('سيد الخواتم', 119), ('الهوبيت', 121938), ('هاري بوتر', 1241), ('الوحوش المذهلة', 435259),
                       ('قراصنة الكاريبي', 295), ('إنديانا جونز', 84), ('نارنيا', 420), ('جومانجي', 495527), ('المومياء', 1733),
                       ('توايلايت', 33514), ('العالم السفلي', 2326), ('بيرسي جاكسون', 179919), ('الكنز القومي', 52984),
                       ('ليلة في المتحف', 85943), ('صائدو الأشباح', 2980)],
    'series_horror': [('الشعوذة', 313086), ('المنشار', 656), ('الصرخة', 2602), ('هالوين', 91361), ('إنسيديوس', 228446), ('إت', 477962),
                      ('مكان هادئ', 521226), ('وجهة نهائية', 8864), ('الشر المميت', 1960), ('كابوس شارع إلم', 8581),
                      ('الجمعة 13', 9735), ('نشاط خارق', 41437), ('الحلقة', 14563), ('طارد الأرواح', 12263), ('التطهير', 256322),
                      ('الشر المقيم', 17255), ('تشاكي', 10455)],
    'series_family': [('حكاية لعبة', 10194), ('شريك', 2150), ('أنا الحقير', 86066), ('العصر الجليدي', 8354), ('كونغ فو باندا', 77816),
                      ('مدغشقر', 14740), ('سيارات', 87118), ('كيف تروض تنينك', 89137), ('نيمو', 137697), ('شركة المرعبين', 137696),
                      ('الخارقون', 468222), ('فندق ترانسلفانيا', 185103), ('وحدي في المنزل', 9888), ('بادينغتون', 488924),
                      ('سينغ', 544670), ('زعيم الصغار', 519457), ('رالف المدمر', 404825), ('ألفين والسناجب', 167613)],
    'series_comedy': [('ذا هانغ أوفر', 86119), ('الفطيرة الأمريكية', 2806), ('أوستن باورز', 1006), ('فيلم مخيف', 4246),
                      ('قابل الأهل', 51509), ('إيس فينتورا', 3167), ('21 جمب ستريت', 212562), ('زولاندر', 352789), ('أنكرمان', 93791),
                      ('شرطي بيفرلي هيلز', 85861), ('درجة الكمال', 306031), ('بريدجيت جونز', 8936)],
    'series_crime': [('العراب', 230), ('أوشن', 304), ('أخرج السكاكين', 722971), ('شرلوك هولمز', 102322), ('روبرت لانغدون', 115776),
                     ('الآن تراني', 382685), ('إينولا هولمز', 829314), ('سيكاريو', 496796), ('هانيبال ليكتر', 9743),
                     ('ديرتي هاري', 10456)],
    'series_hero': [('فارس الظلام', 263), ('سبايدرمان', 556), ('سبايدرفيرس', 573436), ('حراس المجرة', 284433), ('إكس مِن', 748),
                    ('رجل الفولاذ', 209131), ('بليد', 735)],
    'series_anime': [('قاتل الشياطين', 925155), ('دراغون بول', 386410), ('ون بيس', 23456), ('ناروتو', 23616), ('المحقق كونان', 39199),
                     ('أكاديمية الأبطال', 1189668), ('إيفانجيليون', 210303), ('بوكيمون', 34055)]}

GROUPS = [('arabic', 'Arabic', 'المحتوى العربي'), ('charts', 'New and popular', 'الجديد والرائج'), ('best', 'Awards and best rated', 'الجوائز والأعلى تقييمًا'),
          ('genres', 'Genres and themes', 'الأنواع والمواضيع'), ('genres2', 'Genres by decade and country', 'الأنواع حسب العقد والدولة'),
          ('nets', 'Platforms, networks, studios', 'المنصات والشبكات والاستوديوهات'), ('nets2', 'Each platform and network by genre', 'كل منصة وشبكة حسب النوع'),
          ('world', 'World', 'العالمي'), ('world2', 'Countries by year and decade', 'الدول حسب السنة والعقد'), ('series', 'Film series', 'سلاسل الأفلام'),
          ('people', 'Actors and directors', 'النجوم والمخرجون'), ('kids', 'Kids, anime, documentaries', 'الأطفال والأنمي والوثائقيات'),
          ('time', 'Years, length, age rating', 'السنوات والمدة والتصنيف العمري')]
B = (MOVIE, TV)
SECTION = {'arabic': 'moon', 'charts': 'fire', 'best': 'trophy', 'genres': 'masks-theater', 'genres2': 'hourglass-half', 'nets': 'tv',
           'nets2': 'tower-broadcast', 'world': 'globe', 'world2': 'calendar-days', 'series': 'film', 'people': 'star', 'kids': 'child-reaching',
           'time': 'clock'}
# key, group, English, Arabic, glyph, {hub: path}, doubles in the build (tokens, ready_libs.tokens)
def singles():
    t = lambda i, k: url(info=i, tmdb_type=k)
    m = lambda key, grp, en, ar, gl, kind, lid, same=(): (key, grp, en, ar, gl, {kind: mdb(lid, ar)}, ['mdb:%s' % lid] + list(same))
    return [
        ('now', 'charts', 'Now showing', 'يُعرض الآن', 'ticket', {MOVIE: t('now_playing', MOVIE), TV: t('on_the_air', TV)}, ['info:now_playing', 'info:on_the_air']),
        ('upcoming', 'charts', 'Upcoming movies', 'أفلام قادمة', 'calendar-days', {MOVIE: t('upcoming', MOVIE)}, ['info:upcoming']),
        ('today', 'charts', 'Airing today', 'يُعرض اليوم', 'calendar-check', {TV: t('airing_today', TV)}, ['info:airing_today']),
        ('most_voted', 'charts', 'Most voted', 'الأكثر تصويتًا', 'thumbs-up', {k: t('most_voted', k) for k in B}, ['info:most_voted']),
        ('revenue', 'charts', 'Highest grossing', 'الأعلى إيرادًا', 'sack-dollar', {MOVIE: t('revenue_movies', MOVIE)}, ['info:revenue_movies']),
        m('digital', 'charts', 'Latest streaming movies', 'أحدث الأفلام على المنصات', 'tv', MOVIE, 86934),
        m('week', 'charts', 'Top watched movies of the week', 'الأكثر مشاهدة هذا الأسبوع', 'fire', MOVIE, 14, ['info:trending_week:movie']),
        m('week10', 'charts', 'Top 10 movies of the week', 'أفضل 10 أفلام هذا الأسبوع', 'medal', MOVIE, 2236),
        m('moviemeter', 'charts', 'IMDb Moviemeter', 'الأكثر بحثًا على IMDb', 'chart-line', MOVIE, 69),
        m('bluray', 'charts', 'Latest Blu-ray releases', 'أحدث إصدارات بلوراي', 'compact-disc', MOVIE, 2202),
        ('latest_4k', 'charts', 'Latest 4K Releases', 'أحدث إصدارات 4K', 'tv', {MOVIE: trakt('giladg', 'latest-4k-releases', 'أحدث إصدارات 4K')}, ['trakt:latest-4k-releases']),
        m('latest_tv', 'charts', 'Latest TV shows', 'أحدث المسلسلات', 'tv', TV, 2194, ['trakt:latest-tv-shows']),
        m('trakt_tv', 'charts', 'Trending on Trakt', 'الرائج على Trakt', 'chart-line', TV, 88434, ['info:trakt_trending:tv']),
        ('imdb_movies', 'best', 'IMDb Top 250 Movies', 'أفضل 250 فيلمًا على IMDb', 'star', {MOVIE: trakt('justin', 'imdb-top-rated-movies', 'أفضل 250 فيلمًا على IMDb')}, ['trakt:imdb-top-rated-movies', 'mdb:101881']),
        ('imdb_tv', 'best', 'IMDb Top 250 TV Shows', 'أفضل 250 مسلسلًا على IMDb', 'star', {TV: trakt('justin', 'imdb-top-rated-tv-shows', 'أفضل 250 مسلسلًا على IMDb')}, ['trakt:imdb-top-rated-tv-shows', 'mdb:101882']),
        m('rt100', 'best', '100% on Rotten Tomatoes', 'بنسبة 100% على Rotten Tomatoes', 'certificate', MOVIE, 3885),
        m('oscar_nom', 'best', 'Academy Award nominees', 'مرشّحو الأوسكار', 'trophy', MOVIE, 33184),
        m('globes', 'best', 'Golden Globe winners', 'الفائزون بالغولدن غلوب', 'trophy', MOVIE, 159385),
        m('bafta', 'best', 'BAFTA winners', 'الفائزون بجائزة بافتا', 'trophy', MOVIE, 160235),
        m('cannes', 'best', 'Cannes winners', 'الفائزون في مهرجان كان', 'trophy', MOVIE, 160006),
        m('venice', 'best', 'Venice winners', 'الفائزون في مهرجان البندقية', 'trophy', MOVIE, 146622),
        m('emmy_comedy', 'best', 'Emmy: best comedy series', 'إيمي: أفضل مسلسل كوميدي', 'trophy', TV, 202234),
        m('emmy_drama', 'best', 'Emmy: best drama series', 'إيمي: أفضل مسلسل درامي', 'trophy', TV, 202235),
        m('top_action', 'best', 'Top rated action', 'أفضل أفلام الحركة', 'bolt', MOVIE, 2407),
        m('top_horror', 'best', 'Top rated horror', 'أفضل أفلام الرعب', 'ghost', MOVIE, 2410),
        m('top_scifi', 'best', 'Top rated fantasy and sci-fi', 'أفضل الفانتازيا والخيال العلمي', 'rocket', MOVIE, 2412),
        m('top_crime', 'best', 'Top rated crime', 'أفضل أفلام الجريمة', 'fingerprint', MOVIE, 2411),
        m('top_mystery', 'best', 'Top rated mystery', 'أفضل أفلام الغموض', 'compass', MOVIE, 2416),
        m('top_comedy', 'best', 'Top rated comedy', 'أفضل أفلام الكوميديا', 'face-laugh', MOVIE, 2195),
        m('twists', 'genres', 'Crazy plot twists', 'نهايات غير متوقعة', 'brain', MOVIE, 3923),
        m('nostalgia', 'genres', '80s and 90s nostalgia', 'ذكريات الثمانينيات والتسعينيات', 'music', MOVIE, 3922),
        m('whodunit', 'genres', 'Whodunit', 'من القاتل؟', 'fingerprint', MOVIE, 83280),
        m('zombies', 'genres', 'Zombies', 'الزومبي', 'skull', MOVIE, 52950),
        m('ww2', 'genres', 'World War II', 'الحرب العالمية الثانية', 'plane', MOVIE, 132036),
        m('classic_horror', 'genres', 'Classic horror', 'كلاسيكيات الرعب', 'ghost', MOVIE, 53741),
        m('classic_western', 'genres', 'Classic westerns', 'كلاسيكيات الغرب الأمريكي', 'sun', MOVIE, 54498),
        m('shorts', 'genres', 'Short films', 'أفلام قصيرة', 'clock', MOVIE, 4595),
        m('standup', 'genres', 'Stand-up comedy', 'عروض ستاند أب', 'microphone', MOVIE, 16571),
        m('games', 'genres', 'Based on video games', 'مقتبسة من ألعاب الفيديو', 'gamepad', MOVIE, 153099),
        ('books', 'genres', 'Based on books', 'مقتبسة من الكتب', 'book-open', {MOVIE: mdb(28688, 'أفلام مقتبسة من الكتب'), TV: mdb(28692, 'مسلسلات مقتبسة من الكتب')}, ['mdb:28688', 'mdb:28692']),
        ('comics', 'genres', 'Based on comics', 'مقتبسة من القصص المصورة', 'mask', {MOVIE: mdb(28685, 'أفلام القصص المصورة'), TV: mdb(182657, 'مسلسلات القصص المصورة')}, ['mdb:28685', 'mdb:182657']),
        m('murder_tv', 'genres', 'Murder mystery series', 'مسلسلات ألغاز الجرائم', 'fingerprint', TV, 95828),
        ('mcu', 'series', 'Marvel Cinematic Universe', 'عالم مارفل السينمائي', 'mask', {MOVIE: trakt('donxy', 'marvel-cinematic-universe', 'عالم مارفل السينمائي')}, ['trakt:marvel-cinematic-universe']),
        m('starwars_tv', 'series', 'Star Wars series', 'مسلسلات حرب النجوم', 'jedi', TV, 162861),
        m('kids_movies', 'kids', "Children's animated movies", 'أفلام كرتون للأطفال', 'child-reaching', MOVIE, 2409),
        m('family_top', 'kids', 'Top rated family movies', 'أفضل الأفلام العائلية', 'users', MOVIE, 2415),
        m('cn_classic', 'kids', 'Cartoon Network classics', 'كلاسيكيات Cartoon Network', 'shapes', TV, 68839),
        ('anime_dub', 'kids', 'Dubbed anime', 'أنمي مدبلج', 'volume-high', {MOVIE: mdb(167253, 'أفلام أنمي مدبلجة'), TV: mdb(167254, 'مسلسلات أنمي مدبلجة')}, ['mdb:167253', 'mdb:167254']),
        m('nature', 'kids', 'Nature documentaries', 'وثائقيات الطبيعة', 'mountain', TV, 113465),
        m('history_doc', 'kids', 'History documentaries', 'وثائقيات التاريخ', 'landmark', TV, 79824),
        m('true_crime', 'kids', 'True crime', 'وثائقيات الجريمة الحقيقية', 'gavel', TV, 24712),
        m('doc_top', 'kids', 'Top rated documentaries', 'أفضل الأفلام الوثائقية', 'video', MOVIE, 2406),
        m('natgeo', 'kids', 'National Geographic films', 'أفلام ناشيونال جيوغرافيك', 'earth-asia', MOVIE, 47025),
    ]


# key, group, English, Arabic, glyph, doubles in the build
TILE_LIBS = [
    ('genres', 'genres', 'Genres', 'الأنواع', 'masks-theater', ['genre:28', 'genre:10759']),
    ('genres_top', 'best', 'Top rated by genre', 'الأعلى تقييمًا حسب النوع', 'star', []),
    ('genres_new', 'charts', 'Newest by genre', 'الأحدث حسب النوع', 'calendar-days', []),
    ('gems', 'best', 'Hidden gems', 'جواهر مخفية', 'gem', []),
    ('mix', 'genres', 'Genre mixes', 'مزيج الأنواع', 'shapes', []),
    ('themes', 'genres', 'Themes', 'حسب الموضوع', 'compass', []),
    ('services', 'nets', 'Streaming platforms', 'منصات البث', 'tv', ['prov:8']),
    ('services_new', 'nets', 'New on the platforms', 'جديد المنصات', 'bolt', []),
    ('networks', 'nets', 'US and UK networks', 'شبكات أمريكية وبريطانية', 'tower-broadcast', []),
    ('networks_doc', 'nets', 'Documentary networks', 'شبكات وثائقية وواقعية', 'video', []),
    ('studios', 'nets', 'Studios', 'الاستوديوهات', 'building', []),
    ('ramadan', 'arabic', 'Ramadan series', 'مسلسلات رمضان', 'moon', []),
    ('arabic', 'arabic', 'Arabic by genre', 'العربي حسب النوع', 'masks-theater', []),
    ('arab_years', 'arabic', 'Arabic by year', 'العربي حسب السنة', 'calendar-days', []),
    ('arab_countries', 'arabic', 'By Arab country', 'حسب الدولة العربية', 'location-dot', []),
    ('arab_networks', 'arabic', 'Arab networks', 'القنوات والمنصات العربية', 'tower-broadcast', []),
    ('egypt', 'arabic', 'Egyptian by genre', 'المصري حسب النوع', 'landmark', []),
    ('egypt_classics', 'arabic', 'Egyptian classics', 'كلاسيكيات السينما المصرية', 'film', []),
    ('gulf', 'arabic', 'Gulf by genre', 'الخليجي حسب النوع', 'gem', []),
    ('levant', 'arabic', 'Syrian and Levantine by genre', 'السوري والشامي حسب النوع', 'tree', []),
    ('maghreb', 'arabic', 'North African by genre', 'المغاربي حسب النوع', 'sun', []),
    ('arab_stars', 'arabic', 'Arab stars', 'نجوم العرب', 'star', []),
    ('turkish', 'world', 'Turkish by genre', 'التركي حسب النوع', 'earth-europe', []),
    ('indian', 'world', 'Indian by genre', 'الهندي حسب النوع', 'earth-asia', []),
    ('spanish', 'world', 'Spanish by genre', 'الإسباني حسب النوع', 'earth-europe', []),
    ('world', 'world', 'Around the world', 'حول العالم', 'globe', []),
    ('series_action', 'series', 'Action series', 'سلاسل الحركة', 'bolt', []),
    ('series_scifi', 'series', 'Sci-fi series', 'سلاسل الخيال العلمي', 'rocket', []),
    ('series_fantasy', 'series', 'Fantasy and adventure series', 'سلاسل الفانتازيا والمغامرات', 'dragon', []),
    ('series_hero', 'series', 'Superhero series', 'سلاسل الأبطال الخارقين', 'mask', []),
    ('series_horror', 'series', 'Horror series', 'سلاسل الرعب', 'ghost', []),
    ('series_family', 'series', 'Family and animation series', 'سلاسل العائلة والرسوم', 'child-reaching', []),
    ('series_comedy', 'series', 'Comedy series', 'سلاسل الكوميديا', 'face-laugh', []),
    ('series_crime', 'series', 'Crime and mystery series', 'سلاسل الجريمة والغموض', 'fingerprint', []),
    ('series_anime', 'series', 'Anime films', 'سلاسل أفلام الأنمي', 'robot', []),
    ('directors', 'people', 'Great directors', 'كبار المخرجين', 'video', []),
    ('actors', 'people', 'Actors', 'الممثلون', 'user', []),
    ('actresses', 'people', 'Actresses', 'الممثلات', 'star', []),
    ('anime', 'kids', 'Anime by genre', 'الأنمي حسب النوع', 'robot', []),
    ('networks_kids', 'kids', "Children's networks", 'قنوات الأطفال', 'child-reaching', []),
    ('docs', 'kids', 'Documentaries by topic', 'الوثائقيات حسب الموضوع', 'video', []),
    ('years', 'time', 'By year', 'حسب السنة', 'calendar-days', []),
    ('decades', 'time', 'By decade', 'حسب العقد', 'hourglass-half', []),
    ('runtime', 'time', 'By length', 'حسب المدة', 'clock', []),
    ('ages', 'time', 'By age rating', 'حسب التصنيف العمري', 'users', []),
    ('mini', 'time', 'Miniseries', 'مسلسلات قصيرة', 'layer-group', []),
    ('ended', 'time', 'Completed series', 'مسلسلات مكتملة', 'circle-check', []),
    ('running', 'time', 'Series still running', 'مسلسلات مستمرة', 'play', []),
]


def _genre_rows(kind, table, make):
    return [(n, p, make(g)) for n, p, m, t in table for g in ((m if kind == MOVIE else t),) if g]


def tiles(lib, kind, glyph):
    """[(name, picture, path)] of a tile library in one hub ([] = not there)."""
    mv = kind == MOVIE
    d = _date(kind)
    cards = lambda items, make, gl=glyph: [
        (n, auto_card('%s_%02d' % (lib, i), n, gl, i), make(v)) for i, (n, v) in enumerate(items)]
    if lib in ('genres', 'services', 'studios', 'world'):
        return None                                                      # nodes() of 5.2.95
    if lib == 'genres_top':
        return _genre_rows(kind, G, lambda g: _path(kind, [('with_genres', g), ('sort_by', 'vote_average.desc')], 1000 if mv else 250))
    if lib == 'genres_new':
        return _genre_rows(kind, G, lambda g: _path(kind, [('with_genres', g), ('sort_by', d + '.desc')], 20 if mv else 10, (_today(kind),)))
    if lib == 'gems':
        return _genre_rows(kind, G, lambda g: _path(kind, [('with_genres', g)], 100 if mv else 50,
                                                    (('vote_count.lte', '900' if mv else '350'), ('vote_average.gte', '7.2' if mv else '7.8'))))
    if lib == 'mix':
        return _genre_rows(kind, MIX, lambda g: _path(kind, [('with_genres', g)], 50 if mv else 20))
    if lib == 'docs':
        return _genre_rows(kind, DOC, lambda g: _path(kind, [('with_genres', g)], 10 if mv else 3))
    if lib == 'themes':
        return [(n, auto_card('themes_%02d' % i, n, gl, i),
                 _path(kind, [('with_keywords', kw), ('with_genres', a if mv else b)], 25 if mv else 10, (('vote_average.gte', '6'),)))
                for i, (n, gl, kw, a, b) in enumerate(THEMES)]
    if lib == 'services_new':
        return [(n, p, _path(kind, [('watch_region', 'IN' if n == 'JioHotstar' else 'US'), ('with_watch_providers', m if mv else t),
                                    ('sort_by', d + '.desc')], 5, (_today(kind),))) for n, p, m, t, _v in SERVICES]
    if lib == 'ramadan' and not mv:
        # a few days either side: some series start on the eve or are dated early
        import datetime
        day = lambda y, md, n: (datetime.date(int(y), int(md[:2]), int(md[3:])) + datetime.timedelta(days=n)).isoformat()
        return cards([('رمضان %d' % y, (y, a, b)) for y, a, b in RAMADAN],
                     lambda v: _path(kind, [('with_original_language', 'ar'), (d + '.gte', day(v[0], v[1], -3)),
                                            (d + '.lte', day(v[0], v[2], 0))], 0, released=False))
    if lib == 'arab_years':
        return cards([(str(y), str(y)) for y in range(2026, 2006, -1)],
                     lambda y: _path(kind, [('with_original_language', 'ar'), (d + '.gte', y + '-01-01'), (d + '.lte', y + '-12-31')], 0, released=False))
    if lib == 'egypt_classics' and mv:
        return cards([('الثلاثينيات', 1930), ('الأربعينيات', 1940), ('الخمسينيات', 1950), ('الستينيات', 1960), ('السبعينيات', 1970),
                      ('الثمانينيات', 1980), ('التسعينيات', 1990)],
                     lambda y: _path(kind, [('with_origin_country', 'EG'), (d + '.gte', '%d-01-01' % y), (d + '.lte', '%d-12-31' % (y + 9))], 0, released=False))
    if lib == 'arab_stars':
        # no with_id: TMDb Helper looks the name up
        return cards(STARS, lambda n: HELPER + urllib.parse.urlencode([('info', 'discover'), ('tmdb_type', MOVIE), ('with_cast', n),
                                                                       ('sort_by', 'popularity.desc')])) if mv else []
    if lib in ('arabic', 'egypt', 'gulf', 'levant', 'maghreb', 'turkish', 'indian', 'spanish'):
        flt = {'arabic': ('with_original_language', 'ar'), 'egypt': ('with_origin_country', 'EG'),
               'gulf': ('with_origin_country', 'SA|KW|AE|QA|BH|OM'), 'levant': ('with_origin_country', 'SY|LB|JO|PS'),
               'maghreb': ('with_origin_country', 'MA|TN|DZ|LY'), 'turkish': ('with_original_language', 'tr'),
               'indian': ('with_origin_country', 'IN'), 'spanish': ('with_original_language', 'es')}[lib]
        low = {'turkish': 2, 'indian': 5, 'spanish': 10}.get(lib, 0)
        rows = [('الأكثر شعبية', auto_card(lib + '_pop', 'الأكثر شعبية', 'fire', 4), _path(kind, [flt], low, (_today(kind),), False)),
                ('الأحدث', auto_card(lib + '_new', 'الأحدث', 'calendar-days', 1), _path(kind, [flt, ('sort_by', d + '.desc')], low, (_today(kind),), False))]
        skip = ('37', '10768') if lib in ('indian', 'arabic', 'egypt') else ('10752', '37', '36', '10768')
        return rows + [r for r in _genre_rows(kind, [g for g in G if g[2 if mv else 3] not in skip],
                                              lambda g: _path(kind, [flt, ('with_genres', g)], low, (_today(kind),), False))]
    if lib == 'arab_countries':
        return cards(ARAB, lambda c: _path(kind, [('with_origin_country', c), ('sort_by', d + '.desc')], 0, (_today(kind),), False))
    if lib in ('arab_networks', 'networks', 'networks_kids', 'networks_doc') and not mv:
        table = {'arab_networks': ARAB_NET, 'networks': NETS, 'networks_kids': NETS_KIDS, 'networks_doc': NETS_DOC}[lib]
        low = {'arab_networks': 0, 'networks': 30, 'networks_kids': 20, 'networks_doc': 5}[lib]
        return cards(table, lambda n: _path(kind, [('with_networks', n)], low, released=False))
    if lib in SERIES and mv:
        return cards(SERIES[lib], lambda c: url(info='collection', tmdb_type='collection', tmdb_id=str(c)))
    if lib == 'directors' and mv:
        return [(n, auto_card('directors_%02d' % i, n, glyph, i), mdb(v, n)) for i, (n, v) in enumerate(DIRECTORS)]
    if lib in ('actors', 'actresses') and mv:
        return cards(ACTORS if lib == 'actors' else ACTRESSES, lambda p: _path(kind, [('with_cast', str(p))], 100, (), False))
    if lib == 'anime':
        base = lambda g=None, **k: [('with_genres', '16' + (',%s' % g if g else '')), ('with_original_language', 'ja')]
        v = 10
        rows = [('الأكثر شعبية', auto_card('anime_pop', 'الأكثر شعبية', 'fire', 4), _path(kind, base(), v)),
                ('الأحدث', auto_card('anime_new', 'الأحدث', 'calendar-days', 1), _path(kind, base() + [('sort_by', d + '.desc')], v, (_today(kind),))),
                ('الأعلى تقييمًا', auto_card('anime_top', 'الأعلى تقييمًا', 'star', 8), _path(kind, base() + [('sort_by', 'vote_average.desc')], 200))]
        return rows + _genre_rows(kind, [g for g in G if g[2 if mv else 3] not in ('16', '99', '37', '10768', '10752', '36')],
                                  lambda g: _path(kind, base(g), v))
    if lib == 'years':
        return cards([(str(y), str(y)) for y in range(2026, 2006, -1)],
                     lambda y: _path(kind, [(d + '.gte', y + '-01-01'), (d + '.lte', y + '-12-31')], 100 if mv else 30))
    if lib == 'decades':
        return cards([('%d' % y, y) for y in range(2020, 1940, -10)],
                     lambda y: _path(kind, [(d + '.gte', '%d-01-01' % y), (d + '.lte', '%d-12-31' % (y + 9))],
                                     max(5, 50 - (2020 - y)) if mv else max(3, 25 - (2020 - y) // 3)))
    if lib == 'runtime' and mv:
        rng = [('أقل من 90 دقيقة', (None, 89)), ('90 إلى 120 دقيقة', (90, 120)), ('ساعتان إلى ساعتين ونصف', (121, 150)),
               ('ساعتان ونصف إلى ثلاث', (151, 180)), ('أكثر من ثلاث ساعات', (181, None))]
        return cards(rng, lambda r: _path(kind, ([('with_runtime.gte', str(r[0]))] if r[0] else []) +
                                          ([('with_runtime.lte', str(r[1]))] if r[1] else []), 25, (('vote_average.gte', '6.5'),)))
    if lib == 'ages' and mv:
        return cards([('لجميع الأعمار G', 'G'), ('بإرشاد الوالدين PG', 'PG'), ('فوق 13 سنة PG-13', 'PG-13')],
                     lambda c: _path(kind, [('certification_country', 'US'), ('certification', c)], 50))
    if lib in ('mini', 'ended', 'running') and not mv:
        flt = {'mini': [('with_type', '2')], 'ended': [('with_type', '4'), ('with_status', '3')],
               'running': [('with_type', '4'), ('with_status', '0')]}[lib]
        return _genre_rows(kind, G, lambda g: _path(kind, flt + [('with_genres', g)], 20 if lib == 'mini' else 50, released=False))
    return []


def nodes():
    """{file stem: node dict} of the four tile libraries of 5.2.95"""
    out = {}

    def add(lib, kind, title, rows):
        out['%s_%s' % (lib, kind)] = {'name': title, 'icon': '', 'list': [
            {'name': n, 'icon': _pic(p), 'path': path} for n, p, path in rows]}

    for kind in (MOVIE, TV):
        i = 0 if kind == MOVIE else 1
        rows = []
        for n, p, m, t, votes in SERVICES:
            v = votes if kind == MOVIE else {50: 25, 25: 10}.get(votes, 0)
            rows.append((n, p, _path(kind, [('watch_region', 'IN' if n == 'JioHotstar' else 'US'),
                                            ('with_watch_providers', (m, t)[i])], v)))
        add('services', kind, 'منصات البث', rows)
        rows = []
        for n, p, m, mv, t, tv in GENRES:
            g, v = ((m, mv), (t, tv))[i]
            if not g:
                continue
            flt = [('with_genres', '16'), ('with_keywords', '210024')] if g == 'anime' else [('with_genres', g)]
            low = (('vote_average.gte', '5'),) if g in ('10763', '10767', '10766', '10770') else ()
            rows.append((n, p, _path(kind, flt, v, low)))
        add('genres', kind, 'الأنواع', rows)
        rows = [(n, p, _path(kind, [('with_companies', ((m, mv), (t, tv))[i][0])], ((m, mv), (t, tv))[i][1]))
                for n, p, m, mv, t, tv in STUDIOS if (m, t)[i]]
        add('studios', kind, 'الاستوديوهات', rows)
        date = 'primary_release_date' if kind == MOVIE else 'first_air_date'
        rows = [(n, p, _path(kind, [(k, v), ('sort_by', date + '.desc')], 10,
                             (('vote_average.gte', '5.5'), (date + '.lte', 't-0'))))     # t-0 = today
                for n, p, k, v in WORLD]
        add('world', kind, 'سينما العالم' if kind == MOVIE else 'مسلسلات العالم', rows)
    return out


# ------------------------------------------------------------------ 5.2.98
# About 200 more tile libraries, made of the tables above. Only ids that were
# already in use here, and TMDb network ids checked on themoviedb.org.
# Their tiles share cards (years, decades, countries), so each library adds one.
ORIGINALS = [('Netflix', '213', 'netflix1'), ('HBO', '49', 'hbo'), ('Prime Video', '1024', 'prime'), ('Apple TV+', '2552', 'Aptv'),
             ('Disney+', '2739', 'disney')]
SMALL = {MOVIE: ('28', '35', '18', '80', '53', '27', '10749', '10751'),    # genres of the smaller film countries
         TV: ('10759', '35', '18', '80', '9648', '10765')}
# key, name, adjective (EN), TMDb filter, card glyph / colour, all genres?
COUNTRIES = [
    ('japanese', 'الياباني', 'Japanese', 'with_original_language', 'ja', 1), ('chinese', 'الصيني', 'Chinese', 'with_original_language', 'zh|cn', 1),
    ('french', 'الفرنسي', 'French', 'with_original_language', 'fr', 1), ('german', 'الألماني', 'German', 'with_original_language', 'de', 1),
    ('italian', 'الإيطالي', 'Italian', 'with_original_language', 'it', 1), ('nordic', 'الإسكندنافي', 'Nordic', 'with_origin_country', 'SE|NO|DK|FI|IS', 0),
    ('russian', 'الروسي', 'Russian', 'with_original_language', 'ru', 1), ('brazilian', 'البرازيلي', 'Brazilian', 'with_origin_country', 'BR', 0),
    ('latin', 'اللاتيني', 'Latin American', 'with_origin_country', _LATIN, 0), ('british', 'البريطاني', 'British', 'with_origin_country', 'GB', 1),
    ('canadian', 'الكندي', 'Canadian', 'with_origin_country', 'CA', 1), ('australian', 'الأسترالي', 'Australian', 'with_origin_country', 'AU|NZ', 0),
    ('irish', 'الأيرلندي', 'Irish', 'with_origin_country', 'IE', 0), ('thai', 'التايلندي', 'Thai', 'with_original_language', 'th', 0),
    ('iranian', 'الإيراني', 'Iranian', 'with_original_language', 'fa', 0), ('pakistani', 'الباكستاني', 'Pakistani', 'with_origin_country', 'PK', 0),
    ('filipino', 'الفلبيني', 'Filipino', 'with_origin_country', 'PH', 0), ('indonesian', 'الإندونيسي', 'Indonesian', 'with_origin_country', 'ID', 0),
    ('hongkong', 'هونغ كونغ', 'Hong Kong', 'with_origin_country', 'HK', 0), ('taiwanese', 'التايواني', 'Taiwanese', 'with_origin_country', 'TW', 0),
    ('polish', 'البولندي', 'Polish', 'with_original_language', 'pl', 0), ('dutch', 'الهولندي والبلجيكي', 'Dutch and Belgian', 'with_origin_country', 'NL|BE', 0),
    ('greek', 'اليوناني', 'Greek', 'with_original_language', 'el', 0), ('african', 'الإفريقي', 'African', 'with_origin_country', 'NG|ZA|KE|GH|SN|ET', 0),
    ('hindi', 'البوليوودي (الهندية)', 'Hindi', 'with_original_language', 'hi', 1), ('tamil', 'التاميلي', 'Tamil', 'with_original_language', 'ta', 0),
    ('telugu', 'التيلوغوي', 'Telugu', 'with_original_language', 'te', 0), ('malayalam', 'المالايالامي', 'Malayalam', 'with_original_language', 'ml', 0)]
# tiles of the "around the world" libraries: name, card, filter
ROUND = [('أمريكي', 'c_us', 'with_origin_country', 'US'), ('بريطاني', 'c_gb', 'with_origin_country', 'GB')] + WORLD + [
    ('عربي', 'c_ar', 'with_original_language', 'ar'), ('كندي', 'c_ca', 'with_origin_country', 'CA'), ('أسترالي', 'c_au', 'with_origin_country', 'AU'),
    ('تايلندي', 'c_th', 'with_original_language', 'th'), ('هونغ كونغ', 'c_hk', 'with_origin_country', 'HK'), ('بولندي', 'c_pl', 'with_original_language', 'pl')]
ROUND_GLYPH = {'c_us': 'earth-americas', 'c_ca': 'earth-americas', 'c_gb': 'earth-europe', 'c_pl': 'earth-europe'}
BY_NAME = [                              # looked up by name in TMDb, as STARS
    ('bollywood_m', 'Bollywood actors', 'نجوم بوليوود', 'user', 'with_cast', [
        ('شاه روخ خان', 'Shah Rukh Khan'), ('سلمان خان', 'Salman Khan'), ('عامر خان', 'Aamir Khan'), ('أميتاب باتشان', 'Amitabh Bachchan'),
        ('هريثيك روشان', 'Hrithik Roshan'), ('أكشاي كومار', 'Akshay Kumar'), ('أجاي ديفغان', 'Ajay Devgn'), ('رانبير كابور', 'Ranbir Kapoor'),
        ('رانفير سينغ', 'Ranveer Singh'), ('شاهيد كابور', 'Shahid Kapoor'), ('عرفان خان', 'Irrfan Khan'), ('برابهاس', 'Prabhas'), ('راجينيكانث', 'Rajinikanth')]),
    ('bollywood_f', 'Bollywood actresses', 'نجمات بوليوود', 'star', 'with_cast', [
        ('ديبيكا بادوكون', 'Deepika Padukone'), ('كارينا كابور', 'Kareena Kapoor'), ('كاجول', 'Kajol'), ('آيشواريا راي', 'Aishwarya Rai Bachchan'),
        ('كاترينا كيف', 'Katrina Kaif'), ('بريانكا شوبرا', 'Priyanka Chopra Jonas'), ('عليا بهات', 'Alia Bhatt'), ('أنوشكا شارما', 'Anushka Sharma'),
        ('مادهوري ديكسيت', 'Madhuri Dixit'), ('راني موخرجي', 'Rani Mukerji')]),
    ('stars_korean', 'Korean film stars', 'نجوم السينما الكورية', 'user', 'with_cast', [
        ('سونغ كانغ هو', 'Song Kang-ho'), ('لي بيونغ هون', 'Lee Byung-hun'), ('ما دونغ سوك', 'Ma Dong-seok'), ('غونغ يو', 'Gong Yoo'),
        ('باي دونا', 'Bae Doona'), ('تشوي مين سيك', 'Choi Min-sik'), ('هوانغ جونغ مين', 'Hwang Jung-min'), ('جونغ وو سونغ', 'Jung Woo-sung'),
        ('ها جونغ وو', 'Ha Jung-woo'), ('جون جي هيون', 'Jun Ji-hyun')]),
    ('stars_martial', 'Martial arts stars', 'نجوم فنون القتال', 'hand-fist', 'with_cast', [
        ('بروس لي', 'Bruce Lee'), ('جيت لي', 'Jet Li'), ('دوني ين', 'Donnie Yen'), ('توني جا', 'Tony Jaa'), ('ميشيل يوه', 'Michelle Yeoh'),
        ('ستيفن سيغال', 'Steven Seagal'), ('جان كلود فان دام', 'Jean-Claude Van Damme'), ('تشاك نوريس', 'Chuck Norris'),
        ('سكوت أدكنز', 'Scott Adkins'), ('إيكو أويس', 'Iko Uwais'), ('سامو هونغ', 'Sammo Hung')]),
    ('stars_comedy', 'Comedy stars', 'نجوم الكوميديا', 'face-laugh', 'with_cast', [
        ('إيدي ميرفي', 'Eddie Murphy'), ('ويل فيريل', 'Will Ferrell'), ('بن ستيلر', 'Ben Stiller'), ('كيفن هارت', 'Kevin Hart'),
        ('ستيف كاريل', 'Steve Carell'), ('جاك بلاك', 'Jack Black'), ('سيث روغن', 'Seth Rogen'), ('أوين ويلسون', 'Owen Wilson'),
        ('ستيف مارتن', 'Steve Martin'), ('بيل موراي', 'Bill Murray'), ('ميليسا مكارثي', 'Melissa McCarthy'), ('مايك مايرز', 'Mike Myers'),
        ('ليزلي نيلسن', 'Leslie Nielsen'), ('روان أتكينسون', 'Rowan Atkinson'), ('ساشا بارون كوهين', 'Sacha Baron Cohen')]),
    ('stars_golden', "Stars of Hollywood's golden age", 'نجوم هوليوود الذهبية', 'film', 'with_cast', [
        ('تشارلي تشابلن', 'Charlie Chaplin'), ('همفري بوغارت', 'Humphrey Bogart'), ('كاري غرانت', 'Cary Grant'), ('جيمس ستيوارت', 'James Stewart'),
        ('أودري هيبورن', 'Audrey Hepburn'), ('مارلين مونرو', 'Marilyn Monroe'), ('إنغريد بيرغمان', 'Ingrid Bergman'), ('غريس كيلي', 'Grace Kelly'),
        ('مارلون براندو', 'Marlon Brando'), ('جون واين', 'John Wayne'), ('إليزابيث تايلور', 'Elizabeth Taylor'), ('كيرك دوغلاس', 'Kirk Douglas'),
        ('غريغوري بيك', 'Gregory Peck'), ('بول نيومان', 'Paul Newman'), ('صوفيا لورين', 'Sophia Loren')]),
    ('actors2', 'More actors', 'ممثلون آخرون', 'user', 'with_cast', [
        ('آل باتشينو', 'Al Pacino'), ('روبرت دي نيرو', 'Robert De Niro'), ('توم هانكس', 'Tom Hanks'), ('ويل سميث', 'Will Smith'),
        ('كيانو ريفز', 'Keanu Reeves'), ('هيو جاكمان', 'Hugh Jackman'), ('رايان غوسلينغ', 'Ryan Gosling'), ('جاك نيكلسون', 'Jack Nicholson'),
        ('أنتوني هوبكنز', 'Anthony Hopkins'), ('ميل غيبسون', 'Mel Gibson'), ('بروس ويليس', 'Bruce Willis'), ('ليام نيسون', 'Liam Neeson'),
        ('راسل كرو', 'Russell Crowe'), ('خواكين فينيكس', 'Joaquin Phoenix'), ('كيليان ميرفي', 'Cillian Murphy'), ('توم هاردي', 'Tom Hardy'),
        ('بن أفليك', 'Ben Affleck'), ('مارك والبرغ', 'Mark Wahlberg'), ('كريس هيمسوورث', 'Chris Hemsworth'), ('كريس إيفانز', 'Chris Evans'),
        ('كولين فاريل', 'Colin Farrell'), ('جيرارد بتلر', 'Gerard Butler'), ('إدوارد نورتون', 'Edward Norton'), ('بينيديكت كامبرباتش', 'Benedict Cumberbatch')]),
    ('actresses2', 'More actresses', 'ممثلات أخريات', 'star', 'with_cast', [
        ('سكارليت جوهانسون', 'Scarlett Johansson'), ('تشارليز ثيرون', 'Charlize Theron'), ('ناتالي بورتمان', 'Natalie Portman'),
        ('كيت بلانشيت', 'Cate Blanchett'), ('كيت وينسلت', 'Kate Winslet'), ('إيمي آدامز', 'Amy Adams'), ('إيميلي بلانت', 'Emily Blunt'),
        ('غال غادوت', 'Gal Gadot'), ('فيولا ديفيس', 'Viola Davis'), ('سيغورني ويفر', 'Sigourney Weaver'), ('جودي فوستر', 'Jodie Foster'),
        ('كيرا نايتلي', 'Keira Knightley'), ('ساويرس رونان', 'Saoirse Ronan'), ('آنا دي أرماس', 'Ana de Armas'), ('إيما واتسون', 'Emma Watson'),
        ('ديمي مور', 'Demi Moore'), ('هيلين ميرين', 'Helen Mirren')]),
    ('stars_europe', 'European stars', 'نجوم أوروبا', 'earth-europe', 'with_cast', [
        ('بينيلوبي كروز', 'Penélope Cruz'), ('خافيير بارديم', 'Javier Bardem'), ('أنطونيو بانديراس', 'Antonio Banderas'), ('جان رينو', 'Jean Reno'),
        ('ماريون كوتيار', 'Marion Cotillard'), ('فانسان كاسيل', 'Vincent Cassel'), ('عمر سي', 'Omar Sy'), ('مادس ميكلسن', 'Mads Mikkelsen'),
        ('مونيكا بيلوتشي', 'Monica Bellucci'), ('كريستوف فالتز', 'Christoph Waltz'), ('ليا سيدو', 'Léa Seydoux'), ('آلان ديلون', 'Alain Delon')]),
    ('directors_world', 'Directors of the world', 'مخرجون من العالم', 'video', 'with_crew', [
        ('أكيرا كوروساوا', 'Akira Kurosawa'), ('هاياو ميازاكي', 'Hayao Miyazaki'), ('بونغ جون هو', 'Bong Joon Ho'), ('بارك تشان ووك', 'Park Chan-wook'),
        ('وونغ كار واي', 'Wong Kar-wai'), ('يوسف شاهين', 'Youssef Chahine'), ('إنغمار بيرغمان', 'Ingmar Bergman'), ('فيديريكو فيليني', 'Federico Fellini'),
        ('أندريه تاركوفسكي', 'Andrei Tarkovsky'), ('عباس كيارستمي', 'Abbas Kiarostami'), ('أصغر فرهادي', 'Asghar Farhadi'),
        ('بيدرو ألمودوفار', 'Pedro Almodóvar'), ('جون وو', 'John Woo'), ('لارس فون ترير', 'Lars von Trier')]),
    ('composers', 'Film composers', 'مؤلفو الموسيقى', 'music', 'with_crew', [
        ('هانز زيمر', 'Hans Zimmer'), ('جون ويليامز', 'John Williams'), ('إنيو موريكوني', 'Ennio Morricone'), ('هوارد شور', 'Howard Shore'),
        ('داني إلفمان', 'Danny Elfman'), ('جيمس هورنر', 'James Horner'), ('جيري غولدسميث', 'Jerry Goldsmith'), ('ألكسندر ديسبلا', 'Alexandre Desplat'),
        ('مايكل جياكينو', 'Michael Giacchino'), ('لودفيغ غورانسون', 'Ludwig Göransson'), ('جو هيسايشي', 'Joe Hisaishi')])]


def _years_card(i, y):
    return auto_card('years_%02d' % i, str(y), 'calendar-days', i)


def year_rows(kind, flt, votes=0, first=2026, last=2007, extra=()):
    d = _date(kind)
    return [(str(y), _years_card(2026 - y, y), _path(kind, list(flt) + [(d + '.gte', '%d-01-01' % y), (d + '.lte', '%d-12-31' % y)],
                                                     votes, extra, False)) for y in range(first, last - 1, -1)]


def decade_rows(kind, flt, votes=0, last=1950, extra=()):
    d = _date(kind)
    return [('%d' % y, auto_card('decades_%02d' % ((2020 - y) // 10), '%d' % y, 'hourglass-half', (2020 - y) // 10),
             _path(kind, list(flt) + [(d + '.gte', '%d-01-01' % y), (d + '.lte', '%d-12-31' % (y + 9))], votes, extra, False))
            for y in range(2020, last - 1, -10)]


def genre_rows(kind, flt, votes=0, only=None, head=True, extra=()):
    """most popular, newest and best, then a tile per genre"""
    d = _date(kind)
    rows = [('الأكثر شعبية', auto_card('sh_pop', 'الأكثر شعبية', 'fire', 4), _path(kind, flt, votes, (_today(kind),), False)),
            ('الأحدث', auto_card('sh_new', 'الأحدث', 'calendar-days', 1), _path(kind, flt + [('sort_by', d + '.desc')], votes, (_today(kind),), False)),
            ('الأعلى تقييمًا', auto_card('sh_top', 'الأعلى تقييمًا', 'star', 8),
             _path(kind, flt + [('sort_by', 'vote_average.desc')], max(votes * 5, 20), (), False))] if head else []
    return rows + _genre_rows(kind, [g for g in G if not only or g[2 if kind == MOVIE else 3] in only],
                              lambda g: _path(kind, flt + [('with_genres', g)], votes, tuple(extra) + (_today(kind),), False))


def round_rows(kind, flt, votes=0, extra=()):
    rows = []
    for i, (n, card, k, v) in enumerate(ROUND):
        card = card if card.startswith('=') else auto_card(card, n, ROUND_GLYPH.get(card, 'earth-asia'), i)
        rows.append((n, card, _path(kind, flt + [(k, v)], votes, extra, False)))
    return rows


def service_rows(kind, flt, votes=0, extra=()):
    i = 2 if kind == MOVIE else 3
    return [(x[0], x[1], _path(kind, [('watch_region', 'IN' if x[0] == 'JioHotstar' else 'US'), ('with_watch_providers', x[i])] + flt,
                               votes, extra, False)) for x in SERVICES]


def studio_rows(kind, flt, votes):
    i = 2 if kind == MOVIE else 4
    return [(x[0], x[1], _path(kind, [('with_companies', x[i])] + flt, votes, (_today(kind),), False)) for x in STUDIOS if x[i]]


def more():
    """[(key, group, English, Arabic, glyph, {kind: rows})]"""
    out = []
    M, S, BOTH = (MOVIE,), (TV,), B

    def add(key, grp, en, ar, glyph, kinds, make):
        out.append((key, grp, en, ar, glyph, {k: make(k) for k in kinds}))

    slug = lambda n: ''.join(c for c in n.lower() if c.isalnum())
    top = ('sort_by', 'vote_average.desc')
    lang = ('with_original_language', 'ar')
    d = _date
    # -- Arabic
    for key, en, ar, flt in (('egypt', 'Egyptian', 'المصري', ('with_origin_country', 'EG')),
                             ('gulf', 'Gulf', 'الخليجي', ('with_origin_country', 'SA|KW|AE|QA|BH|OM')),
                             ('levant', 'Syrian and Levantine', 'السوري والشامي', ('with_origin_country', 'SY|LB|JO|PS')),
                             ('maghreb', 'North African', 'المغاربي', ('with_origin_country', 'MA|TN|DZ|LY'))):
        add(key + '_years', 'arabic', en + ' by year', ar + ' حسب السنة', 'calendar-days', BOTH, lambda k, f=flt: year_rows(k, [f]))
        if key != 'maghreb':
            import datetime
            day = lambda y, md, n: (datetime.date(y, int(md[:2]), int(md[3:])) + datetime.timedelta(days=n)).isoformat()
            add('ramadan_' + key, 'arabic', '%s Ramadan series' % en, 'رمضان: ' + ar, 'moon', S, lambda k, f=flt: [
                ('رمضان %d' % y, auto_card('ramadan_%02d' % i, 'رمضان %d' % y, 'moon', i),
                 _path(k, [f, (d(k) + '.gte', day(y, a, -3)), (d(k) + '.lte', day(y, b, 0))], 0, released=False))
                for i, (y, a, b) in enumerate(RAMADAN)])
    add('arabic_decades', 'arabic', 'Arabic by decade', 'العربي حسب العقد', 'hourglass-half', BOTH, lambda k: decade_rows(k, [lang]))
    for key, en, ar, gl, m, t in (('drama', 'drama', 'الدراما العربية', 'masks-theater', '18', '18'), ('comedy', 'comedy', 'الكوميديا العربية', 'face-laugh', '35', '35'),
                                  ('crime', 'crime', 'الجريمة العربية', 'fingerprint', '80', '80'), ('romance', 'romance', 'الرومانسية العربية', 'heart', '10749', None),
                                  ('action', 'action', 'الحركة العربية', 'bolt', '28', '10759')):
        add('arabic_' + key, 'arabic', 'Arabic %s by year' % en, ar + ' حسب السنة', gl, BOTH if t else M,
            lambda k, m=m, t=t: year_rows(k, [lang, ('with_genres', m if k == MOVIE else t)]))
    for name, code in ARAB:
        en = {'EG': '', 'SA': 'Saudi', 'SY': 'Syrian', 'LB': 'Lebanese', 'KW': 'Kuwaiti', 'AE': 'Emirati', 'IQ': 'Iraqi', 'MA': 'Moroccan',
              'TN': 'Tunisian', 'DZ': 'Algerian'}.get(code)
        if en:
            add('arab_' + code.lower(), 'arabic', en + ' by genre', name + ' حسب النوع', 'location-dot', BOTH,
                lambda k, c=code: genre_rows(k, [('with_origin_country', c)], 0, SMALL[k])[0:2] + genre_rows(k, [('with_origin_country', c)], 0, SMALL[k], False))
    for name, net in ARAB_NET[:2] + ARAB_NET[6:7] + ARAB_NET[8:10]:
        en = {'شاهد': 'Shahid'}.get(name, name)
        add('net_ar_' + {'شاهد': 'shahid'}.get(name, slug(name)), 'arabic', en + ' by year', name + ' حسب السنة', 'tower-broadcast', S,
            lambda k, n=net: year_rows(k, [('with_networks', n)], last=2015))
    add('arabic_top', 'arabic', 'Best rated Arabic by country', 'الأعلى تقييمًا حسب الدولة العربية', 'star', BOTH, lambda k: [
        (n, auto_card('arab_countries_%02d' % i, n, 'location-dot', i), _path(k, [('with_origin_country', c), top], 5, (), False)) for i, (n, c) in enumerate(ARAB)])
    # -- new and popular
    add('soon', 'charts', 'Coming soon by genre', 'قريبًا حسب النوع', 'calendar-days', BOTH, lambda k: _genre_rows(k, G, lambda g: _path(
        k, [('with_genres', g), (d(k) + '.gte', 't+1'), (d(k) + '.lte', 't+180')], 0, (), False)))
    add('last90', 'charts', 'Last 90 days by genre', 'آخر 90 يومًا حسب النوع', 'fire', BOTH, lambda k: _genre_rows(k, G, lambda g: _path(
        k, [('with_genres', g), (d(k) + '.gte', 't-90')], 5, (_today(k),), False)))
    add('last90_world', 'charts', 'Last 90 days by country', 'آخر 90 يومًا حسب الدولة', 'globe', BOTH, lambda k: round_rows(k, [(d(k) + '.gte', 't-90')], 0, (_today(k),)))
    add('gross_years', 'charts', 'Highest grossing by year', 'الأعلى إيرادًا حسب السنة', 'sack-dollar', M, lambda k: year_rows(k, [('sort_by', 'revenue.desc')], 50, last=1990))
    add('gross_decades', 'charts', 'Highest grossing by decade', 'الأعلى إيرادًا حسب العقد', 'sack-dollar', M, lambda k: decade_rows(k, [('sort_by', 'revenue.desc')], 50))
    add('gross_genres', 'charts', 'Highest grossing by genre', 'الأعلى إيرادًا حسب النوع', 'sack-dollar', M,
        lambda k: _genre_rows(k, G, lambda g: _path(k, [('with_genres', g), ('sort_by', 'revenue.desc')], 50, (), False)))
    add('voted_genres', 'charts', 'Most voted by genre', 'الأكثر تصويتًا حسب النوع', 'thumbs-up', BOTH,
        lambda k: _genre_rows(k, G, lambda g: _path(k, [('with_genres', g), ('sort_by', 'vote_count.desc')], 0, (), False)))
    # -- best rated
    many = lambda k: 300 if k == MOVIE else 80
    add('top_years', 'best', 'Best rated by year', 'الأعلى تقييمًا حسب السنة', 'star', BOTH, lambda k: year_rows(k, [top], many(k), last=1990))
    add('top_decades', 'best', 'Best rated by decade', 'الأعلى تقييمًا حسب العقد', 'star', BOTH, lambda k: decade_rows(k, [top], many(k)))
    add('top_world', 'best', 'Best rated by country', 'الأعلى تقييمًا حسب الدولة', 'star', BOTH, lambda k: round_rows(k, [top], 100 if k == MOVIE else 30))
    add('top_services', 'best', 'Best rated on the platforms', 'الأعلى تقييمًا على المنصات', 'star', BOTH, lambda k: service_rows(k, [top], many(k)))
    gem = lambda k: (('vote_count.lte', '900' if k == MOVIE else '350'), ('vote_average.gte', '7.2' if k == MOVIE else '7.8'))
    low = lambda k: 100 if k == MOVIE else 50
    add('gems_decades', 'best', 'Hidden gems by decade', 'جواهر مخفية حسب العقد', 'gem', BOTH, lambda k: decade_rows(k, [], low(k), extra=gem(k)))
    add('gems_world', 'best', 'Hidden gems by country', 'جواهر مخفية حسب الدولة', 'gem', BOTH, lambda k: round_rows(k, [], low(k) // 2, gem(k)))
    add('gems_services', 'best', 'Hidden gems on the platforms', 'جواهر مخفية على المنصات', 'gem', BOTH, lambda k: service_rows(k, [], low(k), gem(k)))
    # -- genres by decade / by country
    EN = {'حركة': 'Action', 'مغامرات': 'Adventure', 'حركة ومغامرات': 'Action and adventure', 'كوميديا': 'Comedy', 'دراما': 'Drama', 'جريمة': 'Crime',
          'غموض': 'Mystery', 'إثارة': 'Thriller', 'رعب': 'Horror', 'خيال علمي': 'Sci-fi', 'فانتازيا': 'Fantasy', 'خيال علمي وفانتازيا': 'Sci-fi and fantasy',
          'رومانسية': 'Romance', 'عائلي': 'Family', 'رسوم متحركة': 'Animation', 'تاريخ': 'History', 'حرب': 'War', 'حرب وسياسة': 'War and politics',
          'وثائقي': 'Documentary', 'غرب أمريكي': 'Western'}
    GLYPH = {'28': 'bolt', '12': 'compass', '10759': 'bolt', '35': 'face-laugh', '18': 'masks-theater', '80': 'fingerprint', '9648': 'brain', '53': 'fire',
             '27': 'ghost', '878': 'rocket', '14': 'dragon', '10765': 'rocket', '10749': 'heart', '10751': 'users', '16': 'child-reaching', '36': 'landmark',
             '10752': 'plane', '10768': 'plane', '99': 'video', '37': 'sun'}
    for name, _p, m, t in G:
        kinds = tuple(k for k, g in ((MOVIE, m), (TV, t)) if g)
        flt = lambda k, m=m, t=t: [('with_genres', m if k == MOVIE else t)]
        gid = m or t
        add('dec_' + gid, 'genres2', EN[name] + ' by decade', name + ' حسب العقد', GLYPH[gid], kinds,
            lambda k, f=flt: decade_rows(k, f(k), 20 if k == MOVIE else 5))
        if gid not in ('12', '10751', '16', '36', '10752', '10768', '99', '37'):     # 16 and 99: in the kids group
            add('round_' + gid, 'genres2', EN[name] + ' around the world', name + ' حول العالم', GLYPH[gid], kinds,
                lambda k, f=flt: round_rows(k, f(k), 5))
    # -- platforms, networks, studios
    for i, (n, pic, m, t, v) in enumerate(SERVICES):
        if n in ('Discovery+', 'CuriosityStream', 'Shudder'):
            continue                                     # one genre each
        region = ('watch_region', 'IN' if n == 'JioHotstar' else 'US')
        add('svc_' + slug(n), 'nets2', n + ' by genre', n + ' حسب النوع', 'tv', BOTH,
            lambda k, r=region, m=m, t=t: genre_rows(k, [r, ('with_watch_providers', m if k == MOVIE else t)], 20 if k == MOVIE else 10))
    add('originals', 'nets', "The platforms' own series", 'إنتاجات المنصات الأصلية', 'tv', S,
        lambda k: [(n, pic, _path(k, [('with_networks', i)], 20, (_today(k),), False)) for n, i, pic in ORIGINALS])
    add('originals_new', 'nets', "The platforms' own series: newest", 'أحدث إنتاجات المنصات الأصلية', 'bolt', S,
        lambda k: [(n, pic, _path(k, [('with_networks', i), ('sort_by', d(k) + '.desc')], 3, (_today(k),), False)) for n, i, pic in ORIGINALS])
    add('originals_top', 'nets', "The platforms' own series: best rated", 'أفضل إنتاجات المنصات الأصلية', 'star', S,
        lambda k: [(n, pic, _path(k, [('with_networks', i), top], 100, (), False)) for n, i, pic in ORIGINALS])
    for n, i, _pic_ in ORIGINALS:
        add('orig_' + slug(n), 'nets2', n + ' originals by genre', 'إنتاجات %s الأصلية حسب النوع' % n, 'tv', S,
            lambda k, i=i: genre_rows(k, [('with_networks', i)], 10))
    for n, i in NETS:
        if n in ('NBC', 'CBS', 'ABC', 'FOX', 'The CW', 'Showtime', 'AMC', 'BBC One', 'ITV', 'Channel 4'):
            add('net_' + slug(n), 'nets2', n + ' by genre', n + ' حسب النوع', 'tower-broadcast', S,
                lambda k, i=i: genre_rows(k, [('with_networks', i)], 10, ('10759', '35', '18', '80', '9648', '10765', '16')))
    add('studios_new', 'nets', 'Newest by studio', 'أحدث أعمال الاستوديوهات', 'building', BOTH,
        lambda k: studio_rows(k, [('sort_by', d(k) + '.desc')], 5))
    add('studios_top', 'nets', 'Best rated by studio', 'أفضل أعمال الاستوديوهات', 'star', BOTH, lambda k: studio_rows(k, [top], 300 if k == MOVIE else 30))
    for n, _p, m, _v, _t, _tv in STUDIOS:
        if n in ('Warner Bros.', 'Universal', 'Paramount', 'Columbia', '20th Century', 'Walt Disney', 'MGM'):
            add('studio_' + slug(n), 'nets', n + ' by decade', n + ' حسب العقد', 'building', M, lambda k, m=m: decade_rows(k, [('with_companies', m)], 10))
        elif n in ('A24', 'Lionsgate', 'New Line'):
            add('studio_' + slug(n), 'nets', n + ' by genre', n + ' حسب النوع', 'building', M,
                lambda k, m=m: genre_rows(k, [('with_companies', m)], 10, SMALL[MOVIE] + ('878',)))
    # -- world
    for key, ar, en, f, v, full in COUNTRIES:
        glyph = CARD[key][1] if key in CARD else 'earth-africa' if key == 'african' else \
            'earth-europe' if key in ('british', 'irish', 'polish', 'dutch', 'greek') else 'earth-americas' if key == 'canadian' else 'earth-asia'
        add('by_' + key, 'world', en + ' by genre', ar + ' حسب النوع', glyph, BOTH,
            lambda k, f=f, v=v, full=full: genre_rows(k, [(f, v)], 5 if full else 2, None if full else SMALL[k]))
    TABLE = [('turkish', 'التركي', 'Turkish', 'with_original_language', 'tr'), ('indian', 'الهندي', 'Indian', 'with_origin_country', 'IN'),
             ('spanish', 'الإسباني', 'Spanish', 'with_original_language', 'es')] + [c[:5] for c in COUNTRIES if c[0] in (
                 'japanese', 'chinese', 'french', 'german', 'italian', 'russian', 'british')]
    for key, ar, en, f, v in TABLE:
        glyph = CARD[key][1] if key in CARD else 'earth-europe'
        add('yr_' + key, 'world2', en + ' by year', ar + ' حسب السنة', glyph, BOTH, lambda k, f=f, v=v: year_rows(k, [(f, v)], 2))
        add('de_' + key, 'world2', en + ' by decade', ar + ' حسب العقد', glyph, BOTH if key in ('british', 'japanese') else M,
            lambda k, f=f, v=v: decade_rows(k, [(f, v)], 3))
    # -- people
    for key, en, ar, glyph, param, table in BY_NAME:
        add(key, 'people', en, ar, glyph, M, lambda k, key=key, glyph=glyph, param=param, table=table: [
            (n, auto_card('%s_%02d' % (key, i), n, glyph, i), HELPER + urllib.parse.urlencode(
                [('info', 'discover'), ('tmdb_type', MOVIE), (param, who), ('sort_by', 'popularity.desc')])) for i, (n, who) in enumerate(table)])
    # -- children, anime, documentaries
    toon, anime = ('with_genres', '16'), [('with_genres', '16'), ('with_original_language', 'ja')]
    add('anime_years', 'kids', 'Anime by year', 'الأنمي حسب السنة', 'robot', BOTH, lambda k: year_rows(k, anime, 3))
    add('anime_decades', 'kids', 'Anime by decade', 'الأنمي حسب العقد', 'robot', BOTH, lambda k: decade_rows(k, anime, 3, 1960))
    add('anime_services', 'kids', 'Anime on the platforms', 'الأنمي على المنصات', 'robot', BOTH, lambda k: service_rows(k, anime, 3)[:9])
    add('toon_years', 'kids', 'Animation by year', 'الرسوم المتحركة حسب السنة', 'child-reaching', BOTH, lambda k: year_rows(k, [toon], 10))
    add('toon_world', 'kids', 'Animation around the world', 'الرسوم المتحركة حول العالم', 'globe', BOTH, lambda k: round_rows(k, [toon], 2))
    add('toon_services', 'kids', 'Animation on the platforms', 'الرسوم المتحركة على المنصات', 'tv', BOTH, lambda k: service_rows(k, [toon], 5)[:9])
    add('family_years', 'kids', 'Family by year', 'العائلي حسب السنة', 'users', BOTH, lambda k: year_rows(k, [('with_genres', '10751')], 5))
    add('family_services', 'kids', 'Family on the platforms', 'العائلي على المنصات', 'users', BOTH, lambda k: service_rows(k, [('with_genres', '10751')], 5)[:9])
    add('family_safe', 'kids', 'Family safe (G and PG) by genre', 'آمن للعائلة حسب النوع', 'users', M, lambda k: _genre_rows(
        k, [g for g in G if g[2] not in ('27', '53', '80', '10752')],
        lambda g: _path(k, [('certification_country', 'US'), ('certification.lte', 'PG'), ('with_genres', g)], 50, (), False)))
    add('kids_tv', 'kids', "Children's series by year", 'مسلسلات الأطفال حسب السنة', 'child-reaching', S, lambda k: year_rows(k, [('with_genres', '10762')], 2))
    add('docs_years', 'kids', 'Documentaries by year', 'الوثائقيات حسب السنة', 'video', BOTH, lambda k: year_rows(k, [('with_genres', '99')], 3))
    add('docs_world', 'kids', 'Documentaries around the world', 'الوثائقيات حول العالم', 'video', BOTH, lambda k: round_rows(k, [('with_genres', '99')], 1))
    add('docs_services', 'kids', 'Documentaries on the platforms', 'الوثائقيات على المنصات', 'video', BOTH, lambda k: service_rows(k, [('with_genres', '99')], 3))
    # -- time
    for i, y in enumerate(range(2026, 2019, -1)):
        add('best_%d' % y, 'time', 'Best of %d by genre' % y, 'أبرز أعمال %d حسب النوع' % y, 'calendar-check', BOTH, lambda k, y=y: _genre_rows(
            k, G, lambda g: _path(k, [('with_genres', g), (d(k) + '.gte', '%d-01-01' % y), (d(k) + '.lte', '%d-12-31' % y)], 20 if k == MOVIE else 5,
                                  (('vote_average.gte', '6'),), False)))
    add('years_old', 'time', '1987 to 2006 by year', 'سنوات 1987 إلى 2006', 'calendar-days', BOTH, lambda k: year_rows(k, [], 50 if k == MOVIE else 10, 2006, 1987))
    add('short_genres', 'time', 'Under 90 minutes by genre', 'أقل من 90 دقيقة حسب النوع', 'clock', M, lambda k: _genre_rows(
        k, G, lambda g: _path(k, [('with_genres', g), ('with_runtime.gte', '60'), ('with_runtime.lte', '89')], 50, (('vote_average.gte', '6'),), False)))
    add('long_genres', 'time', 'Over two and a half hours by genre', 'أكثر من ساعتين ونصف حسب النوع', 'clock', M, lambda k: _genre_rows(
        k, G, lambda g: _path(k, [('with_genres', g), ('with_runtime.gte', '150')], 50, (('vote_average.gte', '6'),), False)))
    for key, en, ar, glyph, flt, v in (('mini', 'Miniseries', 'مسلسلات قصيرة', 'layer-group', [('with_type', '2')], 5),
                                       ('ended', 'Completed series', 'مسلسلات مكتملة', 'circle-check', [('with_type', '4'), ('with_status', '3')], 10)):
        add(key + '_world', 'time', en + ' by country', ar + ' حسب الدولة', glyph, S, lambda k, f=flt, v=v: round_rows(k, f, v))
        add(key + '_services', 'time', en + ' on the platforms', ar + ' على المنصات', glyph, S, lambda k, f=flt, v=v: service_rows(k, f, v))
    return out


def build():
    """({file stem: node}, index)"""
    made, libs = nodes(), []
    order = {g[0]: i for i, g in enumerate(GROUPS)}
    for n, (key, grp, en, ar, glyph, paths, same) in enumerate(singles()):
        libs.append({'key': key, 'group': grp, 'en': en, 'ar': ar, 'icon': _pic(auto_card('lib_' + key, ar, glyph, n)),
                     'paths': paths, 'same': same, 'src': 'mdblist' if any('mdblist_' in p for p in paths.values())
                     else 'trakt' if any('trakt_' in p for p in paths.values()) else 'tmdb'})
    for n, (key, grp, en, ar, glyph, same) in enumerate(TILE_LIBS):
        kinds = []
        for kind in B:
            rows = tiles(key, kind, glyph)
            if rows:
                made['%s_%s' % (key, kind)] = {'name': ar, 'icon': '', 'list': [
                    {'name': a, 'icon': _pic(p), 'path': path} for a, p, path in rows]}
            if '%s_%s' % (key, kind) in made:
                kinds.append(kind)
        assert kinds, key
        libs.append({'key': key, 'group': grp, 'en': en, 'ar': ar, 'icon': _pic(auto_card('lib_' + key, ar, glyph, n + 5)),
                     'tiles': kinds, 'same': same, 'src': 'mdblist' if key == 'directors' else 'tmdb'})
    for n, (key, grp, en, ar, glyph, kinds) in enumerate(more()):
        assert all(kinds.values()), key
        for kind, rows in kinds.items():
            assert '%s_%s' % (key, kind) not in made, key
            made['%s_%s' % (key, kind)] = {'name': ar, 'icon': '', 'list': [{'name': a, 'icon': _pic(p), 'path': path} for a, p, path in rows]}
        libs.append({'key': key, 'group': grp, 'en': en, 'ar': ar, 'icon': _pic(auto_card('lib_' + key, ar, glyph, n)),
                     'tiles': list(kinds), 'same': [], 'src': 'tmdb'})
    libs.sort(key=lambda x: order[x['group']])                 # stable: the order above inside a group
    assert len({x['key'] for x in libs}) == len(libs)
    # "Everything in one row": a tile per library
    basedir = 'special://home/addons/plugin.program.abukarimtools/resources/ready_libs/'
    for kind in B:
        rows, sections, lists = [], {}, {}
        for x in libs:
            at = len(rows)
            if kind in x.get('tiles', ()):
                rows.append({'name': x['ar'], 'icon': x['icon'], 'path': url(info='dir_custom_node', filename='%s_%s.json' % (x['key'], kind),
                                                                            plugin_category=x['ar'], basedir=basedir)})
            elif kind in x.get('paths', {}):
                # 5.2.99: a library that is one list opens titles at once; the others open tiles. The rows under
                # these nodes follow each other, so all must be equally deep: the lists share one tile
                lists.setdefault(x['group'], []).append({'name': x['ar'], 'icon': x['icon'], 'path': x['paths'][kind]})
            sections.setdefault(x['group'], []).extend(rows[at:])
        for g, _en, ar in GROUPS:
            if lists.get(g):
                stem = 'picks_%s_%s' % (g, kind)
                made[stem] = {'name': 'قوائم مختارة', 'icon': '', 'list': lists[g]}
                path = url(info='dir_custom_node', filename=stem + '.json', plugin_category='قوائم مختارة', basedir=basedir)
                sections.setdefault(g, []).insert(0, {'name': 'قوائم مختارة', 'path': path,
                                                      'icon': _pic(auto_card('sh_picks', 'قوائم مختارة', 'star', 3))})
                rows.append({'name': 'مختارات: ' + ar, 'icon': _pic(auto_card('sec_' + g, ar, SECTION[g], list(SECTION).index(g))), 'path': path})
        # 5.2.98: "a tile per section", each opens the libraries of that section
        made['sections_' + kind] = {'name': 'المكتبات حسب الأقسام', 'icon': '', 'list': [
            {'name': ar, 'icon': _pic(auto_card('sec_' + g, ar, SECTION[g], i)),
             'path': url(info='dir_custom_node', filename='sec_%s_%s.json' % (g, kind), plugin_category=ar, basedir=basedir)}
            for i, (g, _en, ar) in enumerate(GROUPS) if sections.get(g)]}
        for g, _en, ar in GROUPS:
            if sections.get(g):
                made['sec_%s_%s' % (g, kind)] = {'name': ar, 'icon': '', 'list': sections[g]}
        made['all_' + kind] = {'name': 'كل المكتبات', 'icon': '', 'list': rows}
    libs.insert(0, {'key': 'all', 'group': '', 'en': 'All libraries in one row', 'ar': 'كل المكتبات في صف واحد', 'row': 'كل المكتبات', 'depth': 2,
                    'icon': _pic(auto_card('lib_all', 'كل المكتبات', 'layer-group', 1)), 'tiles': list(B), 'same': [], 'src': 'tmdb'})
    libs.insert(1, {'key': 'sections', 'group': '', 'en': 'One row, a tile per section', 'ar': 'صف واحد بمربع لكل قسم', 'row': 'المكتبات حسب الأقسام', 'depth': 3,
                    'icon': _pic(auto_card('lib_sections', 'المكتبات حسب الأقسام', 'shapes', 3)), 'tiles': list(B), 'same': [], 'src': 'tmdb'})
    return made, {'groups': [list(g) for g in GROUPS], 'libs': libs}


def text_of(node):
    return json.dumps(node, ensure_ascii=False, indent=1) + '\n'


def cards(fa, new=False):
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont
    code = {}
    for cp, name in TTFont(fa).getBestCmap().items():
        code.setdefault(name, cp)
    W, H = 512, 288
    os.makedirs(CARDS, exist_ok=True)
    noto = os.path.join(ROOT, 'resources', 'fonts', 'Noto-Bold.ttf')
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    for key, (text, glyph, a, b) in list(CARD.items()) + list(_AUTO.items()):
        if new and os.path.isfile(os.path.join(CARDS, key + '.jpg')):
            continue
        a, b = rgb(a), rgb(b)
        small = Image.new('RGB', (64, 36))
        for y in range(36):
            for x in range(64):
                k = (x / 63.0 + y / 35.0) / 2
                small.putpixel((x, y), tuple(round(p + (q - p) * k) for p, q in zip(a, b)))
        im = small.resize((W, H), Image.BICUBIC)
        d = ImageDraw.Draw(im)
        ar = any('\u0600' <= ch <= '\u06ff' for ch in text)
        size = 54
        while size > 22:
            f = ImageFont.truetype(noto, size)
            if max(d.textlength(t, font=f) for t in text.split('\n')) <= 290:
                break
            size -= 1
        if ar:
            text = text.replace('+', '+\u200e')           # Disney+, not +Disney
        lines = text.split('\n')
        step = int(size * 1.3)
        y = H / 2 - step * (len(lines) - 1) / 2.0
        for t in lines:
            d.text((W - 32 if ar else 32, y), t, font=f, fill='white', anchor='rm' if ar else 'lm',
                   direction='rtl' if ar else 'ltr')
            y += step
        g = ImageFont.truetype(fa, 92)
        d.text((88 if ar else W - 88, H / 2), chr(code[glyph]), font=g, fill='white', anchor='mm')
        im.save(os.path.join(CARDS, key + '.jpg'), quality=84, optimize=True)
    print('cards:', len(CARD) + len(_AUTO))


def main():
    import shutil
    os.makedirs(OUT, exist_ok=True)
    made, index = build()
    for f in os.listdir(OUT):
        if f.endswith('.json'):
            os.remove(os.path.join(OUT, f))
    for name, node in list(made.items()) + [('index', index)]:
        with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text_of(node))
    print('libraries:', len(index['libs']), 'nodes:', len(made), 'tiles:', sum(len(n['list']) for n in made.values()))
    if len(sys.argv) > 1:
        new = sys.argv[2:] == ['new']
        if not new:
            shutil.rmtree(CARDS, ignore_errors=True)
        cards(sys.argv[1], new)


if __name__ == '__main__':
    main()
