# Kiểm thử và nghiệm thu

## Tiêu chí nghiệm thu V1

V1 được nghiệm thu khi chạy đủ các trường hợp trong checklist dưới đây trên ảnh nhóm lấy từ mạng, với 0 trường hợp nhận nhầm người và dưới 30 giây mỗi ảnh trên CPU, không cần GPU.

## Nguyên tắc dữ liệu thử

Đăng ký bằng ảnh A, kiểm tra bằng ảnh B của cùng nhóm người, chụp ở lần khác. Nếu đăng ký và kiểm tra trên cùng một ảnh, kết quả sẽ đúng ảo. Ảnh mạng chỉ dùng thử nội bộ.

## Chỉ số ghi lại mỗi lần thử

- Thời gian xử lý mỗi ảnh.
- Số mặt phát hiện so với số mặt đếm tay.
- Số người nhận ra so với số người đã đăng ký có trong ảnh.
- Số trường hợp nhận nhầm người.

## Checklist nghiệm thu V1

Thẻ (P*n*) là Phase làm ra tính năng; tick ở Phase 6.

- [x] (P1) Đăng nhập sai mật khẩu bị từ chối; khi chưa đăng nhập không thấy trang admin
- [x] (P3) Admin lấp ô từ ảnh lớp: mỗi mặt được gán đúng sinh viên và đúng ô
- [x] (P3) Sinh viên gửi ảnh có 0 hoặc 2 mặt bị từ chối ngay; ảnh hợp lệ vào hàng chờ duyệt; gửi lại cho cùng ô thì yêu cầu cũ bị thay
- [x] (P3) Duyệt yêu cầu ảnh: ô được thay, ảnh cũ còn trong lịch sử; ảnh của người khác hiện cảnh báo độ giống thấp
- [x] (P1) Ảnh điện thoại bị xoay theo EXIF vẫn phát hiện được mặt
- [x] (P6) Ảnh đông người chụp xa: ghi lại số mặt bị sót với `det_size` 640 và 1280 để chọn cấu hình
- [ ] (P2) Hai ảnh cùng buổi có người xuất hiện ở cả hai: số khuôn mặt không bị đếm trùng; số mặt đánh liên tục qua các ảnh
- [x] (P2) Người chưa có ảnh mẫu nằm trong mục chưa xác định, không bị gán tên người khác
- [x] (P2, P4) Xóa ảnh upload nhầm (ảnh buổi khác của cùng lớp): người chỉ có trong ảnh đó quay về vắng; khiếu nại đang chờ vào mặt của ảnh đó bị hủy
- [x] (P4) Khiếu nại được duyệt: điểm danh cập nhật, có bản ghi lịch sử; khiếu nại khác vào cùng mặt tự bị từ chối; khiếu nại chỉ có ghi chú vẫn duyệt được
- [x] (P5) Bổ sung ảnh mẫu rồi chạy lại một buổi cũ: bảng khác biệt đúng; hủy thì không đổi gì; áp dụng thì cập nhật, trạng thái từ khiếu nại giữ nguyên
- [x] (P2, P5) Hộp xác nhận trước khi xử lý hiện đúng lớp, ngày, số ảnh; bấm hủy thì không ảnh nào được lưu. Admin sửa tay trạng thái: có bản ghi lịch sử, xóa ảnh và chạy lại không ghi đè
- [x] (P6) Toàn bộ luồng chạy được trên trình duyệt điện thoại; ảnh kết quả không có chữ, chạm vào khung hiện đúng số mặt và tên
- [x] (mọi Phase) `pytest` và `ruff check .` chạy sạch

## Kết quả đo

### Lần 1 – bộ ảnh lớp học trên Roboflow (12/2026)

**Bộ thử:** "face-recognition-in-classroom" v10 (Roboflow Universe, CC BY 4.0), đặt ở `data/sample/` (không commit), nhãn YOLO theo tên từng người. 40 người, ảnh camera cố định 1280×720, chụp 3 ngày 21/03, 22/03 và 30/04/2024 (ngày 30/04 khác đồng phục). 207 ảnh nhưng chỉ 89 ảnh gốc, còn lại là bản augment của Roboflow nên bỏ. Mặt rất nhỏ: cạnh ngắn trung vị 22 px (p75 là 29 px), khó hơn ảnh điện thoại thật.

**Cách đo:** script tạm ngoài repo, gọi thẳng `FaceEngine` và `matching.py` của app. Đăng ký bằng ảnh một ngày (mỗi người 3 ô, lấy 3 mặt lớn nhất, như admin chọn ảnh rõ nhất), kiểm tra trên ảnh của hai ngày còn lại; lần lượt cả 3 ngày, cộng dồn. Mặt ghép với nhãn theo IoU ≥ 0.3. Có 20/3208 nhãn (0,6%) bị gắn nhầm tên trong bộ dữ liệu (cùng một khuôn mặt mang hai nhãn ở hai ảnh liền nhau), phát hiện vì giống trung tâm nhãn khác hơn hẳn nhãn của chính nó trong cùng ngày; các mặt này loại khỏi phép đo.

