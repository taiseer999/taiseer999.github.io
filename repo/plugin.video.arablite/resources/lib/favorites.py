"""
«قائمتي» في ArabLite: مفضلة محلية للأفلام والمسلسلات (مثل Watchlist)، تُحفظ في favorites.json.
إذا كان Trakt مرتبطًا وخيار المزامنة مفعّلًا: الإضافة والإزالة تُرسلان إلى قائمة المشاهدة في Trakt
(للأعمال التي تملك معرّف IMDb)، وتظهر أعمال قائمة Trakt غير الموجودة هنا في آخر القائمة.

العنصر (item):
  src, stype, id          المصدر ونوع Stremio ومعرّف العمل فيه ("" لعنصر جاء من Trakt)
  mediatype               movie / series
  title, year, imdb, tmdb, poster, fanart, plot, added
"""
import json
import os
import time
from threading import Lock

FILE = "favorites.json"
MAX_ENTRIES = 500

_lock = Lock()


def item_key(item):
    imdb = item.get("imdb") or ""
    if imdb.startswith("tt"):
        return f"imdb|{imdb}"
    return f"{item.get('src') or 'any'}|{item.get('stype') or item.get('mediatype') or 'movie'}|{item.get('id')}"


def _path(ctx):
    return os.path.join(ctx.profile_dir, FILE)


def load(ctx):
    with _lock:
        try:
            with open(_path(ctx), encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}


def _update(ctx, func):
    with _lock:
        try:
            with open(_path(ctx), encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        result = func(data)
        if len(data) > MAX_ENTRIES:
            keep = sorted(data.items(), key=lambda kv: kv[1].get("added", 0), reverse=True)[:MAX_ENTRIES]
            data.clear()
            data.update(keep)
        os.makedirs(ctx.profile_dir, exist_ok=True)
        tmp = _path(ctx) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(tmp, _path(ctx))
        return result


def contains(ctx, item):
    return item_key(item) in load(ctx)


_FIELDS = ("src", "stype", "id", "mediatype", "title", "year", "imdb", "tmdb", "poster", "fanart", "plot")


def normalize(item):
    out = {k: str(item.get(k) or "") for k in _FIELDS}
    if out["mediatype"] not in ("movie", "series"):
        out["mediatype"] = "series" if out["stype"] == "series" else "movie"
    out["stype"] = out["stype"] or out["mediatype"]
    return out


def add(ctx, item, trakt=None):
    record = dict(normalize(item), added=time.time())
    _update(ctx, lambda d: d.__setitem__(item_key(record), record))
    if trakt and trakt.watchlist_enabled():
        trakt.watchlist_change(record, remove=False)
    return record


def remove(ctx, item, trakt=None):
    key = item_key(item)
    _update(ctx, lambda d: d.pop(key, None))
    if trakt and trakt.watchlist_enabled():
        trakt.watchlist_change(item, remove=True)


def toggle(ctx, item, trakt=None):
    """يعيد True إذا أُضيف، False إذا أُزيل."""
    if contains(ctx, item):
        remove(ctx, item, trakt)
        return False
    add(ctx, item, trakt)
    return True


def items(ctx, trakt_items=(), mediatype=""):
    """المحلي (الأحدث إضافة أولًا)، ثم أعمال قائمة Trakt غير الموجودة محليًا."""
    local = sorted(load(ctx).values(), key=lambda i: i.get("added", 0), reverse=True)
    seen = {i.get("imdb") for i in local if (i.get("imdb") or "").startswith("tt")}
    out = local + [i for i in trakt_items if i.get("imdb") and i["imdb"] not in seen]
    if mediatype:
        out = [i for i in out if i.get("mediatype") == mediatype]
    return out
