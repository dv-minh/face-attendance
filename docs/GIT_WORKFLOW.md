# Quy tắc Git

## Nguyên tắc

- Không commit hay push thẳng vào `main`.
- Mọi thay đổi đi qua branch riêng, rồi merge vào `main` bằng Pull Request (PR).

## Đặt tên

Tên branch, tiêu đề commit và tiêu đề PR viết bằng tiếng Anh; tên branch viết chữ thường, nối bằng dấu gạch ngang.
Nội dung commit (nếu có) và nội dung PR viết bằng tiếng Việt, rõ ràng, dễ hiểu.

- Branch: `feat/<short-description>`, ví dụ `feat/take-attendance`
- Commit: tiêu đề bằng tiếng Anh, theo dạng `feat: <short description>`, ví dụ `feat: add cosine face matching`; nội dung (nếu có) bằng tiếng Việt.
- PR: tiêu đề bằng tiếng Anh, theo dạng `feat: <short description>`; nội dung bằng tiếng Việt, nêu đã làm gì và vì sao.

## Trình tự

1. Cập nhật `main`:
   ```
   git switch main
   git pull origin main
   ```
2. Tạo branch:
   ```
   git switch -c feat/short-description
   ```
3. Code, rồi chạy `ruff check` và `pytest`.
4. Cập nhật `docs/` (và `CLAUDE.md` nếu cần) cho khớp với code trước khi tạo PR: quyết định mới, giả định, lưu ý giao diện, thay đổi bảng hay ngưỡng.
5. Commit:
   ```
   git add <files>
   git commit -m "feat: short description"
   ```
6. Push branch (không phải `main`):
   ```
   git push -u origin feat/short-description
   ```
7. Mở PR vào `main` trên GitHub.
8. Xem lại diff rồi merge PR.
9. Dọn dẹp:
   ```
   git switch main
   git pull origin main
   git branch -d feat/short-description
   ```
