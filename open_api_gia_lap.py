"""OPEN API GIẢ LẬP CỦA 3 NGÂN HÀNG – mô phỏng nhóm (b) "thông tin khách hàng" của Thông tư 64/2024/TT-NHNN.

Xì Mi là BÊN THỨ BA: không phải ngân hàng, không giữ tiền, chỉ được XEM khi chủ hộ đồng ý. File này đóng vai phía NGÂN HÀNG
(ô cửa API mà ngân hàng mở ra); phía Xì Mi nằm ở ket_noi_ngan_hang.py.

Ba luật chơi của Thông tư 64 mà bản mô phỏng làm theo:
1. Bên thứ ba phải có hợp đồng với ngân hàng  → mỗi ngân hàng chỉ nhận bên thứ ba có trong KHACH_HANG_OAUTH (client_id +
   địa chỉ chuyển về đã đăng ký theo hợp đồng).
2. Chỉ nhóm (b): xác nhận/lấy sự đồng ý, cấp – làm mới – thu hồi token, danh sách tài khoản, chi tiết tài khoản, lịch sử giao dịch.
   KHÔNG có nhóm (c) (khởi tạo thanh toán, nạp/rút ví): file này không có hàm nào chuyển được tiền.
3. Phải có khách đồng ý; quyền truy cập tối đa 180 ngày; khách xem được đã cho ai xem gì và thu hồi được (màn "Ứng dụng được
   phép xem" trong app_ngan_hang.py). Ngân hàng ghi nhật ký mọi lần bên thứ ba đọc dữ liệu.

Luồng đồng ý = LUỒNG CHUYỂN HƯỚNG của Thông tư 64 (Phụ lục 01, mục 3 – OAuth 2.0 "authorization code" + PKCE):
  1. Bên thứ ba (Xì Mi) đưa khách tới trang ủy quyền của ngân hàng: GET /authorize?response_type=code&client_id=…
     &redirect_uri=…&scope=AIS&state=…&code_challenge=…&code_challenge_method=S256   (API 3.1 "Xác nhận và lấy sự đồng ý")
     → kiem_yeu_cau_uy_quyen(): ngân hàng kiểm bên thứ ba đã ký hợp đồng, địa chỉ chuyển về đúng địa chỉ đã đăng ký.
  2. Khách ĐĂNG NHẬP NGÂN HÀNG trên trang đó, xem bên thứ ba xin gì, bấm Đồng ý / Từ chối → uy_quyen(): ngân hàng ghi sự đồng ý
     cho đúng khách vừa đăng nhập và chuyển khách về redirect_uri kèm MÃ ỦY QUYỀN (code, dùng 1 lần, 180 giây) + state.
  3. Bên thứ ba đổi mã lấy token: cap_token(code, code_verifier) (API 3.2 "Lấy mã truy cập"); ngân hàng kiểm PKCE: băm của
     code_verifier phải trùng code_challenge ở bước 1 → ai nhặt được mã ủy quyền cũng không đổi lấy token được. Ngân hàng trả
     HAI vé: access_token (đọc dữ liệu, sống 1 giờ) và refresh_token (chỉ để xin access_token mới, sống tới hết sự đồng ý).
  4. Đọc dữ liệu bằng access_token; hết 1 giờ thì làm mới bằng refresh_token (API 3.3, cấp cặp vé mới, cặp cũ bỏ); thu hồi
     (API 3.4 – bên thứ ba, hoặc khách trong app ngân hàng).
Ngân hàng không biết số điện thoại khách đăng ký với bên thứ ba: sự đồng ý gắn với người ĐĂNG NHẬP ở bước 2.

Dữ liệu: KHÔNG sinh dữ liệu mới. Giao dịch cũ của du_lieu.py (vốn ở "một tài khoản Ngân hàng A") được TÁCH ra các ngân hàng
theo tỷ lệ cố định của từng hộ → Xì Mi gộp lại thì ra ĐÚNG số cũ (kịch bản demo chị Lan giữ nguyên, kiểm thử kiểm điều này).
Mỗi ngân hàng trả lịch sử giao dịch theo một định dạng riêng (giống ngoài đời), phía Xì Mi phải chuẩn hóa.

Tất cả tên ngân hàng, số tài khoản, số điện thoại ở đây đều GIẢ LẬP. Ngoài đời mỗi ngân hàng là một hệ thống riêng; bản demo
gom vào một tệp dùng chung (máy chủ giả lập, may_chu_gia_lap.py) để app và bot chạy trên cùng laptop.
"""
import base64
import hashlib
import os
import secrets
import threading
import time
from datetime import datetime
from urllib.parse import urlencode

import numpy as np
import pandas as pd

import cau_hinh_thue as ct
import lien_ket as lk
from dia_chi_demo import url_hom_thu
from du_lieu import TZ

# ------------------------------------------------------------------ danh mục ngân hàng giả lập
# Mã ngắn (dùng trong lệnh "kết nối ngân hàng B"), tên hiển thị, kiểu định dạng dữ liệu trả về.
NGAN_HANG_GL = {
    "a": dict(ten="Ngân hàng A", ten_ngan="A", dinh_dang="a-v1", goi_khac=("a", "ngan hang a")),
    "b": dict(ten="Ngân hàng B", ten_ngan="B", dinh_dang="b-v2", goi_khac=("b", "ngan hang b")),
    "c": dict(ten="Ngân hàng C", ten_ngan="C", dinh_dang="c-json", goi_khac=("c", "ngan hang c")),
}
MA_NH = list(NGAN_HANG_GL)

# Tài khoản thanh toán của từng hộ ở từng ngân hàng (giả lập). Tài khoản ở Ngân hàng A trùng số cũ của app.
TAI_KHOAN_NH = {
    "lan": {"a": "1900261101", "b": "6868040101", "c": "8860010001"},
    "tam": {"a": "1900261102", "b": "6868040102"},
    "hoa": {"a": "1900261103", "c": "8860010003"},
}
# Tỷ lệ tiền bán hàng khách chuyển vào từng ngân hàng (khách quét QR nào thì tiền về ngân hàng đó).
TY_LE_BAN_HANG = {
    "lan": {"a": 0.55, "b": 0.30, "c": 0.15},
    "tam": {"a": 0.65, "b": 0.35},
    "hoa": {"a": 0.70, "c": 0.30},
}
# Tài khoản cá nhân của chủ hộ: hằng tháng chủ hộ tự chuyển tiền từ đây sang tài khoản kinh doanh ở Ngân hàng A.
TK_CA_NHAN = {"lan": "c", "tam": "b", "hoa": "c"}
NH_CHINH = "a"  # khoản vay, hoàn tiền nằm ở đây

# Tài khoản định danh "tiền hàng" (ngân hàng gọi là thu hộ qua tài khoản định danh / tài khoản ảo – VA): một số tài khoản
# PHỤ gắn với tài khoản thanh toán; tiền vào số phụ vẫn về tài khoản chính, nhưng ngân hàng GHI LẠI tiền đi qua số phụ nào.
# Mã QR dán ở quầy trỏ vào số phụ → khoản vào qua đó chắc chắn là tiền hàng (khách không sửa được như nội dung chuyển khoản).
# Cấu trúc số giống tài liệu VietinBank "Thu hộ định danh gắn mã VietQR": tiền tố 4 số của tài khoản gốc + phần tùy biến.
# Ngân hàng C CỐ Ý không có dịch vụ này: Xì Mi vẫn chạy, chỉ kém chắc chắn hơn (câu "ngân hàng không cho thì gãy").
TIEN_TO_DINH_DANH = {"a": "9630", "b": "6869"}
TK_DINH_DANH = {h: {nh: TIEN_TO_DINH_DANH[nh] + stk[-6:] for nh, stk in ds.items() if nh in TIEN_TO_DINH_DANH}
                for h, ds in TAI_KHOAN_NH.items()}
TY_LE_GO_TAY = 0.04  # khách tự gõ số tài khoản chính thay vì quét mã ở quầy → không qua số phụ, không có ghi chú in sẵn

# Mã QR quầy có GHI CHÚ in sẵn (chuẩn VietQR có chỗ chứa nội dung chuyển khoản; Xì Mi tự tạo được, không cần ngân hàng cho thêm
# gì → dùng được ở MỌI ngân hàng, kể cả Ngân hàng C). Khách quét mã thì app tự điền ghi chú; gần như không ai sửa.
GHI_CHU_QR = "TIEN HANG"
TY_LE_SUA_GHI_CHU = 0.05  # giả lập: số ít khách quét mã nhưng xóa / gõ lại nội dung (không có số liệu thật)

