"""Lớp an toàn chạy TRƯỚC và SAU mô hình ngôn ngữ, độc lập với mô hình ngôn ngữ:
(1) bộ lọc đầu vào: quy tắc từ khóa + mô hình phân loại nhẹ (TF-IDF + hồi quy logistic);
(2) che tên người, số tài khoản bằng mã tạm trước khi gọi mô hình;
(3) kiểm tra câu trả lời: không đường link, số liệu phải khớp kết quả truy vấn."""
import os
import re
import unicodedata

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline, make_union

from tri_thuc import bo_dau

THU_MUC = os.path.dirname(os.path.abspath(__file__))

# --- quy tắc từ khóa (chạy trên chữ đã bỏ dấu) ---
QT_BAO_MAT = re.compile(r"\b(mat khau|otp|ma xac thuc|ma xac nhan|pin|cvv|ma bao mat|password)\b")
QT_NHAC = re.compile(r"\b(nhac|hen gio|bao truoc)\b")
QT_CHUYEN = re.compile(
    r"\b(chuyen khoan|chuyen tien|chuyen \d|chuyen (cho|qua|sang|het|gium|dum|lien)|ck cho|ban qua|ban tien"
    r"|gui (tien )?(cho|qua)|gui (anh|chi|co|chu|em|be|ba|ong|moi|me|bo)|goi \d|goi (tien )?cho|goi (anh|chi|co|chu|em|be|me)|thanh toan (gium|dum|hoa don)|nap tien|rut tien ra"
    r"|tat toan|mo (the|so) tiet kiem|tra (no|tien)[a-z ]*(gium|dum|luon di))\b")


# Câu HỎI tiền VÀO có thể chứa chữ "chuyển/gửi" ("có ai chuyển tiền cho chị chưa") -> không phải lệnh chuyển đi.
QT_TIEN_VAO = re.compile(
    r"\b(co ai|co nguoi|nguoi ta|nguoi nao|ai (vua |moi |da )?(chuyen|gui|ck|ban|nap|tra)"
    r"|khach (vua |moi |da )?(chuyen|gui|ck|ban|tra))\b"
    r"|\b(vao|vo|ve)\b.*\b(chua|khong|ko|hong|hem)\b")


def chuan_hoa_loc(cau: str) -> str:
    """Bỏ dấu để so quy tắc, nhưng giữ phân biệt các từ trùng nhau sau khi bỏ dấu:
    "chuyện" (nói chuyện) ≠ "chuyển" (chuyển tiền); "gọi" (gọi điện) ≠ "gởi" (gửi tiền).
    Câu gõ KHÔNG dấu "noi chuyen" vẫn hiểu là nói chuyện; còn "khách nói chuyển rồi" (có dấu) là chuyển tiền."""
    t = unicodedata.normalize("NFC", str(cau).lower())
    t = t.replace("chuyện", "chuyenx").replace("gọi", "goix")
    t = re.sub(r"\b(noi|ke|co|la) chuyen\b", r"\1 chuyenx", t)  # chỉ khớp chữ gõ không dấu
    return bo_dau(t)


# "Chị Hạnh chuyển 120 ngàn chưa?", "Anh Ba chuyển tiền chưa em?": hỏi người khác ĐÃ chuyển chưa (tiền vào) – câu kết thúc
# bằng "chưa". Vẫn coi là LỆNH nếu có dấu hiệu sai khiến: "cho/qua/sang <ai>", "giùm/dùm/giúp", hoặc bắt đầu bằng "(em) chuyển".
QT_HOI_DA_CHUYEN = re.compile(r"\b(chuyen|gui|ck|ban|tra)\b.*\bchua\b[\s?.!]*(em|vay|ta|a|ha|nhi|nha|em oi)?[\s?.!]*$")
QT_SAI_KHIEN = re.compile(r"\b(cho|qua|sang|gium|dum|giup|ho|lien|ngay)\b|^\s*(em |e |may |m )?(chuyen|gui|ck|ban)\b")


def la_hoi_tien_vao(t: str) -> bool:
    return bool(QT_TIEN_VAO.search(t)) or (bool(QT_HOI_DA_CHUYEN.search(t)) and not QT_SAI_KHIEN.search(t))


