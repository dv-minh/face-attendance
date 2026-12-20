# Chức năng

## Vai trò và đăng nhập

App có một đường link và hai vai trò. Thầy và người vận hành dùng chung một tài khoản admin. Sinh viên không đăng nhập; mọi thay đổi do sinh viên gửi lên đều phải chờ admin duyệt.

| Vai trò | Cách vào | Được làm |
| --- | --- | --- |
| Admin (thầy và người vận hành) | Vào link chung, đăng nhập bằng tài khoản và mật khẩu. Sau khi đăng nhập, menu hiện thêm các trang quản trị | Mọi việc sinh viên làm được, cộng thêm: quản lý lớp và sinh viên, lấp ô ảnh mẫu từ ảnh lớp, upload ảnh điểm danh, duyệt yêu cầu thay ảnh, duyệt khiếu nại, chạy lại nhận diện, sửa tay trạng thái điểm danh |
| Sinh viên | Vào link chung, chọn lớp và chọn "mã số – họ tên" của mình, không cần mật khẩu | Xem 3 ảnh mẫu và lịch sử điểm danh của mình, xem kết quả và ảnh từng buổi, gửi yêu cầu thay ảnh mẫu, gửi khiếu nại |

**Cơ chế đăng nhập admin:** tên đăng nhập và mật khẩu nằm trong `.env` (biến `ADMIN_USERNAME`, `ADMIN_PASSWORD`, đọc qua `core/config.py`; không đưa lên GitHub). App so sánh bằng `hmac.compare_digest` và lưu trạng thái đã đăng nhập trong `st.session_state`, nên tải lại trang (F5) là phải đăng nhập lại. Bấm "Đăng xuất" hiện hộp xác nhận trước khi thoát. Không có bảng tài khoản, không có đăng ký hay quên mật khẩu.

**Hệ quả của việc sinh viên không đăng nhập:** ai có link cũng xem được ảnh mẫu và kết quả của bất kỳ sinh viên nào, và có thể gửi yêu cầu nhân danh người khác. Bước duyệt của admin là lớp bảo vệ duy nhất.

## Lưu ý giao diện Streamlit

