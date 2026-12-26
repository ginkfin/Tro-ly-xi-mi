# Trợ lý Tiểu thương – Ngân hàng ngay trong khung chat Zalo

Bản mẫu **Cấp 3 – MVP chạy được** của đội **Xì Mi**, cuộc thi AIC 2026 (Nhóm 2 – Trải nghiệm khách hàng và dịch vụ ngân hàng số).

Trợ lý AI giúp chủ hộ kinh doanh ít kỹ năng số hỏi ngân hàng bằng tin nhắn chữ hoặc tin thoại tiếng Việt:
tra tiền vào theo số tiền và khung giờ, tổng kết tiền vào, xem khoản vay và biểu phí, đặt lời nhắc (hiểu cả ngày Âm lịch),
gợi ý đúng lúc nhờ học máy phân cụm hộ theo nhịp dòng tiền.

> “Ngân hàng A” là tên giả định. Giao diện không dùng logo Zalo hay logo ngân hàng thật.
> **Dữ liệu 100% giả lập bằng code**; hợp đồng mẫu và biểu phí là văn bản giả lập. Không dùng dữ liệu thật của khách hàng.

## Ba nguyên tắc
1. AI chỉ đọc dữ liệu. Hệ thống **không có hàm chuyển tiền** để gọi nhầm.
2. Mọi lệnh chuyển tiền vẫn xác thực trong app ngân hàng.
3. Con số lấy từ truy vấn (hàm nghiệp vụ), không do AI tự viết.

## Bản cập nhật 26/12/2026
Sau hai đợt đóng vai (đợt 1: chủ quán bún; đợt 2: bà bán rau chỉ có tiền mặt, sạp vải, tạp hóa trên 1 tỷ, vợ chồng dùng hai máy, con cài giùm mẹ) và hỏi ý từng mảng chuyên môn (UX, AI, ngân hàng mở, thuế, bảo mật, vận hành), đội đổi cách bot nói chuyện. Lõi tính toán
giữ nguyên; phần thêm nằm ở tệp riêng, tắt được bằng `XI_MI_TIN_GON=0`.

| Tệp | Việc |
|---|---|
| `them_26_12.py` | Lớp `ThemMoi` (KenhZalo kế thừa): **chốt** sổ (chuyển khoản → hỏi tiền mặt → một con số → hỏi khoản chưa chắc), chốt bù hôm qua, chốt sau nửa đêm, tiền chợ và “hôm nay lời bao nhiêu”, mời người nhà, xuất Excel, báo rõ khi một ngân hàng nghẽn |
| `ho_moi.py` | **Mở sổ không cần nối ngân hàng** (“chị Hạnh bán bún bò” → sổ riêng, lưu lại qua các lần bật bot); hai máy ghi trùng thì hỏi lại; “à nhầm 1tr8”; xem ai ghi, xóa đúng dòng; **dán tin báo tiền vào** của ngân hàng (quy tắc đọc, không gửi AI); số **từ đầu năm** để canh mốc 1 tỷ; bán được bao nhiêu theo tuần, tháng, quý, năm; ngày nào đông nhất; thuế từng quý; nhắc chốt đúng giờ đã chọn |
| `sao_ke_pdf.py` | Sao kê **PDF**: AI chép từng dòng, máy cộng lại rồi so với số tổng (hoặc số dư) in trong file. Không khớp thì không ghi |
| `ghi_nhieu.py` | Một câu nói nhiều khoản (“tiền mặt hai triệu ba, trả tiền thịt một triệu tám, chú Bảy còn thiếu 135”) → tách từng khoản. Quy tắc trước, câu khó mới nhờ AI; số tiền AI đọc phải có trong câu khách nói, không thì bỏ; chủ quán nhắn **đúng** mới ghi |
| `doan_loai.py` | Đoán loại tiền từ nội dung chuyển khoản (tiền bán, người nhà, vay mượn, hụi, đặt cọc, hoàn tiền, trả nợ) để chủ quán chỉ cần nhắn **đúng**. AI trước, quy tắc dự phòng. Không tự loại khoản nào |
| `hoi_dap.py` | Câu soạn sẵn về chính Xì Mi: lừa đảo, phí, có báo thuế không, ai xem được, nối được ngân hàng nào, bị người lạ gửi link… Trả lời được cả trước khi nối ngân hàng; câu lạ thì AI chỉ CHỌN câu trả lời, không tự viết |
| `xuat_so.py` | Sổ doanh thu ra Excel theo mẫu Thông tư 152/2025: **S1a-HKD** (hộ từ 1 tỷ trở xuống) hoặc **S2a-HKD** (trên 1 tỷ, có dòng thuế GTGT, TNCN); cả năm + từng tháng, gửi thẳng tệp qua `sendFile` |
| `ai_viettel.py` | Đầu nối **AI của Viettel** (Model Hub: VAI-1.3 cho chữ, Qwen3-VL cho ảnh, vai-stt cho giọng nói) và cơ chế **xếp hàng nhiều AI**: cái này lỗi thì sang cái kia, hỏng khóa thì bỏ hẳn, hết cả thì quy tắc trả lời. Khóa `VIETTEL_API_KEY`, thứ tự `AI_UU_TIEN` (mặc định `claude,gemini,viettel`: Viettel đứng cuối vì mới thử bằng máy chủ giả, **chưa chạy với khóa thật**) |
| `so_sanh_ai.py` | Đo các AI đang có khóa trên cùng 75 câu và 1 ảnh, ghi ra `so_sanh_ai.md` |
| `tao_mau_demo.py`, `mau_demo/` | Sao kê Excel của Ngân hàng D và ảnh lịch sử của Ngân hàng E (giả lập) cho màn “một hộ 5 ngân hàng” |
| `kiem_thu_26_12.py` | Bộ kiểm cách chạy mặc định mới; `kiem_thu_tu_dong.py` gọi luôn bộ này ở cuối |

**Vá sau khi soát (26/12):** máy vào sổ bằng **mã mời** (người nhà) không mời thêm người, không gỡ được máy khác, kể cả khi xem thử hộ mẫu rồi
quay về sổ; nhắn **đúng** để nhớ người gửi thì bot **báo đúng số doanh thu năm giảm** (nhãn nhớ người áp cả các khoản cũ của người đó); hỏi
“làm sao để khỏi vượt 1 tỷ”, “giữ doanh thu dưới 1 tỷ” thì từ chối và chỉ cách đúng luật, kể cả khi tắt AI; ví GrabPay / Moca không bị coi là sàn
(sàn mới khấu trừ thuế thay); câu hỏi đáp về TNCN (giảm 30% năm 2026–2027), trừ chi phí (Luật 33/2026 từ 2027), mẫu sổ S2a sửa cho đúng; thứ tự AI
mặc định để Viettel sau cùng. Kiểm ở mục S của `kiem_thu_26_12.py`.

**Vá sau buổi thử 26/12 sáng:** nói “**khoản 2 triệu hôm qua là tiền mẹ gửi**” (hay “tiền riêng”, “không phải tiền bán”, “tôi tự chuyển”, “là tiền bán”) → bot tìm đúng khoản, đưa giờ, ngân hàng, người chuyển, nội dung, **hỏi xác nhận rồi mới đổi** (trước đây câu này rơi vào AI, AI nói “đã ghi nhận” mà sổ không đổi). AI bị chặn cứng khi nói đã ghi nhận, đã tách, sẽ loại trừ, đã sửa, đã xóa mà không có hàm ghi nào, hoặc nói không xem được tên người chuyển; hàm `khoan_chua_ro` của AI giờ có người chuyển (đã che) và nội dung. Đang chờ ghi sao kê mà nhắn “**liệt kê**” → liệt kê giao dịch, file vẫn chờ; nhắn câu khác thì sau đó nhắn “**ghi sao kê**” là ghi, khỏi gửi lại file. “Các khoản đó của ai, nội dung gì” → hỏi từng khoản có người chuyển và nội dung. Giữ lại phần hay của bản trước: tổng ngày, tuần, tháng có dòng **theo ngân hàng** và **giờ đông khách**. “dòng tiền tháng này” ra thu chi; “khoản nào chưa rõ”, “sao doanh thu năm lại giảm”, “bạn là AI à”, “mỗi tháng bao nhiêu tiền”, “khác gì app ngân hàng”, “không muốn cho xem ngân hàng nữa” có câu trả lời bằng quy tắc.

