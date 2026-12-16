"""
واجهة ArabLite الرئيسية: نافذة كاملة بصفحات، تُفتح عند تشغيل الإضافة.
التخطيط مأخوذ من الشاشة الرئيسية لـ BetterPOV (GPL-3.0) ومُكيَّف لمصادر Stremio في ArabLite.

الشريط العلوي (101-107): الرئيسية، أفلام، مسلسلات، قائمتي (107)، بحث، المصادر، الإعدادات.
صفحة «قائمتي»: المفضلة، حلقاتك القادمة، حلقات قيد المشاهدة، أفلام قيد المشاهدة، مسلسلات قيد المشاهدة.
كل صفحة صفوف (301-305) من:
  titles  ملصقات من كتالوج Stremio لأحد المصادر (حتى ثلاثة مصادر)، وفي آخر الصف بطاقة «عرض الكل»
  tiles   بطاقات بأيقونات (المصادر، الأدوات، الإعدادات)
صفوف الرئيسية: الكتالوجات بالتناوب بين المصادر المفعّلة (الأول من كل مصدر، ثم الثاني...).
البطل (Hero): خلفية العمل المحدد وعنوانه وسنته ونوعه وتقييم IMDb ووصفه.

الاختيار:
  فيلم            -> جلب الروابط وتشغيلها فوق النافذة (بلا مغادرة)
  مسلسل           -> اختيار الموسم ثم الحلقة في نافذة حوار، ثم التشغيل فوق النافذة
  ضغطة مطوّلة     -> فتح المواسم كقائمة، الوصف الكامل، فتح المصدر
  بطاقة مجلد      -> تُغلق النافذة وتُفتح قائمة Kodi؛ زر الرجوع منها يعيد فتح هذه الصفحة
  رجوع            -> الصفحة الرئيسية؛ ومن الرئيسية يغادر الإضافة
"""
import json
import os
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from threading import Condition, Lock, Thread

import xbmc
import xbmcgui

from . import favorites, progress, trakt

NAV_IDS = {101: "home", 102: "movies", 103: "series", 107: "mylist", 104: "search", 105: "sources", 106: "settings"}
PAGE_NAV = {v: k for k, v in NAV_IDS.items()}
ROW_IDS = (301, 302, 303, 304, 305)
KIND = {"movie": "فيلم", "series": "مسلسل"}
ROW_MAX = 20  # ملصقات في كل صف
PLACEHOLDERS = 8  # بطاقات رمادية أثناء تحميل الصف
BG_DELAY = 0.15  # ثوانٍ بعد آخر حركة قبل أن تتبع الخلفية العنصر المحدد
PLOT_CHARS = 170
LOADING = "جارٍ التحميل…"
CONTINUE_LABEL = "متابعة المشاهدة"
MYLIST_ROWS = (  # (نوع الصف، العنوان)
    ("favorites", "المفضلة"),
    ("next", "حلقاتك القادمة"),
    ("episodes", "حلقات قيد المشاهدة"),
    ("movies", "أفلام قيد المشاهدة"),
    ("shows", "مسلسلات قيد المشاهدة"),
)
MYLIST_EMPTY = ("قائمتك فارغة الآن. أضف فيلمًا أو مسلسلًا بالضغط المطوّل عليه ثم «إضافة إلى قائمتي»، "
                "وستظهر هنا الأعمال التي تبدأ مشاهدتها.")

CLOSING_ACTIONS = (xbmcgui.ACTION_STOP, xbmcgui.ACTION_PARENT_DIR, xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_NAV_BACK)
CONTEXT_ACTIONS = (xbmcgui.ACTION_CONTEXT_MENU, xbmcgui.ACTION_MOUSE_RIGHT_CLICK, xbmcgui.ACTION_MOUSE_LONG_CLICK)
MOVE_ACTIONS = (xbmcgui.ACTION_MOVE_LEFT, xbmcgui.ACTION_MOVE_RIGHT, xbmcgui.ACTION_MOVE_UP, xbmcgui.ACTION_MOVE_DOWN)

_page_cache = {}  # مفتاح الصفحة -> (الوقت، الصفحة)؛ يبقى بين مرات الفتح مع reuselanguageinvoker
_manifests = {}  # base_url -> (الوقت، manifest): بناء الصفحة لا ينتظر الشبكة بعد أول تحميل
MANIFEST_SECONDS = 21600
_cache_lock = Lock()


class NeedsNetwork(Exception):
    """page_spec(fast=True) يحتاج manifest غير محفوظ في الذاكرة."""

# ---- خصائص مشتركة على نافذة Kodi الرئيسية (10000) -----------------------------------------
_HOME_WIN = xbmcgui.Window(10000)
_P = "arablite.home."


def _gprop(key):
    return _HOME_WIN.getProperty(_P + key)


def _sprop(key, value):
    _HOME_WIN.setProperty(_P + key, value)


def _cprop(key):
    _HOME_WIN.clearProperty(_P + key)


def home_enabled(ctx):
    return ctx.get_bool("home_enabled", True)


# ---- البيانات -------------------------------------------------------------------------------
def _short_plot(text, limit=PLOT_CHARS):
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    cut = text[: limit + 1]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("، "))
    if end >= limit // 2:
        return cut[: end + 1]
    cut = cut[: cut.rfind(" ")] if " " in cut else cut[:limit]
    return cut.rstrip(" ,;:-—،") + "…"


def _sources_sig(sources):
    return "|".join(f"{s['key']}={s['base_url']}={s['name']}" for s in sources)


def _needs_extra(cat):
    """كتالوج يحتاج مُدخلًا إلزاميًا (بحث، تصنيف...) لا يُعرض كصف."""
    for ex in cat.get("extra") or []:
        if isinstance(ex, dict) and ex.get("isRequired"):
            return True
    return bool(cat.get("extraRequired"))


def _media(ctx, name):
    return os.path.join(ctx.addon_path, "resources", "skins", "Default", "media", name)


def _tile(ctx, title, icon, url="", folder=True, desc="", action=""):
    return {"type": "tile", "title": title, "icon": _media(ctx, icon), "url": url,
            "folder": "true" if folder else "false", "plot": desc, "action": action}


def _round_robin(lists, limit):
    out, i = [], 0
    while len(out) < limit and any(i < len(lst) for lst in lists):
        for lst in lists:
            if i < len(lst) and len(out) < limit:
                out.append(lst[i])
        i += 1
    return out


