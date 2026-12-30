# -*- coding: utf-8 -*-
# SPDX-License-Identifier: LicenseRef-ABTools
# Copyright (C) 2025-2026 Taiseer (Abukarim) - AB Tools. All rights reserved, see LICENSE.txt
"""5.2.95: Ready Libraries - the tile rows of resources/lib/ready_libs.py.

    python3 tools/gen_ready_libs.py /path/to/fa-solid-900.ttf   nodes + cards
    python3 tools/gen_ready_libs.py                             nodes only

Writes resources/ready_libs/<library>_<movie|tv>.json (TMDb Helper custom
nodes) and resources/ready_libs/cards/<name>.jpg for the tiles that have no
picture in resource.images.abk.landscape. The cards are our own: a gradient,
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
# our cards: text, glyph, gradient (light, dark)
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
}


def _pic(p):
    return OWN % p[1:] if p.startswith('=') else RES % p


def _path(kind, flt, votes, extra=()):
    q = [('info', 'discover'), ('tmdb_type', kind)] + list(flt)
    if not any(k == 'sort_by' for k, _v in flt):
        q.append(('sort_by', 'popularity.desc'))
    if votes:
        q.append(('vote_count.gte', str(votes)))
    # out at home / on TV already; planned and in-production titles left out
    q.append(('with_release_type', '4|5|6') if kind == MOVIE else ('with_status', '0|3|4|5'))
    q += list(extra) + [('with_id', 'True')]
    return 'plugin://plugin.video.themoviedb.helper/?' + urllib.parse.urlencode(q)


def nodes():
    """{file stem: node dict}"""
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
                for n, p, m, mv, t, tv in STUDIOS]
        add('studios', kind, 'الاستوديوهات', rows)
        date = 'primary_release_date' if kind == MOVIE else 'first_air_date'
        rows = [(n, p, _path(kind, [(k, v), ('sort_by', date + '.desc')], 10,
                             (('vote_average.gte', '5.5'), (date + '.lte', 't-0'))))     # t-0 = today
                for n, p, k, v in WORLD]
        add('world', kind, 'سينما العالم' if kind == MOVIE else 'مسلسلات العالم', rows)
    return out


def text_of(node):
    return json.dumps(node, ensure_ascii=False, indent=2) + '\n'


def cards(fa):
    from fontTools.ttLib import TTFont
    from PIL import Image, ImageDraw, ImageFont
    code = {}
    for cp, name in TTFont(fa).getBestCmap().items():
        code.setdefault(name, cp)
    W, H = 640, 360
    os.makedirs(CARDS, exist_ok=True)
    noto = os.path.join(ROOT, 'resources', 'fonts', 'Noto-Bold.ttf')
    rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    for key, (text, glyph, a, b) in CARD.items():
        a, b = rgb(a), rgb(b)
        small = Image.new('RGB', (64, 36))
        for y in range(36):
            for x in range(64):
                k = (x / 63.0 + y / 35.0) / 2
                small.putpixel((x, y), tuple(round(p + (q - p) * k) for p, q in zip(a, b)))
        im = small.resize((W, H), Image.BICUBIC)
        d = ImageDraw.Draw(im)
        ar = any('\u0600' <= ch <= '\u06ff' for ch in text)
        size = 66
        while size > 30:
            f = ImageFont.truetype(noto, size)
            if max(d.textlength(t, font=f) for t in text.split('\n')) <= 330:
                break
            size -= 2
        lines = text.split('\n')
        step = int(size * 1.3)
        y = H / 2 - step * (len(lines) - 1) / 2.0
        for t in lines:
            d.text((W - 44 if ar else 44, y), t, font=f, fill='white', anchor='rm' if ar else 'lm',
                   direction='rtl' if ar else 'ltr')
            y += step
        g = ImageFont.truetype(fa, 130)
        d.text((128 if ar else W - 128, H / 2), chr(code[glyph]), font=g, fill='white', anchor='mm')
        im.save(os.path.join(CARDS, key + '.jpg'), quality=90, optimize=True)
    print('cards:', len(CARD))


def main():
    os.makedirs(OUT, exist_ok=True)
    made = nodes()
    for name, node in made.items():
        with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(text_of(node))
    print('nodes:', len(made), 'tiles:', sum(len(n['list']) for n in made.values()))
    if len(sys.argv) > 1:
        cards(sys.argv[1])


if __name__ == '__main__':
    main()