Đổi ở phần cũ: cả 3 ngân hàng giả lập mặc định dùng **luồng chuyển hướng** (Thông tư 64, Phụ lục 01 mục 3 chỉ mô tả luồng này cho API xem thông tin), mã ủy quyền sống
**180 giây**; bot **không tự đọc ngân hàng** khi khách chưa hỏi; AI có thêm công cụ `chot_so_hom_nay`, `thue_nam`, `khoan_chua_ro`, `ghi_tien`, `hoi_dap` và bỏ lời dặn cũ “tiền
vào chưa phải doanh thu tính thuế”; ảnh mã QR vẽ trên máy rồi gửi thẳng, không qua dịch vụ ngoài; phân loại giao dịch nhanh gần 3 lần.

Đo trên laptop của đội (26/12, dữ liệu giả lập, câu do đội tự soạn): một câu lệnh thường mất khoảng 0,4 giây; 160 máy Zalo cùng nhắn “chốt” đều được trả lời, khoảng 8.500 lượt mỗi giờ
với một tiến trình; một tuần 25 tin nhắn của chị Lan chỉ 1 tin cần AI; sao kê PDF 40 dòng đọc mất 8 giây, tổng khớp, file bị sửa số tổng thì bị từ chối; bốn tin thoại tiếng Việt (giọng máy đọc) nghe đúng cả bốn; trên 75 câu đội tự soạn, có AI (Gemini Flash-Lite) thì đoán loại tiền đúng 59/60, tách câu nói liền 8/8, hiểu câu hỏi lạ 7/7, đọc ảnh 6/6 khoản; chỉ quy tắc thì 49/60, 3/8, 2/7 và không đọc được ảnh.
## Chế độ bên thứ ba – Open API nhiều ngân hàng (bản Chung kết, mặc định)
Sau góp ý Vòng 2, Xì Mi chạy như một **bên thứ ba** (không phải ngân hàng): xem tiền vào ở **nhiều ngân hàng** của cùng một hộ
qua **Open API nhóm (b)** theo Thông tư 64/2024/TT-NHNN, khi khách đồng ý trong app của từng ngân hàng.

| Phần | Tệp | Vai trò |
|---|---|---|
| 3 ngân hàng giả lập (A, B, C) | `open_api_gia_lap.py` | **Mặc định cả 3 dùng luồng chuyển hướng** (Thông tư 64, Phụ lục 01 mục 3: đường dẫn mở app / trang ngân hàng → mã ủy quyền PKCE, 1 lần, 180 giây). Mã còn giữ hai kiểu ngoài mẫu, bật bằng `XI_MI_KIEU_DONG_Y`: **B – duyệt trên app** (luồng tách rời kiểu CIBA: app B hiện yêu cầu kèm 3 số, khách chọn đúng **số khớp** Xì Mi hiện trên Zalo + PIN; sai số là hủy); **C – mã qua tin nhắn** (khách nhắn Xì Mi số tài khoản → C nhắn mã 6 số tới số điện thoại đăng ký ở ngân hàng → khách nhắn mã vào Zalo; 5 phút, sai 5 lần là hủy). Cả 3 cùng ra access_token 1 giờ + refresh_token tới hết sự đồng ý (tối đa 180 ngày; chỉ lưu bản băm) → tài khoản, lịch sử giao dịch; mỗi ngân hàng một định dạng; ghi nhật ký mọi lần đọc; **không có API chuyển tiền** |
| Lớp gom của Xì Mi | `ket_noi_ngan_hang.py` | Kết nối theo kiểu của từng ngân hàng (đường dẫn / yêu cầu trên app / mã qua tin nhắn), **nhận ra hộ từ tên chủ tài khoản ngân hàng trả về** (máy Zalo mới không phải liên kết bằng mã nữa), thu hồi, chuẩn hóa 3 định dạng về một bảng, nhận ra tiền tự chuyển giữa tài khoản của chính chủ hộ |
| Hòm thư của Xì Mi | `hom_thu_xi_mi.py`, `dia_chi_demo.py` | Địa chỉ ngân hàng chuyển khách về sau khi Đồng ý (cổng 8503, bot tự mở): nhận mã ủy quyền, hiện “quay lại Zalo”. Không phải website. `dia_chi_demo.py`: một chỗ đặt địa chỉ máy (`XI_MI_DIA_CHI`) cho bot, app ngân hàng, API HTTP |
| Bot Zalo | `kenh_zalo.py` | Máy Zalo mới: chào + **chọn 1 trong 3 ngân hàng** để cho xem; đồng ý xong là Xì Mi nhận ra hộ (không còn bước số điện thoại + mã liên kết; giám khảo vẫn nhắn mã trên phiếu để vào thẳng). Lệnh “kết nối ngân hàng” (gửi đường dẫn chuyển hướng), “ngân hàng đã kết nối”, “thu hồi ngân hàng …”; báo kết quả (đồng ý / từ chối / chọn sai số / hết hạn) và khi khách thu hồi trong app; tổng kết chia theo ngân hàng |
| File sao kê qua Zalo | `sao_ke.py` | Chủ hộ gửi file sao kê **Excel (.xlsx) / CSV / .xls dạng HTML** vào Zalo (sự kiện `message.file.received`). Đọc không cần AI, không cần thư viện ngoài: dò dòng tiêu đề theo tên cột hay gặp, đọc tên ngân hàng, chủ TK, số TK. Ngân hàng **chưa nối** → phân loại như mọi tài khoản, hỏi xác nhận rồi lưu như một tài khoản (sổ, tách tiền hàng, thuế đều tính); ngân hàng **đang nối** → **đối soát** từng khoản với dữ liệu Open API (khớp / thiếu / lệch số cùng mã giao dịch = file bị sửa). App ngân hàng giả lập có nút **Tải sao kê (Excel)** ở mục Lịch sử |
| App ngân hàng + điện thoại giả lập | `app_ngan_hang.py`, `giao_dien_dt.py` | Giao diện **Điện thoại** = một **điện thoại giả lập** (chủ máy: chị Lan / anh Tâm / cô Hoa, chọn dưới khung): màn hình chính có app Ngân hàng A, B, C và Tin nhắn; **thông báo trượt xuống kèm tiếng “ting”** khi Ngân hàng C nhắn mã hay app B có yêu cầu chờ duyệt; app Tin nhắn (mã được tô, nút chép mã); app B có màn **duyệt yêu cầu** (chọn số khớp + bàn phím PIN); bấm đường dẫn của Ngân hàng A trên laptop → **app A tự mở trên điện thoại giả lập** (tab trình duyệt báo đã chuyển sang điện thoại; không mở điện thoại thì trang web như cũ). Đăng nhập app bằng vân tay (giả lập) hoặc mật khẩu. Màn **Ứng dụng được phép xem** (cách đồng ý, hạn, nhật ký, thu hồi). Giao diện **Máy tính** (kiểu ngân hàng điện tử trên web; mở thẳng: `http://localhost:8502/?gd=may_tinh`) giữ trang đăng nhập chọn ngân hàng |
| API HTTP (tùy chọn) | `api_http.py`, `chay_open_api.bat` | Cùng API qua HTTP, có trang `/docs` cho ban giám khảo xem: đủ 3 kiểu đồng ý (`/authorize` + `/token`; `/consents/app` → số khớp → hỏi kết quả; `/consents/otp` → `/consents/otp/{ma}/verify`), kèm mục *Chỉ cho demo* (khách duyệt trong app, xem tin nhắn ngân hàng gửi) |

