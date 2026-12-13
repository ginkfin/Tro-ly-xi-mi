"""LIÊN KẾT TÀI KHOẢN ZALO ↔ TÀI KHOẢN NGÂN HÀNG (giả lập, "Ngân hàng Demo").

Khách nhắn cho bot SỐ ĐIỆN THOẠI đã đăng ký rồi MÃ LIÊN KẾT TRỢ LÝ (6 ký tự, có cả chữ lẫn số, vd K7M-4QP) ngân hàng cấp. Đúng cả hai thì bot nhớ
"tài khoản Zalo này là hộ nào" cho tới khi khách nhắn "hủy liên kết". Bot Zalo không đọc được số điện thoại của khách,
nên khách phải tự nhập.

Ba loại mã được chấp nhận (bot kiểm theo thứ tự này):
0. MÃ DO APP CẤP (bản giống thật nhất): App Ngân hàng Demo (app_ngan_hang.py) cấp qua "máy chủ ngân hàng giả lập"
   (may_chu_gia_lap.py, tệp dùng chung trên cùng laptop): mỗi lần bấm một mã riêng, dùng được 5 phút TÍNH TỪ LÚC BẤM, một lần.
1. MÃ THEO GIỜ (dự phòng khi không có máy chủ chung, vd web chạy trên mạng): đổi mỗi 5 phút theo mốc đồng hồ, dùng một lần.
   Tab "App Ngân hàng Demo" trong bản web demo hiện mã này.
   Web và bot KHÔNG cần kết nối với nhau: cả hai cùng giữ một khóa bí mật chung + xem giờ hiện tại rồi tự tính ra
   cùng một mã (HMAC, cùng nguyên lý ứng dụng tạo mã như Google Authenticator). Chấp nhận cả mã của khung 5 phút
   ngay trước, để khách nhập chậm vẫn kịp.
2. MÃ PHIẾU (dự phòng cho buổi demo): cố định, in trên phiếu phát cho Ban giám khảo, dùng được nhiều lần để nhiều
   người cùng thử một hộ. Dùng khi mất mạng, không mở được web, hoặc đồng hồ máy lệch.

Gọi là "mã liên kết trợ lý", KHÔNG gọi là OTP: trợ lý luôn dặn khách không đưa OTP cho ai, và bộ lọc chặn tin có chữ OTP.
Số điện thoại, họ tên, mã ở đây đều là giả lập.
"""
import hashlib
import hmac
import re
import secrets
import time
import unicodedata
from datetime import timedelta

HO_LIEN_KET = {
    "lan": dict(sdt="0900000001", chu_tk="NGUYEN THI LAN", ma_phieu="K7M4QP"),
    "tam": dict(sdt="0900000002", chu_tk="TRAN VAN TAM", ma_phieu="T9R2XB"),
    "hoa": dict(sdt="0900000003", chu_tk="LE THI HOA", ma_phieu="H5W8NC"),
}
# Mã 6 ký tự gồm chữ in hoa + số, bỏ các ký tự dễ nhìn nhầm (0/O, 1/I/L); luôn có ít nhất 2 chữ và 2 số.
CHU, SO = "ABCDEFGHJKMNPQRSTUVWXYZ", "23456789"
DO_DAI_MA = 6
CHU_KY_GIAY = 300  # mã theo giờ đổi mỗi 5 phút
SO_KHUNG_HET_HAN = 12  # mã của 1 giờ qua (trừ khung hiện tại và khung trước) → báo "hết hạn" thay vì "sai"
SO_LAN_SAI_TOI_DA = 5
THOI_GIAN_KHOA = timedelta(minutes=10)
# Khóa mặc định CÔNG KHAI (nằm trong mã nguồn) → ai đọc mã nguồn cũng tự tính được mã; chỉ hợp cho demo.
# Muốn mã thật sự bí mật: đặt MA_LIEN_KET_BI_MAT giống nhau ở secrets.toml của máy chạy bot VÀ của web.
KHOA_MAC_DINH = "xi-mi-aic2026-ma-lien-ket-demo"

_RE_SDT = re.compile(r"(?<!\d)(?:\+?84[\s.\-]?|0)(\d(?:[\s.\-]?\d){8})(?!\d)")


def chuan_sdt(cau):
    """Tìm số điện thoại di động Việt Nam trong tin nhắn → dạng 0xxxxxxxxx, kèm phần còn lại của tin. Không có → (None, cau)."""
    m = _RE_SDT.search(cau or "")
    if not m:
        return None, cau
    so = "0" + re.sub(r"\D", "", m.group(1))
    if so[1] not in "35789":  # đầu số di động: 03, 05, 07, 08, 09
        return None, cau
    return so, (cau[:m.start()] + " " + cau[m.end():]).strip()


def _khong_dau(s):
    s = unicodedata.normalize("NFD", s or "")
    return "".join(c for c in s if unicodedata.category(c) != "Mn").replace("đ", "d").replace("Đ", "D")


