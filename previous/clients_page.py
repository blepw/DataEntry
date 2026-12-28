import csv
import json
import math
import os
import re
import sys
from datetime import date, datetime

from PySide6.QtCore import (
    QEasingCurve, QEvent, QObject, QPointF, QRectF, QSettings, QSize, Qt, QTimer,
    QVariantAnimation, Signal, qInstallMessageHandler,
)
from PySide6.QtGui import (
    QColor, QFont, QFontDatabase, QIcon, QKeySequence, QPainter, QPainterPath,
    QPalette, QPen, QPixmap, QShortcut,
)
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QComboBox, QDialog, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu,
    QPlainTextEdit, QPushButton, QStackedWidget, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)
from tinydb import TinyDB


def _qt_message_handler(mode, context, message):
    if "Trying to enable" in message and "has focus" in message:
        return
    try:
        sys.stderr.write(message + "\n")
        sys.stderr.flush()
    except Exception:
        pass


qInstallMessageHandler(_qt_message_handler)


APP_NAME = "Regency"
DATA_DIR = os.path.join(os.path.expanduser("~"), "Regency ")
DB_PATH = os.path.join(DATA_DIR, "clients.json")

FONT_CHOICES = ("Segoe UI Variable Text", "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue",
                "Roboto", "Noto Sans", "Ubuntu", "DejaVu Sans", "Arial")


class FocusedDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._focus_widget = None
        self._focus_select_all = False
        self._focus_pending = False

    def set_initial_focus(self, widget, select_all=False):
        self._focus_widget = widget
        self._focus_select_all = select_all

    def showEvent(self, event):
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self._focus_pending = True
        QTimer.singleShot(0, self._maybe_focus)
        QTimer.singleShot(200, self._fallback_focus)

    def event(self, e):
        if e.type() == QEvent.Type.WindowActivate and self._focus_pending:
            self._focus_pending = False
            QTimer.singleShot(50, self._do_focus)
        return super().event(e)

    def _maybe_focus(self):
        if not self._focus_pending:
            return
        if self.isActiveWindow() and QApplication.activeWindow() == self:
            self._focus_pending = False
            QTimer.singleShot(50, self._do_focus)

    def _fallback_focus(self):
        if self._focus_pending:
            self._focus_pending = False
            self._do_focus()

    def _do_focus(self):
        w = self._focus_widget
        if w is None or not w.isVisible():
            return
        w.setFocus(Qt.OtherFocusReason)
        if isinstance(w, QLineEdit):
            if self._focus_select_all:
                w.selectAll()
            else:
                w.deselect()
                w.end(False)


class Theme:
    LIGHT = {
        "bg": "#FFFFFF",
        "surface": "#FFFFFF",
        "border": "#E6E6E6",
        "text": "#111318",
        "text_muted": "#6B7280",
        "accent": "#3B6FD4",
        "accent_hover": "#2F5AB8",
        "accent_soft": "#EEF3FC",
        "warning": "#D97706",
        "success": "#15803D",
        "danger": "#B91C1C",
        "row_odd": "#FFFFFF",
        "row_even": "#FAFAFB",
        "row_hover": "#EEF3FC",
        "row_line": "#EEEEEE",
        "card_dark_bg": "#0A0A0A",
        "card_dark_text": "#FFFFFF",
        "card_dark_label": "#9BA3AF",
    }
    DARK = {
        "bg": "#0B0D10",
        "surface": "#12151A",
        "border": "#2A2F36",
        "text": "#F2F4F7",
        "text_muted": "#9BA3AF",
        "accent": "#6C8EEF",
        "accent_hover": "#7C9AF2",
        "accent_soft": "#1C2433",
        "warning": "#E0A030",
        "success": "#3FB27F",
        "danger": "#E5484D",
        "row_odd": "#12151A",
        "row_even": "#151920",
        "row_hover": "#1C2433",
        "row_line": "#222831",
        "card_dark_bg": "#1E2430",
        "card_dark_text": "#F2F4F7",
        "card_dark_label": "#9BA3AF",
    }


THEME_FIELDS = [
    ("bg", "Page background"),
    ("surface", "Card surface"),
    ("border", "Borders"),
    ("text", "Primary text"),
    ("text_muted", "Muted text"),
    ("accent", "Accent"),
    ("accent_hover", "Accent hover"),
    ("accent_soft", "Accent soft"),
    ("row_odd", "Row (odd)"),
    ("row_even", "Row (even)"),
    ("row_hover", "Row hover"),
    ("row_line", "Row separator"),
    ("warning", "Warning"),
    ("success", "Success"),
    ("danger", "Danger"),
]


