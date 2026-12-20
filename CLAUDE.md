# face-attendance

App web điểm danh bằng nhận diện khuôn mặt: admin tải ảnh lớp lên, app trả về ai có mặt, ai vắng; sinh viên tự tra cứu và khiếu nại khi bị báo vắng nhầm. Dùng thật cho nhiều lớp học phần 60–80 sinh viên, chạy trên CPU bằng công cụ miễn phí (0đ); V1 chạy trên máy cá nhân, sau chuyển lên server của trường.

**Chưa làm ở V1** (không code sẵn, không để TODO): import danh sách sinh viên từ file, xuất Excel; trang debug; dùng chung ảnh mẫu giữa các lớp; phân quyền theo từng giảng viên; xử lý ngầm (điều kiện thêm ở `docs/recognition.md`); deploy lên server; chống gian lận (liveness).

**Nguyên tắc chung:** giao diện tiếng Việt, đơn giản, dùng trên trình duyệt điện thoại không cần cài app. Ảnh, CSDL và file `.env` không đưa lên GitHub; dữ liệu khuôn mặt chỉ dùng để điểm danh.

## Tech stack
- Python 3.13, môi trường conda, không ghim phiên bản (khi deploy export file môi trường từ conda).
- `opencv-python` (đọc ảnh, cắt mặt, thu nhỏ, nén JPEG) · `numpy` (vector 512D, cosine, ghép cặp) · `insightface` + `onnxruntime` CPU (model `buffalo_l`) · `streamlit` (trang, upload, hộp xác nhận, `st.navigation`) · `plotly` (khung mặt có tooltip; `st.image` không có tooltip) · `sqlalchemy` + SQLite có sẵn · `python-dotenv` (đọc `.env`) · `pytest`, `ruff`.

**Thư viện ảnh:** ưu tiên OpenCV và NumPy. Được dùng thư viện đã có sẵn trong môi trường (`PIL`, `scipy`, `scikit-image`, có sẵn vì Streamlit và insightface cần) nếu giải quyết tác vụ cụ thể gọn hoặc tốt hơn rõ rệt; ghi lý do trong code hoặc README. Không tự cài thêm gói ngoài khi chưa hỏi. Không cài `opencv-python-headless`: `insightface` đã phụ thuộc `opencv-python`, hai gói cùng cung cấp `cv2` nên xung đột (server không giao diện cần thêm thư viện hệ thống `libgl1`).

## Cấu trúc 4 lớp: giao diện → nghiệp vụ → nhận diện và dữ liệu
Một process Streamlit; không có FastAPI, hàng đợi job hay lớp repository riêng.
```
face-attendance/
├── app.py                   # cấu hình trang, đăng nhập, điều hướng (st.navigation)
├── CLAUDE.md, PLAN.md, README.md  # quy tắc; kế hoạch Phase; cách tạo môi trường conda, cách chạy
├── docs/                    # đặc tả chi tiết (xem Context Routing)
├── .gitignore, pyproject.toml  # bỏ qua data/ và .env; cấu hình pytest, ruff
├── .env, .env.example       # cấu hình + tài khoản admin (không commit); file mẫu (commit)
├── ui/                      # tầng giao diện Streamlit
│   ├── auth.py              # đăng nhập admin
│   ├── components.py        # session CSDL, nạp model (cache_resource), chọn lớp/SV, lưới ảnh thu nhỏ + hộp phóng to có khung và tooltip (Plotly), số liệu và danh sách có mặt/vắng
│   ├── styles.py            # CSS chung (nạp trong app.py): căn giữa hộp thoại, nút chồng lên thẻ ảnh và thẻ mặt
│   └── pages/
│       ├── profile.py       # SV: ảnh mẫu, lịch sử, gửi yêu cầu thay ảnh
│       ├── sessions.py      # SV: kết quả từng buổi, gửi khiếu nại (hộp thoại)
│       ├── classes.py       # admin: lớp, sinh viên
│       ├── templates.py     # admin: lấp ô từ ảnh lớp, duyệt yêu cầu thay ảnh
│       ├── take_attendance.py  # admin: upload + xác nhận, xóa ảnh, sửa tay, chạy lại
│       └── claims.py        # admin: duyệt khiếu nại
├── core/                    # nghiệp vụ, nhận diện, dữ liệu (không import Streamlit)
│   ├── config.py            # đọc .env: 3 ngưỡng, det_size, đường dẫn, tài khoản admin
│   ├── storage.py           # lưu, đọc, xóa file ảnh theo key tương đối
│   ├── db/models.py, db/session.py  # các bảng SQLAlchemy; engine, session, WAL + busy_timeout
│   ├── recognition/imaging.py   # đọc ảnh (EXIF), cắt mặt, thu nhỏ bản hiển thị, nén bản lưu trữ
│   ├── recognition/engine.py    # bọc InsightFace: ảnh → danh sách mặt (bbox, vector)
│   ├── recognition/matching.py  # cosine, ghép cặp 1–1, gộp nhiều ảnh (hàm thuần)
│   └── services/            # __init__.py (ServiceError: lỗi nghiệp vụ, thông điệp tiếng Việt để giao diện hiện thẳng)
│                            # classes.py (lớp, SV) · templates.py (ô ảnh mẫu, yêu cầu thay ảnh)
│                            # attendance.py (xử lý buổi, xóa ảnh, sửa tay, chạy lại + khác biệt) · claims.py
├── scripts/reset_data.py    # xóa CSDL + ảnh để test lại (python -m scripts.reset_data)
├── tests/                   # pytest
└── data/                    # CSDL SQLite + ảnh, tạo khi chạy (không commit)
```

