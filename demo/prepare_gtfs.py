# -*- coding: utf-8 -*-
"""Chuẩn bị dữ liệu xe buýt Hà Nội (GTFS, World Bank, CC BY 4.0) cho chế độ Người dùng của web.
Dữ liệu phụ (hướng A, 16/12/2026): chỉ dùng để tra cứu tuyến buýt gần điểm đi / điểm đến, KHÔNG dùng để huấn luyện.

Đầu vào : data/gtfs/hanoi_gtfs_am.zip, _md.zip, _pm.zip (khung sáng, trưa, chiều; lịch năm 2018).
Đầu ra  : artifacts/bus.joblib gồm
    stops   : mỗi dòng là một trạm trên một tuyến-chiều (route_id, tuyen, chieu, seq, lat, lon, t_min),
              t_min = số phút từ trạm đầu tuyến tới trạm này (trung vị trên các chuyến khung trưa);
    headway : {(route_id, khung): số phút giữa 2 chuyến liên tiếp (trung vị)};
    span    : {khung: (giờ xuất bến sớm nhất, muộn nhất)}.

Chạy (từ D:\\CaoHoc\\DWDM):  .venv/Scripts/python.exe assignment/w1/demo/prepare_gtfs.py
"""
import os
import sys
import zipfile

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import ART_DIR, BUS_PATH, GTFS_DIR


def read(period, name):
    with zipfile.ZipFile(os.path.join(GTFS_DIR, f"hanoi_gtfs_{period}.zip")) as z:
        with z.open(f"{name}.txt") as f:
            return pd.read_csv(f, dtype={"stop_id": str, "trip_id": str, "route_id": str})


headway, span, times = {}, {}, None
for p in ["am", "md", "pm"]:
    st = read(p, "stop_times")
    st["t"] = pd.to_timedelta(st["departure_time"]).dt.total_seconds() / 60
    st["route_id"] = st["trip_id"].str.extract(r"^(.*)_(?:AM|MD|PM)_\d+$")[0]
    start = st.groupby("trip_id").agg(route_id=("route_id", "first"), t0=("t", "min"))
    span[p] = (float(start["t0"].min() / 60), float(start["t0"].max() / 60))
    for rid, s in start.groupby("route_id")["t0"]:
        d = np.diff(np.sort(s.to_numpy()))
        headway[(rid, p)] = float(np.median(d)) if len(d) else None
    if p == "md":  # thời gian chạy giữa các trạm gần như giống nhau ở 3 khung, lấy khung trưa (nhiều chuyến nhất)
        st["t_rel"] = st["t"] - st.groupby("trip_id")["t"].transform("min")
        times = st.groupby(["route_id", "stop_id", "stop_sequence"], as_index=False)["t_rel"].median()
    print(f"{p}: {start.shape[0]} chuyến, {start['route_id'].nunique()} tuyến-chiều, "
          f"xuất bến {span[p][0]:.2f}–{span[p][1]:.2f} giờ")

stops = read("md", "stops")[["stop_id", "stop_lat", "stop_lon"]]
df = times.merge(stops, on="stop_id", how="left").rename(
    columns={"stop_sequence": "seq", "stop_lat": "lat", "stop_lon": "lon", "t_rel": "t_min"})
df["tuyen"] = df["route_id"].str.rsplit("_", n=1).str[0]   # số tuyến, vd. "32", "BRT01"
df["chieu"] = df["route_id"].str.rsplit("_", n=1).str[1]   # chiều 1 / 2
df = df.dropna(subset=["lat", "lon"]).sort_values(["route_id", "seq"]).reset_index(drop=True)
df = df[["route_id", "tuyen", "chieu", "seq", "stop_id", "lat", "lon", "t_min"]]

os.makedirs(ART_DIR, exist_ok=True)
joblib.dump({"stops": df, "headway": headway, "span": span}, BUS_PATH, compress=3)
print(f"{df['tuyen'].nunique()} tuyến, {df['route_id'].nunique()} tuyến-chiều, {len(df)} lượt trạm → {BUS_PATH}")
