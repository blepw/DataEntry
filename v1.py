import csv
import os
import re
import sys
from datetime import date, datetime

from PySide6.QtCore import QEvent, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMainWindow, QPlainTextEdit, QPushButton, QStackedWidget,
    QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
from tinydb import TinyDB


APP_NAME = "Regency Clients"
DATA_DIR = os.path.join(os.path.expanduser("~"), "Regency ")
DB_PATH = os.path.join(DATA_DIR, "clients.json")

BLACK, WHITE = "#0A0A0A", "#FFFFFF"
ORANGE, ORANGE_DARK = "#FF6B00", "#E55F00"
ORANGE_SOFT, ORANGE_PILL = "#FFF3E8", "#FFD9B8"
GREEN, GREEN_DARK = "#0F8A3D", "#0C6F31"
GREEN_LIGHT = "#4ADE80"
RED, RED_DARK = "#C62828", "#A01E1E"
RED_LIGHT = "#F87171"
GREY_BG, GREY_LINE, GREY_MID, GREY_TEXT = "#F6F6F6", "#E6E6E6", "#C4C4C4", "#767676"
ROW_BG, ROW_HOVER, ROW_LINE = "#0A0A0A", "#1B1B1B", "#242424"
FONT_CHOICES = ("Segoe UI Variable Text", "Segoe UI", "Inter", "SF Pro Text", "Helvetica Neue",
                "Roboto", "Noto Sans", "Ubuntu", "DejaVu Sans", "Arial")

COLUMNS = [
    ("name", "Name", 110, Qt.AlignLeft),
    ("company", "Company", 80, Qt.AlignLeft),
    ("service", "Service", 110, Qt.AlignLeft),
    ("email", "Email", 125, Qt.AlignLeft),
    ("phone", "Phone", 95, Qt.AlignLeft),
    ("total", "Total", 80, Qt.AlignRight),
    ("paid", "Paid", 80, Qt.AlignRight),
    ("balance", "Balance", 84, Qt.AlignRight),
    ("status", "Status", 76, Qt.AlignCenter),
    ("date", "Date", 86, Qt.AlignCenter),
    ("maintenance", "Maint.", 82, Qt.AlignRight),
    ("m_expense", "Cost", 76, Qt.AlignRight),
    ("m_profit", "Profit", 76, Qt.AlignRight),
]
MIN_WIDTHS = {"name": 80, "company": 65, "service": 85, "email": 90, "phone": 80,
              "total": 70, "paid": 70, "balance": 74, "status": 68, "date": 76,
              "maintenance": 75, "m_expense": 70, "m_profit": 70}
HEADER_TIPS = {
    "maintenance": "Yearly maintenance fee charged to the client",
    "m_expense": "Yearly cost to deliver maintenance (hosting, tools, etc.)",
    "m_profit": "Yearly profit from maintenance (fee minus cost) — added to total profits",
}
MONEY_KEYS = {"total", "paid", "balance"}
STATUS_COL = next(i for i, c in enumerate(COLUMNS) if c[0] == "status")
PILLS = {
    "Paid": ("#D9F7E2", "#087A2E"),
    "Partial": (ORANGE_PILL, "#7A3300"),
    "Unpaid": ("#FFD6D6", "#9B1111"),
}
MAINT_COLORS = {
    "none": GREY_MID,
    "unset": ORANGE,
    "overdue": RED,
    "soon": ORANGE,
    "ok": GREEN,
}