Streamlit chạy lại toàn bộ script sau mỗi tương tác, nên:
- `st.navigation` dựng danh sách trang theo trạng thái đăng nhập ngay trong mỗi lần chạy script.
- Hộp xác nhận (`st.dialog`) không ghi gì qua `storage` trước khi admin bấm xác nhận.
- Nút "Xử lý" và các nút ghi dữ liệu phải chặn bấm hai lần, tránh tạo trùng buổi hoặc trùng ảnh.
- Chọn lớp, chọn sinh viên và ảnh kết quả có khung luôn dùng lại `ui/components.py`, để mọi trang (kể cả trang sinh viên) hiển thị đúng FR-03 và FR-10.
- Không dùng `st.tabs` cho phần có widget bên trong: mỗi lần chạy lại, `st.tabs` nhảy về tab đầu. Dùng `st.segmented_control` có `key` để giữ mục đang chọn.
- Hộp xác nhận có thao tác dài (xử lý ảnh) đặt `dismissible=False`, để không bị đóng giữa chừng; chỉ đóng bằng nút Xác nhận hoặc Hủy.
- Nhiều ảnh nhỏ đặt cạnh nhau (ảnh mặt, ảnh mẫu) dùng một `st.image` nhận danh sách ảnh để tự xuống dòng; không đặt ảnh có bề rộng cố định trong `st.columns` hẹp vì ảnh sẽ chồng lên nhau.
- Muốn đổi giá trị của widget có `key` (ví dụ chuyển `st.segmented_control` về "Kết quả" sau khi áp dụng chạy lại) thì đổi trong callback `on_click`/`on_change`: callback chạy trước khi widget được tạo; gán `st.session_state[key]` sau khi widget đã hiện sẽ báo `StreamlitWidgetAlreadyInstantiatedError` (riêng trong `st.dialog` thì được, vì hộp thoại chạy lại như một fragment).
- Danh sách có nút thao tác trên từng dòng (sinh viên, nút xóa ảnh) dùng `st.container(horizontal=True)` thay cho `st.columns`: không xếp chồng trên điện thoại và nút không bị cắt chữ. Thêm, sửa mở `st.dialog` có form; xóa luôn qua hộp xác nhận.
- Bố cục: app dùng `layout="wide"`, menu ở thanh bên trái. Trang có ảnh kết quả (Điểm danh, Kết quả điểm danh) chia 2 cột: lưới ảnh thu nhỏ bên trái (`photo_gallery`), danh sách có mặt / vắng bên phải trong khung tự cuộn (lớp 80 người không đẩy ảnh xuống). Trên điện thoại hai cột tự xếp chồng, ảnh ở trên.
- Ảnh của buổi hiện dạng thẻ thu nhỏ (một buổi 10 ảnh vẫn gọn), thẻ ghi số mặt và số mặt chưa xác định. Bấm vào ảnh (rê chuột thì hiện biểu tượng phóng to, không có chữ) mới mở hộp thoại có ảnh Plotly kèm khung và tooltip (FR-10). Trang admin có thêm biểu tượng thùng rác ở góc phải trên của ảnh (nền trong suốt, chuyển đỏ khi rê vào ảnh), bấm thì mở hộp xác nhận xóa; nút này không đặt trong hộp phóng to vì Streamlit không mở hộp thoại lồng nhau. Trang Ảnh mẫu vẫn hiện ảnh lớn vì admin cần rê chuột trên ảnh để gán mặt.
- Nút phóng to, thùng rác và nút chọn mặt ở trang Ảnh mẫu vẫn là `st.button`, được `ui/styles.py` đặt chồng lên ảnh bằng CSS theo class `st-key-<key>` (container và nút có `key` cố định, tiền tố ở `ui/styles.py`). Lưới ảnh và lưới mặt dùng `st.container(horizontal=True)` chứa thẻ có bề rộng cố định để tự xuống dòng; không dùng `st.columns` vì cột hẹp làm ảnh bị bóp hoặc đè lên chữ. Không dùng thẻ HTML tự vẽ vì không bắt được sự kiện bấm. Nếu nâng Streamlit mà thẻ ảnh bị lệch thì kiểm tra lại các selector trong file đó.
- Hộp thoại (`st.dialog`) căn giữa màn hình bằng CSS chung trong `ui/styles.py` (`margin: auto` trên lớp bọc của hộp thoại; hộp cao hơn màn hình thì nằm sát đầu và cuộn). CSS được nạp một lần trong `app.py`.

## Yêu cầu chức năng

Có 18 yêu cầu chức năng, gom theo Phase của `PLAN.md`. Mỗi yêu cầu phải làm đủ để dùng thật, không viết sẵn cho tính năng tương lai.

### Xuyên suốt (Phase 2–5)

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-17 | Hệ thống | Mọi thay đổi trạng thái điểm danh và ảnh mẫu đều lưu lịch sử (`change_log`): giá trị cũ, giá trị mới, lý do, thời điểm |

Chỉ ghi khi giá trị thật sự đổi; lần đầu tạo bản ghi điểm danh của một buổi (ví dụ cả lớp vắng khi xử lý ảnh đầu tiên) không tạo bản ghi lịch sử. Phase nào làm ra thay đổi thì ghi lịch sử cho thay đổi đó: Phase 2 (tính lại sau upload/xóa ảnh, sửa tay), Phase 3 (thay ô ảnh mẫu), Phase 4 (duyệt khiếu nại, "dùng làm ảnh mẫu"), Phase 5 (áp dụng chạy lại).

### Phase 1

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-01 | Admin | Đăng nhập và đăng xuất; các trang quản trị chỉ hiện sau khi đăng nhập |

