# Đọc trước khi chạy — Trợ lý Tiểu thương (AIC 2026, đội Xì Mi)

Bản mẫu gồm **3 phần chạy trên cùng một laptop**:

| Phần | Là gì | Cổng |
|---|---|---|
| **App Ngân hàng Demo** | App ngân hàng giả định: đăng nhập, xem giao dịch, cấp mã liên kết Zalo | 8502 |
| **Bot Zalo** | Trợ lý trả lời ngay trong khung chat Zalo | (không có cổng) |
| **Máy chủ ngân hàng giả lập** | Chỗ hai phần trên dùng chung dữ liệu — **tự tạo khi chạy, không phải cài gì** | — |

> Ngân hàng Demo là **ngân hàng giả định**, mọi số liệu đều **giả lập**. Không dùng logo hay tên ngân hàng thật.

---

## 1. Cài Python (chỉ làm một lần)

Cần **Python 3.12**. Chưa có thì cài từ [python.org](https://www.python.org/downloads/) — lúc cài nhớ **tick “Add Python to PATH”**.

Mấy file `.bat` tự lo phần còn lại: lần đầu chạy chúng tự tạo môi trường Python riêng và cài thư viện (cần Internet, mất vài phút).

---

## 2. Muốn xem nhanh, không cần khóa gì cả

Chỉ cần giải nén rồi **bấm đúp**:

- **`chay_app_ngan_hang.bat`** → mở App Ngân hàng Demo ở `http://localhost:8502`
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

### 3.4. Chạy

Bấm đúp **`chay_demo_zalo.bat`** → mở cùng lúc App Ngân hàng Demo và bot Zalo.

Không có khóa Gemini thì chạy **`chay_demo_zalo.bat du-phong`** — bot không gọi AI, hiểu ý định bằng quy tắc.

Tắt: bấm `Ctrl+C` **một lần** ở cửa sổ bot, hiện `Terminate batch job (Y/N)?` thì gõ `Y` rồi Enter.

---

## 4. Thử luồng liên kết Zalo (phần hay nhất)

1. Mở App Ngân hàng Demo, đăng nhập `0900 000 001` / `Demo@2026`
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
