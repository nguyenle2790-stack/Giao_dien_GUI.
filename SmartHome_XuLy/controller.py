"""Liên kết thiết bị mô phỏng, lịch sử, ngày phát và tác vụ AI."""

from pathlib import Path
from threading import Event
import pandas as pd
import numpy as np
from PyQt5.QtCore import (
    QStandardPaths,
    QObject,
    pyqtSignal as Signal,
    QRunnable,
    Qt,
    QTimer,
)
from PyQt5.QtWidgets import QMessageBox
from storage import Store
from ai import evaluate
from data import INDOOR, WEATHER, read_csv, weather_data, predict, LIMIT
from panels import Journal, Scores
from dieu_khien import NAMES


class Result(QObject):
    ready = Signal(int, object, str)


class Training(QRunnable):
    def __init__(self, version, frame, flag):
        super().__init__()
        self.version, self.frame, self.flag = version, frame, flag
        self.signals = Result()

    def run(self):
        try:
            result = evaluate(self.frame, self.flag)
            error = ""
        except Exception as exc:
            result, error = None, str(exc)
        if not self.flag.is_set():
            self.signals.ready.emit(self.version, result, error)


class Controller:
    def open_data(self, db_path):
        if db_path is None:
            db_path = (
                Path(
                    QStandardPaths.writableLocation(
                        QStandardPaths.StandardLocation.AppLocalDataLocation
                    )
                )
                / "smarthome_v4.sqlite3"
            )
        self.store = Store(db_path)
        self.closing = False
        self.serial = 0
        self.flag = Event()
        self.score = None
        self.confirm = {}
        self.jobs = {}
        self.api_error = ""
        self.loaded_at = ""
        self.filter_day = ""
        self.last_alarm = None
        self.restoring = True
        self.saved_room = self.store.restore("room")
        if self.saved_room:
            self.full_room, name, _ = self.saved_room
            self.room_path = INDOOR if name == "Mẫu trong nhà" else Path(name)
        else:
            self.full_room = read_csv(INDOOR)
            self.room_path = INDOOR
            self.store.save("room", "Mẫu trong nhà", self.full_room)
        self.room = self.full_room
        self.is_sample = self.room_path == INDOOR
        self.pos = max(0, len(self.room) - (60 if self.is_sample else 1))
        weather = self.store.restore("weather")
        if weather:
            self.weather, name, self.loaded_at = weather
            self.end = len(self.weather) - 1
            self.weather_path = (
                None
                if name == "Open-Meteo"
                else WEATHER
                if name == "Mẫu thời tiết"
                else Path(name)
            )
            self.pred = predict(self.weather)
            if self.weather_path is None:
                self.api_error = "Bản đã lưu lúc " + self.loaded_at
        else:
            self.weather, self.end, self.pred = weather_data(WEATHER)
            self.weather_path = WEATHER
            self.store.save("weather", "Mẫu thời tiết", self.weather, self.pred)
        self.paths.update(room=self.room_path, weather=self.weather_path)

    def finish_setup(self):
        self.journal = Journal(self)
        self.scores = Scores(self)
        self.choose_days()
        if self.saved_room:
            session = self.store.get("session", {})
            if session.get("source") == self.store.get("room"):
                idx = self.dates.findData(session.get("date", ""))
                if idx > 0:
                    self.dates.setCurrentIndex(idx)
                self.go(min(session.get("pos", self.pos), len(self.room) - 1))
        self.light_timer = QTimer(self)
        self.light_timer.setSingleShot(True)
        self.light_timer.timeout.connect(lambda: self.commit_device(0))
        saved = self.store.get("devices", [])
        if saved:
            light, fan, ac = self.devices
            light.brightness = saved[0][1]
            fan.level = saved[1][1]
            ac.degrees = saved[2][1]
            ac.modes.setCurrentText(saved[2][2])
            for d, state in zip(self.devices, saved):
                d.power(state[0])
        self.previous = self.states()
        for i, device in enumerate(self.devices):
            device.changed.connect(lambda idx=i: self.changed_device(idx))
        self.devices[0].slider.sliderReleased.connect(lambda: self.commit_device(0))
        self.restoring = False
        self.redraw(True)
        self.train()
        if self.weather_path is None:
            self.api_timer.start()

    def states(self):
        l, f, a = self.devices
        return [
            [l.switch.isChecked(), l.brightness],
            [f.switch.isChecked(), f.level],
            [a.switch.isChecked(), a.degrees, a.mode],
        ]

    def changed_device(self, i):
        if i == 0 and self.devices[0].slider.isSliderDown():
            self.light_timer.start(350)
        else:
            self.commit_device(i)

    def commit_device(self, i):
        if self.restoring or self.closing:
            return
        states = self.states()
        if self.previous[i] == states[i]:
            return
        self.previous[i] = states[i]
        d = self.devices[i]
        detail = [
            f"{d.brightness}%",
            f"Cấp {d.level}",
            d.mode + ("" if d.mode == "Fan" else f" {d.degrees} °C"),
        ][i]
        msg = "Bật · " + detail if d.switch.isChecked() else "Tắt"
        self.store.log(self.room.index[self.pos], NAMES[d.kind], msg, states)

    def show_journal(self):
        self.stop()
        self.journal.refresh()
        self.journal.open()

    def choose_days(self):
        self.dates.blockSignals(True)
        self.dates.clear()
        self.dates.addItem("Mọi ngày", "")
        for t in self.full_room.index.normalize().unique():
            self.dates.addItem(t.strftime("%d/%m/%Y"), t.strftime("%Y-%m-%d"))
        self.dates.blockSignals(False)
        self.filter_day = ""

    def filter_date(self):
        self.stop()
        self.filter_day = self.dates.currentData() or ""
        frame = self.full_room
        if self.filter_day:
            start = pd.Timestamp(self.filter_day)
            frame = frame.iloc[
                frame.index.searchsorted(start) : frame.index.searchsorted(
                    start + pd.Timedelta(days=1)
                )
            ]
        self.room = frame
        self.pos = len(frame) - 1
        self.seek.blockSignals(True)
        self.seek.setRange(0, self.pos)
        self.seek.setValue(self.pos)
        self.seek.blockSignals(False)
        self.range_box.setCurrentIndex(3)
        self.redraw(True)

    def next_alert(self):
        hit = (self.room.gas >= LIMIT).to_numpy()
        starts = np.flatnonzero(hit & ~np.r_[False, hit[:-1]])
        if not len(starts):
            QMessageBox.information(
                self, "Khí gas", "Không có mẫu vượt ngưỡng trong khoảng đã chọn."
            )
            return
        after = starts[starts > self.pos]
        self.range_box.setCurrentIndex(1)
        self.go(int(after[0] if len(after) else starts[0]))

    def train(self):
        self.flag.set()
        self.serial += 1
        self.flag = Event()
        self.score = None
        self.scores.render(
            message="Bạn vẫn có thể điều khiển thiết bị và phát lại dữ liệu.", busy=True
        )
        job = Training(self.serial, self.weather, self.flag)
        job.signals.ready.connect(self.score_ready, Qt.ConnectionType.QueuedConnection)
        self.pool.start(job)

    def cancel_train(self):
        self.serial += 1
        self.flag.set()
        self.scores.render(message="Đã hủy. Nhấn Đánh giá lại để chạy tiếp.")

    def score_ready(self, serial, result, error):
        if serial == self.serial and not self.closing:
            self.score = result
            self.scores.render(result, error)

    def cancel_load(self, kind):
        if kind in self.jobs:
            self.jobs.pop(kind).set()
        self.versions[kind] += 1
        if kind == "weather":
            self.loading = False
            if self.weather_path is None:
                self.api_timer.start()
        else:
            self.open_room.setText(" Mở CSV")
        self.sources()

    def use_cache(self):
        cached = self.store.restore("cache")
        if not cached:
            return
        self.cancel_load("weather")
        self.weather, _, self.loaded_at = cached
        self.end = len(self.weather) - 1
        self.weather_path = None
        self.paths["weather"] = None
        self.pred = predict(self.weather)
        self.api_error = "Đã lưu lúc " + self.loaded_at
        with self.store.db:
            self.store.put("weather", self.store.get("cache"))
        self.api_timer.start()
        self.redraw(True)
        self.train()

    def closeEvent(self, event):
        if not self.closing:
            self.commit_device(0)
            self.closing = True
            for timer in (
                self.api_timer,
                self.play_timer,
                self.light_timer,
                self.refresh_timer,
            ):
                timer.stop()
            self.flag.set()
            for flag in self.jobs.values():
                flag.set()
            self.pool.clear()
            with self.store.db:
                self.store.put(
                    "session",
                    dict(
                        source=self.store.get("room"),
                        date=self.filter_day,
                        pos=self.pos,
                    ),
                )
                self.store.put("devices", self.states())
            self.store.db.close()
        if self.pool.activeThreadCount():
            event.ignore()
            self.hide()
            QTimer.singleShot(50, self.close)
        else:
            event.accept()
