# Đặc tả yêu cầu – App điểm danh bằng nhận diện khuôn mặt

Dec 19, 2026 · @Minh Dương Viết

App web chụp ảnh lớp để điểm danh: tải ảnh lên, app trả về ai có mặt, ai vắng; sinh viên tự tra cứu và khiếu nại khi bị báo vắng nhầm.

## Mục tiêu và phạm vi

Đây là sản phẩm dùng thật cho nhiều lớp học phần, mỗi lớp 60–80 sinh viên, chạy trên CPU bằng công cụ miễn phí. Phiên bản 1 chạy trên máy cá nhân, sau đó chuyển lên server của trường.

**Trong phiên bản 1**

- Quản lý nhiều lớp; nhập danh sách sinh viên bằng tay
- Mỗi sinh viên có 3 ô ảnh mẫu: admin lấp các ô từ ảnh lớp; sinh viên upload ảnh mới để thay một ô, admin duyệt
- Upload ảnh buổi học, nhận kết quả điểm danh; xóa ảnh upload nhầm; admin sửa tay trạng thái có mặt / vắng khi model nhận sai
- Lưu lịch sử cả học kỳ
- Sinh viên tra cứu kết quả theo buổi và gửi khiếu nại; admin duyệt
- Chạy lại nhận diện cho một buổi trong quá khứ, xem khác biệt trước khi áp dụng

**Thứ tự làm** (nếu thiếu thời gian, các phần làm trước vẫn dùng được độc lập)

1. Điểm danh
2. Ảnh mẫu (admin lấp từ ảnh lớp, sinh viên gửi yêu cầu thay)
3. Tra cứu
4. Khiếu nại
5. Chạy lại

**Chưa làm trong phiên bản 1**

- Import danh sách sinh viên từ file; xuất Excel
- Trang debug; dùng chung ảnh mẫu giữa các lớp; phân quyền theo từng giảng viên
- Xử lý ngầm: chỉ thêm nếu đo thực tế thấy quá 30 giây mỗi ảnh
- Deploy lên server; chống gian lận (liveness)

## Người dùng và đăng nhập

App có một đường link và hai vai trò. Thầy và người vận hành dùng chung một tài khoản admin. Sinh viên không đăng nhập; mọi thay đổi do sinh viên gửi lên đều phải chờ admin duyệt.

| Vai trò | Cách vào | Được làm |
| --- | --- | --- |
| Admin (thầy và người vận hành) | Vào link chung, đăng nhập bằng tài khoản và mật khẩu. Sau khi đăng nhập, menu hiện thêm các trang quản trị | Mọi việc sinh viên làm được, cộng thêm: quản lý lớp và sinh viên, lấp ô ảnh mẫu từ ảnh lớp, upload ảnh điểm danh, duyệt yêu cầu thay ảnh, duyệt khiếu nại, chạy lại nhận diện, sửa tay trạng thái điểm danh |
| Sinh viên | Vào link chung, chọn lớp và chọn “mã số – họ tên” của mình, không cần mật khẩu | Xem 3 ảnh mẫu và lịch sử điểm danh của mình, xem kết quả và ảnh từng buổi, gửi yêu cầu thay ảnh mẫu, gửi khiếu nại |

**Cơ chế đăng nhập admin:** tên đăng nhập và mật khẩu nằm trong `.streamlit/secrets.toml` (không đưa lên GitHub). App so sánh bằng `hmac.compare_digest` và lưu trạng thái đã đăng nhập trong `st.session_state`. Không có bảng tài khoản, không có đăng ký hay quên mật khẩu.

**Hệ quả của việc sinh viên không đăng nhập:** ai có link cũng xem được ảnh mẫu và kết quả của bất kỳ sinh viên nào, và có thể gửi yêu cầu nhân danh người khác. Bước duyệt của admin là lớp bảo vệ duy nhất.

## Yêu cầu chức năng

Có 18 yêu cầu chức năng. Mỗi yêu cầu phải làm đủ để dùng thật, không viết sẵn cho tính năng tương lai.

