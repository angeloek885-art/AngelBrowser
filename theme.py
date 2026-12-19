"""Темы оформления браузера AngelBrowser."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    """Набор цветов для режима оформления."""

    name: str
    window_bg: str
    panel_bg: str
    tab_bg: str
    tab_active_bg: str
    tab_border: str
    text: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_text: str
    field_bg: str
    field_border: str
    divider: str
    button_bg: str
    button_hover: str
    danger: str
    petal: str
    petal_alpha: int
    shadow: str


SIMPLE = Theme(
    name="Простой режим",
    window_bg="#18151c",
    panel_bg="rgba(29, 25, 34, 240)",
    tab_bg="rgba(38, 33, 45, 215)",
    tab_active_bg="#2b2533",
    tab_border="#3d3347",
    text="#f3e8ee",
    text_muted="#9f8d99",
    accent="#e887a8",
    accent_hover="#f29eb9",
    accent_text="#18151c",
    field_bg="#221e28",
    field_border="#3d3347",
    divider="#2f2837",
    button_bg="rgba(44, 38, 52, 200)",
    button_hover="#383042",
    danger="#d95b76",
    petal="#f5a9c1",
    petal_alpha=120,
    shadow="rgba(0, 0, 0, 120)",
)

GAMING = Theme(
    name="Игровой режим",
    window_bg="#150b1b",
    panel_bg="rgba(28, 12, 38, 240)",
    tab_bg="rgba(45, 20, 58, 220)",
    tab_active_bg="#381546",
    tab_border="#7b2d62",
    text="#ffe9f5",
    text_muted="#b98aa9",
    accent="#ff3d9a",
    accent_hover="#ff6fb5",
    accent_text="#160818",
    field_bg="#25102f",
    field_border="#7b2d62",
    divider="#4a1f52",
    button_bg="rgba(70, 28, 84, 200)",
    button_hover="#5a235f",
    danger="#ff5470",
    petal="#ff5fa8",
    petal_alpha=130,
    shadow="rgba(0, 0, 0, 140)",
)


def stylesheet(theme: Theme) -> str:
    """Генератор QSS для заданной темы."""
    return f"""
    QWidget#appRoot {{
        background: {theme.window_bg};
        color: {theme.text};
    }}
    QWidget#chromeBar {{
        background: {theme.panel_bg};
        border-bottom: 1px solid {theme.divider};
    }}
    QToolButton, QPushButton {{
        background: {theme.button_bg};
        color: {theme.text};
        border: 1px solid {theme.field_border};
        border-radius: 9px;
        padding: 5px 10px;
        font-family: 'Segoe UI';
        font-size: 13px;
    }}
    QToolButton:hover, QPushButton:hover {{
        background: {theme.button_hover};
    }}
    QToolButton:pressed, QPushButton:pressed {{
        background: {theme.accent};
        color: {theme.accent_text};
    }}
    QToolButton:checked {{
        background: {theme.accent};
        color: {theme.accent_text};
        border-color: {theme.accent};
    }}
    QPushButton#modeButton {{
        background: {theme.accent};
        color: {theme.accent_text};
        border: 1px solid {theme.accent};
        border-radius: 12px;
        padding: 6px 14px;
        font-weight: 700;
    }}
    QPushButton#engineButton {{
        background: transparent;
        color: {theme.accent};
        border: 1px solid {theme.accent};
        border-radius: 8px;
        padding: 4px 9px;
        font-weight: 700;
        min-width: 42px;
    }}
    QLineEdit {{
        background: {theme.field_bg};
        color: {theme.text};
        border: 1px solid {theme.field_border};
        border-radius: 11px;
        padding: 6px 12px;
        selection-background-color: {theme.accent};
        selection-color: {theme.accent_text};
        font-family: 'Segoe UI';
        font-size: 13px;
    }}
    QLineEdit:focus {{
        border: 2px solid {theme.accent};
    }}
    QTabBar::tab {{
        background: {theme.tab_bg};
        color: {theme.text_muted};
        border: 1px solid {theme.tab_border};
        border-top-left-radius: 12px;
        border-top-right-radius: 12px;
        padding: 8px 12px;
        min-width: 100px;
        max-width: 220px;
        margin-right: 3px;
        font-family: 'Segoe UI';
        font-size: 12px;
    }}
    QTabBar::tab:selected {{
        background: {theme.tab_active_bg};
        color: {theme.text};
        border-bottom-color: {theme.tab_active_bg};
        font-weight: 700;
    }}
    QTabBar::tab:hover:!selected {{
        background: {theme.button_hover};
    }}
    QTabBar::close-button {{
        image: none;
        subcontrol-origin: margin;
        subcontrol-position: right center;
        width: 14px;
        height: 14px;
    }}
    QTabBar::close-button:hover {{ background: {theme.danger}; border-radius: 4px; }}
    QMenu {{
        background: {theme.panel_bg};
        color: {theme.text};
        border: 1px solid {theme.tab_border};
        border-radius: 10px;
        padding: 6px;
    }}
    QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {theme.accent}; color: {theme.accent_text}; }}
    QListWidget {{
        background: {theme.field_bg};
        color: {theme.text};
        border: 1px solid {theme.field_border};
        border-radius: 10px;
        padding: 6px;
    }}
    QListWidget::item {{ border-radius: 7px; padding: 6px; }}
    QListWidget::item:selected {{ background: {theme.accent}; color: {theme.accent_text}; }}
    QTextEdit {{
        background: {theme.field_bg};
        color: {theme.text};
        border: 1px solid {theme.field_border};
        border-radius: 10px;
        padding: 8px;
        font-family: 'Consolas';
        font-size: 12px;
    }}
    QLabel {{ color: {theme.text}; font-family: 'Segoe UI'; }}
    QScrollBar:vertical {{
        background: transparent;
        width: 9px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: {theme.accent};
        border-radius: 4px;
        min-height: 24px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QSplitter::handle {{ background: {theme.divider}; }}
    QProgressBar {{
        background: {theme.field_bg};
        border: 1px solid {theme.field_border};
        border-radius: 7px;
        text-align: center;
        height: 12px;
        color: {theme.text};
        font-size: 9px;
    }}
    QProgressBar::chunk {{ background: {theme.accent}; border-radius: 6px; }}
    QDockWidget {{
        titlebar-close-icon: none;
        color: {theme.text};
    }}
    QDockWidget::title {{
        background: {theme.panel_bg};
        border-bottom: 1px solid {theme.divider};
        padding: 6px;
    }}
    """