class Data:
    """يجلب ما تحتاجه الصفحات من مصادر Stremio بدوال default.py (api)."""

    def __init__(self, ctx, api):
        self.ctx, self.api = ctx, api
        self._plock, self._plists = Lock(), None

    def sources(self):
        return self.ctx.get_sources()

    def manifest(self, src, fast=False):
        with _cache_lock:
            entry = _manifests.get(src["base_url"])
        if entry and time.time() - entry[0] < MANIFEST_SECONDS:
            return entry[1]
        if fast:
            raise NeedsNetwork()
        manifest = self.api["get_manifest"](self.ctx, src) or {}
        if manifest:
            with _cache_lock:
                _manifests[src["base_url"]] = (time.time(), manifest)
        return manifest

    def manifests(self, sources, fast=False):
        if not sources:
            return []
        if fast:
            return [self.manifest(s, fast=True) for s in sources]
        with ThreadPoolExecutor(max_workers=len(sources)) as pool:
            return list(pool.map(self.manifest, sources))

    def catalogs(self, kind=None, fast=False):
        """[[(src, cat), ...] لكل مصدر] بترتيب الـ manifest، دون كتالوجات البحث/الإلزامية."""
        sources = self.sources()
        per_source = []
        for src, manifest in zip(sources, self.manifests(sources, fast)):
            cats = []
            for cat in manifest.get("catalogs") or []:
                if _needs_extra(cat) or not cat.get("id"):
                    continue
                if kind and cat.get("type", "movie") != kind:
                    continue
                cats.append((src, cat))
            per_source.append(cats)
        return per_source

    def card(self, src, item, default_type, multi):
        item_id, poster = item.get("id"), item.get("poster") or ""
        if not item_id or not poster:
            return None
        stype = item.get("type") or default_type
        mediatype = "series" if stype == "series" else "movie"
        year = self.api["parse_year"](item.get("releaseInfo") or item.get("year") or item.get("released"))
        rating = self.api["parse_rating"](item.get("imdbRating"))
        kind = KIND.get(mediatype, "")
        if multi:
            kind = f"{kind}  ·  {src['name']}"
        plot = " ".join(str(item.get("description") or item.get("overview") or "").split())
        return {
            "type": "title", "mediatype": mediatype, "stype": stype, "id": str(item_id),
            "src": src["key"], "srcname": src["name"], "kind": kind,
            "title": item.get("name") or item.get("title") or "بدون عنوان",
            "year": str(year or ""), "plot": _short_plot(plot), "fullplot": plot,
            "poster": poster, "fanart": item.get("background") or poster,
            "imdb": "%.1f" % rating if rating else "", "imdbid": self.api["imdb_of"](item),
        }

    def entry_card(self, entry, names):
        """بطاقة متابعة المشاهدة من مدخل (محلي أو Trakt)."""
        is_ep = entry.get("episode") not in (None, "")
        pct = float(entry.get("pct") or 0)
        if entry.get("next"):
            status = "الحلقة التالية"
        elif entry.get("position"):
            status = f"متابعة من {progress.fmt_time(entry['position'])}"
        else:
            status = f"متابعة · {pct:.0f}%"
        origin = names.get(entry.get("src")) or ("Trakt" if entry.get("trakt_pid") else "")
        plot = entry.get("plot") or ""
        poster = entry.get("poster") or entry.get("fanart") or self.ctx.icon
        title = (entry.get("show") if is_ep else entry.get("title")) or entry.get("title") or "بدون عنوان"
        epline = ""
        if is_ep:
            epline = f"الموسم {entry.get('season')}  ·  الحلقة {entry.get('episode')}"
            if entry.get("title") and entry.get("title") != title:
                epline += f"  ·  {entry['title']}"
        return {
            "type": "title", "cw": "1", "mediatype": "episode" if is_ep else "movie",
            "title": title, "kind": "  ·  ".join(p for p in (status, origin) if p), "epline": epline,
            "year": str(entry.get("year") or ""), "plot": _short_plot(plot), "fullplot": plot,
            "poster": poster, "fanart": entry.get("fanart") or poster, "imdb": "",
            "pct": "%.1f" % pct if pct and not entry.get("next") else "",
            "position": str(int(entry.get("position") or 0)), "duration": str(int(entry.get("duration") or 0)),
            "entry": json.dumps(entry, ensure_ascii=False), "key": progress.entry_key(entry),
            "pid": entry.get("trakt_pid") or "", "src": entry.get("src") or "",
        }

    def fav_card(self, item, names):
        """بطاقة من «قائمتي» (عنصر محلي له مصدر، أو من قائمة Trakt بلا مصدر)."""
        mediatype = "series" if item.get("mediatype") == "series" else "movie"
        origin = names.get(item.get("src")) or ("Trakt" if item.get("trakt") else "")
        plot = item.get("plot") or ""
        poster = item.get("poster") or item.get("fanart") or self.ctx.icon
        return {
            "type": "title", "fav": "1", "mediatype": mediatype, "stype": item.get("stype") or mediatype,
            "id": item.get("id") or item.get("imdb") or "", "src": item.get("src") or "",
            "srcname": self._src_name(item.get("src")), "kind": "  ·  ".join(p for p in (KIND[mediatype], origin) if p),
            "title": item.get("title") or "بدون عنوان", "year": str(item.get("year") or ""),
            "plot": _short_plot(plot), "fullplot": plot, "poster": poster, "fanart": item.get("fanart") or poster,
            "imdb": "", "imdbid": item.get("imdb") or "", "trakt": "1" if item.get("trakt") else "",
        }

    def show_card(self, record, names):
        """بطاقة مسلسل قيد المشاهدة: اختيارها يفتح المواسم والحلقات."""
        status = self.api["show_status"](record)
        origin = names.get(record.get("src")) or ("Trakt" if record.get("trakt") else "")
        last = record.get("last") or {}
        poster = record.get("poster") or record.get("fanart") or self.ctx.icon
        plot = last.get("plot") or ""
        return {
            "type": "title", "showcard": "1", "mediatype": "series", "stype": record.get("stype") or "series",
            "id": record.get("show_id") or "", "src": record.get("src") or "", "srcname": self._src_name(record.get("src")),
            "kind": "  ·  ".join(p for p in ("مسلسل", origin) if p), "epline": status,
            "title": record.get("show") or "بدون عنوان", "year": str(record.get("year") or ""),
            "plot": _short_plot(plot), "fullplot": plot, "poster": poster, "fanart": record.get("fanart") or poster,
            "imdb": "", "imdbid": record.get("imdb") or "", "key": progress.show_key(record),
            "trakt": "1" if record.get("trakt") else "",
        }

    def _src_name(self, key):
        return next((s["name"] for s in self.sources() if s["key"] == key), "")

    def _names(self):
        sources = self.sources()
        return {s["key"]: s["name"] for s in sources} if len(sources) > 1 else {}

    def _progress_lists(self):
        """قوائم التقدم مرة واحدة لكل تحميل للصفحة (الصفوف الثلاثة تُبنى في خيوط متوازية)."""
        with self._plock:
            if self._plists and time.time() - self._plists[0] < 5:
                return self._plists[1]
            lists = self.api["progress_lists"](self.ctx)
            self._plists = (time.time(), lists)
            return lists

    def mylist_items(self, which):
        names = self._names()
        if which == "favorites":
            return [self.fav_card(i, names) for i in self.api["fav_items"](self.ctx)[:ROW_MAX]]
        if which == "shows":
            return [self.show_card(r, names) for r in self.api["show_records"](self.ctx)]
        return [self.entry_card(e, names) for e in self._progress_lists()[which]]

    def continue_items(self):
        if not self.ctx.get_bool("continue_row", True):
            return []
        names = {s["key"]: s["name"] for s in self.sources()} if len(self.sources()) > 1 else {}
        return [self.entry_card(e, names) for e in self.api["continue_entries"](self.ctx)]

    def catalog_items(self, row, multi):
        src, cat = row["src"], row["cat"]
        cat_type, cat_id = cat.get("type", "movie"), cat.get("id", "")
        q_type, q_id = urllib.parse.quote(cat_type, safe=""), urllib.parse.quote(cat_id, safe="")
        data = self.api["fetch_json"](self.ctx, f"{src['base_url']}/catalog/{q_type}/{q_id}.json",
                                      ttl=self.ctx.get_cache_ttl(), timeout=15)
        metas = (data if isinstance(data, dict) else {}).get("metas") or []
        cards = [c for c in (self.card(src, m, cat_type, multi) for m in metas) if c][:ROW_MAX]
        if cards:
            url = self.ctx.build_url({
                "action": "catalog", "source": src["key"], "type": cat_type, "id": cat_id, "skip": "0",
                "can_skip": "1" if self.api["catalog_supports_extra"](cat, "skip") else "0"})
            cards.append(_tile(self.ctx, "عرض الكل", "forward_arrow_s.png", url, True,
                               f"القائمة الكاملة: {row['label']}"))
        return cards

    def search_items(self, row, multi):
        src, query = row["src"], row["query"]
        q = urllib.parse.quote(query, safe="")
        manifest = self.manifest(src)
        tasks = []
        for cat in manifest.get("catalogs") or []:
            if not self.api["catalog_supports_extra"](cat, "search"):
                continue
            cat_type = cat.get("type", "movie")
            q_type, q_id = urllib.parse.quote(cat_type, safe=""), urllib.parse.quote(cat.get("id", ""), safe="")
            tasks.append((cat_type, f"{src['base_url']}/catalog/{q_type}/{q_id}/search={q}.json"))
        if not tasks:
            return []

        def run(task):
            data = self.api["fetch_json"](self.ctx, task[1], ttl=300, timeout=12)
            return task[0], (data if isinstance(data, dict) else {}).get("metas") or []

        cards, seen = [], set()
        with ThreadPoolExecutor(max_workers=min(4, len(tasks))) as pool:
            for cat_type, metas in pool.map(run, tasks):
                for m in metas:
                    card = self.card(src, m, cat_type, multi)
                    if card and (card["stype"], card["id"]) not in seen:
                        seen.add((card["stype"], card["id"]))
                        cards.append(card)
        return cards[:ROW_MAX]


