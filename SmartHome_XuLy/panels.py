"""Các cửa sổ xem lịch sử, so sánh mô hình và xem trước CSV."""

import csv
from pathlib import Path
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QDialog,
    QComboBox,
    QFileDialog,
    QMessageBox,
)
from widgets import box, button, label, INK, MUTED, TEAL


def table():
    t = QTableWidget()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.verticalHeader().hide()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.setStyleSheet("""QTableWidget {background:white;alternate-background-color:#f1f6fa;
    border:1px solid #d8e6ef; selection-background-color:#daefec;selection-color:#15565e}
    QHeaderView::section {border:none;background:#143756;color:white;font-weight:bold;padding:9px}""")
    return t


def fill(t, headers, rows):
    t.clear()
    t.setColumnCount(len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            w = QTableWidgetItem(str(val))
            w.setToolTip(str(val))
            w.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            t.setItem(r, c, w)


def export(parent, headers, rows, filename):
    path, _ = QFileDialog.getSaveFileName(
        parent, "Xuất bảng dữ liệu", filename, "CSV (*.csv)"
    )
    if path:
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                wr = csv.writer(f)
                wr.writerow(headers)
                for row in rows:
                    wr.writerow(
                        [
                            "'" + x
                            if isinstance(x, str)
                            and x.lstrip().startswith(("=", "+", "-", "@"))
                            else x
                            for x in row
                        ]
                    )
        except OSError as e:
            QMessageBox.warning(parent, "Lỗi ghi tệp", str(e))


class Panel(QDialog):
    def __init__(self, parent, title, subtitle):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet("QDialog {background:#f5f9fc}")
        self.root = box(self, True, (22, 20, 22, 20), 12)
        self.root.addWidget(label(title, 20, INK, True))
        self.desc = label(subtitle, 13, MUTED)
        self.desc.setWordWrap(True)
        self.root.addWidget(self.desc)
        self.actions = box()
        self.root.addLayout(self.actions)
        self.data = table()
        self.root.addWidget(self.data, 1)
        self.info = label("", 13, TEAL, True)
        self.info.setWordWrap(True)
        self.root.addWidget(self.info)
        self.bottom = box()
        self.root.addLayout(self.bottom)
        self.bottom.addStretch()
        self.save = button("Xuất CSV", kind="primary")
        self.save.clicked.connect(
            lambda: export(self, self.headers, self.rows, self.filename)
        )
        self.bottom.addWidget(self.save)
        close = button("Đóng")
        close.clicked.connect(self.reject)
        self.bottom.addWidget(close)


class Journal(Panel):
    def __init__(self, d):
        super().__init__(
            d,
            "Nhật ký & dữ liệu",
            "Thời gian theo giờ Việt Nam. Ngày lọc là ngày mô phỏng, ngày phát dự báo hoặc ngày nạp dữ liệu tùy bảng.",
        )
        self.resize(855, 490)
        self.d = d
        self.view = QComboBox()
        self.view.addItems(["Lệnh và cảnh báo", "Dự báo đã lưu", "Nguồn đã nhập"])
        self.date = QComboBox()
        for w in (self.view, self.date):
            w.setFixedSize(178, 32)
            self.actions.addWidget(w)
        self.actions.addStretch()
        self.cached = button("Mở bản API đã lưu")
        self.cached.clicked.connect(self.cached_weather)
        self.actions.addWidget(self.cached)
        self.view.currentIndexChanged.connect(self.refresh)
        self.date.currentIndexChanged.connect(self.render)
        self.filename = "nhat_ky.csv"

    def cached_weather(self):
        self.d.use_cache()
        self.accept()

    def refresh(self):
        idx = self.view.currentIndex()
        self.cached.setEnabled(bool(self.d.store.get("cache")))
        self.date.blockSignals(True)
        self.date.clear()
        self.date.addItem("Tất cả ngày", "")
        days = sorted(
            {row[1 if idx == 0 else 0][:10] for row in self.d.store.rows(idx)},
            reverse=True,
        )
        for day in days:
            self.date.addItem("/".join(day.split("-")[::-1]), day)
        self.date.blockSignals(False)
        self.render()

    def render(self):
        i = self.view.currentIndex()
        self.headers = [
            ["Thời điểm ghi", "Mốc mô phỏng", "Thiết bị", "Trạng thái"],
            ["Giờ phát", "Giờ đích", "Nhiệt độ (°C)", "Độ ẩm (%)"],
            ["Thời điểm nhập", "Nhóm", "Nguồn", "Số mẫu"],
        ][i]
        self.rows = self.d.store.rows(i, self.date.currentData() or "")
        fill(self.data, self.headers, self.rows[:500])
        self.info.setText(
            f"Hiện {min(len(self.rows), 500)} / {len(self.rows)} dòng. Xuất CSV để lấy toàn bộ kết quả đã lọc."
        )
        self.save.setEnabled(bool(self.rows))
        self.info.setToolTip(str(self.d.store.path))


class Scores(Panel):
    def __init__(self, d):
        super().__init__(d, "So sánh mô hình dự báo", "")
        self.resize(760, 430)
        self.info.setMinimumHeight(50)
        self.data.setMinimumHeight(135)
        self.headers = ["Phương pháp", "MAE nhiệt độ (°C)", "MAE độ ẩm (điểm %)"]
        self.filename = "so_sanh_AI.csv"
        self.again = button("Đánh giá lại")
        self.again.clicked.connect(d.train)
        self.actions.addWidget(self.again)
        self.cancel = button("Hủy")
        self.cancel.clicked.connect(d.cancel_train)
        self.actions.addWidget(self.cancel)
        self.actions.addStretch()
        self.status = label("", 12, MUTED)
        self.status.setMinimumWidth(255)
        self.status.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.actions.addWidget(self.status)

    def render(self, result=None, message="", busy=False):
        self.save.setEnabled(bool(result))
        self.cancel.setEnabled(busy)
        self.again.setEnabled(not busy)
        self.rows = []
        self.desc.setText(
            "Đánh giá độc lập trên toàn bộ nguồn thời tiết. Học trên 80% đầu, kiểm tra trên 20% cuối theo thời gian. Sai số tuyệt đối trung bình (MAE) càng thấp càng tốt."
        )
        self.status.setText("Đang huấn luyện…" if busy else "")
        self.info.setText(message)
        if result:
            data = result["scores"]
            self.rows = [(name, f"{a:.3f}", f"{b:.3f}") for name, a, b in data]
            self.status.setText(
                f"{result['train']:,} mẫu học   •   {result['test']:,} mẫu kiểm tra"
            )
            self.info.setText(
                f"Kiểm tra từ {result['first']} đến {result['last']}.\n"
                f"Nhiệt độ tốt nhất dùng {min(data, key=lambda v: v[1])[0]}. Độ ẩm tốt nhất dùng {min(data, key=lambda v: v[2])[0]}."
            )
        fill(self.data, self.headers, self.rows)


def preview(parent, path, frame):
    dlg = Panel(
        parent,
        "Xem trước dữ liệu",
        f"{Path(path).name}   •   {len(frame):,} mẫu   •   {frame.index[0]} đến {frame.index[-1]}",
    )
    dlg.resize(760, 420)
    fill(
        dlg.data,
        ["Giờ Việt Nam"] + list(frame.columns),
        list(frame.head(5).itertuples(index=True, name=None)),
    )
    dlg.save.setText("Dùng dữ liệu này")
    dlg.save.clicked.disconnect()
    dlg.save.clicked.connect(dlg.accept)
    dlg.info.setText("Tối đa 5 dòng đầu. Mốc không ghi múi giờ được hiểu là UTC+7.")
    return dlg.exec() == QDialog.DialogCode.Accepted


def daily_panel(parent):
    from data import describe

    api = parent.weather_path is None
    frame = parent.weather
    if api:
        rows = [
            (
                day["time"],
                day["temperature_2m_min"],
                day["temperature_2m_max"],
                day["humidity"],
                day["wind_speed_10m_max"],
                describe(day["weather_code"]),
            )
            for day in frame.attrs.get("outlook", [])
        ]
        caption = (
            "Dự báo từ Open-Meteo cho TP.HCM, cập nhật lúc "
            + parent.loaded_at
            + ". Bảng này độc lập với dự báo AI trước một giờ."
        )
    else:
        until = parent.room.index[parent.pos]
        rows = []
        for day, part in frame.loc[:until].groupby(frame.loc[:until].index.normalize()):
            rows.append(
                (
                    day.strftime("%Y-%m-%d"),
                    round(part.temperature.min(), 1),
                    round(part.temperature.max(), 1),
                    round(part.humidity.mean(), 1),
                    round(part.wind_speed.max(), 1),
                    describe(part.weather_code.mode().iat[0]),
                )
            )
        rows = rows[-7:]
        caption = "Bảy ngày gần nhất trong CSV đến mốc đang phát. Thời tiết dùng mã xuất hiện nhiều nhất. Ngày cuối có thể chưa đủ 24 giờ."
    panel = Panel(parent, "Thời tiết theo ngày", caption)
    panel.resize(840, 440)
    panel.filename = "thoi_tiet_theo_ngay.csv"
    panel.headers = [
        "Ngày",
        "Thấp (°C)",
        "Cao (°C)",
        "Độ ẩm TB (%)",
        "Gió tối đa (km/h)",
        "Thời tiết",
    ]
    panel.rows = rows
    fill(panel.data, panel.headers, rows)
    panel.info.setText(
        "Giờ Việt Nam   •   " + ("Open-Meteo" if api else "CSV")
        if rows
        else "Chưa có dữ liệu. Hãy chọn mốc khác hoặc cập nhật nguồn."
    )
    panel.save.setEnabled(bool(rows))
    panel.exec()
