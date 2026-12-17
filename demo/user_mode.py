# -*- coding: utf-8 -*-
"""Giao diện chế độ Người dùng (hướng A, 16/12/2026) và tab "Dữ liệu người dùng" (có nút huấn luyện lại) của chế độ Kỹ thuật.

Người dùng chọn điểm đi / điểm đến trên bản đồ OpenStreetMap, giờ xuất phát, mục đích và vài thông tin về bản thân;
hệ thống trả về:
  - dự đoán của mô hình phân lớp (người có hoàn cảnh giống bạn thường đi bằng gì);
  - lời khuyên theo giờ cao điểm (luật do nhóm quy ước) và gợi ý cuối;
  - các tuyến xe buýt đi thẳng gần điểm đi / điểm đến (GTFS Hà Nội);
  - thời gian đi thường gặp của từng phương tiện ở quãng đường tương tự (khảo sát UTM-Hanoi).
Người dùng có thể lưu lại phương tiện thực tế đã đi: dữ liệu này dùng để huấn luyện lại mô hình (chế độ Kỹ thuật).
"""
import os
import shutil
import subprocess
import sys
from datetime import time as dtime

import folium
import joblib
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from common import (ART_ORIG_DIR, BUS_PATH, COL_VI, DIST, FEATURES, HANOI_CENTER, LABELS, MAX_WALK_M, MODELS_PATH,
                    OPTIONS, PEAKS, PLACES, REPORT_PATH, TARGET, USER_LOG_PATH, bus_period_of, clean, dist_band,
                    haversine_km, load_raw, peak_of)
import goi_y as G

HERE = os.path.dirname(os.path.abspath(__file__))
NO_PLACE = "— chọn trên bản đồ —"
PICK = ["Điểm đi", "Điểm đến"]
PROFILE = ["tuoi", "gioi_tinh", "nghe_nghiep", "so_o_to", "so_xe_may", "so_xe_dap", "loai_nha", "tinh_trang_cu_tru",
           "so_huu_nha"]
DEFAULTS = {"tuoi": "26–35", "gioi_tinh": "Nam", "nghe_nghiep": "Nhà nước", "muc_dich": "Đi làm",
            "so_chuyen_tuan": "4–7 chuyến", "so_o_to": "0", "so_xe_may": "2", "so_xe_dap": "0",
            "loai_nha": "Nhà riêng", "tinh_trang_cu_tru": "Thường trú", "so_huu_nha": "Chủ sở hữu"}
IN_HANOI = (20.55, 21.40, 105.30, 106.10)  # khung bao gần đúng của Hà Nội (lat min, lat max, lon min, lon max)


@st.cache_resource
def load_bus():
    return joblib.load(BUS_PATH) if os.path.exists(BUS_PATH) else None


@st.cache_data(show_spinner="Đang đọc dữ liệu khảo sát…")
def travel_time_table():
    df, _ = clean(load_raw())
    return G.travel_time_table(df)


def fmt_hour(h):
    return f"{int(h):02d}:{int(round((h % 1) * 60)):02d}"


def _in_hanoi(p):
    return IN_HANOI[0] <= p[0] <= IN_HANOI[1] and IN_HANOI[2] <= p[1] <= IN_HANOI[3]


# ------------------------------------------------------------------ chế độ Người dùng

