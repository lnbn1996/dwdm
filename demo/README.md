# Demo web – Hệ thống dự đoán lựa chọn phương tiện di chuyển của người dân đô thị dựa vào kỹ thuật phân lớp

> **Bản demo chính thức của nhóm** dùng để báo cáo (từ 14/11/2026).
>
> **Hai chế độ (từ 16/12/2026, hướng A):** công tắc (switch) ở góc phải thanh tiêu đề, hai bên có nhãn kèm icon 👤 Người dùng / 🛠️ Kỹ thuật (tắt = Người dùng, bật = Kỹ thuật).
> - **Người dùng** (mặc định): gợi ý phương tiện cho một chuyến đi. Chọn điểm đi / điểm đến trên bản đồ OpenStreetMap (hoặc chọn nhanh địa điểm quen thuộc), giờ xuất phát, mục đích và thông tin bản thân. Kết quả gồm: dự đoán của mô hình (Random Forest), lời khuyên theo giờ cao điểm (**luật do nhóm quy ước**, không phải kết quả khai phá dữ liệu), gợi ý cuối, các tuyến xe buýt đi thẳng (GTFS Hà Nội) và thời gian đi thường gặp trong khảo sát. Người dùng có thể lưu phương tiện thực tế đã đi (cần đánh dấu đồng ý) vào `data/du_lieu_nguoi_dung.csv`.
> - **Kỹ thuật**: 6 tab như trước + tab "Dữ liệu người dùng" (xem dữ liệu đã lưu, tải CSV, nút **Huấn luyện lại** và **Khôi phục mô hình gốc**).
>
> Giao diện: thanh tiêu đề cố định; thanh tab dính ngay dưới (tab đang chọn tô màu teal); thứ tự tab: Dự đoán phương tiện · So sánh mô hình · Dữ liệu gốc · Làm sạch & chọn cột · Khám phá dữ liệu · Phương tiện thay thế khi cấm xe máy · Dữ liệu người dùng; footer gọn ghi môn học, lớp, nhóm, danh sách thành viên và nguồn dữ liệu. Tông màu xanh lục đậm (teal), đặt ở `.streamlit/config.toml` (một bản ở `D:\CaoHoc\DWDM`, một bản giống hệt ở `assignment\w1`) và trong CSS đầu `app.py` (`PRIMARY`, `PRIMARY_DARK`). Thông tin nhóm khai báo trong `common.py` (`COURSE`, `CLASS_NAME`, `GROUP_NAME`, `MEMBERS`).

## Hướng nghiên cứu và phạm vi dữ liệu

- **Hướng nghiên cứu:** dự đoán lựa chọn phương tiện di chuyển của người đô thị bằng các kỹ thuật phân lớp.
- **Dữ liệu thực nghiệm:** khảo sát người dân Hà Nội năm 2021 (dự án UTM-Hanoi).
    - 26.106 người trả lời, do Tổng cục Thống kê thực hiện qua điện thoại.
    - Theo bài báo, mẫu lấy ngẫu nhiên 2,5% số hộ ở 4 quận trung tâm: Hoàn Kiếm, Ba Đình, Hai Bà Trưng, Đống Đa.
    - Kết quả mô hình vì vậy phản ánh bối cảnh nội đô Hà Nội. Muốn áp dụng cho đô thị khác thì giữ nguyên quy trình nhưng phải huấn luyện lại bằng dữ liệu địa phương.
- **File:** `data/hn_survey_26k.csv`, bản gốc tải từ OSF, gồm 26.106 dòng × 56 cột.

## Nguồn dữ liệu (trích dẫn)

1. Kieu, M., Comber, A., Nguyen Thi Thuy, H., Bui Quang, T., Phe Hoang Huu, & Malleson, N. (2024). An open dataset on individual perceptions of transport policies. *Scientific Data*, 11, 104. https://doi.org/10.1038/s41597-024-02950-9
2. Dự án UTM-Hanoi (2023). *UTM-Hanoi* [bộ dữ liệu, file `hn_survey_26k.csv`]. Open Science Framework. https://doi.org/10.17605/OSF.IO/497US. Giấy phép CC BY 4.0, truy cập ngày 01/11/2026.

3. *(Dữ liệu phụ, chỉ cho chế độ Người dùng, không dùng để huấn luyện)* World Bank (2020). *GTFS – Hanoi, Vietnam* (morning, midday, afternoon), lịch năm 2018 do Arup lập: 112 tuyến, 7.670 trạm. https://datacatalog.worldbank.org/search/dataset/0038236. Giấy phép CC BY 4.0, truy cập ngày 16/12/2026. File: `data/gtfs/hanoi_gtfs_am.zip`, `_md.zip`, `_pm.zip`. Lưu ý: tên trạm chỉ là mã, thời gian chạy và tần suất gần như giống nhau ở 3 khung giờ (lịch kế hoạch, không phản ánh kẹt xe).

Nội dung nguồn ở trên được khai báo một lần trong `common.py` (`DATA_SCOPE`, `CITATIONS`, `SOURCE_SHORT`) và hiển thị ở tab "Dữ liệu gốc" cùng chân trang của demo.