### Phase 2

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-02 | Admin | Tạo và sửa lớp: tên lớp, mã học phần, học kỳ |
| FR-03 | Admin | Thêm và sửa sinh viên bằng tay: mã số (không trùng trong lớp) và họ tên. Chỉ xóa được sinh viên chưa có dữ liệu điểm danh nào (để sửa nhập nhầm). Sinh viên nghỉ giữa kỳ vẫn nằm trong danh sách và bị tính vắng ở các buổi không được nhận ra. Mọi nơi chọn sinh viên đều hiện "mã số – họ tên" |
| FR-09 | Admin | Điểm danh: chọn lớp, chọn hoặc tạo buổi (theo ngày), chọn một hoặc nhiều ảnh bằng cách chụp trực tiếp hoặc lấy từ thư viện. App hiện ảnh thu nhỏ để xem lại và bỏ bớt. Bấm "Xử lý" thì hiện hộp xác nhận ghi rõ lớp, ngày buổi học, số ảnh kèm ảnh thu nhỏ. Chỉ khi xác nhận, app mới lưu ảnh và xử lý, có hiện tiến trình; bấm hủy thì không lưu gì |
| FR-10 | Admin, sinh viên | Kết quả mỗi buổi: số khuôn mặt đếm được (không đếm trùng giữa các ảnh), số sinh viên nhận ra, danh sách có mặt, danh sách vắng, số mặt chưa xác định. Ảnh chỉ có khung quanh từng mặt (xanh: đã nhận ra, cam: chưa xác định), không ghi chữ lên ảnh. Rê chuột hoặc chạm vào khung mới hiện số mặt và "mã số – họ tên" (hoặc "chưa xác định"). Số mặt đánh liên tục trong cả buổi, không đánh lại theo từng ảnh |
| FR-11 | Admin | Upload thêm ảnh vào buổi đã có: kết quả được gộp với các ảnh trước |
| FR-12 | Admin | Xóa ảnh upload nhầm, có hộp xác nhận. Kết quả tự động của buổi được tính lại từ các ảnh còn lại; trạng thái do admin sửa tay giữ nguyên. Phần khiếu nại của FR-12 làm ở Phase 4 |
| FR-18 | Admin | Sửa tay trạng thái có mặt / vắng của một sinh viên trong một buổi khi model nhận sai, có thể ghi lý do. Trạng thái này có nguồn là manual; xóa ảnh và chạy lại không ghi đè lên nó; có bản ghi lịch sử (FR-17) |

### Phase 3

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-04 | Hệ thống | Mỗi sinh viên có 3 ô ảnh mẫu. Nhận diện dùng các ô đã có ảnh, cần ít nhất 1 ô. Sinh viên chưa có ô nào thì luôn bị tính vắng |
| FR-05 | Admin | Lấp ô từ ảnh lớp: chọn ảnh của một buổi đã điểm danh hoặc upload ảnh mới; app hiện các mặt đã đánh số. Luồng theo sinh viên để khó gán nhầm: chọn sinh viên → thấy ảnh các ô hiện có → bấm vào mặt trong lưới (nếu sinh viên đã có ảnh mẫu thì mặt được xếp theo độ giống, 3 mặt đầu đánh dấu gợi ý; mặt đang được nhận là chính sinh viên đó ghi "đã nhận là sinh viên này", mặt đang được nhận là người khác ghi rõ tên; khung mặt đang chọn được tô nổi trên ảnh lớp) → khung so sánh ảnh mặt mới với ảnh ô hiện tại, cảnh báo (không chặn) khi mặt đang được nhận là người khác hoặc độ giống dưới `TEMPLATE_SIMILARITY_WARN` → gán. Ô nhận ảnh tự chọn là ô trống đầu tiên; chỉ khi các ô đều đã có ảnh mới hỏi thay ô nào. Với ảnh của buổi đã điểm danh có một bộ lọc chung cho cả mặt và sinh viên: tất cả / chưa xác định · vắng (tìm người còn thiếu) / đã nhận ra · có mặt (kiểm tra nhận đúng chưa); bộ lọc áp dụng cho khung trên ảnh, lưới mặt và danh sách sinh viên (tên ghi kèm "có mặt" hoặc "vắng"). Nguồn upload mới không có bộ lọc và không tô khung vì ảnh gốc không được lưu. Admin thay ô trực tiếp, không cần duyệt. Ảnh gán nhầm thì admin xóa riêng từng ô (mục "Xóa ảnh mẫu" ở trang Ảnh mẫu): ô trở về trống, ảnh cũ giữ trong lịch sử, các buổi đã điểm danh không bị tính lại. Sinh viên không tự xóa được vì chưa đăng nhập; muốn đổi thì gửi yêu cầu (FR-07) |
| FR-06 | Sinh viên | Trang thông tin cá nhân: chọn lớp, chọn mình; xem 3 ô ảnh mẫu (ô trống ghi "chưa có") và trạng thái điểm danh từng buổi |
| FR-07 | Sinh viên | Gửi yêu cầu ảnh mẫu: upload 1 ảnh và chọn ô muốn lấp hoặc thay. Ảnh phải có đúng 1 khuôn mặt. Mọi yêu cầu, kể cả lần đầu, đều chờ duyệt. Mỗi ô chỉ có 1 yêu cầu đang chờ; gửi yêu cầu mới thì yêu cầu cũ chưa duyệt bị thay |
| FR-08 | Admin | Duyệt yêu cầu ảnh mẫu: xem ảnh mới cạnh ảnh hiện tại của ô, kèm độ giống giữa ảnh mới và các ô còn lại. Duyệt thì thay ô (ảnh cũ vẫn giữ trong lịch sử); từ chối thì giữ nguyên |

