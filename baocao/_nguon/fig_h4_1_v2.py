# -*- coding: utf-8 -*-
"""Hình 4.1 (bản 16/12/2026, hướng A): kiến trúc hệ thống có hai chế độ, dữ liệu xe buýt và vòng huấn luyện lại.
Chạy (từ D:\\CaoHoc\\DWDM):
    .venv\\Scripts\\python.exe assignment\\w1\\baocao\\_nguon\\fig_h4_1_v2.py assignment\\w1\\baocao\\_nguon\\fig
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = sys.argv[1]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
TEAL, BG, ORANGE, BG2, GRAY = "#0F766E", "#E3EFED", "#C2531F", "#FBE9DF", "#3E4C52"

fig, ax = plt.subplots(figsize=(7.4, 4.1))
ax.axis("off"); ax.set_xlim(0, 10.4); ax.set_ylim(0, 5.6)


def box(x, y, w, h, text, fc=BG, ec=TEAL, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05", fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=8.3, weight="bold" if bold else "normal")


def arrow(a, b, color=TEAL, style="-|>", ls="-", rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=11, color=color, lw=1.3, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}"))


# Hàng trên: dữ liệu khảo sát -> huấn luyện -> mô hình
box(0.1, 3.85, 2.1, 1.1, "Dữ liệu khảo sát\nUTM-Hanoi\nhn_survey_26k.csv")
box(2.75, 3.85, 2.1, 1.1, "train.py\nlàm sạch, huấn luyện,\nđánh giá 3 mô hình")
box(5.4, 3.85, 1.9, 1.1, "artifacts/\nmodels.joblib\nreport.json")
# Hàng dưới: dữ liệu xe buýt -> chuẩn bị -> bus.joblib
box(0.1, 1.55, 2.1, 1.1, "Lịch xe buýt Hà Nội\nGTFS (World Bank)\n3 file am/md/pm", fc=BG2, ec=ORANGE)
box(2.75, 1.55, 2.1, 1.1, "prepare_gtfs.py\ngom trạm, thời gian,\ntần suất chuyến", fc=BG2, ec=ORANGE)
box(5.4, 1.55, 1.9, 1.1, "artifacts/\nbus.joblib", fc=BG2, ec=ORANGE)
# Web
box(7.85, 1.3, 2.45, 3.9, "", fc="#FFFFFF", ec=TEAL)
ax.text(9.075, 4.95, "app.py (Streamlit)", ha="center", fontsize=8.8, weight="bold")
box(8.0, 3.35, 2.15, 1.3, "Chế độ Kỹ thuật\n7 tab: dự đoán, so sánh\nmô hình, dữ liệu,\nhuấn luyện lại")
box(8.0, 1.5, 2.15, 1.6, "Chế độ Người dùng\nbản đồ OpenStreetMap,\nmô hình + luật giờ\ncao điểm + xe buýt\n(user_mode.py, goi_y.py)")

arrow((2.2, 4.4), (2.75, 4.4)); arrow((4.85, 4.4), (5.4, 4.4)); arrow((7.3, 4.4), (8.0, 4.0))
arrow((7.3, 4.2), (8.0, 2.6))
arrow((2.2, 2.1), (2.75, 2.1), ORANGE); arrow((4.85, 2.1), (5.4, 2.1), ORANGE); arrow((7.3, 2.1), (8.0, 2.1), ORANGE)

# Vòng huấn luyện lại: người dùng lưu chuyến đi -> CSV -> train.py --kem-du-lieu-nguoi-dung
box(4.2, 0.1, 3.1, 0.85, "data/du_lieu_nguoi_dung.csv\nchuyến đi + phương tiện thực tế", fc="#F4F6F6", ec=GRAY)
arrow((9.0, 1.5), (7.3, 0.55), GRAY, ls="--")
ax.text(8.55, 0.75, "người dùng lưu\nchuyến đi", ha="left", fontsize=7.6, color=GRAY, style="italic")
# Đi vòng qua khe giữa cột 1 và cột 2 (x = 2.475) rồi lên đáy ô train.py, không cắt qua ô nào
ax.plot([4.2, 2.475, 2.475, 3.1], [0.52, 0.52, 3.45, 3.45], color=GRAY, lw=1.3, ls="--")
arrow((3.1, 3.45), (3.1, 3.85), GRAY)
ax.text(2.35, 0.72, "nút Huấn luyện lại\n(chỉ thêm vào tập train)", ha="right", fontsize=7.6, color=GRAY,
        style="italic")
ax.text(5.2, 5.35, "common.py: hằng số, ánh xạ giá trị, clean(), bộ tiền xử lý, khung giờ cao điểm (dùng chung)",
        ha="center", fontsize=7.8, color=GRAY)

fig.tight_layout()
fig.savefig(f"{OUT}/h4_1_v2.png", dpi=170)
print("ok", f"{OUT}/h4_1_v2.png")
