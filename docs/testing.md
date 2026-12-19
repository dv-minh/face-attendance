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

- [ ] (P1) Đăng nhập sai mật khẩu bị từ chối; khi chưa đăng nhập không thấy trang admin
- [ ] (P3) Admin lấp ô từ ảnh lớp: mỗi mặt được gán đúng sinh viên và đúng ô
- [ ] (P3) Sinh viên gửi ảnh có 0 hoặc 2 mặt bị từ chối ngay; ảnh hợp lệ vào hàng chờ duyệt; gửi lại cho cùng ô thì yêu cầu cũ bị thay
- [ ] (P3) Duyệt yêu cầu ảnh: ô được thay, ảnh cũ còn trong lịch sử; ảnh của người khác hiện cảnh báo độ giống thấp
- [ ] (P1) Ảnh điện thoại bị xoay theo EXIF vẫn phát hiện được mặt
- [ ] (P6) Ảnh đông người chụp xa: ghi lại số mặt bị sót với `det_size` 640 và 1280 để chọn cấu hình
- [ ] (P2) Hai ảnh cùng buổi có người xuất hiện ở cả hai: số khuôn mặt không bị đếm trùng; số mặt đánh liên tục qua các ảnh
- [ ] (P2) Người chưa có ảnh mẫu nằm trong mục chưa xác định, không bị gán tên người khác
- [ ] (P2, P4) Xóa ảnh upload nhầm (ảnh buổi khác của cùng lớp): người chỉ có trong ảnh đó quay về vắng; khiếu nại đang chờ vào mặt của ảnh đó bị hủy
- [ ] (P4) Khiếu nại được duyệt: điểm danh cập nhật, có bản ghi lịch sử; khiếu nại khác vào cùng mặt tự bị từ chối; khiếu nại chỉ có ghi chú vẫn duyệt được
- [ ] (P5) Bổ sung ảnh mẫu rồi chạy lại một buổi cũ: bảng khác biệt đúng; hủy thì không đổi gì; áp dụng thì cập nhật, trạng thái từ khiếu nại giữ nguyên
- [ ] (P2, P5) Hộp xác nhận trước khi xử lý hiện đúng lớp, ngày, số ảnh; bấm hủy thì không ảnh nào được lưu. Admin sửa tay trạng thái: có bản ghi lịch sử, xóa ảnh và chạy lại không ghi đè
- [ ] (P6) Toàn bộ luồng chạy được trên trình duyệt điện thoại; ảnh kết quả không có chữ, chạm vào khung hiện đúng số mặt và tên
- [ ] (mọi Phase) `pytest` và `ruff check .` chạy sạch
