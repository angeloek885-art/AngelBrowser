"""Аватарки аккаунтов в шапке и выпадающие карточки профилей."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import (
    QClipboard,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .oauth import PROVIDER_INFO, account_names
from .theme import Theme, stylesheet

if TYPE_CHECKING:  # pragma: no cover
    from .main import BrowserWindow
    from .oauth import OAuthManager


def circular_pixmap(
    source: QPixmap | None,
    size: int,
    letter: str,
    color: str,
    border: QColor,
    badge: bool = True,
) -> QPixmap:
    """Круглая аватарка с рамкой сакуры и мини-значком сервиса."""
    result = QPixmap(size, size)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    clip = QPainterPath()
    clip.addEllipse(0, 0, size, size)
    painter.setClipPath(clip)
    if source is not None and not source.isNull():
        scaled = source.scaled(
            size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation,
        )
        painter.drawPixmap((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    else:
        painter.fillRect(0, 0, size, size, QColor(color))
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Segoe UI", max(12, size // 2), QFont.Weight.Bold))
        painter.drawText(QRect(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, letter)

    painter.setClipping(False)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(border, 2.2))
    painter.drawEllipse(1, 1, size - 2, size - 2)

    if badge:
        diameter = max(13, int(size * 0.36))
        x = size - diameter - 1
        y = size - diameter - 1
        painter.setBrush(QColor(color))
        painter.setPen(QPen(QColor("#ffffff"), 1.4))
        painter.drawEllipse(x, y, diameter, diameter)
        painter.setPen(QColor("#ffffff"))
        painter.setFont(QFont("Segoe UI", max(7, diameter - 5), QFont.Weight.Bold))
        painter.drawText(QRect(x, y, diameter, diameter), Qt.AlignmentFlag.AlignCenter, letter)
    painter.end()
    return result


class AvatarSlot(QWidget):
    """Один из трёх слотов в правом верхнем углу шапки."""

    clicked = pyqtSignal(str)

    def __init__(self, provider: str, browser: "BrowserWindow") -> None:
        super().__init__(browser)
        self.provider = provider
        self.browser = browser
        self.setFixedSize(46, 46)
        self.setToolTip(f"Войти в {provider}")

        self.button = QToolButton(self)
        self.button.setGeometry(4, 4, 38, 38)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setStyleSheet(
            "QToolButton { background: transparent; border: none; padding: 0; }"
        )
        self.button.clicked.connect(lambda: self.clicked.emit(self.provider))
        self.refresh()

    def refresh(self) -> None:
        """Перерисовывает слот в соответствии с состоянием аккаунта."""
        oauth: "OAuthManager" = self.browser.oauth
        theme: Theme = self.browser.theme
        info = PROVIDER_INFO[self.provider]
        bound = oauth.is_bound(self.provider)
        path = oauth.avatar_path(self.provider)
        source = QPixmap(str(path)) if path else None
        border = QColor(theme.accent) if bound else QColor(info["color"])
        pixmap = circular_pixmap(
            source, 38, info["badge"], info["color"], border, badge=bound
        )
        self.button.setIcon(QIcon(pixmap))
        self.button.setIconSize(pixmap.size())
        if bound:
            profile = oauth.profile(self.provider) or {}
            name, nickname = account_names(self.provider, profile)
            mark = " [демо]" if profile.get("_demo") else ""
            self.setToolTip(f"{name} ({nickname}) — {self.provider}{mark}\nОткрыть карточку профиля")
        else:
            self.setToolTip(f"Войти в {self.provider}")


class ProfileCard(QFrame):
    """Полупрозрачная карточка с данными одного аккаунта."""

    def __init__(self, provider: str, browser: "BrowserWindow") -> None:
        super().__init__(None, Qt.WindowType.Popup)
        self.setObjectName("profileCard")
        self.provider = provider
        self.browser = browser
        self.setMinimumWidth(370)
        self.setMaximumWidth(430)
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 14)
        root.setSpacing(10)

        header = QHBoxLayout()
        header.setSpacing(12)
        self.avatar_label = QLabel()
        self.avatar_label.setFixedSize(72, 72)
        header.addWidget(self.avatar_label)
        names = QVBoxLayout()
        names.setSpacing(2)
        self.name_label = QLabel()
        self.name_label.setObjectName("cardName")
        self.nick_label = QLabel()
        self.nick_label.setObjectName("cardNick")
        names.addWidget(self.name_label)
        names.addWidget(self.nick_label)
        header.addLayout(names, 1)
        root.addLayout(header)

        email_row = QHBoxLayout()
        self.email_label = QLabel()
        self.email_label.setObjectName("cardEmail")
        self.email_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.copy_button = QPushButton("Скопировать")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.clicked.connect(self.copy_email)
        email_row.addWidget(self.email_label, 1)
        email_row.addWidget(self.copy_button)
        root.addLayout(email_row)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setObjectName("cardDivider")
        root.addWidget(line)

        self.fields_area = QScrollArea()
        self.fields_area.setObjectName("fieldsArea")
        self.fields_area.setWidgetResizable(True)
        self.fields_area.setMaximumHeight(260)
        self.fields_widget = QWidget()
        self.fields_layout = QVBoxLayout(self.fields_widget)
        self.fields_layout.setContentsMargins(2, 2, 2, 2)
        self.fields_layout.setSpacing(5)
        self.fields_area.setWidget(self.fields_widget)
        root.addWidget(self.fields_area)

        buttons = QHBoxLayout()
        self.refresh_button = QPushButton("Обновить данные")
        self.refresh_button.clicked.connect(self.refresh_account)
        self.logout_button = QPushButton("Выйти из аккаунта")
        self.logout_button.setObjectName("logoutButton")
        self.logout_button.clicked.connect(self.logout_account)
        buttons.addWidget(self.refresh_button)
        buttons.addWidget(self.logout_button)
        root.addLayout(buttons)

        self.apply_theme()
        self.render_data()

    # ---------- Содержимое ----------
    def apply_theme(self) -> None:
        theme: Theme = self.browser.theme
        self.setStyleSheet(
            stylesheet(theme)
            + f"""
            QFrame#profileCard {{
                background: {theme.panel_bg};
                border: 1px solid {theme.tab_border};
                border-radius: 16px;
            }}
            QLabel#cardName {{ font-size: 17px; font-weight: 700; }}
            QLabel#cardNick {{ color: {theme.text_muted}; font-size: 12px; }}
            QLabel#cardEmail {{ font-size: 12px; color: {theme.accent}; }}
            QFrame#cardDivider {{ color: {theme.divider}; background: {theme.divider}; }}
            QScrollArea#fieldsArea {{ background: transparent; border: none; }}
            QLabel#fieldLabel {{ font-size: 12px; color: {theme.text}; }}
            QPushButton#copyButton {{ padding: 4px 10px; font-size: 11px; }}
            QPushButton#logoutButton {{ background: {theme.danger}; color: #ffffff;
                border: none; border-radius: 9px; padding: 6px 12px; font-weight: 700; }}
            """
        )

    def render_data(self) -> None:
        oauth = self.browser.oauth
        profile = oauth.profile(self.provider) or {}
        info = PROVIDER_INFO[self.provider]
        theme = self.browser.theme

        path = oauth.avatar_path(self.provider)
        source = QPixmap(str(path)) if path else None
        self.avatar_label.setPixmap(
            circular_pixmap(
                source, 72, info["badge"], info["color"], QColor(theme.accent), badge=True
            )
        )

        full, nickname = account_names(self.provider, profile)
        self.name_label.setText(full)
        self.nick_label.setText(f"Никнейм/логин: {nickname}")
        email = (
            profile.get("default_email") or profile.get("email")
            or profile.get("mail") or profile.get("userPrincipalName") or "—"
        )
        self.email_label.setText(f"Email: {email}")
        self._email = "" if email == "—" else str(email)

        while self.fields_layout.count():
            item = self.fields_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for name, value in oauth.visible_fields(self.provider):
            label = QLabel(f"{name} — {value}")
            label.setObjectName("fieldLabel")
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.fields_layout.addWidget(label)
        self.fields_layout.addStretch()

        if profile.get("_demo"):
            self.setWindowTitle(f"{self.provider} — демо-профиль")
        else:
            self.setWindowTitle(f"{self.provider} — профиль")

    def copy_email(self) -> None:
        if not getattr(self, "_email", ""):
            return
        QApplication.clipboard().setText(self._email, QClipboard.Mode.Clipboard)
        self.browser.statusBar().showMessage("Email скопирован в буфер обмена", 2500)

    def refresh_account(self) -> None:
        self.browser.oauth.refresh(self.provider)
        self.render_data()

    def logout_account(self) -> None:
        self.browser.oauth.logout(self.provider)
        self.close()

    def show_under(self, anchor: QWidget) -> None:
        """Показывает карточку под слотом с учётом границ экрана."""
        self.apply_theme()
        self.render_data()
        self.adjustSize()
        position = anchor.mapToGlobal(QPoint(0, anchor.height() + 6))
        screen = QApplication.screenAt(anchor.mapToGlobal(QPoint(0, 0)))
        if screen is not None:
            area = screen.availableGeometry()
            x = min(position.x(), area.right() - self.width() - 8)
            y = min(position.y(), area.bottom() - self.height() - 8)
            position = QPoint(max(area.left() + 8, x), max(area.top() + 8, y))
        self.move(position)
        self.show()
