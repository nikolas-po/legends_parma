"""Таблицы стилей Qt (QSS) приложения. Все цвета и отступы интерфейса собраны здесь.

Логика виджетов не должна содержать строк стилей: вызывающий код берёт стиль отсюда.
"""
from __future__ import annotations

INVALID_FIELD_STYLE = "border: 2px solid #e74c3c;"
VALID_FIELD_STYLE = ""

LANGUAGE_SWITCH_FRAME_STYLE = (
    "QFrame#languageSwitch { background: #EDE6D9; border: 1px solid #D4CBBE; border-radius: 14px; } "
    "QMainWindow[theme=\"dark\"] QFrame#languageSwitch { background: #34312C; border: 1px solid #4A453E; }"
)


def language_indicator_style(color: str) -> str:
    """Подсветка выбранного языка в переключателе RU/EN."""
    return f"QFrame {{ background: {color}; border-radius: 11px; }}"


def language_button_style(text_color: str) -> str:
    """Кнопка RU или EN в переключателе; text_color задаёт выбранное/обычное состояние."""
    return (
        "QPushButton { border: none; background: transparent; "
        f"color: {text_color}; font-size: 9pt; font-weight: 600; border-radius: 11px; }}"
    )


def language_button_base_style() -> str:
    """Общее оформление кнопок переключателя: наведение и тёмная тема."""
    return (
        "QPushButton { border: none; background: transparent; color: #6B6560; "
        "font-size: 9pt; font-weight: 600; border-radius: 11px; } "
        "QPushButton:hover { color: #2C2A26; } "
        "QMainWindow[theme=\"dark\"] QPushButton { color: #A8A096; } "
        "QMainWindow[theme=\"dark\"] QPushButton:hover { color: #ECE7DE; }"
    )
