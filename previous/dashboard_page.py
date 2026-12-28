from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QSizePolicy, QVBoxLayout, QWidget,
)
from clients_page import fmt_money, status_of, StatCard, label


def _chart_title_font(base):
    f = QFont(base)
    f.setPointSizeF(9.5)
    f.setBold(True)
    f.setLetterSpacing(QFont.AbsoluteSpacing, 0.8)
    return f


class DonutChart(QWidget):
    def __init__(self, title="", theme=None, parent=None):
        super().__init__(parent)
        self.title = title
        self.segments = []
        self.center_value = ""
        self.theme = theme or {}
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_theme(self, t):
        self.theme = t
        self.update()

    def set_data(self, segments, center_value=""):
        self.segments = segments
        self.center_value = center_value
        self.update()

    def paintEvent(self, event):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        base = QFont(self.font())

        title_h = 20
        p.setFont(_chart_title_font(base))
        p.setPen(QColor(t.get("text_muted", "#9BA3AF")))
        p.drawText(QRectF(0, 0, w, title_h), Qt.AlignLeft | Qt.AlignVCenter,
                   self.title.upper())

        top = title_h + 8
        area_h = h - top - 4
        if area_h < 30:
            return

        pad = 2
        gap = 14
        n = len(self.segments)
        legend_w = 0
        if n > 0:
            f = QFont(base)
            f.setPointSizeF(9)
            fm = QFontMetrics(f)
            longest = max(fm.horizontalAdvance(f"{s[0]}  {s[3]}") for s in self.segments)
            legend_w = min(longest + 26, max(90, int(w * 0.40)))

        avail_w = w - pad * 2 - legend_w - (gap if legend_w else 0)
        d = min(avail_w, area_h)
        if d < 50 and legend_w > 0:
            legend_w = 0
            gap = 0
            d = min(w - pad * 2, area_h)
        if d < 24:
            return

        if legend_w:
            x = pad
        else:
            x = pad + (w - pad * 2 - d) / 2
        rect = QRectF(x, top + (area_h - d) / 2, d, d)

        total = sum(s[1] for s in self.segments)
        thickness = max(d * 0.17, 4)
        surface = t.get("surface", "#FFFFFF")
        border = t.get("border", "#E6E6E6")

        if total <= 0:
            pen = QPen(QColor(border))
            pen.setWidthF(thickness)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            inset = thickness / 2
            p.drawEllipse(rect.adjusted(inset, inset, -inset, -inset))
        else:
            start = 90 * 16
            sep = QPen(QColor(surface))
            sep.setWidthF(2)
            for seg in self.segments:
                label_text, value, kind, disp = seg
                if value <= 0:
                    continue
                span = int(-360 * 16 * value / total)
                p.setPen(sep)
                p.setBrush(QColor(t.get(kind, "#3B6FD4")))
                p.drawPie(rect, start, span)
                start += span

            hole = rect.adjusted(thickness, thickness, -thickness, -thickness)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(surface))
            p.drawEllipse(hole)

            if self.center_value and hole.width() > 36:
                f = QFont(base)
                f.setPointSizeF(max(8, min(14, hole.width() / 6)))
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor(t.get("text", "#000000")))
                p.drawText(hole, Qt.AlignCenter, self.center_value)

        if not legend_w or n == 0:
            return

        lx = pad + d + gap
        row_h = min(30, area_h / n)
        if row_h < 16:
            return
        legend_h = n * row_h
        ly = top + max((area_h - legend_h) / 2, 0)

        for seg in self.segments:
            label_text, value, kind, disp = seg
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(t.get(kind, "#3B6FD4")))
            p.drawRoundedRect(QRectF(lx, ly + row_h / 2 - 4, 8, 8), 2, 2)
            f = QFont(base)
            f.setPointSizeF(9)
            p.setFont(f)
            fm = QFontMetrics(f)
            avail = legend_w - 16
            text = fm.elidedText(f"{label_text}  {disp}", Qt.ElideRight, avail)
            p.setPen(QColor(t.get("text", "#000000")))
            p.drawText(QRectF(lx + 16, ly, avail, row_h),
                       Qt.AlignLeft | Qt.AlignVCenter, text)
            ly += row_h


