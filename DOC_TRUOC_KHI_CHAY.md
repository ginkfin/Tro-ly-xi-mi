# Đọc trước khi chạy — Trợ lý Tiểu thương (AIC 2026, đội Xì Mi)

Bản mẫu gồm **3 phần chạy trên cùng một laptop**:

| Phần | Là gì | Cổng |
|---|---|---|
| **App Ngân hàng A** | App ngân hàng giả định: đăng nhập, xem giao dịch, cấp mã liên kết Zalo | 8502 |
| **Bot Zalo** | Trợ lý trả lời ngay trong khung chat Zalo | (không có cổng) |
| **Máy chủ ngân hàng giả lập** | Chỗ hai phần trên dùng chung dữ liệu — **tự tạo khi chạy, không phải cài gì** | — |

> Ngân hàng A là **ngân hàng giả định**, mọi số liệu đều **giả lập**. Không dùng logo hay tên ngân hàng thật.

### Bản Chung kết: Xì Mi là bên thứ ba, xem nhiều ngân hàng
Mặc định bot và app chạy **chế độ bên thứ ba**: có 3 ngân hàng giả lập **A, B, C**. Ở màn đăng nhập app, chọn ngân hàng
trước rồi mới nhập số điện thoại. Nút **📱 Điện thoại / 💻 Máy tính** trên đầu trang đổi giao diện app (chiếu lên màn hình lớn
thì dùng **Máy tính** cho dễ nhìn); đổi giữa chừng vẫn giữ đăng nhập.

**Kịch bản demo kết nối ngân hàng (khoảng 1 phút) – luồng chuyển hướng của Thông tư 64:**
1. Trên Zalo nhắn **kết nối ngân hàng** → nhắn **3** (Ngân hàng C). Bot gửi hướng dẫn 4 bước và **một đường dẫn**.
2. **Bấm đường dẫn** → trang **Ngân hàng C** mở ra trong trình duyệt: Xì Mi xin xem gì, bao lâu, KHÔNG được làm gì → đăng nhập
   `0900 000 001` / `Demo@2026` ngay trên trang đó → **Đồng ý**.
3. Trang ngân hàng hiện "Đang chuyển bạn về Xì Mi…", 1 giây sau trình duyệt **tự mở hòm thư của Xì Mi** (cổng 8503): "Xong rồi,
   quay lại Zalo nha". Vài giây sau bot báo **✅ Đã kết nối Ngân hàng C**. Hỏi **sáng giờ bán được nhiêu** → có dòng chia A · B · C.