def build_style(t):
    return f"""
    * {{ outline: 0; }}
    QMainWindow, QDialog, QWidget#root {{ background: {t['bg']}; }}
    QLabel {{ color: {t['text']}; background: transparent; }}
    QLabel#muted {{ color: {t['text_muted']}; }}
    QLabel#title {{ font-size: 26px; font-weight: 700; }}
    QLabel#dialogTitle {{ font-size: 21px; font-weight: 700; }}
    QLabel#caption {{ color: {t['text_muted']}; font-size: 12px; }}
    QFrame#accent {{ background: {t['accent']}; border-radius: 4px; }}
    QFrame#nav {{ background: {t['bg']}; border: none; }}

    QFrame#card {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: 14px; }}
    QFrame#cardDark {{ background: {t['card_dark_bg']}; border: 1px solid {t['card_dark_bg']}; border-radius: 14px; }}
    QFrame#card QLabel, QFrame#cardDark QLabel {{ background: transparent; border: none; }}
    QLabel#cardLabel {{ color: {t['text_muted']}; font-size: 11px; font-weight: 600; }}
    QLabel#cardValue {{ font-size: 30px; font-weight: 700; color: {t['text']}; }}
    QLabel#cardValueAccent {{ font-size: 30px; font-weight: 700; color: {t['success']}; }}
    QFrame#cardDark QLabel#cardLabel {{ color: {t['card_dark_label']}; }}
    QFrame#cardDark QLabel#cardValue {{ color: {t['card_dark_text']}; }}
    QFrame#cardDark QLabel#cardValueAccent {{ color: {t['card_dark_text']}; }}

    QLineEdit, QPlainTextEdit {{
        background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']};
        border-radius: 10px; padding: 9px 12px;
        selection-background-color: {t['accent']}; selection-color: #FFFFFF;
    }}
    QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {t['accent']}; }}
    QLineEdit:read-only {{ background: {t['row_even']}; color: {t['text_muted']}; }}

    QComboBox {{
        background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']};
        border-radius: 10px; padding: 9px 12px; min-height: 20px;
    }}
    QComboBox:focus {{ border: 1px solid {t['accent']}; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox QAbstractItemView {{
        background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']};
        selection-background-color: {t['accent_soft']}; selection-color: {t['text']};
        outline: 0;
    }}

    QPushButton {{
        background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']};
        border-radius: 10px; padding: 8px 14px; font-weight: 500;
    }}
    QPushButton:hover {{ background: {t['row_hover']}; border-color: {t['text_muted']}; }}
    QPushButton:pressed {{ background: {t['row_line']}; }}
    QPushButton:disabled {{ color: {t['text_muted']}; background: {t['surface']}; border-color: {t['border']}; }}
    QPushButton#primary {{ background: {t['accent']}; border: 1px solid {t['accent']}; color: #FFFFFF;
        font-weight: 700; }}
    QPushButton#primary:hover {{ background: {t['accent_hover']}; border-color: {t['accent_hover']}; }}
    QPushButton#dark {{ background: {t['text']}; border: 1px solid {t['text']}; color: {t['bg']};
        font-weight: 700; }}
    QPushButton#dark:hover {{ background: {t['text_muted']}; }}
    QPushButton#green {{ background: {t['success']}; border: 1px solid {t['success']}; color: #FFFFFF;
        font-weight: 700; }}
    QPushButton#green:hover {{ background: {t['success']}; border-color: {t['success']}; }}
    QPushButton#red {{ background: {t['danger']}; border: 1px solid {t['danger']}; color: #FFFFFF;
        font-weight: 700; }}
    QPushButton#red:hover {{ background: {t['danger']}; border-color: {t['danger']}; }}
    QPushButton#ghost {{ background: transparent; border: none; border-radius: 10px; padding: 0; }}
    QPushButton#ghost:hover {{ background: {t['accent_soft']}; }}
    QPushButton#tab {{
        background: transparent; border: none; border-bottom: 2px solid transparent;
        padding: 6px 14px; font-weight: 500; color: {t['text_muted']};
    }}
    QPushButton#tab:checked {{ color: {t['text']}; border-bottom: 2px solid {t['accent']}; font-weight: 700; }}
    QPushButton#tab:hover {{ color: {t['text']}; }}

    QTableWidget {{ background: {t['row_odd']}; alternate-background-color: {t['row_even']};
        color: {t['text']}; border: none; gridline-color: transparent;
        selection-background-color: {t['accent']}; selection-color: #FFFFFF; }}
    QTableWidget::item {{ color: {t['text']}; padding: 0 2px; border-bottom: 1px solid {t['row_line']}; }}
    QTableWidget::item:hover {{ background: {t['row_hover']}; }}
    QTableWidget::item:selected {{ background: {t['accent']}; color: #FFFFFF; }}
    QHeaderView {{ background: {t['bg']}; }}
    QHeaderView::section {{ background: {t['bg']}; color: {t['text']}; border: none;
        border-bottom: 2px solid {t['text']}; padding: 8px 2px; font-weight: 600; font-size: 12px; }}
    QHeaderView::section:hover {{ color: {t['accent']}; }}
    QTableCornerButton::section {{ background: {t['bg']}; border: none; }}

    QScrollBar:vertical {{ background: {t['surface']}; width: 12px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {t['text_muted']}; border-radius: 4px; min-height: 36px; }}
    QScrollBar::handle:vertical:hover {{ background: {t['accent']}; }}
    QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
        background: none; height: 0; border: none; }}
    QScrollBar:horizontal {{ height: 0; }}

    QMenu {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border']};
        border-radius: 8px; padding: 4px; }}
    QMenu::item {{ color: {t['text']}; background: transparent; padding: 8px 24px 8px 16px;
        border-radius: 6px; }}
    QMenu::item:selected {{ background: {t['accent_soft']}; color: {t['text']}; }}
    QMenu::item:disabled {{ color: {t['text_muted']}; }}
    QMenu::icon {{ padding-left: 8px; }}

    QToolTip {{ background: {t['text']}; color: {t['bg']}; border: none; padding: 6px 8px; }}
    """


def _icon_canvas(size):
    scale = 2
    pm = QPixmap(size * scale, size * scale)
    pm.setDevicePixelRatio(scale)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    return pm, p


def make_magnifier_icon(color, size=18):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    cx = size * 0.42
    cy = size * 0.42
    r = size * 0.28
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.drawLine(QPointF(size * 0.63, size * 0.63), QPointF(size * 0.85, size * 0.85))
    p.end()
    return QIcon(pm)


def make_sun_icon(color, size=18):
    pm, p = _icon_canvas(size)
    c = QColor(color)
    cx = cy = size / 2
    r = size * 0.16
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    p.drawEllipse(QPointF(cx, cy), r, r)
    pen = QPen(c)
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    for i in range(8):
        a = i * math.pi / 4
        x1 = cx + math.cos(a) * size * 0.28
        y1 = cy + math.sin(a) * size * 0.28
        x2 = cx + math.cos(a) * size * 0.42
        y2 = cy + math.sin(a) * size * 0.42
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    p.end()
    return QIcon(pm)


def make_moon_icon(color, size=18):
    pm, p = _icon_canvas(size)
    c = QColor(color)
    cx = cy = size / 2
    r = size * 0.35
    full = QPainterPath()
    full.addEllipse(QPointF(cx, cy), r, r)
    cut = QPainterPath()
    cut.addEllipse(QPointF(cx + size * 0.18, cy - size * 0.10), r * 0.9, r * 0.9)
    crescent = full.subtracted(cut)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    p.drawPath(crescent)
    p.end()
    return QIcon(pm)


def make_palette_icon(color, size=18):
    pm, p = _icon_canvas(size)
    c = QColor(color)
    pen = QPen(c)
    pen.setWidthF(1.6)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    cx = cy = size / 2
    r = size * 0.36
    p.drawEllipse(QPointF(cx, cy), r, r)
    p.setPen(Qt.NoPen)
    p.setBrush(c)
    for dx, dy in [(0.35, 0.42), (0.55, 0.38), (0.50, 0.62), (0.32, 0.58)]:
        p.drawEllipse(QPointF(size * dx, size * dy), size * 0.055, size * 0.055)
    p.end()
    return QIcon(pm)


def make_plus_icon(color, size=16):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    cx = cy = size / 2
    r = size * 0.32
    p.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
    p.drawLine(QPointF(cx, cy - r), QPointF(cx, cy + r))
    p.end()
    return QIcon(pm)


def make_edit_icon(color, size=16):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.5)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    path = QPainterPath()
    path.moveTo(size * 0.18, size * 0.82)
    path.lineTo(size * 0.26, size * 0.56)
    path.lineTo(size * 0.68, size * 0.14)
    path.lineTo(size * 0.86, size * 0.32)
    path.lineTo(size * 0.44, size * 0.74)
    path.closeSubpath()
    p.drawPath(path)
    p.drawLine(QPointF(size * 0.26, size * 0.56), QPointF(size * 0.44, size * 0.74))
    p.end()
    return QIcon(pm)


def make_payment_icon(color, size=16):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.5)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    cx = cy = size / 2
    r = size * 0.36
    p.drawEllipse(QPointF(cx, cy), r, r)
    f = QFont()
    f.setPixelSize(int(size * 0.55))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(color))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, "€")
    p.end()
    return QIcon(pm)


def make_maintenance_icon(color, size=16):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.5)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    cx = cy = size / 2
    r = size * 0.22
    p.drawEllipse(QPointF(cx, cy), r, r)
    for i in range(8):
        a = i * math.pi / 4
        x1 = cx + math.cos(a) * size * 0.30
        y1 = cy + math.sin(a) * size * 0.30
        x2 = cx + math.cos(a) * size * 0.40
        y2 = cy + math.sin(a) * size * 0.40
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    p.end()
    return QIcon(pm)