STYLE = f"""
* {{ outline: 0; }}
QMainWindow, QDialog, QWidget#root {{ background: {WHITE}; }}
QLabel {{ color: {BLACK}; background: transparent; }}
QLabel#muted {{ color: {GREY_TEXT}; }}
QLabel#title {{ font-size: 26px; font-weight: 700; }}
QLabel#dialogTitle {{ font-size: 21px; font-weight: 700; }}
QLabel#caption {{ color: {GREY_TEXT}; font-size: 12px; }}
QFrame#accent {{ background: {ORANGE}; border-radius: 4px; }}

QFrame#card {{ background: {WHITE}; border: 1px solid {GREY_LINE}; border-radius: 16px; }}
QFrame#cardDark {{ background: {BLACK}; border: 1px solid {BLACK}; border-radius: 16px; }}
QFrame#card QLabel, QFrame#cardDark QLabel {{ background: transparent; border: none; }}
QLabel#cardLabel {{ color: {GREY_TEXT}; font-size: 12px; }}
QLabel#cardValue {{ font-size: 28px; font-weight: 700; }}
QFrame#cardDark QLabel#cardLabel {{ color: {GREY_MID}; }}
QFrame#cardDark QLabel#cardValue {{ color: {ORANGE}; }}

QLineEdit, QPlainTextEdit {{
    background: {WHITE}; color: {BLACK}; border: 1px solid {GREY_LINE}; border-radius: 10px;
    padding: 9px 12px; selection-background-color: {ORANGE}; selection-color: {BLACK};
}}
QLineEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {ORANGE}; }}

QPushButton {{
    background: {WHITE}; color: {BLACK}; border: 1px solid {GREY_LINE}; border-radius: 10px;
    padding: 8px 14px; font-weight: 500;
}}
QPushButton:hover {{ background: {GREY_BG}; border-color: {GREY_MID}; }}
QPushButton:pressed {{ background: {GREY_LINE}; }}
QPushButton:disabled {{ color: {GREY_MID}; background: {WHITE}; border-color: {GREY_LINE}; }}
QPushButton#primary {{ background: {ORANGE}; border: 1px solid {ORANGE}; color: {BLACK};
    font-weight: 700; }}
QPushButton#primary:hover {{ background: {ORANGE_DARK}; border-color: {ORANGE_DARK}; }}
QPushButton#dark {{ background: {BLACK}; border: 1px solid {BLACK}; color: {WHITE};
    font-weight: 700; }}
QPushButton#dark:hover {{ background: #2A2A2A; }}
QPushButton#green {{ background: {GREEN}; border: 1px solid {GREEN}; color: {WHITE};
    font-weight: 700; }}
QPushButton#green:hover {{ background: {GREEN_DARK}; border-color: {GREEN_DARK}; }}
QPushButton#red {{ background: {RED}; border: 1px solid {RED}; color: {WHITE};
    font-weight: 700; }}
QPushButton#red:hover {{ background: {RED_DARK}; border-color: {RED_DARK}; }}

QTableWidget {{ background: {WHITE}; color: {BLACK}; border: none; gridline-color: transparent;
    selection-background-color: {ORANGE}; selection-color: {BLACK}; }}
QTableWidget::item {{ background: {ROW_BG}; color: {WHITE}; padding: 0 2px;
    border-bottom: 1px solid {ROW_LINE}; }}
QTableWidget::item:hover {{ background: {ROW_HOVER}; }}
QTableWidget::item:selected {{ background: {ORANGE}; color: {BLACK}; }}
QHeaderView {{ background: {WHITE}; }}
QHeaderView::section {{ background: {WHITE}; color: {BLACK}; border: none;
    border-bottom: 2px solid {BLACK}; padding: 8px 2px; font-weight: 600; font-size: 12px; }}
QHeaderView::section:hover {{ color: {ORANGE}; }}
QTableCornerButton::section {{ background: {WHITE}; border: none; }}

QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {GREY_MID}; border-radius: 4px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: {ORANGE}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; height: 0; border: none; }}
QScrollBar:horizontal {{ height: 0; }}

QToolTip {{ background: {BLACK}; color: {WHITE}; border: none; padding: 6px 8px; }}
"""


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
        if text not in PILLS:
            return
        bg, fg = PILLS[text]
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


class StatCard(QFrame):
    def __init__(self, caption, dark=False, value_color=None):
        super().__init__()
        self.setObjectName("cardDark" if dark else "card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(2)
        lay.addWidget(label(caption, "cardLabel"))
        self.value = label("", "cardValue")
        if value_color:
            self.value.setStyleSheet(f"color: {value_color};")
        lay.addWidget(self.value)

    def set(self, text):
        self.value.setText(text)


class ClientDialog(QDialog):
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
        root.addWidget(label("Edit client" if row else "New client", "dialogTitle"))
        root.addSpacing(18)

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

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._focus_name)

    def _focus_name(self):
        if self.isVisible():
            self.fields["name"].setFocus()
            self.fields["name"].deselect()
            self.fields["name"].end(False)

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


class PaymentDialog(QDialog):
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

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._focus_amount)

    def _focus_amount(self):
        if self.isVisible():
            self.edit.setFocus()
            self.edit.selectAll()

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


class MaintenanceDialog(QDialog):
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

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self._focus)

    def _focus(self):
        if self.isVisible():
            self.edit.setFocus()
            self.edit.selectAll()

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


