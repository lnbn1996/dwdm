# -*- coding: utf-8 -*-
"""Logic của chế độ Người dùng (hướng A, 16/12/2026), tách khỏi giao diện để kiểm tra được riêng.

Ba nguồn tách bạch, ghi rõ trên web và trong báo cáo:
  1. Mô hình phân lớp (học từ khảo sát UTM-Hanoi): "người có hoàn cảnh giống bạn thường đi bằng gì".
  2. Dữ liệu phụ: lịch xe buýt GTFS (tuyến gần điểm đi / đến) và thời gian đi tham khảo trong khảo sát (cột travtime,
     chỉ để hiển thị, không làm feature vì lộ nhãn).
  3. Luật giờ cao điểm do nhóm quy ước (PEAKS trong common.py): không phải kết quả khai phá dữ liệu.
"""
import csv
import os
from datetime import datetime

import numpy as np
import pandas as pd

from common import (DIST, LABELS, MAX_WALK_M, TARGET, USER_LOG_COLS, USER_LOG_PATH, VEHIC_VI, WALK_M_PER_MIN,
                    haversine_km)

# ------------------------------------------------------------------ xe buýt (GTFS)

def find_bus(bus, o, d, period, top=3):
    """Các tuyến buýt đi thẳng (không đổi tuyến) từ gần điểm đi tới gần điểm đến.
    bus: dict trong artifacts/bus.joblib; o, d: (lat, lon); period: "am" / "md" / "pm" / None.
    Trả về DataFrame (mỗi số tuyến một dòng, xếp theo tổng thời gian ước tính), có thể rỗng."""
    s = bus["stops"]
    w_o = haversine_km(o[0], o[1], s["lat"].to_numpy(), s["lon"].to_numpy()) * 1000
    w_d = haversine_km(d[0], d[1], s["lat"].to_numpy(), s["lon"].to_numpy()) * 1000
    board = s.assign(walk=w_o)[w_o <= MAX_WALK_M]
    alight = s.assign(walk=w_d)[w_d <= MAX_WALK_M]
    if board.empty or alight.empty:
        return pd.DataFrame()
    pairs = board.merge(alight, on=["route_id", "tuyen", "chieu"], suffixes=("_len", "_xuong"))
    pairs = pairs[pairs["seq_xuong"] > pairs["seq_len"]].copy()
    if pairs.empty:
        return pd.DataFrame()
    pairs["di_bo_m"] = pairs["walk_len"] + pairs["walk_xuong"]
    pairs["tren_xe"] = pairs["t_min_xuong"] - pairs["t_min_len"]
    pairs["so_tram"] = pairs["seq_xuong"] - pairs["seq_len"]
    hw = {rid: bus["headway"].get((rid, period or "md")) for rid in pairs["route_id"].unique()}
    pairs["cach_chuyen"] = pairs["route_id"].map(hw)
    pairs["cho"] = pairs["cach_chuyen"].fillna(30) / 2  # chờ trung bình = nửa khoảng cách giữa 2 chuyến
    pairs["tong"] = pairs["di_bo_m"] / WALK_M_PER_MIN + pairs["cho"] + pairs["tren_xe"]
    best = pairs.sort_values("tong").drop_duplicates("tuyen").head(top)
    return best[["route_id", "tuyen", "chieu", "seq_len", "seq_xuong", "walk_len", "walk_xuong", "di_bo_m", "so_tram",
                 "tren_xe", "cach_chuyen", "cho", "tong"]].reset_index(drop=True)


def route_path(bus, route_id, seq_from, seq_to):
    """Tọa độ các trạm của một tuyến-chiều từ trạm lên tới trạm xuống (để vẽ lên bản đồ)."""
    s = bus["stops"]
    seg = s[(s["route_id"] == route_id) & s["seq"].between(seq_from, seq_to)].sort_values("seq")
    return seg[["lat", "lon"]].to_numpy().tolist()


# ------------------------------------------------------------------ thời gian đi tham khảo từ khảo sát

def travel_time_table(df):
    """Thời gian đi (phút, trung vị) theo phương tiện gốc × mức quãng đường, từ dữ liệu khảo sát đã làm sạch.
    Cột travtime biết SAU khi chọn phương tiện nên chỉ dùng để hiển thị tham khảo, không làm feature."""
    t = df[df["travtime"].between(1, 180)]
    g = t.groupby(["quang_duong", "vehic"])["travtime"].agg(["median", "count"]).reset_index()
    g["Phương tiện"] = g["vehic"].map(VEHIC_VI)
    return g