def make_delete_icon(color, size=16):
    pm, p = _icon_canvas(size)
    pen = QPen(QColor(color))
    pen.setWidthF(1.5)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawLine(QPointF(size * 0.20, size * 0.30), QPointF(size * 0.80, size * 0.30))
    p.drawLine(QPointF(size * 0.38, size * 0.30), QPointF(size * 0.42, size * 0.20))
    p.drawLine(QPointF(size * 0.62, size * 0.30), QPointF(size * 0.58, size * 0.20))
    p.drawLine(QPointF(size * 0.42, size * 0.20), QPointF(size * 0.58, size * 0.20))
    p.drawLine(QPointF(size * 0.28, size * 0.34), QPointF(size * 0.32, size * 0.84))
    p.drawLine(QPointF(size * 0.72, size * 0.34), QPointF(size * 0.68, size * 0.84))
    p.drawLine(QPointF(size * 0.32, size * 0.84), QPointF(size * 0.68, size * 0.84))
    p.drawLine(QPointF(size * 0.44, size * 0.44), QPointF(size * 0.46, size * 0.76))
    p.drawLine(QPointF(size * 0.56, size * 0.44), QPointF(size * 0.54, size * 0.76))
    p.end()
    return QIcon(pm)


class ThemeManager(QObject):
    changed = Signal()

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.settings = QSettings("Regency", "Regency")
        mode = self.settings.value("theme/mode", "light")
        self.mode = mode if mode in ("light", "dark") else "light"
        self.custom = {}
        raw = self.settings.value("theme/custom", "")
        if raw:
            try:
                data = json.loads(str(raw))
                if isinstance(data, dict):
                    self.custom = data
            except Exception:
                self.custom = {}

    def current(self):
        base = dict(Theme.DARK if self.mode == "dark" else Theme.LIGHT)
        base.update(self.custom.get(self.mode, {}))
        return base

    def toggle_mode(self):
        self.mode = "dark" if self.mode == "light" else "light"
        self.settings.setValue("theme/mode", self.mode)
        self.apply()

    def set_custom_color(self, key, value):
        self.custom.setdefault(self.mode, {})[key] = value
        self._save_custom()
        self.apply()

    def reset_custom_color(self, key):
        self.custom.get(self.mode, {}).pop(key, None)
        self._save_custom()
        self.apply()

    def clear_custom(self):
        self.custom[self.mode] = {}
        self._save_custom()
        self.apply()

    def _save_custom(self):
        self.settings.setValue("theme/custom", json.dumps(self.custom))

    def apply(self):
        t = self.current()
        self.app.setStyleSheet(build_style(t))
        pal = self.app.palette()
        pal.setColor(QPalette.Window, QColor(t["bg"]))
        pal.setColor(QPalette.Base, QColor(t["surface"]))
        pal.setColor(QPalette.Text, QColor(t["text"]))
        pal.setColor(QPalette.WindowText, QColor(t["text"]))
        pal.setColor(QPalette.Button, QColor(t["surface"]))
        pal.setColor(QPalette.ButtonText, QColor(t["text"]))
        pal.setColor(QPalette.Highlight, QColor(t["accent"]))
        pal.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
        self.app.setPalette(pal)
        self.changed.emit()


class ExpandableSearch(QLineEdit):
    COLLAPSED = 46
    EXPANDED = 400

    def __init__(self, parent=None):
        super().__init__(parent)
        self._expanded = False
        self._icon_color = "#6B7280"
        self.setFixedHeight(38)
        self.setFixedWidth(self.COLLAPSED)
        self.setReadOnly(True)
        self.setPlaceholderText("")
        self.setAttribute(Qt.WA_InputMethodEnabled, False)
        self._act = self.addAction(make_magnifier_icon(self._icon_color, 18),
                                   QLineEdit.LeadingPosition)
        self._act.triggered.connect(self._toggle)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(220)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(lambda v: self.setFixedWidth(int(v)))

    def refresh_icon(self, color):
        self._icon_color = color
        self._act.setIcon(make_magnifier_icon(color, 18))

    def _toggle(self):
        self._set_expanded(not self._expanded)

    def _set_expanded(self, on):
        if on == self._expanded:
            return
        self._expanded = on
        if on:
            self.setReadOnly(False)
            self.setPlaceholderText("Search clients")
            self.setAttribute(Qt.WA_InputMethodEnabled, True)
        else:
            self.setAttribute(Qt.WA_InputMethodEnabled, False)
            self.setReadOnly(True)
            self.clear()
            self.setPlaceholderText("")
            if self.hasFocus():
                self.clearFocus()
        target = self.EXPANDED if on else self.COLLAPSED
        self._anim.stop()
        self._anim.setStartValue(self.width())
        self._anim.setEndValue(target)
        self._anim.start()
        if on:
            QTimer.singleShot(250, self._focus_if_expanded)

    def _focus_if_expanded(self):
        if not self._expanded:
            return
        if not self.isVisible() or not self.isEnabled():
            return
        w = self.window()
        if w is None or not w.isActiveWindow():
            return
        if not self.hasFocus():
            self.setFocus(Qt.OtherFocusReason)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        if self._expanded and not self.text():
            QTimer.singleShot(150, self._collapse_if_empty)

    def _collapse_if_empty(self):
        if self._expanded and not self.text() and not self.hasFocus():
            self._set_expanded(False)


class ColorPickerDialog(QDialog):
    def __init__(self, parent, theme_manager):
        super().__init__(parent)
        self.theme = theme_manager
        self.setWindowTitle("Customize colors")
        self.setModal(True)
        self.setMinimumWidth(500)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(0)

        head = QHBoxLayout()
        accent = QFrame()
        accent.setObjectName("accent")
        accent.setFixedSize(6, 22)
        head.addWidget(accent)
        head.addSpacing(10)
        head.addWidget(label("Customize colors", "dialogTitle"))
        head.addStretch()
        root.addLayout(head)

        root.addSpacing(6)
        root.addWidget(label("Click any swatch to pick a color. Changes apply live.", "muted"))
        root.addSpacing(16)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(6)

        self.swatches = {}
        for i, (key, name) in enumerate(THEME_FIELDS):
            grid.addWidget(QLabel(name), i, 0)
            sw = QPushButton()
            sw.setFixedSize(88, 32)
            sw.setCursor(Qt.PointingHandCursor)
            sw.clicked.connect(lambda _=False, k=key: self._pick(k))
            grid.addWidget(sw, i, 1)
            rb = QPushButton("Reset")
            rb.setFixedSize(88, 32)
            rb.setCursor(Qt.PointingHandCursor)
            rb.clicked.connect(lambda _=False, k=key: self._reset(k))
            grid.addWidget(rb, i, 2)
            self.swatches[key] = sw

        root.addLayout(grid)
        root.addSpacing(18)

        bar = QHBoxLayout()
        bar.addStretch()
        reset_all = QPushButton("Reset all")
        reset_all.setCursor(Qt.PointingHandCursor)
        reset_all.setMinimumHeight(38)
        reset_all.clicked.connect(self._reset_all)
        bar.addWidget(reset_all)
        close_btn = QPushButton("Done")
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setMinimumHeight(38)
        close_btn.setObjectName("primary")
        close_btn.setDefault(True)
        close_btn.clicked.connect(self.accept)
        bar.addWidget(close_btn)
        root.addLayout(bar)

        self._refresh_swatches()
        self.theme.changed.connect(self._refresh_swatches)

    def _refresh_swatches(self):
        t = self.theme.current()
        for key, sw in self.swatches.items():
            color = t.get(key, "#000000")
            sw.setStyleSheet(
                f"QPushButton {{ background: {color}; border: 1px solid rgba(128,128,128,0.4);"
                f" border-radius: 6px; padding: 0; }}"
                f"QPushButton:hover {{ border: 1px solid {t.get('accent', '#3B6FD4')}; }}"
            )

    def _pick(self, key):
        current = self.theme.current().get(key, "#FFFFFF")
        color = QColorDialog.getColor(QColor(current), self, f"Color for {key}")
        if color.isValid():
            self.theme.set_custom_color(key, color.name())

    def _reset(self, key):
        self.theme.reset_custom_color(key)

    def _reset_all(self):
        self.theme.clear_custom()


