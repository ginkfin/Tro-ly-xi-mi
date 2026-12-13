# Quy trình sử dụng của một tiểu thương

_Bản thống nhất giữa đội Xì Mi và Claude, ngày 13/12/2026. Dùng làm chuẩn khi sửa code demo và đề án. Phần nào chưa chốt thì ghi rõ "chưa chốt"._

## Tổng quan 5 bước (bản triển khai thật trên Zalo OA)

| Bước | Tiểu thương làm gì | Ngân hàng / trợ lý làm gì |
|---|---|---|
| 0. Được giới thiệu | Nghe nhân viên thị trường tại chợ hoặc nhân viên quầy giới thiệu, hoặc tự thấy mục "Trợ lý trên Zalo" trong app ngân hàng | Giải thích trợ lý làm được gì, không làm gì. Không in mã QR của OA lên bảng QR nhận tiền ở sạp (kẻ gian dán đè được) |
| 1. Bật trong app (một lần) | Mở app → "Trợ lý trên Zalo" → đọc giải thích → Đồng ý → chọn tài khoản kinh doanh → xác thực sinh trắc | App hiện mã liên kết 6 số (dùng một lần, hết hạn sau 5 phút) và nút "Mở Zalo" tới đúng OA đã xác thực |
| 2. Làm quen trên Zalo | Gửi mã → bấm "Đúng là tôi" trong app → thử câu hỏi đầu tiên | Xem mục 2 bên dưới (đã chốt) |
| 3. Dùng hằng ngày | Nhắn chữ hoặc nói | Chưa chốt chi tiết |
| 4. Sự cố, ngừng dùng | Mất máy hoặc bị chiếm Zalo: khóa liên kết qua tổng đài, tại quầy, hoặc bằng app trên máy khác. Thôi dùng: hủy liên kết, rút lại đồng ý | Ngắt quyền đọc dữ liệu ngay. Chưa chốt chi tiết |

Nếu chưa dùng app ngân hàng: nhân viên cài app giúp ngay trong 15 phút kích hoạt. Không cho dùng chỉ bằng Zalo, vì tầng 2 và tầng 3 cần xác thực trong app. Giai đoạn đầu chỉ chủ hộ, một tài khoản kinh doanh.

### Màn đồng ý ở bước 1 phải nói rõ

- Trợ lý đọc dữ liệu gì: tiền vào tài khoản kinh doanh, lịch trả nợ khoản vay.
- Trợ lý không làm gì: nguyên tắc "3 không" (không chuyển tiền, không hỏi mật khẩu hay OTP, không gửi link).
- Câu hỏi của khách (đã che tên người, số tài khoản) được gửi tới dịch vụ AI đặt ở nước ngoài.
- Khách rút lại đồng ý được bất cứ lúc nào.

### Xác thực

- Lần sinh trắc lúc liên kết tính là một lần xác thực: mở tầng 2 trong 30 ngày và tầng 3 trong 10 phút.
- Xác thực lại tầng 2 (sau 30 ngày) dùng chung cách của tầng 3: ngân hàng đẩy thông báo chờ xác nhận vào app, khách xác thực sinh trắc. Trợ lý không gửi link hay nút.

## 2. Làm quen trên Zalo (đã chốt)

Mục tiêu: trong khoảng 2 phút, khách hiểu (1) đang nói với AI của đúng ngân hàng mình, (2) trợ lý không bao giờ đòi tiền, mật khẩu hay OTP, (3) hỏi được ngay và câu trả lời có ích.

Nguyên tắc viết tin:

- Mỗi tin tối đa 4 dòng; mỗi lần chỉ hỏi một câu.
- Cho thấy ích lợi trước, cài đặt sau.
- Khách chọn bằng cách nhắn số; không gửi link.
- Không hỏi xưng hô: lấy từ hồ sơ khách hàng, khách sửa được bằng một câu ("gọi tôi là anh").
- Mã chống giả mạo không nằm trong bước làm quen (đề án ghi đây chỉ là lớp phụ).

| # | Khi nào | Trợ lý nhắn (ví dụ chị Lan) |
|---|---|---|
| A | Khách gửi mã | "Em nhận được mã rồi. Chị mở app Ngân hàng Demo, bấm **Đúng là tôi** để hoàn tất nha." |
| B | Khách đã xác nhận trong app | "Chào chị Lan! Em là **trợ lý AI** của Ngân hàng Demo, không phải người thật. Em đã nối với tài khoản kinh doanh đuôi 1234 của chị. Em chỉ xem giúp chị: **không chuyển tiền, không hỏi mật khẩu hay OTP, không gửi link**. Ai nhắn kiểu đó là giả mạo nha chị." |
| C | Ngay sau tin B | "Chị thử hỏi em một câu nha, ví dụ: _Sáng giờ bán được bao nhiêu?_ Gõ hoặc bấm micro trên bàn phím Zalo rồi nói cũng được." (câu mẫu đổi theo ngành hàng) |
| D | Khách hỏi | Trả lời bằng số liệu thật |
| E | Sau câu trả lời đầu tiên | "Chị có muốn mỗi tối 6 giờ em nhắn tổng kết tiền vào trong ngày không? Nhắn **1** là có, **2** là không." |
| F | Khách chọn xong | "Em còn giúp được: hỏi có khoản tiền nào vào chưa, nhắc lịch trả tiền mối, xem khoản vay. Cần người thật thì chị nhắn _gặp nhân viên_." |