**Thời gian:** 0,8 s mỗi ảnh (phát hiện + trích vector ~40 mặt, CPU), ảnh 4000×2668 cũng dưới 1 s, xa mức 30 s; chưa cần xử lý ngầm.

**`det_size`:** 640 sót 56/3214 mặt có nhãn (0,66 s/ảnh), 1280 sót 6/3214 (0,79 s/ảnh). Giữ 1280.

**`MATCH_THRESHOLD`:**

| Ngưỡng | Nhận ra người có mặt | Nhận nhầm người |
| --- | --- | --- |
| 0.40 | 4673/5791 (80,7%) | 23 |
| 0.45 | 4192/5791 (72,4%) | 6 |
| 0.50 | 3618/5791 (62,5%) | 1 |

- Các ca nhận nhầm đều là mặt nhỏ, mờ ở hàng sau (điểm 0.46–0.57).
- Ảnh mẫu quyết định nhiều: lấy ô ngẫu nhiên thay vì 3 mặt lớn nhất thì ở 0.45 nhận nhầm tăng từ 6 lên 35. Lấp ô bằng mặt rõ, to nhất có thể.
- Lọc bỏ mặt nhỏ (cạnh < 25 px) thì hết nhầm nhưng chỉ còn nhận ra ~40%, vì bộ này gần như toàn mặt nhỏ; chưa thêm lọc chất lượng.
- **Quyết định:** giữ 0.45, ưu tiên nhận ra nhiều người (6 ca nhầm trên khoảng 4.200 lần nhận, toàn mặt rất nhỏ). Lưu ý: ca nhận nhầm làm người vắng được tính có mặt, người đó không tự khiếu nại, nên admin cần xem lại các mặt nhỏ, mờ trên ảnh kết quả. Chưa đạt tiêu chí 0 ca nhầm trên bộ này. Đo lại trên ảnh lớp thật chụp bằng điện thoại; nếu vẫn có nhận nhầm thì nâng lên 0.50 hoặc thêm lọc chất lượng mặt.

**`GROUP_THRESHOLD`** (cặp ảnh liền nhau cùng ngày, 920 cặp mặt cùng người): từ 0.45 trở lên không gộp nhầm ca nào; ở 0.50 gộp đúng 789/920 (86%). Khác người giống nhất 0.52. Giữ 0.50.

**`TEMPLATE_SIMILARITY_WARN`** (mặt ngày khác so với ô cũ của chính người đó): p5 là 0.35, thấp nhất 0.15; người khác giống nhất 0.52. Ở 0.35 khoảng 5% ảnh đúng người vẫn bị cảnh báo; chỉ là cảnh báo nên giữ 0.35.

### Kiểm checklist trên trình duyệt (12/2026)

Chạy app ở máy với CSDL thử riêng (không đụng `data/`), lớp 40 sinh viên lấy từ bộ ảnh trên; trang kiểm ở cỡ 1024×768 và điện thoại 375×812. Mọi mục đã tick đều đạt; ghi chú:

- **Đếm trùng (chưa tick):** ảnh 1 và 2 cùng buổi (mỗi ảnh 40 mặt, cùng ~40 người): số mặt đánh liên tục 1–80; người nhận ra không bị đếm hai lần (26 người, 0 nhận nhầm), nhưng mặt chưa xác định chỉ gộp được một phần: 25 nhóm "chưa xác định" trong khi thực tế còn khoảng 14 người, nên tổng "51 khuôn mặt" cao hơn sĩ số thật. Mặt quá nhỏ, mờ nên hai ảnh của cùng người dưới `GROUP_THRESHOLD` 0.50.
- Ảnh mẫu sinh viên tự gửi của chính sinh viên đó vẫn bị cảnh báo (độ giống 0.30, mặt gốc rất nhỏ); ảnh người khác 0.14. Cảnh báo chưa phân biệt rõ trên bộ ảnh này.
- Giao diện: ở trang Ảnh mẫu → Duyệt yêu cầu (màn hình rộng có thanh bên), "Ảnh mới" và "Ảnh hiện tại" chồng lên nhau và hộp cảnh báo đè lên ảnh (ảnh rộng cố định 160 px trong cột hẹp); trên điện thoại hiển thị đúng. Trên điện thoại có khoảng trắng lớn bên dưới ảnh kết quả ở trang Điểm danh.
- Tải lại trang thì phải đăng nhập lại (đăng nhập giữ trong phiên trình duyệt). Rời trang Điểm danh rồi quay lại thì ô Buổi học về "Buổi mới".
- Lần chạy lại bị hủy vẫn để lại một dòng `recognition_runs` chưa áp dụng (kèm mặt và ảnh cắt) trong CSDL; kết quả buổi không đổi.
- Khiếu nại đang chờ vào mặt của ảnh bị xóa chuyển sang "cancelled" kèm lý do; hộp xác nhận xóa ảnh chưa nói trước điều này.