class ExportDialog(FocusedDialog):
    def __init__(self, parent, default_name):
        super().__init__(parent)
        self.setWindowTitle("Export clients")
        self.setModal(True)
        self.setMinimumWidth(520)

        self.result_path = None
        self.result_format = None

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(0)

        head = QHBoxLayout()
        accent = QFrame()
        accent.setObjectName("accent")
        accent.setFixedSize(6, 22)
        head.addWidget(accent)
        head.addSpacing(10)
        head.addWidget(label("Export clients", "dialogTitle"))
        head.addStretch()
        root.addLayout(head)

        root.addSpacing(6)
        root.addWidget(label("Choose format, name and folder for your export.", "muted"))
        root.addSpacing(18)

        root.addWidget(label("Format", "caption"))
        root.addSpacing(4)
        self.format_combo = QComboBox()
        self.format_combo.addItem("CSV spreadsheet (.csv)", "csv")
        self.format_combo.addItem("Excel workbook (.xlsx)", "xlsx")
        self.format_combo.setMinimumHeight(38)
        root.addWidget(self.format_combo)

        root.addSpacing(12)

        root.addWidget(label("File name", "caption"))
        root.addSpacing(4)
        self.name_edit = QLineEdit(default_name)
        self.name_edit.setMinimumHeight(38)
        root.addWidget(self.name_edit)

        root.addSpacing(12)

        root.addWidget(label("Save to folder", "caption"))
        root.addSpacing(4)
        loc_row = QHBoxLayout()
        loc_row.setSpacing(6)
        self.folder_edit = QLineEdit()
        self.folder_edit.setMinimumHeight(38)
        self.folder_edit.setPlaceholderText("Enter a folder path or click Browse")
        loc_row.addWidget(self.folder_edit, 1)
        browse = QPushButton("Browse")
        browse.setCursor(Qt.PointingHandCursor)
        browse.setMinimumHeight(38)
        browse.clicked.connect(self._pick_folder)
        loc_row.addWidget(browse)
        root.addLayout(loc_row)

        root.addSpacing(20)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addStretch()
        bar.addWidget(button("Cancel", self.reject))
        save = button("Export", self.submit, "primary")
        save.setDefault(True)
        bar.addWidget(save)
        root.addLayout(bar)

        self.set_initial_focus(self.name_edit, select_all=True)

    def _pick_folder(self):
        current = self.folder_edit.text().strip()
        current = os.path.expanduser(current) if current else ""
        start = current if current and os.path.isdir(current) else os.path.expanduser("~")
        d = QFileDialog.getExistingDirectory(self, "Choose folder", start)
        if d:
            self.folder_edit.setText(d)

    def submit(self):
        name = self.name_edit.text().strip()
        if not name:
            error(self, "Please enter a file name.")
            return
        fmt = self.format_combo.currentData()
        ext = ".csv" if fmt == "csv" else ".xlsx"
        base = name
        if base.lower().endswith((".csv", ".xlsx")):
            base = os.path.splitext(base)[0]
        if not base:
            error(self, "Please enter a valid file name.")
            return
        if any(c in base for c in '/\\:*?"<>|'):
            error(self, 'File name cannot contain / \\ : * ? " < > |')
            return
        folder = self.folder_edit.text().strip()
        if not folder:
            folder = os.path.expanduser("~")
        folder = os.path.expanduser(folder)
        if not os.path.isdir(folder):
            try:
                os.makedirs(folder, exist_ok=True)
            except OSError as e:
                error(self, f"Cannot create folder:\n{e}")
                return
        path = os.path.join(folder, base + ext)
        self.result_path = path
        self.result_format = fmt
        self.accept()


COLUMNS = [
    ("name", "Name", 75, Qt.AlignLeft),
    ("company", "Company", 65, Qt.AlignLeft),
    ("service", "Service", 90, Qt.AlignLeft),
    ("email", "Email", 125, Qt.AlignLeft),
    ("phone", "Phone", 95, Qt.AlignLeft),
    ("total", "Total", 65, Qt.AlignRight),
    ("paid", "Paid", 80, Qt.AlignRight),
    ("balance", "Balance", 84, Qt.AlignRight),
    ("status", "Status", 76, Qt.AlignCenter),
    ("date", "Date", 85, Qt.AlignCenter),
    ("maintenance", "Maintenance", 75, Qt.AlignRight),
    ("m_expense", "Cost", 76, Qt.AlignRight),
    ("m_profit", "Profit", 76, Qt.AlignRight),
]
MIN_WIDTHS = {"name": 70, "company": 60, "service": 80, "email": 90, "phone": 80,
              "total": 60, "paid": 70, "balance": 74, "status": 68, "date": 75,
              "maintenance": 70, "m_expense": 70, "m_profit": 70}
HEADER_TIPS = {
    "maintenance": "Yearly maintenance fee charged to the client",
    "m_expense": "Yearly cost to deliver maintenance (hosting, tools, etc.)",
    "m_profit": "Yearly profit from maintenance (fee minus cost) — added to total profits",
}
MONEY_KEYS = {"total", "paid", "balance"}
STATUS_COL = next(i for i, c in enumerate(COLUMNS) if c[0] == "status")


def parse_money(text):
    s = re.sub(r"[€\s]", "", str(text))
    if not s:
        return 0
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    value = float(s)
    if value < 0:
        raise ValueError("negative")
    return round(value * 100)


def fmt_money(cents):
    return f"€{cents / 100:,.2f}"


def fmt_yearly(cents):
    return f"€{cents / 100:,.2f}/yr"


def plain_money(cents):
    return f"{cents / 100:.2f}"


def status_of(total, paid):
    if total > 0 and paid >= total:
        return "Paid"
    if paid > 0:
        return "Partial"
    return "Unpaid"


def maintenance_status(row):
    fee = row.get("maintenance") or 0
    if fee <= 0:
        return "none"
    due = (row.get("maintenance_due") or "").strip()
    if not due:
        return "unset"
    try:
        d = datetime.strptime(due, "%d/%m/%Y").date()
    except ValueError:
        return "unset"
    today = date.today()
    if d < today:
        return "overdue"
    if (d - today).days <= 30:
        return "soon"
    return "ok"


def maintenance_tooltip(row):
    fee = row.get("maintenance") or 0
    if fee <= 0:
        return "No maintenance fee set"
    exp = row.get("maintenance_expense") or 0
    profit = fee - exp
    due = (row.get("maintenance_due") or "").strip()
    parts = [f"Fee: {fmt_yearly(fee)}", f"Cost: {fmt_yearly(exp)}",
             f"Profit: {fmt_yearly(profit)}"]
    parts.append(f"Next due: {due}" if due else "Next due: not set")
    return "\n".join(parts)


