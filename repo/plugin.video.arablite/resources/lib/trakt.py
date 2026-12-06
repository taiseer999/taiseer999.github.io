"""
ربط ArabLite بحساب Trakt: تسجيل الدخول برمز الجهاز، تحديث الرمز تلقائيًا، تسجيل المشاهدة (scrobble)،
وقراءة التقدم المحفوظ في Trakt لصف «متابعة المشاهدة».

يحتاج Client ID لتطبيق Trakt API في الإعدادات > Trakt. تطبيقات Trakt الجديدة (منذ 2026-10) لا تُصدر
Client Secret، وتسجيل الدخول برمز الجهاز يعمل بدونه؛ يُرسل الـ Secret فقط إن وُجد (تطبيقات قديمة).
مسارات الدخول (/oauth/*) على auth.trakt.tv، وبقية الطلبات على api.trakt.tv.
تسجيل المشاهدة يحتاج معرّف IMDb (tt...)؛ الأعمال التي لا تملكه تُحفظ محليًا فقط.
"""
import calendar
import json
import os
import time
import urllib.error
import urllib.request
from threading import Lock, Thread

import xbmc
import xbmcgui

API = "https://api.trakt.tv"
AUTH = "https://auth.trakt.tv"  # كل مسارات /oauth حسب وثائق Trakt الحالية
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"
PLAYBACK_SECONDS = 120  # تخزين /sync/playback في الذاكرة
WATCHED_PCT = 80.0  # Trakt يعدّ العمل مُشاهدًا عند scrobble/stop بنسبة 80% أو أكثر

_playback_cache = {"at": 0.0, "token": "", "items": None}
_watchlist_cache = {"at": 0.0, "token": "", "items": None}
_lock = Lock()


def metahub_art(imdb_id):
    """صور عامة من Stremio بمعرّف IMDb (بلا مفتاح API)."""
    if not imdb_id:
        return "", ""
    return (f"https://images.metahub.space/poster/medium/{imdb_id}/img",
            f"https://images.metahub.space/background/medium/{imdb_id}/img")


