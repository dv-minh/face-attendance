# Kỹ thuật nhận diện

## Tổng quan

- Bộ InsightFace `buffalo_l`: SCRFD-10GF phát hiện mặt, ArcFace (backbone IResNet-50) trích vector 512 chiều, rồi so khớp với ảnh mẫu bằng cosine. Mặt nào không đủ ngưỡng thì app không đoán.
- **Nguyên tắc khi không chắc:** báo vắng để sinh viên khiếu nại. Không bao giờ được nhận nhầm A thành B.
- Model tự tải khoảng 280MB vào `~/.insightface` ở lần chạy đầu; chạy ONNX trên CPU bằng `onnxruntime`. Chỉ dùng cho mục đích phi thương mại (điểm danh nội bộ), đúng điều kiện giấy phép của InsightFace.
- Đã đo trên Python 3.13: phát hiện mặt với `det_size` 1280 mất khoảng 1,2 giây mỗi ảnh trên CPU 2 nhân (chưa tính bước nhận dạng từng mặt). Ảnh được xử lý trực tiếp, không chạy ngầm.
- Ảnh đầu vào: ảnh điện thoại chụp từ bục giảng, độ phân giải bất kỳ; sinh viên phải nhìn vào camera.

Pipeline một buổi:

```
ảnh gốc → imdecode (xoay EXIF) → SCRFD (det_size) → căn chỉnh 5 điểm → ArcFace 512D
  → cosine với ô ảnh mẫu → ghép cặp 1–1 trong từng ảnh → gộp các ảnh của buổi → attendance
  mặt dưới MATCH_THRESHOLD → "chưa xác định" → sinh viên đó bị báo vắng và chờ khiếu nại
```

## Các bước đã chốt

| Bước | Kỹ thuật | Lý do |
| --- | --- | --- |
| Chuẩn hóa ảnh | Đọc bằng `cv2.imdecode` với cờ `IMREAD_COLOR` (tự xoay theo EXIF; không dùng `IMREAD_UNCHANGED` vì cờ đó bỏ qua EXIF); đưa ảnh gốc vào nhận diện, không thu nhỏ trước; chỉ nén bản lưu trữ | Điện thoại lưu ảnh nằm ngang kèm cờ xoay EXIF. Đọc sai cách (bỏ qua cờ) thì model nhận ảnh xoay 90° và gần như không bắt được mặt. Đã kiểm tra với OpenCV: cả imread và imdecode đều tự xoay, nên không cần thư viện khác cho bước này. SCRFD tự thu ảnh về `det_size` khi phát hiện, còn ảnh mặt để nhận dạng được cắt từ ảnh đưa vào; vì vậy giữ ảnh gốc thì mặt hàng cuối rõ hơn |
| Phát hiện mặt | SCRFD-10GF; `det_size` cấu hình được, khởi đầu 1280 | `det_size` là tham số quyết định việc sót mặt nhỏ (mặc định của InsightFace là 640). Đo lại tốc độ và số mặt bị sót rồi chỉnh. Ảnh sinh viên tự chụp gửi làm ảnh mẫu dùng `TEMPLATE_DET_SIZE` riêng (khởi đầu 640): đã đo, với 1280 mặt chụp cận chiếm gần hết ảnh không được phát hiện |
| Căn chỉnh | Theo 5 điểm mốc về ảnh 112×112 (`arcface_dst` của InsightFace), tự căn trong `engine.py` bằng `SimilarityTransform.from_estimate` | Vector ổn định khi mặt hơi nghiêng. Không gọi `recognizer.get` của InsightFace vì bản 2.2 (mới nhất) vẫn dùng `.estimate()` đã deprecate ở scikit-image 0.26 (sẽ bỏ ở 2.2), in FutureWarning cho từng mặt. Đã đối chiếu: vector giống hệt đường cũ (cosine ≥ 0.9999998), ảnh mẫu đã lưu vẫn dùng được. Khi InsightFace sửa xong thì có thể bỏ hàm căn riêng |
| Trích đặc trưng | ArcFace IResNet-50 (`w600k_r50`), vector 512 chiều đã chuẩn hóa | Kiến trúc nhận dạng khuôn mặt phổ biến nhất. Paper và code train (`arcface_torch`) công khai, nên sau này nghiên cứu được backbone, hàm loss, hoặc fine-tune |
| So khớp | Cosine similarity; điểm của một sinh viên = điểm cao nhất trong các ô ảnh mẫu đã có (tối đa 3) | ArcFace được train với margin theo góc trên vector đã chuẩn hóa, nên cosine chính là thước đo model được tối ưu cho nó. 3 ảnh từ các góc khác nhau giúp nhận ra tốt hơn |
| Ghép cặp 1–1 | Tham lam: xếp các cặp (mặt, sinh viên) đạt ngưỡng theo điểm giảm dần, nhận cặp nếu cả mặt lẫn sinh viên còn trống | Một sinh viên không bị gán cho hai mặt trong cùng ảnh. Chỉ vài dòng code, không cần scipy |
| Gộp nhiều ảnh | Sinh viên có mặt nếu được nhận ở ít nhất một ảnh. Các mặt chưa xác định ở các ảnh khác nhau mà giống nhau đạt ngưỡng thì chung một `person_key` | Người xuất hiện ở hai ảnh không bị đếm hai lần |
| Chạy lại | Phát hiện lại từ ảnh gốc, kết quả lưu thành một lần chạy mới; so với lần chạy đang dùng để ra bảng khác biệt | Dùng được cả khi đã đổi `det_size` hoặc ngưỡng; lần chạy cũ vẫn giữ nên khiếu nại cũ không mất mặt đã gắn |

