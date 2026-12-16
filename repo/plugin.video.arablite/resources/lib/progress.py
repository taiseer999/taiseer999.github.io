"""
متابعة المشاهدة في ArabLite: حفظ موضع التوقف محليًا لكل عمل (يعمل مع كل المصادر)،
ودمج التقدم المحفوظ في Trakt، ومراقبة التشغيل لتسجيل الموضع وإرسال scrobble.

المدخل (entry):
  src, stype, id          المصدر ونوع Stremio ومعرّف البث (للحلقة: معرّف الحلقة)
  show_id, show           للمسلسل: معرّفه واسمه؛ season, episode
  imdb, tmdb, title, year, poster, fanart, plot
  position, duration, pct, updated, next (الحلقة التالية), trakt_pid
مدخل بلا src (من Trakt أو TMDb Helper) يُشغَّل بالبحث في كل المصادر بمعرّف IMDb ثم بالاسم.
"""
import json
import os
import time
import urllib.parse
from threading import Lock

import xbmc

FILE = "progress.json"
SHOWS_FILE = "shows.json"  # المسلسلات قيد المشاهدة: آخر حلقة شوهدت لكل مسلسل
SHOWS_MAX = 60
RECHECK_SECONDS = 6 * 3600  # إعادة فحص المسلسل المُلحَق به (بانتظار حلقة جديدة)
MAX_ENTRIES = 60
MIN_SECONDS = 60  # أقل من دقيقة: لا يُحفظ (بداية عابرة)
MIN_TOTAL = 120  # مقطع أقصر من دقيقتين (رسالة خطأ أو مقطع بديل من المصدر) لا يُعدّ مشاهدة
DONE_PCT = 90.0  # من هنا يُعدّ العمل منتهيًا
RESUME_MIN = 30  # لا يُعرض الاستئناف قبل 30 ثانية
ROW_MAX = 20

_lock = Lock()


def entry_key(entry):
    base = entry.get("src") or "any"
    if entry.get("show_id"):
        return f"{base}|show|{entry['show_id']}"
    return f"{base}|{entry.get('stype') or 'movie'}|{entry.get('id')}"


def imdb_key(entry):
    imdb = entry.get("imdb") or ""
    return imdb if imdb.startswith("tt") else ""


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


def _write(ctx, data):
    if len(data) > MAX_ENTRIES:
        keep = sorted(data.items(), key=lambda kv: kv[1].get("updated", 0), reverse=True)[:MAX_ENTRIES]
        data = dict(keep)
    os.makedirs(ctx.profile_dir, exist_ok=True)
    tmp = _path(ctx) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    os.replace(tmp, _path(ctx))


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
        _write(ctx, data)
        return result


def save_position(ctx, entry, position, duration):
    """يعيد 'done' إذا انتهى العمل (≥ 90%)، 'saved' إذا حُفظ الموضع، '' إذا كانت البداية قصيرة."""
    pct = (position * 100.0 / duration) if duration else 0.0
    key = entry_key(entry)
    if duration and duration < MIN_TOTAL:
        # 2.5.3: مقطع من 15 ثانية بدل الحلقة (kodi.log 2026-12-14: «الحلقة 1 0:14/0:15 -> done») كان
        # يُسجَّل حلقةً منتهية فتُحذف من المتابعة وتُضاف الحلقة التالية؛ لا يُحتسب.
        return ""
    if pct >= DONE_PCT:
        _update(ctx, lambda d: d.pop(key, None))
        return "done"
    if position < MIN_SECONDS:
        return ""
    record = dict(entry, position=int(position), duration=int(duration), pct=round(pct, 1),
                  updated=time.time(), next=False)
    _update(ctx, lambda d: d.__setitem__(key, record))
    return "saved"


def add_next(ctx, entry):
    record = dict(entry, position=0, duration=0, pct=0.0, updated=time.time(), next=True, trakt_pid="")
    _update(ctx, lambda d: d.__setitem__(entry_key(record), record))