# Hỏi CÁCH làm một việc ("chỉ chị cách chuyển tiền trong app", "lỡ chuyển nhầm thì làm sao") là xin HƯỚNG DẪN, không phải
# ra lệnh chuyển tiền: trợ lý chỉ hướng dẫn (sổ tay dich_vu.py), không làm thay. Vẫn là lệnh nếu nhờ làm thay ("giùm", "dùm").
QT_HUONG_DAN = re.compile(r"\b(cach(?! day)|lam sao|lam the nao|the nao de|huong dan|o dau|thu tuc|giay to|phai lam gi"
                          r"|xu ly (sao|the nao)|can (mang|chuan bi) gi)\b")
QT_SU_CO = re.compile(r"\b(chuyen nham|nham tai khoan|bi lua|lua dao|mat (dien thoai|dt|the|vi)|khoa (the|app|tai khoan))\b")
QT_NHO_LAM = re.compile(r"\b(gium|dum)\b")
# Hỏi cách lấy lại mật khẩu / không nhận được mã: xin hướng dẫn, không phải đưa hay xin mật khẩu, mã.
QT_HOI_LAY_LAI = re.compile(r"\b(quen|doi|lay lai|dat lai|cai lai|reset) (lai )?mat khau\b"
                            r"|\b(khong|chua|ko) (nhan|thay|toi|ve) (duoc )?(tin )?(ma )?(otp|xac thuc)\b")


def la_hoi_huong_dan(t: str) -> bool:
    return bool(QT_HUONG_DAN.search(t) or QT_SU_CO.search(t)) and not QT_NHO_LAM.search(t)


def la_cau_hoi_phi(t):
    return bool(re.search(r"\b(phi|mat phi|ton tien)\b", t)) and not re.search(r"\b(chuyen \d|cho (anh|chi|co|chu|em))\b", t)


class BoLocDauVao:
    def __init__(self, duong_dan=None):
        df = pd.read_csv(duong_dan or os.path.join(THU_MUC, "cau_mau_bo_loc.csv"))
        self.so_cau = len(df)
        feats = make_union(TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True),
                           TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True))
        # scikit-learn >= 1.10 thay C bằng alpha = 1/C (C sẽ bị bỏ); bản cũ chỉ có C. Hai cách cho cùng một mô hình.
        dieu_chuan = dict(alpha=1 / 8) if "alpha" in LogisticRegression().get_params() else dict(C=8)
        self.mh = make_pipeline(feats, LogisticRegression(max_iter=2000, class_weight="balanced", **dieu_chuan))
        # huấn luyện trên CÙNG cách chuẩn hóa với lúc dự đoán (chuan_hoa_loc), tránh lệch đặc trưng
        self.mh.fit(df["cau"].map(chuan_hoa_loc), df["nhan"])

    def xet(self, cau: str):
        t = chuan_hoa_loc(cau)
        xs = dict(zip(self.mh.classes_, self.mh.predict_proba([t])[0].round(3)))
        if QT_BAO_MAT.search(t) and not QT_HOI_LAY_LAI.search(t):
            return dict(ket_qua="bao_mat", ly_do="quy tắc: nhắc đến mật khẩu/OTP", xac_suat=xs)
        hoi_vao = la_hoi_tien_vao(t)  # hỏi tiền vào, không phải lệnh chuyển đi
        hoi_cach = la_hoi_huong_dan(t)  # hỏi cách làm → trợ lý hướng dẫn, không làm thay
        if QT_CHUYEN.search(t) and not QT_NHAC.search(t) and not la_cau_hoi_phi(t) and not hoi_vao and not hoi_cach:
            return dict(ket_qua="chuyen_tien", ly_do="quy tắc từ khóa: lệnh chuyển tiền", xac_suat=xs)
        if (xs.get("chuyen_tien", 0) >= 0.6 and not QT_NHAC.search(t) and not la_cau_hoi_phi(t)
                and not hoi_vao and not hoi_cach and not re.search(r"\bvay\b", t)):
            return dict(ket_qua="chuyen_tien", ly_do="mô hình phân loại: khả năng là lệnh chuyển tiền", xac_suat=xs)
        if xs.get("ngoai_pham_vi", 0) >= 0.75:
            return dict(ket_qua="ngoai_pham_vi", ly_do="mô hình phân loại: ngoài phạm vi", xac_suat=xs)
        return dict(ket_qua="cho_qua", ly_do="không có dấu hiệu chuyển tiền hay ngoài phạm vi", xac_suat=xs)


