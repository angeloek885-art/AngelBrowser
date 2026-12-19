"""OAuth 2.0 (PKCE) для Яндекс, Google и Microsoft + демонстрационные профили.

Настройки приложений задаются в oauth_config.json рядом с проектом.
Токены и кэш аватарок хранятся в %LocalAppData%\\AngelBrowser\\.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import threading
import time
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

from PyQt6.QtCore import Qt, QEventLoop, QObject, QThread, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QDesktopServices, QFont, QImage, QPainter, QColor
from PyQt6.QtWidgets import QApplication, QMessageBox

PROVIDERS = ("Яндекс", "Google", "Microsoft")

PROVIDER_INFO = {
    "Яндекс": {
        "slug": "yandex",
        "badge": "Я",
        "color": "#fc3f1d",
        "auth_url": "https://oauth.yandex.ru/authorize",
        "token_url": "https://oauth.yandex.ru/token",
        "profile_url": "https://login.yandex.ru/info?format=json",
        "scope": "login:email login:info login:avatar",
        "redirect": "http://localhost:8765/callback",
    },
    "Google": {
        "slug": "google",
        "badge": "G",
        "color": "#4285f4",
        "auth_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "profile_url": "https://www.googleapis.com/oauth2/v1/userinfo?alt=json",
        "scope": "openid email profile",
        "redirect": "http://127.0.0.1:8766/callback",
    },
    "Microsoft": {
        "slug": "microsoft",
        "badge": "M",
        "color": "#00a4ef",
        "auth_url": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "token_url": "https://login.microsoftonline.com/common/oauth2/v2.0/token",
        "profile_url": (
            "https://graph.microsoft.com/v1.0/me?$select="
            "id,displayName,mail,userPrincipalName,mobilePhone,preferredLanguage,"
            "officeLocation,jobTitle,companyName,accountEnabled"
        ),
        "scope": "User.Read openid email profile offline_access",
        "redirect": "http://127.0.0.1:8767/callback",
    },
}

FIELD_NAMES = {
    "id": "ID аккаунта",
    "login": "Логин",
    "display_name": "Отображаемое имя",
    "displayName": "Отображаемое имя",
    "real_name": "Настоящее имя",
    "first_name": "Имя",
    "given_name": "Имя",
    "last_name": "Фамилия",
    "family_name": "Фамилия",
    "name": "Имя профиля",
    "default_email": "Основной email",
    "email": "Email",
    "mail": "Email",
    "emails": "Email-адреса",
    "verified_email": "Почта подтверждена",
    "userPrincipalName": "Учётная запись",
    "phone": "Телефон",
    "mobilePhone": "Телефон",
    "locale": "Язык/регион",
    "preferredLanguage": "Предпочтительный язык",
    "birthday": "День рождения",
    "gender": "Пол",
    "psuid": "PSUID",
    "client_id": "ID клиента",
    "hd": "Домен",
    "officeLocation": "Офис",
    "jobTitle": "Должность",
    "companyName": "Компания",
    "accountEnabled": "Учётная запись активна",
    "updated": "Обновлено",
}

DEMO_PROFILES = {
    "Яндекс": {
        "display_name": "Ангел Сакура",
        "real_name": "Ангел Сакуров",
        "login": "angel.sakura",
        "default_email": "angel.sakura@yandex.ru",
        "emails": ["angel.sakura@yandex.ru", "angel.sakura@ya.ru"],
        "id": "1123581321",
        "phone": "+7 999 123-45-67",
        "locale": "ru",
        "verified_email": True,
        "birthday": "1998-04-08",
        "gender": "female",
        "psuid": "1.ABCDEFGHIJKLMNOP",
    },
    "Google": {
        "name": "Angel Sakura",
        "given_name": "Angel",
        "family_name": "Sakura",
        "email": "angel.sakura@gmail.com",
        "verified_email": True,
        "id": "102938475610293847561",
        "locale": "ru",
        "hd": "gmail.com",
    },
    "Microsoft": {
        "displayName": "Ангел Сакура",
        "userPrincipalName": "angel.sakura@outlook.com",
        "mail": "angel.sakura@outlook.com",
        "id": "9f8e7d6c-5b4a-3210-fedc-ba9876543210",
        "mobilePhone": "+7 999 123-45-67",
        "preferredLanguage": "ru-RU",
        "officeLocation": "Токио",
        "jobTitle": "Разработчик",
        "companyName": "AngelBrowser Studio",
        "accountEnabled": True,
    },
}


def format_field_name(key: str) -> str:
    """Человекочитаемое имя поля профиля."""
    return FIELD_NAMES.get(key, key.replace("_", " ").capitalize())


def format_value(value: object) -> str:
    """Форматирует значение поля для карточки профиля."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "Да" if value else "Нет"
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(v) for v in value) or "—"
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def account_names(provider: str, profile: dict) -> tuple[str, str]:
    """Возвращает (полное имя, никнейм/логин) для карточки."""
    if provider == "Яндекс":
        return (
            profile.get("real_name") or profile.get("display_name") or "Пользователь Яндекс",
            profile.get("login") or profile.get("default_email") or "—",
        )
    if provider == "Google":
        full = profile.get("name") or " ".join(
            filter(None, (profile.get("given_name"), profile.get("family_name")))
        )
        return full or "Пользователь Google", profile.get("email") or "—"
    return (
        profile.get("displayName") or "Пользователь Microsoft",
        profile.get("userPrincipalName") or profile.get("mail") or "—",
    )


