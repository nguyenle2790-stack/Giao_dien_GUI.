"""Bảng điều khiển nhà thông minh HCM-UTE. Chạy python main.py."""

import os
import sys

# Dùng chung PyQt5 cho giao diện và PyQtGraph.
os.environ["PYQTGRAPH_QT_LIB"] = "PyQt5"
import resources_rc  # Biểu tượng thanh công cụ khi chạy ứng dụng
# Nạp lớp giao diện do bạn tạo bằng pyuic5.
from GUI import Ui_MainWindow
from widgets import install_widget
from threading import Event
from controller import Controller
from panels import preview, daily_panel
from storage import clock
from pathlib import Path

import numpy as np
import pandas as pd
import pyqtgraph as pg
from PyQt5.QtCore import (
    QObject,
    QRunnable,
    Qt,
    QThreadPool,
    QTimer,
    pyqtSignal as Signal,
    pyqtSlot as Slot,
)
from PyQt5.QtGui import QFontDatabase, QIcon
from PyQt5.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFileDialog,
    QMainWindow,
    QMessageBox,
)

from dieu_khien import Device
from charts import Sensor, Trend, fmt
from data import INDOOR, LIMIT, ROOT, WEATHER, describe, read_csv, weather_data
from widgets import (
    BLUE,
    WHITE,
    Logo,
    svg,
)


class Signals(QObject):
    finished = Signal(str, int, object, str)


class Load(QRunnable):
    def __init__(self, kind, token, path):
        super().__init__()
        self.kind, self.token, self.path = kind, token, path
        self.signals = Signals()
        self.cancel = Event()

    def run(self):
        if self.cancel.is_set():
            return
        try:
            data = (
                read_csv(self.path) if self.kind == "room" else weather_data(self.path)
            )
            error = ""
        except Exception as e:  # noqa: BLE001 - Chuyển mọi lỗi tải dữ liệu về luồng giao diện.
            data, error = None, str(e)
        if self.cancel.is_set():
            return
        self.signals.finished.emit(self.kind, self.token, data, error)


def t_gap(index, i):
    return index[i] - index[i - 1] > pd.Timedelta(minutes=10)


