# Quy tắc Git

## Nguyên tắc

- Không commit hay push thẳng vào `main`.
- Mọi thay đổi đi qua branch riêng, rồi merge vào `main` bằng Pull Request (PR).

## Đặt tên

Phần quy ước (tên branch, loại commit) viết bằng tiếng Anh, chữ thường, nối bằng dấu gạch ngang.
Phần mô tả (commit, PR) viết bằng tiếng Việt, rõ ràng, dễ hiểu.

- Branch: `feat/<short-description>`, ví dụ `feat/take-attendance`
- Commit: `feat: <mô tả tiếng Việt>`, ví dụ `feat: thêm so khớp khuôn mặt bằng cosine`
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
4. Commit:
   ```
   git add <files>
   git commit -m "feat: mô tả tiếng Việt"
   ```
5. Push branch (không phải `main`):
   ```
   git push -u origin feat/short-description
   ```
6. Mở PR vào `main` trên GitHub.
7. Xem lại diff rồi merge PR.
8. Dọn dẹp:
   ```
   git switch main
   git pull origin main
   git branch -d feat/short-description
   ```