def render_user_mode(models, best, hbar):
    ss = st.session_state
    # Các thay đổi chờ áp dụng (đặt từ lần chạy trước, trước khi widget tương ứng được tạo)
    for k, v in ss.pop("_u_pending", {}).items():
        ss[k] = v
    ss.setdefault("u_orig", None)
    ss.setdefault("u_dest", None)
    ss.setdefault("u_pick", PICK[0])
    # Phiên bản bản đồ: tăng mỗi khi điểm thay đổi để st_folium dựng bản đồ MỚI (key mới). Nếu giữ nguyên key,
    # trình duyệt có thể giữ marker cũ và gửi lại cú bấm cũ, nên nút "Xóa hai điểm" trông như không có tác dụng.
    ss.setdefault("u_map_ver", 0)
    for c, v in DEFAULTS.items():
        ss.setdefault(f"u_{c}", v)

    st.markdown("#### Bạn nên đi bằng phương tiện gì?")
    st.caption("Chọn điểm đi, điểm đến trên bản đồ, giờ xuất phát và vài thông tin về bạn. Hệ thống gợi ý phương tiện "
               "dựa trên mô hình học từ khảo sát người dân Hà Nội, có tính thêm giờ cao điểm và các tuyến xe buýt.")

    def points_changed():
        """Điểm đi / điểm đến vừa đổi: dựng lại bản đồ, bỏ kết quả cũ, quên cú bấm cũ."""
        ss["u_map_ver"] += 1
        ss["u_last_click"] = None
        ss.pop("u_result", None)

    def set_place(which):
        name = ss[f"u_place_{which}"]
        if name in PLACES:
            ss[f"u_{which}"] = PLACES[name]
            points_changed()

    def swap():
        ss["u_orig"], ss["u_dest"] = ss["u_dest"], ss["u_orig"]
        ss["u_place_orig"], ss["u_place_dest"] = ss.get("u_place_dest", NO_PLACE), ss.get("u_place_orig", NO_PLACE)
        points_changed()

    def clear_points():
        ss["u_orig"] = ss["u_dest"] = None
        ss["u_place_orig"] = ss["u_place_dest"] = NO_PLACE
        ss["u_pick"] = PICK[0]
        points_changed()

    left, right = st.columns([3, 2], gap="large")
    with right:
        st.markdown("**1. Chuyến đi**")
        st.radio("Bấm lên bản đồ để đặt", PICK, horizontal=True, key="u_pick",
                 help="Bấm một lần để đặt điểm đang chọn; sau khi đặt điểm đi, hệ thống tự chuyển sang điểm đến.")
        c1, c2 = st.columns(2)
        c1.selectbox("Hoặc chọn nhanh điểm đi", [NO_PLACE, *PLACES], key="u_place_orig", on_change=set_place,
                     args=("orig",))
        c2.selectbox("Điểm đến", [NO_PLACE, *PLACES], key="u_place_dest", on_change=set_place, args=("dest",))
        o, d = ss["u_orig"], ss["u_dest"]
        km = float(haversine_km(*o, *d)) if o and d else None
        if km is not None:
            st.markdown(f"Khoảng cách đường chim bay: **{km:.2f} km**".replace(".", ",") + f" (mức *{dist_band(km)}*)")
        else:
            st.caption("Chưa đủ hai điểm. Điểm đi: " + ("đã chọn" if o else "chưa chọn")
                       + " · Điểm đến: " + ("đã chọn" if d else "chưa chọn"))
        b1, b2 = st.columns(2)
        b1.button("Đổi chiều", on_click=swap, disabled=not (o and d), width="stretch")
        b2.button("Xóa hai điểm", on_click=clear_points, disabled=not (o or d), width="stretch")

        st.markdown("**2. Thời gian và mục đích**")
        c1, c2 = st.columns(2)
        gio = c1.time_input("Giờ xuất phát", value=dtime(7, 30), step=900, key="u_gio")
        c2.selectbox(COL_VI["muc_dich"], OPTIONS["muc_dich"], key="u_muc_dich")
        st.selectbox("Bạn đi chuyến này mấy lần mỗi tuần?", OPTIONS["so_chuyen_tuan"], key="u_so_chuyen_tuan")
        hour = gio.hour + gio.minute / 60
        peak = peak_of(hour)
        if peak:
            st.warning(f"{fmt_hour(hour)} thuộc **{peak.lower()}**.", icon="⏰")
        else:
            st.caption(f"{fmt_hour(hour)}: ngoài giờ cao điểm (" + "; ".join(
                f"{n.lower()} {fmt_hour(a)}–{fmt_hour(b)}" for n, a, b in PEAKS) + ").")

    with left:
        m = folium.Map(location=o or d or HANOI_CENTER, zoom_start=13, tiles="OpenStreetMap", control_scale=True)
        if o:
            folium.Marker(o, tooltip="Điểm đi", icon=folium.Icon(color="green", icon="play")).add_to(m)
        if d:
            folium.Marker(d, tooltip="Điểm đến", icon=folium.Icon(color="red", icon="flag")).add_to(m)
        if o and d:
            folium.PolyLine([o, d], color="#0F766E", weight=3, dash_array="6 8", tooltip="Đường chim bay").add_to(m)
            m.fit_bounds([o, d], padding=(40, 40))
        out = st_folium(m, key=f"u_map_{ss['u_map_ver']}", height=470, use_container_width=True,
                        returned_objects=["last_clicked"])
        clk = (out or {}).get("last_clicked")
        if clk:
            pt = (round(clk["lat"], 6), round(clk["lng"], 6))
            if pt != ss.get("u_last_click"):
                which = "orig" if ss["u_pick"] == PICK[0] else "dest"
                ss[f"u_{which}"] = pt
                ss["_u_pending"] = {"u_pick": PICK[1] if which == "orig" else PICK[0], f"u_place_{which}": NO_PLACE}
                points_changed()
                ss["u_last_click"] = pt  # bản đồ mới sẽ không gửi lại cú bấm này, giữ để chặn lặp nếu có
                st.rerun()
        st.caption("Bản đồ © OpenStreetMap. Khoảng cách tính theo đường chim bay, giống cách đo trong bộ khảo sát.")

    with st.expander("**3. Thông tin về bạn** (dùng cho mô hình; không lưu họ tên)", expanded=True):
        cols = st.columns(3)
        for i, c in enumerate(PROFILE):
            cols[i % 3].selectbox(COL_VI[c], OPTIONS[c], key=f"u_{c}")

    problems = []
    if km is not None:
        if km < 0.1:
            problems.append("Hai điểm gần nhau dưới 100 m: hãy chọn lại.")
        elif km > 50:
            problems.append("Quãng đường trên 50 km: ngoài phạm vi dữ liệu (đi lại trong đô thị).")
        if not (_in_hanoi(o) and _in_hanoi(d)):
            problems.append("Có điểm nằm ngoài Hà Nội: mô hình chỉ học từ dữ liệu Hà Nội.")
    for p in problems:
        st.error(p)
    go = st.button("Gợi ý phương tiện", type="primary", disabled=km is None or bool(problems))
    if go:
        row = {c: ss[f"u_{c}"] for c in FEATURES if c != "quang_duong"}
        row["quang_duong"] = dist_band(km)
        row = {c: row[c] for c in FEATURES}
        model = models[best]
        proba = model.predict_proba(pd.DataFrame([row]))[0]
        probs = pd.DataFrame({"Phương tiện": model.classes_, "Xác suất": proba})
        top = probs.loc[probs["Xác suất"].idxmax()]
        bus, period = load_bus(), bus_period_of(hour)
        options = G.find_bus(bus, o, d, period) if bus is not None and period else pd.DataFrame()
        final, reasons = G.advise(top["Phương tiện"], km, peak, row, options)
        ss["u_result"] = dict(row=row, km=km, hour=hour, peak=peak, period=period, o=o, d=d, model_name=best,
                              probs=probs, top=top["Phương tiện"], top_p=float(top["Xác suất"]), final=final,
                              reasons=reasons, options=options, id=f"{o}{d}{hour}{sorted(row.items())}")
    if "u_result" in ss:
        _render_result(ss["u_result"], hbar)