_RE_MA = re.compile(r"(?<![A-Z0-9])([A-Z0-9]{3})[\s\-._]?([A-Z0-9]{3})(?![A-Z0-9])")


def la_ma_hop_le(m):
    return (len(m) == DO_DAI_MA and all(c in CHU + SO for c in m)
            and sum(c in SO for c in m) >= 2 and sum(c in CHU for c in m) >= 2)


def tach_ma(cau):
    """Mã liên kết trong tin: 6 ký tự chữ + số, không phân biệt hoa thường, cho phép cách quãng
    (vd “K7M-4QP”, “k7m4qp”, “mã là K7M 4QP nha”). Không thấy → None."""
    t = _khong_dau(cau).upper()
    for m in _RE_MA.finditer(t):
        ma = m.group(1) + m.group(2)
        if any(c.isdigit() for c in ma) and any(c.isalpha() for c in ma):
            return ma
    return None


def hien_ma(ma):
    """K7M4QP → K7M-4QP (dễ đọc, dễ gõ)."""
    return f"{ma[:3]}-{ma[3:]}" if ma and len(ma) == DO_DAI_MA else ma


def ma_ngau_nhien():
    """Mã mới cho app cấp: ngẫu nhiên an toàn (secrets), luôn có ≥ 2 chữ và ≥ 2 số."""
    while True:
        ma = "".join(secrets.choice(CHU + SO) for _ in range(DO_DAI_MA))
        if la_ma_hop_le(ma):
            return ma


def che_sdt(sdt):
    return f"{sdt[:4]}***{sdt[-3:]}"


def che_ten_chu(ten):
    """NGUYEN THI LAN → NGUYEN T*** L**"""
    p = ten.split()
    return " ".join([p[0]] + [x[0] + "*" * max(len(x) - 1, 3 if i < len(p) - 2 else 1) for i, x in enumerate(p[1:])])


def tim_ho(sdt):
    return next((ma for ma, h in HO_LIEN_KET.items() if h["sdt"] == sdt), None)


def khung(epoch=None):
    return int((time.time() if epoch is None else epoch) // CHU_KY_GIAY)


def giay_con_lai(epoch=None):
    e = time.time() if epoch is None else epoch
    return CHU_KY_GIAY - int(e) % CHU_KY_GIAY


def ma_theo_gio(khoa, ma_ho, k):
    """Mã 6 ký tự (chữ + số) của hộ ma_ho trong khung 5 phút thứ k (HMAC-SHA256 trên khóa bí mật chung)."""
    sdt = HO_LIEN_KET[ma_ho]["sdt"]
    b = hmac.new((khoa or KHOA_MAC_DINH).encode(), f"{ma_ho}|{sdt}|{k}".encode(), hashlib.sha256).digest()
    # vị trí 0, 2, 4 là chữ; 1, 3, 5 là số → luôn đủ 3 chữ, 3 số, dễ đọc
    return "".join((CHU if i % 2 == 0 else SO)[b[i] % len(CHU if i % 2 == 0 else SO)] for i in range(DO_DAI_MA))


def xac_minh(sdt, ma, khoa=None, epoch=None, da_dung=None, cho_phep_phieu=True, may_chu=None, chat_id=None):
    """Kiểm (số điện thoại, mã). Trả (kết_quả, mã_hộ, khóa_dùng_một_lần):
    kết_quả = "dung_app" | "dung_phieu" | "dung_theo_gio" | "da_dung" | "het_han" | "sai";
    khóa_dùng_một_lần = (mã_hộ, khung) của mã theo giờ để đánh dấu đã dùng (mã app được máy chủ tự đánh dấu).
    Số điện thoại không có trong danh sách cũng trả "sai" (không cho biết số nào đã đăng ký)."""
    ma_ho = tim_ho(sdt)
    ma = (ma or "").upper().replace("-", "")
    if not ma_ho or not ma:
        return "sai", None, None
    if may_chu is not None:
        kq = may_chu.dung_ma(ma, ma_ho, time.time() if epoch is None else epoch, chat_id=chat_id)
        if kq == "dung":
            return "dung_app", ma_ho, None
        if kq in ("da_dung", "het_han"):
            return kq, ma_ho, None
    if cho_phep_phieu and hmac.compare_digest(ma, HO_LIEN_KET[ma_ho]["ma_phieu"]):
        return "dung_phieu", ma_ho, None
    k0 = khung(epoch)
    da_dung = da_dung if da_dung is not None else set()
    for k in (k0, k0 - 1):
        if hmac.compare_digest(ma, ma_theo_gio(khoa, ma_ho, k)):
            return ("da_dung" if (ma_ho, k) in da_dung else "dung_theo_gio"), ma_ho, (ma_ho, k)
    for k in range(k0 - 2, k0 - 2 - SO_KHUNG_HET_HAN, -1):
        if hmac.compare_digest(ma, ma_theo_gio(khoa, ma_ho, k)):
            return "het_han", ma_ho, None
    return "sai", None, None