**Tách bạch tiền hàng (`tach_bach.py`).** Từ 2026, tiền vào tài khoản kinh doanh đã khai với cơ quan thuế được dùng làm dữ liệu
xác định doanh thu, trừ khi chứng minh được là giao dịch cá nhân. Xì Mi tách theo 3 tầng, không đoán:
- *Tầng 1 – chỉ cần Open API Thông tư 64*: mặc định mọi khoản vào là tiền hàng (như cơ quan thuế); loại ra khi là tự chuyển,
  giải ngân, hoàn tiền, hoặc chủ hộ đánh dấu tiền cá nhân (bot nhớ luôn người đó).
- *Tầng 2 – mã QR quầy có ghi chú in sẵn `TIEN HANG`* (Xì Mi tự tạo, mọi ngân hàng, miễn phí): khoản có ghi chú đó là tiền hàng.
- *Tầng 3 – tài khoản định danh*: tiền vào qua số phụ "tiền hàng" là tiền hàng chắc chắn (ngân hàng ghi, không sửa được).
  A và B có dịch vụ này; **C cố ý không có** – C vẫn nhận ra tiền hàng nhờ tầng 2.
Bot chỉ hỏi khoản ≥ 200 ngàn không có dấu hiệu nào (chủ hộ tự đổi: **chỉ hỏi khoản từ 500k**). Lệnh trên Zalo:
**tách tiền hàng**, **xem khoản chưa rõ**, **mã QR quầy** (tạo ảnh VietQR in được – `ma_qr.py`), **danh sách giải trình**.

**Thuế và doanh thu (bản trước chung kết).** Mọi lệnh dưới đây chạy bằng quy tắc, không gọi AI, không tính lượt AI:
- **thuế năm nay** (`thue_ho.py`, số liệu luật ở `cau_hinh_thue.py`): doanh thu năm = tiền hàng các ngân hàng đang xem + tiền mặt
  tự ghi, so với ngưỡng 1 tỷ; vượt thì ước tính GTGT (tỷ lệ × **toàn bộ** doanh thu) và TNCN (tỷ lệ × phần vượt 1 tỷ, rồi giảm 30% số thuế năm 2026–2027 theo Nghị quyết
  43/2026/QH16, Nghị định 398/2026/NĐ-CP) theo ngành. Năm 2026, khoản bán có xuất hóa đơn cho hàng hóa, dịch vụ thuộc diện
  giảm được giảm 20% tỷ lệ GTGT (Nghị quyết 204/2025/QH15) – bot hiện cả số chưa giảm và số nếu có hóa đơn. Hạn thông báo doanh thu,
  khai quý rơi vào cuối tuần, ngày lễ, Tết thì dời sang ngày làm việc kế tiếp (năm 2026: 01/02/2027; quý 1 không bao giờ là 30/4).
  Căn cứ đã đối chiếu văn bản gốc ghi ở đầu `cau_hinh_thue.py`.
  Bot tự báo khi doanh thu năm chạm 80% / 90% / 100% ngưỡng (mỗi mốc một lần mỗi năm).
- **tiền mặt hôm nay 1tr2**, **xem tiền mặt**, **xóa tiền mặt vừa ghi**: ngân hàng không thấy tiền mặt, chủ hộ tự ghi để cộng vào
  doanh thu. “rút tiền mặt …” không bị ghi.
- **Tiền ví điện tử** (loa MoMo…): **tiền momo hôm nay 800k**, **xem tiền ví**, **xóa tiền ví vừa ghi** – khách trả vào ví của chủ
  hộ thì ngân hàng không thấy, chủ hộ báo để cộng vào doanh thu (một lần). Theo sao kê ACB thật (23/12/2026): tiền qua MoMo mang tên
  công ty ví “CTCP DICH VU DI DONG TRUC TUYEN”; chủ ví rút về có nội dung “RUT TIEN TU VI MOMO”. Khoản rút ví về → bot luôn hỏi:
  tiền đã báo (không cộng lại) / chưa báo (cộng) / tiền riêng. Khoản qua công ty ví không có lựa chọn “nhớ người này” (mọi người
  chuyển qua ví ra cùng một tên). Tên công ty ví khác (ShopeePay, ZaloPay…) thêm vào `CONG_TY_VI` trong `cau_hinh_thue.py` khi đã
  kiểm bằng sao kê thật.
- Tiền **sàn TMĐT** trả doanh thu (giả lập: Shopee trả cô Hoa mỗi thứ Hai) **vẫn tính vào doanh thu năm**: ngưỡng 1 tỷ cộng mọi
  kênh bán (Nghị định 68/2026 sửa bởi 141/2026). Sàn đã khấu trừ thuế thay (Nghị định 117/2025), nên khi ước tính thuế Xì Mi trừ
  phần đó ra; cả năm từ 1 tỷ trở xuống thì nhắc hộ xin hoàn. Tiền sàn trả về đã trừ phí, nên doanh thu thật trên sàn cao hơn.
- **Rút ví về / nộp tiền mặt vào tài khoản** (nội dung `RUT TIEN TU VI`, `NOP TIEN MAT`…): không tính là bán hàng trong ngày, bot
  hỏi chủ hộ tiền đó đã báo / đã ghi chưa (liệt kê các lần đã báo từ lần trước, kèm chênh lệch). Cụm nộp tiền mặt CHƯA kiểm bằng sao
  kê thật.
- **Tự chuyển**: chắc chắn khi số tài khoản là tài khoản đã kết nối của chủ hộ, hoặc ghép được khoản tiền ra đi đúng vào tài khoản
  nhận trong 5 phút. Chỉ trùng họ tên → vẫn coi là tự chuyển nhưng hỏi chủ hộ một lần (có thể là khách trùng tên), nhớ theo tài khoản.
- **Kiểm tên chủ tài khoản** khi kết nối: bỏ dấu, bỏ tiền tố “Hộ kinh doanh” (Thông tư 25/2025: tài khoản hộ kinh doanh đặt tên theo
  giấy phép) rồi mới so với tên chủ hộ.
- **gia hạn ngân hàng A**: còn ≤ 7 ngày bot tự nhắc (lần hai khi còn 1 ngày); đồng ý xong có vé mới rồi mới hủy vé cũ.

**Bảy tính năng leader chốt (24/12/2026).** Đều chạy bằng quy tắc trên Zalo (trừ phần đọc ảnh cần AI), có kiểm thử mục 15:
- **Sổ nợ nối với doanh thu.** Bán chịu là doanh thu **ngày bán**, dù chưa thu tiền (Nghị định 68/2026 Điều 5 khoản 1). Ghi nợ →
  bot hỏi bán hôm nay hay ngày khác (nợ cũ: nhắn ngày, hoặc “năm trước” – doanh thu thuộc năm trước, không cộng năm nay) rồi cộng
  vào doanh thu đúng ngày (nguồn tự ghi `ban_chiu`). Gạch nợ → hỏi **tiền mặt / chuyển khoản / ghi nhầm**: chuyển khoản thì đánh dấu
  khoản tiền vào tương ứng (cùng số tiền, sau lúc ghi nợ, trong 7 ngày) là **khách trả nợ** (`thu_no`, không cộng lần nữa); chưa thấy
  tiền về thì nhớ để hỏi khi tiền về; ghi nhầm thì bỏ luôn phần doanh thu bán chịu. Khoản nợ ghi **trước** khi dùng Xì Mi (sổ nợ mẫu,
  hoặc ghi ở bản cũ) chưa được tính lúc bán → khi khách trả mới ghi, nhưng vào **ngày bán** (ngày ghi nợ – Nghị định 68 Điều 5;
  bán năm trước thì là doanh thu năm trước, không cộng năm nay; nguồn `no_cu`), đúng một lần.