def cell_text(row, key):
    if key in MONEY_KEYS:
        return fmt_money(row[key])
    if key == "status":
        return row["status"]
    if key == "maintenance":
        fee = row.get("maintenance") or 0
        return fmt_yearly(fee) if fee > 0 else "—"
    if key == "m_expense":
        fee = row.get("maintenance") or 0
        if fee <= 0:
            return "—"
        return fmt_yearly(row.get("maintenance_expense") or 0)
    if key == "m_profit":
        fee = row.get("maintenance") or 0
        if fee <= 0:
            return "—"
        return fmt_yearly(fee - (row.get("maintenance_expense") or 0))
    value = (row.get(key) or "").strip()
    return value if value else "No info"


class Store:
    FIELDS = ("name", "company", "email", "phone", "afm", "service",
              "total", "paid", "date", "notes", "maintenance",
              "maintenance_expense", "maintenance_due")

    def __init__(self, path=DB_PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.db = TinyDB(path, encoding="utf-8", ensure_ascii=False, indent=2)
        self.table = self.db.table("clients")

    @staticmethod
    def _row(doc):
        return dict(doc, id=doc.doc_id)

    def all(self, query=""):
        rows = [self._row(d) for d in self.table.all()]
        rows.sort(key=lambda r: r["id"], reverse=True)
        q = query.strip().lower()
        if not q:
            return rows
        keys = ("name", "company", "email", "phone", "afm", "service", "notes")
        return [r for r in rows if any(q in (r.get(k) or "").lower() for k in keys)]

    def get(self, cid):
        doc = self.table.get(doc_id=cid)
        return self._row(doc) if doc else None

    def save(self, data, cid=None):
        record = {f: data.get(f, 0 if f in MONEY_KEYS else "") for f in self.FIELDS}
        if cid is None:
            self.table.insert(record)
        else:
            self.table.update(record, doc_ids=[cid])

    def add_payment(self, cid, cents):
        doc = self.table.get(doc_id=cid)
        self.table.update({"paid": doc["paid"] + cents}, doc_ids=[cid])

    def set_maintenance_due(self, cid, due):
        self.table.update({"maintenance_due": due}, doc_ids=[cid])

    def delete(self, cid):
        self.table.remove(doc_ids=[cid])


def button(text, command, kind=None):
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setMinimumHeight(38)
    if kind:
        b.setObjectName(kind)
    b.clicked.connect(lambda _=False: command())
    return b


def label(text, name=None):
    lbl = QLabel(text)
    if name:
        lbl.setObjectName(name)
    return lbl


class MessageDialog(QDialog):
    def __init__(self, parent, title, text, buttons, show_title=True):
        super().__init__(parent)
        self.setWindowTitle(title if show_title else "")
        self.setModal(True)
        self.setMinimumWidth(360)
        self.choice = None

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(0)

        if show_title:
            head = QHBoxLayout()
            accent = QFrame()
            accent.setObjectName("accent")
            accent.setFixedSize(6, 22)
            head.addWidget(accent)
            head.addSpacing(10)
            head.addWidget(label(title, "dialogTitle"))
            head.addStretch()
            root.addLayout(head)
            root.addSpacing(14)
        else:
            root.addSpacing(2)

        body = label(text)
        body.setWordWrap(True)
        root.addWidget(body)

        root.addSpacing(22)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addStretch()
        for i, (txt, role, kind) in enumerate(buttons):
            b = QPushButton(txt)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(38)
            if kind:
                b.setObjectName(kind)
            if i == len(buttons) - 1:
                b.setDefault(True)
            b.clicked.connect(lambda _=False, r=role: self._finish(r))
            bar.addWidget(b)
        root.addLayout(bar)

    def _finish(self, role):
        self.choice = role
        self.accept()


def info(parent, text, title="Done"):
    MessageDialog(parent, title, text, [("OK", "ok", "primary")]).exec()


def error(parent, text):
    info(parent, text, "Something went wrong")


def confirm(parent, title, text, ok_text="Delete"):
    d = MessageDialog(parent, title, text, [
        ("Cancel", "cancel", None),
        (ok_text, "ok", "primary"),
    ])
    d.exec()
    return d.choice == "ok"


def exit_confirm(parent):
    d = MessageDialog(parent, "", "Do you want to exit and save?", [
        ("No", "no", "red"),
        ("Yes", "yes", "green"),
    ], show_title=False)
    d.exec()
    return d.choice == "yes"


class StatusDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        text = opt.text
        opt.text = ""
        style = opt.widget.style() if opt.widget else QApplication.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        if text not in ("Paid", "Partial", "Unpaid"):
            return
        pills = {
            "Paid": ("#D9F7E2", "#087A2E"),
            "Partial": ("#FFF3E8", "#7A3300"),
            "Unpaid": ("#FFD6D6", "#9B1111"),
        }
        bg, fg = pills[text]
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        font = QFont(option.font)
        font.setPointSizeF(max(option.font.pointSizeF() - 1.0, 7.0))
        font.setBold(True)
        painter.setFont(font)
        width = painter.fontMetrics().horizontalAdvance(text) + 26
        rect = QRectF(0, 0, width, 24)
        rect.moveCenter(QRectF(option.rect).center())
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(bg))
        painter.drawRoundedRect(rect, 12, 12)
        painter.setPen(QColor(fg))
        painter.drawText(rect, Qt.AlignCenter, text)
        painter.restore()


class RowAccentDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        hovered = bool(option.state & QStyle.State_MouseOver)
        selected = bool(option.state & QStyle.State_Selected)
        if not (hovered or selected):
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        r = QRectF(option.rect)
        bar = QRectF(r.left() + 1, r.top() + 8, 3, r.height() - 16)
        painter.setBrush(QColor("#3B6FD4") if selected else QColor("#B9CBF0"))
        painter.drawRoundedRect(bar, 2, 2)
        painter.restore()


