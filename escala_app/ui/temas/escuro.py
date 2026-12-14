"""Tema visual limpo, leve e minimalista (off-white, cinza suave, pastéis e lilás discreto)."""

from __future__ import annotations

from PySide6.QtGui import QColor

from escala_app.dominio.modelos import Semaforo

PALETA = {
    "bg_root": "#F6F8FB",
    "bg_sidebar": "#FFFFFF",
    "bg_surface": "#FFFFFF",
    "bg_card": "#F8FAFC",
    "bg_card_hover": "#F1F5F9",
    "bg_input": "#FFFFFF",
    "border": "#E2E8F0",
    "border_strong": "#CBD5E1",
    "accent": "#6D5CE7",
    "accent_hover": "#5B4AD4",
    "accent_pressed": "#4C3BC2",
    "accent_soft": "#EFEBFD",
    "text_primary": "#1E293B",
    "text_secondary": "#64748B",
    "text_muted": "#94A3B8",
    "verde": "#15803D",
    "verde_bg": "#DCFCE7",
    "amarelo": "#B45309",
    "amarelo_bg": "#FEF3C7",
    "vermelho": "#B91C1C",
    "vermelho_bg": "#FEE2E2",
    "cinza": "#64748B",
    "cinza_bg": "#F1F5F9",
    "intervalo": "#D97706",
}

SEMAFORO_VISUAL = {
    Semaforo.VERDE: ("#15803D", "#DCFCE7", "✓", "Regular"),
    Semaforo.AMARELO: ("#B45309", "#FEF3C7", "!", "Condicional"),
    Semaforo.VERMELHO: ("#B91C1C", "#FEE2E2", "✕", "Irregular"),
    Semaforo.CINZA: ("#64748B", "#F1F5F9", "·", "Não avaliado"),
}


def cor_pastel_bloco(cor_hex: str, eh_turno: bool = True) -> tuple[QColor, QColor, QColor]:
    """Converte uma cor de turno em paleta pastel leve: (fundo_suave, borda_suave, texto_escuro)."""
    if not eh_turno:
        c = QColor(cor_hex)
        if not c.isValid():
            return QColor("#F1F5F9"), QColor("#CBD5E1"), QColor("#475569")
        # Tons bem leves para descansos/ausências
        r = int(c.red() * 0.14 + 255 * 0.86)
        g = int(c.green() * 0.14 + 255 * 0.86)
        b = int(c.blue() * 0.14 + 255 * 0.86)
        rb = int(c.red() * 0.30 + 255 * 0.70)
        gb = int(c.green() * 0.30 + 255 * 0.70)
        bb = int(c.blue() * 0.30 + 255 * 0.70)
        return QColor(r, g, b), QColor(rb, gb, bb), c.darker(135)

    c = QColor(cor_hex)
    if not c.isValid():
        c = QColor("#3B82F6")
    # Fundo pastel bem leve (16% da cor + 84% branco)
    bg = QColor(
        int(c.red() * 0.16 + 255 * 0.84),
        int(c.green() * 0.16 + 255 * 0.84),
        int(c.blue() * 0.16 + 255 * 0.84),
    )
    # Borda suave (38% da cor + 62% branco)
    borda = QColor(
        int(c.red() * 0.38 + 255 * 0.62),
        int(c.green() * 0.38 + 255 * 0.62),
        int(c.blue() * 0.38 + 255 * 0.62),
    )
    # Texto escuro legível na mesma família de cor
    texto = QColor(
        int(c.red() * 0.45),
        int(c.green() * 0.45),
        int(c.blue() * 0.45),
    )
    return bg, borda, texto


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
    padding: 9px 12px;
    text-align: left;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#NavButton:hover {{
    background-color: {PALETA['bg_card_hover']};
    color: {PALETA['text_primary']};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {PALETA['accent_soft']};
    color: {PALETA['accent']};
    font-weight: 700;
}}

QPushButton {{
    background-color: #FFFFFF;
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
    background-color: {PALETA['bg_card']};
    border-color: {PALETA['border']};
}}

