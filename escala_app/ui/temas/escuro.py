"""Identidade visual escura (grafite, preto e roxo) com alto contraste e acessibilidade por ícones/textos."""

from __future__ import annotations

from escala_app.dominio.modelos import Semaforo

PALETA = {
    "bg_root": "#0D0E14",
    "bg_sidebar": "#11131C",
    "bg_surface": "#161925",
    "bg_card": "#1C2030",
    "bg_card_hover": "#23283C",
    "bg_input": "#121520",
    "border": "#2B3046",
    "border_strong": "#3C4361",
    "accent": "#7C5CFF",
    "accent_hover": "#9378FF",
    "accent_pressed": "#6243E8",
    "accent_soft": "#261F47",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "verde": "#22C55E",
    "verde_bg": "#122B1E",
    "amarelo": "#F59E0B",
    "amarelo_bg": "#2E2210",
    "vermelho": "#EF4444",
    "vermelho_bg": "#331419",
    "cinza": "#64748B",
    "cinza_bg": "#1F2430",
    "intervalo": "#FACC15",
}

SEMAFORO_VISUAL = {
    Semaforo.VERDE: ("#22C55E", "#122B1E", "✓", "Permitido"),
    Semaforo.AMARELO: ("#F59E0B", "#2E2210", "▲", "Condicional"),
    Semaforo.VERMELHO: ("#EF4444", "#331419", "✕", "Irregular"),
    Semaforo.CINZA: ("#64748B", "#1F2430", "○", "Não avaliado"),
}


QSS_TEMA_ESCURO = f"""
QMainWindow, QDialog {{
    background-color: {PALETA['bg_root']};
    color: {PALETA['text_primary']};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}

QWidget {{
    color: {PALETA['text_primary']};
    font-family: "Segoe UI", "Inter", sans-serif;
}}

QFrame#Sidebar {{
    background-color: {PALETA['bg_sidebar']};
    border-right: 1px solid {PALETA['border']};
}}

QFrame#Card, QFrame#Panel {{
    background-color: {PALETA['bg_surface']};
    border: 1px solid {PALETA['border']};
    border-radius: 10px;
}}

QFrame#CardInner {{
    background-color: {PALETA['bg_card']};
    border: 1px solid {PALETA['border']};
    border-radius: 8px;
}}

QPushButton#NavButton {{
    background-color: transparent;
    color: {PALETA['text_secondary']};
    border: none;
    border-radius: 8px;
    padding: 11px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {PALETA['accent_soft']};
    color: #D8CCFF;
    border-left: 3px solid {PALETA['accent']};
}}

QPushButton {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 600;
}}

QPushButton:hover {{
    background-color: {PALETA['bg_card_hover']};
    border-color: {PALETA['accent']};
}}

QPushButton:pressed {{
    background-color: {PALETA['accent_soft']};
}}

QPushButton:disabled {{
    color: {PALETA['text_muted']};
    background-color: {PALETA['bg_surface']};
    border-color: {PALETA['border']};
}}

QPushButton#PrimaryButton {{
    background-color: {PALETA['accent']};
    color: #FFFFFF;
    border: 1px solid {PALETA['accent_hover']};
}}

QPushButton#PrimaryButton:hover {{
    background-color: {PALETA['accent_hover']};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {PALETA['accent_pressed']};
}}

QPushButton#DangerButton {{
    background-color: #3A161B;
    color: #FCA5A5;
    border: 1px solid #7F1D1D;
}}

QPushButton#DangerButton:hover {{
    background-color: #531D24;
    border-color: #EF4444;
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit, QTextEdit, QPlainTextEdit {{
    background-color: {PALETA['bg_input']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border']};
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: {PALETA['accent']};
}}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus, QTextEdit:focus {{
    border-color: {PALETA['accent']};
}}

QComboBox::drop-down {{
    border: none;
    width: 22px;
}}

QComboBox QAbstractItemView {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    selection-background-color: {PALETA['accent_soft']};
}}

QTabWidget::pane {{
    border: 1px solid {PALETA['border']};
    background-color: {PALETA['bg_surface']};
    border-radius: 8px;
    top: -1px;
}}

QTabBar::tab {{
    background-color: {PALETA['bg_sidebar']};
    color: {PALETA['text_secondary']};
    border: 1px solid {PALETA['border']};
    border-bottom: none;
    border-top-left-radius: 7px;
    border-top-right-radius: 7px;
    padding: 8px 16px;
    margin-right: 3px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    background-color: {PALETA['bg_surface']};
    color: {PALETA['text_primary']};
    border-top: 2px solid {PALETA['accent']};
}}

QTabBar::tab:hover:!selected {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
}}

QTableWidget, QTreeWidget, QListWidget {{
    background-color: {PALETA['bg_input']};
    alternate-background-color: {PALETA['bg_surface']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border']};
    border-radius: 7px;
    gridline-color: {PALETA['border']};
    selection-background-color: {PALETA['accent_soft']};
    selection-color: #FFFFFF;
}}

QHeaderView {{
    background-color: {PALETA['bg_surface']};
    border: none;
}}

QHeaderView::section {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_secondary']};
    padding: 6px 8px;
    border: none;
    border-right: 1px solid {PALETA['border']};
    border-bottom: 1px solid {PALETA['border']};
    font-weight: 600;
    font-size: 12px;
}}

QTableCornerButton::section {{
    background-color: {PALETA['bg_card']};
    border: none;
    border-right: 1px solid {PALETA['border']};
    border-bottom: 1px solid {PALETA['border']};
}}

QTabBar QToolButton {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    border-radius: 4px;
}}

QTabBar QToolButton:hover {{
    background-color: {PALETA['accent_soft']};
}}

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QCheckBox {{
    color: {PALETA['text_primary']};
    spacing: 6px;
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border-radius: 4px;
    border: 1px solid {PALETA['border_strong']};
    background-color: {PALETA['bg_input']};
}}

QCheckBox::indicator:checked {{
    background-color: {PALETA['accent']};
    border-color: {PALETA['accent_hover']};
}}

QScrollBar:vertical {{
    background: {PALETA['bg_sidebar']};
    width: 10px;
    border-radius: 5px;
}}

QScrollBar::handle:vertical {{
    background: {PALETA['border_strong']};
    border-radius: 5px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: {PALETA['accent']};
}}

QScrollBar:horizontal {{
    background: {PALETA['bg_sidebar']};
    height: 10px;
    border-radius: 5px;
}}

QScrollBar::handle:horizontal {{
    background: {PALETA['border_strong']};
    border-radius: 5px;
    min-width: 28px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {PALETA['accent']};
}}

QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0px;
    height: 0px;
}}

QProgressBar {{
    background-color: {PALETA['bg_input']};
    border: 1px solid {PALETA['border']};
    border-radius: 5px;
    height: 10px;
    text-align: center;
    font-size: 10px;
}}

QProgressBar::chunk {{
    background-color: {PALETA['accent']};
    border-radius: 4px;
}}

QToolTip {{
    background-color: #1E2235;
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['accent']};
    padding: 6px 8px;
    border-radius: 6px;
    font-size: 12px;
}}

QMenu {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    border-radius: 6px;
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 18px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: {PALETA['accent_soft']};
    color: #FFFFFF;
}}

QStatusBar {{
    background-color: {PALETA['bg_sidebar']};
    color: {PALETA['text_secondary']};
    border-top: 1px solid {PALETA['border']};
}}

QSplitter::handle {{
    background-color: {PALETA['border']};
}}
"""