| Mã | Ai dùng | Yêu cầu |
| --- | --- | --- |
| FR-01 | Admin | Đăng nhập và đăng xuất; các trang quản trị chỉ hiện sau khi đăng nhập |
| FR-02 | Admin | Tạo và sửa lớp: tên lớp, mã học phần, học kỳ |
| FR-03 | Admin | Thêm và sửa sinh viên bằng tay: mã số (không trùng trong lớp) và họ tên. Chỉ xóa được sinh viên chưa có dữ liệu điểm danh nào (để sửa nhập nhầm). Sinh viên nghỉ giữa kỳ vẫn nằm trong danh sách và bị tính vắng ở các buổi không được nhận ra. Mọi nơi chọn sinh viên đều hiện “mã số – họ tên” |
| FR-04 | Hệ thống | Mỗi sinh viên có 3 ô ảnh mẫu. Nhận diện dùng các ô đã có ảnh, cần ít nhất 1 ô. Sinh viên chưa có ô nào thì luôn bị tính vắng |
| FR-05 | Admin | Lấp ô từ ảnh lớp: chọn ảnh của một buổi đã điểm danh hoặc upload ảnh mới; app hiện các mặt đã đánh số; admin chọn sinh viên và ô cho từng mặt. Admin thay ô trực tiếp, không cần duyệt |
| FR-06 | Sinh viên | Trang thông tin cá nhân: chọn lớp, chọn mình; xem 3 ô ảnh mẫu (ô trống ghi “chưa có”) và trạng thái điểm danh từng buổi |
| FR-07 | Sinh viên | Gửi yêu cầu ảnh mẫu: upload 1 ảnh và chọn ô muốn lấp hoặc thay. Ảnh phải có đúng 1 khuôn mặt. Mọi yêu cầu, kể cả lần đầu, đều chờ duyệt. Mỗi ô chỉ có 1 yêu cầu đang chờ; gửi yêu cầu mới thì yêu cầu cũ chưa duyệt bị thay |
| FR-08 | Admin | Duyệt yêu cầu ảnh mẫu: xem ảnh mới cạnh ảnh hiện tại của ô, kèm độ giống giữa ảnh mới và các ô còn lại. Duyệt thì thay ô (ảnh cũ vẫn giữ trong lịch sử); từ chối thì giữ nguyên |
| FR-09 | Admin | Điểm danh: chọn lớp, chọn hoặc tạo buổi (theo ngày), chọn một hoặc nhiều ảnh bằng cách chụp trực tiếp hoặc lấy từ thư viện. App hiện ảnh thu nhỏ để xem lại và bỏ bớt. Bấm “Xử lý” thì hiện hộp xác nhận ghi rõ lớp, ngày buổi học, số ảnh kèm ảnh thu nhỏ. Chỉ khi xác nhận, app mới lưu ảnh và xử lý, có hiện tiến trình; bấm hủy thì không lưu gì |
| FR-10 | Admin, sinh viên | Kết quả mỗi buổi: số khuôn mặt đếm được (không đếm trùng giữa các ảnh), số sinh viên nhận ra, danh sách có mặt, danh sách vắng, số mặt chưa xác định. Ảnh chỉ có khung quanh từng mặt (xanh: đã nhận ra, cam: chưa xác định), không ghi chữ lên ảnh. Rê chuột hoặc chạm vào khung mới hiện số mặt và “mã số – họ tên” (hoặc “chưa xác định”). Số mặt đánh liên tục trong cả buổi, không đánh lại theo từng ảnh |
| FR-11 | Admin | Upload thêm ảnh vào buổi đã có: kết quả được gộp với các ảnh trước |
| FR-12 | Admin | Xóa ảnh upload nhầm, có hộp xác nhận. Kết quả tự động của buổi được tính lại từ các ảnh còn lại; trạng thái do khiếu nại hoặc admin sửa tay giữ nguyên; khiếu nại đang chờ gắn với mặt trong ảnh bị xóa tự hủy kèm lý do |
| FR-13 | Sinh viên | Tra cứu: chọn lớp, xem danh sách buổi, xem kết quả và ảnh của từng buổi |
| FR-14 | Sinh viên | Khiếu nại: chạm vào mặt mình trên ảnh để xem số, rồi chọn số đó trong danh sách các mặt chưa xác định, hoặc gửi kèm ghi chú nếu không thấy mặt mình được đánh số. Mỗi sinh viên chỉ có 1 khiếu nại đang chờ mỗi buổi. Không giới hạn thời hạn |
| FR-15 | Admin | Duyệt khiếu nại: xem mặt trong ảnh cạnh ảnh mẫu của sinh viên. Duyệt thì buổi đó chuyển thành có mặt, và các khiếu nại khác vào cùng mặt tự bị từ chối. Nếu khiếu nại có gắn mặt, admin có thể bấm “dùng làm ảnh mẫu, thay ô số…”. Khiếu nại chỉ có ghi chú thì chỉ đổi trạng thái |
| FR-16 | Admin | Chạy lại một buổi trong quá khứ: phát hiện mặt lại từ ảnh gốc với cấu hình và ảnh mẫu hiện tại, rồi hiện bảng khác biệt (ai từ vắng thành có mặt và ngược lại). Admin bấm áp dụng hoặc hủy. Trạng thái do khiếu nại hoặc admin sửa tay không bị ghi đè |
| FR-17 | Hệ thống | Mọi thay đổi trạng thái điểm danh và ảnh mẫu đều lưu lịch sử: giá trị cũ, giá trị mới, lý do, thời điểm |
| FR-18 | Admin | Sửa tay trạng thái có mặt / vắng của một sinh viên trong một buổi khi model nhận sai, có thể ghi lý do. Trạng thái này có nguồn là manual; xóa ảnh và chạy lại không ghi đè lên nó; có bản ghi lịch sử (FR-17) |