class BarChart(QWidget):
    def __init__(self, title="", theme=None, parent=None):
        super().__init__(parent)
        self.title = title
        self.bars = []
        self.theme = theme or {}
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_theme(self, t):
        self.theme = t
        self.update()

    def set_data(self, bars):
        self.bars = bars
        self.update()

    def paintEvent(self, event):
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        base = QFont(self.font())

        title_h = 20
        p.setFont(_chart_title_font(base))
        p.setPen(QColor(t.get("text_muted", "#9BA3AF")))
        p.drawText(QRectF(0, 0, w, title_h), Qt.AlignLeft | Qt.AlignVCenter,
                   self.title.upper())

        if not self.bars:
            f = QFont(base)
            f.setPointSizeF(9.5)
            p.setFont(f)
            p.setPen(QColor(t.get("text_muted", "#9BA3AF")))
            p.drawText(QRectF(0, title_h, w, h - title_h), Qt.AlignCenter,
                       "No maintenance data yet")
            return

        value_h = 18
        cat_h = 20
        top = title_h + 10 + value_h
        bottom = h - cat_h - 4
        if bottom - top < 30:
            return

        max_val = max((b[1] for b in self.bars), default=0)
        if max_val <= 0:
            max_val = 1

        n = len(self.bars)
        left = 6
        right = 6
        slot_w = (w - left - right) / n
        bar_w = min(slot_w * 0.45, 70)

        p.setPen(QPen(QColor(t.get("border", "#E6E6E6")), 1))
        p.drawLine(left, bottom, w - right, bottom)

        for i, bar in enumerate(self.bars):
            lab, val, kind, disp = bar
            cx = left + slot_w * (i + 0.5)
            bh = (bottom - top) * (val / max_val) if val > 0 else 0
            x = cx - bar_w / 2
            y = bottom - bh

            if bh > 0:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t.get(kind, "#3B6FD4")))
                p.drawRoundedRect(QRectF(x, y, bar_w, bh), 6, 6)

            f = QFont(base)
            f.setPointSizeF(9)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(t.get("text", "#000000")))
            p.drawText(QRectF(cx - slot_w / 2, y - value_h - 2, slot_w, value_h),
                       Qt.AlignHCenter | Qt.AlignBottom, disp)

            f = QFont(base)
            f.setPointSizeF(8.5)
            p.setFont(f)
            p.setPen(QColor(t.get("text_muted", "#9BA3AF")))
            p.drawText(QRectF(cx - slot_w / 2, bottom + 4, slot_w, cat_h),
                       Qt.AlignHCenter | Qt.AlignTop, lab)


class DashboardPage(QWidget):
    def __init__(self, store, theme_manager, parent=None):
        super().__init__(parent)
        self.store = store
        self.theme_mgr = theme_manager
        self._build()
        self.theme_mgr.changed.connect(self._on_theme)
        self._on_theme()
        self.refresh()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 22, 26, 20)
        outer.setSpacing(0)

        topline = QHBoxLayout()
        accent = QFrame()
        accent.setObjectName("accent")
        accent.setFixedSize(8, 28)
        topline.addWidget(accent)
        topline.addSpacing(12)
        topline.addWidget(label("Business Overview", "title"))
        topline.addStretch()
        outer.addLayout(topline)

        outer.addSpacing(8)
        outer.addWidget(label("Revenue, outstanding balances and maintenance profit", "muted"))

        outer.addSpacing(22)
        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.card_total = StatCard("Total billed")
        self.card_paid = StatCard("Received")
        self.card_due = StatCard("Outstanding", dark=True)
        self.card_profit = StatCard("Maint. profit / yr", accent=True)
        for c in (self.card_total, self.card_paid, self.card_due, self.card_profit):
            cards.addWidget(c, 1)
        outer.addLayout(cards)

        outer.addSpacing(18)
        charts_row = QHBoxLayout()
        charts_row.setSpacing(14)
        self.chart_revenue = DonutChart("Revenue breakdown")
        self.chart_status = DonutChart("Client status")
        charts_row.addWidget(self._card(self.chart_revenue), 1)
        charts_row.addWidget(self._card(self.chart_status), 1)
        outer.addLayout(charts_row, 1)

        outer.addSpacing(14)
        self.chart_maint = BarChart("Maintenance")
        outer.addWidget(self._card(self.chart_maint), 1)

    def _card(self, widget):
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.addWidget(widget)
        return card

    def _on_theme(self):
        t = self.theme_mgr.current()
        self.chart_revenue.set_theme(t)
        self.chart_status.set_theme(t)
        self.chart_maint.set_theme(t)

    def refresh(self):
        rows = self.store.all()
        total = sum(r["total"] for r in rows)
        paid = sum(r["paid"] for r in rows)
        outstanding = total - paid
        profit = sum((r.get("maintenance") or 0) - (r.get("maintenance_expense") or 0)
                     for r in rows)

        self.card_total.set(fmt_money(total))
        self.card_paid.set(fmt_money(paid))
        self.card_due.set(fmt_money(outstanding))
        self.card_profit.set(fmt_money(profit))

        self.chart_revenue.set_data([
            ("Received", paid, "success", fmt_money(paid)),
            ("Outstanding", max(outstanding, 0), "warning", fmt_money(outstanding)),
        ], center_value=fmt_money(total))

        paid_n = sum(1 for r in rows if status_of(r["total"], r["paid"]) == "Paid")
        partial_n = sum(1 for r in rows if status_of(r["total"], r["paid"]) == "Partial")
        unpaid_n = sum(1 for r in rows if status_of(r["total"], r["paid"]) == "Unpaid")
        self.chart_status.set_data([
            ("Paid", paid_n, "success", str(paid_n)),
            ("Partial", partial_n, "warning", str(partial_n)),
            ("Unpaid", unpaid_n, "danger", str(unpaid_n)),
        ], center_value=str(len(rows)))

        fees = sum(r.get("maintenance") or 0 for r in rows)
        cost = sum(r.get("maintenance_expense") or 0 for r in rows)
        self.chart_maint.set_data([
            ("Fees", fees, "warning", fmt_money(fees)),
            ("Cost", cost, "danger", fmt_money(cost)),
            ("Profit", max(profit, 0), "success", fmt_money(profit)),
        ])
