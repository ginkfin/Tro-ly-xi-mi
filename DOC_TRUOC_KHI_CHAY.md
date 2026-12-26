# Đọc trước khi chạy — Trợ lý Tiểu thương (AIC 2026, đội Xì Mi)

Bản mẫu gồm **3 phần chạy trên cùng một laptop**:

| Phần | Là gì | Cổng |
|---|---|---|
| **App Ngân hàng A** | App ngân hàng giả định: đăng nhập, xem giao dịch, cấp mã liên kết Zalo | 8502 |
| **Bot Zalo** | Trợ lý trả lời ngay trong khung chat Zalo | (không có cổng) |
| **Máy chủ ngân hàng giả lập** | Chỗ hai phần trên dùng chung dữ liệu — **tự tạo khi chạy, không phải cài gì** | — |

> Ngân hàng A là **ngân hàng giả định**, mọi số liệu đều **giả lập**. Không dùng logo hay tên ngân hàng thật.

### Bản Chung kết: Xì Mi là bên thứ ba, xem nhiều ngân hàng
Bot và app chạy **chế độ bên thứ ba** với 3 ngân hàng giả lập **A, B, C**. Trang app có nút **📱 Điện thoại / 💻 Máy tính** trên đầu; khi diễn dùng **Điện thoại**.

> **Bản cập nhật 26/12.** Bot trả lời ngắn hơn, có luồng **chốt** sổ, ghi nhiều khoản từ một câu nói, AI đoán loại tiền, xuất sổ Excel, mời người nhà.
> **Người chưa nối ngân hàng nào cũng dùng được**: nhắn “chị Hạnh bán bún bò” là có sổ riêng, ghi được bằng lời nói, ảnh, sao kê Excel hoặc PDF, tin báo tiền vào.
> Phần thêm nằm trong `them_26_12.py`, `ho_moi.py`, `hoi_dap.py`, `ghi_nhieu.py`, `doan_loai.py`, `xuat_so.py`, `sao_ke_pdf.py`. Muốn quay về cách trả lời cũ: đặt biến môi trường `XI_MI_TIN_GON=0`.

#### Trước khi lên sân khấu
1. Bấm đúp `chay_demo_zalo.bat` (quay video demo hay tập cho khớp số trên slide thì chạy **`chay_demo_zalo.bat ngay-thi`**: giả lập 17 giờ 45 ngày 28/12, đồng hồ đứng yên). Mở trang `http://localhost:8502` để sẵn điện thoại giả lập trên laptop.
2. Nhìn cửa sổ bot, chờ dòng **`AI sẵn sàng: …`**. Nếu hiện `[CẢNH BÁO] AI CHƯA dùng được` thì khóa AI hỏng hoặc hết lượt: bot vẫn chạy bằng quy tắc, nhưng không đọc được ảnh và không hiểu câu khó.
3. Chép sẵn ba tệp trong thư mục **`mau_demo`** vào máy sẽ gửi Zalo: `sao_ke_Ngan_hang_D.xlsx`, `anh_lich_su_Ngan_hang_E.png`, và `sao_ke_Ngan_hang_F.pdf` (để dành, khi giám khảo hỏi “app ngân hàng chỉ cho tải PDF”).
4. Nhắn bot **/batdau** để xóa hết dữ liệu tập dượt (tiền mặt, sổ nợ, lượt AI đếm lại từ 0).

#### Kịch bản diễn khoảng 4 phút
Số bên dưới là lúc 17 giờ 45 ngày 28/12; giờ khác thì số hôm nay khác, số cả năm gần như giữ nguyên.