## Luồng sử dụng

Có 5 luồng: khởi tạo lớp, ảnh mẫu, điểm danh, khiếu nại và chạy lại.

**Khởi tạo lớp (admin, mỗi học kỳ một lần)**

1. Đăng nhập → tạo lớp → nhập danh sách sinh viên.
2. Gửi link app cho sinh viên.

**Ảnh mẫu**

1. Buổi đầu, admin điểm danh như bình thường (chưa ai được nhận ra) → mở ảnh buổi đó → gán từng mặt cho sinh viên vào ô 1 → bấm chạy lại để cập nhật buổi đó.
2. Các buổi sau, admin lấp dần ô 2 và ô 3 từ các ảnh lớp khác nếu muốn.
3. Sinh viên vào trang thông tin cá nhân → thấy ảnh nào mờ hoặc không rõ thì upload ảnh mới và chọn ô muốn thay → admin duyệt.

**Điểm danh (admin, mỗi buổi)**

1. Đăng nhập → chọn lớp → chọn hoặc tạo buổi.
2. Chụp hoặc chọn ảnh → xem lại ảnh thu nhỏ → bấm “Xử lý” → kiểm tra hộp xác nhận (lớp, ngày, số ảnh) → xác nhận → chờ xử lý, có thanh tiến trình.
3. Xem kết quả. Nếu ảnh chưa phủ hết lớp, chụp thêm và upload vào cùng buổi; nếu upload nhầm thì xóa ảnh đó; nếu app nhận sai một người thì sửa tay trạng thái của người đó.

**Khiếu nại (sinh viên → admin)**

1. Sinh viên thấy mình bị báo vắng → mở ảnh của buổi đó → chọn số của mặt mình → gửi.
2. Admin so mặt với ảnh mẫu → duyệt hoặc từ chối. Khi duyệt, nếu mặt đó rõ hơn ảnh mẫu hiện có, admin có thể dùng nó thay một ô.

**Chạy lại (admin)**

1. Sau khi bổ sung ảnh mẫu hoặc đổi cấu hình, admin chọn một buổi trong quá khứ → bấm chạy lại.
2. App hiện bảng khác biệt so với kết quả hiện tại → admin bấm áp dụng hoặc hủy.

## Yêu cầu phi chức năng

Ảnh được xử lý trực tiếp, không chạy ngầm, mục tiêu dưới 30 giây mỗi ảnh trên CPU. Ảnh lưu dạng file, CSDL chỉ lưu đường dẫn.

