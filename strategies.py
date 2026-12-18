"""Strategies from "151 Trading Strategies" (Kakushadze & Serur).
Each takes closed candles (past only) and returns (weight in {-1,0,1}, info)."""
import math
import numpy as np
import pandas as pd
from statsmodels.tsa.filters.hp_filter import hpfilter
from sklearn.neighbors import KNeighborsRegressor

PER_YEAR = {"15m": 35040, "1h": 8760, "4h": 2190, "1d": 365}


def need(name, p):
    if name == "hp_filter":
        return int(p["window"]) + int(p["t2"]) + 5
    return int(p["train"]) + 60 + int(p["T"]) + 5


def hp_filter(df, p, tf, cur):
    """Sec 8.1: HP trend S*, go long if MA(T1) > MA(T2) on S*, else short.
    Filter is run on a trailing window for each point (no look-ahead)."""
    w, t1, t2 = int(p["window"]), int(p["t1"]), int(p["t2"])
    lam = float(p["lam"]) or 100 * PER_YEAR[tf] ** 2      # book: lambda = 100 n^2
    s = df["close"].to_numpy(float)
    tr = [hpfilter(s[t - w:t], lamb=lam)[1][-1] for t in range(len(s) - t2 + 1, len(s) + 1)]
    ma1, ma2 = np.mean(tr[-t1:]), np.mean(tr)
    return (1 if ma1 > ma2 else -1), f"MA{t1}={ma1:.4g} MA{t2}={ma2:.4g}"


def knn(df, p, tf, cur):
    """Sec 3.17: forecast return T candles ahead from k=floor(sqrt(T*)) nearest days."""
    T, train = int(p["T"]), int(p["train"])
    z1, z2 = float(p["z1"]) / 100, float(p["z2"]) / 100
    pr, v = df["close"], df["volume"]
    X = pd.DataFrame(index=df.index)
    for w in (5, 20, 60):                       # price MAs / price (scale-free, see article)
        X[f"p{w}"] = pr.rolling(w).mean() / pr - 1
    for w in (5, 20):
        X[f"v{w}"] = v.rolling(w).mean() / v.rolling(60).mean()
    Y = pr.shift(-T) / pr - 1                   # unknown for the last T candles -> dropped
    hist = pd.concat([X, Y.rename("Y")], axis=1).dropna().iloc[-train:]
    lo, hi = hist[X.columns].min(), hist[X.columns].max()
    norm = lambda Z: ((Z - lo) / (hi - lo).replace(0, 1)).to_numpy()
    k = max(1, int(math.floor(math.sqrt(len(hist)))))
    m = KNeighborsRegressor(n_neighbors=k).fit(norm(hist[X.columns]), hist["Y"].to_numpy())
    y = float(m.predict(norm(X.iloc[[-1]]))[0])
    pos = cur
    if pos == 1 and y <= z2: pos = 0
    if pos == -1 and y >= -z2: pos = 0
    if pos == 0: pos = 1 if y > z1 else (-1 if y < -z1 else 0)
    return pos, f"forecast={y*100:.2f}% k={k}"


def signal(name, df, params, tf, cur):
    n = need(name, params)
    if len(df) < n:
        raise ValueError(f"{name} needs {n} closed candles, exchange gave {len(df)}")
    return {"hp_filter": hp_filter, "knn": knn}[name](df, params, tf, cur)