def _titles_row(src, cat, multi):
    label = cat.get("name") or cat.get("id")
    if multi:
        label = f"{label}  ·  {src['name']}"
    return {"kind": "titles", "label": label, "src": src, "cat": cat}


def _tiles_row(label, tiles):
    return {"kind": "tiles", "label": label, "tiles": tiles}


def page_spec(data, page, query="", fast=False):
    """(العنوان، الوصف، الصفوف) لصفحة. fast: من الذاكرة فقط، وإلا NeedsNetwork."""
    ctx = data.ctx
    sources = data.sources()
    multi = len(sources) > 1
    if page in ("home", "movies", "series"):
        kind = {"movies": "movie", "series": "series"}.get(page)
        lead = [{"kind": "continue", "label": CONTINUE_LABEL}] \
            if page == "home" and ctx.get_bool("continue_row", True) else []
        picked = _round_robin(data.catalogs(kind, fast), len(ROW_IDS) - len(lead))
        rows = lead + [_titles_row(src, cat, multi) for src, cat in picked]
        if page == "home":
            return ("ArabLite", "", rows)
        if page == "movies":
            return ("أفلام", "كتالوجات الأفلام من مصادرك.", rows)
        return ("مسلسلات", "كتالوجات المسلسلات من مصادرك.", rows)
    if page == "mylist":
        rows = [{"kind": "mylist", "which": which, "label": label} for which, label in MYLIST_ROWS]
        return ("قائمتي", MYLIST_EMPTY, rows)
    if page == "search":
        new = _tile(ctx, "بحث جديد", "search_s.png", folder=False, desc="ابحث في جميع المصادر.", action="new_search")
        if not query:
            return ("بحث", "ابحث عن فيلم أو مسلسل في جميع المصادر.", [_tiles_row("بحث", [new])])
        rows = [{"kind": "search", "label": src["name"], "src": src, "query": query} for src in sources[: len(ROW_IDS) - 1]]
        return (f"بحث: {query}", f"نتائج «{query}» في مصادرك.", rows + [_tiles_row("بحث", [new])])
    if page == "sources":
        src_tiles = [_tile(ctx, src["name"], "folder_s.png", ctx.build_url({"action": "source", "source": src["key"]}),
                           True, f"جميع كتالوجات {src['name']} كقائمة.") for src in sources]
        tools = [
            _tile(ctx, "Hub في Arctic Fuse 3", "tv_s.png", ctx.build_url({"action": "af3_menu"}), True,
                  "إنشاء Hub لـ ArabLite في Arctic Fuse 3 أو إزالته."),
            _tile(ctx, "مشغّل TMDb Helper", "movies_s.png", ctx.build_url({"action": "tmdb_player_manage"}), False,
                  "تثبيت مشغّل ArabLite في TMDb Helper أو إزالته."),
            _tile(ctx, "متابعة المشاهدة (قائمة)", "information_s.png", ctx.build_url({"action": "continue"}), True,
                  "قائمة متابعة المشاهدة الكاملة؛ تصلح أيضًا كودجت في AF3."),
            _tile(ctx, "قائمتي (قوائم)", "folder_s.png", ctx.build_url({"action": "mylist"}), True,
                  "المفضلة والحلقات القادمة والأفلام والحلقات والمسلسلات قيد المشاهدة كقوائم؛ تصلح كودجت في AF3."),
        ]
        rows = ([_tiles_row("المصادر", src_tiles)] if src_tiles else []) + [_tiles_row("الأدوات", tools)]
        return ("المصادر", "تصفّح كل مصدر كقائمة، وأدوات AF3 وTMDb Helper.", rows)
    if page == "settings":
        version = ctx.addon.getAddonInfo("version")
        tr = trakt.Trakt(ctx)
        trakt_tile = (_tile(ctx, f"Trakt: {tr.user()}", "tv_s.png", folder=False, action="trakt",
                            desc="الحساب مرتبط: تُسجَّل مشاهداتك ويظهر تقدمك في «متابعة المشاهدة». اضغط للفصل.")
                      if tr.connected() else
                      _tile(ctx, "ربط حساب Trakt", "tv_s.png", folder=False, action="trakt",
                            desc="سجّل الدخول برمز على trakt.tv/activate لمزامنة المشاهدة والتقدم."))
        tiles = [trakt_tile, 
            _tile(ctx, "إعدادات الإضافة", "settings_s.png", folder=False, action="open_settings",
                  desc="المصادر الثلاثة وروابط manifest.json والأداء والتشغيل."),
            _tile(ctx, "تحديث المكتبات", "tools_s.png", folder=False, action="clear_cache",
                  desc="مسح الكاش وإعادة تحميل الكتالوجات من المصادر."),
            _tile(ctx, "القائمة الكلاسيكية", "information_s.png", ctx.build_url({"classic": "1"}), True,
                  "قائمة ArabLite القديمة بلا الواجهة الجديدة."),
        ]
        return ("الإعدادات", f"ArabLite {version}", [_tiles_row("الإعدادات", tiles)])
    return page_spec(data, "home")