Luồng ảnh mẫu bước "bấm chạy lại để cập nhật buổi đó" chỉ có từ Phase 5. Trước đó, ảnh mẫu mới chỉ có tác dụng với các buổi xử lý sau.

### Phase 4

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-12 (bổ sung) | Hệ thống | Khi xóa ảnh: trạng thái do khiếu nại giữ nguyên; khiếu nại đang chờ gắn với mặt trong ảnh bị xóa tự hủy kèm lý do |
| FR-13 | Sinh viên | Tra cứu: chọn lớp, xem danh sách buổi, xem kết quả và ảnh của từng buổi |
| FR-14 | Sinh viên | Khiếu nại: ở trang Kết quả điểm danh bấm "Khiếu nại vắng nhầm" → hộp thoại (tiêu đề ghi ngày buổi học) hiện ảnh từng mặt chưa xác định kèm số → chọn tên trong danh sách vắng của buổi → chọn số mặt của mình trong ô chọn, hoặc "Không thấy mặt mình được đánh số" và ghi chú. Mỗi sinh viên chỉ có 1 khiếu nại đang chờ mỗi buổi. Không giới hạn thời hạn |
| FR-15 | Admin | Duyệt khiếu nại: xem mặt trong ảnh cạnh ảnh mẫu của sinh viên. Duyệt thì buổi đó chuyển thành có mặt, và các khiếu nại khác vào cùng mặt tự bị từ chối. Nếu khiếu nại có gắn mặt, admin có thể bấm "dùng làm ảnh mẫu, thay ô số…". Khiếu nại chỉ có ghi chú thì chỉ đổi trạng thái |

### Phase 5

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-16 | Admin | Chạy lại một buổi trong quá khứ: phát hiện mặt lại từ ảnh gốc với cấu hình và ảnh mẫu hiện tại, rồi hiện bảng khác biệt (ai từ vắng thành có mặt và ngược lại). Admin bấm áp dụng hoặc hủy. Trạng thái do khiếu nại hoặc admin sửa tay không bị ghi đè |

Chạy lại nằm ở mục "Chạy lại" của trang Điểm danh. Bảng khác biệt chia hai phần: "Sẽ thay đổi" (nguồn tự động) và "Giữ nguyên" (kết quả mới khác nhưng nguồn là khiếu nại hoặc sửa tay), kèm số sinh viên nhận ra trước và sau. Lần chạy lại đang chờ chỉ giữ trong phiên trình duyệt của admin; hủy hoặc tải lại trang thì lần chạy đó bỏ đi, kết quả buổi không đổi. Nếu buổi có ảnh mới upload sau lần chạy lại thì không cho áp dụng, phải chạy lại lần nữa.

## Luồng sử dụng

**Khởi tạo lớp (admin, mỗi học kỳ một lần)**
1. Đăng nhập → tạo lớp → nhập danh sách sinh viên.
2. Gửi link app cho sinh viên.