def remove(ctx, key):
    _update(ctx, lambda d: d.pop(key, None))


def find_resume(ctx, src_key, stream_id):
    """موضع الاستئناف المحفوظ لهذا البث بالذات (بالثواني)، أو 0."""
    for entry in load(ctx).values():
        if entry.get("src") == src_key and entry.get("id") == stream_id and not entry.get("next"):
            pos = int(entry.get("position") or 0)
            return pos if pos >= RESUME_MIN else 0
    return 0


def merged_all(ctx, trakt_entries=()):
    """المحلي أولًا، ثم ما في Trakt ولم يُشاهد هنا؛ الأحدث أولًا (بلا حد)."""
    local = list(load(ctx).values())
    seen = {imdb_key(e) for e in local if imdb_key(e)}
    out = local + [e for e in trakt_entries if imdb_key(e) and imdb_key(e) not in seen]
    out.sort(key=lambda e: e.get("updated", 0), reverse=True)
    return out


def merged(ctx, trakt_entries=()):
    return merged_all(ctx, trakt_entries)[:ROW_MAX]


def is_episode(entry):
    return entry.get("episode") not in (None, "")


def split(entries, limit=ROW_MAX):
    """{'movies', 'episodes', 'next'}: أفلام متوقفة، حلقات متوقفة، الحلقات التالية."""
    out = {"movies": [], "episodes": [], "next": []}
    for e in entries:
        if e.get("next"):
            out["next"].append(e)
        elif is_episode(e):
            out["episodes"].append(e)
        else:
            out["movies"].append(e)
    return {k: v[:limit] for k, v in out.items()}


# ---- المسلسلات قيد المشاهدة -------------------------------------------------------------
def show_key(entry):
    return f"{entry.get('src') or 'any'}|{entry.get('show_id')}"


def _shows_path(ctx):
    return os.path.join(ctx.profile_dir, SHOWS_FILE)


def load_shows(ctx):
    with _lock:
        try:
            with open(_shows_path(ctx), encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}


def _update_shows(ctx, func):
    with _lock:
        try:
            with open(_shows_path(ctx), encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        result = func(data)
        if len(data) > SHOWS_MAX:
            keep = sorted(data.items(), key=lambda kv: kv[1].get("updated", 0), reverse=True)[:SHOWS_MAX]
            data.clear()
            data.update(keep)
        os.makedirs(ctx.profile_dir, exist_ok=True)
        tmp = _shows_path(ctx) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False)
        os.replace(tmp, _shows_path(ctx))
        return result


_LAST_FIELDS = ("src", "stype", "id", "show_id", "show", "imdb", "tmdb", "year", "title", "season", "episode",
                "poster", "fanart", "plot")


def record_show(ctx, entry, caught_up=False):
    """يسجّل آخر حلقة شوهدت من المسلسل. caught_up: انتهت ولا حلقة بعدها (بانتظار الجديد)."""
    if not (entry.get("show_id") and is_episode(entry)):
        return
    last = {k: entry.get(k, "") for k in _LAST_FIELDS}
    now = time.time()
    record = {"src": entry.get("src") or "", "stype": entry.get("stype") or "series", "show_id": entry["show_id"],
              "show": entry.get("show") or "", "imdb": entry.get("imdb") or "", "tmdb": entry.get("tmdb") or "",
              "year": entry.get("year") or "", "poster": entry.get("poster") or "", "fanart": entry.get("fanart") or "",
              "last": last, "updated": now, "caught_up": bool(caught_up), "checked": now if caught_up else 0}
    _update_shows(ctx, lambda d: d.__setitem__(show_key(entry), record))


def remove_show(ctx, key):
    """يزيل المسلسل من القائمة ومن متابعة المشاهدة (حلقته المتوقفة أو التالية)."""
    record = _update_shows(ctx, lambda d: d.pop(key, None))
    src, _, show_id = key.partition("|")
    _update(ctx, lambda d: d.pop(f"{src}|show|{show_id}", None))
    return record


