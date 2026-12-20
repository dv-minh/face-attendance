# face-attendance

App web điểm danh bằng nhận diện khuôn mặt. Quy tắc dự án và kiến trúc trong [CLAUDE.md](CLAUDE.md), kế hoạch trong [PLAN.md](PLAN.md), đặc tả chi tiết trong [docs/](docs/).

## Tạo môi trường conda

```powershell
conda create -n computer-vision python=3.13
conda activate computer-vision
pip install opencv-python numpy insightface onnxruntime streamlit plotly sqlalchemy python-dotenv pytest ruff
```

- Không ghim phiên bản; khi deploy thì export môi trường: `conda env export > environment.yml`.
- Không cài `opencv-python-headless`: `insightface` đã cần `opencv-python`, hai gói cùng cung cấp `cv2` nên xung đột. Server không có giao diện cần thêm thư viện hệ thống `libgl1`.
- Lần chạy nhận diện đầu tiên, InsightFace tự tải model `buffalo_l` (khoảng 280MB) vào `~/.insightface`.

## Cấu hình (.env)

Mọi cấu hình và tài khoản admin nằm trong file `.env` ở thư mục dự án (đã nằm trong `.gitignore`, không đưa lên GitHub). Tạo từ file mẫu rồi sửa ít nhất `ADMIN_PASSWORD`:

```powershell
Copy-Item .env.example .env
```

- Ý nghĩa từng biến ghi trong [.env.example](.env.example); biến để trống thì dùng giá trị mặc định trong `core/config.py`.
- Biến môi trường đã đặt sẵn (ví dụ trên server) được ưu tiên hơn file `.env`.
- Sửa `.env` xong phải khởi động lại `streamlit run app.py` thì mới có hiệu lực.

## Chạy

Từ thư mục `face-attendance/`, trong môi trường đã kích hoạt:

```powershell
streamlit run app.py
```

CSDL SQLite và ảnh được tạo trong `data/` khi chạy (không commit).

## Xóa dữ liệu để test lại

Tắt `streamlit run app.py` trước, rồi chạy (hỏi xác nhận; thêm `--yes` để bỏ qua bước hỏi):

```powershell
python -m scripts.reset_data
```

Script xóa CSDL và toàn bộ ảnh trong `DATA_DIR`, không khôi phục được; tài khoản admin trong `.env` giữ nguyên. Lần chạy app sau tự tạo lại bảng.

## Kiểm tra

```powershell
pytest
```

```powershell
ruff check .
```
