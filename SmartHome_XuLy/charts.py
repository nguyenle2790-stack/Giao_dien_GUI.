"""Đường dữ liệu, vùng màu, nhãn thời gian và chỉ số dưới con trỏ."""

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PyQt5.QtCore import Qt, pyqtSignal as Signal
from PyQt5.QtGui import QBrush, QColor, QCursor, QFont, QGradient, QLinearGradient
from PyQt5.QtWidgets import QFrame, QToolTip

from data import LIMIT
from widgets import BLUE, INK, MUTED, RED, TEAL, VIOLET, WHITE


def fmt(n, d=1):
    return f"{n:.{d}f}".replace(".", ",")


class Trend(pg.PlotWidget):
    zoom = Signal(float, float)

    def wheelEvent(self, event):
        if self.outdoor or self.samples is None or len(self.samples[0]) < 3:
            event.ignore()
            return
        x = self.getViewBox().mapSceneToView(event.posF()).x()
        self.zoom.emit(x, 0.65 if event.angleDelta().y() > 0 else 1.55)
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if not self.outdoor:
            self.zoom.emit(0.0, 0.0)
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)

    def sizeHint(self):
        return self.minimumSize()

    def __init__(self, color, gas=False, outdoor=False):
        super().__init__(background=WHITE)
        self.setMinimumSize(120, 78 if outdoor else 76)
        self.setMenuEnabled(False)
        self.hideButtons()
        self.setMouseEnabled(x=False, y=False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet("border:none")
        self.getPlotItem().layout.setContentsMargins(0, 0, 0, 0)
        self.getViewBox().setDefaultPadding(0)
        font = QFont("Inter")
        font.setPixelSize(11)
        for name in ("bottom", "left"):
            a = self.getAxis(name)
            a.setStyle(
                tickFont=font, tickLength=0, tickTextOffset=5, autoExpandTextSpace=False
            )
            a.setPen(pg.mkPen("#e3ecf3", width=1))
            a.setTextPen(MUTED)
            a.setTickPen(pg.mkPen("#cedce8"))
        self.getAxis("left").setWidth(47)
        self.getAxis("bottom").setHeight(21)
        self.showGrid(y=True, alpha=0.42)
        self.tint = color
        self.outdoor = outdoor
        self.gas = gas
        grad = QLinearGradient(0, 0, 0, 1)
        grad.setCoordinateMode(QGradient.CoordinateMode.ObjectBoundingMode)
        c = QColor(color)
        c.setAlpha(55)
        grad.setColorAt(0, c)
        c.setAlpha(3)
        grad.setColorAt(1, c)
        self.line = self.plot(pen=pg.mkPen(color, width=2.3), brush=QBrush(grad))
        self.final = self.plot(
            pen=None,
            symbol="o",
            symbolSize=8,
            symbolPen=pg.mkPen(WHITE, width=1.3),
            symbolBrush=color,
        )
        if outdoor:
            self.forecast = self.plot(
                pen=pg.mkPen(VIOLET, width=2, style=Qt.PenStyle.DashLine),
                symbol="o",
                symbolSize=5,
                symbolPen=None,
                symbolBrush=VIOLET,
            )
        if gas:
            self.addItem(
                pg.InfiniteLine(
                    pos=LIMIT,
                    angle=0,
                    pen=pg.mkPen(RED, width=1.15, style=Qt.PenStyle.DashLine),
                )
            )
            self.high = self.plot(pen=pg.mkPen(RED, width=2.6), connect="finite")
        self.marker = pg.InfiniteLine(
            angle=90, pen=pg.mkPen("#8499ad", width=1, style=Qt.PenStyle.DotLine)
        )
        self.addItem(self.marker, ignoreBounds=True)
        self.marker.hide()
        self.scene().sigMouseMoved.connect(self.hover)
        self.samples = None

    def plot_subset(self, x, v):
        # Giữ cả cực tiểu và cực đại trong từng nhóm, kể cả đỉnh gas rất ngắn.
        if len(x) <= 2400:
            return np.arange(len(x))
        width = int(np.ceil(len(x) / 1199))
        n = len(x) // width
        part = v[: n * width].reshape(n, width)
        off = np.arange(n) * width
        return np.unique(
            np.r_[
                0,
                off + part.argmin(axis=1),
                off + part.argmax(axis=1),
                n * width + v[n * width :].argmax()
                if n * width < len(x)
                else len(x) - 1,
                len(x) - 1,
            ]
        )

    def draw_line(self, x, v, bottom):
        ix = self.plot_subset(x, v)
        xx = x[ix]
        yy = v[ix]
        self.draw_count = len(ix)
        if len(x) > 2:
            dt = np.diff(x)
            gap = np.flatnonzero(dt > np.median(dt) * 1.5)
            if len(gap):
                cut = np.unique(np.searchsorted(ix, gap + 1))
                xx = np.insert(xx, cut, xx[cut])
                yy = np.insert(yy, cut, np.nan)
        self.line.setData(xx, yy, fillLevel=bottom, connect="finite")
        if self.gas:
            mask = yy >= LIMIT
            spikes = mask | np.r_[False, mask[:-1]] | np.r_[mask[1:], False]
            self.high.setData(xx, np.where(spikes, yy, np.nan), connect="finite")

    def zoom_range(self, lo, hi):
        x, t, v, unit, _ = self.samples
        self.setXRange(lo, hi, padding=0)
        l, r = np.searchsorted(x, [lo, hi])
        h = min(len(x), r + 1)
        l = max(0, l - 1)
        if h <= l:
            return
        self.draw_line(x[l:h], v[l:h], self.low)
        ticks = np.unique(
            np.linspace(l, h - 1, max(2, min(6, self.width() // 95)))
            .round()
            .astype(int)
        )
        fmt = (
            "%d/%m"
            if hi - lo > 86400 * 2
            else "%d/%m %Hh"
            if hi - lo > 86400
            else "%H:%M"
        )
        self.getAxis("bottom").setTicks(
            [[(float(x[i]), t[i].strftime(fmt)) for i in ticks]]
        )

    def leaveEvent(self, event):
        self.marker.hide()
        QToolTip.hideText()
        super().leaveEvent(event)

    def hover(self, point):
        if self.samples is None or not self.getViewBox().sceneBoundingRect().contains(
            point
        ):
            self.marker.hide()
            return
        x, t, v, unit, pred = self.samples
        pos = self.getViewBox().mapSceneToView(point).x()
        i = int(np.clip(np.searchsorted(x, pos), 0, len(x) - 1))
        if i and pos - x[i - 1] < x[i] - pos:
            i -= 1
        self.marker.setValue(x[i])
        self.marker.show()
        text = t[i].strftime("%d/%m/%Y • %H:%M")
        if i < len(v):
            text += f"\n{fmt(v[i])} {unit}"
        if pred is not None and np.isfinite(pred[i]):
            text += f"\nAI  {fmt(pred[i])} {unit}"
        QToolTip.showText(QCursor.pos(), text, self)

    def draw(self, times, values, unit, pred=None, days=False):
        self.marker.hide()
        if not len(values):
            self.samples = None
            self.line.clear()
            self.final.clear()
            if self.outdoor:
                self.forecast.clear()
            return
        v = np.array(values, dtype=float)
        t = pd.DatetimeIndex(times)
        if pred is not None and np.isfinite(pred).any():
            t = t.append(pd.DatetimeIndex([t[-1] + pd.Timedelta(hours=1)]))
            pred = np.r_[np.nan, pred]
            pred[1:][(t[1:] - t[:-1]) != pd.Timedelta(hours=1)] = np.nan
        else:
            pred = None
        x = (t - t[0]).total_seconds().to_numpy()
        self.samples = x, t, v, unit, pred
        allv = np.r_[v, pred] if pred is not None else v
        a, b = np.nanmin(allv), np.nanmax(allv)
        if self.gas:
            bottom = 0
            top = max(600, int(np.ceil(b / 100)) * 100)
            ticks = [0, LIMIT, top]

        else:
            bottom = np.floor(a - 0.14)
            top = np.ceil(b + 0.14)
            if unit in ("%", "km/h"):
                bottom = max(bottom, 0)
            if unit == "%":
                top = min(top, 100)
            ticks = [bottom, (bottom + top) / 2, top]
        margin = max(1, x[-1]) * max(0.032, 25 / max(135, self.width() - 100))
        self.setXRange(-margin, max(1, x[-1]) + margin, padding=0)
        self.setYRange(bottom, top, padding=0.145)
        self.getAxis("left").setTicks(
            [[(float(n), fmt(n, 0 if n == int(n) else 1)) for n in ticks]]
        )
        pattern = (
            "%d/%m"
            if days or x[-1] > 86400 * 2
            else (
                "%d/%m %Hh"
                if x[-1] >= 86400
                else ("%H:%M:%S" if x[-1] < 60 else "%H:%M")
            )
        )
        count = min(
            len(t),
            max(
                2,
                min(
                    9 if self.outdoor else 7,
                    self.width() // (125 if len(pattern) > 6 else 85),
                ),
            ),
        )
        inds = np.unique(np.linspace(0, len(t) - 1, count).round().astype(int))
        self.getAxis("bottom").setTicks(
            [[(float(x[i]), t[i].strftime(pattern)) for i in inds]]
        )
        self.low = bottom
        self.draw_line(x[: len(v)], v, bottom)
        self.final.setData(
            [x[len(v) - 1]],
            [v[-1]],
            symbolBrush=RED if self.gas and v[-1] >= LIMIT else self.tint,
        )
        if self.outdoor:
            if pred is not None:
                self.forecast.setData(x, pred, connect="finite")
            else:
                self.forecast.clear()


class Sensor:
    def __init__(self, ui, key):
        from widgets import install_widget

        self.key = key
        self.card = getattr(ui, key + "Card")
        self.value = getattr(ui, key + "Value")
        self.unit, color = {
            "temperature": ("°C", "#ee842b"),
            "humidity": ("%", BLUE),
            "gas": ("ppm", TEAL),
        }[key]
        if key == "gas":
            self.status = ui.gasStatus
        self.alert = None
        name = key + "Plot"
        self.trend = install_widget(getattr(ui, name), Trend(color, key == "gas"))
        setattr(ui, name, self.trend)

    def update_data(self, frame):
        v = frame[self.key].iloc[-1]
        self.value.setText(
            f"{fmt(v, 0 if self.key == 'gas' and float(v).is_integer() else 1)} {self.unit}"
        )
        if self.key == "gas" and self.alert != bool(v >= LIMIT):
            self.alert = bool(v >= LIMIT)
            self.status.setText(
                "Vượt ngưỡng thử!" if self.alert else f"Ngưỡng thử {LIMIT} ppm"
            )
            self.card.setStyleSheet(
                "QFrame#gasCard {border:2px solid #df4955}" if self.alert else ""
            )
            self.value.setStyleSheet(
                "font-size:26px;font-weight:700;color:" + (RED if self.alert else INK)
            )
        self.trend.draw(frame.index, frame[self.key], self.unit)
