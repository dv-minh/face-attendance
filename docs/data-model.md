# Mô hình dữ liệu

## Quy ước chung

- CSDL có 11 bảng, tạo đủ ngay từ Phase 1: không có công cụ migration, và `create_all` không sửa được bảng đã tồn tại.
- Ảnh lưu thành file; các cột `*_key` chỉ chứa đường dẫn tương đối, không lưu đường dẫn tuyệt đối.
- `embedding` là BLOB 2048 byte (512 số float32). Ghi bằng `vec.astype(np.float32).tobytes()`, đọc bằng `np.frombuffer(blob, dtype=np.float32)`. Phép tính numpy có thể đẩy lên float64 (4096 byte) mà không báo lỗi, nên luôn ép kiểu trước khi ghi.
- Khung mặt lưu thành 4 cột số nguyên x1, y1, x2, y2 theo tọa độ ảnh gốc (đã xoay theo EXIF, xem `docs/recognition.md` § Lưu ý tọa độ và màu).
- Ảnh bị xóa chỉ được đánh dấu (`photos.deleted_at`), không xóa bản ghi, nên không có liên kết nào bị treo.

## Các bảng

| Bảng | Trường chính | Ràng buộc, ghi chú |
| --- | --- | --- |
| `classes` | id, name, course\_code, semester, created\_at |  |
| `students` | id, class\_id, student\_code, full\_name | Không trùng (class\_id, student\_code). Chỉ xóa được khi chưa có dữ liệu liên kết |
| `face_templates` | id, student\_id, slot, embedding, image\_key, source, is\_active, created\_at | slot: 1–3. source: class\_photo, student\_request hoặc claim. Mỗi (student\_id, slot) chỉ có 1 bản is\_active; bản bị thay vẫn giữ |
| `template_requests` | id, student\_id, slot, image\_key, embedding, status, created\_at, reviewed\_at | status: pending, approved, rejected hoặc superseded (bị yêu cầu mới hơn thay). Mỗi (student\_id, slot) chỉ có 1 yêu cầu pending |
| `sessions` | id, class\_id, session\_date, current\_run\_id, created\_at | Không trùng (class\_id, session\_date). current\_run\_id trỏ tới lần chạy đang dùng |
| `photos` | id, session\_id, image\_key, uploaded\_at, deleted\_at | deleted\_at khác trống = đã xóa (FR-12); mặt của ảnh đó không còn được tính |
| `recognition_runs` | id, session\_id, det\_size, match\_threshold, created\_at, applied\_at | Lần xử lý đầu của buổi và mỗi lần chạy lại tạo một lần chạy; ghi lại cấu hình đã dùng. Upload thêm ảnh (FR-11) ghi vào lần chạy hiện tại |
| `detected_faces` | id, run\_id, photo\_id, face\_no, x1, y1, x2, y2, embedding, crop\_key, student\_id, score, person\_key | face\_no đánh liên tục trong một lần chạy của buổi. student\_id trống = chưa xác định. person\_key: `student-<id>` cho mặt đã nhận ra, `unknown-<n>` cho người chưa xác định (gộp giữa các ảnh, đánh lại mỗi lần tính lại nên không dùng làm khóa lâu dài) |
| `attendance` | id, session\_id, student\_id, status, source, updated\_at | status: present hoặc absent. source: auto, claim hoặc manual. Không trùng (session\_id, student\_id) |
| `claims` | id, session\_id, student\_id, detected\_face\_id, note, status, reason, created\_at, reviewed\_at | detected\_face\_id có thể trống (khiếu nại chỉ có ghi chú). status: pending, approved, rejected hoặc cancelled (ảnh chứa mặt bị xóa, FR-12). reason: lý do từ chối hoặc hủy, hiện cho sinh viên. Mỗi (session\_id, student\_id) chỉ có 1 khiếu nại pending |
| `change_log` | id, entity, entity\_id, old\_value, new\_value, reason, changed\_at | entity: attendance hoặc face\_template (FR-17). Với attendance, old\_value và new\_value là JSON `{"status": ..., "source": ...}`; old\_value trống khi bản ghi điểm danh mới được tạo. Với face\_template: thay ô có cả old\_value và new\_value; xóa ô chỉ có old\_value (new\_value trống) |

## SQLite

- Bật chế độ WAL và `busy_timeout` để sinh viên xem trong lúc admin ghi không bị lỗi "database is locked".
- Đặt PRAGMA trong `core/db/session.py` qua event `connect` của engine: `busy_timeout` và `foreign_keys` chỉ có hiệu lực theo từng kết nối.
- Bật `PRAGMA foreign_keys=ON`, vì SQLite mặc định tắt (bổ sung so với đặc tả gốc).
- Ràng buộc "chỉ có 1 bản" có điều kiện dùng partial unique index (`Index(..., unique=True, sqlite_where=...)`), không dùng `UniqueConstraint` thường:
  - `face_templates` (student\_id, slot) khi is\_active
  - `template_requests` (student\_id, slot) khi status = pending
  - `claims` (session\_id, student\_id) khi status = pending

## Lưu ảnh – storage.py

- Ảnh gốc và ảnh mặt cắt ra lưu thành file trong `data/`, giữ suốt học kỳ, kể cả ảnh đã đánh dấu xóa.
- `core/storage.py` là nơi duy nhất đụng tới file ảnh, nên sau này đổi sang S3 hoặc MinIO chỉ sửa một file.