def _render_result(r, hbar):
    ss = st.session_state
    st.divider()
    st.markdown("#### Kết quả")
    c1, c2, c3 = st.columns(3)
    c1.metric("Gợi ý của hệ thống", r["final"])
    c2.metric(f"Mô hình {r['model_name']} dự đoán", r["top"], f"{r['top_p']:.0%} khả năng", delta_color="off",
              delta_arrow="off")
    c3.metric("Giờ xuất phát", fmt_hour(r["hour"]), r["peak"] or "Ngoài giờ cao điểm",
              delta_color="red" if r["peak"] else "off", delta_arrow="off")

    left, right = st.columns([1, 1], gap="large")
    with left:
        st.markdown("**Vì sao gợi ý như vậy?**")
        st.markdown(f"- **Mô hình phân lớp:** trong khảo sát, người có hoàn cảnh giống bạn (cùng nhóm tuổi, nghề, số xe "
                    f"trong hộ, quãng đường *{r['row']['quang_duong']}*…) thường đi **{r['top']}**.\n"
                    + "\n".join(f"- {x}" for x in r["reasons"]))
        st.caption("Hai phần tách bạch: dự đoán là kết quả khai phá dữ liệu khảo sát; điều chỉnh theo giờ cao điểm là "
                   "luật do nhóm quy ước (khảo sát không có giờ đi).")
        st.markdown("**Khả năng của từng phương tiện (theo mô hình)**")
        st.altair_chart(hbar(r["probs"], "Phương tiện", "Xác suất", ".0%", order=LABELS, domain=[0, 1]),
                        width="stretch")
    with right:
        st.markdown("**Xe buýt đi thẳng (không đổi tuyến)**")
        opts = r["options"]
        m = folium.Map(location=HANOI_CENTER, zoom_start=13, tiles="OpenStreetMap")
        folium.Marker(r["o"], tooltip="Điểm đi", icon=folium.Icon(color="green", icon="play")).add_to(m)
        folium.Marker(r["d"], tooltip="Điểm đến", icon=folium.Icon(color="red", icon="flag")).add_to(m)
        bounds = [r["o"], r["d"]]
        if r["period"] is None:
            st.info("Giờ này ngoài khung có lịch xe buýt trong dữ liệu (khoảng 6:30–20:30).")
        elif opts.empty:
            st.info(f"Không tìm thấy tuyến buýt đi thẳng có trạm cách điểm đi và điểm đến dưới {MAX_WALK_M} m "
                    "(có thể phải đổi tuyến).")
        else:
            bus = load_bus()
            b = opts.iloc[0]
            path = G.route_path(bus, b["route_id"], b["seq_len"], b["seq_xuong"])
            folium.PolyLine(path, color="#eb6834", weight=5, tooltip=f"Tuyến {b['tuyen']}").add_to(m)
            folium.CircleMarker(path[0], radius=6, color="#eb6834", fill=True, tooltip="Trạm lên").add_to(m)
            folium.CircleMarker(path[-1], radius=6, color="#eb6834", fill=True, tooltip="Trạm xuống").add_to(m)
            for a, z in [(r["o"], path[0]), (path[-1], r["d"])]:
                folium.PolyLine([a, z], color="#4A5A60", weight=2, dash_array="4 6", tooltip="Đi bộ").add_to(m)
            bounds += path
            tbl = pd.DataFrame({
                "Tuyến": opts["tuyen"],
                "Đi bộ tới trạm lên (m)": opts["walk_len"].round(-1).astype(int),
                "Đi bộ từ trạm xuống (m)": opts["walk_xuong"].round(-1).astype(int),
                "Số trạm": opts["so_tram"].astype(int),
                "Trên xe (phút)": opts["tren_xe"].round().astype(int),
                "Chuyến cách nhau (phút)": opts["cach_chuyen"].round().astype("Int64"),
                "Tổng ước tính (phút)": opts["tong"].round().astype(int)})
            st.dataframe(tbl, hide_index=True)
            st.caption("Tổng = đi bộ (4,5 km/h, đường chim bay) + chờ trung bình nửa khoảng cách giữa 2 chuyến + thời gian "
                       "trên xe theo lịch. Bản đồ vẽ tuyến nhanh nhất. Nguồn: GTFS Hà Nội (World Bank, lịch năm 2018), "
                       "tuyến và trạm có thể đã thay đổi.")
        m.fit_bounds(bounds, padding=(30, 30))
        st_folium(m, key="u_map_result", height=330, use_container_width=True, returned_objects=[])

    st.markdown(f"**Thời gian đi thường gặp ở quãng đường {r['row']['quang_duong']} (khảo sát UTM-Hanoi)**")
    tt = G.travel_time_for(travel_time_table(), r["row"]["quang_duong"])
    st.dataframe(tt, hide_index=True)
    st.caption("Trung vị thời gian người trả lời khai cho chuyến đi chính (cột travtime), chỉ để tham khảo; không theo "
               "giờ trong ngày. Cột này không đưa vào mô hình vì chỉ biết sau khi đã chọn phương tiện.")

    st.divider()
    st.markdown("#### Giúp hệ thống học thêm")
    if ss.get("u_saved") == r["id"]:
        st.success("Đã lưu chuyến đi của bạn. Cảm ơn bạn! Dữ liệu sẽ được dùng khi huấn luyện lại mô hình.")
        return
    with st.form("u_feedback"):
        actual = st.radio("Bạn đã (hoặc sẽ) đi chuyến này bằng phương tiện gì?", LABELS, horizontal=True,
                          index=LABELS.index(r["final"]))
        agree = st.checkbox("Tôi đồng ý lưu thông tin chuyến đi này (không có họ tên; gồm tọa độ hai điểm, giờ đi và "
                            "các thông tin đã chọn) để huấn luyện lại mô hình.")
        if st.form_submit_button("Lưu", type="primary"):
            if not agree:
                st.warning("Cần đánh dấu đồng ý trước khi lưu.")
            else:
                G.save_user_row({
                    "gio_di": fmt_hour(r["hour"]), "khung_gio": r["peak"] or "Ngoài cao điểm",
                    "diem_di_lat": r["o"][0], "diem_di_lon": r["o"][1], "diem_den_lat": r["d"][0],
                    "diem_den_lon": r["d"][1], "khoang_cach_km": round(r["km"], 3), **r["row"],
                    "goi_y_mo_hinh": r["top"], "xac_suat_mo_hinh": round(r["top_p"], 4), "goi_y_he_thong": r["final"],
                    TARGET: actual})
                ss["u_saved"] = r["id"]
                st.rerun()


