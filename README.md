# face-attendance

App web điểm danh bằng nhận diện khuôn mặt. Quy tắc dự án và kiến trúc trong [CLAUDE.md](CLAUDE.md), kế hoạch trong [PLAN.md](PLAN.md), đặc tả chi tiết trong [docs/](docs/).

## Tạo môi trường conda

```powershell
conda create -n computer-vision python=3.13
conda activate computer-vision
pip install opencv-python numpy insightface onnxruntime streamlit plotly sqlalchemy pytest ruff
```

- Không ghim phiên bản; khi deploy thì export môi trường: `conda env export > environment.yml`.
- Không cài `opencv-python-headless`: `insightface` đã cần `opencv-python`, hai gói cùng cung cấp `cv2` nên xung đột. Server không có giao diện cần thêm thư viện hệ thống `libgl1`.
- Lần chạy nhận diện đầu tiên, InsightFace tự tải model `buffalo_l` (khoảng 280MB) vào `~/.insightface`.

## Tài khoản admin

Tạo file `.streamlit/secrets.toml` (đã nằm trong `.gitignore`, không đưa lên GitHub):

```toml
[admin]
username = "admin"
password = "đặt-mật-khẩu-mạnh"
```

## Chạy

Từ thư mục `face-attendance/`, trong môi trường đã kích hoạt:

```powershell
streamlit run app.py
```

CSDL SQLite và ảnh được tạo trong `data/` khi chạy (không commit).

## Kiểm tra

```powershell
pytest
```

```powershell
ruff check .
```