4. (Tùy chọn) Mở lại app ngân hàng (http://localhost:8502), chọn **Ngân hàng C**, đăng nhập → **Ứng dụng được phép xem** →
   **Thu hồi** → bot tự báo mất quyền xem C.

Hòm thư (cổng 8503) do **bot tự mở** khi chạy: tắt bot thì bấm Đồng ý xong trình duyệt báo không vào được trang – bật bot lại.
Cửa sổ bot in dòng `Hòm thư Xì Mi (ngân hàng chuyển khách về đây): http://…:8503/ngan-hang/ve` là đã mở.

Mặc định mọi địa chỉ là `localhost` nên **chỉ bấm được trên laptop chạy demo** (dùng Zalo PC trên laptop đó). Muốn giám khảo bấm
từ điện thoại (cùng Wi-Fi với laptop): gõ `ipconfig`, lấy dòng IPv4 (ví dụ 192.168.1.23), mở `chay_demo_zalo.bat` bằng Notepad,
bỏ chữ `rem` ở dòng `rem set "XI_MI_DIA_CHI=192.168.1.23"` và thay số IP, rồi chạy lại. Lần đầu Windows hỏi tường lửa: chọn
**Allow** cho mạng Private. Bot và app ngân hàng phải cùng giá trị này (file .bat đó mở cả hai; chạy riêng thì đặt ở cả hai cửa
sổ). Wi-Fi hội trường có thể chặn máy này nói chuyện với máy kia: thử trước, không được thì dùng Zalo trên laptop. Có thể đặt thêm
`XI_MI_LINK_ZALO=https://zalo.me/...` (đường dẫn tới bot) để trang hòm thư hiện nút **Quay lại Zalo**.

**Kịch bản demo tách bạch tiền hàng (khoảng 1 phút, sau khi đã nối C):**
1. Nhắn **tách tiền hàng** → bảng tháng này: tiền hàng *chắc chắn* (qua số phụ), *theo ghi chú TIEN HANG* của mã QR quầy,
   *tạm tính*, và *không phải tiền hàng*. Bot nói rõ Ngân hàng C chưa có tài khoản định danh nhưng vẫn nhận ra nhờ ghi chú.
2. Nhắn **xem khoản chưa rõ** → bot hỏi khoản 2 triệu tối 27/12 ("ME GUI CON") → nhắn **3** (tiền cá nhân, nhớ người này).
3. Nhắn **tách tiền hàng** lại → 2 triệu đã sang nhóm "không phải tiền hàng". Nhắn **/batdau** để chạy lại từ đầu.

**Kịch bản demo thuế (khoảng 1 phút, nên làm TRƯỚC khi nối C):**
1. Nhắn **thuế năm nay** → chị Lan mới nối A + B: doanh thu khoảng 911 triệu, **91% ngưỡng 1 tỷ**, chưa phải nộp.
2. Làm kịch bản kết nối Ngân hàng C ở trên → nhắn lại **thuế năm nay** → cộng cả C là **vượt 1 tỷ**: GTGT 3% trên toàn bộ doanh
   thu (khoảng 32 triệu) + TNCN 1,5% phần vượt, đã giảm 30% (Nghị quyết 43/2026/QH16, Nghị định 398/2026/NĐ-CP). Đây là câu trả lời cho “1 hộ dùng nhiều ngân hàng”: thiếu một ngân hàng là tính sai thuế.
3. Nhắn **tiền mặt hôm nay 1tr2** → bot cộng tiền mặt vào doanh thu. **danh sách giải trình** → từng khoản không tính, kèm lý do.
4. (Nếu bị hỏi về MoMo) Nhắn **tiền momo hôm nay 800k** → bot cộng tiền ví vào doanh thu. Giải thích: khách quét QR ngân hàng bằng
   app MoMo thì tiền vẫn về ngân hàng, bot thấy; chỉ tiền vào ví của chủ quán (loa MoMo) là phải báo. Khi chủ quán rút ví về ngân
   hàng, bot hỏi “tiền đã báo chưa” để không cộng 2 lần. Dữ liệu demo không có khoản rút ví; bộ kiểm thử mục 13 chạy tình huống này.

Tin bot TỰ gửi (lịch nền, 7–21 giờ): khoảng 1 phút sau **/batdau** chị Lan nhận “doanh thu đã tới 90% ngưỡng 1 tỷ”; nối xong C,
phút sau nhận “đã vượt ngưỡng 1 tỷ”. Mỗi mốc gửi một lần; **/batdau** xóa cờ để chạy lại.

Giới hạn **10 câu cần AI mỗi máy mỗi ngày** (lệnh quen như thuế, tách tiền hàng, tiền mặt không tính lượt). Trước giờ thi nhắn
**/batdau** để đếm lại từ 0; tập dượt nhiều thì đặt biến môi trường `XI_MI_GIOI_HAN_AI=0` (tắt giới hạn) – nhớ bỏ khi thi.

Lệnh khác trên Zalo: **ngân hàng đã kết nối**, **thu hồi ngân hàng B**, **mã QR quầy** (ảnh mã để in nằm ở
`du_lieu_zalo/ma_qr_quay/<hộ>.html`), **chỉ hỏi khoản từ 500k**, **gia hạn ngân hàng A**. Bấm đúp **`chay_open_api.bat`** để mở trang
`http://localhost:8600/docs` (API của 3 ngân hàng; cần cài thêm `fastapi uvicorn`, file bat tự cài).
Muốn quay về bản Vòng 2: `chay_demo_zalo.bat ban-cu`.

---

## 1. Cài Python (chỉ làm một lần)

Cần **Python 3.12**. Chưa có thì cài từ [python.org](https://www.python.org/downloads/) — lúc cài nhớ **tick “Add Python to PATH”**.

Mấy file `.bat` tự lo phần còn lại: lần đầu chạy chúng tự tạo môi trường Python riêng và cài thư viện (cần Internet, mất vài phút).

---

## 2. Muốn xem nhanh, không cần khóa gì cả

Chỉ cần giải nén rồi **bấm đúp**:

- **`chay_app_ngan_hang.bat`** → mở App Ngân hàng A ở `http://localhost:8502`
  Đăng nhập: `0900 000 001` / mật khẩu `Demo@2026`
  (còn `0900 000 002` anh Tâm — tạp hóa, `0900 000 003` cô Hoa — sạp vải, cùng mật khẩu)
- **`chay_local.bat`** → mở bản web của trợ lý, bấm câu hỏi gợi ý là trả lời được ngay

Hai cái này **không cần khóa API nào** — chưa phải đụng tới `tao_khoa.bat`. Trợ lý vẫn trả lời đúng vì có bộ hiểu ý định bằng quy tắc (đúng 100% trên 123 câu kiểm thử), AI chỉ là lớp trên.

---

## 3. Muốn chạy thật trên Zalo

### 3.1. Tự tạo bot riêng — **bắt buộc**

⚠️ **Đừng xin token bot của Hùng.** Mỗi token chỉ chạy được **một bản bot tại một thời điểm**. Hai máy cùng chạy một token thì hai bot giành tin nhắn của nhau, cả hai đều lỗi.

Cách tạo bot riêng (miễn phí, tài khoản Zalo cá nhân làm được):
1. Trong Zalo, tìm tài khoản **Zalo Bot Manager** → **Tạo bot**
2. Tên bot **phải bắt đầu bằng chữ “Bot”**, ví dụ `Bot Trợ lý Tiểu thương Demo`
   (đừng đặt tên ngân hàng thật)
3. Zalo nhắn token về cho bạn

### 3.2. Lấy khóa Gemini API (tùy chọn, miễn phí)

1. Mở **https://aistudio.google.com/apikey**
2. Đăng nhập bằng tài khoản Google
3. Bấm **Create API key** → chọn **Create API key in new project**
4. Bấm biểu tượng copy để chép khóa — khóa bắt đầu bằng `AIza...`

Gói miễn phí khoảng **20 lượt/ngày cho mỗi mô hình**, tính theo **từng khóa**. Nên mỗi người dùng khóa của mình, xài chung là hết lượt của nhau.

Không có khóa vẫn chạy được — xem mục 3.4.

### 3.3. Gắn token và khóa vào máy

**Cách dễ: bấm đúp `tao_khoa.bat`**

File này hỏi token bot Zalo, hỏi khóa Gemini, rồi tự tạo file khóa đúng chỗ, đúng định dạng. Cái nào chưa có thì bỏ trống rồi Enter, sau quay lại chạy lại file này.

Trên Windows mà tự tạo file bằng tay rất dễ hỏng (xem mục 5), nên cứ dùng file này cho chắc.

<details>
<summary><b>Cách thủ công</b> (nếu muốn tự làm)</summary>

Tạo file `.streamlit\secrets.toml` ngay trong thư mục dự án (cùng chỗ với `kenh_zalo.py`), nội dung:

```toml
ZALO_BOT_TOKEN = "token bot bạn vừa tạo"
GEMINI_API_KEY = "khóa Gemini của bạn"
```

Hai cái bẫy của Windows:

- **Không tạo được thư mục tên `.streamlit`.** Explorer không cho đặt tên bắt đầu bằng dấu chấm. Cách lách: gõ tên là `.streamlit.` (thêm **dấu chấm ở cuối**), Windows sẽ tự bỏ dấu chấm cuối đi.
- **File bị thành `secrets.toml.txt`.** Windows mặc định giấu đuôi file, nên Notepad hay lưu nhầm thành `.txt`. Mở File Explorer → tab **View** → tick **File name extensions** để thấy đuôi thật, rồi sửa lại cho đúng.

</details>

🔒 **File khóa này không bao giờ đưa lên GitHub hay gửi cho ai.** Đã có sẵn trong `.gitignore`.

**Thử mã QR đòi nợ bằng tài khoản thật của mình (tùy chọn, chỉ khi tự thử).** Mặc định mã QR đòi nợ dùng tài khoản ngân hàng
giả lập (app ngân hàng thật quét được nhưng không chuyển được). Muốn quét thử bằng app ngân hàng thật thì thêm **một dòng** vào
`.streamlit\secrets.toml` (tên viết tắt ngân hàng hoặc mã BIN 6 số, số tài khoản, tên chủ tài khoản không dấu):

```toml
XI_MI_TK_THAT = "ACB 123456789 NGUYEN VAN A"
```

Bật lại bot, nhắn **nhắc chị Sáu trả nợ**, rồi lấy app ngân hàng khác quét ảnh mã: phải hiện đúng tên chủ tài khoản, số tiền và nội
dung `TRA NO CHI SAU`. Chuyển thử 1.000đ để xem nội dung có về tới không (tiền chuyển vào tài khoản thật thì Xì Mi **không thấy** –
bot chỉ đọc 3 ngân hàng giả lập). Ngân hàng không có trong bảng viết tắt (`BIN_NGAN_HANG` trong `ma_qr.py`) thì ghi mã BIN.
**Xóa dòng này trước khi trình chiếu cho giám khảo** (tên và số tài khoản thật sẽ hiện trên màn hình).

### 3.4. Chạy

Bấm đúp **`chay_demo_zalo.bat`** → mở cùng lúc App Ngân hàng A và bot Zalo.

Không có khóa Gemini thì chạy **`chay_demo_zalo.bat du-phong`** — bot không gọi AI, hiểu ý định bằng quy tắc.

Tắt: bấm `Ctrl+C` **một lần** ở cửa sổ bot, hiện `Terminate batch job (Y/N)?` thì gõ `Y` rồi Enter.

---

## 4. Thử luồng liên kết Zalo (phần hay nhất)

1. Mở App Ngân hàng A, đăng nhập `0900 000 001` / `Demo@2026`
2. Vào mục **Trợ lý** (thanh dưới) → bấm **Lấy mã liên kết Zalo**
3. Lần đầu app hiện **điều khoản**: tick mục bắt buộc, chọn thêm quyền sổ nợ / khoản vay / lời nhắc nếu muốn
4. Nhập lại mật khẩu → app hiện **mã 6 ký tự**, hết hạn sau 5 phút
5. Trong Zalo, nhắn cho bot của bạn: `0900 000 001` rồi nhắn mã (gửi chung một tin cũng được)
6. Liên kết xong, app tự báo. Giờ hỏi bot thoải mái

Vài câu thử:
- “hôm nay bán được bao nhiêu”
- “sáng giờ so với cả ngày hôm qua thì sao”
- “chị Ba nợ 200 ngàn”
- “ai còn nợ”
- “lời bao nhiêu”
- “nhắc tui trả mối thứ Sáu”

---

## 5. Mấy chỗ hay vướng

| Hiện tượng | Cách xử |
|---|---|
| Báo “chua cai Python” | Cài Python 3.12, nhớ tick “Add Python to PATH”, mở lại `.bat` |
| Bot không trả lời | Đang chạy hai bản bot cùng token? Tắt hết rồi chạy lại một bản |
| Muốn làm lại từ đầu | Xóa thư mục `du_lieu_zalo/`, hoặc nhắn bot `/batdau` |
| Muốn đổi hộ đang dùng | Nhắn bot `/ho` |
| Bot báo hết lượt Gemini | Gói miễn phí ~20 lượt/ngày. Chạy `chay_demo_zalo.bat du-phong` |
| Máy ít RAM, numpy báo lỗi | Các file `.bat` đã tự đặt 1 luồng cho OpenBLAS, chạy qua `.bat` là được |
| Đã gắn khóa mà bot vẫn báo thiếu token | File khóa bị lưu nhầm thành `secrets.toml.txt`, hoặc nằm sai chỗ. Chạy lại `tao_khoa.bat` cho chắc |
| Không tạo được thư mục `.streamlit` | Explorer chặn tên bắt đầu bằng dấu chấm. Dùng `tao_khoa.bat`, hoặc gõ tên `.streamlit.` có dấu chấm ở cuối |

---

## 6. Muốn chạy bộ kiểm thử

```
chay_kiem_thu_gemini.bat
```
hoặc bộ kiểm thử không cần khóa (nhanh, khoảng 18 giây):
```
python kiem_thu_tu_dong.py --ui
```

---

Chi tiết kỹ thuật đầy đủ: xem **`README.md`**.