# ------------------------------------------------------------------ chế độ Kỹ thuật: tab dữ liệu người dùng

def render_user_data_tab(report, num):
    u = G.load_user_rows()
    valid = u[u[TARGET].isin(LABELS)] if not u.empty else u
    c = st.columns(4)
    c[0].metric("Chuyến đi người dùng đã lưu", num(len(u)))
    c[1].metric("Dòng hợp lệ để huấn luyện", num(len(valid)))
    c[2].metric("Dòng người dùng trong mô hình hiện tại", num(report.get("user_rows", 0)))
    c[3].metric("Mô hình huấn luyện lúc", report.get("trained_at", "14/11/2026"))
    st.caption(f"File: `{os.path.relpath(USER_LOG_PATH, HERE)}`. Mỗi dòng là một chuyến đi người dùng tự nguyện lưu ở chế "
               "độ Người dùng, nhãn là phương tiện thực tế họ chọn. Cột giờ đi chưa đưa vào mô hình (khảo sát gốc không "
               "có), được lưu để dùng về sau khi đủ dữ liệu.")
    if u.empty:
        st.info("Chưa có dữ liệu người dùng. Sang chế độ Người dùng, xin gợi ý rồi bấm Lưu để tạo dữ liệu.")
    else:
        st.dataframe(u.iloc[::-1], hide_index=True)
        st.download_button("Tải file CSV", u.to_csv(index=False).encode("utf-8-sig"), "du_lieu_nguoi_dung.csv",
                           "text/csv")
        dist = valid[TARGET].value_counts().reindex(LABELS, fill_value=0)
        st.caption("Số chuyến theo phương tiện thực tế: " + ", ".join(f"{k} {v}" for k, v in dist.items()))

    st.subheader("Huấn luyện lại mô hình")
    st.markdown("Gộp **dữ liệu khảo sát** với **các dòng người dùng hợp lệ** (chỉ thêm vào tập train); tập test giữ "
                "nguyên để so sánh được với lần trước. Kết quả mới hiện ở tab *So sánh mô hình*.")
    st.warning("Lưu ý: dữ liệu người dùng chưa được kiểm chứng và còn rất ít so với 19.436 dòng train của khảo sát, "
               "nên chưa làm mô hình tốt hơn rõ rệt; có thể lệch so với khảo sát gốc. Số liệu trong báo cáo ứng với "
               "mô hình gốc (chỉ dữ liệu khảo sát).", icon="⚠️")
    c1, c2, _ = st.columns([2, 2, 3])
    if c1.button("Huấn luyện lại", type="primary", disabled=valid.empty, width="stretch"):
        with st.spinner("Đang huấn luyện lại (khoảng 1–3 phút)…"):
            res = subprocess.run([sys.executable, os.path.join(HERE, "train.py"), "--kem-du-lieu-nguoi-dung"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        st.session_state["u_train_log"] = (res.returncode, res.stdout + res.stderr)
        st.cache_resource.clear()
        st.rerun()
    has_orig = os.path.exists(os.path.join(ART_ORIG_DIR, "models.joblib"))
    if c2.button("Khôi phục mô hình gốc", disabled=not has_orig, width="stretch",
                 help="Chép lại mô hình chỉ học từ dữ liệu khảo sát (bản dùng trong báo cáo)."):
        for f in (MODELS_PATH, REPORT_PATH):
            shutil.copy2(os.path.join(ART_ORIG_DIR, os.path.basename(f)), f)
        st.session_state["u_train_log"] = (0, "Đã khôi phục mô hình gốc (chỉ dữ liệu khảo sát).")
        st.cache_resource.clear()
        st.rerun()
    if "u_train_log" in st.session_state:
        code, log = st.session_state["u_train_log"]
        (st.success if code == 0 else st.error)("Hoàn tất." if code == 0 else f"Lỗi (mã {code}).")
        with st.expander("Nhật ký chạy", expanded=code != 0):
            st.code(log[-6000:] or "(trống)")
