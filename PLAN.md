# Kế hoạch V1

Làm tuần tự theo Phase; nếu thiếu thời gian, các Phase đã xong vẫn dùng được độc lập. Tên section ở dòng "Đọc" là tiêu đề trong file `docs/`.

## Phase 1 – Nền móng
- [ ] Hoàn thành · FR-01
- File: `core/config.py`, `core/storage.py`, `core/db/models.py` (đủ 11 bảng ngay từ đầu), `core/db/session.py`, `core/recognition/imaging.py`, `core/recognition/engine.py`, `core/recognition/matching.py`, `ui/auth.py`, `app.py` (khung + `st.navigation`), `README.md` (môi trường conda, cách chạy), `tests/test_matching.py`.
- Đọc: `docs/data-model.md` (toàn bộ); `docs/recognition.md` (toàn bộ, trừ § Chỉ thêm khi kiểm thử cho thấy lỗi); `docs/features.md` § Vai trò và đăng nhập, § Lưu ý giao diện Streamlit, § Phase 1.

## Phase 2 – Lớp & Điểm danh
- [ ] Hoàn thành · FR-02, FR-03, FR-09, FR-10, FR-11, FR-12 (trừ phần khiếu nại), FR-17 (phần điểm danh), FR-18
- File: `core/services/classes.py`, `core/services/attendance.py` (xử lý buổi, upload thêm, xóa ảnh, sửa tay; chưa có chạy lại), `ui/components.py` (chọn lớp, chọn SV, ảnh có khung + tooltip Plotly), `ui/pages/classes.py`, `ui/pages/take_attendance.py`, `app.py` (đăng ký trang), `tests/conftest.py` (engine giả, CSDL tạm), `tests/test_attendance.py`.
- Đọc: `docs/features.md` § Lưu ý giao diện Streamlit, § Xuyên suốt, § Phase 2, § Luồng sử dụng (Khởi tạo lớp, Điểm danh), § Giả định; `docs/data-model.md` (toàn bộ); `docs/recognition.md` (toàn bộ, trừ § Chỉ thêm khi kiểm thử cho thấy lỗi).

## Phase 3 – Ảnh mẫu
- [ ] Hoàn thành · FR-04, FR-05, FR-06, FR-07, FR-08, FR-17 (phần ảnh mẫu)
- File: `core/services/templates.py`, `ui/pages/templates.py`, `ui/pages/profile.py`, `app.py` (đăng ký trang), `tests/test_templates.py`.
- Đọc: `docs/features.md` § Lưu ý giao diện Streamlit, § Xuyên suốt, § Phase 3, § Luồng sử dụng (Ảnh mẫu); `docs/data-model.md` (toàn bộ); `docs/recognition.md` § Lưu ý tọa độ và màu, § Ba ngưỡng trong config.py.

## Phase 4 – Tra cứu & Khiếu nại
- [ ] Hoàn thành · FR-13, FR-14, FR-15, phần còn lại của FR-12, FR-17 (duyệt khiếu nại, dùng làm ảnh mẫu)
- File: `core/services/claims.py`, `core/services/attendance.py` (FR-12: hủy khiếu nại khi xóa ảnh), `ui/pages/sessions.py`, `ui/pages/claims.py`, `app.py` (đăng ký trang), `tests/test_claims.py`, `tests/test_attendance.py` (bổ sung ca xóa ảnh có khiếu nại).
- Đọc: `docs/features.md` § Lưu ý giao diện Streamlit, § Xuyên suốt, § Phase 4, § Luồng sử dụng (Khiếu nại), § Giả định; `docs/data-model.md` (toàn bộ).

## Phase 5 – Chạy lại & Diff
- [ ] Hoàn thành · FR-16, FR-17 (áp dụng chạy lại)
- File: `core/services/attendance.py` (chạy lại, so khác biệt, áp dụng), `ui/pages/take_attendance.py` (nút chạy lại, bảng khác biệt, áp dụng/hủy), `tests/test_attendance.py` (bổ sung ca chạy lại).
- Đọc: `docs/features.md` § Lưu ý giao diện Streamlit, § Xuyên suốt, § Phase 5, § Luồng sử dụng (Chạy lại); `docs/recognition.md` § Lưu ý tọa độ và màu, § Lần chạy, tính lại và chạy lại; `docs/data-model.md` (toàn bộ).

## Phase 6 – Hiệu chỉnh ngưỡng & Nghiệm thu
- [ ] Hoàn thành · không có FR mới
- File: `core/config.py` (3 ngưỡng, `det_size`); chỉ sửa `core/recognition/*` nếu đo thấy lỗi thuộc bảng "Chỉ thêm khi"; `docs/testing.md` (tick checklist, thêm mục Kết quả đo).
- Đọc: `docs/testing.md` (toàn bộ); `docs/recognition.md` § Ba ngưỡng trong config.py, § Chỉ thêm khi kiểm thử cho thấy lỗi.