# Tiền NGƯỜI NHÀ / cá nhân chuyển vào tài khoản kinh doanh (không phải tiền hàng) – đúng nỗi lo thuế 2026: tiền vào tài khoản
# đã khai được coi là doanh thu, trừ khi chứng minh là giao dịch cá nhân. Giả lập: khoảng 3 khoản/tháng, buổi tối.
# (tên đầy đủ, số tài khoản người chuyển, ngân hàng người chuyển, nội dung chuyển khoản)
NGUOI_NHA = {
    "lan": [("TRAN THI MAI", "0451000123456", "Ngân hàng C", "ME GUI CON"), ("NGUYEN VAN KHOA", "1027003344556", "Ngân hàng B", "CHUYEN TIEN")],
    "tam": [("PHAM THI THU", "0071002233445", "Ngân hàng A", "VO CHUYEN"), ("LE VAN DUC", "5550001112223", "Ngân hàng C", "TRA TIEN MUON")],
    "hoa": [("LE MINH ANH", "0210007788990", "Ngân hàng B", "CON GUI ME"), ("TRAN VAN BAO", "3330002221110", "Ngân hàng A", "")],
}
SO_TIEN_NGUOI_NHA = (500_000, 700_000, 1_000_000, 1_500_000, 2_000_000)
# Dàn dựng cho kịch bản demo (giống moc_dan_dung của du_lieu.py): tối 27/12 mẹ chị Lan chuyển 2 triệu vào tài khoản kinh doanh.
NGUOI_NHA_DAN_DUNG = {("lan", "2026-12-27"): dict(gio=(20, 15), so_tien=2_000_000, nguoi=0, nh="a")}
# Tiền SÀN THƯƠNG MẠI ĐIỆN TỬ trả doanh thu bán online (cô Hoa bán vải cả trên Shopee). Theo Nghị định 117/2025/NĐ-CP, sàn có
# chức năng thanh toán đã khấu trừ và nộp thuế thay. Khoản này VẪN là doanh thu (ngưỡng 1 tỷ cộng mọi kênh bán); phía Xì Mi tách
# riêng để trừ phần thuế sàn đã khấu trừ khi tính số còn phải nộp (Nghị định 68/2026/NĐ-CP Điều 8 khoản 1 điểm b, Điều 12).
# Giả lập: thứ Hai hằng tuần sàn chuyển tiền kỳ trước (đã trừ phí, thuế) vào tài khoản kinh doanh chính.
SAN_TMDT_HO = {"hoa": dict(ten="CONG TY TNHH SHOPEE", so_tk="0071000555888", nh_gui="Ngân hàng D", nh="a", gio=(10, 5),
                           tu=(1_200_000, 3_800_000))}

# Bên thứ ba đã ký hợp đồng Open API với ngân hàng (Thông tư 64, Điều 8): client_id → tên trong hợp đồng + địa chỉ chuyển về
# (redirect_uri) đã đăng ký. Ngân hàng CHỈ chuyển khách về đúng địa chỉ này – kẻ gian sửa redirect_uri trong đường dẫn để hứng mã
# ủy quyền thì bị từ chối ngay ở trang ngân hàng. Địa chỉ = hòm thư của Xì Mi chạy chung với bot (hom_thu_xi_mi.py); bản demo
# là http://localhost:8503/ngan-hang/ve (đổi máy bằng XI_MI_DIA_CHI, xem dia_chi_demo.py); ngoài đời là địa chỉ https.
KHACH_HANG_OAUTH = {"xi-mi": dict(ten="Xì Mi", redirect_uri=url_hom_thu())}
BEN_THU_BA_DA_KY = {v["ten"] for v in KHACH_HANG_OAUTH.values()}
PHAM_VI_HO_TRO = {"tai_khoan": "danh sách và chi tiết tài khoản", "giao_dich": "lịch sử giao dịch (tiền vào, tiền ra)"}
PHAM_VI_SCOPE = {"AIS": ("tai_khoan", "giao_dich")}  # scope trong đường dẫn ủy quyền (Phụ lục 01: scope AIS) → phạm vi
SO_NGAY_TOI_DA = 180  # Thông tư 64: quyền truy cập sau khi đồng ý không quá 180 ngày
HAN_MA_UY_QUYEN_GIAY = 180  # mã ủy quyền dùng 1 lần, sống 180 giây (Thông tư 64, Phụ lục 01 mục 1)
HAN_VE_TRUY_CAP_GIAY = 3600  # access_token sống 1 giờ = mức tối đa Thông tư 64 (Phụ lục 01 mục 1) cho nhóm API xem thông tin
# MỖI NGÂN HÀNG MỘT KIỂU LẤY SỰ ĐỒNG Ý (ngoài đời mỗi ngân hàng tự chọn: SePay ghi nhận ACB hỏi OTP qua SMS / SafeKey, VPBank mở
# cửa sổ của ngân hàng rồi hỏi OTP; Thông tư 64 nêu luồng chuyển hướng, luồng tách rời – duyệt trên app – và OTP):
#   A – chuyen_huong: Xì Mi gửi đường dẫn → app (hoặc trang web) Ngân hàng A mở ra → khách đăng nhập, bấm Đồng ý.
#   B – tren_app: Xì Mi gửi yêu cầu cho Ngân hàng B → app B trên điện thoại khách hiện thông báo → khách chọn đúng SỐ KHỚP đang
#       hiện trên Zalo và nhập PIN để duyệt (luồng tách rời, kiểu OpenID CIBA; số khớp chống duyệt nhầm yêu cầu của kẻ gian).
#   C – otp: khách nhắn Xì Mi số tài khoản → Ngân hàng C nhắn MÃ OTP tới số điện thoại khách đăng ký ở ngân hàng → khách nhắn mã
#       vào Zalo cho Xì Mi → Xì Mi gửi mã cho ngân hàng kiểm (người đọc được tin nhắn của số đó mới có mã).
# Ở tầng API, cả 3 ngân hàng vẫn nhận luồng chuyển hướng (dùng để đặt kết nối mẫu cho buổi demo và trong kiểm thử).
# MẶC ĐỊNH cả 3 ngân hàng dùng luồng CHUYỂN HƯỚNG: với API xem tài khoản, Thông tư 64 (Điều 5 khoản 1, Phụ lục 01 mục 3) chỉ mô tả một luồng này.
# Kiểu B, C ở trên là cách một số nơi làm ngoài mẫu; giữ trong mã để thử, bật bằng XI_MI_KIEU_DONG_Y="b=tren_app,c=otp". Không diễn kiểu OTP
# trên sân khấu: tập cho khách đọc mã OTP vào khung chat là thói quen kẻ lừa đảo lợi dụng.
KIEU_DONG_Y = {"a": "chuyen_huong", "b": "chuyen_huong", "c": "chuyen_huong"}
for _x in (os.environ.get("XI_MI_KIEU_DONG_Y") or "").split(","):
    _k, _, _v = _x.strip().partition("=")
    if _k in KIEU_DONG_Y and _v in ("chuyen_huong", "tren_app", "otp"):
        KIEU_DONG_Y[_k] = _v
TEN_KIEU_DONG_Y = {"chuyen_huong": "đồng ý trong app / trang của ngân hàng", "tren_app": "duyệt trong app ngân hàng",
                   "otp": "mã OTP qua tin nhắn", "mau_demo": "kết nối mẫu của buổi demo"}
HAN_YEU_CAU_GIAY = 300  # yêu cầu duyệt trên app và mã OTP sống 5 phút
SO_LAN_SAI_OTP = 5  # nhập sai mã OTP 5 lần → hủy yêu cầu, phải xin mã mới
TEN_SMS = {"a": "NganHangA", "b": "NganHangB", "c": "NganHangC"}  # tên người gửi tin nhắn (brandname) của từng ngân hàng
GIU_NHAT_KY = 300  # số dòng nhật ký truy cập giữ cho mỗi ngân hàng (bản demo; ngoài đời: tối thiểu 3 tháng, sao lưu 1 năm)

# Định danh API theo nhóm (b) – để đối chiếu với danh mục của Thông tư 64 (trang /docs của api_http.py dùng lại)
DANH_MUC_API = [
    ("authorize", "API Xác nhận và lấy sự đồng ý của khách hàng – GET /authorize, luồng chuyển hướng (khách đăng nhập, đồng ý "
                  "trên trang ngân hàng)"),
    ("dong_y_otp", "API Xác nhận và lấy sự đồng ý – kiểu OTP (Ngân hàng C): ngân hàng nhắn mã tới số điện thoại khách đăng ký, "
                   "bên thứ ba gửi lại mã khách đọc được → cấp vé"),
    ("dong_y_tren_app", "API Xác nhận và lấy sự đồng ý – kiểu duyệt trên app (Ngân hàng B, luồng tách rời): app ngân hàng hiện "
                        "yêu cầu, khách chọn số khớp + PIN; bên thứ ba hỏi kết quả → cấp vé"),
    ("token", "API Lấy mã truy cập – đổi mã ủy quyền + code_verifier (PKCE) lấy access token"),
    ("lam_moi_token", "API Làm mới mã truy cập – refresh_token đổi lấy cặp vé mới (không vượt hạn của sự đồng ý)"),
    ("thu_hoi", "API Thu hồi mã truy cập"),
    ("ds_tai_khoan", "API Lấy danh sách tài khoản"),
    ("chi_tiet_tai_khoan", "API Lấy thông tin tài khoản"),
    ("lich_su_giao_dich", "API Lấy lịch sử giao dịch"),
]


class LoiApi(Exception):
    """Lỗi trả về bên thứ ba. ma: mã máy đọc được; http: mã HTTP tương ứng (api_http.py dùng)."""

    def __init__(self, ma, thong_diep="", http=400):
        super().__init__(f"{ma}: {thong_diep}")
        self.ma, self.thong_diep, self.http = ma, thong_diep, http


def tim_ngan_hang(cau):
    """'b', 'ngân hàng B', 'b', 'nh lua' → mã ngân hàng; không nhận ra → None. cau đã bỏ dấu, chữ thường."""
    t = " ".join((cau or "").replace("nh ", "ngan hang ").split())
    for ma, nh in NGAN_HANG_GL.items():
        if t in nh["goi_khac"] or t in (ma, f"ngan hang {ma}"):
            return ma
    for ma in NGAN_HANG_GL:  # "ngân hàng B nha", "sen đi em"
        if f" {ma} " in f" {t} ":
            return ma
    return None


def ten_nh(ma):
    return NGAN_HANG_GL[ma]["ten"]


def _bam(s):
    return hashlib.sha256(s.encode()).hexdigest()


def ma_thach_thuc(code_verifier):
    """PKCE (RFC 7636, phương thức S256): code_challenge = base64url(SHA-256(code_verifier)), bỏ dấu '='."""
    return base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")