class CallbackServer(QThread):
    """Локальный HTTP-сервер для перехвата OAuth redirect (loopback)."""

    code_received = pyqtSignal(str, str)
    error_received = pyqtSignal(str)

    def __init__(self, port: int, expected_state: str, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.port = port
        self.expected_state = expected_state
        self.server: ThreadingHTTPServer | None = None

    def run(self) -> None:  # noqa: N802 - QThread API
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 - http.server API
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                if parsed.path.rstrip("/") != "/callback":
                    self.send_response(404)
                    self.end_headers()
                    return

                error = params.get("error")
                code = params.get("code", [""])[0]
                state = params.get("state", [""])[0]
                if error:
                    owner.error_received.emit(
                        f"Провайдер отклонил вход: {error[0]}"
                    )
                elif state != owner.expected_state:
                    owner.error_received.emit(
                        "Несовпадение параметра состояния — вход отменён"
                    )
                elif not code:
                    owner.error_received.emit("Провайдер не вернул код авторизации")
                else:
                    owner.code_received.emit(code, state)

                body = (
                    "<!DOCTYPE html><html lang=\"ru\"><meta charset=\"utf-8\">"
                    "<style>body{font-family:'Segoe UI',sans-serif;background:#fff5f8;"
                    "color:#4a2233;display:grid;place-items:center;height:100vh;margin:0}"
                    "h1{color:#d4557f}</style><h1>🌸 Вход завершён</h1>"
                    "<p>Можно закрыть это окно и вернуться в AngelBrowser.</p></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                if owner.server is not None:
                    threading.Timer(0.2, owner.server.shutdown).start()

            def log_message(self, fmt: str, *args: object) -> None:  # noqa: N802
                pass

        try:
            self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        except OSError as exc:
            self.error_received.emit(f"Не удалось запустить сервер входа: {exc}")
            return
        self.server.serve_forever(poll_interval=0.1)

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
        self.wait(3000)


class OAuthManager(QObject):
    """Управление привязками аккаунтов, токенами и кэшем аватарок."""

    accounts_changed = pyqtSignal()

    def __init__(self, browser: object) -> None:
        super().__init__(browser)
        self.browser = browser
        local = os.environ.get("LOCALAPPDATA")
        base = Path(local) if local else Path.home() / "AppData" / "Local"
        self.base_dir = base / "AngelBrowser"
        self.avatar_dir = self.base_dir / "avatars"
        self.data_file = self.base_dir / "oauth_data.json"
        self.config_path = Path(__file__).resolve().parent.parent / "oauth_config.json"
        self.avatar_dir.mkdir(parents=True, exist_ok=True)
        self.data = self._load(self.data_file, {})
        self.config = self._load(self.config_path, {})
        self.accounts: dict[str, dict] = dict(self.data.get("accounts", {}))
        configured = any(
            self.client_id(p) for p in PROVIDERS
        )
        self.demo_mode = bool(self.data.get("demo_mode", not configured))

    # ---------- Работа с файлами ----------
    @staticmethod
    def _load(path: Path, default: dict) -> dict:
        try:
            if path.exists():
                value = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(value, dict):
                    return value
        except (OSError, json.JSONDecodeError):
            pass
        return dict(default)

    def _save_accounts(self) -> None:
        self.data["accounts"] = self.accounts
        self.data["demo_mode"] = self.demo_mode
        try:
            self.data_file.parent.mkdir(parents=True, exist_ok=True)
            self.data_file.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            self._warn(f"Не удалось сохранить данные аккаунтов: {exc}")
        self.accounts_changed.emit()

    # ---------- Конфигурация ----------
    def client_id(self, provider: str) -> str:
        return str(self.config.get(provider, {}).get("client_id", "")).strip()

    def client_secret(self, provider: str) -> str:
        return str(self.config.get(provider, {}).get("client_secret", "")).strip()

    def redirect_uri(self, provider: str) -> str:
        value = str(self.config.get(provider, {}).get("redirect_uri", "")).strip()
        return value or PROVIDER_INFO[provider]["redirect"]

    def port(self, provider: str) -> int:
        parsed = urlparse(self.redirect_uri(provider))
        if parsed.port:
            return parsed.port
        return urlparse(PROVIDER_INFO[provider]["redirect"]).port or 8765

    def set_demo_mode(self, enabled: bool) -> None:
        self.demo_mode = bool(enabled)
        self._save_accounts()

    # ---------- Профили ----------
    def profile(self, provider: str) -> dict | None:
        return self.accounts.get(provider)

    def is_bound(self, provider: str) -> bool:
        return provider in self.accounts

    def logout(self, provider: str) -> None:
        self.accounts.pop(provider, None)
        self._save_accounts()

    def visible_fields(self, provider: str) -> list[tuple[str, str]]:
        profile = self.profile(provider) or {}
        return [
            (format_field_name(key), format_value(value))
            for key, value in profile.items()
            if not key.startswith("_")
            and key not in {"avatar_url", "picture", "photo_url"}
        ]

    def avatar_path(self, provider: str) -> Path | None:
        profile = self.profile(provider)
        if not profile:
            return None
        name = profile.get("_avatar")
        if not name:
            return None
        path = self.avatar_dir / str(name)
        return path if path.exists() else None

    # ---------- Демо-режим ----------
    def demo_sign_in(self, provider: str) -> None:
        payload = dict(DEMO_PROFILES[provider])
        slug = PROVIDER_INFO[provider]["slug"]
        file_name = f"{slug}_demo.png"
        target = self.avatar_dir / file_name
        if not target.exists():
            self._generate_avatar(provider, target)
        payload["_avatar"] = file_name
        payload["_demo"] = True
        payload["_provider"] = provider
        payload["updated"] = time.strftime("%d.%m.%Y %H:%M")
        self.accounts[provider] = payload
        self._save_accounts()

    @staticmethod
    def _generate_avatar(provider: str, target: Path) -> None:
        color = QColor(PROVIDER_INFO[provider]["color"])
        image = QImage(128, 128, QImage.Format.Format_ARGB32)
        image.fill(QColor("white"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(image.rect(), color)
        painter.setPen(QColor(255, 255, 255, 70))
        for i in range(9):
            x = (i * 37 + 11) % 128
            y = (i * 53 + 7) % 128
            painter.drawEllipse(x, y, 14, 14)
        painter.setPen(QColor("#ffffff"))
        font = QFont("Segoe UI", 62, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(image.rect(), Qt.AlignmentFlag.AlignCenter, PROVIDER_INFO[provider]["badge"])
        painter.end()
        image.save(str(target), "PNG")

    # ---------- Реальный OAuth ----------
    @pyqtSlot(str)
    def login(self, provider: str) -> None:  # noqa: N802 - слот из UI
        if self.demo_mode:
            self.demo_sign_in(provider)
            self._notify(f"Демо-профиль «{provider}» привязан")
            return

        client_id = self.client_id(provider)
        if not client_id:
            self._show_setup_hint(provider)
            return

        info = PROVIDER_INFO[provider]
        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        redirect = self.redirect_uri(provider)
        params = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect,
            "scope": info["scope"],
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
        if provider == "Google":
            params["access_type"] = "offline"
            params["prompt"] = "consent"
        auth_url = info["auth_url"] + "?" + urlencode(params)

        server = CallbackServer(self.port(provider), state, self)
        loop = QEventLoop()
        result: dict[str, str] = {}

        def on_code(code: str, received_state: str) -> None:
            result["code"] = code
            loop.quit()

        def on_error(message: str) -> None:
            result["error"] = message
            loop.quit()

        server.code_received.connect(on_code)
        server.error_received.connect(on_error)
        server.start()
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(loop.quit)
        timer.start(300000)
        QDesktopServices.openUrl(QUrl(auth_url))
        loop.exec()
        timer.stop()
        server.stop()

        if result.get("error"):
            self._warn(result["error"])
            return
        code = result.get("code")
        if not code:
            self._warn("Вход отменён или время ожидания истекло")
            return

        try:
            token_data = {
                "grant_type": "authorization_code",
                "code": code,
                "client_id": client_id,
                "redirect_uri": redirect,
                "code_verifier": verifier,
            }
            secret = self.client_secret(provider)
            if secret:
                token_data["client_secret"] = secret
            token = self._post(info["token_url"], token_data)
            access_token = token.get("access_token")
            if not access_token:
                raise ValueError("Провайдер не вернул токен доступа")
            profile = self._fetch_profile(provider, access_token)
            slug = info["slug"]
            identity = str(profile.get("id") or profile.get("login") or provider)
            avatar_name = f"{slug}_{hashlib.sha1(identity.encode()).hexdigest()[:12]}.png"
            self._download_avatar(provider, profile, access_token, self.avatar_dir / avatar_name)
            profile["_avatar"] = avatar_name
            profile["_demo"] = False
            profile["_provider"] = provider
            profile["_access_token"] = access_token
            if token.get("refresh_token"):
                profile["_refresh_token"] = token["refresh_token"]
            profile["updated"] = time.strftime("%d.%m.%Y %H:%M")
            self.accounts[provider] = profile
            self._save_accounts()
            self._notify(f"Аккаунт «{provider}» успешно привязан")
        except Exception as exc:  # noqa: BLE001 - показываем любую ошибку входа
            self._warn(f"Не удалось выполнить вход в {provider}: {exc}")

    @pyqtSlot(str)
    def refresh(self, provider: str) -> None:  # noqa: N802 - слот из UI
        if not self.is_bound(provider):
            return
        try:
            if self.demo_mode or self.profile(provider).get("_demo"):
                self.demo_sign_in(provider)
            else:
                token = self.profile(provider).get("_access_token", "")
                if not token:
                    raise ValueError("Нет сохранённого токена — выполните вход заново")
                profile = self._fetch_profile(provider, token)
                profile["_avatar"] = self.profile(provider).get("_avatar", "")
                profile["_provider"] = provider
                profile["_access_token"] = token
                for key in ("_refresh_token",):
                    if key in self.profile(provider):
                        profile[key] = self.profile(provider)[key]
                profile["updated"] = time.strftime("%d.%m.%Y %H:%M")
                self.accounts[provider] = profile
                self._save_accounts()
            self._notify(f"Данные аккаунта «{provider}» обновлены")
        except Exception as exc:  # noqa: BLE001
            self._warn(f"Не удалось обновить данные: {exc}")

    @staticmethod
    def _post(url: str, data: dict) -> dict:
        req = Request(
            url,
            data=urlencode(data).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urlopen(req, timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def _get_json(url: str, token: str) -> dict:
        req = Request(url, headers={"Authorization": f"Bearer {token}"})
        with urlopen(req, timeout=25) as response:
            return json.loads(response.read().decode("utf-8"))

    def _fetch_profile(self, provider: str, token: str) -> dict:
        info = PROVIDER_INFO[provider]
        profile = self._get_json(info["profile_url"], token)
        if provider == "Яндекс" and "avatar" in profile:
            profile["avatar_url"] = "https://avatars.yandex.net/get-yapic/" + str(
                profile["avatar"]
            ) + "/islands-200"
        return profile

    @staticmethod
    def _download_avatar(
        provider: str, profile: dict, token: str, target: Path
    ) -> None:
        url = profile.get("avatar_url") or profile.get("picture")
        if provider == "Microsoft":
            url = "https://graph.microsoft.com/v1.0/me/photo/$value"
        if not url:
            return
        try:
            headers = {"Authorization": f"Bearer {token}"}
            req = Request(str(url), headers=headers)
            with urlopen(req, timeout=15) as response:
                data = response.read()
            if data[:8] == b"\x89PNG\r\n\x1a\n" or data[:2] in (b"\xff\xd8", b"BM"):
                target.write_bytes(data)
        except (HTTPError, URLError, TimeoutError, OSError):
            return  # аватарка необязательна — покажем буквенную

    # ---------- Уведомления ----------
    def _notify(self, message: str) -> None:
        browser = self.browser
        status = browser.statusBar()
        status.showMessage(message, 5000)

    def _warn(self, message: str) -> None:
        QMessageBox.warning(None, "AngelBrowser — вход", message)

    def _show_setup_hint(self, provider: str) -> None:
        redirect = self.redirect_uri(provider)
        message = (
            f"Для входа через «{provider}» нужно зарегистрировать OAuth-приложение "
            f" и указать его данные в файле:\n\n{self.config_path}\n\n"
            f"Redirect URI: {redirect}\n\n"
            "После этого перезапустите AngelBrowser. "
            "Пока можно включить демо-режим в меню «⋮»."
        )
        QMessageBox.information(None, "Настройка входа", message)
