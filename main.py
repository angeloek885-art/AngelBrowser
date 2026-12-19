"""AngelBrowser — настольный веб-браузер в эстетике сакуры.

Запуск: python run.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import psutil
from PyQt6.QtCore import (
    QObject,
    QPoint,
    Qt,
    QTimer,
    QUrl,
    pyqtSlot,
)
from PyQt6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWebChannel import QWebChannel
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QTabWidget,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import passwords, resources
from .accounts import AvatarSlot, ProfileCard
from .oauth import OAuthManager, PROVIDERS
from .theme import GAMING, SIMPLE, Theme, stylesheet

DATA_FILE = Path(__file__).resolve().parent.parent / "angelbrowser_data.json"
HOME_URL = "angel://start"
ENGINES = ("Яндекс", "Google", "Bing")


def load_data() -> dict:
    """Читает локальный JSON с закладками, историей и настройками."""
    defaults = {
        "engine": "Яндекс",
        "mode": "Простой",
        "bookmarks": [],
        "history": [],
        "notes": resources.GAMING_NOTES,
        "petal_intensity": 55,
        "petals_paused": False,
    }
    try:
        if DATA_FILE.exists():
            data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            defaults.update({k: v for k, v in data.items() if k in defaults})
    except (OSError, json.JSONDecodeError):
        pass
    return defaults


def save_data(data: dict) -> None:
    """Атомарная запись настроек в UTF-8 без BOM."""
    try:
        temp = DATA_FILE.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temp, DATA_FILE)
    except OSError as exc:
        print(f"[AngelBrowser] Не удалось сохранить данные: {exc}", file=sys.stderr)


def looks_like_url(text: str) -> bool:
    """Определяет, похож ли ввод на адрес сайта."""
    if " " in text:
        return False
    candidate = text if "://" in text else "https://" + text
    parsed = urlparse(candidate)
    return bool(parsed.netloc and "." in parsed.netloc and not parsed.netloc.startswith("."))


def normalize_url(text: str) -> str:
    text = text.strip()
    if text.startswith(("angel://", "search:///", "file:///")):
        return text
    if "://" not in text:
        text = "https://" + text
    return text


class PetalOverlay(QWidget):
    """Полупрозрачная анимация лепестков поверх шапки браузера."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("petalOverlay")
        self.particles: list[tuple[float, float, float, float]] = []
        self.theme = SIMPLE
        self.intensity = 55
        self.paused = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.timer.start(45)
        self.resize_event()

    def apply_theme(self, theme: Theme) -> None:
        self.theme = theme
        self.build_particles()

    def set_intensity(self, value: int) -> None:
        self.intensity = max(0, min(100, value))
        self.build_particles()

    def set_paused(self, paused: bool) -> None:
        self.paused = paused
        self.timer.stop() if paused else self.timer.start(45)

    def resize_event(self) -> None:
        self.build_particles()

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.build_particles()
        super().resizeEvent(event)

    def build_particles(self) -> None:
        count = int(self.intensity / 100 * 26)
        w = max(self.width(), 1)
        h = max(self.height(), 1)
        self.particles = [
            (
                (i * 137 + 41) % w,
                (i * 79) % h,
                0.35 + (i % 7) * 0.16,
                0.4 + (i % 5) * 0.22,
            )
            for i in range(count)
        ]
        self.update()

    def advance(self) -> None:
        if not self.particles:
            return
        h = max(self.height(), 1)
        updated = []
        for x, y, size, speed in self.particles:
            ny = y + speed
            nx = x + 0.22
            if ny > h + 12:
                ny = -12
                nx = (x * 3 + 17) % max(self.width(), 1)
            updated.append((nx, ny, size, speed))
        self.particles = updated
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self.paused:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor(self.theme.petal)
        color.setAlpha(self.theme.petal_alpha)
        for x, y, size, _ in self.particles:
            painter.save()
            painter.translate(x, y)
            painter.rotate((y * 1.7) % 360)
            path = QPainterPath()
            path.moveTo(0, -size * 2)
            path.cubicTo(size * 1.6, -size, size * 1.3, size, 0, size * 2)
            path.cubicTo(-size * 1.3, size, -size * 1.6, -size, 0, -size * 2)
            painter.fillPath(path, QBrush(color))
            painter.restore()
        painter.end()