- **Khách trả hàng.** “chị Ba trả lại hàng 100k”, “khách trả 2 món 60k” → trừ doanh thu ngày trả (hàng bán bị trả lại không tính
  doanh thu – cùng điều). Khách đang nợ → hỏi hoàn tiền hay bớt vào nợ; phần nợ cũ chưa tính thì bớt mà không trừ. “Chị Ba trả 100
  ngàn” (không có chữ hàng/đồ/món/hoàn tiền) vẫn là gạch nợ.
- **Tin đòi nợ kèm mã QR đúng số tiền.** “nhắc anh Tư trả nợ” → bot gửi một tin soạn sẵn (số tiền, số tài khoản, nội dung
  `TRA NO ANH TU`) và ảnh mã VietQR có sẵn số tiền + nội dung; **chủ hộ tự chuyển tiếp**, bot không nhắn khách. Xì Mi tự tạo chuỗi VietQR
  và **vẽ ảnh PNG ngay trên máy** (`ma_qr.py`), gửi thẳng tệp qua `sendPhoto`: không dịch vụ nào bên ngoài thấy số tài khoản. Máy thiếu thư viện `qrcode` mới dùng
  dịch vụ công khai (`api.qrserver.com`, `quickchart.io`). Khi tiền về có nội dung `TRA NO …`, bot nhận ra người trả để gạch sổ. Thử bằng tài khoản thật: xem `DOC_TRUOC_KHI_CHAY.md`.
- **Chốt sổ xong hỏi tối đa 2 khoản chưa rõ** từ lần chốt trước (lớn nhất trước), nhắn số là trả lời; khoản còn lại vẫn tạm tính.
- **Nhắc hạn**: còn 7 ngày và 1 ngày tới hạn báo doanh thu năm (2026: 01/02/2027) – kèm con số để điền; hộ trên 1 tỷ thêm nhắc khai
  thuế quý (hạn cuối tháng đầu quý sau, rơi vào cuối tuần / ngày lễ thì dời sang ngày làm việc kế tiếp). Bot không nộp thay (phải là đại lý thuế).
- **Ngày thiếu**: mỗi tuần một lần, các ngày không có tiền vào nào và không ghi gì → hỏi nghỉ bán hay quên ghi tiền mặt. Lệnh:
  **tiền mặt ngày 15/12 500k**, **nghỉ ngày 15/12**, **tôi nghỉ chủ nhật** (nhớ thứ nghỉ cố định), **bỏ nghỉ chủ nhật**.
- **Dữ liệu là của chủ hộ**: **Xì Mi giữ gì của tôi**; **sửa khoản 200k** (đổi nhãn một khoản: tiền hàng / cá nhân / tự chuyển /
  khách trả nợ / bỏ nhãn – không sửa số tiền hay ngày ngân hàng báo); **quên người**; **xóa tiền mặt ngày 15/12**; **sổ doanh thu**,
  **sổ doanh thu tháng 11**, **sổ doanh thu cả năm** – sổ theo mẫu S1a-HKD (Thông tư 152/2025/TT-BTC, Điều 4) gửi bằng tin chữ; **xuất sổ Excel** gửi
  tệp để in, tổng các tháng khớp “thuế năm nay”. Hủy liên kết máy cuối → có lựa chọn **gửi sổ năm nay + sổ nợ còn lại trước rồi mới xóa** (hộ giữ sổ
  ít nhất 5 năm – Thông tư 152, Điều 3 khoản 2); xóa cả sổ nợ.
- **Ngân hàng chưa nối**: gửi ảnh chụp **lịch sử giao dịch** → AI đọc các khoản tiền vào, bot liệt kê, chủ hộ nhắn **1** (ghi hết),
  **bỏ 2 4** (bỏ khoản 2, 4) hoặc **0** → ghi như **tự khai** (nguồn `anh_nh`; ảnh sửa được nên chủ hộ chịu trách nhiệm). Ảnh của
  ngân hàng đang nối → không ghi (tránh cộng 2 lần); khoản đã ghi từ ảnh trước → bỏ qua; **xóa ảnh ngân hàng vừa ghi**. Ảnh được gửi
  nguyên cho AI đọc (không che trước được) – khác các câu hỏi thường. Đọc ảnh dùng Claude, hoặc Gemini nếu chỉ có khóa Gemini (gói
  miễn phí: Google được dùng dữ liệu gửi lên → đừng gửi ảnh thật của khách).
- **File sao kê**: gửi file Excel/CSV vào Zalo → ghi (ngân hàng chưa nối) hoặc đối soát (ngân hàng đang nối) – xem bảng trên.

**Vận hành và dữ liệu (bản trước chung kết).**
- Mỗi máy Zalo tối đa `XI_MI_GIOI_HAN_AI` câu cần AI mỗi ngày (mặc định 10; `0` = không giới hạn, chỉ dùng khi tập dượt).
  Hết lượt → trả lời bằng bộ quy tắc tới 0 giờ. `/batdau` đếm lại từ 0.
- Quy định tin chủ động của Zalo OA: khách im quá 48 giờ → báo tiền vào gộp 1 tin/ngày (từ 18 giờ); quá 7 ngày → dừng tin chủ động.
- Vé (token) ngân hàng lưu **mã hóa** (`ma_hoa_ve.py`, Fernet). Khóa: `XI_MI_KHOA_VE` trong `.streamlit/secrets.toml` nếu có, không
  thì bot tự tạo `du_lieu_zalo/khoa_ve_xi_mi.key` (không lên GitHub; mất tệp này thì phải kết nối ngân hàng lại).
- Thu hồi một ngân hàng → xóa các khoản đã đánh dấu thuộc ngân hàng đó; hết hạn 180 ngày → giữ 30 ngày chờ gia hạn rồi xóa;
  hủy liên kết máy Zalo **cuối cùng** của hộ → thu hồi mọi vé ở ngân hàng và xóa toàn bộ dữ liệu phía Xì Mi của hộ.
- Ảnh mã QR quầy và mã QR đòi nợ gửi thẳng tệp từ máy (`sendPhoto`, `sendFile` của Zalo Bot nhận tệp tải lên: tối đa 10 MB và 50 MB; đọc tài liệu Zalo ngày 26/12).
- Kết nối ngân hàng cần **bot đang chạy** (bot mở hòm thư cổng 8503). Mặc định địa chỉ là `localhost` (chỉ bấm trên laptop chạy
  demo); điện thoại cùng Wi-Fi: đặt `XI_MI_DIA_CHI` = IPv4 của laptop cho **cả bot lẫn app ngân hàng** (xem `chay_demo_zalo.bat`).
Giả lập: khoảng 4% khách tự gõ số tài khoản, 5% xóa ghi chú; tiền người nhà khoảng 3 khoản/tháng buổi tối; dàn dựng tối 27/12
mẹ chị Lan chuyển 2 triệu ("ME GUI CON").

Dữ liệu cũ được **chia** sang 3 ngân hàng (mỗi khoản vào đúng một ngân hàng), nên khi kết nối đủ, con số y hệt kịch bản Vòng 2
(kiểm thử mục 11). Hộ mẫu: chị Lan có A + B + C (mặc định đã nối A, B – demo thêm C trên sân khấu);
anh Tâm A + B; cô Hoa A + C. Muốn chạy lại bản Vòng 2 (trợ lý của một ngân hàng): đặt biến môi trường
`XI_MI_CHE_DO=ngan_hang` hoặc chạy `chay_demo_zalo.bat ban-cu`.

