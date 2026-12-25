"""Ba thiết bị mô phỏng. Giao diện nằm trong giao diện.ui, hành vi nằm ở đây."""

from PyQt5.QtCore import QObject
from widgets import install_widget
import math
import time

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal as Signal
from PyQt5.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)
from PyQt5.QtWidgets import (
    QAbstractButton,
    QSizePolicy,
)

CENTER = Qt.AlignmentFlag.AlignCenter
HAND = Qt.CursorShape.PointingHandCursor
NAMES = {"bulb": "Đèn", "fan": "Quạt", "ac": "Máy lạnh"}
SPEEDS = ("Thấp", "Vừa", "Cao")


def gradient(top, bottom, a, b):
    fill = QLinearGradient(0, top, 0, bottom)
    fill.setColorAt(0, QColor(a))
    fill.setColorAt(1, QColor(b))
    return fill


def pen(color, width=2):
    return QPen(
        QColor(color),
        width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


class Appliance(QAbstractButton):
    """Nút hình thiết bị. Mỗi hình được vẽ trong hệ tọa độ 120 × 120."""

    def __init__(self, device):
        super().__init__(device.card)
        self.device = device
        self.setCheckable(True)
        self.setChecked(device.kind != "ac")
        self.setMinimumSize(110, 84)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setCursor(HAND)
        self.setAccessibleName("Bật hoặc tắt " + NAMES[device.kind])
        self.setToolTip("Nhấn vào hình để bật hoặc tắt")
        self.phase = 0
        self.last = time.monotonic()
        self.timer = QTimer(self)
        self.timer.setInterval(25)
        self.timer.timeout.connect(self.tick)

    def sync(self):
        # Chỉ chạy bộ định thời khi quạt hoặc máy lạnh đang hoạt động.
        move = self.isChecked() and self.device.kind != "bulb" and self.isVisible()
        if move and not self.timer.isActive():
            self.last = time.monotonic()
            self.timer.start()
        elif not move:
            self.timer.stop()
        self.update()

    def showEvent(self, event):
        super().showEvent(event)
        self.sync()

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def rate(self):
        d = self.device
        if d.kind == "fan":
            return (0.32, 0.86, 1.7)[d.level - 1]
        return {"Cool": 0.65 + (30 - d.degrees) * 0.045, "Dry": 0.48, "Fan": 0.9}[
            d.mode
        ]

    def tick(self):
        # Dùng thời gian thực để chuyển tốc độ mà không làm nhảy góc cánh.
        now = time.monotonic()
        self.phase = (self.phase + (now - self.last) * self.rate()) % 1
        self.last = now
        self.update()

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if not self.isEnabled():
                p.setOpacity(0.56)
            p.translate(self.width() / 2, self.height() / 2)
            scale = min(164, self.width(), self.height()) / 120
            if self.isDown():
                scale *= 0.95
            p.scale(scale, scale)
            p.translate(-60, -60)
            on = self.isChecked()
            kind = self.device.kind
            tint = {"bulb": "#fff8e3", "fan": "#e3f8f4", "ac": "#e7f3ff"}[kind]
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(tint if on else "#f0f4f8"))
            p.drawEllipse(9, 9, 102, 102)
            if self.hasFocus():
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(pen("#5b9dd4", 1.4))
                p.drawEllipse(6, 6, 108, 108)
            getattr(self, "draw_" + kind)(p, on)

    def draw_bulb(self, p, on):
        b = self.device.brightness / 100 if on else 0
        if on:
            halo = QRadialGradient(60, 49, 33 + 25 * b)
            halo.setColorAt(0, QColor(255, 187, 0, 255))
            halo.setColorAt(0.61, QColor(255, 195, 26, int(200 * b)))
            halo.setColorAt(1, QColor(255, 207, 41, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(halo)
            p.drawEllipse(0, -11, 120, 120)
            p.save()
            p.translate(60, 49)
            p.setPen(pen(QColor(234, 145, 7, int(255 * b)), 2.6))
            for i in range(-4, 5):
                p.save()
                p.rotate(i * 30)
                p.drawLine(QPointF(0, -32), QPointF(0, -34 - 7 * b))
                p.restore()
            p.restore()
        glass = QPainterPath(QPointF(49, 80))
        glass.cubicTo(49, 69, 34, 66, 34, 48)
        glass.cubicTo(34, 13, 86, 13, 86, 48)
        glass.cubicTo(86, 66, 71, 69, 71, 80)
        glass.closeSubpath()
        p.setPen(pen("#ce840c" if on else "#698096", 2.2))
        fill = QRadialGradient(56, 43, 37)
        fill.setColorAt(0, QColor(255, 215 + int(40 * b), 118 + int(126 * b)))
        fill.setColorAt(
            1, QColor(222 + int(33 * b), 147 + int(69 * b), 34 + int(35 * b))
        )
        p.setBrush(fill if on else gradient(23, 80, "#edf4f9", "#bdcddd"))
        p.drawPath(glass)
        p.setPen(pen("#ffffff", 3))
        p.drawArc(41, 30, 36, 36, 105 * 16, 55 * 16)
        p.setPen(pen("#a86e1b" if on else "#70879c", 2))
        p.drawPolyline(
            [
                QPointF(x, y)
                for x, y in [
                    (56, 80),
                    (55, 60),
                    (49, 53),
                    (55, 56),
                    (60, 52),
                    (65, 56),
                    (71, 53),
                    (65, 60),
                    (64, 80),
                ]
            ]
        )
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#405b71"))
        p.drawRoundedRect(54, 91, 12, 9, 4, 4)
        p.setBrush(gradient(79, 96, "#8fa6bb", "#4e677f"))
        p.drawRoundedRect(48, 78, 24, 17, 5, 5)
        p.setPen(pen("#dce9f1", 1.6))
        for y in (84, 89):
            p.drawLine(48, y, 72, y - 2)

    def draw_fan(self, p, on):
        edge = "#116f70" if on else "#647d94"
        p.setPen(pen(edge, 2.6))
        p.setBrush(QColor("#fbfeff"))
        p.drawEllipse(18, 18, 84, 84)
        p.setPen(pen("#d4e4ec", 1))
        p.drawEllipse(22, 22, 76, 76)
        p.translate(60, 60)
        p.rotate(self.phase * 360)
        blade = QPainterPath(QPointF(-3, -5))
        blade.cubicTo(-13, -15, -25, -34, -5, -35)
        blade.cubicTo(16, -36, 23, -25, 5, -4)
        blade.closeSubpath()
        p.setPen(pen(edge, 1.6))
        p.setBrush(
            gradient(-36, -4, "#9ae8e0", "#20a49d")
            if on
            else gradient(-36, -4, "#e2ebf1", "#adc1d1")
        )
        for _ in range(3):
            p.drawPath(blade)
            p.rotate(120)
        p.setBrush(QColor("#ffffff"))
        p.drawEllipse(-8, -8, 16, 16)
        p.setBrush(QColor(edge))
        p.drawEllipse(-3, -3, 6, 6)

    def draw_ac(self, p, on):
        d = self.device
        ink = (
            {"Cool": "#2469bd", "Dry": "#7156ba", "Fan": "#12847c"}[d.mode]
            if on
            else "#6a8298"
        )
        p.setPen(pen(ink, 2))
        p.setBrush(gradient(26, 70, "#ffffff", "#d8e8f6" if on else "#dfebf3"))
        p.drawRoundedRect(11, 27, 98, 44, 9, 9)
        p.setPen(pen("#c2d6e6", 1.2))
        p.drawLine(18, 54, 102, 54)
        p.setPen(pen(ink, 1.5))
        p.setBrush(QColor(ink if on else "#b5c6d6"))
        p.drawRoundedRect(20, 59, 80, 9 if on else 5, 2, 2)
        if not on:
            return
        p.setPen(pen("#b8edff", 2))
        p.drawLine(24, 65, 96, 65)
        p.setPen(pen(ink))
        f = QFont(p.font())
        f.setBold(True)
        f.setPixelSize(15)
        p.setFont(f)
        p.drawText(
            QRectF(60, 29, 43, 25),
            CENTER,
            "FAN" if d.mode == "Fan" else f"{d.degrees}°",
        )
        p.setBrush(QColor(ink))
        p.drawEllipse(22, 40, 4, 4)
        # Ba đường gió lệch pha. Nhiệt độ Cool càng thấp, nét gió càng dài.
        length = 15 + (30 - d.degrees) * 0.85 if d.mode == "Cool" else 18
        p.setBrush(Qt.BrushStyle.NoBrush)
        for i in (-1, 0, 1):
            x = 60 + 22 * i
            offset = 2 * math.pi * (self.phase + i * 0.14)
            wave = QPainterPath(QPointF(x, 77))
            for k in range(1, 29):
                t = k / 28
                wave.lineTo(
                    x + 3 * math.sin(6 * t - offset) * min(1, t * 4) + i * 4 * t,
                    77 + t * (length + 2 * math.cos(offset)),
                )
            p.setPen(pen(ink, 2.2))
            p.drawPath(wave)


class Device(QObject):
    changed = Signal()

    def __init__(self, ui, kind):
        self.card = getattr(ui, kind + "Card")
        super().__init__(self.card)
        self.kind = kind
        self.brightness, self.level, self.degrees, self.mode = 70, 1, 26, "Cool"
        for field in ("state", "setting", "on", "off"):
            setattr(self, field, getattr(ui, kind + "_" + field))
        # Ảnh tĩnh trong Designer được thay bằng hình động khi chạy.
        switch_name = kind + "_switch"
        old = getattr(ui, switch_name)
        self.switch = install_widget(old, Appliance(self))
        self.switch.setChecked(self.on.isChecked())
        setattr(ui, switch_name, self.switch)
        if kind == "bulb":
            self.slider = ui.bulb_slider
            self.brightness = self.slider.value() or 70
            self.slider.valueChanged.connect(self.change_light)
        elif kind == "fan":
            self.options = [ui.fanSpeed1, ui.fanSpeed2, ui.fanSpeed3]
            for n, b in enumerate(self.options, 1):
                if b.isChecked():
                    self.level = n
                b.clicked.connect(lambda checked, level=n: self.set_speed(level))
        else:
            self.modes = ui.ac_modes
            self.mode = self.modes.currentText()
            self.minus, self.plus = ui.ac_minus, ui.ac_plus
            self.minus.clicked.connect(lambda: self.adjust(-1))
            self.plus.clicked.connect(lambda: self.adjust(1))
            self.modes.currentTextChanged.connect(self.set_mode)
        self.on.clicked.connect(lambda: self.power(True))
        self.off.clicked.connect(lambda: self.power(False))
        self.switch.toggled.connect(self.refresh)
        self.refresh()

    def layout(self):
        return self.card.layout()

    def isEnabled(self):
        return self.card.isEnabled()

    def setEnabled(self, value):
        self.card.setEnabled(value)

    def power(self, on):
        if self.switch.isChecked() == on:
            self.refresh()
        else:
            self.switch.setChecked(on)

    def change_light(self, value):
        # Ghi nhớ mức sáng gần nhất để khôi phục khi bấm Bật.
        if value > 0:
            self.brightness = value
        self.power(value > 0)

    def set_speed(self, number):
        self.level = number
        self.refresh()

    def set_mode(self, mode):
        self.mode = mode
        self.refresh()

    def adjust(self, step):
        self.degrees = max(16, min(30, self.degrees + step))
        self.refresh()

    def refresh(self):
        on = self.switch.isChecked()
        self.on.setChecked(on)
        self.off.setChecked(not on)
        self.state.setText("Đang bật" if on else "Đang tắt")
        color = "#00796e" if on else "#718496"
        self.state.setStyleSheet(
            f"QLabel#{self.kind}_state {{font-weight:700; color:{color}}}"
        )
        if self.kind == "bulb":
            self.slider.blockSignals(True)
            self.slider.setValue(self.brightness if on else 0)
            self.slider.blockSignals(False)
            self.setting.setText(f"{self.slider.value()} %")
        elif self.kind == "fan":
            self.setting.setText(SPEEDS[self.level - 1])
            for n, opt in enumerate(self.options, 1):
                opt.setEnabled(on)
                opt.setChecked(n == self.level)
        else:
            active = on and self.mode != "Fan"
            self.modes.setEnabled(on)
            self.minus.setEnabled(active and self.degrees > 16)
            self.plus.setEnabled(active and self.degrees < 30)
            self.setting.setText(f"{self.degrees} °C" if self.mode != "Fan" else "— °C")
        self.switch.sync()
        self.changed.emit()
