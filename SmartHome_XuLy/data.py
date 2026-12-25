"""Dữ liệu hiển thị và hồi quy một bước, luôn dùng giờ Việt Nam."""

from pathlib import Path

import numpy as np
import pandas as pd
import requests
from ai import features

ROOT = Path(__file__).resolve().parent
INDOOR = ROOT / "samples" / "cam_bien_7_ngay.csv"
WEATHER = ROOT / "samples" / "thoi_tiet_60_ngay.csv"
LIMIT = 300  # Chỉ là mốc thử giao diện trên dữ liệu mô phỏng.


def validate(df, outdoor=False):
    cols = ["temperature", "humidity"] + (
        ["wind_speed", "weather_code"] if outdoor else ["gas"]
    )
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = sorted(set(cols + ["timestamp"]) - set(df.columns))
    if missing:
        raise ValueError("Thiếu cột " + ", ".join(missing))
    if df.empty:
        raise ValueError("Tệp không có dữ liệu.")
    df = df[["timestamp"] + cols].copy()
    try:
        ts = pd.to_datetime(
            df.pop("timestamp"), errors="coerce", format="mixed", dayfirst=False
        )
        if ts.dt.tz is not None:
            ts = ts.dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
    except (AttributeError, ValueError, TypeError) as e:
        raise ValueError(
            "Hãy dùng cùng một múi giờ và định dạng YYYY-MM-DD HH:MM:SS."
        ) from e
    for name in cols:
        df[name] = pd.to_numeric(df[name], errors="coerce")
    checks = [
        (ts.isna(), "Mốc thời gian không hợp lệ"),
        (ts.duplicated(), "Trùng thời gian"),
        (
            ~np.isfinite(df.to_numpy(dtype=float)).all(axis=1),
            "Thiếu số liệu hoặc sai kiểu số",
        ),
        (~df.humidity.between(0, 100), "Độ ẩm nằm ngoài khoảng 0–100%"),
    ]
    if outdoor:
        checks.extend(
            [
                (df.wind_speed < 0, "Tốc độ gió âm"),
                (
                    ~df.weather_code.between(0, 99) | (df.weather_code % 1 != 0),
                    "Mã thời tiết sai",
                ),
            ]
        )
    else:
        checks.append((df.gas < 0, "Chỉ số gas âm"))
    for mask, message in checks:
        if np.any(mask):
            raise ValueError(f"{message} ở dòng {np.flatnonzero(mask)[0] + 2}.")
    df.index = pd.DatetimeIndex(ts)
    return df.sort_index()


def read_csv(path, outdoor=False):
    frame = pd.read_csv(path, encoding="utf-8-sig", sep=None, engine="python")
    return validate(frame, outdoor)


def weather_data(path=None):
    if path:
        df = read_csv(path, True)
        end = len(df) - 1
    else:
        request = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": 10.78,
                "longitude": 106.7,
                "timezone": "Asia/Ho_Chi_Minh",
                "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code",
                "past_days": 14,
                "daily": "weather_code,temperature_2m_min,temperature_2m_max,wind_speed_10m_max",
                "forecast_days": 7,
            },
            timeout=(3, 10),
        )
        request.raise_for_status()
        payload = request.json()
        raw = payload["hourly"]
        df = validate(
            pd.DataFrame(
                {
                    "timestamp": raw["time"],
                    "temperature": raw["temperature_2m"],
                    "humidity": raw["relative_humidity_2m"],
                    "wind_speed": raw["wind_speed_10m"],
                    "weather_code": raw["weather_code"],
                }
            ),
            True,
        )
        now = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None)
        end = df.index.searchsorted(now, side="right") - 1
        if end < 0 or now - df.index[end] >= pd.Timedelta(hours=2):
            raise ValueError(
                "API không có dữ liệu đúng giờ hiện tại. Hãy kiểm tra đồng hồ máy tính."
            )
        # Bảng bảy ngày của Open-Meteo tách riêng, không dùng làm dữ liệu học.
        info = payload.get("daily")
        if info:
            daily = pd.DataFrame(info)
            daily["humidity"] = (
                df.humidity.resample("D")
                .mean()
                .reindex(pd.to_datetime(daily.time))
                .to_numpy()
                .round(1)
            )
            daily = daily[daily.time >= now.strftime("%Y-%m-%d")].dropna()
            df.attrs["outlook"] = daily.to_dict("records")
    df = df.iloc[: end + 1].copy()
    return df, end, predict(df)


def predict(df):
    """Dự báo cho t+1 bằng hồi quy tuyến tính. Không dùng nhãn sau thời điểm t."""
    x, target = features(df)
    result = np.full((len(df), 2), np.nan)
    # Tách chuỗi khi dữ liệu bị khuyết giờ.
    breaks = np.flatnonzero(df.index[1:] - df.index[:-1] != pd.Timedelta(hours=1)) + 1
    for part in np.split(np.arange(len(df)), breaks):
        if len(part) < 96:
            continue
        # Mỗi đợt chỉ học trên các mẫu cũ, cần ít nhất 72 giờ lịch sử.
        start = max(96, int(len(part) * 0.8))
        for j in sorted(set([95, start] + list(range(119, start, 24)))):
            rows = part[max(24, j - 24 * 60) : j - 1]
            last = len(part) if j >= start else min(j + 24, start)
            queries = part[j:last]
            if not len(queries):
                continue
            train = x.iloc[rows].to_numpy()
            y = target.iloc[rows + 1].to_numpy()
            mx, my = train.mean(0), y.mean(0)
            weights = np.linalg.lstsq(train - mx, y - my, rcond=None)[0]
            result[queries] = (x.iloc[queries].to_numpy() - mx) @ weights + my
    result[:, 1] = result[:, 1].clip(0, 100)
    return result


def describe(code):
    code = int(code)
    if code in (0, 1, 2, 3):
        return ("Trời quang", "Ít mây", "Mây rải rác", "Nhiều mây")[code]
    if code in (45, 48):
        return "Sương mù"
    if 50 <= code < 60:
        return "Mưa phùn"
    if 60 <= code < 70:
        return "Có mưa"
    if 70 <= code < 80 or code in (85, 86):
        return "Tuyết"
    if 80 <= code <= 82:
        return "Mưa rào"
    if code >= 95:
        return "Dông"
    return f"WMO {code}"