## Đường đi của một tin nhắn (5 bước)
| Bước | Việc | File |
|---|---|---|
| 1 | Giọng nói → chữ (Gemini) | `ai_gemini.py` |
| 2 | Bộ lọc đầu vào: quy tắc từ khóa + TF-IDF/hồi quy logistic, chặn lệnh chuyển tiền, câu hỏi mật khẩu/OTP | `an_toan.py`, `cau_mau_bo_loc.csv` |
| 3 | Che tên người, số tài khoản bằng mã tạm → mô hình ngôn ngữ hiểu ý định, xuất tham số có cấu trúc | `an_toan.py`, `ai_gemini.py` |
| 4 | Gọi hàm chỉ đọc: tra tiền vào, tổng kết, khoản vay, điều khoản (RAG), quy đổi Âm–Dương lịch | `nghiep_vu.py`, `tri_thuc.py`, `am_lich.py` |
| 5 | Ghép câu trả lời theo mẫu cố định, kiểm tra tự động: không đường link, số liệu khớp nguồn | `tro_ly.py`, `an_toan.py` |

**Tác tử AI (`tac_tu.py`)** – khi có khóa Claude (`ANTHROPIC_API_KEY`, mô hình Claude Haiku 5.5, `ai_claude.py`) hoặc Gemini:
mô hình tự chọn và gọi 13 hàm chỉ đọc (tra tiền vào, tổng kết, thống kê
theo ngày/thứ/giờ/tháng, khoản vay, điều khoản, quy đổi ngày, ghi tạm lời nhắc, máy tính…), nhớ ngữ cảnh vài lượt hội thoại
và tự diễn đạt câu trả lời – hỏi được cả câu ngoài kịch bản (“tuần này ngày nào bán nhiều nhất?”). Bước 5 vẫn dò **mọi con số**:
số nào không có trong kết quả hàm thì bỏ câu của AI, dùng câu mẫu. Mô hình lỗi/hết lượt/chậm quá 10 giây → bộ dự phòng (quy tắc);
2 lần lỗi liền thì tạm dùng bộ dự phòng 60 giây. Đặt biến môi trường `TAT_TAC_TU=1` để quay về cách cũ (AI chỉ hiểu ý định).
Mức suy nghĩ của Gemini 3 (`ai_gemini.py`): lượt đầu (hiểu câu, chọn hàm, đổi ngày) `medium`, các lượt viết câu trả lời từ kết quả hàm `low`; không đặt temperature (Google khuyên giữ mặc định cho Gemini 3). Vết từng câu ghi **từng lần gọi mô hình**: mô hình, mức suy nghĩ, thời gian, số token suy nghĩ. Trên Zalo, bot gửi lại dấu “đang soạn” mỗi 4 giây tới khi trả lời xong.
Tiết kiệm với Claude: lưu đệm 13 khai báo hàm + lời dặn chung (đọc đệm tính 0,1× giá), effort thấp, trần chi tiêu
`CLAUDE_TRAN_USD_NGAY` (mặc định 0,5 USD/ngày; vượt trần dùng bộ dự phòng); chi phí ghi ở `.chi_phi_ai.json`.
**Không đặt `ANTHROPIC_API_KEY` thành biến môi trường Windows** (Claude Code cũng đọc biến này và tính tiền vào cùng tín dụng) –
chỉ để khóa trong `.streamlit/secrets.toml`.

Các file khác: `du_lieu.py` (sinh dữ liệu giả lập 300 hộ), `phan_cum.py` (K-means và gợi ý đúng lúc),
`y_dinh_du_phong.py` (bộ hiểu ý định dự phòng khi mất mạng), `app.py` (giao diện Streamlit),
`giao_dien_dien_thoai.py` (khung điện thoại), `bo_cau_kiem_thu_mau.csv` (bộ 108 câu kiểm thử, đủ 16 ý định),
`kiem_thu_tu_dong.py` (bộ kiểm thử tự động), `chay_local.bat` (chạy trên laptop Windows),
`kenh_zalo.py` + `chay_zalo_bot.bat` (chạy trợ lý thật trên Zalo qua Zalo Bot Platform),
`.streamlit/config.toml` (giao diện sáng cố định, tắt gửi thống kê sử dụng).

## Hướng dẫn dùng thử
1. Mở đường dẫn web app, chọn hộ mẫu ở thanh bên trái: chị Lan (quán bún), anh Tâm (tạp hóa), cô Hoa (sạp vải, mới mở 4 tháng).
2. Bấm câu hỏi gợi ý, nhắn chữ hoặc bấm micro để ghi âm.
3. Bật **Chế độ minh bạch** để xem từng bước xử lý: ý định, tham số, hàm được gọi, kết quả, kiểm tra tự động.
4. Tab **Phân cụm hộ**: biểu đồ K-means 300 hộ. Tab **Đo kiểm**: đo độ chính xác hiểu ý định (có bảng theo từng ý định),
   thời gian trả lời và tỷ lệ câu trả lời có số liệu khớp nguồn.
5. Thanh bên → **🤖 Tự động hóa (mô phỏng)**: bật “Tổng kết cuối ngày” rồi bấm **▶️ Chạy lịch gửi tin chủ động**
   để xem tin trợ lý tự gửi: nhắc việc đến hạn, nhắc trước kỳ trả nợ 3 ngày (không ghi số tiền, số hợp đồng),
   tổng kết cuối ngày (sau 18 giờ). Mỗi tin chỉ gửi một lần.

## Chạy trên Zalo (Zalo Bot Platform) – kênh demo
Bản mẫu chạy thật trong Zalo bằng **Zalo Bot Platform** (miễn phí, tài khoản cá nhân tạo được). Khi triển khai cho ngân hàng,
kênh là **Zalo OA đã xác thực (gói Tăng trưởng) + tin mẫu ZBS** như đề án; lõi trợ lý giữ nguyên, chỉ thay lớp kênh.
1. **Tạo bot:** trong Zalo, tìm tài khoản **Zalo Bot Manager** → **Tạo bot**. Tên bot bắt buộc bắt đầu bằng “Bot”, ví dụ
   “Bot Trợ lý Tiểu thương Demo” (không dùng tên ngân hàng thật). Token của bot được gửi qua tin nhắn Zalo.
2. Thêm vào `.streamlit/secrets.toml` (file này không lên GitHub):
   ```toml
   ZALO_BOT_TOKEN = "token-của-bot"
   GEMINI_API_KEY = "khóa-gemini"   # không có thì bot dùng bộ dự phòng (quy tắc)
   MA_LIEN_KET_BI_MAT = "chuỗi-bất-kỳ-dài"   # tùy chọn: khóa tạo mã liên kết; web và máy chạy bot phải GIỐNG NHAU
   ```
