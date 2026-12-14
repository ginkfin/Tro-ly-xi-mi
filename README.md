# Trợ lý Tiểu thương – Ngân hàng ngay trong khung chat Zalo

Bản mẫu **Cấp 3 – MVP chạy được** của đội **Xì Mi**, cuộc thi AIC 2026 (Nhóm 2 – Trải nghiệm khách hàng và dịch vụ ngân hàng số).

Trợ lý AI giúp chủ hộ kinh doanh ít kỹ năng số hỏi ngân hàng bằng tin nhắn chữ hoặc tin thoại tiếng Việt:
tra tiền vào theo số tiền và khung giờ, tổng kết tiền vào, xem khoản vay và biểu phí, đặt lời nhắc (hiểu cả ngày Âm lịch),
gợi ý đúng lúc nhờ học máy phân cụm hộ theo nhịp dòng tiền.

> “Ngân hàng Demo” là tên giả định. Giao diện không dùng logo Zalo hay logo ngân hàng thật.
> **Dữ liệu 100% giả lập bằng code**; hợp đồng mẫu và biểu phí là văn bản giả lập. Không dùng dữ liệu thật của khách hàng.

## Ba nguyên tắc
1. AI chỉ đọc dữ liệu. Hệ thống **không có hàm chuyển tiền** để gọi nhầm.
2. Mọi lệnh chuyển tiền vẫn xác thực trong app ngân hàng.
3. Con số lấy từ truy vấn (hàm nghiệp vụ), không do AI tự viết.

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
3. **Demo đầy đủ:** bấm đúp `chay_demo_zalo.bat` → mở **App Ngân hàng Demo** (http://localhost:8502, cửa sổ riêng) và chạy
   bot trong cửa sổ này. `chay_demo_zalo.bat du-phong` không gọi AI.
   Cách cũ vẫn dùng được: `chay_zalo_bot.bat` (bot + web Streamlit tab **📱 Zalo – phía sau màn hình**),
   `chay_zalo_bot.bat chi-bot` chỉ chạy bot, `chay_app_ngan_hang.bat` chỉ mở app ngân hàng.
4. Trên điện thoại: mở bot (mã QR của bot trong Zalo Bot Manager), nhắn bất kỳ → **liên kết tài khoản** bằng số điện thoại
   + mã liên kết lấy trong App Ngân hàng Demo (xem mục dưới).

**App Ngân hàng Demo** – `app_ngan_hang.py` (app riêng, cổng 8502; web demo `app.py` giữ nguyên)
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
  1. **Mã app cấp** (App Ngân hàng Demo, cách chính): 5 phút từ lúc bấm, một lần, mỗi giám khảo bấm một mã riêng.
  2. **Mã phiếu** (dự phòng, in phát cho BGK): cố định, dùng nhiều lần.
  3. **Mã theo giờ** (tab **🏦 App Ngân hàng Demo** trên web `app.py`, khi app và bot chạy hai máy khác nhau): cả hai cùng tính
     từ khóa bí mật chung + giờ hiện tại (HMAC, nguyên lý Smart-OTP), khung 5 phút cố định, bot nhận cả khung trước;
     không đặt `MA_LIEN_KET_BI_MAT` thì dùng khóa mặc định công khai trong mã nguồn (chỉ hợp cho demo).
- **Mã phiếu** (dự phòng khi mất mạng/không mở được web): cố định, in phát cho BGK, dùng được nhiều lần.
  Chạy `python kenh_zalo.py --khong-ma-phieu` để chỉ nhận mã theo giờ.

  | Hộ | Số điện thoại | Mã phiếu |
  |---|---|---|
  | Chị Lan – quán bún | 0900 000 001 | K7M-4QP |
  | Anh Tâm – tạp hóa | 0900 000 002 | T9R-2XB |
  | Cô Hoa – sạp vải | 0900 000 003 | H5W-8NC |

  Phiếu in sẵn: `Phieu_lien_ket_demo_BGK.pdf`.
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

**Nhu cầu thật của hộ kinh doanh (ngoài “tiền vào chưa”)** – `dong_tien.py`, dữ liệu dùng chung với App Ngân hàng Demo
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
python kiem_thu_tu_dong.py --ui   # thêm kiểm thử giao diện: web app.py và App Ngân hàng Demo (đăng nhập, lấy mã,
                                  # bot nhận mã, hủy từ app) – dùng thư mục tạm, không đụng liên kết thật
```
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