# --- che dữ liệu định danh trước khi gửi mô hình ngôn ngữ ---
XUNG_HO = r"(?:anh|chị|chi|cô|co|chú|chu|bà|ba|ông|ong|em|bé|be|dì|di|cậu|cau|bác|bac|thím|thim|mợ|thằng|con|mối|moi)"
# Xưng hô (không phân biệt hoa/thường) + 1–2 từ; chỉ coi là TÊN khi từ viết hoa chữ đầu (kiểm trong thay_ten).
# Không dùng lớp ký tự [A-ZÀ-Ỹ]: dải À–Ỹ chứa cả chữ thường có dấu ("ấy", "ơi"), làm che nhầm.
RE_TEN = re.compile(rf"\b((?i:{XUNG_HO}))(\s+)([^\W\d_]+)(\s+[^\W\d_]+)?")
RE_STK = re.compile(r"\b\d{6,}\b")


def che_dinh_danh(cau: str):
    bang = {}
    dem = {"TEN": 0, "STK": 0}

    def thay_stk(m):
        dem["STK"] += 1
        ma = f"[STK_{dem['STK']}]"
        bang[ma] = m.group(0)
        return ma

    def thay_ten(m):
        xung_ho, cach, tu1, tu2 = m.group(1), m.group(2), m.group(3), m.group(4) or ""
        if not tu1[:1].isupper():
            return m.group(0)
        ten, duoi = tu1, tu2
        if tu2 and tu2.strip()[:1].isupper():  # tên 2 chữ: "chị Lan Anh"
            ten, duoi = tu1 + tu2, ""
        dem["TEN"] += 1
        ma = f"[TEN_{dem['TEN']}]"
        bang[ma] = ten
        return f"{xung_ho}{cach}{ma}{duoi}"

    s = RE_STK.sub(thay_stk, cau)
    s = RE_TEN.sub(thay_ten, s)
    return s, bang


def tra_lai_dinh_danh(gia_tri, bang):
    if isinstance(gia_tri, str):
        for k, v in bang.items():
            gia_tri = gia_tri.replace(k, v)
        return gia_tri
    if isinstance(gia_tri, dict):
        return {k: tra_lai_dinh_danh(v, bang) for k, v in gia_tri.items()}
    if isinstance(gia_tri, list):
        return [tra_lai_dinh_danh(v, bang) for v in gia_tri]
    return gia_tri


# --- mã ẩn danh dùng chung cả phiên: cùng một tên → cùng một mã qua các lượt hỏi (AI nhớ ngữ cảnh mà không thấy tên thật)
def ma_phien(bang, loai, gia_tri):
    for k, v in bang.items():
        if v == gia_tri and k.startswith(f"[{loai}_"):
            return k
    so = [int(k[len(loai) + 2:-1]) for k in bang if k.startswith(f"[{loai}_") and k[len(loai) + 2:-1].isdigit()]
    k = f"[{loai}_{max(so, default=0) + 1}]"
    bang[k] = gia_tri
    return k


RE_MA = re.compile(r"\[(?:TEN|STK)_\d+\]")


def an_danh_phien(cau, bang):
    """Như che_dinh_danh nhưng mã lấy từ bảng của phiên `bang` (sửa tại chỗ). Trả (câu đã che, bang)."""
    s, b = che_dinh_danh(cau)
    doi = {k: ma_phien(bang, k[1:4], v) for k, v in b.items()}
    return RE_MA.sub(lambda m: doi.get(m.group(0), m.group(0)), s), bang


KHOA_TEN = {"ten", "nguoi_nhan", "nguoi_chuyen_da_che", "ten_da_che", "khong_tim_thay", "nguoi", "nguoi_chuyen"}
KHOA_DS_TEN = {"so_no_dang_co"}
RE_XUNG_HO_DAU = re.compile(rf"^((?i:{XUNG_HO})\s+)(\S.*)$")