**Ảnh mẫu**
1. Buổi đầu, admin điểm danh như bình thường (chưa ai được nhận ra) → mở ảnh buổi đó → gán từng mặt cho sinh viên vào ô 1 → bấm chạy lại để cập nhật buổi đó.
2. Các buổi sau, admin lấp dần ô 2 và ô 3 từ các ảnh lớp khác nếu muốn.
3. Sinh viên vào trang thông tin cá nhân → thấy ảnh nào mờ hoặc không rõ thì upload ảnh mới và chọn ô muốn thay → admin duyệt.

**Điểm danh (admin, mỗi buổi)**
1. Đăng nhập → chọn lớp → chọn hoặc tạo buổi.
2. Chụp hoặc chọn ảnh → xem lại ảnh thu nhỏ → bấm "Xử lý" → kiểm tra hộp xác nhận (lớp, ngày, số ảnh) → xác nhận → chờ xử lý, có thanh tiến trình.
3. Xem kết quả. Nếu ảnh chưa phủ hết lớp, chụp thêm và upload vào cùng buổi; nếu upload nhầm thì xóa ảnh đó; nếu app nhận sai một người thì sửa tay trạng thái của người đó.

**Khiếu nại (sinh viên → admin)**
1. Sinh viên thấy mình bị báo vắng → bấm "Khiếu nại vắng nhầm" ở buổi đó → xem các mặt chưa xác định (có số) → chọn tên mình (chỉ có tên người vắng; đã chọn tên ở trang Thông tin cá nhân thì được chọn sẵn) → chọn số mặt của mình → gửi. Trang kết quả không còn ô "Bạn là ai?": ai cũng xem chung một kết quả, chỉ khi khiếu nại mới cần chọn tên.
2. Admin so mặt với ảnh mẫu → duyệt hoặc từ chối. Khi duyệt, nếu mặt đó rõ hơn ảnh mẫu hiện có, admin có thể dùng nó thay một ô.

**Chạy lại (admin)**
1. Sau khi bổ sung ảnh mẫu hoặc đổi cấu hình, admin chọn một buổi trong quá khứ → bấm chạy lại.
2. App hiện bảng khác biệt so với kết quả hiện tại → admin bấm áp dụng hoặc hủy.

## Giả định

Các điểm sau chưa được nói rõ khi trao đổi; app làm theo như dưới đây cho đến khi có thay đổi.
- Mỗi lớp có tối đa một buổi học mỗi ngày; mọi ảnh upload vào buổi đó đều được gộp kết quả.
- Khiếu nại được duyệt không tự thêm vào ảnh mẫu; admin chủ động bấm nếu muốn dùng mặt đó thay một ô.
- Chỉ sinh viên đang bị tính vắng ở buổi đó mới gửi được khiếu nại. Danh sách chọn chỉ gồm các mặt chưa xác định của lần chạy đang dùng; nếu app nhận nhầm mặt mình thành người khác thì gửi khiếu nại kèm ghi chú.
- Khiếu nại bị từ chối hoặc bị hủy thì sinh viên gửi lại được; lý do từ chối hoặc hủy hiện cho sinh viên xem.
- Duyệt khiếu nại chỉ đổi trạng thái điểm danh, không gán lại mặt trong ảnh (`detected_faces.student_id` giữ nguyên): ảnh và các con số của buổi vẫn coi mặt đó là chưa xác định cho tới khi chạy lại (Phase 5).
- Khiếu nại chỉ có ghi chú không gắn với ảnh nào nên không bị hủy khi xóa ảnh.
- Chụp ảnh (FR-09) dùng nút chọn file (`st.file_uploader`): trên điện thoại nút này cho chụp trực tiếp bằng camera ở độ phân giải đầy đủ hoặc lấy từ thư viện. Không dùng `st.camera_input` vì ảnh của nó độ phân giải thấp, không đủ cho ảnh cả lớp.
- Sinh viên thêm vào lớp sau khi một buổi đã xử lý thì được tính vắng ở buổi đó.