class PageBridge(QObject):
    """Мост JavaScript ↔ Python для стартовых страниц."""

    def __init__(self, view: "BrowserView") -> None:
        super().__init__(view)
        self.view = view

    @pyqtSlot(str)
    def search(self, query: str) -> None:
        self.view.browser.navigate_current(query)

    @pyqtSlot(str)
    def saveNote(self, text: str) -> None:  # noqa: N802 - вызывается из JS
        self.view.browser.data["notes"] = text
        self.view.browser.data_changed = True
        self.view.browser.statusBar().showMessage("Заметка сохранена локально", 2000)

    @pyqtSlot()
    def refreshStats(self) -> None:  # noqa: N802 - вызывается из JS
        cpu, ram = self.view.browser.system_stats()
        self.view.page().runJavaScript(
            f"if (window.angelUpdateStats) window.angelUpdateStats({cpu:.1f}, {ram:.1f});"
        )


class BrowserPage(QWebEnginePage):
    """Страница, понимающая внутренние схемы angel:// и search:///."""

    def __init__(self, parent: QObject, browser: "BrowserWindow") -> None:  # type: ignore[name-defined]
        super().__init__(parent)
        self.browser = browser


class BrowserView(QWebEngineView):
    """Вкладка с собственной страницей и отслеживанием заголовка."""

    def __init__(self, browser: "BrowserWindow") -> None:
        super().__init__(browser)
        self.browser = browser
        self.page_obj = BrowserPage(self, browser)
        self.setPage(self.page_obj)
        self.bridge = PageBridge(self)
        channel = QWebChannel(self.page_obj)
        self.page_obj.setWebChannel(channel)
        channel.registerObject("angelBridge", self.bridge)
        self.page_obj.runJavaScript(
            "window.angelSearch = (q) => window.angelBridge.search(q);"
            "window.angelSaveNote = (t) => window.angelBridge.saveNote(t);"
            "window.angelSetNote = (t) => { const a = document.getElementById('noteArea'); if (a) a.value = t; };"
            "window.angelRefreshStats = () => window.angelBridge.refreshStats();"
            "window.angelUpdateStats = (cpu, ram) => {"
            " const c = document.getElementById('cpu'), r = document.getElementById('ram');"
            " if (c) c.textContent = cpu.toFixed(0) + '%';"
            " if (r) r.textContent = ram.toFixed(0) + '%';"
            " const cb = document.getElementById('cpuBar'), rb = document.getElementById('ramBar');"
            " if (cb) cb.style.width = cpu + '%'; if (rb) rb.style.width = ram + '%';"
            "};"
        )
        self.loadFinished.connect(self._on_load_finished)
        self.urlChanged.connect(self._on_url_changed)
        self.titleChanged.connect(self._on_title_changed)
        self._set_start_page()

    def _set_start_page(self) -> None:
        html = (
            resources.simple_start_page()
            if self.browser.mode == "Простой"
            else resources.gaming_start_page(*self.browser.system_stats())
        )
        self.setHtml(html, QUrl(HOME_URL))
        self._apply_petal_settings(True)
        self._apply_petal_settings(False)

    def _apply_petal_settings(self, _: bool = False) -> None:
        script = (
            f"if (window.setPetalIntensity) window.setPetalIntensity({self.browser.data['petal_intensity']});"
            f"if (window.setPetalPaused) window.setPetalPaused({str(self.browser.data['petals_paused']).lower()});"
        )
        self.page().runJavaScript(script)

    def refresh_start_page(self) -> None:
        if self.url().toString().startswith(HOME_URL):
            self._set_start_page()

    def _on_load_finished(self, ok: bool) -> None:
        index = self.browser.tabs.indexOf(self)
        if index >= 0:
            self.browser.tabs.setTabText(index, self.title()[:38] or "Новая вкладка")
        self._apply_petal_settings()
        if self.url().toString().startswith(HOME_URL) and self.browser.mode == "Игровой":
            self._connect_notes()

    def _connect_notes(self) -> None:
        note = json.dumps(self.browser.data["notes"], ensure_ascii=False)
        self.page().runJavaScript(
            f"if (window.angelSetNote) window.angelSetNote({note});"
        )

    def _on_url_changed(self, url: QUrl) -> None:
        if self.browser.tabs.currentWidget() is self:
            self.browser.address.setText(url.toString())
        text = url.toString()
        if text and not text.startswith((HOME_URL, "search:///", "about:")):
            history = self.browser.data["history"]
            entry = {"url": text, "title": self.title() or text, "time": int(time.time())}
            history[:] = [h for h in history if h.get("url") != text]
            history.insert(0, entry)
            del history[200:]
            self.browser.data_changed = True

    def _on_title_changed(self, title: str) -> None:
        index = self.browser.tabs.indexOf(self)
        if index >= 0 and not self.url().toString().startswith(HOME_URL):
            self.browser.tabs.setTabText(index, title[:38] or "Вкладка")

    def navigate(self, text: str) -> None:
        """Переход по адресу или поиск через выбранный поисковик."""
        text = text.strip()
        if not text:
            return
        if text.startswith("angel://"):
            self._set_start_page()
            return
        if looks_like_url(text):
            self.setUrl(QUrl(normalize_url(text)))
        else:
            self.setUrl(resources.search_url(self.browser.data["engine"], text))

    def contextMenuEvent(self, event) -> None:  # noqa: N802 - Qt API
        menu = self.createStandardContextMenu()
        menu.addSeparator()
        add = menu.addAction("Добавить страницу в закладки")
        add.triggered.connect(lambda: self.browser.add_bookmark(self.url().toString(), self.title()))
        menu.exec(event.globalPos())