def _page_key(data, page, query=""):
    return f"{page}|{query}|{_sources_sig(data.sources())}"


def _cache_seconds(ctx):
    return ctx.get_cache_ttl()


def cached_page(data, page, query=""):
    with _cache_lock:
        entry = _page_cache.get(_page_key(data, page, query))
    if entry and time.time() - entry[0] < _cache_seconds(data.ctx):
        return entry[1]
    return None


def clear_page_cache():
    with _cache_lock:
        _page_cache.clear()


def load_page(data, page, query="", on_row=None):
    """صفوف صفحة، كل صف في خيط؛ on_row(n, label, items) عند جاهزية كل صف."""
    cached = cached_page(data, page, query)
    if cached:
        if on_row:
            for n, (label, items) in enumerate(cached["rows"]):
                on_row(n, label, items)
        return cached
    title, desc, spec = page_spec(data, page, query)
    multi = len(data.sources()) > 1
    rows = [[] for _ in spec]

    def worker(n, row):
        try:
            if row["kind"] == "titles":
                rows[n] = data.catalog_items(row, multi)
            elif row["kind"] == "continue":
                rows[n] = data.continue_items()
            elif row["kind"] == "mylist":
                rows[n] = data.mylist_items(row["which"])
            elif row["kind"] == "search":
                rows[n] = data.search_items(row, multi)
            else:
                rows[n] = row["tiles"]
        except Exception as exc:
            data.ctx.log(f"home row error ({row['label']}): {exc}", xbmc.LOGWARNING)
            rows[n] = []
        if on_row:
            try:
                on_row(n, row["label"], rows[n])
            except Exception:
                pass

    threads = [Thread(target=worker, args=(n, row)) for n, row in enumerate(spec)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    result = {"title": title, "desc": desc, "rows": [(row["label"], items) for row, items in zip(spec, rows)]}
    has_titles = any(items and items[0].get("type") == "title" for items in rows)
    if page not in ("settings", "mylist") and (has_titles or page == "sources" or (page == "search" and not query)):
        with _cache_lock:
            _page_cache[_page_key(data, page, query)] = (time.time(), result)
    return result


# ---- فتح قائمة Kodi بعد إغلاق النافذة (كما في BetterPOV) -----------------------------------
REOPEN_SECONDS = 4


def _open_pending(reload=False):
    """تنفيذ ما سلّمته النافذة عند إغلاقها ('list:<url>' أو 'back' لمغادرة الإضافة) بعد أن ينتهي Kodi
    من إعادة تحميل الجذر تحتها. reload: استُدعيت من إعادة تحميل الجذر نفسها."""
    pending = _gprop("pending")
    if not pending and reload:
        opened, _, at = (_gprop("opened") or "").rpartition("|")
        _cprop("opened")
        try:
            recent = 0 <= time.time() - float(at) < REOPEN_SECONDS
        except ValueError:
            recent = False
        if opened and recent:
            pending = "list:" + opened
    if not pending:
        return
    _cprop("pending")
    for _ in range(30):  # Kodi يتجاهل Container.Update أثناء تحميل مجلد
        if not xbmc.getCondVisibility("Container.IsUpdating"):
            break
        xbmc.sleep(100)
    xbmc.sleep(200)
    if pending == "back":
        xbmc.executebuiltin("Action(Back)")
        return
    url = pending[len("list:"):]
    if reload:
        _cprop("opened")
    else:
        _sprop("opened", f"{url}|{time.time()}")
    xbmc.executebuiltin(f"Container.Update({url})")


def run_home(ctx, api):
    """تُفتح فورًا؛ الصفوف تُحمَّل داخل النافذة (بطاقات رمادية أولًا).
    نافذة كاملة (WindowXML) لا حوار: التشغيل يحدث فوقها ويعود إليها."""
    if _gprop("open") == "true":
        if xbmc.getCondVisibility("Window.IsVisible(arablite_home.xml)"):
            ctx.log("home: already open")
            return
        ctx.log("home: clearing stale open flag (window not visible)", xbmc.LOGWARNING)
        _cprop("open")
    try:
        switching = time.time() - float(_gprop("suppress") or 0) < 5
    except ValueError:
        switching = False
    if switching:
        ctx.log(f"home: root reload after close, pending={_gprop('pending')[:60]!r}")
        return _open_pending(reload=True)
    _sprop("open", "true")
    choice = None
    try:
        window = Home("arablite_home.xml", ctx.addon_path, "Default", "1080i",
                      ctx=ctx, api=api, page=_gprop("page") or "home", query=_gprop("query"))
        try:
            window.doModal()
        finally:
            choice = getattr(window, "choice", None)
            window.stop()
        del window
    finally:
        _cprop("open")
    if not choice:  # مغادرة الإضافة: المرة القادمة تبدأ من الرئيسية
        _sprop("page", "home")
        _sprop("query", "")
        _sprop("pending", "back")
        _sprop("suppress", str(time.time()))
    for _ in range(40):
        if not _gprop("pending"):
            return
        xbmc.sleep(100)
    _open_pending()


class _Debounce:
    """يستدعي func مرة واحدة بعد delay ثانية من آخر poke()، بخيط واحد طوال عمر النافذة."""

    def __init__(self, delay, func):
        self.delay, self.func, self.due, self.stopped, self.thread = delay, func, None, False, None
        self.cond = Condition()

    def poke(self):
        with self.cond:
            if self.stopped:
                return
            self.due = time.time() + self.delay
            if not self.thread:
                self.thread = Thread(target=self._run, daemon=True)
                self.thread.start()
            self.cond.notify()

    def stop(self):
        with self.cond:
            self.stopped = True
            self.cond.notify()

    def _run(self):
        while True:
            with self.cond:
                while not self.stopped and (self.due is None or self.due > time.time()):
                    self.cond.wait(0.5 if self.due is None else max(0.0, self.due - time.time()))
                if self.stopped:
                    return
                self.due = None
            try:
                self.func()
            except Exception:
                pass


class Home(xbmcgui.WindowXML):
    def __init__(self, *args, **kwargs):
        super().__init__()
        self.ctx, self.api = kwargs["ctx"], kwargs["api"]
        self.data = Data(self.ctx, self.api)
        self.page, self.query, self.choice = kwargs.get("page") or "home", kwargs.get("query") or "", None
        self._generation, self._stopped, self._initialized = 0, False, False
        self._bg = _Debounce(BG_DELAY, self._update_bg)
        self._control_cache, self._prop_cache = {}, {}
        self._row_sizes, self._row_items = [0] * len(ROW_IDS), [None] * len(ROW_IDS)
        self._wired = None
        self._prop_lock, self._row_lock = Lock(), Lock()
        self._clicked, self._synthetic_at = False, 0.0
        self._fanart_default = self.ctx.fanart if os.path.exists(self.ctx.fanart) else ""

    # ---- دورة الحياة --------------------------------------------------------------------
    def onInit(self):
        if self._initialized:  # عودة من التشغيل أو حوار: الصفحة والتركيز كما هما
            return self._guard_focus()
        self._initialized = True
        self._prop("home.version", self.ctx.addon.getAddonInfo("version"))
        if not self.data.sources():
            self._prop("home.page", "settings")
            self.show_page("settings")
            xbmcgui.Dialog().notification(self.ctx.addon_name, "أضف رابط manifest.json في الإعدادات",
                                          xbmcgui.NOTIFICATION_WARNING, 4000)
        else:
            self.show_page(self.page, self.query)
        self._guard_focus()

    def stop(self):
        self._stopped = True
        self._bg.stop()

    def _ctl(self, control_id):
        control = self._control_cache.get(control_id)
        if control is None:
            control = self._control_cache[control_id] = self.getControl(control_id)
        return control

    def _prop(self, key, value):
        with self._prop_lock:
            if self._prop_cache.get(key) == value:
                return
            self._prop_cache[key] = value
            self.setProperty(key, value)

    # ---- الصفحات ------------------------------------------------------------------------
    def show_page(self, page, query=""):
        """تعرض الصفحة فورًا: صفوف مخزّنة، أو بطاقات رمادية يستبدلها خيط في الخلفية صفًا صفًا."""
        self._generation += 1
        generation = self._generation
        self._row_items = [None] * len(ROW_IDS)
        self.page, self.query = page, query
        self._prop("home.page", page)
        try:
            title, desc, spec = page_spec(self.data, page, query, fast=True)
        except NeedsNetwork:  # أول فتح: الـ manifest يُجلب في الخيط، وصفّان رماديان حتى ذلك
            title = {"movies": "أفلام", "series": "مسلسلات", "search": "بحث", "mylist": "قائمتي"}.get(page, "ArabLite")
            desc, spec = LOADING, [{"kind": "titles", "label": LOADING}] * 2
        except Exception as exc:
            self.ctx.log(f"home page error: {exc}", xbmc.LOGERROR)
            title, desc, spec = ("ArabLite", "تعذّر تحميل المصادر.", [])
        data = cached_page(self.data, page, query)
        fanart = self._fanart(data) or self._prop_cache.get("home.fanart") or self._fanart_default
        placeholders = [{"type": "placeholder", "title": title, "plot": LOADING, "fanart": fanart}] * PLACEHOLDERS
        if data:
            self._apply_hero(data, fanart)
        else:
            self._set_hero({"title": title, "plot": desc or LOADING, "fanart": fanart})
        for n in range(len(ROW_IDS)):
            row = spec[n] if n < len(spec) else None
            if data:
                items = data["rows"][n][1] if n < len(data["rows"]) else []
            elif row and row["kind"] == "tiles":
                items = row["tiles"]
            elif row:
                items = placeholders
            else:
                items = []
            self._fill_row(n, row["label"] if row else "", items, fanart)
        self._wire_rows(focus=True)
        self._prop("home.bg", self._prop_cache.get("home.fanart", ""))
        self._bg.poke()
        if data:
            self._after_load(page)
        else:
            Thread(target=self._load, args=(page, query, generation, fanart), daemon=True).start()

    def _load(self, page, query, generation, fanart):
        def on_row(n, label, items):
            if generation == self._generation and not self._stopped and n < len(ROW_IDS):
                self._fill_row(n, label, items, fanart, generation=generation)
                self._bg.poke()

        try:
            data = load_page(self.data, page, query, on_row)
        except Exception as exc:
            self.ctx.log(f"home load error: {exc}", xbmc.LOGERROR)
            data = {"title": "ArabLite", "desc": "", "rows": []}
        if generation != self._generation or self._stopped:
            return
        try:
            for n in range(len(data["rows"]), len(ROW_IDS)):  # صفوف رمادية زائدة من أول فتح
                self._fill_row(n, "", [], fanart, generation=generation)
            self._apply_hero(data, self._fanart(data) or fanart)
            self._wire_rows(focus=False)
            self._after_load(page)
        except Exception:
            pass  # أُغلقت النافذة في الأثناء

    def _after_load(self, page):
        if page == "home":
            Thread(target=self.refresh_continue, daemon=True).start()
            Thread(target=self._preload, daemon=True).start()

    def refresh_continue(self):
        """صف متابعة المشاهدة يتغير بعد كل تشغيل، فيُبنى من جديد ولا يُؤخذ من مخزن الصفحة."""
        if self._stopped or self.page != "home" or not self.ctx.get_bool("continue_row", True):
            return
        generation = self._generation
        try:
            items = self.data.continue_items()
        except Exception as exc:
            self.ctx.log(f"continue row error: {exc}", xbmc.LOGWARNING)
            return
        if self._stopped or generation != self._generation:
            return
        fanart = self._prop_cache.get("home.fanart") or self._fanart_default
        self._fill_row(0, CONTINUE_LABEL, items, fanart, generation=generation)
        with _cache_lock:
            cached = _page_cache.get(_page_key(self.data, "home"))
            if cached and cached[1]["rows"]:
                cached[1]["rows"][0] = (CONTINUE_LABEL, items)
        try:
            self._wire_rows(focus=False)
        except Exception:
            pass

    def after_change(self):
        """بعد التشغيل أو تعديل القوائم: تحديث صف المتابعة في الرئيسية، أو صفوف «قائمتي»."""
        if self.page == "home":
            return self.refresh_continue()
        if self.page == "mylist":
            return self.refresh_mylist()

    def refresh_mylist(self):
        if self._stopped or self.page != "mylist":
            return
        generation = self._generation
        try:
            data = load_page(self.data, "mylist")
        except Exception as exc:
            self.ctx.log(f"mylist refresh error: {exc}", xbmc.LOGWARNING)
            return
        if self._stopped or generation != self._generation:
            return
        fanart = self._prop_cache.get("home.fanart") or self._fanart_default
        for n, (label, items) in enumerate(data["rows"][: len(ROW_IDS)]):
            self._fill_row(n, label, items, fanart, generation=generation)
        try:
            self._apply_hero(data, fanart)
            self._wire_rows(focus=False)
        except Exception:
            pass

    def _preload(self):
        """الأفلام والمسلسلات تُحمَّل في الخلفية أثناء عرض الرئيسية، فيصبح التنقل فوريًا."""
        for page in ("movies", "series"):
            if self._stopped:
                return
            if not cached_page(self.data, page):
                load_page(self.data, page)

    def _fanart(self, data):
        for _, items in (data or {}).get("rows", []):
            for i in items:
                if i.get("type") == "title":
                    return i["fanart"]
        return ""

    def _apply_hero(self, data, fanart):
        if self.page == "mylist":
            first = next((i for _, items in data["rows"] for i in items if i.get("type") == "title"), None)
            return self._set_hero(first or {"title": "قائمتي", "plot": MYLIST_EMPTY, "fanart": fanart})
        if self.page != "home":
            return self._set_hero({"title": data["title"], "plot": data["desc"], "fanart": fanart})
        for _, items in data["rows"]:
            first = next((i for i in items if i.get("type") == "title"), None)
            if first:
                return self._set_hero(first)
        self._set_hero({"title": "تعذّر تحميل العناوين الآن", "fanart": fanart,
                        "plot": "تحقق من الاتصال بالإنترنت ومن روابط المصادر في الإعدادات. البحث والمصادر والإعدادات ما زالت تعمل."})

    def _set_hero(self, hero):
        for key in ("title", "year", "kind", "epline", "plot", "imdb", "rt", "rt_color", "fanart", "clearlogo", "reason"):
            self._prop(f"home.{key}", hero.get(key, ""))

    def _filled_rows(self):
        return [cid for n, cid in enumerate(ROW_IDS) if self._prop_cache.get(f"home.row{n + 1}")]

    def _fill_row(self, n, label, items, fanart, generation=None):
        with self._row_lock:
            if generation is not None and generation != self._generation:
                return
            control = self._ctl(ROW_IDS[n])
            self._prop(f"home.row{n + 1}", label if items else "")
            self._prop(f"home.row{n + 1}kind", "")
            if not items and not self._row_sizes[n]:
                return
            if items and self._row_items[n] == (fanart, items):
                return
            control.reset()
            self._row_sizes[n], self._row_items[n] = 0, None
            if not items:
                return
            control.addItems([self._listitem(i, fanart) for i in items])
            control.selectItem(0)
            self._row_sizes[n], self._row_items[n] = len(items), (fanart, items)

    def _wire_rows(self, focus):
        """أعلى/أسفل بين الصفوف التي فيها عناصر فقط."""
        filled, nav_id = self._filled_rows(), PAGE_NAV.get(self.page, 101)
        if self._wired != (nav_id, filled):
            self._wired = (nav_id, filled)
            controls, nav = [self._ctl(cid) for cid in filled], self._ctl(nav_id)
            for k, control in enumerate(controls):
                control.controlUp(controls[k - 1] if k else nav)
                control.controlDown(controls[k + 1] if k + 1 < len(controls) else control)
            for button in NAV_IDS:
                self._ctl(button).controlDown(controls[0] if controls else self._ctl(button))
        focused = None if focus else self.getFocusId()
        if focus or (focused in ROW_IDS and focused not in filled):
            self.setFocusId(filled[0] if filled else nav_id)
            self._bg.poke()

    def _guard_focus(self):
        """بعد عودة من التشغيل قد يفقد Kodi التركيز؛ يُعاد ضبطه لمدة 1.5 ثانية في الخلفية."""
        focusable = "Control.HasFocus(%s)" % ") | Control.HasFocus(".join(str(i) for i in (*NAV_IDS, *ROW_IDS))

        def run():
            for _ in range(15):
                time.sleep(0.1)
                if self._stopped:
                    return
                if not xbmc.getCondVisibility(focusable):
                    filled = self._filled_rows()
                    self.setFocusId(filled[0] if filled else PAGE_NAV.get(self.page, 101))
                    self._bg.poke()

        Thread(target=run, daemon=True).start()

    def _update_bg(self):
        if self._stopped:
            return
        fanart, focus = "", self.getFocusId()
        if focus in ROW_IDS:
            # 2.5.3: من بياناتنا لا من ListItem. هذا الخيط الخلفي كان يقرأ getSelectedItem().getProperty()
            # بينما يفرّغ _fill_row الصف نفسه (control.reset() بعد العودة من التشغيل)، فيقرأ Kodi عنصرًا
            # محذوفًا: SIGSEGV في CGUIListItem::GetProperty (crash log 2026-12-14 20:59).
            n = ROW_IDS.index(focus)
            with self._row_lock:
                row = self._row_items[n]
                pos = self._ctl(focus).getSelectedPosition() if row else -1
                if row and 0 <= pos < len(row[1]):
                    fanart = row[1][pos].get("fanart") or row[0]
        self._prop("home.bg", fanart or self._prop_cache.get("home.fanart", ""))

    def _listitem(self, item, fanart):
        listitem = xbmcgui.ListItem(item["title"], offscreen=True)
        if item["type"] == "title":
            listitem.setArt({"poster": item["poster"], "thumb": item["poster"], "fanart": item["fanart"]})
        elif item["type"] == "tile":
            listitem.setArt({"icon": item["icon"], "thumb": item["icon"]})
        props = {k: v for k, v in item.items() if k not in ("poster", "icon")}
        props.setdefault("fanart", fanart)
        listitem.setProperties(props)
        if item.get("pct"):  # شريط التقدم تحت الملصق (ListItem.PercentPlayed)
            tag = listitem.getVideoInfoTag()
            position, duration = float(item.get("position") or 0), float(item.get("duration") or 0)
            if position and duration:
                tag.setResumePoint(position, duration)
            else:
                tag.setResumePoint(float(item["pct"]), 100.0)
        return listitem

    # ---- التشغيل --------------------------------------------------------------------------
    def _busy(self, on):
        xbmc.executebuiltin("ActivateWindow(busydialognocancel)" if on else "Dialog.Close(busydialognocancel)")

    def _source(self, key):
        src = self.ctx.resolve_source(key)
        if not src:
            xbmcgui.Dialog().notification(self.ctx.addon_name, "المصدر غير مفعّل أو غير موجود",
                                          xbmcgui.NOTIFICATION_WARNING, 3000)
        return src

    def play_entry(self, entry, resume=None):
        """تشغيل فوق النافذة: سؤال الاستئناف، جلب الروابط في هذا المفسّر، الاختيار، ثم مراقبة التشغيل
        في خيط (حفظ الموضع + Trakt + الحلقة التالية)، ويُحدَّث صف متابعة المشاهدة عند التوقف."""
        if resume is None:
            if entry.get("next"):
                resume = 0
            elif entry.get("position") or entry.get("pct"):
                resume = self.api["ask_resume"](int(entry.get("position") or 0), float(entry.get("pct") or 0))
            else:
                seconds, pct = self.api["saved_resume"](self.ctx, entry)
                resume = self.api["ask_resume"](seconds, pct)
            if resume is None:
                return
        self._busy(True)
        try:
            collected = self.api["streams_for_entry"](self.ctx, entry, progress_bg=False)
        except Exception as exc:
            self.ctx.log(f"home play error: {exc}", xbmc.LOGERROR)
            collected = []
        finally:
            self._busy(False)
        if not collected:
            xbmcgui.Dialog().notification(self.ctx.addon_name, "لا توجد روابط تشغيل مباشرة متاحة لهذا العمل",
                                          xbmcgui.NOTIFICATION_WARNING, 3500)
            return
        picked = self.api["choose_stream"](self.ctx, collected, f"اختر الرابط — {entry.get('show') or entry.get('title')}")
        if not picked:
            return
        _, stream, url = picked
        previous = progress._current_file(xbmc.Player())  # 2.5.3: المراقب ينتظر الملف الجديد لا السابق
        xbmc.Player().play(url, self.api["make_play_item"](url, stream, entry))
        self._guard_focus()
        tr = trakt.Trakt(self.ctx)
        Thread(target=progress.watch, kwargs={
            "ctx": self.ctx, "entry": entry,
            "resume_seconds": resume if resume > 0 else 0, "resume_pct": -resume if resume < 0 else 0.0,
            "trakt": tr if tr.scrobble_enabled() else None, "fetch_json": self.api["fetch_json"],
            "src": self.ctx.resolve_source(entry["src"]) if entry.get("src") else None,
            "on_done": self.after_change, "url": url, "previous": previous,
        }).start()  # ليس daemon: يكمل حفظ الموضع حتى لو أُغلقت النافذة أثناء التشغيل

    def _entry_from_item(self, listitem, **extra):
        entry = {
            "src": listitem.getProperty("src"), "stype": listitem.getProperty("stype") or "movie",
            "id": listitem.getProperty("id"), "show_id": "", "show": "",
            "imdb": listitem.getProperty("imdbid"), "tmdb": "", "year": listitem.getProperty("year"),
            "title": listitem.getProperty("title"), "season": "", "episode": "",
            "poster": listitem.getArt("poster"), "fanart": listitem.getProperty("fanart"),
            "plot": listitem.getProperty("fullplot"),
        }
        entry.update(extra)
        return entry

    def play_title(self, listitem):
        if listitem.getProperty("cw") == "1":
            try:
                return self.play_entry(json.loads(listitem.getProperty("entry")))
            except ValueError:
                return
        if not listitem.getProperty("src") and (listitem.getProperty("fav") or listitem.getProperty("showcard")):
            # من Trakt بلا مصدر: الفيلم يُبحث عنه بمعرّف IMDb في كل المصادر، والمسلسل بالاسم
            if listitem.getProperty("mediatype") == "series":
                return self.show_page("search", listitem.getProperty("title"))
            return self.play_entry(self._entry_from_item(listitem, stype="movie"))
        src = self._source(listitem.getProperty("src"))
        if not src:
            return
        if listitem.getProperty("mediatype") == "series":
            return self.pick_episode(src, listitem)
        self.play_entry(self._entry_from_item(listitem))

    def pick_episode(self, src, listitem):
        """المواسم ثم الحلقات في نوافذ اختيار؛ الرجوع من الحلقات يعيد إلى المواسم."""
        stype, item_id, show = listitem.getProperty("stype") or "series", listitem.getProperty("id"), listitem.getProperty("title")
        q_type, q_id = urllib.parse.quote(stype, safe=""), urllib.parse.quote(item_id, safe="")
        self._busy(True)
        try:
            data = self.api["fetch_json"](self.ctx, f"{src['base_url']}/meta/{q_type}/{q_id}.json", ttl=3600, timeout=20)
        finally:
            self._busy(False)
        meta = (data if isinstance(data, dict) else {}).get("meta") or {}
        videos = meta.get("videos") or []
        if not videos:  # بلا حلقات: يُشغَّل كعمل واحد
            return self.play_entry(self._entry_from_item(listitem))
        imdb = listitem.getProperty("imdbid") or self.api["imdb_of"](meta, item_id)
        seasons = {}
        for v in videos:
            try:
                s_num = int(v.get("season", 1))
            except (TypeError, ValueError):
                s_num = 1
            seasons.setdefault(s_num, []).append(v)
        order = sorted(seasons, key=lambda s: (s == 0, s))  # الحلقات الخاصة في الآخر
        saved = {e.get("id"): e for e in progress.load(self.ctx).values() if e.get("src") == src["key"]}
        poster = listitem.getArt("poster")
        dialog = xbmcgui.Dialog()
        while True:
            if len(order) == 1:
                season = order[0]
            else:
                labels = ["حلقات خاصة" if s == 0 else f"الموسم {s}" for s in order]
                pick = dialog.select(show, labels)
                if pick < 0:
                    return
                season = order[pick]

            def ep_num(v):
                try:
                    return int(v.get("episode", 0))
                except (TypeError, ValueError):
                    return 0

            episodes = [v for v in sorted(seasons[season], key=ep_num) if v.get("id")]
            items = []
            for v in episodes:
                num = ep_num(v)
                name = v.get("title") or v.get("name") or f"الحلقة {num}"
                label = f"{num}. {name}" if num and not str(name).startswith(str(num)) else name
                mark = saved.get(v["id"])
                if mark and mark.get("position") and not mark.get("next"):
                    label += f"  [COLOR FFE6B84C]({progress.fmt_time(mark['position'])})[/COLOR]"
                li = xbmcgui.ListItem(label, offscreen=True)
                li.setArt({"thumb": v.get("thumbnail") or poster, "icon": v.get("thumbnail") or poster})
                li.setLabel2(_short_plot(v.get("overview") or "", 90))
                items.append(li)
            heading = show if season == 0 or len(order) == 1 else f"{show}  ·  الموسم {season}"
            pick = dialog.select(heading, items, useDetails=True)
            if pick < 0:
                if len(order) == 1:
                    return
                continue
            v = episodes[pick]
            name = v.get("title") or v.get("name") or f"الحلقة {ep_num(v)}"
            return self.play_entry(self._entry_from_item(
                listitem, stype=meta.get("type") or stype, id=v["id"], show_id=item_id, show=show, imdb=imdb,
                title=name, season=season, episode=ep_num(v),
                plot=v.get("overview") or meta.get("description") or ""))

    # ---- القوائم والأدوات -----------------------------------------------------------------
    def open_list(self, url):
        """قائمة Kodi (عرض الكل، مصدر، AF3...): تُغلق النافذة وتُفتح القائمة في نافذة الفيديو تحتها؛
        الرجوع منها يعيد تشغيل الجذر فيفتح هذه الصفحة من جديد (انظر run_home و _open_pending)."""
        _sprop("page", self.page)
        _sprop("query", self.query)
        _sprop("pending", "list:" + url)
        _sprop("suppress", str(time.time()))
        self.choice = ("list", url)
        self.close()

    def ask_search(self):
        query = xbmcgui.Dialog().input("ابحث في جميع المصادر", defaultt=self.query if self.page == "search" else "")
        if query and query.strip():
            self.show_page("search", query.strip())
        elif self.page != "search":
            self.show_page("search", "")

    def open_settings(self):
        before = _sources_sig(self.data.sources())
        self.ctx.addon.openSettings()  # يعيد بعد إغلاق الحوار
        import xbmcaddon
        self.ctx.addon = xbmcaddon.Addon()  # قراءة القيم الجديدة
        clear_page_cache()  # المصادر أو صف المتابعة أو Trakt ربما تغيّرت
        if _sources_sig(self.data.sources()) != before:
            xbmcgui.Dialog().notification(self.ctx.addon_name, "تم تحديث المصادر", xbmcgui.NOTIFICATION_INFO, 2000)
        self.show_page(self.page, self.query)
        self._guard_focus()

    def clear_cache(self):
        removed = 0
        if os.path.isdir(self.ctx.cache_dir):
            for fname in os.listdir(self.ctx.cache_dir):
                try:
                    os.remove(os.path.join(self.ctx.cache_dir, fname))
                    removed += 1
                except Exception:
                    pass
        clear_page_cache()
        xbmcgui.Dialog().notification(self.ctx.addon_name, f"تم مسح الكاش ({removed} ملف)", xbmcgui.NOTIFICATION_INFO, 2500)

    def continue_menu(self, listitem):
        try:
            entry = json.loads(listitem.getProperty("entry"))
        except ValueError:
            return
        entries = [("play", "تشغيل"), ("remove", "إزالة من متابعة المشاهدة")]
        if entry.get("src") and entry.get("show_id"):
            entries.append(("list", "فتح المواسم كقائمة"))
        if entry.get("plot"):
            entries.append(("plot", "الوصف الكامل"))
        choice = xbmcgui.Dialog().contextmenu([label for _, label in entries])
        if not isinstance(choice, int) or not 0 <= choice < len(entries):
            return
        action = entries[choice][0]
        if action == "play":
            return self.play_entry(entry)
        if action == "remove":
            progress.remove(self.ctx, listitem.getProperty("key"))
            trakt.Trakt(self.ctx).remove_playback(listitem.getProperty("pid"))
            return self.after_change()
        if action == "plot":
            return xbmcgui.Dialog().textviewer(listitem.getProperty("title"), entry["plot"])
        if action == "list":
            return self.open_list(self.ctx.build_url({
                "action": "series", "source": entry["src"], "type": entry.get("stype") or "series",
                "id": entry["show_id"], "title": entry.get("show") or ""}))

    def trakt_toggle(self):
        tr = trakt.Trakt(self.ctx)
        changed = tr.revoke() if tr.connected() else tr.authorize()
        if changed:
            clear_page_cache()
            self.show_page("settings")
        self._guard_focus()

    def _fav_item(self, listitem):
        return {
            "src": listitem.getProperty("src"), "stype": listitem.getProperty("stype"), "id": listitem.getProperty("id"),
            "mediatype": listitem.getProperty("mediatype"), "title": listitem.getProperty("title"),
            "year": listitem.getProperty("year"), "imdb": listitem.getProperty("imdbid"),
            "poster": listitem.getArt("poster"), "fanart": listitem.getProperty("fanart"),
            "plot": listitem.getProperty("fullplot"),
        }

    def toggle_favorite(self, listitem, remove=None):
        item = self._fav_item(listitem)
        tr = trakt.Trakt(self.ctx)
        if remove is None:
            remove = favorites.contains(self.ctx, item) or listitem.getProperty("trakt") == "1" and listitem.getProperty("fav") == "1"
        if remove:
            favorites.remove(self.ctx, item, tr)
        else:
            favorites.add(self.ctx, item, tr)
        xbmcgui.Dialog().notification(self.ctx.addon_name,
                                      f"{'أُزيل من' if remove else 'أُضيف إلى'} قائمتي: {item['title']}",
                                      xbmcgui.NOTIFICATION_INFO, 2500)
        if self.page == "mylist":
            self.refresh_mylist()

    def title_menu(self, listitem):
        if listitem.getProperty("cw") == "1":
            return self.continue_menu(listitem)
        series = listitem.getProperty("mediatype") == "series"
        has_src = bool(listitem.getProperty("src"))
        entries = []
        if series:
            entries.append(("play", "اختيار الحلقة" if has_src else "بحث عن المسلسل في المصادر"))
            if has_src:
                entries.append(("list", "فتح المواسم كقائمة"))
        else:
            entries.append(("play", "تشغيل"))
        in_list = favorites.contains(self.ctx, self._fav_item(listitem)) or \
            (listitem.getProperty("fav") == "1" and listitem.getProperty("trakt") == "1")
        entries.append(("fav", "إزالة من قائمتي" if in_list else "إضافة إلى قائمتي"))
        if listitem.getProperty("showcard") == "1" and listitem.getProperty("trakt") != "1":
            entries.append(("unshow", "إزالة من المسلسلات قيد المشاهدة"))
        if listitem.getProperty("fullplot"):
            entries.append(("plot", "الوصف الكامل"))
        if has_src and listitem.getProperty("srcname"):
            entries.append(("source", f"فتح المصدر ({listitem.getProperty('srcname')})"))
        choice = xbmcgui.Dialog().contextmenu([label for _, label in entries])
        if not isinstance(choice, int) or not 0 <= choice < len(entries):
            return
        action = entries[choice][0]
        if action == "play":
            return self.play_title(listitem)
        if action == "fav":
            return self.toggle_favorite(listitem, remove=in_list)
        if action == "unshow":
            progress.remove_show(self.ctx, listitem.getProperty("key"))
            return self.after_change()
        if action == "plot":
            return xbmcgui.Dialog().textviewer(listitem.getProperty("title"), listitem.getProperty("fullplot"))
        if action == "list":
            return self.open_list(self.ctx.build_url({
                "action": "series", "source": listitem.getProperty("src"), "type": listitem.getProperty("stype") or "series",
                "id": listitem.getProperty("id"), "title": listitem.getProperty("title")}))
        if action == "source":
            return self.open_list(self.ctx.build_url({"action": "source", "source": listitem.getProperty("src")}))

    # ---- الإدخال ----------------------------------------------------------------------------
    def onClick(self, control_id):
        self._clicked = True
        if time.monotonic() - self._synthetic_at < 1.0:
            return  # عولجت هذه الضغطة في onAction
        self._click(control_id)

    def _click(self, control_id):
        if control_id in NAV_IDS:
            page = NAV_IDS[control_id]
            if page == "search":
                return self.ask_search()
            return self.show_page(page)
        if control_id not in ROW_IDS:
            return
        listitem = self._ctl(control_id).getSelectedItem()
        if not listitem or listitem.getProperty("type") == "placeholder":
            return
        if listitem.getProperty("type") == "title":
            return self.play_title(listitem)
        action, url = listitem.getProperty("action"), listitem.getProperty("url")
        if action == "new_search":
            return self.ask_search()
        if action == "open_settings":
            return self.open_settings()
        if action == "clear_cache":
            return self.clear_cache()
        if action == "trakt":
            return self.trakt_toggle()
        if not url:
            return
        if listitem.getProperty("folder") == "true":
            return self.open_list(url)
        xbmc.executebuiltin(f"RunPlugin({url})")  # إجراءات بلا قائمة تعمل فوق النافذة

    def onAction(self, action):
        action_id = action.getId()
        if action_id in CLOSING_ACTIONS:
            if self.page != "home":
                return self.show_page("home")
            if not self.ctx.get_bool("confirm_exit", True) or xbmcgui.Dialog().yesno(
                    self.ctx.addon_name, "هل تريد الخروج من الإضافة؟", nolabel="لا", yeslabel="نعم"):
                self.choice = None
                self.close()
            else:
                self._guard_focus()
        elif action_id in CONTEXT_ACTIONS and self.getFocusId() in ROW_IDS:
            focus = self.getFocusId()
            listitem = self._ctl(focus).getSelectedItem()
            if listitem and listitem.getProperty("type") == "title":
                return self.title_menu(listitem)
            self._click(focus)
        elif action_id == xbmcgui.ACTION_SELECT_ITEM:
            # أحيانًا تصل أول ضغطة اختيار كـ onAction دون onClick؛ عندها تُنفَّذ هنا
            clicked, self._clicked = self._clicked, False
            focus = self.getFocusId()
            if not clicked and (focus in ROW_IDS or focus in NAV_IDS):
                self._synthetic_at = time.monotonic()
                self._click(focus)
        else:
            self._bg.poke()