class Trakt:
    def __init__(self, ctx):
        self.ctx = ctx

    # ---- الإعدادات ------------------------------------------------------------------------
    def _get(self, key):
        return self.ctx.addon.getSetting(key).strip()

    def _set(self, key, value):
        self.ctx.addon.setSetting(key, str(value))

    @property
    def client_id(self):
        return self._get("trakt_client_id")

    @property
    def client_secret(self):
        return self._get("trakt_client_secret")

    def has_app(self):
        return bool(self.client_id)

    def _client(self, **body):
        """client_id دائمًا، و client_secret فقط لتطبيقات Trakt القديمة التي تملكه."""
        body["client_id"] = self.client_id
        if self.client_secret:
            body["client_secret"] = self.client_secret
        return body

    def connected(self):
        return self.has_app() and bool(self._get("trakt_token"))

    def user(self):
        return self._get("trakt_user")

    def scrobble_enabled(self):
        return self.connected() and self.ctx.get_bool("trakt_scrobble", True)

    def continue_enabled(self):
        return self.connected() and self.ctx.get_bool("trakt_continue", True)

    def watchlist_enabled(self):
        return self.connected() and self.ctx.get_bool("trakt_watchlist", True)

    # ---- HTTP -----------------------------------------------------------------------------
    def _oauth(self, path, body, timeout=15):
        """POST إلى auth.trakt.tv، ثم api.trakt.tv إن تعذّر الوصول أو لم يوجد المسار."""
        status, data = self._http("POST", path, body, auth=False, timeout=timeout, base=AUTH)
        if status in (0, 404, 405):
            status, data = self._http("POST", path, body, auth=False, timeout=timeout)
        return status, data

    def _http(self, method, path, body=None, auth=True, timeout=15, base=API):
        headers = {"Content-Type": "application/json", "trakt-api-version": "2",
                   "trakt-api-key": self.client_id, "User-Agent": "ArabLite Kodi"}
        if auth:
            headers["Authorization"] = f"Bearer {self._get('trakt_token')}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw.decode("utf-8")) if raw else None)
        except urllib.error.HTTPError as exc:
            try:
                raw = exc.read()
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except Exception:
                payload = None
            return exc.code, payload
        except Exception as exc:
            self.ctx.log(f"Trakt {method} {path} failed: {exc}", xbmc.LOGWARNING)
            return 0, None

    def request(self, method, path, body=None, timeout=15):
        """طلب بحساب المستخدم؛ يحدّث الرمز عند انتهائه أو عند 401 ثم يعيد المحاولة مرة."""
        if not self.connected():
            return 0, None
        try:
            expires = float(self._get("trakt_expires") or 0)
        except ValueError:
            expires = 0
        if expires and time.time() > expires - 3600:
            self.refresh()
        status, data = self._http(method, path, body, timeout=timeout)
        if status == 401 and self.refresh():
            status, data = self._http(method, path, body, timeout=timeout)
        return status, data

    def _save_tokens(self, data):
        self._set("trakt_token", data.get("access_token", ""))
        self._set("trakt_refresh", data.get("refresh_token", ""))
        created = float(data.get("created_at") or time.time())
        self._set("trakt_expires", str(int(created + float(data.get("expires_in") or 0))))

    def refresh(self):
        token = self._get("trakt_refresh")
        if not (token and self.has_app()):
            return False
        with _lock:
            body = self._client(refresh_token=token, grant_type="refresh_token")
            if self.client_secret:  # التطبيقات القديمة كانت تتطلب redirect_uri مع الـ Secret
                body["redirect_uri"] = REDIRECT
            status, data = self._oauth("/oauth/token", body)
            if status == 200 and isinstance(data, dict) and data.get("access_token"):
                self._save_tokens(data)
                return True
        self.ctx.log(f"Trakt token refresh failed ({status})", xbmc.LOGWARNING)
        if status in (400, 401):  # رمز التحديث لم يعد صالحًا: يلزم ربط جديد
            self._clear()
        return False

    def _clear(self):
        for key in ("trakt_token", "trakt_refresh", "trakt_expires", "trakt_user"):
            self._set(key, "")
        with _lock:
            _playback_cache.update(at=0.0, token="", items=None)
            _watchlist_cache.update(at=0.0, token="", items=None)

    # ---- الربط والفصل ----------------------------------------------------------------------
    def authorize(self):
        """تسجيل الدخول برمز الجهاز: يعرض الرابط والرمز، ويتحقق حتى يوافق المستخدم أو ينتهي الوقت."""
        name = self.ctx.addon_name
        if not self.has_app():
            xbmcgui.Dialog().ok(name, "أدخل Client ID لتطبيق Trakt API أولًا في الإعدادات > Trakt.\n"
                                      "أنشئ التطبيق في developer.trakt.tv/apps (لا حاجة إلى Client Secret).")
            return False
        status, code = self._oauth("/oauth/device/code", {"client_id": self.client_id})
        if status != 200 or not isinstance(code, dict) or not code.get("device_code"):
            xbmcgui.Dialog().ok(name, f"تعذّر الاتصال بـ Trakt (الرمز {status}). تحقق من Client ID.")
            return False
        url = code.get("verification_url_complete") or code.get("verification_url") or "https://trakt.tv/activate"
        user_code = code.get("user_code", "")
        try:
            result = self._qr_dialog(code, url, user_code)
        except Exception as exc:  # نافذة QR غير متاحة: حوار التقدم العادي
            self.ctx.log(f"Trakt QR dialog unavailable: {exc}", xbmc.LOGWARNING)
            result = self._progress_dialog(code, url, user_code)
        if result:
            status, settings = self.request("GET", "/users/settings")
            username = ((settings or {}).get("user") or {}).get("username", "") if status == 200 else ""
            self._set("trakt_user", username or "متصل")
            with _lock:
                _playback_cache.update(at=0.0, token="", items=None)
            xbmcgui.Dialog().notification(name, f"تم ربط Trakt: {username}", xbmcgui.NOTIFICATION_INFO, 3500)
        return result

    def _poll(self, code, tick, cancelled):
        """يتحقق من موافقة المستخدم كل interval ثانية. tick(remaining_seconds)؛ cancelled() للإلغاء.
        يعيد True / False ('expired' و 'denied' تُعرض كإشعار)."""
        name = self.ctx.addon_name
        interval = max(1, int(code.get("interval", 5)))
        expires_in = max(30, int(code.get("expires_in", 600)))
        start, monitor = time.time(), xbmc.Monitor()
        while True:
            remaining = expires_in - (time.time() - start)
            if remaining <= 0:
                xbmcgui.Dialog().notification(name, "انتهت مهلة الرمز، حاول مجددًا", xbmcgui.NOTIFICATION_WARNING, 4000)
                return False
            tick(remaining)
            waited = 0.0
            while waited < interval:  # انتظار قصير متكرر ليستجيب الإلغاء فورًا
                if cancelled() or monitor.waitForAbort(0.25):
                    return False
                waited += 0.25
                tick(expires_in - (time.time() - start))
            status, data = self._oauth("/oauth/device/token", self._client(code=code["device_code"]))
            if status == 200 and isinstance(data, dict) and data.get("access_token"):
                self._save_tokens(data)
                return True
            if status == 429:
                interval += 1
            elif status in (404, 409, 410, 418):
                reason = {404: "الرمز غير صالح", 409: "الرمز استُخدم من قبل", 410: "انتهت صلاحية الرمز",
                          418: "رُفض الطلب في Trakt"}[status]
                xbmcgui.Dialog().notification(name, reason, xbmcgui.NOTIFICATION_WARNING, 4000)
                return False

    def _qr_dialog(self, code, url, user_code):
        from . import qr

        qr_dir = os.path.join(self.ctx.profile_dir, "qr")
        if os.path.isdir(qr_dir):
            for old in os.listdir(qr_dir):
                try:
                    os.remove(os.path.join(qr_dir, old))
                except OSError:
                    pass
        # اسم جديد لكل رمز: Kodi يخزّن الصور حسب المسار
        image = qr.make_png(url, os.path.join(qr_dir, f"trakt_{user_code or int(time.time())}.png"))
        if not image:
            raise RuntimeError("QR generation failed")
        dialog = AuthDialog("arablite_trakt_auth.xml", self.ctx.addon_path, "Default", "1080i")
        dialog.setProperty("qr", image)
        dialog.setProperty("url", url.replace("https://", "").replace("http://", ""))
        dialog.setProperty("code", user_code)
        dialog.setProperty("status", "بانتظار موافقتك على Trakt… يكتمل الربط تلقائيًا.")
        outcome = {"result": False}

        def tick(remaining):
            m, sec = divmod(max(0, int(remaining)), 60)
            dialog.setProperty("remaining", f"ينتهي الرمز خلال {m}:{sec:02d}")

        def run():
            try:
                outcome["result"] = self._poll(code, tick, lambda: dialog.cancelled)
            finally:
                dialog.done = True
                dialog.close()

        worker = Thread(target=run, daemon=True)
        worker.start()
        dialog.doModal()
        dialog.cancelled = True  # أُغلقت النافذة بأي طريقة: يتوقف التحقق
        worker.join(timeout=5)  # بلا del dialog: الخيط قد يحتاجها إن تأخر بعد المهلة
        return outcome["result"]

    def _progress_dialog(self, code, url, user_code):
        dialog = xbmcgui.DialogProgress()
        message = (f"افتح [B]{url}[/B] على هاتفك أو حاسوبك\nوأدخل الرمز: [B][COLOR FFE6B84C]{user_code}[/COLOR][/B]\n"
                   "سيكتمل الربط تلقائيًا بعد الموافقة.")
        dialog.create(f"{self.ctx.addon_name} — ربط Trakt", message)
        expires_in = max(30, int(code.get("expires_in", 600)))
        try:
            return self._poll(code, lambda remaining: dialog.update(int(remaining * 100 / expires_in), message),
                              dialog.iscanceled)
        finally:
            dialog.close()

    def revoke(self):
        if not self._get("trakt_token"):
            xbmcgui.Dialog().notification(self.ctx.addon_name, "لا يوجد حساب Trakt مرتبط", xbmcgui.NOTIFICATION_INFO, 2500)
            return False
        if not xbmcgui.Dialog().yesno(self.ctx.addon_name, f"فصل حساب Trakt ({self.user()})؟"):
            return False
        self._oauth("/oauth/revoke", self._client(token=self._get("trakt_token")))
        self._clear()
        xbmcgui.Dialog().notification(self.ctx.addon_name, "تم فصل Trakt", xbmcgui.NOTIFICATION_INFO, 2500)
        return True

    # ---- المشاهدة --------------------------------------------------------------------------
    @staticmethod
    def _body(entry, progress):
        imdb = entry.get("imdb") or ""
        if not imdb.startswith("tt"):
            return None
        body = {"progress": round(max(0.0, min(100.0, float(progress))), 2)}
        if entry.get("season") not in (None, "") and entry.get("episode") not in (None, ""):
            body["show"] = {"ids": {"imdb": imdb}}
            body["episode"] = {"season": int(entry["season"]), "number": int(entry["episode"])}
        else:
            body["movie"] = {"ids": {"imdb": imdb}}
        return body

    def scrobble(self, action, entry, progress):
        """action: start / pause / stop. stop بنسبة 80%+ يعلّم العمل مُشاهدًا، وأقل من ذلك يحفظ التقدم."""
        if not self.scrobble_enabled():
            return False
        body = self._body(entry, progress)
        if not body:
            return False
        status, _ = self.request("POST", f"/scrobble/{action}", body, timeout=10)
        if status not in (200, 201, 409):  # 409: سُجّل للتو
            self.ctx.log(f"Trakt scrobble {action} -> {status}", xbmc.LOGWARNING)
        if action != "start":
            with _lock:
                _playback_cache["at"] = 0.0
        return status in (200, 201, 409)

    def playback(self):
        """الأعمال المتوقفة في منتصفها على Trakt، كمدخلات لصف «متابعة المشاهدة»."""
        if not self.continue_enabled():
            return []
        token = self._get("trakt_token")
        with _lock:
            if _playback_cache["items"] is not None and _playback_cache["token"] == token and \
                    time.time() - _playback_cache["at"] < PLAYBACK_SECONDS:
                return list(_playback_cache["items"])
        status, data = self.request("GET", "/sync/playback?limit=40", timeout=12)
        if status != 200 or not isinstance(data, list):
            return []
        entries = []
        for item in data:
            try:
                entries.append(self._entry(item))
            except Exception:
                continue
        entries = [e for e in entries if e]
        with _lock:
            _playback_cache.update(at=time.time(), token=token, items=entries)
        return list(entries)

    @staticmethod
    def _entry(item):
        kind = item.get("type")
        pct = float(item.get("progress") or 0)
        paused = item.get("paused_at") or ""
        try:
            updated = calendar.timegm(time.strptime(paused[:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            updated = 0
        if kind == "movie":
            movie = item.get("movie") or {}
            imdb = (movie.get("ids") or {}).get("imdb") or ""
            if not imdb:
                return None
            poster, fanart = metahub_art(imdb)
            return {"src": "", "stype": "movie", "id": imdb, "show_id": "", "imdb": imdb,
                    "tmdb": str((movie.get("ids") or {}).get("tmdb") or ""),
                    "title": movie.get("title") or imdb, "show": "", "year": str(movie.get("year") or ""),
                    "season": "", "episode": "", "poster": poster, "fanart": fanart, "plot": "",
                    "position": 0, "duration": 0, "pct": pct, "updated": updated, "trakt_pid": str(item.get("id") or "")}
        if kind == "episode":
            show, ep = item.get("show") or {}, item.get("episode") or {}
            imdb = (show.get("ids") or {}).get("imdb") or ""
            if not imdb:
                return None
            season, number = int(ep.get("season") or 0), int(ep.get("number") or 0)
            poster, fanart = metahub_art(imdb)
            return {"src": "", "stype": "series", "id": f"{imdb}:{season}:{number}", "show_id": imdb, "imdb": imdb,
                    "tmdb": str((show.get("ids") or {}).get("tmdb") or ""),
                    "title": ep.get("title") or f"الحلقة {number}", "show": show.get("title") or "",
                    "year": str(show.get("year") or ""), "season": season, "episode": number,
                    "poster": poster, "fanart": fanart, "plot": "",
                    "position": 0, "duration": 0, "pct": pct, "updated": updated, "trakt_pid": str(item.get("id") or "")}
        return None

    def remove_playback(self, pid):
        if pid and self.connected():
            self.request("DELETE", f"/sync/playback/{pid}", timeout=10)
            with _lock:
                _playback_cache["at"] = 0.0


    # ---- قائمة المشاهدة (Watchlist) ------------------------------------------------------
    def watchlist(self):
        """أعمال قائمة المشاهدة في Trakt كعناصر «قائمتي» (تُخزَّن دقيقتين)."""
        if not self.watchlist_enabled():
            return []
        token = self._get("trakt_token")
        with _lock:
            if _watchlist_cache["items"] is not None and _watchlist_cache["token"] == token and \
                    time.time() - _watchlist_cache["at"] < PLAYBACK_SECONDS:
                return list(_watchlist_cache["items"])
        items = []
        for kind, mediatype in (("movies", "movie"), ("shows", "series")):
            status, data = self.request("GET", f"/sync/watchlist/{kind}/added", timeout=12)
            if status != 200 or not isinstance(data, list):
                continue
            for row in data:
                media = row.get("movie" if mediatype == "movie" else "show") or {}
                ids = media.get("ids") or {}
                imdb = ids.get("imdb") or ""
                if not imdb:
                    continue
                poster, fanart = metahub_art(imdb)
                try:
                    added = calendar.timegm(time.strptime((row.get("listed_at") or "")[:19], "%Y-%m-%dT%H:%M:%S"))
                except ValueError:
                    added = 0
                items.append({"src": "", "stype": mediatype, "id": imdb, "mediatype": mediatype,
                              "title": media.get("title") or imdb, "year": str(media.get("year") or ""),
                              "imdb": imdb, "tmdb": str(ids.get("tmdb") or ""), "poster": poster, "fanart": fanart,
                              "plot": "", "added": added, "trakt": True})
        items.sort(key=lambda i: i.get("added", 0), reverse=True)
        with _lock:
            _watchlist_cache.update(at=time.time(), token=token, items=items)
        return list(items)

    def watchlist_change(self, item, remove=False):
        imdb = item.get("imdb") or ""
        if not imdb.startswith("tt"):
            return False
        kind = "shows" if (item.get("mediatype") or item.get("stype")) == "series" else "movies"
        path = "/sync/watchlist/remove" if remove else "/sync/watchlist"
        status, _ = self.request("POST", path, {kind: [{"ids": {"imdb": imdb}}]}, timeout=10)
        with _lock:
            _watchlist_cache["at"] = 0.0
        if status not in (200, 201):
            self.ctx.log(f"Trakt watchlist {'remove' if remove else 'add'} -> {status}", xbmc.LOGWARNING)
        return status in (200, 201)

class AuthDialog(xbmcgui.WindowXMLDialog):
    """نافذة الربط: رمز QR للرابط، والرمز بخط كبير، وعدّ تنازلي، وزر إلغاء (9001)."""

    CLOSE = (xbmcgui.ACTION_PREVIOUS_MENU, xbmcgui.ACTION_NAV_BACK, xbmcgui.ACTION_PARENT_DIR, xbmcgui.ACTION_STOP)

    def __init__(self, *args, **kwargs):
        super().__init__()
        self.cancelled, self.done = False, False

    def onInit(self):
        if self.done:  # اكتمل الربط قبل أن تُفتح النافذة
            self.close()

    def onClick(self, control_id):
        if control_id == 9001:
            self.cancelled = True
            self.close()

    def onAction(self, action):
        if action.getId() in self.CLOSE:
            self.cancelled = True
            self.close()