| Tiêu chí | Yêu cầu |
| --- | --- |
| Tốc độ | Dưới 30 giây mỗi ảnh, không cần GPU. Chỉ chuyển sang xử lý ngầm nếu đo thực tế thấy vượt ngưỡng này |
| Thiết bị | Dùng trên trình duyệt điện thoại, không cần cài app |
| Ảnh đầu vào | Ảnh điện thoại chụp từ bục giảng, độ phân giải bất kỳ. Sinh viên phải nhìn vào camera |
| Giao diện | Tiếng Việt, đơn giản |
| Lưu ảnh | Ảnh gốc và ảnh mặt cắt ra lưu thành file; CSDL chỉ lưu đường dẫn tương đối. Mọi thao tác đọc ghi ảnh đi qua `storage.py`, nên sau này đổi sang S3 hoặc MinIO chỉ sửa một file. Giữ suốt học kỳ |
| CSDL | SQLite bật chế độ WAL và `busy_timeout` để sinh viên xem trong lúc admin ghi không bị lỗi “database is locked” |
| Nguyên tắc khi không chắc | Không chắc thì báo vắng để sinh viên khiếu nại. Không bao giờ được nhận nhầm A thành B |
| Bảo mật | Ảnh, CSDL và file secrets không đưa lên GitHub. Dữ liệu khuôn mặt chỉ dùng để điểm danh |
| Chi phí | 0đ |
| Chất lượng mã | Tuân thủ clean code, tách lớp rõ ràng (chi tiết ở phần kiến trúc). Không có code thừa hoặc code viết sẵn cho tính năng chưa làm |

## Kỹ thuật nhận diện

App dùng bộ InsightFace `buffalo_l`: SCRFD để phát hiện mặt, ArcFace (backbone IResNet-50) để trích vector 512 chiều, rồi so khớp với ảnh mẫu bằng cosine. Mặt nào không đủ ngưỡng thì app không đoán.

*Diagram: Mặt dưới ngưỡng bị báo vắng và chờ sinh viên khiếu nại (pipeline xử lý một buổi điểm danh)*

**Các bước đã chốt**

| Bước | Kỹ thuật | Lý do |
| --- | --- | --- |
| Chuẩn hóa ảnh | Đọc bằng `cv2.imdecode` với cờ `IMREAD_COLOR` (tự xoay theo EXIF; không dùng `IMREAD_UNCHANGED` vì cờ đó bỏ qua EXIF); đưa ảnh gốc vào nhận diện, không thu nhỏ trước; chỉ nén bản lưu trữ | Điện thoại lưu ảnh nằm ngang kèm cờ xoay EXIF. Đọc sai cách (bỏ qua cờ) thì model nhận ảnh xoay 90° và gần như không bắt được mặt. Đã kiểm tra với OpenCV: cả imread và imdecode đều tự xoay, nên không cần Pillow. SCRFD tự thu ảnh về `det_size` khi phát hiện, còn ảnh mặt để nhận dạng được cắt từ ảnh đưa vào. Vì vậy giữ ảnh gốc thì mặt hàng cuối rõ hơn |
| Phát hiện mặt | SCRFD-10GF; `det_size` cấu hình được, khởi đầu 1280 | `det_size` là tham số quyết định việc sót mặt nhỏ (mặc định của InsightFace là 640). Đo lại tốc độ và số mặt bị sót rồi chỉnh |
| Căn chỉnh | Theo 5 điểm mốc, có sẵn trong InsightFace | Vector ổn định khi mặt hơi nghiêng |
| Trích đặc trưng | ArcFace IResNet-50 (`w600k_r50`), vector 512 chiều đã chuẩn hóa | Kiến trúc nhận dạng khuôn mặt phổ biến nhất. Paper và code train (`arcface_torch`) công khai, nên sau này nghiên cứu được backbone, hàm loss, hoặc fine-tune |
| So khớp | Cosine similarity; điểm của một sinh viên = điểm cao nhất trong các ô ảnh mẫu đã có (tối đa 3) | ArcFace được train với margin theo góc trên vector đã chuẩn hóa, nên cosine chính là thước đo model được tối ưu cho nó. 3 ảnh từ các góc khác nhau giúp nhận ra tốt hơn |
| Ghép cặp 1–1 | Tham lam: xếp các cặp (mặt, sinh viên) đạt ngưỡng theo điểm giảm dần, nhận cặp nếu cả mặt lẫn sinh viên còn trống | Một sinh viên không bị gán cho hai mặt trong cùng ảnh. Chỉ vài dòng code, không cần scipy |
| Gộp nhiều ảnh | Sinh viên có mặt nếu được nhận ở ít nhất một ảnh. Các mặt chưa xác định ở các ảnh khác nhau mà giống nhau đạt ngưỡng thì chung một `person_key` | Người xuất hiện ở hai ảnh không bị đếm hai lần |
| Chạy lại | Phát hiện lại từ ảnh gốc, kết quả lưu thành một lần chạy mới; so với lần chạy đang dùng để ra bảng khác biệt | Dùng được cả khi đã đổi `det_size` hoặc ngưỡng; lần chạy cũ vẫn giữ nên khiếu nại cũ không mất mặt đã gắn |