class MiniWindow(QWidget):
    """Окно быстрого сервиса поверх основного браузера."""

    def __init__(self, title: str, url: str, parent: QWidget) -> None:
        super().__init__(None, Qt.WindowType.Tool)
        self.setWindowTitle(f"AngelBrowser — {title}")
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.resize(900, 680)
        self.setStyleSheet("background: #18151c; color: #f3e8ee;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        view = QWebEngineView(self)
        profile = QWebEnginePage(self)
        view.setPage(profile)
        view.setUrl(QUrl(url))
        layout.addWidget(view, 1)
        bar = QHBoxLayout()
        bar.setContentsMargins(10, 4, 10, 4)
        hint = QLabel(f"{title} · быстрый доступ")
        hint.setStyleSheet("color:#9f8d99; font-size:12px;")
        bar.addWidget(hint)
        bar.addStretch()
        expand = QPushButton("Во вкладку")
        expand.setStyleSheet("background:#2b2533; color:#f3e8ee; border:1px solid #3d3347; border-radius:6px; padding:4px 10px;")
        expand.clicked.connect(lambda: (parent.add_tab(view.url().toString()), self.close()))
        bar.addWidget(expand)
        close = QPushButton("Закрыть")
        close.setStyleSheet("background:#e887a8; color:#18151c; border:0; border-radius:6px; padding:4px 12px; font-weight:700;")
        close.clicked.connect(self.close)
        bar.addWidget(close)
        wrapper = QWidget()
        wrapper.setFixedHeight(38)
        wrapper.setStyleSheet("background:#1d1922; border-top:1px solid #2f2837;")
        wrapper.setLayout(bar)
        layout.addWidget(wrapper, 0)
        geo = parent.geometry()
        self.move(max(20, geo.right() - 920), max(20, geo.top() + 60))


class BrowserWindow(QMainWindow):
    """Главное окно браузера."""

    def __init__(self) -> None:
        super().__init__()
        self.data = load_data()
        self.data_changed = False
        self.oauth = OAuthManager(self)
        self.profile_card: ProfileCard | None = None
        self.setWindowTitle("AngelBrowser — сакура в каждом окне")
        self.setWindowIcon(self._make_icon())
        self.resize(1280, 820)
        self.setObjectName("appRoot")

        self._apply_theme()
        self._build_chrome()
        self._build_sidebar()
        self._build_tabs()
        self._build_petals()
        self._build_status()
        self._restore_session()
        self._start_timers()

    # ---------- Вспомогательное ----------
    def _make_icon(self) -> QIcon:
        pix = QPixmap(64, 64)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QBrush(QColor("#ff6fb5")))
        painter.setPen(Qt.PenStyle.NoPen)
        for angle in range(0, 360, 72):
            painter.save()
            painter.translate(32, 32)
            painter.rotate(angle)
            painter.drawEllipse(QPoint(0, -17), 9, 16)
            painter.restore()
        painter.setBrush(QBrush(QColor("#ffe08a")))
        painter.drawEllipse(26, 26, 12, 12)
        painter.end()
        return QIcon(pix)

    @property
    def mode(self) -> str:
        return self.data["mode"]

    @property
    def theme(self) -> Theme:
        return GAMING if self.mode == "Игровой" else SIMPLE

    def system_stats(self) -> tuple[float, float]:
        try:
            cpu = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory().percent
        except Exception:  # pragma: no cover - безопасный резерв
            cpu = ram = 0.0
        return cpu, ram

    def _apply_theme(self) -> None:
        self.setStyleSheet(stylesheet(self.theme))

    def _persist(self) -> None:
        if self.data_changed:
            save_data(self.data)
            self.data_changed = False

    def _start_timers(self) -> None:
        self.save_timer = QTimer(self)
        self.save_timer.timeout.connect(self._persist)
        self.save_timer.start(4000)
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._update_stats)
        self.stats_timer.start(2500)

    def _update_stats(self) -> None:
        cpu, ram = self.system_stats()
        self.cpu_label.setText(f"CPU {cpu:.0f}%")
        self.ram_label.setText(f"RAM {ram:.0f}%")
        current = self.tabs.currentWidget()
        if (
            current is not None
            and self.mode == "Игровой"
            and current.url().toString().startswith(HOME_URL)
        ):
            current.page().runJavaScript(
                f"if (window.angelUpdateStats) window.angelUpdateStats({cpu:.1f}, {ram:.1f});"
            )

    # ---------- Построение интерфейса ----------
    def _build_chrome(self) -> None:
        chrome = QWidget()
        chrome.setObjectName("chromeBar")
        root = QHBoxLayout(chrome)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        self.side_toggle = QToolButton()
        self.side_toggle.setText("☰")
        self.side_toggle.setToolTip("Показать или скрыть панель сервисов")
        self.side_toggle.setCheckable(True)
        self.side_toggle.setChecked(True)
        self.side_toggle.clicked.connect(self.toggle_sidebar)
        root.addWidget(self.side_toggle)

        for text, slot, tip in (
            ("←", self.go_back, "Назад"),
            ("→", self.go_forward, "Вперёд"),
            ("⟳", self.reload_page, "Обновить"),
            ("⌂", self.go_home, "Домой"),
        ):
            btn = QToolButton()
            btn.setText(text)
            btn.setToolTip(tip)
            btn.clicked.connect(slot)
            root.addWidget(btn)

        self.address = QLineEdit()
        self.address.setPlaceholderText("Введите адрес сайта или поисковый запрос")
        self.address.returnPressed.connect(self.on_address_entered)
        root.addWidget(self.address, 1)

        self.engine_button = QPushButton(self.data["engine"])
        self.engine_button.setObjectName("engineButton")
        self.engine_button.setToolTip("Выбрать поисковую систему по умолчанию")
        self.engine_button.clicked.connect(self.show_engine_menu)
        root.addWidget(self.engine_button)

        self.mode_button = QPushButton()
        self.mode_button.setObjectName("modeButton")
        self.mode_button.clicked.connect(self.toggle_mode)
        root.addWidget(self.mode_button)

        more = QToolButton()
        more.setText("⋮")
        more.setToolTip("Закладки, история и настройки")
        more.clicked.connect(self.show_main_menu)
        root.addWidget(more)

        self.avatar_slots: dict[str, AvatarSlot] = {}
        for provider in PROVIDERS:
            slot = AvatarSlot(provider, self)
            slot.clicked.connect(self.on_avatar_clicked)
            root.addWidget(slot)
            self.avatar_slots[provider] = slot

        self.update_mode_button()

        self.setMenuWidget(chrome)
        self.petal_host = chrome

    def _build_sidebar(self) -> None:
        dock = QDockWidget("Сервисы", self)
        dock.setObjectName("servicesDock")
        dock.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        dock.setAllowedAreas(Qt.DockWidgetArea.LeftDockWidgetArea)
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(10)
        title = QLabel("Быстрые сервисы")
        title.setStyleSheet("font-size:15px; font-weight:700;")
        layout.addWidget(title)
        for provider, items in resources.SERVICES:
            label = QLabel(provider)
            label.setStyleSheet("font-size:11px; letter-spacing:1px; opacity:.75; margin-top:6px;")
            layout.addWidget(label)
            for name, url in items:
                btn = QPushButton(f"  {name}  ")
                btn.setToolTip(f"Открыть {provider} {name} в мини-окне")
                btn.clicked.connect(
                    lambda checked=False, n=name, u=url: self.open_mini(n, u)
                )
                layout.addWidget(btn)
        layout.addStretch()
        intensity = QLabel("Интенсивность лепестков")
        intensity.setStyleSheet("font-size:11px; opacity:.75;")
        layout.addWidget(intensity)
        slider = QSlider(Qt.Orientation.Horizontal)
        slider.setRange(0, 100)
        slider.setValue(self.data["petal_intensity"])
        slider.valueChanged.connect(self.on_intensity_changed)
        layout.addWidget(slider)
        pause = QPushButton("Пауза анимации")
        pause.setCheckable(True)
        pause.setChecked(self.data["petals_paused"])
        pause.clicked.connect(self.on_pause_animation)
        layout.addWidget(pause)
        dock.setWidget(inner)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self.side_dock = dock

    def _build_tabs(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.setDocumentMode(False)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.on_tab_changed)
        self.setCentralWidget(self.tabs)
        self.add_tab(HOME_URL)

    def _build_petals(self) -> None:
        self.overlay = PetalOverlay(self.petal_host)
        self.overlay.apply_theme(self.theme)
        self.overlay.set_intensity(self.data["petal_intensity"])
        self.overlay.set_paused(self.data["petals_paused"])

    def _build_status(self) -> None:
        bar = self.statusBar()
        self.cpu_label = QLabel()
        self.ram_label = QLabel()
        tip = QLabel("Лепестки сакуры · локальные данные · UTF-8")
        bar.addWidget(tip)
        bar.addPermanentWidget(self.cpu_label)
        bar.addPermanentWidget(self.ram_label)
        self._update_stats()

    def _restore_session(self) -> None:
        self.navigate_current(self.data.get("last_url", HOME_URL), remember=False)

    # ---------- Вкладки и навигация ----------
    def add_tab(self, url: str = HOME_URL) -> BrowserView:
        view = BrowserView(self)
        index = self.tabs.addTab(view, "Новая вкладка")
        self.tabs.setCurrentIndex(index)
        if url == HOME_URL:
            view._set_start_page()
        else:
            view.setUrl(QUrl(normalize_url(url)))
        return view

    def close_tab(self, index: int) -> None:
        if self.tabs.count() <= 1:
            self.tabs.widget(0)._set_start_page()
            return
        widget = self.tabs.widget(index)
        self.tabs.removeTab(index)
        if widget is not None:
            widget.deleteLater()

    def current_view(self) -> BrowserView | None:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, BrowserView) else None

    def navigate_current(self, text: str, remember: bool = True) -> None:
        view = self.current_view()
        if view is None:
            return
        view.navigate(text)
        if remember:
            self.data["last_url"] = text
            self.data_changed = True

    def on_address_entered(self) -> None:
        self.navigate_current(self.address.text())

    def on_tab_changed(self, index: int) -> None:
        view = self.current_view()
        if view is not None:
            self.address.setText(view.url().toString())

    def go_back(self) -> None:
        view = self.current_view()
        if view:
            view.back()

    def go_forward(self) -> None:
        view = self.current_view()
        if view:
            view.forward()

    def reload_page(self) -> None:
        view = self.current_view()
        if view:
            view.reload()

    def go_home(self) -> None:
        self.navigate_current(HOME_URL)

    # ---------- Режимы и тема ----------
    def update_mode_button(self) -> None:
        self.mode_button.setText(
            "🌸 Простой режим" if self.mode == "Простой" else "🌙 Игровой режим"
        )

    def toggle_mode(self) -> None:
        self.data["mode"] = "Игровой" if self.mode == "Простой" else "Простой"
        self.data_changed = True
        self._apply_theme()
        self.update_mode_button()
        self.overlay.apply_theme(self.theme)
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if isinstance(view, BrowserView):
                view.refresh_start_page()
        self._update_stats()
        self.statusBar().showMessage(f"Активна тема: {self.theme.name}", 3000)

    # ---------- Аккаунты ----------
    def refresh_avatar_slots(self) -> None:
        for slot in getattr(self, "avatar_slots", {}).values():
            slot.refresh()

    def close_profile_card(self) -> None:
        if self.profile_card is not None:
            self.profile_card.close()
            self.profile_card.deleteLater()
            self.profile_card = None

    def on_avatar_clicked(self, provider: str) -> None:
        self.close_profile_card()
        if self.oauth.is_bound(provider):
            card = ProfileCard(provider, self)
            self.profile_card = card
            card.show_under(self.avatar_slots[provider])
        else:
            self.oauth.login(provider)
            self.refresh_avatar_slots()

    def toggle_demo_mode(self, checked: bool) -> None:
        self.oauth.set_demo_mode(bool(checked))
        label = "включён" if checked else "выключен"
        self.statusBar().showMessage(f"Демо-режим аккаунтов {label}", 3000)

    def show_oauth_setup(self) -> None:
        QMessageBox.information(
            self,
            "Настройка входов",
            "Файл настроек OAuth:\n\n"
            f"{self.oauth.config_path}\n\n"
            "Для каждого провайдера укажите client_id (и client_secret для Яндекса), "
            "а также зарегистрируйте указанный redirect URI в приложении провайдера.\n\n"
            "Токены и аватарки хранятся отдельно:\n"
            f"{self.oauth.base_dir}",
        )

    def on_intensity_changed(self, value: int) -> None:
        self.data["petal_intensity"] = value
        self.data_changed = True
        self.overlay.set_intensity(value)
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if isinstance(view, BrowserView):
                view._apply_petal_settings()

    def on_pause_animation(self, checked: bool) -> None:
        self.data["petals_paused"] = bool(checked)
        self.data_changed = True
        self.overlay.set_paused(bool(checked))
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            if isinstance(view, BrowserView):
                view._apply_petal_settings()

    # ---------- Поисковик ----------
    def show_engine_menu(self) -> None:
        menu = QMenu(self)
        for engine in ENGINES:
            action = QAction(("✓ " if engine == self.data["engine"] else "   ") + engine, self)
            action.triggered.connect(lambda checked=False, e=engine: self.set_engine(e))
            menu.addAction(action)
        menu.exec(self.engine_button.mapToGlobal(self.engine_button.rect().bottomLeft()))

    def set_engine(self, engine: str) -> None:
        self.data["engine"] = engine
        self.data_changed = True
        self.engine_button.setText(engine)
        self.statusBar().showMessage(f"Поисковая система по умолчанию: {engine}", 3000)

    # ---------- Меню, закладки, история ----------
    def show_main_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Новая вкладка", lambda: self.add_tab())
        menu.addAction("Добавить закладку", self.add_current_bookmark)
        menu.addSeparator()
        menu.addAction("Закладки", self.show_bookmarks); menu.addAction("Пароли (импорт CSV)", lambda: passwords.PasswordManagerDialog(self).exec())
        menu.addAction("История посещений", self.show_history)
        menu.addSeparator()
        menu.addAction("О браузере", self.show_about)
        menu.exec(self.cursor().pos() if not self.cursor().pos().isNull() else self.mapToGlobal(QPoint(20, 60)))

    def add_current_bookmark(self) -> None:
        view = self.current_view()
        if view is None:
            return
        url = view.url().toString()
        if url.startswith(HOME_URL):
            self.statusBar().showMessage("Стартовую страницу нельзя добавить в закладки", 2500)
            return
        self.add_bookmark(url, view.title())

    def add_bookmark(self, url: str, title: str) -> None:
        if not url or url.startswith((HOME_URL, "search:///")):
            return
        bookmarks = self.data["bookmarks"]
        if any(b.get("url") == url for b in bookmarks):
            self.statusBar().showMessage("Эта страница уже есть в закладках", 2500)
            return
        bookmarks.append({"url": url, "title": title or url})
        self.data_changed = True
        self._persist()
        self.statusBar().showMessage(f"Закладка добавлена: {title or url}", 2500)

    def _show_list_dialog(self, title: str, items: list[dict]) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(f"AngelBrowser — {title}")
        dialog.resize(680, 480)
        layout = QVBoxLayout(dialog)
        listing = QListWidget()
        for item in items:
            label = f"{item.get('title', 'Без названия')} — {item.get('url', '')}"
            listing.addItem(label)
        layout.addWidget(listing)
        buttons = QHBoxLayout()
        open_btn = QPushButton("Открыть выбранное")
        delete_btn = QPushButton("Удалить выбранное")
        close_btn = QPushButton("Закрыть")
        buttons.addWidget(open_btn)
        buttons.addWidget(delete_btn)
        buttons.addStretch()
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
        dialog.setLayout(layout)

        def open_selected() -> None:
            row = listing.currentRow()
            if 0 <= row < len(items):
                self.navigate_current(items[row]["url"])
                dialog.accept()

        def delete_selected() -> None:
            row = listing.currentRow()
            if 0 <= row < len(items):
                key = "bookmarks" if title == "Закладки" else "history"
                self.data[key].pop(row)
                self.data_changed = True
                self._persist()
                listing.takeItem(row)
                items.pop(row)

        open_btn.clicked.connect(open_selected)
        listing.itemDoubleClicked.connect(lambda: open_selected())
        delete_btn.clicked.connect(delete_selected)
        close_btn.clicked.connect(dialog.reject)
        dialog.exec()

    def show_bookmarks(self) -> None:
        self._show_list_dialog("Закладки", list(self.data["bookmarks"]))

    def show_history(self) -> None:
        self._show_list_dialog("История посещений", list(self.data["history"]))

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "О браузере",
            "AngelBrowser\n\n"
            "Настольный браузер с тёмной и светлой темой «Сакура».\n"
            "Данные хранятся локально в angelbrowser_data.json (UTF-8).\n"
            "Поиск: Яндекс, Google, Bing.",
        )

    def open_mini(self, title: str, url: str) -> None:
        window = MiniWindow(title, url, self)
        window.show()
        if not hasattr(self, "_mini_windows"):
            self._mini_windows = []
        self._mini_windows.append(window)
        window.destroyed.connect(lambda: None)

    def toggle_sidebar(self, checked: bool) -> None:
        self.side_dock.setVisible(bool(checked))

    def show_engine_help(self) -> None:
        self.statusBar().showMessage(
            "Нажмите кнопку поисковика рядом с адресной строкой, чтобы сменить систему", 4000
        )

    # ---------- Закрытие ----------
    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        view = self.current_view()
        if view is not None:
            self.data["last_url"] = view.url().toString()
        self._persist()
        super().closeEvent(event)


def main() -> int:
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts, True)
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--enable-gpu --no-sandbox")
    app = QApplication(sys.argv)
    app.setApplicationName("AngelBrowser")
    app.setApplicationDisplayName("AngelBrowser")
    app.setFont(QFont("Segoe UI", 10))
    window = BrowserWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