## Lưu ý tọa độ và màu

- Ảnh trả về từ `cv2.imdecode(..., IMREAD_COLOR)` đã xoay đúng chiều. Bbox tính theo ảnh *sau khi xoay*, và Plotly phải vẽ trên đúng ảnh đã xoay đó, không vẽ trên bytes gốc.
- Bản lưu trữ là ảnh đã xoay, giữ nguyên độ phân giải, chỉ nén JPEG. Như vậy file lưu không còn cờ EXIF, chạy lại cho bbox khớp với lần đầu.
- Bản hiển thị được thu nhỏ, nên bbox phải nhân theo cùng tỷ lệ khi vẽ.
- OpenCV và InsightFace dùng BGR; Plotly và Streamlit cần RGB.

## Lần chạy, tính lại và chạy lại

- **Xử lý lần đầu (FR-09):** tạo một `recognition_runs` ghi `det_size`, `match_threshold`, rồi gán `sessions.current_run_id` và `applied_at`.
- **Upload thêm ảnh (FR-11):** mặt của ảnh mới ghi vào lần chạy hiện tại, `face_no` đánh tiếp từ số lớn nhất; gộp lại `person_key` và tính lại kết quả tự động của buổi.
- **Xóa ảnh (FR-12):** không phát hiện lại và không tạo lần chạy mới. Bỏ các mặt thuộc ảnh có `deleted_at`, rồi tính lại từ các mặt đã lưu của những ảnh còn lại. Giữ nguyên `face_no` (chấp nhận số bị khuyết) để sinh viên không bị rối số.
- **Chạy lại (FR-16):** chỉ dùng các ảnh chưa xóa; kết quả là lần chạy mới với `applied_at` trống, `face_no` đánh lại từ 1 theo thứ tự ảnh. Áp dụng thì cập nhật `current_run_id` và `applied_at`, rồi tính lại như trên (lý do lịch sử "Áp dụng chạy lại"); hủy thì không đổi gì (lần chạy chưa áp dụng vẫn nằm trong CSDL cùng ảnh mặt cắt). Không áp dụng được nếu có ảnh upload sau thời điểm chạy lại, vì lần chạy đó thiếu mặt của ảnh mới. Khiếu nại đang chờ vẫn trỏ tới mặt của lần chạy cũ (ảnh mặt cắt vẫn còn), nên admin vẫn duyệt được.
- Mọi lần tính lại chỉ cập nhật bản ghi `attendance` có source auto; bản ghi source claim và manual giữ nguyên.
- **Cách đếm cho FR-10** (suy ra từ yêu cầu): số khuôn mặt = số sinh viên nhận ra + số `person_key` chưa xác định. Số mặt chưa xác định = số `person_key` chưa xác định.

## Ba ngưỡng trong config.py

Mỗi ngưỡng hiệu chỉnh riêng trên bộ ảnh thử, rồi chỉnh lại khi có ảnh lớp thật.

| Ngưỡng | Dùng để | Cách chọn |
| --- | --- | --- |
| `MATCH_THRESHOLD` | Nhận một mặt trong ảnh lớp là một sinh viên | Cân giữa nhận nhầm và số người nhận ra: tăng thì ít nhầm hơn nhưng sót nhiều hơn (số đo ở `docs/testing.md` § Kết quả đo). Đang 0.45 |
| `TEMPLATE_SIMILARITY_WARN` | Báo cho admin khi ảnh mẫu mới (FR-08), mặt trong khiếu nại (FR-15) hoặc mặt định gán vào ô từ ảnh lớp (FR-05) không giống ô ảnh mẫu nào đang có | Chỉ để cảnh báo, không tự chặn. Đang 0.35 |
| `GROUP_THRESHOLD` | Gộp các mặt chưa xác định giữa các ảnh của cùng buổi | Hai ảnh chụp cùng lúc nên cùng người thường rất giống nhau; chọn sao cho không gộp nhầm hai người. Đang 0.50 |

## Chỉ thêm khi kiểm thử cho thấy lỗi

| Kỹ thuật | Thêm khi |
| --- | --- |
| Cắt ảnh thành ô chồng lấn (tiling) | Đã tăng `det_size` mà vẫn sót mặt ở hàng cuối |
| Lọc chất lượng mặt (quá nhỏ, quá mờ) | Có nhận nhầm xuất phát từ mặt kém chất lượng |
| Hai ngưỡng và gợi ý 3 tên gần nhất | Duyệt khiếu nại tốn quá nhiều thời gian |
| Xử lý ngầm (background job) | Đo thực tế thấy quá 30 giây mỗi ảnh |
| Đổi phần nhận dạng sang AdaFace (cùng backbone IResNet) | Nhận dạng kém với mặt xa hoặc mờ dù ảnh mẫu đã tốt |