**Ba ngưỡng riêng trong `config.py`**, mỗi ngưỡng hiệu chỉnh riêng trên bộ ảnh thử rồi chỉnh lại khi có ảnh lớp thật:

| Ngưỡng | Dùng để | Cách chọn |
| --- | --- | --- |
| `MATCH_THRESHOLD` | Nhận một mặt trong ảnh lớp là một sinh viên | Cao nhất trong ba ngưỡng: chọn sao cho không có trường hợp nhận nhầm trên bộ thử |
| `TEMPLATE_SIMILARITY_WARN` | Báo cho admin khi ảnh mẫu mới không giống các ô còn lại (FR-08) | Chỉ để cảnh báo, không tự chặn |
| `GROUP_THRESHOLD` | Gộp các mặt chưa xác định giữa các ảnh của cùng buổi | Hai ảnh chụp cùng lúc nên cùng người thường rất giống nhau; chọn sao cho không gộp nhầm hai người |

**Chỉ thêm khi kiểm thử cho thấy lỗi**

| Kỹ thuật | Thêm khi |
| --- | --- |
| Cắt ảnh thành ô chồng lấn (tiling) | Đã tăng `det_size` mà vẫn sót mặt ở hàng cuối |
| Lọc chất lượng mặt (quá nhỏ, quá mờ) | Có nhận nhầm xuất phát từ mặt kém chất lượng |
| Hai ngưỡng và gợi ý 3 tên gần nhất | Duyệt khiếu nại tốn quá nhiều thời gian |
| Xử lý ngầm (background job) | Đo thực tế thấy quá 30 giây mỗi ảnh |
| Đổi phần nhận dạng sang AdaFace (cùng backbone IResNet) | Nhận dạng kém với mặt xa hoặc mờ dù ảnh mẫu đã tốt |

## Tech stack và thư viện

App dùng Python 3.13, xử lý ảnh hoàn toàn bằng OpenCV. Môi trường tạo bằng conda, không ghim phiên bản thư viện; khi deploy sẽ export file môi trường từ conda. Đã cài thử các thư viện dưới đây cùng nhau trên Python 3.13: model `buffalo_l` tải và chạy được, phát hiện mặt với `det_size` 1280 mất khoảng 1,2 giây mỗi ảnh trên CPU 2 nhân (chưa tính bước nhận dạng từng mặt).

