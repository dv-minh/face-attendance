"""Xóa toàn bộ dữ liệu (CSDL SQLite và ảnh) để test lại từ đầu.

Chạy từ thư mục `face-attendance/`, sau khi đã tắt `streamlit run app.py`:
    python -m scripts.reset_data          # hỏi xác nhận trước khi xóa
    python -m scripts.reset_data --yes    # xóa luôn, không hỏi

Chỉ xóa file CSDL (kèm file -wal, -shm của chế độ WAL) và thư mục ảnh trong `config.DATA_DIR`,
không xóa cả `DATA_DIR` phòng khi `.env` trỏ nó tới thư mục có file khác. Lần chạy app sau
tự tạo lại bảng và thư mục.
"""

import argparse
import shutil
import sys
from pathlib import Path

from core import config


def _targets() -> list[Path]:
    db_name = config.DB_PATH.name
    db_files = [config.DB_PATH.with_name(db_name + suffix) for suffix in ("", "-wal", "-shm")]
    return [path for path in [*db_files, config.IMAGES_DIR] if path.exists()]


def main() -> int:
    # Console Windows mặc định cp1252, không in được tiếng Việt.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Xóa CSDL và ảnh để test lại từ đầu.")
    parser.add_argument("--yes", action="store_true", help="xóa luôn, không hỏi xác nhận")
    args = parser.parse_args()

    targets = _targets()
    if not targets:
        print(f"Không có dữ liệu để xóa trong {config.DATA_DIR}")
        return 0

    print("Sẽ xóa vĩnh viễn (không khôi phục được):")
    for path in targets:
        print(f"  {path}")
    if not args.yes and input("Gõ 'yes' để xác nhận: ").strip().lower() != "yes":
        print("Đã hủy.")
        return 1

    try:
        for path in targets:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    except PermissionError as error:
        print(f"Không xóa được {error.filename}: hãy tắt streamlit rồi chạy lại.")
        return 1

    print("Đã xóa xong. Chạy lại `streamlit run app.py` để bắt đầu với dữ liệu trống.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