class Dashboard(Controller, QMainWindow, Ui_MainWindow):
    def __init__(self, db_path=None):
        super().__init__()
        # Giao diện chính do pyuic5 tạo từ giao diện.ui.
        self.setupUi(self)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(4)
        self.versions = {"room": 0, "weather": 0}
        self.paths = {"room": INDOOR, "weather": WEATHER}
        self.open_data(db_path)
        self.last_view = None
        self.loading = False
        self.play_timer = QTimer(self)
        self.play_timer.timeout.connect(self.advance)
        self.api_timer = QTimer(self)
        self.api_timer.setInterval(15 * 60 * 1000)
        self.api_timer.timeout.connect(self.refresh_api)
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.timeout.connect(self.redraw)
        self.link_controls()
        self.finish_setup()

    def link_controls(self):
        """Nối các đối tượng trong Qt Designer với nghiệp vụ của ứng dụng."""
        # Bản thiết kế tự chứa ảnh. Khi chạy, các nút dùng biểu tượng từ QRC.
        for name in ("restart","play","step","jump","open_room","open_weather","api","journal_btn","history"):
            button=getattr(self,name)
            button.setIcon(QIcon(":/smart/"+name+".png"))
            if name in ("restart","step","jump"):
                button.setText("")
            if name=="play":
                button.setText(" Phát lại")
        self.logo = install_widget(self.logo, Logo())
        self.setWindowIcon(self.logo.icon())
        self.journal_btn.clicked.connect(self.show_journal)
        self.open_room.clicked.connect(lambda: self.select("room"))
        self.history.clicked.connect(self.show_history)
        self.restart.clicked.connect(lambda: self.go(0))
        self.play.clicked.connect(self.toggle_play)
        self.step.clicked.connect(lambda: self.go(self.pos + 1))
        self.speed.currentIndexChanged.connect(self.set_speed)
        self.set_speed()
        self.seek.setRange(0, len(self.room) - 1)
        self.seek.setValue(self.pos)
        self.seek.sliderPressed.connect(self.stop)
        self.seek.valueChanged.connect(self.move_to)
        self.open_weather.clicked.connect(lambda: self.select("weather"))
        self.api.clicked.connect(
            lambda: (
                self.cancel_load("weather")
                if self.loading
                else self.start_load("weather", None)
            )
        )
        self.demo.clicked.connect(self.defaults)
        self.dates.currentIndexChanged.connect(self.filter_date)
        self.jump.clicked.connect(self.next_alert)
        self.range_box.currentIndexChanged.connect(self.range_changed)
        self.hour.clicked.connect(lambda: self.set_daily(False))
        self.day.clicked.connect(lambda: self.set_daily(True))
        self.week.clicked.connect(lambda: daily_panel(self))
        self.params = [self.metric_temp, self.metric_humid, self.metric_wind]
        self.field_index = 0
        for i, b in enumerate(self.params):
            b.clicked.connect(lambda checked, index=i: self.set_metric(index))
        self.compare.clicked.connect(lambda: self.scores.show())
        self.devices = [Device(self, k) for k in ("bulb", "fan", "ac")]
        for device in self.devices:
            device.changed.connect(self.suggest)
        self.sensors = [Sensor(self, k) for k in ("temperature", "humidity", "gas")]
        for sensor in self.sensors:
            sensor.trend.zoom.connect(self.zoom_all)
        self.graph = install_widget(self.graph, Trend(BLUE, outdoor=True))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "devices"):
            return
        width = event.size().width()
        compact = width < 1100
        self.brand.setVisible(width >= 970)
        self.room_caption.setVisible(width >= 1160)
        self.out_label.setVisible(width >= 1120)
        self.time_label.setVisible(width >= 1240)
        short = event.size().height() < 740
        self.content.setContentsMargins(
            16 if short else 20,
            7 if short else 13,
            16 if short else 20,
            8 if short else 15,
        )
        self.content.setSpacing(6 if short else 10)
        self.grid.setVerticalSpacing(6 if short else 9)
        self.topbar.setFixedHeight(76 if short else 86)
        for device in self.devices:
            side = 9 if width < 1240 else 13
            pad = 9 if short else 14
            device.layout().setContentsMargins(side, pad, side, pad)
            device.layout().setSpacing(4 if short else 7)
        for card_widget in (self.weather_card, self.ai_card):
            card_widget.setMinimumHeight(178 if short else 197)
        self.weather_card.layout().setContentsMargins(
            16, 8 if short else 12, 15, 6 if short else 10
        )
        self.ai_card.layout().setContentsMargins(
            18, 10 if short else 14, 18, 9 if short else 14
        )
        self.tools.setSpacing(5 if compact else 9)
        self.bottom.setDirection(
            QBoxLayout.Direction.TopToBottom
            if compact
            else QBoxLayout.Direction.LeftToRight
        )
        self.refresh_timer.start(100)

    def set_speed(self):
        self.play_timer.setInterval(1000 // [1, 2, 5, 10][self.speed.currentIndex()])

    def stop(self):
        self.play_timer.stop()
        self.play.setText(" Phát lại")
        self.play.setIcon(QIcon(svg("play", WHITE, 16)))

    def toggle_play(self):
        if self.play_timer.isActive():
            self.stop()
            return
        if self.pos >= len(self.room) - 1:
            self.go(0)
        self.history.setChecked(False)
        if self.range_box.currentIndex() == 3:
            self.range_box.setCurrentIndex(1)
        self.play_timer.start()
        self.play.setText(" Tạm dừng")
        self.play.setIcon(QIcon(svg("pause", WHITE, 16)))

    def advance(self):
        if self.pos < len(self.room) - 1:
            self.seek.setValue(self.pos + 1)
        if self.pos >= len(self.room) - 1:
            self.stop()

    def move_to(self, pos):
        self.pos = pos
        self.redraw()

    def go(self, pos):
        self.stop()
        self.seek.setValue(min(pos, len(self.room) - 1))

    def zoom_all(self, center, factor):
        self.stop()
        plot = self.sensors[0].trend
        if not factor:
            self.redraw()
            return
        x = plot.samples[0]
        a, b = plot.viewRange()[0]
        if (b - a) * factor >= x[-1]:
            self.redraw()
            return
        size = max((b - a) * factor, min(x[-1], max(1, np.median(np.diff(x)) * 3)))
        lo = max(0, min(x[-1] - size, center - size * (center - a) / (b - a)))
        for sensor in self.sensors:
            sensor.trend.zoom_range(lo, lo + size)

    def show_history(self, checked):
        self.stop()
        self.range_box.setCurrentIndex(3 if checked else 1)

    def range_changed(self, index):
        self.history.setChecked(index == 3)
        if index == 3:
            self.go(len(self.room) - 1)
        self.redraw()

    def set_daily(self, daily):
        self.day.setChecked(daily)
        self.hour.setChecked(not daily)
        self.redraw(True)

    def set_metric(self, index):
        self.field_index = index
        for i, b in enumerate(self.params):
            b.setChecked(i == index)
        self.redraw(True)

    def select(self, kind):
        self.stop()
        self.sources()
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn CSV " + ("cảm biến" if kind == "room" else "thời tiết"),
            str(ROOT / "samples"),
            "Dữ liệu CSV (*.csv)",
        )
        if path:
            self.start_load(kind, Path(path), True)

    def refresh_api(self):
        if not self.loading and self.weather_path is None:
            self.start_load("weather", None)

    def start_load(self, kind, path, confirm=False):
        if kind in self.jobs:
            self.cancel_load(kind)
        self.confirm[kind] = confirm
        self.versions[kind] += 1
        self.paths[kind] = path
        if kind == "weather":
            self.loading = True
            self.api_timer.stop()
        else:
            self.stop()
            self.open_room.setText(" Đang đọc…")
        self.sources()
        job = Load(kind, self.versions[kind], path)
        self.jobs[kind] = job.cancel
        job.signals.finished.connect(self.loaded, Qt.ConnectionType.QueuedConnection)
        self.pool.start(job)

    @Slot(str, int, object, str)
    def loaded(self, kind, token, data, error):
        if self.closing or self.versions[kind] != token:
            return
        path = self.paths[kind]
        self.jobs.pop(kind, None)
        if not error and self.confirm.get(kind):
            if not preview(self, path, data if kind == "room" else data[0]):
                self.cancel_load(kind)
                return
            if self.versions[kind] != token or self.closing:
                return
        if kind == "weather":
            self.loading = False
            self.api_error = error if path is None else ""
            if not error:
                self.weather, self.end, self.pred = data
                self.weather_path = path
                self.loaded_at = clock()
                name = (
                    "Open-Meteo"
                    if path is None
                    else "Mẫu thời tiết"
                    if path == WEATHER
                    else str(path)
                )
                self.store.save("weather", name, self.weather, self.pred)
                self.train()

            if self.weather_path is None:
                self.api_timer.start()
        else:
            self.open_room.setText(" Mở CSV")
            if not error:
                self.set_room(data, path)
        self.redraw(True)
        if error and (path is not None or self.weather_path is not None):
            message = (
                "Không tải được thời tiết. Đang giữ nguồn trước đó."
                if path is None
                else "Không thể mở tệp. Dữ liệu cũ vẫn được giữ."
            )
            QMessageBox.warning(self, "Nguồn dữ liệu", message + "\n\n" + error[:280])

    def set_room(self, frame, path):
        self.stop()
        self.room = self.full_room = frame
        self.room_path = path
        self.choose_days()
        self.store.save("room", "Mẫu trong nhà" if path == INDOOR else str(path), frame)
        self.is_sample = path == INDOOR
        self.pos = len(frame) - 60 if path == INDOOR else len(frame) - 1
        self.seek.blockSignals(True)
        self.seek.setRange(0, len(frame) - 1)
        self.seek.setValue(self.pos)
        self.seek.blockSignals(False)
        self.open_room.setToolTip(path.name)
        self.range_box.setCurrentIndex(1)
        self.last_view = None

    def defaults(self):
        self.cancel_load("room")
        self.open_room.setText(" Mở CSV")
        self.set_room(read_csv(INDOOR), INDOOR)
        self.start_load("weather", WEATHER)
        self.set_daily(False)
        self.set_metric(0)

    def sources(self):
        self.open_weather.setChecked(self.weather_path is not None)
        self.open_weather.setToolTip(str(self.weather_path or "Mở tệp CSV thời tiết"))
        self.api.setChecked(self.weather_path is None)
        self.api.setEnabled(True)
        self.api.setText(" Hủy" if self.loading else " API")
        self.api.setToolTip(
            self.api_error or "TP.HCM • Cập nhật 15 phút một lần với Open-Meteo"
        )

    def redraw(self, force=False):
        t = self.room.index[self.pos]
        self.stamp.setText(
            ("Mẫu" if self.is_sample else "CSV") + t.strftime("   •   %d/%m/%Y   %H:%M")
        )
        self.time_label.setText(t.strftime("%d/%m   •   %H:%M"))
        self.seek.setToolTip(
            f"Mẫu {self.pos + 1}/{len(self.room)} • " + t.strftime("%d/%m/%Y %H:%M:%S")
        )
        self.step.setEnabled(self.pos + 1 < len(self.room))
        self.restart.setEnabled(self.pos > 0)
        self.play.setEnabled(len(self.room) > 1)
        hours = [1, 6, 24, None][self.range_box.currentIndex()]
        start = (
            self.room.index.searchsorted(t - pd.Timedelta(hours=hours)) if hours else 0
        )
        frame = self.room.iloc[start : self.pos + 1]
        for s in self.sensors:
            s.update_data(frame)
        self.danger = self.room.gas.iloc[self.pos] >= LIMIT
        if (
            self.pos
            and t_gap(self.room.index, self.pos)
            and self.room.gas.iloc[self.pos - 1] >= LIMIT
        ):
            self.danger = True
        if not self.restoring and self.danger and not self.last_alarm:
            self.store.log(
                t,
                "Khí gas",
                f"{self.room.gas.iloc[self.pos]:.0f} ppm · Khóa điều khiển",
            )
        self.last_alarm = self.danger
        self.alert.setText("Đã khóa" if self.danger else "")
        for device in self.devices:
            device.setEnabled(not self.danger)
        self.sources()
        idx = self.end
        if self.weather_path is not None and self.weather.index[0] <= t:
            idx = min(idx, self.weather.index.searchsorted(t, side="right") - 1)
        if self.weather_path is not None and t < self.weather.index[0]:
            self.last_view = None
            self.trusted = False
            self.prediction = np.array([np.nan, np.nan])
            self.graph.draw([], [], "")
            self.out_source.setText("CSV")
            self.conditions.setText("Chưa có dữ liệu ở mốc này")
            self.legend.setText("")
            self.future.setText("Chưa đủ dữ liệu")
            self.target.setText("Ngoài trời")
            self.change.setText("Tệp thời tiết bắt đầu sau thời điểm đang phát.")
            self.method.setText("Chưa dùng AI để gợi ý")
            self.suggest()
            return
        view = (idx, self.field_index, self.day.isChecked(), self.width())
        if force or self.last_view != view:
            self.last_view = view
            self.display_weather(idx)
        self.suggest()

    def display_weather(self, i):
        df = self.weather
        now = df.iloc[i]
        t = df.index[i]
        self.prediction = self.pred[i]
        # Kiểm tra trên những mốc đã biết tại thời điểm phát, không dùng kết quả tương lai.
        k = max(0, i - 48)
        actual = df.iloc[k : i + 1][["temperature", "humidity"]].to_numpy()
        predicted = self.pred[k:i]
        good = np.isfinite(predicted).all(axis=1)
        self.trusted = False
        if good.sum() >= 12:
            ai_error = np.abs(actual[1:] - predicted)[good].mean(axis=0)
            hold_error = np.abs(actual[1:] - actual[:-1])[good].mean(axis=0)
            self.trusted = bool(np.all(ai_error < hold_error)) and not self.api_error
        self.method.setText(
            "Hồi quy tuyến tính" if self.trusted else "Chưa dùng AI để gợi ý"
        )
        api = self.weather_path is None
        source = "Open-Meteo" if api else "CSV"
        self.out_source.setText(
            source
            + t.strftime("  •  %d/%m %H:%M")
            + (" (cũ)" if api and self.api_error else "")
        )
        self.out_source.setToolTip(
            str(self.weather_path or "https://open-meteo.com/")
            + (" · " + self.loaded_at if self.loaded_at else "")
        )
        self.conditions.setText(
            f"{fmt(now.temperature)} °C   ·   {fmt(now.humidity)}%   ·   {fmt(now.wind_speed)} km/h   ·   {describe(now.weather_code)}"
        )
        name = ["temperature", "humidity", "wind_speed"][self.field_index]
        unit = ["°C", "%", "km/h"][self.field_index]
        if self.day.isChecked():
            d = (
                df.iloc[: i + 1]
                .resample("D")
                .agg({"temperature": "mean", "humidity": "mean", "wind_speed": "max"})
                .dropna()
                .tail(7)
            )
            daily = (
                df.iloc[: i + 1]
                .resample("D")
                .temperature.agg(["min", "max"])
                .dropna()
                .tail(7)
            )
            self.conditions.setText(
                f"{fmt(daily.iloc[-1]['min'])}–{fmt(daily.iloc[-1]['max'])} °C   ·   {fmt(d.humidity.iloc[-1])}%   ·   {fmt(d.wind_speed.iloc[-1])} km/h"
            )
            self.graph.draw(d.index, d[name], unit, days=True)
            self.legend.setText(
                ("Cao nhất" if self.field_index == 2 else "Trung bình")
                + " ("
                + unit
                + ")"
            )
        else:
            j = max(0, i - 11)
            part = df.iloc[j : i + 1]
            pred = (
                self.pred[j : i + 1, self.field_index] if self.field_index < 2 else None
            )
            self.graph.draw(part.index, part[name], unit, pred)
            self.legend.setText(
                "┄ AI +1 giờ" if pred is not None and np.isfinite(pred).any() else unit
            )
        self.target.setText(
            (t + pd.Timedelta(hours=1)).strftime("Ngoài trời  •  %H:%M")
        )
        if np.isfinite(self.prediction).all():
            temp, hum = self.prediction
            self.future.setText(f"{fmt(temp)} °C    {fmt(hum)}%")
            delta = temp - now.temperature
            self.change.setText(
                "Nhiệt độ ngoài trời dự kiến ổn định."
                if abs(delta) < 0.05
                else f"Nhiệt độ dự kiến {'tăng' if delta > 0 else 'giảm'} {fmt(abs(delta))} °C sau 1 giờ."
            )
        else:
            self.future.setText("Chưa đủ dữ liệu")
            self.change.setText("Cần tối thiểu 96 giờ thời tiết liên tục để dự báo.")

    def hot_for_ten_minutes(self):
        now = self.room.index[self.pos]
        k = (
            self.room.index.searchsorted(now - pd.Timedelta(minutes=10), side="right")
            - 1
        )
        if k < 0:
            return False
        span = self.room.iloc[k : self.pos + 1]
        return bool(
            (span.temperature >= 30).all()
            and (span.index[1:] - span.index[:-1] <= pd.Timedelta(minutes=5)).all()
        )

    def suggest(self):
        if not hasattr(self, "prediction"):
            return
        temp = self.room.temperature.iloc[self.pos]
        fan, ac = self.devices[1:]
        future = self.prediction[0] if self.trusted else np.nan
        if self.danger:
            msg = "Cảnh báo khí gas giả lập. Tạm khóa điều khiển và dừng gợi ý."
        elif self.pos and t_gap(self.room.index, self.pos):
            msg = "Dữ liệu cảm biến bị gián đoạn. Tạm dừng gợi ý."
        elif ac.switch.isChecked() and ac.mode == "Cool":
            msg = f"Máy lạnh đang ở {ac.degrees} °C. Theo dõi nhiệt độ phòng trước khi chỉnh tiếp."
        elif temp >= 30 and self.hot_for_ten_minutes():
            msg = "Phòng từ 30 °C trong 10 phút. Có thể chọn Cool ở 26 °C."
        elif temp >= 29 and np.isfinite(future) and future >= 31:
            msg = "Phòng nóng, ngoài trời dự báo từ 31 °C. Gợi ý quạt cấp 2."
        elif temp >= 28:
            msg = (
                "Gợi ý giữ quạt ở cấp 2."
                if fan.switch.isChecked() and fan.level == 2
                else "Gợi ý dùng quạt cấp 2 để làm mát phòng."
            )
        elif temp < 26 and fan.switch.isChecked():
            msg = "Phòng đã mát. Có thể giảm tốc độ hoặc tắt quạt."
        else:
            msg = "Chưa cần điều chỉnh thiết bị."
        self.tip.setText(msg)
        self.tip.setStyleSheet(
            "font-size:13px;font-weight:700;color:"
            + ("#ffb9ac" if self.danger else WHITE)
        )


def app_init():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setOrganizationName("SmartHomeDemo")
    app.setApplicationName("HCMUTE")
    app.setStyle("Fusion")
    for font in (ROOT / "assets").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(font))
    app.setStyleSheet(
        (ROOT / "assets/theme.qss")
        .read_text(encoding="utf-8")
        .replace("assets/chevron.svg", ":/smart/chevron.svg")
    )
    pg.setConfigOptions(antialias=True)
    return app


def run():
    app = app_init()
    dashboard = Dashboard()
    size = app.primaryScreen().availableGeometry()
    if size.width() < 1450 or size.height() < 850:
        dashboard.showMaximized()
    else:
        dashboard.resize(1400, 805)
        dashboard.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