def travel_time_for(table, band, min_n=20):
    """Bảng thời gian tham khảo cho một mức quãng đường (chỉ giữ phương tiện có ít nhất min_n chuyến)."""
    t = table[(table["quang_duong"] == band) & (table["count"] >= min_n)]
    return (t.rename(columns={"median": "Thời gian thường gặp (phút)", "count": "Số chuyến trong khảo sát"})
             [["Phương tiện", "Thời gian thường gặp (phút)", "Số chuyến trong khảo sát"]]
             .sort_values("Thời gian thường gặp (phút)").reset_index(drop=True))


# ------------------------------------------------------------------ luật giờ cao điểm (quy ước của nhóm)

def advise(model_top, km, peak, row, bus_options):
    """Gợi ý cuối = dự đoán của mô hình, điều chỉnh bằng luật giờ cao điểm (quy ước của nhóm).
    Trả về (phương tiện gợi ý, danh sách lý do). Ngoài giờ cao điểm: giữ nguyên dự đoán của mô hình."""
    reasons = []
    if not peak:
        reasons.append("Ngoài giờ cao điểm: giữ nguyên dự đoán của mô hình.")
        return model_top, reasons
    reasons.append(f"Bạn đi vào **{peak.lower()}**: đường nội đô thường đông, ô tô và xe máy dễ bị kẹt.")
    has_bike = row.get("so_xe_dap", "0") != "0"
    # Tuyến buýt "phù hợp": đi thẳng, mỗi đầu đi bộ không quá MAX_WALK_M (find_bus đã lọc sẵn)
    good_bus = bus_options is not None and not bus_options.empty
    if model_top in (LABELS[0], LABELS[1]):  # xe máy, ô tô
        if km < 1:
            reasons.append("Quãng đường dưới 1 km: đi bộ thường nhanh ngang xe máy lúc kẹt và không góp thêm vào ùn tắc.")
            return LABELS[3], reasons
        if km < 5 and has_bike:
            reasons.append("Quãng đường dưới 5 km và hộ có xe đạp / xe điện: xe nhỏ, dễ len, ít gây ùn tắc.")
            return LABELS[2], reasons
        if good_bus:
            reasons.append(f"Có tuyến buýt **{bus_options['tuyen'].iloc[0]}** đi thẳng, đi bộ tới trạm không xa: "
                           "đi buýt giảm số xe cá nhân trên đường.")
            return LABELS[4], reasons
        why = ("hộ không có xe đạp / xe điện và " if km < 5 and not has_bike else "quãng đường từ 5 km trở lên và ")
        reasons.append(f"Chưa có phương án thay thế phù hợp ({why}không tìm thấy tuyến buýt đi thẳng gần điểm đi và "
                       "điểm đến): giữ dự đoán của mô hình; nên xuất phát sớm hơn hoặc lệch khỏi khung cao điểm.")
        return model_top, reasons
    reasons.append("Dự đoán của mô hình đã là phương tiện ít góp vào ùn tắc: giữ nguyên.")
    return model_top, reasons


# ------------------------------------------------------------------ lưu dữ liệu người dùng (để huấn luyện lại)

def save_user_row(record, path=USER_LOG_PATH):
    """Ghi một chuyến đi (đủ 12 feature + phương tiện thực tế) vào cuối file CSV; tạo file và dòng tiêu đề nếu chưa có."""
    record = {"thoi_diem_luu": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), **record}
    missing = [c for c in USER_LOG_COLS if c not in record]
    if missing:
        raise ValueError(f"Thiếu cột: {missing}")
    if record[TARGET] not in LABELS:
        raise ValueError(f"Phương tiện thực tế không hợp lệ: {record[TARGET]}")
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=USER_LOG_COLS)
        if new:
            w.writeheader()
        w.writerow({c: record[c] for c in USER_LOG_COLS})


def load_user_rows(path=USER_LOG_PATH):
    if not os.path.exists(path):
        return pd.DataFrame(columns=USER_LOG_COLS)
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str)