| # | Nhắn hoặc làm | Bot trả lời | Trả lời góp ý nào của ban giám khảo |
|---|---|---|---|
| 1 | **có người xưng cán bộ thuế kêu tui bấm link cài app** | Can ngay: đừng bấm, đừng đọc mã, app thuế chỉ tải từ kho chính thức | Tiểu thương sợ bị lừa qua Zalo |
| 2 | **thuế năm nay** | 911.530.000 đồng, còn cách mốc 1 tỷ 88.470.000 đồng | |
| 3 | **kết nối ngân hàng** → **3** → bấm đường dẫn → trên điện thoại giả lập chạm vân tay → **Đồng ý** | “✅ Nối xong Ngân hàng C” | Open Banking, luồng chuyển hướng theo mẫu Thông tư 64 |
| 4 | **chốt** | Chuyển khoản hôm nay ở 3 ngân hàng, hỏi tiền mặt | |
| 5 | Bấm micro trên bàn phím Zalo, nói: **“tiền mặt được hai triệu ba, trả tiền thịt một triệu tám, chú Bảy còn thiếu một trăm ba mươi lăm ngàn”** | Đọc lại 3 khoản, chưa ghi | Dễ dùng hơn app nhập tay |
| 6 | **đúng** | Một con số hôm nay, và **đã vượt mốc 1 tỷ**: thiếu Ngân hàng C là không biết | Một hộ dùng nhiều ngân hàng |
| 7 | **đúng** (bot đoán “ME GUI CON” là tiền người nhà) | Tách 2 triệu ra khỏi tiền bán, nhớ luôn người gửi, và **báo rõ doanh thu năm giảm bao nhiêu** (người này còn các khoản cũ chưa trả lời, cũng bỏ ra luôn) | AI |
| 8 | Gửi tệp `sao_ke_Ngan_hang_D.xlsx` → **1** → **đúng** → **0** | Đọc 24 giao dịch, đoán “con gui me tien thuoc” là tiền người nhà | Ngân hàng không cho dữ liệu thì sao |
| 9 | Gửi ảnh `anh_lich_su_Ngan_hang_E.png` → **1** | AI đọc 6 khoản trong ảnh | Như trên |
| 10 | **thuế năm nay** | “Cộng từ **5 ngân hàng**: A, B, C, D (sao kê), E (ảnh), và tiền mặt” | **4 đến 5 ngân hàng** |
| 11 | **/nghen b** → **hôm nay bán được bao nhiêu** → **/nghen b** | “Ngân hàng B đang nghẽn… số này chưa có tiền vào ở đó” | **Ngân hàng không cho dữ liệu thì gãy** |
| 11b | **/tatai** → **hôm nay bán được bao nhiêu** → **/batai** | Tắt AI mà bot vẫn ra số ngay | **Đông người thì AI quá tải, cháy token** |
| 11c | **Điện thoại thứ hai, chưa dùng bao giờ**: bấm micro trên bàn phím Zalo, nói “tôi là chị Hạnh, bán bún bò” (tin thoại cũng được, nhưng chỉ diễn khi đã thử trên Zalo thật), rồi nhắn **tiền mặt hôm nay 1tr2**, **chốt** | Mở sổ trong một câu, chốt được ngay, không cần ngân hàng nào | **Ngân hàng không cho dữ liệu** thì vẫn dùng được; hộ lớn tuổi khỏi gõ |
| 12 | **xuất sổ Excel** → mở tệp cho xem | Sổ mẫu **S2a-HKD** vì quán đã trên 1 tỷ (dưới 1 tỷ thì S1a-HKD), đủ 12 tháng, có dòng thuế | |

Câu để cho thấy AI hiểu lời nói lộn xộn (quy tắc không tách được, AI tách được): **“sáng giờ thu tiền mặt triệu rưỡi à mà bà Sáu ăn 2 tô chưa trả 80 ngàn”**.

Bị hỏi khó thì nhắn thử tại chỗ: **có tốn tiền không**, **có báo thuế không**, **tui xài vietcombank với mb được không** (bot nói thật là chưa nối được), **làm sao để khỏi vượt 1 tỷ** (bot không giúp né thuế), **khoản 2 triệu hôm qua là tiền mẹ gửi** (bot tìm khoản, hỏi xác nhận rồi mới bỏ ra).
Gửi sao kê rồi muốn xem trước thì nhắn **liệt kê**; lỡ nhắn câu khác thì nhắn **ghi sao kê**, khỏi gửi lại file.