| Thành phần | Thư viện | Dùng để |
| --- | --- | --- |
| Ngôn ngữ | Python 3.13 |  |
| Xử lý ảnh | `opencv-python` | Đọc ảnh (tự xoay theo EXIF), cắt mặt, thu nhỏ, nén JPEG |
| Nhận diện khuôn mặt | `insightface` | Model `buffalo_l` (SCRFD-10GF + ArcFace R50), tự tải khoảng 280MB vào `~/.insightface` ở lần chạy đầu |
| Chạy model | `onnxruntime` | Chạy model ONNX trên CPU |
| Tính toán | `numpy` | Vector 512 chiều, cosine, ghép cặp |
| Giao diện | `streamlit` | Các trang web, upload ảnh, hộp xác nhận, `st.navigation` hiện thêm trang admin sau khi đăng nhập |
| Hiển thị ảnh kết quả | `plotly` | Vẽ khung mặt thành lớp phủ, số và tên hiện khi rê chuột hoặc chạm (`st.image` không có tooltip) |
| CSDL | `sqlalchemy` + SQLite có sẵn trong Python | ORM, bật WAL và `busy_timeout` |
| Kiểm thử, lint | `pytest`, `ruff` | Test `matching.py` và service; kiểm tra, định dạng code |

**Lưu ý về OpenCV:** `insightface` khai báo phụ thuộc `opencv-python`, nên dùng luôn gói này và không cài thêm `opencv-python-headless`. Hai gói cùng cung cấp module `cv2` nên cài cả hai sẽ xung đột. Khi deploy lên server không có giao diện, cần cài thêm thư viện hệ thống `libgl1`.

**Thư viện cài kèm nhưng code không dùng trực tiếp:** Pillow (Streamlit cần), scipy, scikit-image, onnx (insightface cần). Code của app không import các thư viện này.

## Kiến trúc và cấu trúc mã nguồn

App là một process Streamlit, tách 4 lớp: giao diện → nghiệp vụ → nhận diện và dữ liệu. Không có FastAPI, hàng đợi job hay lớp repository riêng, vì phiên bản 1 chưa cần.

**Cấu trúc thư mục**

```
face-attendance/
├── app.py                        # điểm vào: cấu hình trang, đăng nhập, điều hướng (st.navigation)
├── SPEC.md                       # đặc tả này
├── README.md                     # cách tạo môi trường conda, cách chạy
├── .gitignore                    # data/, .streamlit/secrets.toml
├── .streamlit/
│   └── secrets.toml              # tài khoản admin (không commit)
├── ui/                           # tầng giao diện Streamlit
│   ├── auth.py                   # đăng nhập admin
│   ├── components.py             # dùng chung: chọn lớp, chọn sinh viên, ảnh có khung + tooltip (Plotly)
│   └── pages/
│       ├── profile.py            # SV: ảnh mẫu, lịch sử, gửi yêu cầu thay ảnh
│       ├── sessions.py           # SV: kết quả từng buổi, gửi khiếu nại
│       ├── classes.py            # admin: lớp, sinh viên
│       ├── templates.py          # admin: lấp ô từ ảnh lớp, duyệt yêu cầu thay ảnh
│       ├── take_attendance.py    # admin: upload + xác nhận, xóa ảnh, sửa tay, chạy lại
│       └── claims.py             # admin: duyệt khiếu nại
├── core/                         # nghiệp vụ, nhận diện, dữ liệu (không import Streamlit)
│   ├── config.py                 # 3 ngưỡng, det_size, đường dẫn
│   ├── storage.py                # lưu, đọc, xóa file ảnh theo key tương đối
│   ├── db/
│   │   ├── models.py             # các bảng SQLAlchemy
│   │   └── session.py            # engine, session, bật WAL + busy_timeout
│   ├── recognition/
│   │   ├── imaging.py            # đọc ảnh (EXIF), cắt mặt, thu nhỏ bản hiển thị, nén bản lưu trữ (OpenCV)
│   │   ├── engine.py             # bọc InsightFace: ảnh → danh sách mặt (bbox, vector)
│   │   └── matching.py           # cosine, ghép cặp 1–1, gộp nhiều ảnh (hàm thuần)
│   └── services/
│       ├── classes.py            # lớp, sinh viên
│       ├── templates.py          # ô ảnh mẫu, yêu cầu thay ảnh
│       ├── attendance.py         # xử lý buổi, xóa ảnh, sửa tay, chạy lại và so khác biệt
│       └── claims.py             # khiếu nại
├── tests/                        # pytest: matching và các service
└── data/                         # CSDL SQLite + ảnh, tạo khi chạy (không commit)
```