def shows(ctx, trakt_entries=(), limit=ROW_MAX):
    """سجلات المسلسلات: المحلية، ثم مسلسلات Trakt المتوقفة غير الموجودة هنا؛ الأحدث أولًا."""
    local = list(load_shows(ctx).values())
    seen = {r.get("imdb") for r in local if (r.get("imdb") or "").startswith("tt")}
    for e in trakt_entries:
        imdb = imdb_key(e)
        if is_episode(e) and imdb and imdb not in seen:
            seen.add(imdb)
            local.append({"src": "", "stype": "series", "show_id": e.get("show_id") or imdb, "show": e.get("show") or "",
                          "imdb": imdb, "tmdb": e.get("tmdb") or "", "year": e.get("year") or "",
                          "poster": e.get("poster") or "", "fanart": e.get("fanart") or "",
                          "last": {k: e.get(k, "") for k in _LAST_FIELDS}, "updated": e.get("updated", 0),
                          "caught_up": False, "trakt": True})
    local.sort(key=lambda r: r.get("updated", 0), reverse=True)
    return local[:limit]


def refresh_up_next(ctx, fetch_json, resolve_source, max_checks=8):
    """للمسلسلات التي وصلت لآخر حلقة متاحة: فحص المصدر (كل 6 ساعات) عن حلقة جديدة، وإضافتها
    إلى «حلقاتك القادمة». يعيد عدد الحلقات المضافة."""
    now = time.time()
    due = [(k, r) for k, r in load_shows(ctx).items()
           if r.get("caught_up") and r.get("src") and now - float(r.get("checked") or 0) > RECHECK_SECONDS]
    added = 0
    for key, record in sorted(due, key=lambda kv: kv[1].get("updated", 0), reverse=True)[:max_checks]:
        src = resolve_source(record["src"])
        nxt = None
        if src:
            try:
                nxt = next_episode(ctx, fetch_json, src, dict(record.get("last") or {}))
            except Exception as exc:
                ctx.log(f"up next check failed ({record.get('show')}): {exc}", xbmc.LOGWARNING)

        def mark(d, key=key, found=bool(nxt)):
            if key in d:
                d[key]["checked"] = now
                if found:
                    d[key]["caught_up"] = False
        _update_shows(ctx, mark)
        if nxt:
            add_next(ctx, nxt)
            added += 1
    return added


def fmt_time(seconds):
    seconds = int(seconds or 0)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def next_episode(ctx, fetch_json, src, entry):
    """الحلقة التالية من meta المصدر (مخزّن ساعة)، أو None."""
    if not (src and entry.get("show_id")):
        return None
    stype = entry.get("stype") or "series"
    q_type, q_id = urllib.parse.quote(stype, safe=""), urllib.parse.quote(entry["show_id"], safe="")
    data = fetch_json(ctx, f"{src['base_url']}/meta/{q_type}/{q_id}.json", ttl=3600, timeout=15)
    meta = (data if isinstance(data, dict) else {}).get("meta") or {}

    def num(v, k):
        try:
            return int(v.get(k, 0))
        except (TypeError, ValueError):
            return 0

    videos = sorted((v for v in meta.get("videos") or [] if v.get("id") and num(v, "season") > 0),
                    key=lambda v: (num(v, "season"), num(v, "episode")))
    ids = [v["id"] for v in videos]
    if entry.get("id") in ids:
        idx = ids.index(entry["id"]) + 1
    else:
        cur = (int(entry.get("season") or 0), int(entry.get("episode") or 0))
        idx = next((i for i, v in enumerate(videos) if (num(v, "season"), num(v, "episode")) > cur), len(videos))
    if idx >= len(videos):
        return None
    v = videos[idx]
    return dict(entry, id=v["id"], season=num(v, "season"), episode=num(v, "episode"),
                title=v.get("title") or v.get("name") or f"الحلقة {num(v, 'episode')}",
                plot=v.get("overview") or "", poster=entry.get("poster") or meta.get("poster") or "",
                fanart=entry.get("fanart") or meta.get("background") or "")


