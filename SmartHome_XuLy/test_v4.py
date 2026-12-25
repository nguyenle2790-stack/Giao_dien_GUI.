"""Kiểm tra chức năng của V4 trong một cơ sở dữ liệu tạm, không gọi mạng."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest
from unittest.mock import patch
import time
import tempfile
from pathlib import Path
from threading import Event

import numpy as np
import pandas as pd
from main import Dashboard, app_init
from data import INDOOR, WEATHER, read_csv, weather_data, predict
from test_ui import wait_for


class Project(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app_init()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.d = Dashboard(self.path)
        self.d.resize(1366, 768)
        self.d.show()
        self.app.processEvents()

    def tearDown(self):
        self.d.close()
        self.d.pool.waitForDone()
        self.app.processEvents()
        self.tmp.cleanup()

    def test_dates_zoom_alerts(self):
        d = self.d
        self.assertEqual((len(d.room), len(d.weather)), (2016, 1440))
        self.assertEqual(d.dates.count(), 8)
        d.dates.setCurrentIndex(1)
        self.assertEqual(len(d.room), 288)
        d.jump.click()
        self.assertEqual(d.pos, 13)
        self.assertTrue(d.danger)
        d.dates.setCurrentIndex(7)
        d.jump.click()
        self.assertTrue(d.danger)
        self.assertEqual(d.room.index[d.pos].date().day, 15)
        self.assertFalse(d.devices[1].isEnabled())
        d.dates.setCurrentIndex(0)
        d.zoom_all(40000, 0.65)
        views = [s.trend.viewRange()[0] for s in d.sensors]
        self.assertTrue(
            np.allclose(views[0], views[1]) and np.allclose(views[1], views[2])
        )
        d.zoom_all(0.0, 0.0)
        self.assertGreater(d.sensors[0].trend.viewRange()[0][1], views[0][1])

    def test_db_reopen_and_export(self):
        d = self.d
        d.dates.setCurrentIndex(4)
        d.go(101)
        d.devices[0].slider.setValue(39)
        d.devices[1].options[2].click()
        d.devices[2].on.click()
        d.devices[2].minus.click()
        d.devices[2].modes.setCurrentText("Dry")
        d.journal.refresh()
        self.assertGreaterEqual(len(d.journal.rows), 5)
        d.journal.view.setCurrentIndex(1)
        self.assertGreater(len(d.journal.rows), 1200)
        csv = Path(self.tmp.name) / "export.csv"
        with patch(
            "panels.QFileDialog.getSaveFileName", return_value=(str(csv), "CSV")
        ):
            d.journal.save.click()
        self.assertEqual(len(pd.read_csv(csv)), len(d.journal.rows))
        d.close()
        d.pool.waitForDone()
        self.d = d = Dashboard(self.path)
        self.assertEqual(d.dates.currentIndex(), 4)
        self.assertEqual(d.pos, 101)
        self.assertEqual(d.states(), [[True, 39], [True, 3], [True, 25, "Dry"]])
        self.assertGreater(len(d.store.rows(0)), 4)
        self.assertEqual(len(d.store.rows(2)), 2)

    def test_ai(self):
        d = self.d
        wait_for(lambda: d.score is not None, 25)
        self.assertEqual((d.score["train"], d.score["test"]), (1127, 287))
        scores = d.score["scores"]
        self.assertTrue(np.allclose(scores[1][1:], [0.349, 1.885], atol=0.001))
        self.assertLess(scores[1][1], scores[2][1])
        self.assertEqual(d.scores.data.rowCount(), 3)
        d.train()
        d.cancel_train()
        self.assertFalse(d.scores.cancel.isEnabled())
        self.assertIsNone(d.score)
        df = d.weather.copy()
        df.iloc[700:, 0] += 40
        np.testing.assert_allclose(predict(df)[:700], d.pred[:700], equal_nan=True)

    def test_slow_api_and_training(self):
        d = self.d
        started = Event()
        training = Event()

        def slow(path):
            if path is None:
                started.set()
                time.sleep(10)
                return weather_data(WEATHER)
            return weather_data(path)

        from ai import evaluate

        def check(frame, flag):
            training.set()
            return evaluate(frame, flag)

        with (
            patch("main.weather_data", side_effect=slow),
            patch("controller.evaluate", side_effect=check),
        ):
            d.api.click()
            wait_for(started.is_set)
            d.train()
            wait_for(training.is_set)
            d.go(100)
            d.speed.setCurrentIndex(3)
            d.play.click()
            wait_for(lambda: d.pos > 102, 4)
            t = time.monotonic()
            d.play.click()
            self.assertLess(time.monotonic() - t, 1.0)
            self.assertFalse(d.play_timer.isActive())
            self.assertTrue(d.loading)
            d.start_load("weather", WEATHER)
            wait_for(lambda: not d.loading, 6)
            wait_for(lambda: d.pool.activeThreadCount() == 0, 20)
            self.app.processEvents()
            self.assertEqual(d.weather_path, WEATHER)
            self.assertIsNone(d.store.get("cache"))

    def test_cache(self):
        d = self.d
        with patch("main.weather_data", return_value=weather_data(WEATHER)):
            d.api.click()
            wait_for(lambda: not d.loading)
        self.assertTrue(d.store.get("cache"))
        d.defaults()
        wait_for(lambda: not d.loading)
        d.use_cache()
        self.assertIsNone(d.weather_path)
        self.assertEqual(len(d.weather), 1440)
        d.close()
        d.pool.waitForDone()
        self.d = Dashboard(self.path)
        self.assertIsNone(self.d.weather_path)
        self.assertTrue(self.d.api_error)
        self.assertTrue(np.isfinite(self.d.pred[-1]).all())

    def test_peaks(self):
        tr = self.d.sensors[-1].trend
        x = np.arange(50000)
        y = np.full(len(x), 10.0)
        y[23456] = 445
        tr.draw(pd.date_range("2026-01-01", periods=len(x), freq="5min"), y, "ppm")
        self.assertLessEqual(tr.draw_count, 2401)
        self.assertEqual(tr.line.getData()[1].max(), 445)
        self.assertEqual(np.nanmax(tr.high.getData()[1]), 445)

    def test_daily_and_preview(self):
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtCore import QTimer
        from panels import preview

        rows = []

        def confirm():
            dlg = QApplication.activeModalWidget()
            rows.append(dlg.data.rowCount())
            dlg.accept()

        QTimer.singleShot(80, confirm)
        self.d.week.click()
        QTimer.singleShot(80, confirm)
        self.assertTrue(preview(self.d, INDOOR, self.d.room))
        self.assertEqual(rows, [7, 5])

    def test_history_does_not_show_future(self):
        self.d.set_room(self.d.room.iloc[:2].shift(-90, freq="D"), Path("earlier.csv"))
        self.d.redraw(True)
        self.assertTrue(np.isnan(self.d.prediction).all())
        self.assertIsNone(self.d.graph.samples)

    def test_bad_files(self):
        for text in [
            "timestamp,gas\n2026-01-01,50",
            "timestamp,temperature,humidity,gas\n2026-01-01,25,60,100\n2026-01-01,26,58,103",
            "timestamp,temperature,humidity,gas\n2026-01-01,25,60,",
        ]:
            path = Path(self.tmp.name) / "bad.csv"
            path.write_text(text)
            with self.assertRaises(ValueError):
                read_csv(path)
        self.assertEqual(len(read_csv(INDOOR)), 2016)


if __name__ == "__main__":
    unittest.main(verbosity=2)