Chạy app từ thư mục `face-attendance/` bằng lệnh `streamlit run app.py`.

**Quy tắc clean code**

- Trang giao diện chỉ gọi service và hiển thị kết quả. Không truy vấn CSDL, không gọi model, không đọc ghi file trực tiếp.
- Service không import Streamlit, nên test được và sau này dùng lại được nếu đổi sang FastAPI.
- Ảnh chỉ được đọc ghi qua `storage.py`; CSDL chỉ lưu key tương đối, không lưu đường dẫn tuyệt đối.
- `matching.py` chỉ gồm hàm thuần: nhận numpy, trả kết quả, không đụng CSDL hay file.
- `engine.py` là một class nhỏ bọc InsightFace, nạp model một lần qua `st.cache_resource` ở tầng giao diện. Chưa tạo interface trừu tượng khi chưa có model thứ hai.
- Mọi ngưỡng và tham số nằm trong `config.py`, không rải rác trong code.
- Tên biến, hàm, class viết bằng tiếng Anh; chữ trên giao diện bằng tiếng Việt. Có type hint đầy đủ.
- Có test cho `matching.py` và cho các luồng trong service: điểm danh, xóa ảnh, khiếu nại, duyệt ảnh mẫu, chạy lại. Không có code chết, code để dành, hay TODO cho tính năng chưa làm.

## Mô hình dữ liệu

CSDL có 11 bảng. Ảnh lưu thành file, các cột `*_key` chỉ chứa đường dẫn tương đối. `embedding` là BLOB 2048 byte (512 số float32, đọc bằng `np.frombuffer`). Khung mặt lưu thành 4 cột số nguyên x1, y1, x2, y2 theo tọa độ ảnh gốc. Ảnh bị xóa chỉ được đánh dấu, không xóa bản ghi, nên không có liên kết nào bị treo.

| Bảng | Trường chính | Ràng buộc, ghi chú |
| --- | --- | --- |
| `classes` | id, name, course\_code, semester, created\_at |  |
| `students` | id, class\_id, student\_code, full\_name | Không trùng (class\_id, student\_code). Chỉ xóa được khi chưa có dữ liệu liên kết |
| `face_templates` | id, student\_id, slot, embedding, image\_key, source, is\_active, created\_at | slot: 1–3. source: class\_photo, student\_request hoặc claim. Mỗi (student\_id, slot) chỉ có 1 bản is\_active; bản bị thay vẫn giữ |
| `template_requests` | id, student\_id, slot, image\_key, embedding, status, created\_at, reviewed\_at | status: pending, approved, rejected hoặc superseded (bị yêu cầu mới hơn thay). Mỗi (student\_id, slot) chỉ có 1 yêu cầu pending |
| `sessions` | id, class\_id, session\_date, current\_run\_id, created\_at | Không trùng (class\_id, session\_date). current\_run\_id trỏ tới lần chạy đang dùng |
| `photos` | id, session\_id, image\_key, uploaded\_at, deleted\_at | deleted\_at khác trống = đã xóa (FR-12); mặt của ảnh đó không còn được tính |
| `recognition_runs` | id, session\_id, det\_size, match\_threshold, created\_at, applied\_at | Mỗi lần xử lý hoặc chạy lại tạo một lần chạy; ghi lại cấu hình đã dùng |
| `detected_faces` | id, run\_id, photo\_id, face\_no, x1, y1, x2, y2, embedding, crop\_key, student\_id, score, person\_key | face\_no đánh liên tục trong một lần chạy của buổi. student\_id trống = chưa xác định |
| `attendance` | id, session\_id, student\_id, status, source, updated\_at | status: present hoặc absent. source: auto, claim hoặc manual. Không trùng (session\_id, student\_id) |
| `claims` | id, session\_id, student\_id, detected\_face\_id, note, status, reason, created\_at, reviewed\_at | detected\_face\_id có thể trống. status: pending, approved, rejected hoặc cancelled. Mỗi (session\_id, student\_id) chỉ có 1 khiếu nại pending |
| `change_log` | id, entity, entity\_id, old\_value, new\_value, reason, changed\_at | entity: attendance hoặc face\_template (FR-17) |

