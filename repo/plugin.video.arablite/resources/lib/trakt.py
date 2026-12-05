"""
ربط ArabLite بحساب Trakt: تسجيل الدخول برمز الجهاز، تحديث الرمز تلقائيًا، تسجيل المشاهدة (scrobble)،
وقراءة التقدم المحفوظ في Trakt لصف «متابعة المشاهدة».

يحتاج تطبيق Trakt API (Client ID و Client Secret) يُدخلان في الإعدادات > Trakt.
تسجيل المشاهدة يحتاج معرّف IMDb (tt...)؛ الأعمال التي لا تملكه تُحفظ محليًا فقط.
"""
import calendar
import json
import time
import urllib.error
import urllib.request
from threading import Lock

import xbmc
import xbmcgui

API = "https://api.trakt.tv"
REDIRECT = "urn:ietf:wg:oauth:2.0:oob"
PLAYBACK_SECONDS = 120  # تخزين /sync/playback في الذاكرة
WATCHED_PCT = 80.0  # Trakt يعدّ العمل مُشاهدًا عند scrobble/stop بنسبة 80% أو أكثر

_playback_cache = {"at": 0.0, "token": "", "items": None}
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
        return bool(self.client_id and self.client_secret)

    def connected(self):
        return self.has_app() and bool(self._get("trakt_token"))

    def user(self):
        return self._get("trakt_user")

    def scrobble_enabled(self):
        return self.connected() and self.ctx.get_bool("trakt_scrobble", True)

    def continue_enabled(self):
        return self.connected() and self.ctx.get_bool("trakt_continue", True)

    # ---- HTTP -----------------------------------------------------------------------------
    def _http(self, method, path, body=None, auth=True, timeout=15):
        headers = {"Content-Type": "application/json", "trakt-api-version": "2",
                   "trakt-api-key": self.client_id, "User-Agent": "ArabLite Kodi"}
        if auth:
            headers["Authorization"] = f"Bearer {self._get('trakt_token')}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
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
            status, data = self._http("POST", "/oauth/token", {
                "refresh_token": token, "client_id": self.client_id, "client_secret": self.client_secret,
                "redirect_uri": REDIRECT, "grant_type": "refresh_token"}, auth=False)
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

    # ---- الربط والفصل ----------------------------------------------------------------------
    def authorize(self):
        """تسجيل الدخول برمز الجهاز: يعرض الرابط والرمز، ويتحقق حتى يوافق المستخدم أو ينتهي الوقت."""
        name = self.ctx.addon_name
        if not self.has_app():
            xbmcgui.Dialog().ok(name, "أدخل Client ID و Client Secret لتطبيق Trakt API أولًا في الإعدادات > Trakt.\n"
                                      "أنشئ التطبيق في trakt.tv/oauth/applications وضع في Redirect URI: "
                                      f"{REDIRECT}")
            return False
        status, code = self._http("POST", "/oauth/device/code", {"client_id": self.client_id}, auth=False)
        if status != 200 or not isinstance(code, dict) or not code.get("device_code"):
            xbmcgui.Dialog().ok(name, f"تعذّر الاتصال بـ Trakt (الرمز {status}). تحقق من Client ID.")
            return False
        url = code.get("verification_url", "https://trakt.tv/activate")
        user_code = code.get("user_code", "")
        interval = max(1, int(code.get("interval", 5)))
        expires_in = max(30, int(code.get("expires_in", 600)))
        dialog = xbmcgui.DialogProgress()
        message = (f"افتح [B]{url}[/B] على هاتفك أو حاسوبك\nوأدخل الرمز: [B][COLOR FFE6B84C]{user_code}[/COLOR][/B]\n"
                   "سيكتمل الربط تلقائيًا بعد الموافقة.")
        dialog.create(f"{name} — ربط Trakt", message)
        start, result = time.time(), False
        monitor = xbmc.Monitor()
        try:
            while True:
                elapsed = time.time() - start
                if elapsed >= expires_in:
                    xbmcgui.Dialog().notification(name, "انتهت مهلة الرمز، حاول مجددًا", xbmcgui.NOTIFICATION_WARNING, 4000)
                    break
                dialog.update(int(100 - elapsed * 100 / expires_in), message)
                if dialog.iscanceled() or monitor.waitForAbort(interval) or dialog.iscanceled():
                    break
                status, data = self._http("POST", "/oauth/device/token", {
                    "code": code["device_code"], "client_id": self.client_id,
                    "client_secret": self.client_secret}, auth=False)
                if status == 200 and isinstance(data, dict) and data.get("access_token"):
                    self._save_tokens(data)
                    result = True
                    break
                if status == 429:
                    interval += 1
                elif status in (404, 409, 410, 418):
                    reason = {404: "الرمز غير صالح", 409: "الرمز استُخدم من قبل", 410: "انتهت صلاحية الرمز",
                              418: "رُفض الطلب في Trakt"}[status]
                    xbmcgui.Dialog().notification(name, reason, xbmcgui.NOTIFICATION_WARNING, 4000)
                    break
        finally:
            dialog.close()
        if result:
            status, settings = self.request("GET", "/users/settings")
            username = ((settings or {}).get("user") or {}).get("username", "") if status == 200 else ""
            self._set("trakt_user", username or "متصل")
            with _lock:
                _playback_cache.update(at=0.0, token="", items=None)
            xbmcgui.Dialog().notification(name, f"تم ربط Trakt: {username}", xbmcgui.NOTIFICATION_INFO, 3500)
        return result

    def revoke(self):
        if not self._get("trakt_token"):
            xbmcgui.Dialog().notification(self.ctx.addon_name, "لا يوجد حساب Trakt مرتبط", xbmcgui.NOTIFICATION_INFO, 2500)
            return False
        if not xbmcgui.Dialog().yesno(self.ctx.addon_name, f"فصل حساب Trakt ({self.user()})؟"):
            return False
        self._http("POST", "/oauth/revoke", {"token": self._get("trakt_token"), "client_id": self.client_id,
                                            "client_secret": self.client_secret}, auth=False)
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