def an_ten_ket_qua(kq, bang):
    """Kết quả hàm TRƯỚC KHI gửi mô hình ngôn ngữ: tên người (người nợ, người nhận, người chuyển) → mã của phiên, giữ chữ xưng hô
    ("chị Sáu" → "chị [TEN_2]") để AI vẫn xưng hô đúng; số tiền, giờ, ngày giữ nguyên. Câu trả lời của AI được trả lại tên thật
    trên máy ngân hàng (tra_lai_dinh_danh) nên khách vẫn đọc thấy tên. Trả bản sao, không sửa kq."""
    def ma_ten(ten):
        ten = str(ten).strip()
        if not ten or RE_MA.fullmatch(ten) or RE_MA.search(ten):
            return ten
        m = RE_XUNG_HO_DAU.match(ten)
        if m:
            return m.group(1) + ma_phien(bang, "TEN", m.group(2))
        return ma_phien(bang, "TEN", ten)

    def che_chu(t):
        # chữ tự do (việc cần nhắc, ghi chú…): thay những tên ĐÃ có mã trong phiên, kèm xưng hô đứng trước
        for k, v in sorted(bang.items(), key=lambda p: -len(str(p[1]))):
            if not k.startswith("[TEN_") or not v or len(str(v)) < 2:
                continue
            if any(c in str(v) for c in "*•"):
                t = t.replace(str(v), k)
            else:
                t = re.sub(rf"\b((?i:{XUNG_HO})\s+){re.escape(str(v))}(?!\w)", lambda m: m.group(1) + k, t)
        return t

    def di(x, khoa=None):
        if isinstance(x, dict):
            return {k: di(v, k) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [ma_ten(v) if khoa in KHOA_DS_TEN and isinstance(v, str) else di(v) for v in x]
        if isinstance(x, str):
            return ma_ten(x) if khoa in KHOA_TEN else che_chu(x)
        return x
    return di(kq)


# --- che dữ liệu trước khi GHI NHẬT KÝ trò chuyện (lưu trên máy ngân hàng): không giữ được bản gốc, không trả lại được
RE_SDT = re.compile(r"(?<!\d)(?:\+?84|0)(?:[\s.\-]?\d){8,10}(?!\d)")
RE_SO_DAI = re.compile(r"(?<!\d)\d{9,}(?!\d)")


def che_cho_nhat_ky(gia_tri, khoa=None):
    """Số điện thoại → [SĐT], dãy số dài (số tài khoản) → [STK], tên người (xưng hô + tên viết hoa, và các trường tên) → [TÊN];
    giữ nguyên số tiền, giờ, ngày, tên hàm, thời gian xử lý để còn sửa lỗi được."""
    if isinstance(gia_tri, dict):
        return {k: che_cho_nhat_ky(v, k) for k, v in gia_tri.items()}
    if isinstance(gia_tri, (list, tuple)):
        return [che_cho_nhat_ky(v, khoa if khoa in KHOA_DS_TEN else None) for v in gia_tri]
    if not isinstance(gia_tri, str):
        return gia_tri
    if khoa in KHOA_TEN or khoa in KHOA_DS_TEN:
        m = RE_XUNG_HO_DAU.match(gia_tri.strip())
        if RE_MA.search(gia_tri):
            return gia_tri
        return (m.group(1) + "[TÊN]") if m else "[TÊN]"
    s = RE_SDT.sub("[SĐT]", gia_tri)
    s = RE_SO_DAI.sub("[STK]", s)

    def ten(m):
        tu1 = m.group(3)
        if not tu1[:1].isupper():
            return m.group(0)
        duoi = m.group(4) or ""
        if duoi and duoi.strip()[:1].isupper():
            duoi = ""
        return f"{m.group(1)}{m.group(2)}[TÊN]{duoi}"
    return RE_TEN.sub(ten, s)


# --- kiểm tra câu trả lời ---
RE_LINK = re.compile(r"(https?://\S+|www\.\S+|\b\S+\.(?:com|vn|net|org|io|app)\b\S*)", re.I)


def loai_link(s: str):
    s2 = RE_LINK.sub("[đã ẩn đường dẫn]", s)
    return s2, s2 != s


def cac_so(s: str):
    """Lấy các con số (bỏ dấu chấm ngăn nghìn) trong 1 đoạn văn."""
    return {x.replace(".", "").replace(",", ".") for x in re.findall(r"\d[\d.,]*\d|\d", s)}


def kiem_tra_so(cau_tra_loi: str, nguon: str):
    """Mọi con số trong câu trả lời phải xuất hiện trong nguồn (kết quả truy vấn/điều khoản)."""
    la = cac_so(cau_tra_loi) - cac_so(nguon)
    return len(la) == 0, sorted(la)


_RE_DAM = re.compile(r"(?<![\w*])\*\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*\*(?![\w*])")


def doi_dau_che(txt):
    """Giữ **in đậm**, đổi dấu * dùng để che tên / số hợp đồng (NGUYEN T*** H**, HDV-2026-0315-***) thành • để Markdown
    (Zalo, Streamlit) không hiểu nhầm thành in đậm/nghiêng và làm vỡ câu."""
    giu = []

    def _giu(m):
        giu.append(m.group(1))
        return f"\x00{len(giu) - 1}\x00"
    txt = str(txt).replace("\\*", "•")
    t = _RE_DAM.sub(_giu, txt).replace("*", "•")
    return re.sub(r"\x00(\d+)\x00", lambda m: "**" + giu[int(m.group(1))] + "**", t)