def _chuoi_url_an_toan(x, dai_min, dai_max):
    return isinstance(x, str) and dai_min <= len(x) <= dai_max and all(c.isalnum() or c in "-._~" for c in x)


def _sdt(x):
    """Số điện thoại về dạng 0xxxxxxxxx (nhận cả '0900 000 001', '+84 900…')."""
    return lk.chuan_sdt(str(x))[0] or str(x)


def ten_chu_tk(ma_ho):
    return lk.HO_LIEN_KET[ma_ho]["chu_tk"]


def ten_tren_tk(ma_ho):
    """Tên in trên tài khoản kinh doanh: "HO KINH DOANH NGUYEN THI LAN" (Thông tư 25/2025/TT-NHNN: từ 1/3/2026 tài khoản của hộ đứng tên hộ)."""
    return ("HO KINH DOANH " if ct.TEN_HKD else "") + ten_chu_tk(ma_ho)


# ------------------------------------------------------------------ tách dữ liệu cũ ra các ngân hàng (không sinh thêm)
def _chon_ngan_hang(ho, giay, so_tien):
    """Chọn ngân hàng nhận cho từng khoản bán hàng: tất định (cùng khoản → cùng ngân hàng), theo tỷ lệ của hộ."""
    khoa = (giay.astype(np.uint64) * np.uint64(1_000_003) + (so_tien // 1000).astype(np.uint64) * np.uint64(7919)) & np.uint64(0xFFFFFFFF)
    u = ((khoa * np.uint64(2654435761)) & np.uint64(0xFFFFFFFF)).astype(np.float64) / 2.0 ** 32
    out = np.empty(len(u), dtype=object)
    for ma_ho, ty_le in TY_LE_BAN_HANG.items():
        chon = ho == ma_ho
        if not chon.any():
            continue
        moc = np.cumsum([ty_le[k] for k in ty_le])
        idx = np.searchsorted(moc / moc[-1], u[chon], side="right")
        out[chon] = np.array(list(ty_le), dtype=object)[np.minimum(idx, len(ty_le) - 1)]
    return out


def ngan_hang_nhan(gd: pd.DataFrame) -> np.ndarray:
    """Mỗi dòng của bảng giao dịch cũ vào ngân hàng nào (mã a/b/c). App ngân hàng dùng để lọc đúng tài khoản."""
    g = gd.reset_index(drop=True)
    giay = (g["thoi_gian"].astype("datetime64[s]").astype("int64")).to_numpy()
    nh = _chon_ngan_hang(g["ho"].to_numpy(dtype=object), giay, g["so_tien"].to_numpy(dtype=np.int64))
    nh[g["loai"].to_numpy(dtype=object) != "ban_hang"] = NH_CHINH  # giải ngân, hoàn tiền, tự chuyển: vào tài khoản kinh doanh chính
    return nh


def _u(*k):
    """Số giả ngẫu nhiên tất định trong [0, 1) từ khóa (cùng khóa → cùng số)."""
    return int(hashlib.sha256("|".join(map(str, k)).encode()).hexdigest()[:8], 16) / 2.0 ** 32


def tien_nguoi_nha(cac_ho, tu, den) -> pd.DataFrame:
    """Các khoản người nhà / cá nhân chuyển vào tài khoản kinh doanh trong [tu, den] (giả lập, tất định)."""
    dong = []
    ngay = pd.Timestamp(tu).normalize()
    while ngay <= pd.Timestamp(den):
        d = ngay.strftime("%Y-%m-%d")
        for h in cac_ho:
            if h not in NGUOI_NHA:
                continue
            dd = NGUOI_NHA_DAN_DUNG.get((h, d))
            if dd:
                gio, so_tien, i, nh = dd["gio"], dd["so_tien"], dd["nguoi"], dd["nh"]
            elif _u("nn", h, d) < 1 / 10 and d not in {k[1] for k in NGUOI_NHA_DAN_DUNG}:
                gio = (19 + int(_u("g", h, d) * 3), int(_u("p", h, d) * 60))
                so_tien = SO_TIEN_NGUOI_NHA[int(_u("t", h, d) * len(SO_TIEN_NGUOI_NHA))]
                i = int(_u("n", h, d) * len(NGUOI_NHA[h]))
                ds_nh = [n for n in TAI_KHOAN_NH[h] if n != TK_CA_NHAN[h]] or [NH_CHINH]
                nh = NH_CHINH if _u("b", h, d) < 0.7 or len(ds_nh) == 1 else ds_nh[-1]
            else:
                continue
            luc = ngay + pd.Timedelta(hours=gio[0], minutes=gio[1])
            if pd.Timestamp(tu) <= luc <= pd.Timestamp(den):
                ten, so_tk, nh_gui, nd = NGUOI_NHA[h][i]
                dong.append(dict(ho=h, nh=nh, stk=TAI_KHOAN_NH[h][nh], thoi_gian=luc, so_tien=so_tien, ten_doi_ung=ten,
                                 so_tk_doi_ung=so_tk, nh_doi_ung=nh_gui, noi_dung=nd or f"{ten} chuyen tien", tk_dinh_danh=""))
        ngay += pd.Timedelta(days=1)
    return pd.DataFrame(dong)


def tien_san_tmdt(tu_theo_ho: dict, den) -> pd.DataFrame:
    """Các khoản sàn TMĐT trả doanh thu (thứ Hai hằng tuần) cho hộ có bán online, từ ngày hộ có dữ liệu tới `den`."""
    dong = []
    for h, tu in tu_theo_ho.items():
        s = SAN_TMDT_HO.get(h)
        if not s:
            continue
        ngay = pd.Timestamp(tu).normalize()
        ngay += pd.Timedelta(days=(7 - ngay.weekday()) % 7)  # thứ Hai đầu tiên
        while ngay <= pd.Timestamp(den):
            luc = ngay + pd.Timedelta(hours=s["gio"][0], minutes=s["gio"][1])
            if pd.Timestamp(tu) <= luc <= pd.Timestamp(den):
                a, b = s["tu"]
                so_tien = int(a + _u("san", h, ngay.date()) * (b - a)) // 1000 * 1000 + 500 * int(_u("le", h, ngay.date()) * 2)
                dau, cuoi = ngay - pd.Timedelta(days=7), ngay - pd.Timedelta(days=1)
                dong.append(dict(ho=h, nh=s["nh"], stk=TAI_KHOAN_NH[h][s["nh"]], thoi_gian=luc, so_tien=so_tien,
                                 ten_doi_ung=s["ten"], so_tk_doi_ung=s["so_tk"], nh_doi_ung=s["nh_gui"],
                                 noi_dung=f"SHOPEE THANH TOAN DOANH THU KY {dau:%d%m}-{cuoi:%d%m}", tk_dinh_danh=""))
            ngay += pd.Timedelta(days=7)
    return pd.DataFrame(dong)


# Giao dịch thô thêm tay (kiểm thử, tập dượt): mỗi mục một dòng tiền vào đúng khuôn ngân hàng trả. Mặc định rỗng → dữ liệu demo
# không đổi. Ví dụ khoản chủ hộ rút ví MoMo về (sao kê ACB thật 23/12/2026): ten_doi_ung "CTCP DICH VU DI DONG TRUC TUYEN",
# noi_dung "CK, RUT TIEN TU VI MOMO".
GIAO_DICH_THEM: list = []


def them_giao_dich(ho, nh, thoi_gian, so_tien, ten_doi_ung, noi_dung, so_tk_doi_ung="", nh_doi_ung="", tk_dinh_danh=""):
    GIAO_DICH_THEM.append(dict(ho=ho, nh=nh, stk=TAI_KHOAN_NH[ho][nh], thoi_gian=pd.Timestamp(thoi_gian), so_tien=int(so_tien),
                               ten_doi_ung=ten_doi_ung, so_tk_doi_ung=so_tk_doi_ung, nh_doi_ung=nh_doi_ung, noi_dung=noi_dung,
                               tk_dinh_danh=tk_dinh_danh))


def tach_theo_ngan_hang(gd: pd.DataFrame, den=None) -> pd.DataFrame:
    """Bảng giao dịch cũ (mọi hộ, chỉ tiền vào) → bảng THÔ theo ngân hàng, có cả tiền ra của các lần chủ hộ tự chuyển
    giữa tài khoản của mình. Cột: ho, nh, stk, thoi_gian, so_tien (âm = tiền ra), ten_doi_ung, so_tk_doi_ung, nh_doi_ung,
    noi_dung, tk_dinh_danh (số phụ tiền đi qua, "" nếu không), ma_gd. Ngân hàng không biết "loại" khoản (bán hàng, tự chuyển,
    người nhà) – phía Xì Mi tự phân loại. den: thời điểm "bây giờ" (để thêm tiền người nhà tới đúng lúc đó)."""
    if gd is None or not len(gd):
        return pd.DataFrame(columns=["ho", "nh", "stk", "thoi_gian", "so_tien", "ten_doi_ung", "so_tk_doi_ung", "nh_doi_ung",
                                     "noi_dung", "tk_dinh_danh", "ma_gd"])
    g = gd.reset_index(drop=True)
    ho = g["ho"].to_numpy(dtype=object)
    so_tien = g["so_tien"].to_numpy(dtype=np.int64)
    loai = g["loai"].to_numpy(dtype=object)
    nh = ngan_hang_nhan(g)
    ten = g["nguoi_chuyen"].to_numpy(dtype=object).copy()
    nh_du = g["ngan_hang_gui"].to_numpy(dtype=object).copy()
    so_tk_du = np.full(len(g), "", dtype=object)
    noi_dung = np.where(loai == "ban_hang", pd.Series(ten).astype(str) + " chuyen tien", ten).astype(object)
    tu_chuyen = loai == "tu_chuyen"
    for i in np.flatnonzero(tu_chuyen):  # vài chục dòng mỗi năm: chạy vòng lặp được
        h = ho[i]
        nguon = TK_CA_NHAN[h]
        ten[i] = ten_chu_tk(h)  # ngân hàng trả TÊN ĐẦY ĐỦ đối ứng cho chủ tài khoản; Xì Mi tự che trước khi hiện/gửi AI
        nh_du[i] = ten_nh(nguon)
        so_tk_du[i] = TAI_KHOAN_NH[h][nguon]
        noi_dung[i] = "CHUYEN TIEN SANG TK KINH DOANH"
    stk = np.array([TAI_KHOAN_NH[h][n] for h, n in zip(ho, nh)], dtype=object)
    # tiền hàng vào qua số phụ "tiền hàng" (mã QR ở quầy) ở ngân hàng có dịch vụ; vài phần trăm khách tự gõ số tài khoản chính
    giay = g["thoi_gian"].astype("datetime64[s]").astype("int64").to_numpy()
    go_tay = ((giay * 2654435761 + so_tien // 1000 * 40503) % 10_000) < TY_LE_GO_TAY * 10_000
    dd = np.array([TK_DINH_DANH[h].get(n, "") for h, n in zip(ho, nh)], dtype=object)
    dd[(loai != "ban_hang") | go_tay] = ""
    # khách quét mã QR quầy (không gõ tay) → app điền sẵn ghi chú "TIEN HANG"; vài phần trăm sửa / xóa ghi chú
    sua = ((giay * 40503 + so_tien // 1000 * 2654435761) % 10_000) < TY_LE_SUA_GHI_CHU * 10_000
    quet = (loai == "ban_hang") & ~go_tay & ~sua
    noi_dung[quet] = GHI_CHU_QR
    vao = pd.DataFrame(dict(ho=ho, nh=nh, stk=stk, thoi_gian=g["thoi_gian"].to_numpy(), so_tien=so_tien, ten_doi_ung=ten,
                            so_tk_doi_ung=so_tk_du, nh_doi_ung=nh_du, noi_dung=noi_dung, tk_dinh_danh=dd))
    tu_theo_ho = g.groupby("ho")["thoi_gian"].min().to_dict()  # mỗi hộ từ ngày tài khoản của hộ đó có dữ liệu (cô Hoa mở sau)
    den_ = den if den is not None else g["thoi_gian"].max()
    nn = [x for x in (tien_nguoi_nha([h], tu, den_) for h, tu in sorted(tu_theo_ho.items())) if len(x)]
    if nn:
        vao = pd.concat([vao] + [x[vao.columns] for x in nn], ignore_index=True)
    san = tien_san_tmdt(tu_theo_ho, den_)
    if len(san):
        vao = pd.concat([vao, san[vao.columns]], ignore_index=True)
    them = [x for x in GIAO_DICH_THEM if x["ho"] in tu_theo_ho and x["thoi_gian"] <= pd.Timestamp(den_)]
    if them:
        vao = pd.concat([vao, pd.DataFrame(them)[vao.columns]], ignore_index=True)
    # tiền ra ở tài khoản cá nhân, 20 giây trước khi tiền vào tài khoản kinh doanh
    tc = g[tu_chuyen]
    ra = pd.DataFrame(dict(
        ho=tc["ho"].to_numpy(dtype=object),
        nh=[TK_CA_NHAN[h] for h in tc["ho"]],
        stk=[TAI_KHOAN_NH[h][TK_CA_NHAN[h]] for h in tc["ho"]],
        thoi_gian=(tc["thoi_gian"] - pd.Timedelta(seconds=20)).to_numpy(),
        so_tien=-tc["so_tien"].to_numpy(dtype=np.int64),
        ten_doi_ung=[ten_chu_tk(h) for h in tc["ho"]],
        so_tk_doi_ung=[TAI_KHOAN_NH[h][NH_CHINH] for h in tc["ho"]],
        nh_doi_ung=[ten_nh(NH_CHINH)] * len(tc),
        noi_dung=["CHUYEN TIEN SANG TK KINH DOANH"] * len(tc), tk_dinh_danh=[""] * len(tc)))
    tho = pd.concat([vao, ra], ignore_index=True) if len(ra) else vao
    s = (tho["thoi_gian"].astype("datetime64[s]").astype("int64")).astype(str)
    tho["ma_gd"] = tho["nh"].str.upper().str[:2] + s + tho["so_tien"].abs().astype(str).str[-4:] + np.where(tho["so_tien"] < 0, "D", "C")
    return tho.sort_values(["ho", "nh", "thoi_gian"], kind="stable").reset_index(drop=True)


def dinh_dang_ngan_hang(nh, bang: pd.DataFrame) -> pd.DataFrame:
    """Mỗi ngân hàng trả lịch sử giao dịch theo kiểu riêng (cột, cách ghi giờ, dấu tiền khác nhau)."""
    t = bang["thoi_gian"]
    if nh == "a":  # giờ ISO, số tiền có dấu (âm = tiền ra)
        return pd.DataFrame(dict(ma_gd=bang["ma_gd"], thoi_gian=t.dt.strftime("%Y-%m-%dT%H:%M:%S"),
                                 so_tien=bang["so_tien"].astype("int64"), noi_dung=bang["noi_dung"], ten_doi_ung=bang["ten_doi_ung"],
                                 so_tk_doi_ung=bang["so_tk_doi_ung"], ngan_hang_doi_ung=bang["nh_doi_ung"],
                                 tk_dinh_danh=bang["tk_dinh_danh"]))
    if nh == "b":  # ngày giờ kiểu Việt Nam, số tiền luôn dương + cột Có/Nợ (C/D), đối ứng tách 3 cột
        return pd.DataFrame(dict(id=bang["ma_gd"], ngay_gio=t.dt.strftime("%d/%m/%Y %H:%M:%S"),
                                 loai=np.where(bang["so_tien"] < 0, "D", "C"), so_tien=bang["so_tien"].abs().astype("int64"),
                                 dien_giai=bang["noi_dung"], doi_ung_ten=bang["ten_doi_ung"], doi_ung_so_tk=bang["so_tk_doi_ung"],
                                 doi_ung_ngan_hang=bang["nh_doi_ung"], so_tk_ao=bang["tk_dinh_danh"].where(bang["tk_dinh_danh"] != "", None)))
    if nh == "c":  # giờ dạng epoch mili-giây (UTC), số tiền dạng chữ có 2 số lẻ, chiều IN/OUT, tên cột tiếng Anh
        ms = ((t.dt.tz_localize(TZ) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(milliseconds=1)).astype("int64")
        return pd.DataFrame(dict(txn=bang["ma_gd"], ts=ms, amount=bang["so_tien"].abs().map(lambda x: f"{x:.2f}"),
                                 direction=np.where(bang["so_tien"] < 0, "OUT", "IN"), memo=bang["noi_dung"],
                                 counterparty_name=bang["ten_doi_ung"], counterparty_account=bang["so_tk_doi_ung"],
                                 counterparty_bank=bang["nh_doi_ung"]))
    raise ValueError(nh)


# ------------------------------------------------------------------ API của ngân hàng
class OpenApiGiaLap:
    """Ô cửa Open API của 3 ngân hàng giả lập.

    kho: MayChu (may_chu_gia_lap.py) – nơi lưu yêu cầu đồng ý, token (chỉ lưu bản băm), nhật ký truy cập.
    nguon: hàm(den: datetime) → bảng giao dịch cũ (mọi hộ) tới thời điểm `den` (bot truyền sinh_giao_dich với mốc demo).
    dong_ho_epoch: đồng hồ thật (giây) cho hạn duyệt, hạn token – kiểm thử truyền đồng hồ giả.
    """

    def __init__(self, kho, nguon, dong_ho_epoch=None):
        self.kho = kho
        self.nguon = nguon
        self.dong_ho_epoch = dong_ho_epoch or time.time
        self._dem = {}  # đệm bảng thô theo (den, nguon) – 3 ngân hàng hỏi cùng lúc chỉ tách dữ liệu một lần
        self._khoa_dem = threading.Lock()

    # ---------- tiện ích
    @staticmethod
    def _kiem_nh(nh):
        if nh not in NGAN_HANG_GL:
            raise LoiApi("ngan_hang_khong_ton_tai", f"không có ngân hàng {nh}", 404)

    @staticmethod
    def _kiem_ben_thu_ba(ben_thu_ba):
        if ben_thu_ba not in BEN_THU_BA_DA_KY:
            raise LoiApi("chua_ky_hop_dong", "bên thứ ba chưa ký hợp đồng Open API với ngân hàng", 403)

    def _bang_tho(self, den):
        khoa = den.replace(microsecond=0)
        with self._khoa_dem:
            if khoa in self._dem:
                return self._dem[khoa]
        tho = tach_theo_ngan_hang(self.nguon(khoa), den=khoa)
        with self._khoa_dem:
            self._dem = {khoa: tho}  # chỉ giữ lần gần nhất
        return tho

    @staticmethod
    def _oa(d):
        o = d.setdefault("open_api", {})
        for k in ("dong_y", "token", "nhat_ky", "yeu_cau"):
            o.setdefault(k, {})
        return o

    def _ghi_truy_cap(self, d, nh, dy, viec, so_dong, e):
        """Ngân hàng ghi nhật ký mỗi lần bên thứ ba đọc dữ liệu. Cùng phút, cùng việc → gộp thành một dòng (đếm số lần)."""
        ds = self._oa(d)["nhat_ky"].setdefault(nh, [])
        phut = int(e // 60)
        if ds and ds[-1]["phut"] == phut and ds[-1]["viec"] == viec and ds[-1]["ma_dong_y"] == dy["ma_dong_y"]:
            ds[-1]["so_lan"] += 1
            ds[-1]["so_dong"] += so_dong
        else:
            ds.append(dict(luc=e, phut=phut, viec=viec, ma_dong_y=dy["ma_dong_y"], ben_thu_ba=dy["ben_thu_ba"], sdt=dy["sdt"],
                           so_lan=1, so_dong=so_dong))
        del ds[:-GIU_NHAT_KY]

    def _cap_nhat_het_han(self, dy, e):
        if dy["trang_thai"] == "da_duyet" and not dy.get("da_cap_token") and e > dy.get("han_ma", 0):
            dy["trang_thai"] = "khong_hoan_tat"  # khách đồng ý nhưng bên thứ ba không đổi mã lấy token kịp (HAN_MA_UY_QUYEN_GIAY)
        if dy["trang_thai"] == "da_duyet" and e > dy["het_han"]:
            dy["trang_thai"] = "het_han"

    @staticmethod
    def _ban_ghi(o, token):
        """Bản ghi của một vé (ngân hàng chỉ lưu bản băm): dict(dy, loai 'truy_cap' | 'lam_moi', het_han) hoặc None. Bản ghi cũ
        (chuỗi mã sự đồng ý, trước khi tách hai loại vé) = access_token không có hạn riêng."""
        x = o["token"].get(_bam(token or ""))
        if isinstance(x, str):
            return dict(dy=x, loai="truy_cap", het_han=None)
        return x

    def _cap_cap_ve(self, o, dy, e):
        """Cấp cặp vé mới cho sự đồng ý `dy`: access_token 1 giờ + refresh_token tới hết sự đồng ý. Trả dict để trả bên thứ ba."""
        ve, lam_moi = "xm_" + secrets.token_urlsafe(24), "xmr_" + secrets.token_urlsafe(32)
        het_han_ve = min(e + HAN_VE_TRUY_CAP_GIAY, dy["het_han"])
        o["token"][_bam(ve)] = dict(dy=dy["ma_dong_y"], loai="truy_cap", het_han=het_han_ve)
        o["token"][_bam(lam_moi)] = dict(dy=dy["ma_dong_y"], loai="lam_moi", het_han=dy["het_han"])
        return dict(access_token=ve, refresh_token=lam_moi, loai="Bearer", het_han_ve=het_han_ve, het_han=dy["het_han"],
                    pham_vi=list(dy["pham_vi"]), ma_dong_y=dy["ma_dong_y"])

    def _trang_thai_dong_y(self, dy, e):
        """Ném lỗi nếu sự đồng ý không còn hiệu lực (lý do của sự đồng ý được báo TRƯỚC lý do vé hết giờ)."""
        self._cap_nhat_het_han(dy, e)
        if dy["trang_thai"] == "da_thu_hoi":
            raise LoiApi("da_thu_hoi", "khách đã thu hồi sự đồng ý", 401)
        if dy["trang_thai"] == "het_han":
            raise LoiApi("het_han", "sự đồng ý đã hết hạn (tối đa 180 ngày)", 401)
        if dy["trang_thai"] != "da_duyet":
            raise LoiApi("token_khong_hop_le", "sự đồng ý không còn hiệu lực", 401)

    def _kiem_token(self, d, nh, token, pham_vi, e):
        """Kiểm ACCESS token trước khi trả dữ liệu: đúng ngân hàng, sự đồng ý còn hiệu lực, vé chưa quá 1 giờ, đúng phạm vi."""
        o = self._oa(d)
        bg = self._ban_ghi(o, token)
        dy = o["dong_y"].get(bg["dy"]) if bg else None
        if dy is None or dy["nh"] != nh or bg["loai"] != "truy_cap":
            raise LoiApi("token_khong_hop_le", "token không hợp lệ với ngân hàng này", 401)
        self._trang_thai_dong_y(dy, e)
        if bg["het_han"] and e > bg["het_han"]:
            raise LoiApi("token_het_gio", "access token đã quá 1 giờ – dùng refresh_token xin vé mới", 401)
        if pham_vi not in dy["pham_vi"]:
            raise LoiApi("ngoai_pham_vi", f"khách không cho phép phạm vi {pham_vi}", 403)
        return dy

    # ---------- nhóm (b): sự đồng ý – luồng chuyển hướng (Phụ lục 01, mục 3)
    def kiem_yeu_cau_uy_quyen(self, nh, tham_so):
        """API 3.1 – ngân hàng kiểm đường dẫn ủy quyền bên thứ ba đưa khách tới (TRƯỚC khi hiện trang đăng nhập / đồng ý).
        tham_so: dict các tham số trên đường dẫn. Trả dict(ben_thu_ba, client_id, redirect_uri, pham_vi, so_ngay, state,
        code_challenge) để trang ngân hàng hiện cho khách. Sai bên thứ ba / sai địa chỉ chuyển về → LoiApi và KHÔNG chuyển khách
        đi đâu cả (không được chuyển về một địa chỉ chưa đăng ký)."""
        self._kiem_nh(nh)
        g = {k: (v[0] if isinstance(v, (list, tuple)) else v) for k, v in dict(tham_so or {}).items()}
        kh = KHACH_HANG_OAUTH.get(g.get("client_id") or "")
        if not kh:
            raise LoiApi("chua_ky_hop_dong", "ứng dụng này chưa ký hợp đồng Open API với ngân hàng", 403)
        if g.get("redirect_uri") != kh["redirect_uri"]:
            raise LoiApi("sai_dia_chi_chuyen_ve", "địa chỉ chuyển về không trùng địa chỉ đã đăng ký trong hợp đồng", 400)
        if g.get("response_type") != "code":
            raise LoiApi("yeu_cau_khong_hop_le", "chỉ hỗ trợ response_type=code", 400)
        pv = PHAM_VI_SCOPE.get(g.get("scope") or "")
        if not pv:
            raise LoiApi("pham_vi_khong_hop_le", f"scope chỉ nhận: {', '.join(PHAM_VI_SCOPE)} (xem tài khoản, giao dịch)", 400)
        if not _chuoi_url_an_toan(g.get("state"), 16, 128):
            raise LoiApi("yeu_cau_khong_hop_le", "thiếu state (chuỗi ngẫu nhiên chống giả mạo yêu cầu)", 400)
        if g.get("code_challenge_method") != "S256" or not _chuoi_url_an_toan(g.get("code_challenge"), 43, 128):
            raise LoiApi("yeu_cau_khong_hop_le", "thiếu code_challenge (PKCE, S256)", 400)
        # mỗi đường dẫn của bên thứ ba mang một code_challenge riêng: khách đã Đồng ý / Từ chối ở một nơi (app hoặc trang web) thì
        # nơi kia không cho làm lần hai (không sinh sự đồng ý thừa)
        if any(x.get("code_challenge") == g["code_challenge"] and x["nh"] == nh
               for x in ((self.kho.doc().get("open_api") or {}).get("dong_y") or {}).values()):
            raise LoiApi("da_xu_ly", "yêu cầu này đã được xử lý (khách đã đồng ý hoặc từ chối)", 409)
        return dict(ben_thu_ba=kh["ten"], client_id=g["client_id"], redirect_uri=kh["redirect_uri"], pham_vi=list(pv),
                    so_ngay=SO_NGAY_TOI_DA, state=g["state"], code_challenge=g["code_challenge"])

    def uy_quyen(self, nh, tham_so, sdt, dong_y=True):
        """Bước khách làm TRÊN TRANG NGÂN HÀNG sau khi đăng nhập bằng `sdt`: bấm Đồng ý / Từ chối. Ngân hàng ghi sự đồng ý cho
        đúng khách đang đăng nhập rồi trả địa chỉ chuyển khách về bên thứ ba: redirect_uri?code=…&state=… (đồng ý) hoặc
        redirect_uri?error=access_denied&state=… (từ chối). Trả dict(chuyen_ve, ma_dong_y, trang_thai, het_han)."""
        yc = self.kiem_yeu_cau_uy_quyen(nh, tham_so)
        sdt = _sdt(sdt)
        ma_ho = lk.tim_ho(sdt)
        if not ma_ho or nh not in TAI_KHOAN_NH.get(ma_ho, {}):
            raise LoiApi("khong_co_tai_khoan", "khách đang đăng nhập không có tài khoản ở ngân hàng này", 404)
        e = self.dong_ho_epoch()
        ma = "DY" + secrets.token_hex(6).upper()
        dy = dict(ma_dong_y=ma, nh=nh, sdt=sdt, ben_thu_ba=yc["ben_thu_ba"], client_id=yc["client_id"],
                  redirect_uri=yc["redirect_uri"], pham_vi=yc["pham_vi"], so_ngay=yc["so_ngay"], luc_tao=e, luc_duyet=e,
                  het_han=None, da_cap_token=False, luc_thu_hoi=None, thu_hoi_boi=None, cach="chuyen_huong",
                  code_challenge=yc["code_challenge"])
        if dong_y:
            code = secrets.token_urlsafe(24)
            dy.update(trang_thai="da_duyet", het_han=e + yc["so_ngay"] * 86400, ma_uy_quyen=_bam(code),
                      han_ma=e + HAN_MA_UY_QUYEN_GIAY)
            tra = dict(code=code, state=yc["state"])
            mo_ta = (f"Đồng ý cho {yc['ben_thu_ba']} xem {', '.join(PHAM_VI_HO_TRO[p] for p in yc['pham_vi'])} tại "
                     f"{ten_nh(nh)} trong {yc['so_ngay']} ngày")
        else:
            dy.update(trang_thai="tu_choi")
            tra = dict(error="access_denied", state=yc["state"])
            mo_ta = f"Từ chối yêu cầu xem dữ liệu của {yc['ben_thu_ba']} tại {ten_nh(nh)}"
        with self.kho._sua() as d:
            self._oa(d)["dong_y"][ma] = dy
            self.kho._su_kien(d, ma_ho, "dong_y_ben_thu_ba" if dong_y else "tu_choi_ben_thu_ba", mo_ta, bay_gio=e)
        return dict(chuyen_ve=yc["redirect_uri"] + "?" + urlencode(tra), ma_dong_y=ma, trang_thai=dy["trang_thai"],
                    het_han=dy["het_han"])

    def huy_uy_quyen(self, nh, tham_so):
        """Khách bấm Hủy ở trang ngân hàng khi CHƯA đăng nhập: ngân hàng không ghi gì, chỉ chuyển về báo bên thứ ba khách đã hủy."""
        yc = self.kiem_yeu_cau_uy_quyen(nh, tham_so)
        return dict(chuyen_ve=yc["redirect_uri"] + "?" + urlencode(dict(error="access_denied", state=yc["state"])))

    # ---------- nhóm (b): sự đồng ý – kiểu OTP (Ngân hàng C) và kiểu duyệt trên app (Ngân hàng B)
    def _khach_hang(self, client_id):
        kh = KHACH_HANG_OAUTH.get(client_id or "")
        if not kh:
            raise LoiApi("chua_ky_hop_dong", "ứng dụng này chưa ký hợp đồng Open API với ngân hàng", 403)
        return kh

    def _dong_y_truc_tiep(self, d, nh, sdt, client_id, cach, e, cap_ve=True):
        """Ghi sự đồng ý khách vừa cho (đã kiểm OTP / khách đã duyệt trên app). cap_ve=True: cấp luôn cặp vé (trả dict vé);
        False: vé cấp khi bên thứ ba hỏi kết quả, trong HAN_YEU_CAU_GIAY (trả mã sự đồng ý). Không có mã ủy quyền, không chuyển
        hướng: vé đi thẳng từ máy chủ ngân hàng tới máy chủ bên thứ ba."""
        kh = KHACH_HANG_OAUTH[client_id]
        ma = "DY" + secrets.token_hex(6).upper()
        pv = list(PHAM_VI_SCOPE["AIS"])
        dy = dict(ma_dong_y=ma, nh=nh, sdt=sdt, ben_thu_ba=kh["ten"], client_id=client_id, redirect_uri=None, pham_vi=pv,
                  so_ngay=SO_NGAY_TOI_DA, luc_tao=e, luc_duyet=e, het_han=e + SO_NGAY_TOI_DA * 86400, da_cap_token=cap_ve,
                  han_ma=e + HAN_YEU_CAU_GIAY, luc_thu_hoi=None, thu_hoi_boi=None, trang_thai="da_duyet", cach=cach)
        o = self._oa(d)
        o["dong_y"][ma] = dy
        self.kho._su_kien(d, lk.tim_ho(sdt), "dong_y_ben_thu_ba",
                          f"Đồng ý ({TEN_KIEU_DONG_Y[cach]}) cho {kh['ten']} xem {', '.join(PHAM_VI_HO_TRO[p] for p in pv)} tại "
                          f"{ten_nh(nh)} trong {SO_NGAY_TOI_DA} ngày", bay_gio=e)
        return self._cap_cap_ve(o, dy, e) if cap_ve else ma

    @staticmethod
    def _don_yeu_cau(o, e):
        for k in [k for k, v in o["yeu_cau"].items() if e - v["luc"] > 86400]:
            del o["yeu_cau"][k]

    @staticmethod
    def _thay_yeu_cau_cu(o, loai, nh, khoa, gia_tri, client_id):
        """Yêu cầu mới thay yêu cầu cũ đang chờ (cùng ngân hàng, cùng khách, cùng bên thứ ba): mã / thông báo cũ hết hiệu lực."""
        for v in o["yeu_cau"].values():
            if v["loai"] == loai and v["nh"] == nh and v.get(khoa) == gia_tri and v["client_id"] == client_id \
                    and v["trang_thai"] == "cho":
                v["trang_thai"] = "thay_the"

    def yeu_cau_otp(self, nh, client_id, so_tk):
        """Kiểu OTP – bước 1: bên thứ ba gửi số tài khoản khách nhắn cho nó. Ngân hàng tìm chủ tài khoản, nhắn MÃ OTP 6 số tới
        SỐ ĐIỆN THOẠI CHỦ TÀI KHOẢN ĐĂNG KÝ Ở NGÂN HÀNG (không phải số bên thứ ba đưa) – người cầm điện thoại đó mới có mã. Mã sống
        5 phút, sai 5 lần là hủy. Trả dict(ma_yeu_cau, sdt_che, han); KHÔNG trả mã."""
        self._kiem_nh(nh)
        kh = self._khach_hang(client_id)
        so_tk = "".join(c for c in str(so_tk or "") if c.isdigit())
        ma_ho = next((h for h, ds in TAI_KHOAN_NH.items() if ds.get(nh) == so_tk), None)
        if not ma_ho:
            raise LoiApi("khong_tim_thay_tk", f"không có tài khoản số này ở {ten_nh(nh)}", 404)
        sdt = lk.HO_LIEN_KET[ma_ho]["sdt"]
        e = self.dong_ho_epoch()
        otp = f"{secrets.randbelow(10 ** 6):06d}"
        ma = "OT" + secrets.token_hex(8).upper()
        ten_btb = lk._khong_dau(kh["ten"]).upper()
        tin = (f"{TEN_SMS[nh]}: Ma OTP {otp} de DONG Y cho {ten_btb} XEM so du va lich su giao dich TK ***{so_tk[-4:]} trong "
               f"{SO_NGAY_TOI_DA} ngay. Ma het han sau 5 phut. {ten_btb} KHONG chuyen tien duoc. TUYET DOI KHONG cung cap ma cho "
               "bat ky ai neu ban khong yeu cau.")
        with self.kho._sua() as d:
            o = self._oa(d)
            self._don_yeu_cau(o, e)
            self._thay_yeu_cau_cu(o, "otp", nh, "so_tk", so_tk, client_id)
            o["yeu_cau"][ma] = dict(loai="otp", nh=nh, so_tk=so_tk, sdt=sdt, client_id=client_id, ben_thu_ba=kh["ten"],
                                    otp=_bam(ma + otp), luc=e, han=e + HAN_YEU_CAU_GIAY, sai=0, trang_thai="cho")
            self.kho.them_tin_nhan(d, sdt, TEN_SMS[nh], tin, e, ma_otp=otp)
            self.kho._su_kien(d, ma_ho, "otp_ben_thu_ba", f"Nhắn mã OTP để đồng ý cho {kh['ten']} xem tài khoản {ten_nh(nh)}",
                              bay_gio=e)
        return dict(ma_yeu_cau=ma, sdt_che=lk.che_sdt(sdt), han=e + HAN_YEU_CAU_GIAY)

    def xac_nhan_otp(self, nh, ma_yeu_cau, otp, client_id):
        """Kiểu OTP – bước 2: bên thứ ba gửi mã khách nhắn lại. Đúng → ghi sự đồng ý, trả cặp vé. Sai → LoiApi('otp_sai') kèm
        con_lai (số lần còn được thử); hết lượt → 'otp_khoa'; quá 5 phút → 'otp_het_han'; đã có mã mới hơn → 'ma_da_thay'."""
        self._kiem_nh(nh)
        self._khach_hang(client_id)
        otp = "".join(c for c in str(otp or "") if c.isdigit())
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:  # lỗi "sai mã" cần ghi số lần sai → không ném trong khối (ném trong khối bỏ mọi thứ vừa sửa)
            o = self._oa(d)
            yc = o["yeu_cau"].get(ma_yeu_cau or "")
            if not yc or yc["loai"] != "otp" or yc["nh"] != nh or yc["client_id"] != client_id:
                raise LoiApi("yeu_cau_khong_hop_le", "không có yêu cầu OTP này", 404)
            if yc["trang_thai"] != "cho":
                kq = LoiApi({"thay_the": "ma_da_thay", "khoa": "otp_khoa", "xong": "otp_da_dung"}.get(yc["trang_thai"], "otp_het_han"),
                            "yêu cầu OTP không còn hiệu lực", 400)
            elif e > yc["han"]:
                yc["trang_thai"] = "het_han"
                kq = LoiApi("otp_het_han", "mã OTP đã quá 5 phút", 400)
            elif _bam(ma_yeu_cau + otp) != yc["otp"]:
                yc["sai"] += 1
                con = max(0, SO_LAN_SAI_OTP - yc["sai"])
                if not con:
                    yc["trang_thai"] = "khoa"
                    self.kho._su_kien(d, lk.tim_ho(yc["sdt"]), "khoa_otp", f"Nhập sai mã OTP {SO_LAN_SAI_OTP} lần → hủy yêu cầu "
                                      f"xem tài khoản {ten_nh(nh)} của {yc['ben_thu_ba']}", bay_gio=e)
                kq = LoiApi("otp_khoa" if not con else "otp_sai", f"mã OTP chưa đúng, còn {con} lần thử", 400)
                kq.con_lai = con
            else:
                yc["trang_thai"] = "xong"
                kq = self._dong_y_truc_tiep(d, nh, yc["sdt"], client_id, "otp", e)
        if isinstance(kq, LoiApi):
            raise kq
        return kq

    def yeu_cau_tren_app(self, nh, client_id, sdt):
        """Kiểu duyệt trên app – bước 1 (luồng tách rời): bên thứ ba gửi số điện thoại khách nhắn cho nó. Ngân hàng đẩy thông báo
        tới app ngân hàng trên điện thoại khách; app hiện yêu cầu kèm 3 số để chọn. Bên thứ ba nhận SỐ KHỚP (2 chữ số) để hiện
        cho khách: khách chọn đúng số đó trong app (và nhập PIN) mới duyệt được. Trả dict(ma_yeu_cau, so_khop, han, sdt_che)."""
        self._kiem_nh(nh)
        kh = self._khach_hang(client_id)
        sdt = _sdt(sdt)
        ma_ho = lk.tim_ho(sdt)
        if not ma_ho or nh not in TAI_KHOAN_NH.get(ma_ho, {}):
            raise LoiApi("khong_co_tai_khoan", f"số điện thoại này chưa đăng ký app {ten_nh(nh)}", 404)
        e = self.dong_ho_epoch()
        ngau = secrets.SystemRandom()
        lua_chon = ngau.sample(range(10, 100), 3)
        so_khop = lua_chon[0]
        ngau.shuffle(lua_chon)
        ma = "AP" + secrets.token_hex(8).upper()
        stk = TAI_KHOAN_NH[ma_ho][nh]
        with self.kho._sua() as d:
            o = self._oa(d)
            self._don_yeu_cau(o, e)
            self._thay_yeu_cau_cu(o, "tren_app", nh, "sdt", sdt, client_id)
            o["yeu_cau"][ma] = dict(loai="tren_app", nh=nh, sdt=sdt, client_id=client_id, ben_thu_ba=kh["ten"], so_khop=so_khop,
                                    lua_chon=lua_chon, stk=stk, luc=e, han=e + HAN_YEU_CAU_GIAY, trang_thai="cho", ma_dong_y=None,
                                    da_lay_ve=False)
            self.kho.them_thong_bao(d, sdt, nh, "Yêu cầu xem tài khoản",
                                    f"{kh['ten']} xin xem số dư và lịch sử giao dịch tài khoản ••{stk[-4:]}. Chạm để xem và duyệt.",
                                    e, mo=dict(app=nh, man="duyet", yc=ma))
            self.kho._su_kien(d, ma_ho, "yeu_cau_ben_thu_ba", f"{kh['ten']} gửi yêu cầu xem tài khoản tới app {ten_nh(nh)}",
                              bay_gio=e)
        return dict(ma_yeu_cau=ma, so_khop=so_khop, han=e + HAN_YEU_CAU_GIAY, sdt_che=lk.che_sdt(sdt))

    def ds_yeu_cau_cho_duyet(self, nh, sdt):
        """App ngân hàng (khách đang đăng nhập số `sdt`): các yêu cầu đang chờ khách duyệt. KHÔNG trả số khớp – app chỉ có 3 số để
        chọn, số đúng nằm ở chỗ bên thứ ba (Zalo)."""
        self._kiem_nh(nh)
        sdt = _sdt(sdt)
        e = self.dong_ho_epoch()
        out = []
        for ma, v in ((self.kho.doc().get("open_api") or {}).get("yeu_cau") or {}).items():
            if v["loai"] == "tren_app" and v["nh"] == nh and v["sdt"] == sdt and v["trang_thai"] == "cho" and e <= v["han"]:
                out.append(dict(ma_yeu_cau=ma, ben_thu_ba=v["ben_thu_ba"], lua_chon=list(v["lua_chon"]), stk=v["stk"],
                                han=v["han"], luc=v["luc"], pham_vi=list(PHAM_VI_SCOPE["AIS"]), so_ngay=SO_NGAY_TOI_DA))
        return sorted(out, key=lambda x: -x["luc"])

    def duyet_tren_app(self, nh, ma_yeu_cau, sdt, dong_y, so_chon=None):
        """Khách bấm trong app (đã đăng nhập số `sdt`, đã nhập PIN): Đồng ý kèm số đã chọn, hoặc Từ chối. Chọn sai số khớp → hủy
        yêu cầu (có thể là yêu cầu của kẻ gian đang dụ khách bấm) và LoiApi('sai_so_khop'). Trả dict(trang_thai)."""
        self._kiem_nh(nh)
        sdt = _sdt(sdt)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            o = self._oa(d)
            yc = o["yeu_cau"].get(ma_yeu_cau or "")
            if not yc or yc["loai"] != "tren_app" or yc["nh"] != nh or yc["sdt"] != sdt:
                raise LoiApi("yeu_cau_khong_hop_le", "không có yêu cầu này cho tài khoản đang đăng nhập", 404)
            ma_ho = lk.tim_ho(sdt)
            if yc["trang_thai"] != "cho" or e > yc["han"]:
                if yc["trang_thai"] == "cho":
                    yc["trang_thai"] = "het_han"
                kq = LoiApi("yeu_cau_het_han", "yêu cầu đã hết hạn hoặc đã xử lý", 400)
            elif not dong_y:
                yc["trang_thai"] = "tu_choi"
                self.kho._su_kien(d, ma_ho, "tu_choi_ben_thu_ba", f"Từ chối yêu cầu xem dữ liệu của {yc['ben_thu_ba']} tại "
                                  f"{ten_nh(nh)}", bay_gio=e)
                kq = dict(trang_thai="tu_choi")
            elif so_chon != yc["so_khop"]:
                yc["trang_thai"] = "huy_sai_so"
                self.kho._su_kien(d, ma_ho, "khoa_otp", f"Chọn sai số khớp → hủy yêu cầu của {yc['ben_thu_ba']} tại {ten_nh(nh)}",
                                  bay_gio=e)
                kq = LoiApi("sai_so_khop", "số đã chọn không khớp số đang hiện ở ứng dụng xin quyền – yêu cầu đã bị hủy", 400)
            else:
                yc.update(trang_thai="da_duyet", ma_dong_y=self._dong_y_truc_tiep(d, nh, sdt, yc["client_id"], "tren_app", e,
                                                                                    cap_ve=False))
                kq = dict(trang_thai="da_duyet", ma_dong_y=yc["ma_dong_y"])
        if isinstance(kq, LoiApi):
            raise kq
        return kq

    def kiem_tra_yeu_cau_tren_app(self, nh, ma_yeu_cau, client_id):
        """Kiểu duyệt trên app – bước 2: bên thứ ba hỏi kết quả (vài giây một lần). Trả dict(trang_thai): 'cho' | 'tu_choi' |
        'het_han' | 'huy_sai_so' | 'thay_the' | 'khong_hoan_tat'; khách đã duyệt → trạng thái 'da_duyet' kèm cặp vé (chỉ trả
        MỘT lần; hỏi lại → LoiApi 'da_lay_ve')."""
        self._kiem_nh(nh)
        self._khach_hang(client_id)
        e = self.dong_ho_epoch()
        yc0 = (((self.kho.doc().get("open_api") or {}).get("yeu_cau") or {}).get(ma_yeu_cau or ""))
        if not yc0 or yc0["loai"] != "tren_app" or yc0["nh"] != nh or yc0["client_id"] != client_id:
            raise LoiApi("yeu_cau_khong_hop_le", "không có yêu cầu này", 404)
        if yc0["trang_thai"] == "cho" and e <= yc0["han"]:
            return dict(trang_thai="cho")  # chưa có gì mới: chỉ đọc, không ghi tệp
        with self.kho._sua() as d:
            o = self._oa(d)
            yc = o["yeu_cau"][ma_yeu_cau]
            if yc["trang_thai"] == "cho":
                yc["trang_thai"] = "het_han"
            if yc["trang_thai"] != "da_duyet":
                return dict(trang_thai=yc["trang_thai"])
            if yc.get("da_lay_ve"):
                kq = LoiApi("da_lay_ve", "vé của yêu cầu này đã cấp rồi", 400)
            else:
                dy = o["dong_y"][yc["ma_dong_y"]]
                self._cap_nhat_het_han(dy, e)
                if dy["trang_thai"] != "da_duyet":
                    return dict(trang_thai="khong_hoan_tat")
                dy["da_cap_token"], yc["da_lay_ve"] = True, True
                kq = dict(trang_thai="da_duyet", **self._cap_cap_ve(o, dy, e))
        if isinstance(kq, LoiApi):
            raise kq
        return kq

    def cap_token(self, nh, ma_uy_quyen, code_verifier, ben_thu_ba, redirect_uri):
        """API 3.2 – bên thứ ba đổi MÃ ỦY QUYỀN (nhận ở địa chỉ chuyển về) + code_verifier lấy cặp vé (access_token 1 giờ +
        refresh_token tới hết sự đồng ý). Mã dùng đúng một lần,
        sống 10 phút; băm của code_verifier phải trùng code_challenge lúc mở trang ủy quyền (PKCE). Mã bị dùng lần hai → từ chối
        và thu hồi luôn token đã cấp từ mã đó (RFC 6749 mục 4.1.2: dấu hiệu mã bị đánh cắp)."""
        self._kiem_nh(nh)
        self._kiem_ben_thu_ba(ben_thu_ba)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:  # lỗi ném ra trong khối này bỏ mọi thứ vừa sửa → riêng lỗi "dùng lại mã" ném sau khi ghi
            o = self._oa(d)
            bam = _bam(ma_uy_quyen or "")
            dy = next((x for x in o["dong_y"].values() if x.get("ma_uy_quyen") == bam), None)
            if not dy or dy["nh"] != nh or dy["ben_thu_ba"] != ben_thu_ba:
                raise LoiApi("ma_khong_hop_le", "mã ủy quyền không hợp lệ", 400)
            if redirect_uri != dy["redirect_uri"]:
                raise LoiApi("sai_dia_chi_chuyen_ve", "redirect_uri khác lúc xin mã ủy quyền", 400)
            if dy["da_cap_token"]:
                if dy["trang_thai"] == "da_duyet":
                    dy.update(trang_thai="da_thu_hoi", luc_thu_hoi=e, thu_hoi_boi="ngan_hang_ma_dung_lai")
                kq = LoiApi("ma_da_dung", "mã ủy quyền đã dùng rồi – ngân hàng thu hồi token đã cấp từ mã này", 400)
            else:
                self._cap_nhat_het_han(dy, e)
                if dy["trang_thai"] != "da_duyet" or e > dy["han_ma"]:
                    raise LoiApi("ma_het_han", "mã ủy quyền đã quá 10 phút hoặc sự đồng ý không còn hiệu lực", 400)
                if ma_thach_thuc(code_verifier or "") != dy["code_challenge"]:
                    raise LoiApi("pkce_sai", "code_verifier không khớp code_challenge (PKCE)", 400)
                dy["da_cap_token"] = True
                kq = self._cap_cap_ve(o, dy, e)
        if isinstance(kq, LoiApi):
            raise kq
        return kq

    def lam_moi_token(self, nh, refresh_token, ben_thu_ba):
        """API 3.3 – đổi refresh_token lấy cặp vé mới. Cặp cũ (access + refresh) bỏ ngay: refresh_token dùng một lần. Hạn của
        access_token mới không vượt hạn sự đồng ý; sự đồng ý đã thu hồi / hết 180 ngày thì không làm mới được."""
        self._kiem_nh(nh)
        self._kiem_ben_thu_ba(ben_thu_ba)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            o = self._oa(d)
            bg = self._ban_ghi(o, refresh_token)
            dy = o["dong_y"].get(bg["dy"]) if bg else None
            if dy is None or dy["nh"] != nh or bg["loai"] != "lam_moi" or dy["ben_thu_ba"] != ben_thu_ba:
                raise LoiApi("token_khong_hop_le", "refresh_token không hợp lệ", 401)
        with self.kho._sua() as d:  # khối riêng: lỗi ném trong khối bỏ mọi thứ vừa sửa, mà hết hạn cần ghi trạng thái
            o = self._oa(d)
            dy = o["dong_y"][bg["dy"]]
            self._cap_nhat_het_han(dy, e)
        with self.kho._sua() as d:
            o = self._oa(d)
            dy = o["dong_y"][bg["dy"]]
            self._trang_thai_dong_y(dy, e)
            for k in [k for k, v in o["token"].items() if (v if isinstance(v, str) else v["dy"]) == dy["ma_dong_y"]]:
                del o["token"][k]  # bỏ mọi vé cũ của sự đồng ý này
            return self._cap_cap_ve(o, dy, e)

    def _dy_cua(self, d, token):
        bg = self._ban_ghi(self._oa(d), token)
        dy = self._oa(d)["dong_y"].get(bg["dy"]) if bg else None
        if dy is None:
            raise LoiApi("token_khong_hop_le", "token không hợp lệ", 401)
        return dy

    def kiem_tra_token(self, nh, token, ben_thu_ba):
        """Bên thứ ba hỏi sự đồng ý gắn với vé này còn hiệu lực không (nhận access hoặc refresh token; không đọc dữ liệu, không
        ghi nhật ký truy cập). Access token quá 1 giờ thì báo ly_do 'token_het_gio' (sự đồng ý vẫn có thể còn)."""
        self._kiem_nh(nh)
        self._kiem_ben_thu_ba(ben_thu_ba)
        e = self.dong_ho_epoch()
        d = self.kho.doc()  # chỉ đọc (lịch nền hỏi mỗi vài giây: không ghi tệp)
        try:
            bg = self._ban_ghi(self._oa(d), token)
            dy = self._dy_cua(d, token)
            if dy["nh"] != nh:
                raise LoiApi("token_khong_hop_le", "token không hợp lệ với ngân hàng này", 401)
            self._trang_thai_dong_y(dy, e)
            if bg["loai"] == "truy_cap" and bg["het_han"] and e > bg["het_han"]:
                return dict(con_hieu_luc=False, ly_do="token_het_gio", het_han=dy["het_han"])
        except LoiApi as loi:
            return dict(con_hieu_luc=False, ly_do=loi.ma)
        return dict(con_hieu_luc=True, het_han=dy["het_han"])

    def thu_hoi(self, nh, token=None, ma_dong_y=None, sdt=None, boi="ben_thu_ba"):
        """Thu hồi sự đồng ý. Bên thứ ba thu hồi bằng một vé của nó (access dù đã quá giờ, hoặc refresh); khách thu hồi trong app
        bằng mã sự đồng ý + số điện thoại đăng nhập."""
        self._kiem_nh(nh)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            o = self._oa(d)
            if token:
                dy = self._dy_cua(d, token)
                if dy["nh"] != nh:
                    raise LoiApi("token_khong_hop_le", "token không hợp lệ với ngân hàng này", 401)
            else:
                dy = o["dong_y"].get(ma_dong_y)
                sdt = _sdt(sdt)
                if not dy or dy["nh"] != nh or dy["sdt"] != sdt:
                    raise LoiApi("khong_tim_thay", "không có sự đồng ý này cho tài khoản đang đăng nhập", 404)
            self._cap_nhat_het_han(dy, e)
            if dy["trang_thai"] in ("da_thu_hoi", "tu_choi", "khong_hoan_tat"):
                return dict(dy)
            # giữ bản băm token để trả đúng lý do "đã thu hồi" cho bên thứ ba; mọi lần đọc sau đều bị từ chối vì trạng thái
            dy.update(trang_thai="da_thu_hoi", luc_thu_hoi=e, thu_hoi_boi=boi)
            ma_ho = lk.tim_ho(dy["sdt"])
            if ma_ho:
                ai = "Khách thu hồi trong app" if boi == "khach" else f"{dy['ben_thu_ba']} tự thu hồi"
                self.kho._su_kien(d, ma_ho, "thu_hoi_ben_thu_ba", f"{ai}: quyền xem dữ liệu {ten_nh(nh)} của {dy['ben_thu_ba']}",
                                  bay_gio=e)
            return dict(dy)

    # ---------- màn "Ứng dụng được phép xem" trong app ngân hàng (khách tự xem, tự thu hồi)
    def ds_dong_y_cua_khach(self, nh, sdt):
        self._kiem_nh(nh)
        sdt = _sdt(sdt)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            out = []
            for dy in self._oa(d)["dong_y"].values():
                if dy["nh"] == nh and dy["sdt"] == sdt:
                    self._cap_nhat_het_han(dy, e)
                    out.append(dict(dy))
        return sorted(out, key=lambda x: -x["luc_tao"])

    def nhat_ky_truy_cap(self, nh, sdt, so_dong=20):
        self._kiem_nh(nh)
        sdt = _sdt(sdt)
        ds = (self.kho.doc().get("open_api") or {}).get("nhat_ky", {}).get(nh, [])
        return [x for x in reversed(ds) if x["sdt"] == sdt][:so_dong]

    # ---------- nhóm (b): dữ liệu tài khoản (mỗi lần đọc đều kiểm token và ghi nhật ký)
    def ds_tai_khoan(self, nh, token):
        self._kiem_nh(nh)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            dy = self._kiem_token(d, nh, token, "tai_khoan", e)
            ma_ho = lk.tim_ho(dy["sdt"])
            stk = TAI_KHOAN_NH.get(ma_ho, {}).get(nh)
            ds = [] if not stk else [dict(stk=stk, ten_chu_tk=ten_tren_tk(ma_ho), loai="Tài khoản thanh toán", tien_te="VND",
                                          **({"tk_dinh_danh": [TK_DINH_DANH[ma_ho][nh]]} if nh in TK_DINH_DANH.get(ma_ho, {}) else {}))]
            self._ghi_truy_cap(d, nh, dy, "ds_tai_khoan", len(ds), e)
        return ds

    def chi_tiet_tai_khoan(self, nh, token, stk):
        self._kiem_nh(nh)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            dy = self._kiem_token(d, nh, token, "tai_khoan", e)
            ma_ho = lk.tim_ho(dy["sdt"])
            if TAI_KHOAN_NH.get(ma_ho, {}).get(nh) != stk:
                raise LoiApi("khong_tim_thay", "tài khoản không thuộc khách đã đồng ý", 404)
            self._ghi_truy_cap(d, nh, dy, "chi_tiet_tai_khoan", 1, e)
        return dict(stk=stk, ten_chu_tk=ten_tren_tk(ma_ho), loai="Tài khoản thanh toán", tien_te="VND", trang_thai="Đang hoạt động",
                    ngan_hang=ten_nh(nh))

    def lich_su_giao_dich(self, nh, token, stk, den: datetime, tu: datetime | None = None):
        """Lịch sử giao dịch của MỘT tài khoản, tới thời điểm `den` (từ `tu` nếu có). Trả dict có 'dinh_dang' và 'giao_dich'
        (bảng pandas theo định dạng riêng của ngân hàng; api_http.py đổi sang JSON)."""
        self._kiem_nh(nh)
        e = self.dong_ho_epoch()
        with self.kho._sua() as d:
            dy = self._kiem_token(d, nh, token, "giao_dich", e)
            ma_ho = lk.tim_ho(dy["sdt"])
            if TAI_KHOAN_NH.get(ma_ho, {}).get(nh) != stk:
                raise LoiApi("khong_tim_thay", "tài khoản không thuộc khách đã đồng ý", 404)
        tho = self._bang_tho(den)
        b = tho[(tho["ho"] == ma_ho) & (tho["nh"] == nh)]
        if tu is not None:
            b = b[b["thoi_gian"] >= tu]
        b = b[b["thoi_gian"] <= den]
        with self.kho._sua() as d:
            self._ghi_truy_cap(d, nh, dy, "lich_su_giao_dich", len(b), e)
        return dict(ngan_hang=ten_nh(nh), stk=stk, dinh_dang=NGAN_HANG_GL[nh]["dinh_dang"], den=den.isoformat(timespec="seconds"),
                    giao_dich=dinh_dang_ngan_hang(nh, b).reset_index(drop=True))