class StatCard(QFrame):
    def __init__(self, caption, dark=False, accent=False):
        super().__init__()
        self.setObjectName("cardDark" if dark else "card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(6)
        lay.addWidget(label(caption.upper(), "cardLabel"))
        self.value = label("", "cardValueAccent" if accent else "cardValue")
        lay.addWidget(self.value)

    def set(self, text):
        self.value.setText(text)


class ClientDialog(FocusedDialog):
    LEFT = [("name", "Name *"), ("company", "Company"), ("email", "Email"),
            ("phone", "Phone"), ("afm", "VAT / Tax ID"), ("date", "Date")]
    RIGHT = [("service", "Service / Project"), ("total", "Total amount (€)"),
             ("paid", "Paid so far (€)"),
             ("maintenance", "Maintenance fee (€/yr)"),
             ("maintenance_expense", "Maintenance cost (€/yr)"),
             ("maintenance_due", "Next maintenance (dd/mm/yyyy)")]

    def __init__(self, parent, row=None):
        super().__init__(parent)
        self.setWindowTitle("Edit client" if row else "New client")
        self.setModal(True)
        self.result_data = None
        self.fields = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 26)
        root.setSpacing(0)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(4)
        for col, fields in ((0, self.LEFT), (1, self.RIGHT)):
            for i, (key, text) in enumerate(fields):
                grid.addWidget(label(text, "caption"), i * 2, col)
                edit = QLineEdit()
                edit.setMinimumWidth(290)
                if row is not None:
                    value = row.get(key)
                    if key in ("total", "paid", "maintenance", "maintenance_expense"):
                        edit.setText(plain_money(value or 0))
                    else:
                        edit.setText(value or "")
                elif key == "date":
                    edit.setText(date.today().strftime("%d/%m/%Y"))
                edit.returnPressed.connect(self.submit)
                self.fields[key] = edit
                grid.addWidget(edit, i * 2 + 1, col)
                grid.setRowMinimumHeight(i * 2 + 1, 46)
        root.addLayout(grid)

        root.addSpacing(6)
        root.addWidget(label("Notes", "caption"))
        root.addSpacing(4)
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(84)
        if row is not None:
            self.notes.setPlainText(row.get("notes") or "")
        root.addWidget(self.notes)

        root.addSpacing(20)
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button("Cancel", self.reject))
        save = button("Save client", self.submit, "primary")
        save.setDefault(True)
        bar.addWidget(save)
        root.addLayout(bar)

        self.set_initial_focus(self.fields["name"], select_all=False)

    def submit(self):
        data = {k: v.text().strip() for k, v in self.fields.items()}
        if not data["name"]:
            error(self, "Name is required.")
            return
        try:
            data["total"] = parse_money(data["total"])
            data["paid"] = parse_money(data["paid"])
            data["maintenance"] = parse_money(data.get("maintenance", ""))
            data["maintenance_expense"] = parse_money(data.get("maintenance_expense", ""))
        except ValueError:
            error(self, "Invalid amount. Example: 1200 or 1,200.50")
            return
        if data["paid"] > data["total"]:
            error(self, "The paid amount cannot exceed the total.")
            return
        if data["maintenance_expense"] > data["maintenance"]:
            error(self, "Maintenance cost cannot exceed the maintenance fee.")
            return
        if data["maintenance_expense"] > 0 and data["maintenance"] == 0:
            error(self, "Set a maintenance fee before adding a cost.")
            return
        md = (data.get("maintenance_due") or "").strip()
        if md:
            try:
                datetime.strptime(md, "%d/%m/%Y")
            except ValueError:
                error(self, "Invalid maintenance date. Use dd/mm/yyyy.")
                return
        data["maintenance_due"] = md
        data["notes"] = self.notes.toPlainText().strip()
        self.result_data = data
        self.accept()


class PaymentDialog(FocusedDialog):
    def __init__(self, parent, row):
        super().__init__(parent)
        self.setWindowTitle("Add payment")
        self.setModal(True)
        self.result_cents = None
        self.balance = row["total"] - row["paid"]

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 26)
        root.setSpacing(0)
        root.addWidget(label("Add payment", "dialogTitle"))
        root.addSpacing(10)
        name = label(row["name"])
        name.setStyleSheet("font-weight: 600;")
        root.addWidget(name)
        root.addWidget(label(f"Outstanding balance: {fmt_money(self.balance)}", "muted"))
        root.addSpacing(18)
        root.addWidget(label("Amount received (€)", "caption"))
        root.addSpacing(4)
        self.edit = QLineEdit(plain_money(self.balance))
        self.edit.setMinimumWidth(320)
        self.edit.returnPressed.connect(self.submit)
        root.addWidget(self.edit)
        root.addSpacing(22)
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button("Cancel", self.reject))
        add = button("Add payment", self.submit, "primary")
        add.setDefault(True)
        bar.addWidget(add)
        root.addLayout(bar)

        self.set_initial_focus(self.edit, select_all=True)

    def submit(self):
        try:
            cents = parse_money(self.edit.text())
        except ValueError:
            error(self, "Invalid amount.")
            return
        if cents <= 0:
            error(self, "The amount must be greater than zero.")
            return
        if cents > self.balance:
            error(self, "The amount exceeds the outstanding balance.")
            return
        self.result_cents = cents
        self.accept()


class MaintenanceDialog(FocusedDialog):
    def __init__(self, parent, row):
        super().__init__(parent)
        self.setWindowTitle("Record maintenance")
        self.setModal(True)
        self.result = None
        fee = row.get("maintenance") or 0
        exp = row.get("maintenance_expense") or 0
        profit = fee - exp

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 26)
        root.setSpacing(0)
        root.addWidget(label("Record maintenance", "dialogTitle"))
        root.addSpacing(10)
        name = label(row["name"])
        name.setStyleSheet("font-weight: 600;")
        root.addWidget(name)
        root.addWidget(label(
            f"Fee: {fmt_yearly(fee)}   ·   Cost: {fmt_yearly(exp)}   ·   Profit: {fmt_yearly(profit)}",
            "muted"))
        root.addSpacing(18)
        root.addWidget(label("Next due date", "caption"))
        root.addSpacing(4)
        today = date.today()
        try:
            next_due = today.replace(year=today.year + 1)
        except ValueError:
            next_due = today.replace(year=today.year + 1, day=28)
        self.edit = QLineEdit(next_due.strftime("%d/%m/%Y"))
        self.edit.setMinimumWidth(320)
        self.edit.returnPressed.connect(self.submit)
        root.addWidget(self.edit)
        root.addSpacing(22)
        bar = QHBoxLayout()
        bar.addStretch()
        bar.addWidget(button("Cancel", self.reject))
        add = button("Record", self.submit, "primary")
        add.setDefault(True)
        bar.addWidget(add)
        root.addLayout(bar)

        self.set_initial_focus(self.edit, select_all=True)

    def submit(self):
        text = self.edit.text().strip()
        if not text:
            error(self, "Date is required.")
            return
        try:
            datetime.strptime(text, "%d/%m/%Y")
        except ValueError:
            error(self, "Invalid date. Use dd/mm/yyyy.")
            return
        self.result = text
        self.accept()