## Clean code và ranh giới kiến trúc
- Trang giao diện chỉ gọi service và hiển thị kết quả: không truy vấn CSDL, không gọi model, không đọc ghi file.
- Service không import Streamlit (test được, sau dùng lại nếu đổi sang FastAPI); nhận engine nhận diện qua tham số.
- Ảnh chỉ đọc ghi qua `core/storage.py`; CSDL chỉ lưu key tương đối.
- `matching.py` chỉ gồm hàm thuần: nhận numpy, trả kết quả, không đụng CSDL hay file.
- `engine.py` là class nhỏ bọc InsightFace, nạp model một lần qua `st.cache_resource` ở tầng giao diện; chưa tạo interface trừu tượng khi chưa có model thứ hai.
- Mọi ngưỡng và tham số nằm trong `core/config.py`, không rải rác trong code. Tham số chỉnh được khi chạy đọc từ `.env` (có mặc định); thêm biến mới thì thêm cả vào `.env.example`. Code khác chỉ đọc `config`, không gọi `os.environ`.
- Tên biến, hàm, class tiếng Anh; chữ trên giao diện tiếng Việt; type hint đầy đủ.
- Không code chết, code để dành, hay TODO cho tính năng chưa làm.

## Test
- Chỉ test `matching.py` và các luồng nghiệp vụ chính trong `services/`: điểm danh, xóa ảnh, khiếu nại, duyệt ảnh mẫu, chạy lại. Tránh unit test thừa (giao diện, getter, hàm bọc mỏng).
- Dùng vector giả 512D (float32, đã chuẩn hóa) và engine giả; không nạp model thật khi chạy `pytest`.

## Lệnh chuẩn (chạy từ thư mục `face-attendance/`)
`streamlit run app.py` · `pytest` · `ruff check .` · `python -m scripts.reset_data` (xóa dữ liệu, tắt streamlit trước)

## Context Routing
| Khi cần | Đọc |
| --- | --- |
| Bảng CSDL, ràng buộc, embedding, SQLite, `storage.py` | `docs/data-model.md` |
| Đọc ảnh, phát hiện, so khớp, gộp ảnh, chạy lại, ngưỡng | `docs/recognition.md` |
| Vai trò, đăng nhập, 18 FR theo Phase, luồng sử dụng, giả định | `docs/features.md` |
| Dữ liệu thử, chỉ số đo, checklist nghiệm thu | `docs/testing.md` |
| Branch, commit, PR | `docs/GIT_WORKFLOW.md` |

## Workflow mỗi Phase
1. Đọc `PLAN.md` để lấy đúng phạm vi Phase được yêu cầu.
2. Chỉ đọc các file `docs/` (và đúng section) được liệt kê ở Phase đó; không đọc phần của Phase khác.
3. Không sửa code ngoài phạm vi Phase hiện tại.
4. Code xong tự chạy `pytest` và `ruff check .` cho sạch lỗi, rồi tick `[x]` trong `PLAN.md`.
5. Trước khi tạo PR, cập nhật `docs/` (và `CLAUDE.md` nếu cần) cho khớp với code: quyết định mới, giả định, lưu ý giao diện, thay đổi bảng hay ngưỡng.
