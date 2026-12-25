"""Kiểm thử giao diện không cần màn hình, chạy bằng python test_ui.py."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import numpy as np
from PyQt5.QtCore import QSettings
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QMessageBox

from data import WEATHER, predict, read_csv
from main import Dashboard, app_init


def wait_for(check, secs=6):
    stop = time.monotonic() + secs
    while not check():
        if time.monotonic() > stop:
            raise AssertionError("Tác vụ chạy quá lâu")
        app = QApplication.instance()
        app.processEvents()
        time.sleep(0.025)


class DashboardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app_init()
        cls.temp = tempfile.TemporaryDirectory()
        QSettings.setDefaultFormat(QSettings.Format.IniFormat)
        QSettings.setPath(
            QSettings.Format.IniFormat, QSettings.Scope.UserScope, cls.temp.name
        )
        cls.app.setApplicationName("TestGUI")
        cls.d = Dashboard(Path(cls.temp.name) / "test.sqlite")
        cls.d.resize(1366, 768)
        cls.d.show()
        QTest.qWait(180)

    @classmethod
    def tearDownClass(cls):
        cls.d.close()
        cls.d.pool.waitForDone()
        cls.temp.cleanup()

    def setUp(self):
        self.d.stop()
        self.d.go(1956)

    def test_layout(self):
        d = self.d
        for w, h in [(1366, 768), (1280, 680), (1024, 680)]:
            d.resize(w, h)
            QTest.qWait(180)
            self.assertEqual(d.scroller.horizontalScrollBar().maximum(), 0)
            if w > 1100:
                self.assertEqual(d.scroller.verticalScrollBar().maximum(), 0)
        d.resize(1366, 768)
        self.assertFalse(d.logo.icon().isNull())
        for ext in (".png", ".jpg"):
            path = str(Path(self.temp.name) / ("test" + ext))
            self.assertTrue(d.grab().save(path))
            self.assertTrue(d.logo.load(path))
        self.assertFalse(d.logo.load("missing_logo.png"))
        self.assertTrue(d.logo.load(""))

    def test_devices(self):
        l, f, a = self.d.devices
        l.slider.setValue(82)
        l.switch.click()
        self.assertEqual(l.slider.value(), 0)
        l.switch.click()
        self.assertEqual(l.slider.value(), 82)
        l.slider.setValue(0)
        self.assertFalse(l.switch.isChecked())
        l.slider.setValue(70)
        f.options[2].click()
        f.switch.click()
        self.assertFalse(f.options[0].isEnabled())
        f.switch.click()
        self.assertTrue(f.options[2].isChecked())
        a.switch.click()
        for _ in range(20):
            a.plus.click()
        self.assertEqual(a.degrees, 30)
        for _ in range(20):
            a.minus.click()
        self.assertEqual(a.degrees, 16)
        a.modes.setCurrentIndex(1)
        self.assertEqual(a.mode, "Dry")
        a.modes.setCurrentIndex(2)
        self.assertFalse(a.plus.isEnabled())
        self.assertEqual(a.mode, "Fan")

    def test_effects(self):
        light, fan, ac = self.d.devices
        light.slider.setValue(10)
        dim = light.switch.grab().toImage()
        light.slider.setValue(100)
        self.assertNotEqual(light.switch.grab().toImage(), dim)
        light.off.click()
        self.assertFalse(light.switch.isChecked())
        self.assertEqual(light.slider.value(), 0)
        light.on.click()
        self.assertEqual(light.slider.value(), 100)

        fan.on.click()
        rates = []
        for option in fan.options:
            option.click()
            rates.append(fan.switch.rate())
        self.assertTrue(rates[0] < rates[1] < rates[2])
        ac.on.click()
        ac.modes.setCurrentText("Cool")
        ac.adjust(7)
        before = ac.switch.rate()
        ac.minus.click()
        self.assertGreater(ac.switch.rate(), before)
        for d in (fan, ac):
            start = d.switch.grab().toImage()
            QTest.qWait(95)
            self.assertNotEqual(start, d.switch.grab().toImage())
            d.off.click()
            self.assertFalse(d.switch.timer.isActive())
            stopped = d.switch.phase
            QTest.qWait(60)
            self.assertEqual(d.switch.phase, stopped)
            d.switch.click()
            self.assertTrue(d.on.isChecked())
            self.assertTrue(d.switch.timer.isActive())

        self.d.go(13)
        for d in self.d.devices:
            d.off.click()
            self.assertTrue(d.switch.isChecked())
        self.d.go(16)
        for d in self.d.devices:
            d.off.click()
            self.assertFalse(d.switch.isChecked())
        light.slider.setValue(70)
        fan.on.click()
        fan.options[1].click()
        ac.adjust(26 - ac.degrees)

    def test_replay(self):
        d = self.d
        d.history.click()
        self.assertEqual(d.pos, len(d.room) - 1)
        self.assertEqual(len(d.sensors[0].trend.samples[1]), 2016)
        d.history.click()
        d.restart.click()
        self.assertEqual(d.pos, 0)
        d.step.click()
        self.assertEqual(d.pos, 1)
        d.speed.setCurrentIndex(3)
        d.play.click()
        wait_for(lambda: d.pos > 2)
        d.play.click()
        self.assertFalse(d.play_timer.isActive())
        d.go(13)
        self.assertTrue(d.danger)
        self.assertTrue(all(not device.isEnabled() for device in d.devices))
        d.go(16)
        self.assertFalse(d.danger)
        self.assertTrue(all(device.isEnabled() for device in d.devices))

    def test_forecast(self):
        d = self.d
        self.assertTrue(np.allclose(d.prediction, [27.8, 77.3], atol=0.06))
        df = d.weather.copy()
        df.iloc[-3:, 0] = 150
        self.assertTrue(np.allclose(predict(df)[-5], d.prediction))
        d.day.click()
        self.assertEqual(len(d.graph.samples[0]), 7)
        d.params[2].click()
        self.assertEqual(d.graph.samples[3], "km/h")
        d.hour.click()
        d.params[1].click()
        self.assertEqual(d.graph.samples[3], "%")
        d.params[0].click()

    def test_files(self):
        d = self.d
        new = Path(self.temp.name) / "sensor.csv"
        new.write_text(
            "timestamp,temperature,humidity,gas\n2026-12-14 08:00:00,26.0,60,112\n",
            encoding="utf-8",
        )
        d.start_load("room", new)
        wait_for(lambda: len(d.room) == 1)
        self.assertEqual(d.pos, 0)
        self.assertFalse(d.play.isEnabled())
        new.write_text(
            "timestamp,temperature,humidity,gas\n2026-12-14 08:00:00,26.0,160,112\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            read_csv(new)
        with patch.object(QMessageBox, "warning") as warning:
            d.start_load("room", new)
            wait_for(lambda: warning.called)
        self.assertEqual(len(d.room), 1)
        d.demo.click()
        wait_for(lambda: not d.loading)
        self.assertEqual(len(d.room), 2016)
        self.assertEqual(d.weather_path, WEATHER)

    def test_offline(self):
        d = self.d
        with (
            patch("data.requests.get", side_effect=OSError("Mất mạng")),
            patch.object(QMessageBox, "warning") as warning,
        ):
            d.api.click()
            wait_for(lambda: not d.loading)
            self.assertTrue(warning.called)
            self.assertEqual(d.weather_path, WEATHER)
            self.assertTrue(d.open_weather.isChecked())
        d.start_load("weather", WEATHER)
        wait_for(lambda: not d.loading)
        self.assertTrue(d.api.isEnabled())


if __name__ == "__main__":
    unittest.main(verbosity=2)