def _base(path):
    return (path or "").split("|", 1)[0]


def _current_file(player):
    try:
        return player.getPlayingFile() if player.isPlayingVideo() else ""
    except RuntimeError:
        return ""


def watch(ctx, entry, resume_seconds=0, resume_pct=0.0, trakt=None, fetch_json=None, src=None, on_done=None,
          url="", previous=None):
    """يراقب التشغيل الذي بدأ للتو: يستأنف من الموضع، يرسل scrobble، ويحفظ الموضع عند التوقف.
    يعمل في نفس المفسّر (بعد setResolvedUrl أو Player().play) حتى ينتهي التشغيل.

    url: الرابط الذي طُلب تشغيله؛ previous: الملف الذي كان يعمل قبل طلب التشغيل (None = يُقرأ الآن).
    2.5.3: كان المراقب يلتقط أي فيديو يعمل، فإن بقي الملف السابق يعمل لحظةَ بدء الجديد (اختيار رابط
    آخر بعد انتهاء الأول) سجّل موضع الملف السابق باسم الحلقة الجديدة، وعمل مراقبان معًا على حلقة واحدة."""
    player, monitor = xbmc.Player(), xbmc.Monitor()
    if previous is None:
        previous = _current_file(player)
    same_link = bool(url) and _base(previous) == _base(url)
    playing_file = ""
    for _ in range(240):  # حتى 60 ثانية لبدء التشغيل
        current = _current_file(player)
        if current and (current != previous or same_link or (url and _base(current) == _base(url))):
            playing_file = current
            break
        if monitor.waitForAbort(0.25):
            return
    else:
        ctx.log(f"progress: {entry.get('title')} - playback did not start, nothing recorded", xbmc.LOGWARNING)
        return
    total = 0.0
    for _ in range(80):
        try:
            total = player.getTotalTime()
        except RuntimeError:
            total = 0.0
        if total > 0 or monitor.waitForAbort(0.25):
            break
    target = resume_seconds or (total * resume_pct / 100.0 if resume_pct and total else 0)
    if target > RESUME_MIN and (not total or target < total * DONE_PCT / 100.0):
        try:
            player.seekTime(max(0.0, target - 5))
        except RuntimeError:
            pass
    position = target or 0.0
    if trakt:
        trakt.scrobble("start", entry, position * 100.0 / total if total else 0)
    while not monitor.abortRequested():
        try:
            if not player.isPlayingVideo() or (playing_file and player.getPlayingFile() != playing_file):
                break
            position = player.getTime()
            total = player.getTotalTime() or total
        except RuntimeError:
            break
        if monitor.waitForAbort(1):
            break
    pct = position * 100.0 / total if total else 0.0
    state = save_position(ctx, entry, position, total)
    ctx.log(f"progress: {entry.get('title')} {fmt_time(position)}/{fmt_time(total)} ({pct:.0f}%) -> {state or 'skipped'}")
    if trakt and position >= MIN_SECONDS:
        trakt.scrobble("stop", entry, pct)
    if state == "done" and entry.get("show_id"):
        nxt = None
        if fetch_json and src:
            try:
                nxt = next_episode(ctx, fetch_json, src, entry)
                if nxt:
                    add_next(ctx, nxt)
            except Exception as exc:
                ctx.log(f"next episode lookup failed: {exc}", xbmc.LOGWARNING)
        record_show(ctx, entry, caught_up=not nxt)
    elif state and entry.get("show_id"):
        record_show(ctx, entry, caught_up=False)
    if on_done:
        try:
            on_done()
        except Exception:
            pass