class MainWindow(QMainWindow):
    HEADERS = ["Name", "Company", "Email", "Phone", "VAT", "Service", "Total",
               "Paid", "Balance", "Status", "Date", "Maintenance", "Maintenance expense",
               "Maintenance profit", "Maintenance due", "Notes"]

    def __init__(self, store=None):
        super().__init__()
        self.store = store or Store()
        self.rows = []
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 780)
        self.setMinimumSize(1100, 600)
        self._build()
        self.refresh()

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.table.setFocus)

    def closeEvent(self, event):
        if exit_confirm(self):
            event.accept()
        else:
            event.ignore()

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(26, 22, 26, 16)
        outer.setSpacing(0)

        topline = QHBoxLayout()
        accent = QFrame()
        accent.setObjectName("accent")
        accent.setFixedSize(8, 28)
        topline.addWidget(accent)
        topline.addSpacing(12)
        topline.addWidget(label("Clients", "title"))
        topline.addStretch()
        outer.addLayout(topline)

        outer.addSpacing(6)
        subline = QHBoxLayout()
        subline.addWidget(label("Projects, payments, maintenance and profits", "muted"))
        subline.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search clients")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(280)
        subline.addWidget(self.search)
        outer.addLayout(subline)

        outer.addSpacing(18)
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.card_total = StatCard("Total billed")
        self.card_paid = StatCard("Received")
        self.card_due = StatCard("Outstanding", dark=True)
        self.card_profit = StatCard("Maint. profit / yr", value_color=GREEN)
        for card in (self.card_total, self.card_paid, self.card_due, self.card_profit):
            cards.addWidget(card, 1)
        outer.addLayout(cards)

        outer.addSpacing(18)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        bar.addWidget(button("+  New client", self.add, "primary"))
        self.btn_edit = button("Edit", self.edit)
        self.btn_pay = button("Add payment", self.pay)
        self.btn_maint = button("Maint. paid", self.add_maintenance)
        self.btn_del = button("Delete", self.delete)
        for b in (self.btn_edit, self.btn_pay, self.btn_maint, self.btn_del):
            bar.addWidget(b)
        bar.addStretch()
        bar.addWidget(button("Export CSV", self.export_csv))
        bar.addWidget(button("Export Excel", self.export_xlsx, "dark"))
        outer.addLayout(bar)

        outer.addSpacing(14)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setShowGrid(False)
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
        self.table.setItemDelegateForColumn(STATUS_COL, StatusDelegate(self.table))
        header = self.table.horizontalHeader()
        header.setSectionsClickable(False)
        header.setHighlightSections(False)
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(40)
        header.setFixedHeight(38)
        for i in range(len(COLUMNS)):
            header.setSectionResizeMode(i, QHeaderView.Fixed)
        self.table.viewport().installEventFilter(self)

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
        self.search.textChanged.connect(lambda _: self.debounce.start())
        self.table.itemSelectionChanged.connect(self.update_buttons)
        self.table.itemDoubleClicked.connect(lambda _: self.edit())
        QShortcut(QKeySequence(Qt.Key_Delete), self.table, activated=self.delete)
        QShortcut(QKeySequence.Find, self, activated=self.search.setFocus)

    def eventFilter(self, obj, event):
        if obj is self.table.viewport() and event.type() == QEvent.Resize:
            self._apply_column_widths()
        return super().eventFilter(obj, event)

    def _apply_column_widths(self):
        total = self.table.viewport().width()
        if total <= 0:
            return
        mins = [MIN_WIDTHS[c[0]] for c in COLUMNS]
        weights = [float(c[2]) for c in COLUMNS]
        base = sum(mins)
        if total <= base:
            widths = list(mins)
        else:
            extra = total - base
            tw = sum(weights)
            raw = [m + extra * w / tw for m, w in zip(mins, weights)]
            widths = [int(r) for r in raw]
            rem = total - sum(widths)
            order = sorted(range(len(raw)), key=lambda i: raw[i] - widths[i], reverse=True)
            for i in order[:rem]:
                widths[i] += 1
        header = self.table.horizontalHeader()
        for i, w in enumerate(widths):
            header.resizeSection(i, w)

    def selected_id(self):
        items = self.table.selectedItems()
        return items[0].data(Qt.UserRole) if items else None

    def update_buttons(self):
        enabled = self.selected_id() is not None
        for b in (self.btn_edit, self.btn_pay, self.btn_maint, self.btn_del):
            b.setEnabled(enabled)

    def refresh(self, keep=None):
        keep = keep if keep is not None else self.selected_id()
        rows = []
        for r in self.store.all(self.search.text()):
            r["balance"] = r["total"] - r["paid"]
            r["status"] = status_of(r["total"], r["paid"])
            rows.append(r)
        self.rows = rows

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
                    item.setForeground(QColor(MAINT_COLORS[mstat]))
                    item.setToolTip(maintenance_tooltip(r))
                    if mstat == "overdue":
                        f = item.font()
                        f.setBold(True)
                        item.setFont(f)
                elif k == "m_expense":
                    fee = r.get("maintenance") or 0
                    if fee <= 0:
                        item.setForeground(QColor(GREY_MID))
                    else:
                        exp = r.get("maintenance_expense") or 0
                        item.setForeground(QColor(RED_LIGHT) if exp > 0 else QColor(GREY_MID))
                elif k == "m_profit":
                    fee = r.get("maintenance") or 0
                    if fee <= 0:
                        item.setForeground(QColor(GREY_MID))
                    else:
                        profit = fee - (r.get("maintenance_expense") or 0)
                        if profit > 0:
                            item.setForeground(QColor(GREEN_LIGHT))
                            f = item.font()
                            f.setBold(True)
                            item.setFont(f)
                        else:
                            item.setForeground(QColor(GREY_MID))
                elif text == "No info":
                    item.setForeground(QColor(GREY_MID))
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
        total = sum(r["total"] for r in rows)
        paid = sum(r["paid"] for r in rows)
        profit = sum((r.get("maintenance") or 0) - (r.get("maintenance_expense") or 0)
                     for r in rows)
        self.card_total.set(fmt_money(total))
        self.card_paid.set(fmt_money(paid))
        self.card_due.set(fmt_money(total - paid))
        self.card_profit.set(fmt_money(profit))
        self.lbl_count.setText(f"{len(rows)} client{'s' if len(rows) != 1 else ''}")
        self.update_buttons()
        QTimer.singleShot(0, self._apply_column_widths)

    def add(self):
        d = ClientDialog(self)
        if d.exec() and d.result_data:
            self.store.save(d.result_data)
            self.refresh()

    def edit(self):
        cid = self.selected_id()
        if cid is None:
            return
        d = ClientDialog(self, self.store.get(cid))
        if d.exec() and d.result_data:
            self.store.save(d.result_data, cid)
            self.refresh(keep=cid)

    def pay(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        if row["total"] - row["paid"] <= 0:
            info(self, "This client has no outstanding balance.", "Nothing to collect")
            return
        d = PaymentDialog(self, row)
        if d.exec() and d.result_cents:
            self.store.add_payment(cid, d.result_cents)
            self.refresh(keep=cid)

    def add_maintenance(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        fee = row.get("maintenance") or 0
        if fee <= 0:
            error(self, "Set a maintenance fee for this client first (Edit).")
            return
        d = MaintenanceDialog(self, row)
        if d.exec() and d.result:
            self.store.set_maintenance_due(cid, d.result)
            self.refresh(keep=cid)

    def delete(self):
        cid = self.selected_id()
        if cid is None:
            return
        row = self.store.get(cid)
        if confirm(self, "Delete client?",
                   f"“{row['name']}” will be removed permanently. This cannot be undone."):
            self.store.delete(cid)
            self.refresh()

    def _export_rows(self):
        return [[r["name"], r.get("company") or "", r.get("email") or "", r.get("phone") or "",
                 r.get("afm") or "", r.get("service") or "", r["total"], r["paid"],
                 r["balance"], r["status"], r.get("date") or "",
                 r.get("maintenance") or 0, r.get("maintenance_expense") or 0,
                 (r.get("maintenance") or 0) - (r.get("maintenance_expense") or 0),
                 r.get("maintenance_due") or "", r.get("notes") or ""]
                for r in self.rows]

    def export_csv(self):
        if not self.rows:
            info(self, "There is no data to export.", "Nothing to export")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", f"clients-{date.today().isoformat()}.csv", "CSV (*.csv)")
        if not path:
            return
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
        info(self, "Your CSV file has been saved.", "CSV exported")

    def export_xlsx(self):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Alignment, Font, PatternFill
            from openpyxl.utils import get_column_letter
        except ImportError:
            error(self, "Excel export needs openpyxl. Install it with:\npip install openpyxl")
            return
        if not self.rows:
            info(self, "There is no data to export.", "Nothing to export")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Excel", f"clients-{date.today().isoformat()}.xlsx", "Excel (*.xlsx)")
        if not path:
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
        info(self, "Your Excel file has been saved.", "Excel exported")


def create_app():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    families = set(QFontDatabase.families())
    family = next((f for f in FONT_CHOICES if f in families), app.font().family())
    font = QFont(family, 10)
    font.setStyleStrategy(QFont.PreferAntialias)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)
    app.setStyleSheet(STYLE)
    return app


def main():
    app = create_app()
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()