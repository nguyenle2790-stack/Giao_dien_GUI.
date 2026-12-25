"""Đánh giá tách biệt với luồng dự báo đang phát trên giao diện."""

import numpy as np
import pandas as pd


def features(df):
    target = df[["temperature", "humidity"]]
    x = target.copy()
    for name in target:
        for lag in (1, 3, 24):
            x[f"{name}_{lag}"] = target[name].shift(lag)
        for width in (3, 6):
            x[f"{name}_avg{width}"] = target[name].rolling(width).mean()
    x["sin"] = np.sin(df.index.hour * np.pi / 12)
    x["cos"] = np.cos(df.index.hour * np.pi / 12)
    return x, target


def evaluate(df, cancel):
    if len(df) < 96:
        raise ValueError("Cần tối thiểu 96 giờ dữ liệu để đánh giá.")
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.linear_model import LinearRegression

    x, y = features(df)
    split = int(0.8 * len(df))
    # 24 giờ lùi và nhãn t+1 phải nằm trên một đoạn liên tục.
    valid = (
        np.flatnonzero((df.index[25:] - df.index[:-25]) == pd.Timedelta(hours=25)) + 24
    )
    train = valid[valid < split - 1]
    test = valid[valid >= split]
    if len(train) < 40 or len(test) < 8:
        raise ValueError("Chưa đủ mẫu theo giờ liên tục ở hai tập học và kiểm tra.")
    X = x.to_numpy()
    Y = y.to_numpy()
    actual = Y[test + 1]

    def mae(values):
        values = values.copy()
        values[:, 1] = values[:, 1].clip(0, 100)
        return np.abs(actual - values).mean(axis=0).tolist()

    scores = [("Giữ nguyên", *mae(Y[test]))]
    lr = LinearRegression().fit(X[train], Y[train + 1])
    scores.append(("Linear Regression", *mae(lr.predict(X[test]))))
    forest = RandomForestRegressor(
        n_estimators=10, random_state=42, min_samples_leaf=2, warm_start=True, n_jobs=1
    )
    for n in range(10, 101, 10):
        if cancel.is_set():
            return None
        forest.set_params(n_estimators=n)
        forest.fit(X[train], Y[train + 1])
    scores.append(("Random Forest", *mae(forest.predict(X[test]))))
    return dict(
        scores=scores,
        train=len(train),
        test=len(test),
        first=str(df.index[test[0] + 1]),
        last=str(df.index[test[-1] + 1]),
        cutoff=str(df.index[split - 1]),
    )