#### Giám khảo muốn thử bằng số của mình
Cho quét mã QR của bot, rồi nhắn **mở sổ** (hoặc nói luôn “cô Ba bán chè”). Mỗi Zalo một sổ riêng, tách hẳn khỏi ba hộ mẫu, bật lại bot vẫn còn, **/batdau** không xóa.
- Ghi: **tiền mặt 2 triệu**, **chuyển khoản 800k**, **cô Tư thiếu 135**, **mua thịt 1tr8**, hoặc kể một hơi nhiều khoản. Ghi nhầm: **à nhầm 1tr8**. Xem lại: **ai ghi hôm nay**, **xóa dòng 2**.
- **từ đầu năm 600 triệu**: để em canh mốc 1 tỷ. Chưa có số này thì em nói là chưa biết, không nói “chưa phải nộp thuế”.
- Xem phần nối ngân hàng: **xem hộ mẫu**, xong thì **về sổ của tôi**.
- Xóa hết: **hủy liên kết**.

**Đừng xin sao kê, ảnh thật của giám khảo.** Ảnh và PDF được gửi cho AI bên ngoài đọc (khóa miễn phí thì nhà cung cấp được dùng dữ liệu). Thi xong nhớ xóa thư mục `du_lieu_zalo`.

#### Lệnh của người trình diễn
| Lệnh | Việc |
|---|---|
| **/batdau** | Chạy lại từ đầu: chị Lan nối sẵn A + B, sổ trống |
| **/moi** | Đưa máy này về như người chưa biết Xì Mi (thử màn làm quen); sổ tự mở được cất lại, nhắn **về sổ của tôi** để mở |
| **/ho lan**, **/ho tam**, **/ho hoa** | Đổi hộ mẫu |
| **/nghen b** | Giả lập Ngân hàng B nghẽn; nhắn lần nữa thì hết |
| **/tatai**, **/batai** | Tắt, bật AI ngay lúc đang diễn: tắt rồi nhắn **chốt** vẫn ra số (trả lời câu “đông người thì AI quá tải, cháy token”) |
| **/khoanla**, **/trano** | Mô phỏng khoản tiền lạ vào, khách trả nợ |
| **menu đầy đủ** | Danh sách mọi lệnh cũ |

#### Bot KHÔNG tự đọc ngân hàng
Phụ lục 01 mục 3 của Thông tư 64 ghi API xem thông tin “chỉ áp dụng với các truy vấn mà khách hàng chủ động thực hiện”. Vì vậy mặc định bot chỉ đọc ngân hàng khi chủ quán nhắn. Buổi tối (nếu chủ quán bật) bot chỉ nhắc “chốt sổ hôm nay chưa”, không kèm con số. Muốn bật lại cách cũ (tự đọc, tự báo “đã tới 90% mốc 1 tỷ”) để tập dượt: `XI_MI_DOC_NEN=1`.

Hòm thư (cổng 8503) do **bot tự mở** khi chạy: tắt bot thì bấm Đồng ý xong trình duyệt báo không vào được trang – bật bot lại.
Cửa sổ bot in dòng `Hòm thư Xì Mi (ngân hàng chuyển khách về đây): http://…:8503/ngan-hang/ve` là đã mở.

Mặc định mọi địa chỉ là `localhost` nên **chỉ bấm được trên laptop chạy demo** (dùng Zalo PC trên laptop đó). Muốn giám khảo bấm
từ điện thoại (cùng Wi-Fi với laptop): gõ `ipconfig`, lấy dòng IPv4 (ví dụ 192.168.1.23), mở `chay_demo_zalo.bat` bằng Notepad,
bỏ chữ `rem` ở dòng `rem set "XI_MI_DIA_CHI=192.168.1.23"` và thay số IP, rồi chạy lại. Lần đầu Windows hỏi tường lửa: chọn
**Allow** cho mạng Private. Bot và app ngân hàng phải cùng giá trị này (file .bat đó mở cả hai; chạy riêng thì đặt ở cả hai cửa
sổ). Wi-Fi hội trường có thể chặn máy này nói chuyện với máy kia: thử trước, không được thì dùng Zalo trên laptop. Có thể đặt thêm
`XI_MI_LINK_ZALO=https://zalo.me/...` (đường dẫn tới bot) để trang hòm thư hiện nút **Quay lại Zalo**.