QPushButton#PrimaryButton {{
    background-color: {PALETA['accent']};
    color: #FFFFFF;
    border: 1px solid {PALETA['accent']};
}}

QPushButton#PrimaryButton:hover {{
    background-color: {PALETA['accent_hover']};
    border-color: {PALETA['accent_hover']};
}}

QPushButton#PrimaryButton:pressed {{
    background-color: {PALETA['accent_pressed']};
}}

QPushButton#DangerButton {{
    background-color: #FEF2F2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}}

QPushButton#DangerButton:hover {{
    background-color: #FEE2E2;
    border-color: #EF4444;
}}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateEdit, QTimeEdit, QTextEdit, QPlainTextEdit {{
    background-color: {PALETA['bg_input']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    border-radius: 7px;
    padding: 5px 9px;
    selection-background-color: {PALETA['accent_soft']};
    selection-color: {PALETA['text_primary']};
}}

QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus, QTextEdit:focus {{
    border-color: {PALETA['accent']};
}}

QComboBox::drop-down {{
    border: none;
    width: 22px;
}}

QComboBox QAbstractItemView {{
    background-color: #FFFFFF;
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    selection-background-color: {PALETA['accent_soft']};
    selection-color: {PALETA['accent']};
}}

QTabWidget::pane {{
    border: 1px solid {PALETA['border']};
    background-color: {PALETA['bg_surface']};
    border-radius: 10px;
    top: -1px;
}}

QTabBar::tab {{
    background-color: transparent;
    color: {PALETA['text_secondary']};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 8px 16px;
    margin-right: 4px;
    font-weight: 600;
}}

QTabBar::tab:selected {{
    color: {PALETA['accent']};
    border-bottom: 2px solid {PALETA['accent']};
}}

QTabBar::tab:hover:!selected {{
    color: {PALETA['text_primary']};
    background-color: {PALETA['bg_card_hover']};
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}

QTabBar QToolButton {{
    background-color: #FFFFFF;
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border']};
    border-radius: 4px;
}}

QTableWidget, QTreeWidget, QListWidget {{
    background-color: #FFFFFF;
    alternate-background-color: {PALETA['bg_card']};
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border']};
    border-radius: 8px;
    gridline-color: {PALETA['border']};
    selection-background-color: {PALETA['accent_soft']};
    selection-color: {PALETA['text_primary']};
}}

QHeaderView {{
    background-color: {PALETA['bg_card']};
    border: none;
}}

QHeaderView::section {{
    background-color: {PALETA['bg_card']};
    color: {PALETA['text_secondary']};
    padding: 7px 8px;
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

QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget {{
    background-color: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 28px;
}}

QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 2px;
}}

QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    border-radius: 4px;
    min-width: 28px;
}}

QScrollBar::handle:horizontal:hover {{
    background: #94A3B8;
}}

QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0px;
    height: 0px;
}}

QProgressBar {{
    background-color: #E2E8F0;
    border: none;
    border-radius: 4px;
    height: 7px;
    text-align: center;
}}

QProgressBar::chunk {{
    background-color: {PALETA['accent']};
    border-radius: 4px;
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
    background-color: #FFFFFF;
}}

QCheckBox::indicator:checked {{
    background-color: {PALETA['accent']};
    border-color: {PALETA['accent']};
}}

QToolTip {{
    background-color: #1E293B;
    color: #F8FAFC;
    border: none;
    padding: 7px 10px;
    border-radius: 6px;
    font-size: 12px;
}}

QMenu {{
    background-color: #FFFFFF;
    color: {PALETA['text_primary']};
    border: 1px solid {PALETA['border_strong']};
    border-radius: 8px;
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 18px;
    border-radius: 5px;
}}

QMenu::item:selected {{
    background-color: {PALETA['accent_soft']};
    color: {PALETA['accent']};
}}

QStatusBar {{
    background-color: #FFFFFF;
    color: {PALETA['text_secondary']};
    border-top: 1px solid {PALETA['border']};
    font-size: 11.5px;
}}

QSplitter::handle {{
    background-color: transparent;
    width: 6px;
}}
"""