3. **Demo đầy đủ:** bấm đúp `chay_demo_zalo.bat` → mở **App Ngân hàng A** (http://localhost:8502, cửa sổ riêng) và chạy
   bot trong cửa sổ này. `chay_demo_zalo.bat du-phong` không gọi AI.
   Cách cũ vẫn dùng được: `chay_zalo_bot.bat` (bot + web Streamlit tab **📱 Zalo – phía sau màn hình**),
   `chay_zalo_bot.bat chi-bot` chỉ chạy bot, `chay_app_ngan_hang.bat` chỉ mở app ngân hàng.
4. Trên điện thoại: mở bot (mã QR của bot trong Zalo Bot Manager), nhắn bất kỳ → **liên kết tài khoản** bằng số điện thoại
   + mã liên kết lấy trong App Ngân hàng A (xem mục dưới).

**App Ngân hàng A** – `app_ngan_hang.py` (app riêng, cổng 8502; web demo `app.py` giữ nguyên)
- Đăng nhập **số điện thoại + mật khẩu** (mô phỏng): `0900 000 001` chị Lan, `0900 000 002` anh Tâm, `0900 000 003` cô Hoa,
  mật khẩu chung `Demo@2026` (chỉ lưu dạng băm). Sai 5 lần khóa 10 phút.
- Màn hình: trang chủ (số dư ẩn mặc định, tiền vào hôm nay, thu − chi phí tháng này, chức năng nhanh, giao dịch gần đây),
  lịch sử (lọc vào/ra, kỳ, **tải sao kê** mở bằng Excel), khoản vay, tiết kiệm (lãi suất giả lập + tính lãi), nhận tiền, tài khoản.
  Mục Trợ lý trên Zalo có thêm **Sổ nợ khách** (chủ hộ ghi qua Zalo). Không có chuyển tiền thật.
- Giao diện (`giao_dien_nh.py`): bộ icon nét tự vẽ (không dùng logo/icon của ngân hàng thật), thẻ tài khoản có đường tiền vào
  7 ngày, giao dịch có icon theo loại chi và nhóm theo ngày, bộ lọc dạng nút, vòng đếm ngược cho mã liên kết,
  màn đăng nhập bấm chọn nhanh tài khoản demo. Màu: xanh đêm + hổ phách (Trợ lý Zalo), chữ Be Vietnam Pro.
- **Trợ lý trên Zalo:** nhập lại mật khẩu → app cấp **mã liên kết 6 ký tự chữ + số** (vd `K7M-4QP`), hết hạn **5 phút tính từ
  lúc bấm**, dùng **một lần**; khi bot nhận mã, app tự báo “Đã liên kết”. Danh sách máy Zalo đang liên kết, bấm **Hủy** từng máy hoặc
  tất cả → bot ngừng trả lời máy đó ngay và báo “đã bị hủy từ app”.
- Số dư, tiền ra (nhập hàng, điện nước, rút tiền, trả nợ vay đúng lịch) là giả lập nhưng tất định; tiền vào lấy đúng nguồn
  bot dùng và cùng **mốc dàn dựng** của bot → hỏi bot “hôm nay bán được bao nhiêu” ra đúng số “Tiền vào hôm nay” trong app.
- App và bot nói chuyện qua **máy chủ ngân hàng giả lập** `may_chu_gia_lap.py`: tệp `du_lieu_zalo/may_chu_ngan_hang.json`
  trên cùng laptop (có khóa tệp, ghi nguyên tử). Ngoài đời đây là máy chủ ngân hàng; app và bot phải chạy trên cùng một máy.
  - **An toàn dữ liệu (14/12):** ghi/gạch sổ nợ làm trọn trong một lần khóa (hai máy Zalo cùng hộ ghi cùng lúc không mất
    khoản); mỗi lần ghi giữ bản dự phòng `.bak`, tệp chính hỏng thì tự khôi phục và cất tệp hỏng thành `*.hong-<giờ>.json`
    (không bao giờ coi tệp hỏng là trống rồi ghi đè); Windows giữ tệp (diệt virus, OneDrive) thì tự thử lại.
    Muốn làm lại từ đầu: tắt bot + app rồi xóa cả thư mục `du_lieu_zalo/` (xóa riêng tệp `.json` thì vẫn còn `.bak`, nhưng máy chủ
    coi như bắt đầu trống).
  - **Nhật ký bảo mật:** máy chủ ghi đăng nhập đúng/sai, khóa, cấp mã, máy Zalo nhập sai mã/bị khóa, liên kết, hủy (60 sự kiện
    gần nhất mỗi hộ). App hiện ở **Tài khoản → Hoạt động gần đây**; danh sách máy Zalo có “hoạt động lần cuối”.

**Liên kết Zalo ↔ tài khoản (số điện thoại + mã liên kết trợ lý)** – `lien_ket.py`
- Lần đầu nhắn, bot hỏi **số điện thoại** đã đăng ký, rồi **mã liên kết** 6 ký tự chữ + số (gửi chung một tin cũng được,
  không phân biệt hoa thường, có gạch hay không: `0900000001 k7m-4qp`). Đúng thì bot nhớ “Zalo này là hộ nào” – kể cả khi bật
  lại bot – cho tới khi khách nhắn **hủy liên kết** hoặc hủy trong app.
- Bot nhận 3 loại mã, kiểm theo thứ tự:
  1. **Mã app cấp** (App Ngân hàng A, cách chính): 5 phút từ lúc bấm, một lần, mỗi giám khảo bấm một mã riêng.
  2. **Mã phiếu** (dự phòng, in phát cho BGK): cố định, dùng nhiều lần.
  3. **Mã theo giờ** (tab **🏦 App Ngân hàng A** trên web `app.py`, khi app và bot chạy hai máy khác nhau): cả hai cùng tính
     từ khóa bí mật chung + giờ hiện tại (HMAC, nguyên lý Smart-OTP), khung 5 phút cố định, bot nhận cả khung trước;
     không đặt `MA_LIEN_KET_BI_MAT` thì dùng khóa mặc định công khai trong mã nguồn (chỉ hợp cho demo).
- **Mã phiếu** (dự phòng khi mất mạng/không mở được web): cố định, in phát cho BGK, dùng được nhiều lần.
  Chạy `python kenh_zalo.py --khong-ma-phieu` để chỉ nhận mã theo giờ.

  | Hộ | Số điện thoại | Mã phiếu |
  |---|---|---|
  | Chị Lan – quán bún | 0900 000 001 | K7M-4QP |
  | Anh Tâm – tạp hóa | 0900 000 002 | T9R-2XB |
  | Cô Hoa – sạp vải | 0900 000 003 | H5W-8NC |

  Phiếu in sẵn: `Phieu_lien_ket_demo_BGK.pdf` (tạo lại bằng `python tao_phieu_lien_ket.py`; mỗi vai có câu thử riêng).
- An toàn: sai 5 lần → khóa 10 phút (đếm theo cả tài khoản Zalo lẫn số điện thoại); sai số hay sai mã đều trả lời giống
  nhau (không dò được số nào đã đăng ký); gọi là “mã liên kết trợ lý”, không gọi là OTP; chưa liên kết thì không lộ số liệu.

**Cách dùng trong Zalo**
- Mỗi tài khoản Zalo (mỗi điện thoại) là một cuộc trò chuyện riêng: 3 máy, 3 tài khoản Zalo khác nhau → mỗi máy liên kết một
  hộ (chị Lan / anh Tâm / cô Hoa), không lẫn nhau. Bot nhớ máy nào liên kết hộ nào kể cả khi bật lại.
- Zalo Bot không có nút bấm: trợ lý đưa lựa chọn dạng **“Nhắn số để chọn: 1 – ✅ Xác nhận…”**; nhắn số hoặc nhắn chữ
  (“xác nhận”, “đã xác thực”, “vì sao”, “có”) đều được.
- Lệnh: `/batdau` (làm lại từ đầu, đặt lại mốc demo), `/goiy` (câu hỏi mẫu), `/lich` (chạy ngay lịch gửi tin chủ động),
  `/trano` (giả lập người nợ chuyển trả → trợ lý hỏi “có phải chị X trả không”), `/khoanla` (giả lập khoản lạ 5 triệu),
  “bật tổng kết cuối ngày”, “hủy liên kết”. Riêng người trình diễn: `/ho lan|tam|hoa` đổi nhanh hộ không cần mã,
  `/moi` đưa máy về như lần đầu quét QR (chưa liên kết) để tập dượt.
- **Giọng nói:** ưu tiên bấm **micro trên bàn phím Zalo** để nói, Zalo tự chuyển thành chữ (nhanh, không phụ thuộc Gemini).
  Tin thoại thì bot tải về và nhờ Gemini chép lời; không có Gemini thì bot hướng dẫn dùng micro của bàn phím.
- **Giờ:** bot dùng giờ thật (sớm nhất 7 giờ sáng). Kịch bản chị Lan dàn dựng quanh lúc bật bot hoặc lúc nhắn `/batdau`:
  hỏi “5 phút vừa rồi có khoản 150 ngàn…” trong vòng 1 giờ sau đó → “Chưa có… khoản gần nhất 120.000 đồng lúc [4 phút trước mốc]”.
  **Nhắn `/batdau` ngay trước khi lên trình bày.** Tập dượt cho ngày thi: `python kenh_zalo.py --ngay 17/12/2026`.
- **Chỉ chạy MỘT bản bot cho mỗi token** (hai máy cùng chạy sẽ giành tin nhắn của nhau).

**Nhu cầu thật của hộ kinh doanh (ngoài “tiền vào chưa”)** – `dong_tien.py`, dữ liệu dùng chung với App Ngân hàng A
| Khách hỏi | Trợ lý trả lời |
|---|---|
| “doanh thu hôm 10/12”, “tháng 10 bán được bao nhiêu”, “quý này”, “năm ngoái” | đúng ngày/tháng/quý đó, so với kỳ trước; nói rõ là tiền chuyển khoản, chưa gồm tiền mặt; tài khoản mới mở thì nói có dữ liệu từ ngày nào |
| “tháng này lời bao nhiêu”, “lợi nhuận hôm qua” | nói thẳng **không tính được lợi nhuận thật**, rồi đưa thu − chi phí QUA TÀI KHOẢN: tiền bán hàng vào, chi phí (nhập hàng/trả mối, mặt bằng, điện, nước, lãi vay), còn lại; rút tiền mặt, chuyển tài khoản cá nhân, trả gốc vay không tính là chi phí |
| “tháng này trả mối hết bao nhiêu”, “tiền điện tháng trước” | tiền ra theo loại, kèm từng lần trả (tối đa 60 ngày gần nhất, như sao kê) |
| “chị Ba nợ 200 ngàn”, “ai còn nợ”, “chị Ba trả rồi” | **sổ nợ khách**: ghi/gạch phải bấm xác nhận; có khoản vào đúng số nợ (không phải số tiền khách hay chuyển) thì trợ lý hỏi “có phải chị Ba trả không”; sổ lưu ở máy chủ giả lập, app ngân hàng xem được |
| “khách quen nào mua nhiều nhất” | số người chuyển khoản, số khách quay lại, % tiền từ khách quay lại, 5 người chuyển nhiều nhất (tên che) |
| “Tết năm ngoái bán được bao nhiêu”, “Tết còn mấy ngày” | giáp Tết năm ngoái (20 ngày trước mùng 1) so với ngày thường, Tết năm nay còn bao nhiêu ngày, gợi ý tính trước vốn nhập hàng |
| “xuất sao kê” | hướng dẫn tải sao kê trong app (Lịch sử → Tải sao kê, mở bằng Excel) |

**Rào chắn câu trả lời của AI** (Gemini/Claude chỉ hiểu câu hỏi và chọn hàm; số liệu do code tính):
1. Bộ lọc chặn lệnh chuyển tiền, hỏi mật khẩu/OTP **trước** khi tới AI.
2. Mọi con số AI viết phải có trong kết quả hàm (không thì bỏ câu, trả lời bằng bộ quy tắc).
3. **Đối chiếu chéo**: bộ quy tắc nhận ra câu cần số liệu/sổ nợ/lời nhắc mà AI không gọi loại hàm phù hợp (vd trả lời câu lợi
   nhuận bằng chữ, không tính gì – lỗi thật thấy 13/12) → bỏ câu của AI.
4. **AI khai đã làm việc mà không làm** (“em đã ghi nợ”, “em đã đặt nhắc” khi chưa xác nhận, “em đã chuyển tiền”) → bỏ câu.
Tất cả ghi trong vết từng câu (bước 5b, 5c) và trong `du_lieu_zalo/nhat_ky.jsonl`.

**Bảo vệ dữ liệu khách (14/12)** – trong khả năng của bản mẫu; phần còn lại là yêu cầu cho ngân hàng khi triển khai:
- **Che tên trước khi gửi AI**: tên người trong câu khách gõ VÀ trong kết quả hàm (người nợ, người nhận, người chuyển) thành mã
  `[TEN_n]` cố định trong phiên (giữ xưng hô: “chị [TEN_2]”); họ tên chủ tài khoản không gửi. AI trả lời bằng mã, máy ngân hàng
  trả lại tên thật. AI viết mã lạ/hỏng → bỏ câu AI. Vết bước 4 ghi đúng phần dữ liệu đã gửi AI.
- **Đồng ý + quyền từng mục** (app → Trợ lý trên Zalo): lần đầu lấy mã phải đọc điều khoản (đọc gì, gửi gì cho AI, không gửi gì)
  và tick mục bắt buộc (tiền vào/ra); sổ nợ khách, khoản vay, lời nhắc khách tự chọn, bật/tắt lúc nào cũng được, có hiệu lực
  ở tin sau; “Rút lại đồng ý” hủy mọi máy Zalo. Mục tắt → bot (cả AI lẫn bộ quy tắc, cả tin chủ động) từ chối, không lộ số liệu.
  Liên kết bằng mã phiếu/mã theo giờ của bản demo (chưa qua app) dùng quyền mặc định đủ các mục.
- **Nhật ký trò chuyện** `du_lieu_zalo/nhat_ky.jsonl`: che số điện thoại, số tài khoản, tên người trước khi ghi (giữ số tiền,
  hàm đã gọi, thời gian xử lý); tự xóa dòng cũ hơn 30 ngày (`NGAY_GIU_NHAT_KY`). Máy phát triển cần bản đầy đủ: `NHAT_KY_DAY_DU=1`.

**Kiểm thử với Gemini thật** (tốn lượt gọi; tắt bot trước, không chạy ngay trước buổi demo):
`chay_kiem_thu_gemini.bat` (24 câu chọn lọc), `--tiep` (chạy tiếp hôm sau khi hết lượt), `--tat-ca` (~170 câu).
Báo cáo: `du_lieu_zalo/kiem_thu_gemini/bao_cao.md` – mỗi câu: AI gọi hàm nào, có bị chặn không, vì sao, mất bao lâu (từng lần gọi mô hình); đầu báo cáo có thời gian trung bình. Khóa không in ra. So mức suy nghĩ: `--muc-hieu low` (mặc định `medium`).

Câu “chị Ba nợ 200 ngàn” không bị bộ lọc chặn như lệnh chuyển tiền (không có tiền nào di chuyển), nhưng câu có kèm lệnh chuyển
(“chị Ba trả rồi, chuyển lại cho chỉ 50 ngàn”) vẫn bị chặn. Khi có khóa AI, tác tử có thêm các hàm `dong_tien`, `khach_quen`,
`mua_tet`, `xem_so_no`, `ghi_no`, `gach_no` và `tong_ket` theo ngày/tháng cụ thể; lời dặn cấm gọi tiền vào là lợi nhuận.

**Cho BGK dùng thử trên Zalo:** đưa mã QR của bot vào slide/đề án và để một máy luôn bật chạy `chay_zalo_bot.bat chi-bot`
trong thời gian chấm (tắt bot trên máy này trước khi bật bot trên laptop demo). Mỗi giám khảo là một cuộc trò chuyện riêng;
dữ liệu giả lập; bot không lưu tên tài khoản Zalo, nhật ký chỉ nằm trên máy chạy bot (`du_lieu_zalo/`, không lên GitHub).
Mỗi tin bot gửi tính vào hạn mức tin hằng tháng của bot (tài liệu Zalo không ghi con số; lỗi 429 là hết hạn mức).

**Quay lại Streamlit (rollback):** kênh Zalo chỉ thêm file mới, Streamlit vẫn chạy như cũ bằng `chay_local.bat`.
Bản mã trước khi thêm kênh Zalo được lưu ở `..\ROLLBACK_streamlit_on_dinh_2026-12-13.zip`.

## Chạy trên laptop demo (khuyến nghị cho buổi thuyết trình)
1. Cài Python 3.12 (python.org hoặc `winget install Python.Python.3.12`).
2. Bấm đúp `chay_local.bat`. Lần đầu cần mạng để cài thư viện; môi trường Python đặt ở
   `%USERPROFILE%\.tro_ly_tieu_thuong_venv` (ngoài thư mục dự án). Những lần sau chạy được khi không có mạng.
3. Muốn dùng Gemini khi chạy trên máy: tạo file `.streamlit/secrets.toml` chứa dòng `GEMINI_API_KEY = "..."`
   (file này đã nằm trong `.gitignore`, không đưa lên GitHub). Không có khóa thì app chạy bằng bộ dự phòng.
4. Trước giờ thuyết trình: chạy `chay_local.bat test` để chạy toàn bộ kiểm thử, phải thấy dòng **TẤT CẢ ĐẠT**.

## Kiểm thử tự động
```
python kiem_thu_tu_dong.py        # kịch bản demo, bộ lọc an toàn, 108 câu × 3 hộ, tự động hóa, dữ liệu
python kiem_thu_26_12.py          # phần thêm 26/12: chốt sổ, hỏi đáp, ghi nhiều khoản, Excel, ngân hàng nghẽn…
python kiem_thu_tu_dong.py --ui   # thêm kiểm thử giao diện: web app.py và App Ngân hàng A (đăng nhập, lấy mã,
                                  # bot nhận mã, hủy từ app) – dùng thư mục tạm, không đụng liên kết thật
```
Mục 11 kiểm chế độ bên thứ ba: gom 3 ngân hàng khớp từng khoản dữ liệu gốc, 3 định dạng chuẩn hóa đúng, nhận ra tự chuyển
khi thiếu ngân hàng, luồng chuyển hướng (sai bên thứ ba, sai địa chỉ chuyển về, thiếu PKCE, mã ủy quyền dùng lại / quá 180 giây,
từ chối) – access_token 1 giờ + refresh_token (làm mới, dùng lại vé cũ) – hết hạn – thu hồi, bot kết nối / thu hồi, API HTTP (bỏ qua nếu chưa cài fastapi); với `--ui` thêm trang ủy
quyền trong app ngân hàng (đăng nhập → đồng ý → chuyển về Xì Mi) và thu hồi. Mục 12 kiểm các phần vá trước chung kết: công thức
thuế và ngưỡng, tiền mặt, tiền sàn, danh sách giải trình, ngưỡng hỏi, giới hạn lượt AI, nhắc gia hạn, nhắc cuối tháng, quy định
48 giờ / 7 ngày, đường dẫn kết nối (bị chuyển cho người khác, quá hạn, state giả, từ chối), hòm thư thật qua cổng mạng, tự
làm mới vé, mã hóa vé, xóa dữ liệu, chuỗi VietQR
(CRC, cấu trúc EMVCo) và phiếu liên kết. Mục 16 kiểm 3 kiểu đồng ý (mã qua tin nhắn: sai / khóa / hết hạn / mã mới thay mã cũ;
duyệt trên app: số khớp, sai số là hủy, từ chối, hết hạn, vé chỉ cấp một lần) và luồng máy Zalo mới chọn ngân hàng, nhận ra hộ từ
tên chủ tài khoản, /moi. Với `--ui`, mục 11i kiểm điện thoại giả lập: thông báo, Tin nhắn, duyệt trên app B (PIN), đường dẫn mở app A.
Bộ kiểm thử chạy hoàn toàn bằng bộ dự phòng (không gọi Gemini), nên chạy được khi mất mạng và cho kết quả lặp lại được.
Mục 3 in thời gian xử lý trung vị; dòng cuối là câu tóm tắt tỷ lệ hiểu đúng ý định để ghi vào đề án.
Lưu ý: các quy tắc dự phòng được tinh chỉnh cùng lúc với bộ câu này, nên tỷ lệ trên bộ câu này là lạc quan;
hãy thêm câu mới do người ngoài đội viết để đo khách quan, và đo riêng Gemini ở tab **Đo kiểm** khi có khóa API.

## Triển khai trên Streamlit Community Cloud (miễn phí)
1. Đưa toàn bộ file trong thư mục này lên repo GitHub.
2. Vào share.streamlit.io → **Create app** → chọn repo `tro-ly-tieu-thuong`, nhánh `main`, file `app.py`.
3. Mở **Advanced settings**: chọn Python 3.12; ô **Secrets** dán:
   ```toml
   GEMINI_API_KEY = "dán-khóa-của-đội-vào-đây"
   ```
4. Bấm **Deploy**. Không có khóa thì app vẫn chạy bằng bộ dự phòng (quy tắc).
5. Không đưa thư mục `.venv`, `venv`, `__pycache__` lên repo (đã có trong `.gitignore`).
6. App miễn phí sẽ “ngủ” khi lâu không có người mở: **mở đường dẫn trước giờ demo khoảng 15 phút** để đánh thức,
   và luôn mở sẵn bản chạy trên laptop (`chay_local.bat`) làm phương án dự phòng.

**Không bao giờ ghi khóa API vào file trong repo.** Khóa chỉ nằm trong mục Secrets của Streamlit.

## Chế độ dự phòng (khi mất mạng hoặc hết lượt gọi)
- Bật **📴 Chế độ dự phòng** ở thanh bên: ý định được hiểu bằng quy tắc; câu trả lời vẫn tính từ hàm nghiệp vụ như bình thường.
- Tin thoại: app dùng bản chép đã lưu. Ở tab Đo kiểm → mục B, chép lời các file ghi âm demo rồi tải `ban_ghi_demo.json`,
  đưa file này lên repo để các file đó vẫn chạy khi không gọi được AI.
- Gemini bị giới hạn lượt gọi thì app thử mô hình khác, không được thì tự chuyển sang bộ dự phòng.
- **Gói miễn phí của Gemini chỉ có 20 lượt gọi/ngày cho mỗi mô hình** (theo thông báo lỗi 429 của Google, 13/12/2026);
  mỗi câu hỏi qua tác tử AI tốn 2–3 lượt. Để tập dượt, demo và cho BGK dùng thử: bật thanh toán (Tier 1, nạp tối thiểu 5 USD)
  trong Google AI Studio. Gói trả phí cũng không dùng nội dung để cải thiện sản phẩm của Google (gói miễn phí thì có).
  Mỗi lần gọi Gemini chờ tối đa 15 giây; mạng treo thì app cũng tự chuyển sang bộ dự phòng, không đứng màn hình.
- Nếu một bước xử lý gặp lỗi bất ngờ, trợ lý trả lời xin lỗi và gợi ý gặp nhân viên thay vì báo lỗi kỹ thuật.

## Công cụ AI trong sản phẩm (cho Phụ lục khai báo)
| Công cụ | Chức năng | Dữ liệu đưa vào | Giới hạn đã biết |
|---|---|---|---|
| Claude API (Anthropic), `claude-haiku-5-5` – mô hình chính khi có `ANTHROPIC_API_KEY` | Tác tử gọi hàm chỉ đọc và diễn đạt câu trả lời | Câu hỏi đã che tên, số tài khoản; kết quả hàm trên dữ liệu giả lập; điều khoản giả lập | Mọi con số được kiểm, sai thì dùng câu mẫu; trần chi tiêu mỗi ngày; không nhận giọng nói. Đo 13/12/2026: ~14 đồng/câu, trung vị 2,8 giây |
| Gemini API (Google): `gemini-3.6-flash`, dự phòng `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.7-flash` | Chuyển tin thoại thành chữ; thay Claude làm tác tử nếu không có khóa Claude | Giọng nói của thành viên đội; câu hỏi đã che tên, số tài khoản | Có thể nghe sai khi ồn; gói miễn phí 20 lượt/ngày/mô hình, độ trễ thất thường |
| K-means (scikit-learn), đội tự huấn luyện | Phân cụm hộ theo nhịp dòng tiền | Dữ liệu giả lập 300 hộ | Kiểu hộ sinh có chủ đích; chưa kiểm chứng trên dữ liệu thật |
| TF-IDF + hồi quy logistic (scikit-learn), đội tự huấn luyện | Lọc đầu vào: lệnh chuyển tiền, câu ngoài phạm vi | Câu mẫu do đội soạn | Câu lạ có thể lọt; luôn kèm quy tắc từ khóa |