Tình huống lệch kịch bản:

- Mã sai hoặc hết hạn: báo hết hạn, nhắc mở app lấy mã mới. Sai nhiều lần thì khóa mã đó.
- Người chưa liên kết nhắn vào OA: chỉ trả lời thông tin chung (biểu phí, cách bật), không đụng dữ liệu tài khoản.
- Khách nói "gọi tôi là anh": đổi xưng hô ngay.
- Khách hỏi khoản vay ngay lúc làm quen: trả lời luôn, vì lần sinh trắc lúc liên kết còn trong 10 phút.
- Khách im sau tin C: không nhắc lại, không gửi tin chủ động nào.
- Khách gửi tin thoại: chuyển thành chữ rồi xử lý như thường.
- Các phiên sau: lời chào chỉ một dòng ngắn báo đây là trợ lý AI (Thông tư 53/2026), không lặp nguyên văn tin B.

### Bốn điểm đã chốt (13/12/2026)

1. Có bước "Đúng là tôi" trong app, để chặn kiểu lừa "đọc mã cho em" rồi nối Zalo của kẻ gian vào tài khoản của khách.
2. Tổng kết cuối ngày mặc định tắt; mời khách bật ở tin E.
3. Khách im quá 7 ngày (giới hạn gửi tin tư vấn qua API của OA, theo nguồn bên thứ ba, cần đối chiếu tài liệu chính thức của Zalo): tạm dừng tổng kết tối, khách nhắn bất kỳ câu nào thì gửi lại. Chỉ riêng nhắc kỳ trả nợ đi bằng tin mẫu ZBS (tốn phí, khung 6–22 giờ).
4. Bản demo giữ menu chọn hộ mẫu để BGK thử nhanh, và thêm đường liên kết bằng mã: lấy mã và bấm "Đúng là tôi" trên trang "app Ngân hàng Demo" của Streamlit.

### Bản demo (Zalo Bot Platform) — cập nhật 13/12/2026

BGK chỉ được phát **mã QR của bot** (không phát phiếu hướng dẫn), nên bot phải tự dẫn dắt từ đầu.

Đã làm:

- Quét QR → bot nói rõ bản dự thi, dữ liệu giả lập, và giải thích: ngoài đời bước này làm trong app; ở demo, bạn nhận vai một chủ hộ đã bật sẵn → menu 3 hộ.
- Chọn hộ lần đầu → tin *[Mô phỏng màn hình app]* "Liên kết với tài khoản Zalo ‹tên›? 1 – Đúng là tôi, 2 – Không phải tôi".
- Đúng là tôi → tin B (chào, báo AI, "3 không") + tin C (mời hỏi thử một câu theo hộ, nhắc micro bàn phím Zalo).
- Sau câu trả lời có số liệu đầu tiên → tin E (mời bật tổng kết 18 giờ, nhắn 1/2) → chọn xong là tin F (giới thiệu thêm, nhắc "menu").
- Phiên sau: chào một dòng. Lệnh `menu`; lệnh `/khoanla` (người trình diễn) mô phỏng khoản lạ.
- `/ho <tên>` (người trình diễn) chọn thẳng, không qua bước liên kết.

Chưa làm: liên kết bằng mã 6 số qua trang "app Ngân hàng Demo" trên Streamlit; mô phỏng luật 7 ngày cho tin chủ động.

## Chức năng cho tiểu thương (thêm 13/12/2026)

| Chức năng | Ghi chú |
|---|---|
| Hướng dẫn dịch vụ (16 chủ đề, `dich_vu.py`) | Chỉ hướng dẫn, không làm thay: QR nhận tiền, loa báo tiền, khi khách đưa bill, tài khoản đúng tên hộ, chuyển tiền/hóa đơn trong app, nộp tiền mặt, mất điện thoại/thẻ, chuyển nhầm/bị lừa, quên mật khẩu, vay vốn, thấu chi, gửi tiết kiệm, mở tài khoản, giờ làm việc/tổng đài (1800 0000, giả lập), hủy liên kết. Bộ lọc không chặn câu hỏi cách làm |
| Lãi suất tiết kiệm | Bảng giả lập, tính tiền lãi cuối kỳ |
| Báo tiền vào theo ngưỡng | "Báo em khi có khoản từ 500 ngàn trở lên", tối thiểu 50.000 đồng, 7–21 giờ |
| Cảnh báo khoản lạ | So với nhịp bán của chính hộ (> 10 lần khoản điển hình, > 3 lần mức cao, > 2 triệu); nhắc chiêu "chuyển nhầm" |
| Đối chiếu ảnh bill | Claude đọc số tiền, giờ, ngày trên ảnh; trợ lý tra tài khoản. Định dạng tin ảnh của Zalo Bot chưa kiểm chứng bằng tin thật |
| Menu | Danh mục việc trợ lý làm được |

Bỏ qua (không hợp tiểu thương hoặc trái nguyên tắc): tỷ giá, thẻ tín dụng, tra số dư, khuyến mãi, mở tài khoản/vay ngay trong Zalo. Chưa làm: tìm chi nhánh/ATM, khảo sát hài lòng một chạm.

## Còn phải làm rõ

- Bước 3: Dùng hằng ngày (tin chủ động, gặp nhân viên, giới hạn gửi tin).
- Bước 4: Sự cố, ngừng dùng.
