"""Thành phần giao diện dùng chung."""

from PyQt5.QtCore import QRectF, QSettings, QSize, Qt
from PyQt5.QtGui import QColor, QIcon, QPainter, QPainterPath, QPixmap
from PyQt5.QtSvg import QSvgRenderer
from PyQt5.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from data import ROOT

INK = "#16334f"
MUTED = "#60768d"
TEAL = "#00877e"
BLUE = "#2477df"
RED = "#cc3346"
VIOLET = "#8655db"
WHITE = "#ffffff"
HAND = Qt.CursorShape.PointingHandCursor
H = Qt.Orientation.Horizontal
PATHS = {
    "bulb": "M9 18h6 M10 22h4 M9 15c0-2-4-3-4-7a7 7 0 1 1 14 0c0 4-4 5-4 7z M12 15v-5l2-2 M12 10 10 8",
    "fan": "M10 10Q5 1 13 2c6 0 5 5 1 9 M14 10q11-1 7 6c-3 5-7 3-9-2 M11 14Q5 23 2 16c-2-5 2-8 8-5 M14 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
    "ac": "M12 2v20 M3 7l18 10 M3 17 21 7 M9 4l3 3 3-3 M9 20l3-3 3 3 M3 11l4-1-1-4 M18 18l-1-4 4-1 M3 13l4 1-1 4 M18 6l-1 4 4 1",
    "temp": "M9 14V5a3 3 0 1 1 6 0v9a5 5 0 1 1-6 0z M12 9v9 M11 18a1 1 0 1 0 2 0 1 1 0 1 0-2 0 M18 6h3 M18 10h2",
    "humid": "M12 2C9 7 5 10 5 14a7 7 0 0 0 14 0c0-4-4-7-7-12z M9 14q0 3 3 3",
    "gas": "M13 2q2 6-3 10-2-2-2-5-6 7-2 12c4 5 14 3 14-5 0-5-4-9-7-12z M12 21q-5-2 1-8 5 6-1 8",
    "folder": "M2 7V5q0-1 2-1h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2z M2 10h20",
    "play": "M6 4v16l13-8z",
    "pause": "M7 4v16M17 4v16",
    "step": "M4 5v14l11-7z M19 5v14",
    "reset": "M3 5v6h6 M3 11a9 9 0 1 1 2 7",
    "cloud": "M6 19a5 5 0 1 1 0-10 7 7 0 0 1 13 3 3.5 3.5 0 0 1 0 7z",
    "spark": "M10 3q0 8 8 9-8 1-8 9-1-8-8-9 7-1 8-9z M19 2v6 M16 5h6 M19 16v5 M16.5 18.5h5",
    "home": "M3 11l9-8 9 8 M5 10v10h5v-6h4v6h5V10",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 6v6l4 2",
    "alert": "M12 3 2 21h20z M12 9v5 M12 17v.1",
    "history": "M3 5v6h6 M3 11a9 9 0 1 1 2 7 M12 7v5l3 2",
    "arrow": "M4 16l6-6 4 4 6-8 M14 6h6v6",
    "lamp": "M12 1v3 M12 20v3 M1 12h3 M20 12h3 M4 4l2 2 M18 18l2 2 M4 20l2-2 M18 6l2-2 M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0",
}


def svg(key, color=TEAL, size=20):
    mark = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[key]}" fill="none" stroke="{color}" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"/></svg>'
    img = QPixmap(size * 2, size * 2)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    QSvgRenderer(mark.encode()).render(p)
    p.end()
    img.setDevicePixelRatio(2)
    return img


def box(parent=None, vertical=False, margins=(0, 0, 0, 0), gap=8):
    l = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    l.setContentsMargins(*margins)
    l.setSpacing(gap)
    return l


def card(name="card"):
    w = QFrame()
    w.setObjectName(name)
    return w


def label(text="", size=13, color=INK, bold=False):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setStyleSheet(
        f"color:{color}; font-size:{size}px; font-weight:{700 if bold else 400};background:transparent;"
    )
    return w


def glyph(key, color=TEAL, size=20, bg=None, diam=38):
    w = QLabel()
    w.setPixmap(svg(key, color, size))
    w.setAlignment(Qt.AlignmentFlag.AlignCenter)
    if bg:
        w.setFixedSize(diam, diam)
        w.setStyleSheet(f"background:{bg};border-radius:{diam // 2}px")
    return w


def button(text="", ico=None, tip=None, kind="", color=TEAL):
    w = QPushButton(text)
    w.setCursor(HAND)
    w.setObjectName(kind)
    w.setFixedHeight(32)
    if ico:
        w.setIcon(QIcon(svg(ico, color, 16)))
        w.setIconSize(QSize(16, 16))
    if tip:
        w.setToolTip(tip)
        w.setAccessibleName(tip)
    if not text:
        w.setFixedWidth(33)
    return w


class Logo(QPushButton):
    def __init__(self):
        super().__init__()
        self.setObjectName("logo")
        self.setFixedSize(64, 64)
        self.setIconSize(QSize(64, 64))
        self.setCursor(HAND)
        self.setToolTip("Chọn logo trường • Nhấp phải để khôi phục ảnh gốc")
        self.clicked.connect(self.choose)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda _: self.load(""))
        if not self.load(QSettings().value("logo", "")):
            self.load("")

    def load(self, path):
        src = QPixmap(str(path or ROOT / "assets/hcmute.webp"))
        if src.isNull():
            return False
        if path:
            n = min(src.width(), src.height())
            crop = QRectF((src.width() - n) / 2, (src.height() - n) / 2, n, n)
        else:
            # Khung hiển thị riêng cho huy hiệu trên ảnh WebP gốc.
            crop = QRectF(44, 23, 193, 193)
        dest = QPixmap(192, 192)
        dest.fill(Qt.GlobalColor.transparent)
        p = QPainter(dest)
        p.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        disk = QPainterPath()
        disk.addEllipse(QRectF(0, 0, 192, 192))
        p.fillPath(disk, QColor("white"))
        p.setClipPath(disk)
        p.drawPixmap(QRectF(0, 0, 192, 192), src, crop)
        p.end()
        self.setIcon(QIcon(dest))
        QSettings().setValue("logo", path)
        return True

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Chọn logo", "", "Ảnh (*.png *.jpg *.jpeg *.webp)"
        )
        if path and not self.load(path):
            QMessageBox.warning(self, "Logo", "Không đọc được ảnh đã chọn.")


def install_widget(preview, widget):
    """Giữ nguyên vị trí trong layout khi đổi ảnh minh họa sang widget động."""
    container = preview.parentWidget().layout()
    widget.setObjectName(preview.objectName())
    item = container.replaceWidget(preview, widget)
    if item is None:
        raise RuntimeError(
            "Kiểm tra lại layout của " + preview.objectName() + " trong giao diện.ui"
        )
    preview.hide()
    preview.setParent(None)
    preview.deleteLater()
    return widget
