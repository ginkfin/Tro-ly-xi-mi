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