## Kiểm thử và tiêu chí nghiệm thu

Phiên bản 1 được nghiệm thu khi chạy đủ các trường hợp dưới đây trên ảnh nhóm lấy từ mạng, với 0 trường hợp nhận nhầm người và dưới 30 giây mỗi ảnh.

**Nguyên tắc dữ liệu thử:** đăng ký bằng ảnh A, kiểm tra bằng ảnh B của cùng nhóm người, chụp ở lần khác. Nếu đăng ký và kiểm tra trên cùng một ảnh, kết quả sẽ đúng ảo. Ảnh mạng chỉ dùng thử nội bộ.

**Chỉ số ghi lại mỗi lần thử:** thời gian xử lý mỗi ảnh, số mặt phát hiện so với số mặt đếm tay, số người nhận ra so với số người đã đăng ký có trong ảnh, số trường hợp nhận nhầm người.

**Các trường hợp nghiệm thu**

- [ ] Đăng nhập sai mật khẩu bị từ chối; khi chưa đăng nhập không thấy trang admin
- [ ] Admin lấp ô từ ảnh lớp: mỗi mặt được gán đúng sinh viên và đúng ô
- [ ] Sinh viên gửi ảnh có 0 hoặc 2 mặt bị từ chối ngay; ảnh hợp lệ vào hàng chờ duyệt; gửi lại cho cùng ô thì yêu cầu cũ bị thay
- [ ] Duyệt yêu cầu ảnh: ô được thay, ảnh cũ còn trong lịch sử; ảnh của người khác hiện cảnh báo độ giống thấp
- [ ] Ảnh điện thoại bị xoay theo EXIF vẫn phát hiện được mặt
- [ ] Ảnh đông người chụp xa: ghi lại số mặt bị sót với `det_size` 640 và 1280 để chọn cấu hình
- [ ] Hai ảnh cùng buổi có người xuất hiện ở cả hai: số khuôn mặt không bị đếm trùng; số mặt đánh liên tục qua các ảnh
- [ ] Người chưa có ảnh mẫu nằm trong mục chưa xác định, không bị gán tên người khác
- [ ] Xóa ảnh upload nhầm (ảnh buổi khác của cùng lớp): người chỉ có trong ảnh đó quay về vắng; khiếu nại đang chờ vào mặt của ảnh đó bị hủy
- [ ] Khiếu nại được duyệt: điểm danh cập nhật, có bản ghi lịch sử; khiếu nại khác vào cùng mặt tự bị từ chối; khiếu nại chỉ có ghi chú vẫn duyệt được
- [ ] Bổ sung ảnh mẫu rồi chạy lại một buổi cũ: bảng khác biệt đúng; hủy thì không đổi gì; áp dụng thì cập nhật, trạng thái từ khiếu nại giữ nguyên
- [ ] Hộp xác nhận trước khi xử lý hiện đúng lớp, ngày, số ảnh; bấm hủy thì không ảnh nào được lưu. Admin sửa tay trạng thái: có bản ghi lịch sử, xóa ảnh và chạy lại không ghi đè
- [ ] Toàn bộ luồng chạy được trên trình duyệt điện thoại; ảnh kết quả không có chữ, chạm vào khung hiện đúng số mặt và tên
- [ ] `pytest` và `ruff check` chạy sạch

## Giả định

Các điểm sau chưa được nói rõ khi trao đổi; app làm theo như dưới đây cho đến khi có thay đổi.

- Mỗi lớp có tối đa một buổi học mỗi ngày; mọi ảnh upload vào buổi đó đều được gộp kết quả.
- Khiếu nại được duyệt không tự thêm vào ảnh mẫu; admin chủ động bấm nếu muốn dùng mặt đó thay một ô.
- Ảnh bị xóa chỉ được đánh dấu, file vẫn giữ đến hết học kỳ.
- Model `buffalo_l` chỉ dùng cho mục đích phi thương mại (điểm danh nội bộ), đúng điều kiện giấy phép của InsightFace.