Giới hạn **10 câu cần AI mỗi máy mỗi ngày** (chốt sổ, thuế, tiền mặt, ghi nợ… không tính lượt vì trả lời bằng quy tắc). Trước giờ thi nhắn
**/batdau** để đếm lại từ 0; tập dượt nhiều thì đặt biến môi trường `XI_MI_GIOI_HAN_AI=0` (tắt giới hạn) – nhớ bỏ khi thi.

#### Dùng AI của Viettel (tùy chọn, nên thử trước ngày thi)
1. Mở `https://platform.viettelai.vn` → **Trải nghiệm ngay** → đăng ký tài khoản (được tặng 60.000 credits) → tạo **API key**.
2. Thêm vào `.streamlit\secrets.toml` (hoặc chạy lại `tao_khoa.bat`, bước 3/3):
   ```toml
   VIETTEL_API_KEY = "khóa vừa tạo"
   ```
3. Bấm đúp **`chay_so_sanh_ai.bat`** để đo Viettel, Gemini, Claude trên cùng một bộ câu. Chỉ khi Viettel đo tốt mới đặt
   `AI_UU_TIEN = "viettel,gemini,claude"`. Không đặt thì thứ tự mặc định là **claude, gemini, viettel** (Viettel đứng cuối vì đội chưa chạy với khóa thật).

Có nhiều khóa thì bot tự xếp hàng: AI đứng đầu nghẽn hoặc hỏng khóa thì chuyển sang AI sau, khách không thấy lỗi. Chính sách của Viettel Model Hub cho phép dùng dữ liệu để huấn luyện AI, nên cũng như khóa Gemini miễn phí: **đừng gửi ảnh thật của khách**.

#### Biến môi trường mới
| Biến | Mặc định | Việc |
|---|---|---|
| `XI_MI_TIN_GON` | 1 | Tin ngắn và mọi phần thêm ngày 26/12; `0` là cách trả lời cũ |
| `XI_MI_DOC_NEN` | 0 | `1`: bot tự đọc ngân hàng theo lịch (trái Phụ lục 01 mục 3, chỉ để thử) |
| `XI_MI_KIEU_DONG_Y` | cả 3 chuyển hướng | `b=tren_app,c=otp`: hai kiểu ngoài mẫu Thông tư 64; **không diễn kiểu OTP** |
| `XI_MI_TEN_HKD` | 1 | Tài khoản mẫu đứng tên “HO KINH DOANH …” |
| `XI_MI_GIA_THANG`, `XI_MI_LIEN_HE` | 39000, tên đội | Giá dự kiến và tên đội trong câu trả lời |

Lệnh khác trên Zalo: **ngân hàng đã kết nối**, **thu hồi ngân hàng B**, **mã QR quầy** (bot vẽ ảnh mã trên máy rồi gửi thẳng), **tách tiền hàng**, **danh sách giải trình**, **chi tiết thuế**, **chỉ hỏi khoản từ 500k**.
Bấm đúp **`chay_open_api.bat`** để mở trang `http://localhost:8600/docs` (API của 3 ngân hàng; cần cài thêm `fastapi uvicorn`, file bat tự cài).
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
hoặc bộ kiểm thử không cần khóa (vài phút):
```
python kiem_thu_tu_dong.py --ui     # cả bộ, gồm phần kiểm cách chạy mới
python kiem_thu_26_12.py            # chỉ phần thêm ngày 26/12, khoảng một phút
```

---

Chi tiết kỹ thuật đầy đủ: xem **`README.md`**.