**Không dùng bản Kaggle "Vehicle at Ha Noi"**, vì bản đó:
- thiếu 516 dòng;
- có thêm một dòng tổng ở cuối file;
- có cột `OD_dist_km` bị nhân nhầm 1,609. Thực ra `OD_dist` ở bản gốc đã là km đường chim bay.

## Bài toán

- **Nhãn:** phương tiện của chuyến đi chính, gộp thành 5 lớp: Xe máy / Ô tô / Xe đạp hoặc xe điện / Đi bộ / Công cộng + taxi (bus, taxi, tàu điện).
- **12 feature:** tuổi, giới tính, nghề nghiệp, mục đích chuyến đi, quãng đường (chia 5 mức), số chuyến mỗi tuần, số ô tô / xe máy / xe đạp + xe điện của hộ, loại nhà ở, tình trạng cư trú, hình thức sở hữu nhà. Nhãn tiếng Việt của 3 cột nhà ở là diễn giải tạm, cần đối chiếu từ điển dữ liệu.
- **kNN:** `weights="distance"`, k=5 (chốt 14/11/2026). Decision Tree và Random Forest dùng tham số mặc định của demo.

## Chạy

Từ thư mục gốc `D:\CaoHoc\DWDM`:

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python.exe assignment\w1\demo\train.py          # ~20 giây, tạo artifacts/models.joblib, report.json
.venv\Scripts\python.exe assignment\w1\demo\prepare_gtfs.py   # vài giây, tạo artifacts/bus.joblib (xe buýt)
.venv\Scripts\streamlit.exe run assignment\w1\demo\app.py      # mở http://localhost:8501
```

Hoặc từ `assignment\w1` (đã kích hoạt `.venv`): `streamlit run demo\app.py`. Bản đồ cần máy có Internet (tải nền OpenStreetMap). Thư viện thêm cho chế độ Người dùng: `folium`, `streamlit-folium` (đã ghi trong `requirements.txt`).

Huấn luyện lại có kèm dữ liệu người dùng (giống nút trên web): `train.py --kem-du-lieu-nguoi-dung`. Dữ liệu người dùng chỉ thêm vào tập train, tập test giữ nguyên. Lần đầu làm việc này, mô hình gốc được sao lưu vào `artifacts/goc_chi_khao_sat/`.

## Cấu trúc

| File | Vai trò |
| --- | --- |
| `common.py` | Tên đề tài, phạm vi dữ liệu và trích dẫn (cả `CITATION_BUS`); khung giờ cao điểm `PEAKS` (quy ước của nhóm), địa điểm chọn nhanh `PLACES`, hàm `haversine_km`, `dist_band`; bảng Việt hoá giá trị; nhóm nhãn (`GROUP`); danh sách cột lộ nhãn (`LEAK`); hàm `clean()` (bỏ trùng, bỏ quãng đường bất thường, tạo feature) và hai bộ tiền xử lý (`make_preprocessor` cho cây, `make_knn_preprocessor` có chuẩn hóa MinMax cho kNN) |
| `train.py` | EDA dữ liệu gốc → làm sạch → chia train/test 80/20 → kNN (k=5, weights="distance"), Decision Tree, Random Forest → chọn bằng CV macro-F1 trên train → đánh giá trên test → thí nghiệm rò rỉ nhãn → lưu `artifacts/` |
| `app.py` | Streamlit: thanh tiêu đề + nút chọn chế độ; chế độ Kỹ thuật gồm 7 tab (xem thứ tự ở đầu file này) |
| `user_mode.py` | Giao diện chế độ Người dùng (bản đồ, form, kết quả, lưu phản hồi) và tab "Dữ liệu người dùng" |
| `goi_y.py` | Logic gợi ý, tách khỏi giao diện: tìm tuyến buýt đi thẳng, bảng thời gian đi tham khảo, luật giờ cao điểm (`advise`), lưu / đọc dữ liệu người dùng |
| `prepare_gtfs.py` | Đọc 3 file GTFS → `artifacts/bus.joblib` (trạm theo tuyến-chiều, thời gian từ đầu tuyến, khoảng cách giữa 2 chuyến) |

## Kết quả lần chạy 14/11/2026

5 nhãn, 12 feature; tập test gồm 4.860 chuyến.

| Mô hình | CV macro-F1 (train) | Accuracy | Macro-F1 |
| --- | --- | --- | --- |
| Random Forest | 0,591 | 0,838 | 0,612 |
| kNN (`distance`, k=5) | 0,582 | 0,804 | 0,594 |
| Decision Tree | 0,567 | 0,801 | 0,590 |
| Luôn đoán xe máy | — | 0,570 | 0,145 |

Các lần chạy cũ (4 nhãn, 9 feature) không so trực tiếp được vì khác số nhãn. Nếu thêm các cột lộ nhãn (thời gian/tốc độ, lý do chọn, tần suất dùng xe), accuracy tăng giả lên 0,860–0,874.

Số đo thử với 9 / 12 / 13 feature và nhiều giá trị k nằm ở `../ai_notes/` (`so_sanh_5nhan_ketqua.json`, `chon_k_ketqua.json`).

## Các demo cũ

- `../../_bk/w0/demo_luong/`: đề tài mức lương.
- `../../_bk/w0/demo_coupon/`: đề tài Coupon.