class ClientsPage(QWidget):
    dataChanged = Signal()

    HEADERS = ["Name", "Company", "Email", "Phone", "VAT", "Service", "Total",
               "Paid", "Balance", "Status", "Date", "Maintenance", "Maintenance expense",
               "Maintenance profit", "Maintenance due", "Notes"]

    def __init__(self, store, theme_manager, parent=None):
        super().__init__(parent)
        self.store = store
        self.theme = theme_manager
        self.rows = []
        self._build()
        self.theme.changed.connect(self._on_theme)
        self._on_theme()
        self.refresh()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 16)
        outer.setSpacing(0)

        outer.addSpacing(8)
        head = QHBoxLayout()
        head.addStretch(1)

        self.search = ExpandableSearch()
        self.search.textChanged.connect(self._on_search_changed)
        head.addWidget(self.search)
        head.addSpacing(6)

        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("ghost")
        self.btn_theme.setFixedSize(38, 38)
        self.btn_theme.setIconSize(QSize(20, 20))
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.setToolTip("Toggle light / dark mode")
        self.btn_theme.clicked.connect(self._toggle_theme)
        head.addWidget(self.btn_theme)

        self.btn_palette = QPushButton()
        self.btn_palette.setObjectName("ghost")
        self.btn_palette.setFixedSize(38, 38)
        self.btn_palette.setIconSize(QSize(20, 20))
        self.btn_palette.setCursor(Qt.PointingHandCursor)
        self.btn_palette.setToolTip("Customize colors")
        self.btn_palette.clicked.connect(self._open_palette)
        head.addWidget(self.btn_palette)

        head.addStretch(1)
        outer.addLayout(head)

        outer.addSpacing(18)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(button("+  New client", self.add, "primary"))
        self.btn_edit = button("Edit", self.edit)
        self.btn_pay = button("Payment", self.pay)
        self.btn_maint = button("Maintenance", self.add_maintenance)
        self.btn_del = button("Delete", self.delete)
        for b in (self.btn_edit, self.btn_pay, self.btn_maint, self.btn_del):
            bar.addWidget(b)
        bar.addStretch()
        self.btn_export = QPushButton("Export…")
        self.btn_export.setCursor(Qt.PointingHandCursor)
        self.btn_export.setMinimumHeight(38)
        self.btn_export.clicked.connect(self.export_data)
        bar.addWidget(self.btn_export)
        outer.addLayout(bar)

        outer.addSpacing(14)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.ElideRight)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setFocusPolicy(Qt.StrongFocus)
        self.table.setMouseTracking(True)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.setVerticalScrollMode(QTableWidget.ScrollPerPixel)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.table.setItemDelegateForColumn(0, RowAccentDelegate(self.table))
        self.table.setItemDelegateForColumn(STATUS_COL, StatusDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setSectionsClickable(False)
        header.setHighlightSections(False)
        header.setMinimumSectionSize(40)
        header.setFixedHeight(38)
        for i in range(len(COLUMNS)):
            header.setSectionResizeMode(i, QHeaderView.Fixed)
        header.setStretchLastSection(True)
        self.table.viewport().installEventFilter(self)
        self.table.installEventFilter(self)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)

        self.empty = QWidget()
        empty_lay = QVBoxLayout(self.empty)
        empty_lay.setAlignment(Qt.AlignCenter)
        big = label("No clients yet")
        big.setStyleSheet("font-size: 18px; font-weight: 600;")
        big.setAlignment(Qt.AlignCenter)
        small = label("Click “New client” to add your first one.", "muted")
        small.setAlignment(Qt.AlignCenter)
        empty_lay.addWidget(big)
        empty_lay.addWidget(small)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.empty)
        outer.addWidget(self.stack, 1)

        outer.addSpacing(8)
        self.lbl_count = label("", "muted")
        outer.addWidget(self.lbl_count)

        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(150)
        self.debounce.timeout.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.itemDoubleClicked.connect(lambda _: self.edit())
        QShortcut(QKeySequence(Qt.Key_Delete), self.table, activated=self.delete)
        QShortcut(QKeySequence.Find, self, activated=self._expand_search)

    def _on_search_changed(self, text):
        self.debounce.start()

    def _expand_search(self):
        if not self.search._expanded:
            self.search._set_expanded(True)

    def _toggle_theme(self):
        self.theme.toggle_mode()

    def _open_palette(self):
        d = ColorPickerDialog(self, self.theme)
        d.exec()

    def _blur_search(self):
        if self.search.hasFocus():
            self.search.clearFocus()

    def _on_theme(self):
        t = self.theme.current()
        self.search.refresh_icon(t["text_muted"])
        if self.theme.mode == "dark":
            self.btn_theme.setIcon(make_sun_icon(t["text_muted"], 20))
        else:
            self.btn_theme.setIcon(make_moon_icon(t["text_muted"], 20))
        self.btn_palette.setIcon(make_palette_icon(t["text_muted"], 20))
        self.refresh()

    def after_show(self):
        self._apply_column_widths()
        self.table.setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._apply_column_widths)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize and (obj is self.table.viewport()
                                              or obj is self.table):
            self._apply_column_widths()
        return super().eventFilter(obj, event)

    def _apply_column_widths(self):
        header = self.table.horizontalHeader()
        total = self.table.viewport().width()
        if total <= 0:
            return
        for i in range(len(COLUMNS)):
            header.setSectionResizeMode(i, QHeaderView.Fixed)
        header.setStretchLastSection(True)
        mins = [MIN_WIDTHS[c[0]] for c in COLUMNS]
        weights = [float(c[2]) for c in COLUMNS]
        base = sum(mins)
        if total <= base:
            scale = total / base
            widths = [max(1, int(m * scale)) for m in mins]
        else:
            extra = total - base
            tw = sum(weights)
            raw = [m + extra * w / tw for m, w in zip(mins, weights)]
            widths = [int(r) for r in raw]
        for i in range(len(COLUMNS) - 1):
            header.resizeSection(i, widths[i])

    def _show_context_menu(self, pos):
        viewport = self.table.viewport()
        index = self.table.indexAt(pos)
        t = self.theme.current()
        muted = t["text_muted"]
        danger = t["danger"]
        menu = QMenu(self)
        if index.isValid():
            self.table.selectRow(index.row())
            menu.addAction(make_edit_icon(muted), "Edit", lambda: self.edit())
            menu.addAction(make_payment_icon(muted), "Payment", lambda: self.pay())
            menu.addAction(make_maintenance_icon(muted), "Maintenance",
                           lambda: self.add_maintenance())
            menu.addSeparator()
            menu.addAction(make_delete_icon(danger), "Delete", lambda: self.delete())
            menu.addSeparator()
        menu.addAction(make_plus_icon(muted), "New client", lambda: self.add())
        menu.exec(viewport.mapToGlobal(pos))

    def selected_id(self):
        items = self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def update_buttons(self):
        enabled = self.selected_id() is not None
        for b in (self.btn_edit, self.btn_pay, self.btn_maint, self.btn_del):
            b.setEnabled(enabled)

    def refresh(self, keep=None):
        keep = keep if keep is not None else self.selected_id()
        t = self.theme.current()
        rows = []
        for r in self.store.all(self.search.text()):
            r["balance"] = r["total"] - r["paid"]
            r["status"] = status_of(r["total"], r["paid"])
            rows.append(r)
        self.rows = rows

        muted_color = QColor(t["text_muted"])
        warn_color = QColor(t["warning"])
        danger_color = QColor(t["danger"])
        success_color = QColor(t["success"])

        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        selected_row = None
        for y, r in enumerate(rows):
            for x, (k, _, _, align) in enumerate(COLUMNS):
                text = cell_text(r, k)
                item = QTableWidgetItem(text)
                item.setTextAlignment(align | Qt.AlignVCenter)
                item.setData(Qt.UserRole, r["id"])
                if k == "maintenance":
                    mstat = maintenance_status(r)
                    color_map = {"none": muted_color, "unset": warn_color,
                                 "overdue": danger_color, "soon": warn_color,
                                 "ok": success_color}
                    item.setForeground(color_map[mstat])
                    item.setToolTip(maintenance_tooltip(r))
                    if mstat == "overdue":
                        f = item.font()
                        f.setBold(True)
                        item.setFont(f)
                elif k == "m_expense":
                    fee = r.get("maintenance") or 0
                    if fee <= 0:
                        item.setForeground(muted_color)
                    else:
                        exp = r.get("maintenance_expense") or 0
                        item.setForeground(danger_color if exp > 0 else muted_color)
                elif k == "m_profit":
                    fee = r.get("maintenance") or 0
                    if fee <= 0:
                        item.setForeground(muted_color)
                    else:
                        profit = fee - (r.get("maintenance_expense") or 0)
                        if profit > 0:
                            item.setForeground(success_color)
                            f = item.font()
                            f.setBold(True)
                            item.setFont(f)
                        else:
                            item.setForeground(muted_color)
                elif text == "No info":
                    item.setForeground(muted_color)
                if k == "name":
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                self.table.setItem(y, x, item)
            if r["id"] == keep:
                selected_row = y
        for x, (k, title, _, align) in enumerate(COLUMNS):
            head = QTableWidgetItem(title)
            head.setTextAlignment(align | Qt.AlignVCenter)
            if k in HEADER_TIPS:
                head.setToolTip(HEADER_TIPS[k])
            self.table.setHorizontalHeaderItem(x, head)
        self.table.clearSelection()
        if selected_row is not None:
            self.table.selectRow(selected_row)
        self.table.blockSignals(False)

        self.stack.setCurrentIndex(0 if rows else 1)
        self.lbl_count.setText(f"{len(rows)} client{'s' if len(rows) != 1 else ''}")
        self.update_buttons()
        QTimer.singleShot(0, self._apply_column_widths)

    def add(self):
        self._blur_search()
        d = ClientDialog(self)
        if d.exec() and d.result_data:
            self.store.save(d.result_data)
            self.refresh()
            self.dataChanged.emit()

    def edit(self):
        cid = self.selected_id()
        if cid is None:
            return
        self._blur_search()
        d = ClientDialog(self, self.store.get(cid))
        if d.exec() and d.result_data:
            self.store.save(d.result_data, cid)
            self.refresh(keep=cid)
            self.dataChanged.emit()

    def pay(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        if row["total"] - row["paid"] <= 0:
            info(self, "This client has no outstanding balance.", "Nothing to collect")
            return
        self._blur_search()
        d = PaymentDialog(self, row)
        if d.exec() and d.result_cents:
            self.store.add_payment(cid, d.result_cents)
            self.refresh(keep=cid)
            self.dataChanged.emit()

    def add_maintenance(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        fee = row.get("maintenance") or 0
        if fee <= 0:
            error(self, "Set a maintenance fee for this client first (Edit).")
            return
        self._blur_search()
        d = MaintenanceDialog(self, row)
        if d.exec() and d.result:
            self.store.set_maintenance_due(cid, d.result)
            self.refresh(keep=cid)
            self.dataChanged.emit()

    def delete(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        self._blur_search()
        if confirm(self, "Delete client?",
                   f"“{row['name']}” will be removed permanently. This cannot be undone."):
            self.store.delete(cid)
            self.refresh()
            self.dataChanged.emit()

    def _export_rows(self):
        return [[r["name"], r.get("company") or "", r.get("email") or "", r.get("phone") or "",
                 r.get("afm") or "", r.get("service") or "", r["total"], r["paid"],
                 r["balance"], r["status"], r.get("date") or "",
                 r.get("maintenance") or 0, r.get("maintenance_expense") or 0,
                 (r.get("maintenance") or 0) - (r.get("maintenance_expense") or 0),
                 r.get("maintenance_due") or "", r.get("notes") or ""]
                for r in self.rows]

    def export_data(self):
        if not self.rows:
            info(self, "There is no data to export.", "Nothing to export")
            return
        self._blur_search()
        default = f"clients-{date.today().isoformat()}"
        d = ExportDialog(self, default)
        if not d.exec() or not d.result_path:
            return
        if d.result_format == "csv":
            self._save_csv(d.result_path)
        else:
            self._save_xlsx(d.result_path)

    def _save_csv(self, path):
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = csv.writer(f)
                w.writerow(self.HEADERS)
                for row in self._export_rows():
                    for i in (6, 7, 8, 11, 12, 13):
                        row[i] = plain_money(row[i])
                    w.writerow(row)
        except OSError as e:
            error(self, f"Could not save the file:\n{e}")
            return
        info(self, f"Saved to:\n{path}", "CSV exported")

    def _save_xlsx(self, path):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            error(self, "Excel export needs openpyxl. Install it with:\npip install openpyxl")
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Clients"
        ws.append(self.HEADERS)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FF6B00")
            cell.fill = PatternFill("solid", fgColor="0A0A0A")
            cell.alignment = Alignment(vertical="center")
        data = self._export_rows()
        for row in data:
            for i in (6, 7, 8, 11, 12, 13):
                row[i] = row[i] / 100
            ws.append(row)
        last = len(data) + 1
        ws.append(["Total"] + [""] * 5 + [f"=SUM({c}2:{c}{last})" for c in "GHI"]
                  + ["", ""] + [f"=SUM({c}2:{c}{last})" for c in "LMN"] + ["", ""])
        for cell in ws[last + 1]:
            cell.font = Font(bold=True)
        for r in range(2, last + 2):
            for c in (7, 8, 9, 12, 13, 14):
                ws.cell(r, c).number_format = '"€"#,##0.00'
        widths = [24, 22, 28, 16, 14, 24, 14, 14, 14, 10, 14, 14, 14, 14, 16, 36]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:P{last}"
        try:
            wb.save(path)
        except OSError as e:
            error(self, f"Could not save the file:\n{e}")
            return
        info(self, f"Saved to:\n{path}", "Excel exported")


class MainWindow(QMainWindow):
    def __init__(self, store=None, theme_manager=None):
        super().__init__()
        self.store = store or Store()
        self.theme = theme_manager or ThemeManager(QApplication.instance())
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 780)
        self.setMinimumSize(1100, 600)
        self._build()
        self._switch(0)

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        nav = QFrame()
        nav.setObjectName("nav")
        nav_lay = QHBoxLayout(nav)
        nav_lay.setContentsMargins(26, 8, 26, 0)
        nav_lay.setSpacing(0)

        self.tab_clients = self._tab_button("Client Accounts", 0)
        self.tab_dashboard = self._tab_button("Business Overview", 1)
        nav_lay.addWidget(self.tab_clients)
        nav_lay.addWidget(self.tab_dashboard)
        nav_lay.addStretch()
        outer.addWidget(nav)

        self.pages = QStackedWidget()
        self.clients_page = ClientsPage(self.store, self.theme)
        from dashboard_page import DashboardPage
        self.dashboard_page = DashboardPage(self.store, self.theme)
        self.pages.addWidget(self.clients_page)
        self.pages.addWidget(self.dashboard_page)
        outer.addWidget(self.pages, 1)

        self.clients_page.dataChanged.connect(self.dashboard_page.refresh)

    def _tab_button(self, text, index):
        b = QPushButton(text)
        b.setCheckable(True)
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(36)
        b.setObjectName("tab")
        b.clicked.connect(lambda: self._switch(index))
        return b

    def _switch(self, index):
        self.pages.setCurrentIndex(index)
        self.tab_clients.setChecked(index == 0)
        self.tab_dashboard.setChecked(index == 1)
        if index == 0:
            QTimer.singleShot(0, self.clients_page.after_show)
        else:
            self.dashboard_page.refresh()

    def closeEvent(self, event):
        if exit_confirm(self):
            event.accept()
        else:
            event.ignore()


def create_app():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    families = set(QFontDatabase.families())
    family = next((f for f in FONT_CHOICES if f in families), app.font().family())
    font = QFont(family, 10)
    font.setStyleStrategy(QFont.PreferAntialias)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    return app


def main():
    app = create_app()
    theme = ThemeManager(app)
    theme.apply()
    window = MainWindow(theme_manager=theme)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
