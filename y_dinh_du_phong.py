"""Bộ hiểu ý định DỰ PHÒNG bằng quy tắc (không cần mạng, không cần AI).
Dùng khi mất mạng, hết lượt gọi Gemini, hoặc bật 'Chế độ dự phòng'. Kém linh hoạt hơn mô hình ngôn ngữ."""
import re
import unicodedata

from tri_thuc import bo_dau

DON_VI = {"k": 1_000, "ngan": 1_000, "nghin": 1_000, "ng": 1_000, "tr": 1_000_000, "trieu": 1_000_000,
          "cu": 1_000_000, "chai": 1_000_000, "xi": 100_000, "lit": 100_000, "tram": 100_000,
          "ty": 1_000_000_000}
THU = {"hai": 2, "ba": 3, "tu": 4, "nam": 5, "sau": 6, "bay": 7, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7}


def _bo_dau_giu(cau: str, thay: dict) -> str:
    """Bỏ dấu nhưng giữ phân biệt vài từ trùng nhau sau khi bỏ dấu (thay trước khi bỏ dấu)."""
    t = unicodedata.normalize("NFC", str(cau).lower())
    for a, b in thay.items():
        t = t.replace(a, b)
    return bo_dau(t)


def chuan_hoa_ngay(cau: str) -> str:
    """"mốt" (ngày kia) ≠ "một" (số 1): bỏ dấu thì cả hai đều thành "mot"."""
    return _bo_dau_giu(cau, {"mốt": "mot2", "một": "mot1"})


_SO_CHU = {"khong": 0, "mot": 1, "hai": 2, "ba": 3, "bon": 4, "tu": 4, "nam": 5, "lam": 5, "sau": 6, "bay": 7, "tam": 8, "chin": 9}
_D = "(?:" + "|".join(_SO_CHU) + ")"
_NHOM = rf"(?:{_D} tram(?: (?:linh|le) {_D}| (?:{_D} )?muoi(?: {_D})?)?|(?:{_D} )?muoi(?: {_D})?|{_D})"


def _nhom_ra_so(s):
    x, v = s.split(), 0
    if "tram" in x:
        i = x.index("tram")
        v, x = _SO_CHU[x[i - 1]] * 100, x[i + 1:]
    x = [w for w in x if w not in ("linh", "le")]
    if "muoi" in x:
        i = x.index("muoi")
        v, x = v + (_SO_CHU[x[i - 1]] if i else 1) * 10, x[i + 1:]
    return v + (_SO_CHU[x[0]] if x else 0)


def _chu_ra_so(t):
    """Số viết bằng chữ có đơn vị tiền → chữ số: "bay tram ngan" → "700 ngan", "mot trieu hai" → "1 trieu 2". Chỉ đổi khi đứng ngay
    trước đơn vị tiền, nên tên người (anh Tư, chị Ba) giữ nguyên."""
    t = re.sub(rf"\b({_NHOM}) (?=(?:ty|trieu|tr|ngan|nghin|k)\b)", lambda m: f"{_nhom_ra_so(m.group(1))} ", t)
    t = re.sub(rf"(?<=\btrieu )({_NHOM})\b", lambda m: str(_nhom_ra_so(m.group(1))), t)
    return re.sub(rf"\b({_D}) (?=tram\b)", lambda m: f"{_SO_CHU[m.group(1)]} ", t)


def doc_so_tien(t: str):
    """t đã bỏ dấu. Trả số tiền (đồng) đầu tiên tìm được hoặc None."""
    t = re.sub(r"(?<=\d)\s?(?:vnd|dong|d)\b", " ", _chu_ra_so(t))  # "950.000đ"
    t = re.sub(r"(?<![\d.,])\d{1,3}(?:,\d{3}){2,}(?![\d,])", lambda m: m.group(0).replace(",", "."), t)  # "1,250,000"
    m = re.search(r"(\d+)\s*ty\s*(\d{1,3})\s*(?:trieu|tr)\b", t)  # 1 tỷ 200 triệu
    if m:
        return int(m.group(1)) * 1_000_000_000 + int(m.group(2)) * 1_000_000
    m = re.search(r"(\d+)\s*ty\s*(\d)\b(?!\s*(?:ngay|gio|phut|thang|trieu))", t)  # 1 tỷ 2
    if m:
        return int(m.group(1)) * 1_000_000_000 + int(m.group(2)) * 100_000_000
    m = re.search(r"(\d+)\s*(trieu|tr|cu|chai)(\s*)(\d{1,3})\s*(tram|k|ngan|nghin|ng)?\b(?:\s*(\d{1,2})\s*(?:k|ngan|nghin|ng)\b)?(?![\d.,/:])"
                  r"(?!\s*(?:ngay|gio|h\b|phut|thang|trieu|tr\b|%|mon|khach|nguoi|cai|ly|phan|lan|bao|kg|ky\b))", t)
    if m:  # "1 triệu 2", "1tr25", "1tr250", "1 triệu 250 ngàn", "1 triệu 2 trăm 50 ngàn"
        cach, le, dv, them = m.group(3), m.group(4), m.group(5), m.group(6)
        if dv == "tram":
            le_so = int(le) * 100_000 + int(them or 0) * 1000
        elif dv or len(le) == 3 or (len(le) == 2 and le[1] == "0" and cach):  # "1 triệu 50" = 1.050.000
            le_so = int(le) * 1000
        else:
            le_so = int(le) * 10 ** (6 - len(le))
        return int(m.group(1)) * 1_000_000 + le_so
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(k|ngan|nghin|ng|trieu|tr|cu|chai|xi|lit|tram|ty)\b(\s*ruoi)?", t)
    if m:
        so = float(m.group(1).replace(",", "."))
        dv = DON_VI[m.group(2)]
        v = so * dv + (dv / 2 if m.group(3) else 0)
        return int(round(v))
    m = re.search(r"\b(\d{1,3}(?:\.\d{3})+|\d{5,})\b", t)
    if m:
        return int(m.group(1).replace(".", ""))
    return None


def doc_khung(t: str):
    m = re.search(r"(\d+)\s*phut", t)
    if m:
        return {"kieu": "x_phut_truoc", "so_phut": int(m.group(1))}
    m = re.search(r"(\d+)\s*(tieng|gio) (qua|truoc|vua roi|nay)", t)
    if m:
        return {"kieu": "x_gio_truoc", "so_gio": int(m.group(1))}
    m = re.search(r"tu (\d{1,2})\s*(?:gio|h)\s*(\d{1,2})?", t)
    if m:
        return {"kieu": "tu_gio", "gio": int(m.group(1)), "phut": int(m.group(2) or 0)}
    if re.search(r"luc nay|hoi nay|nay gio|moi nay", t):
        return {"kieu": "x_phut_truoc", "so_phut": 30}
    if "vua roi" in t or "moi day" in t:
        return {"kieu": "x_phut_truoc", "so_phut": 15}
    for k, v in [("sang", "sang_nay"), ("chieu", "chieu_nay"), ("toi nay", "toi_nay"), ("hom kia", "hom_kia"), ("hom qua", "hom_qua")]:
        if k in t:
            return {"kieu": v}
    if re.search(HOM_TRUOC, t):
        return {"kieu": "hom_qua"}
    return None


# "hôm trước", "bữa trước", "hôm bữa", "bữa qua": cách nói đời thường, hiểu là hôm qua (câu trả lời ghi rõ ngày để khách thấy)
HOM_TRUOC = r"\b(hom|bua) (truoc|bua|qua)\b"


def doc_moc_hoi(t: str):
    """Ngày/tháng cụ thể khách hỏi về QUÁ KHỨ (t đã bỏ dấu): "hôm 10/12", "ngày 10 tháng 12", "10-12-2025" →
    {"kieu":"ngay",...}; "tháng 10", "tháng 3/2026" → {"kieu":"thang",...}. Năm để trống: trợ lý chọn lần gần nhất đã qua."""
    m = re.search(r"(?<![\d.,])(\d{1,2})\s*[/-]\s*(\d{1,2})(?:\s*[/-]\s*(\d{2,4}))?(?![\d.,]|\s*(?:trieu|tr|k|ngan|nghin|cu)\b)", t)
    if not m:
        m = re.search(r"ngay (\d{1,2}) thang (\d{1,2})(?: nam (\d{4}))?", t)
    if m:
        if 1 <= int(m.group(1)) <= 31 and 1 <= int(m.group(2)) <= 12:
            return {"kieu": "ngay", "ngay": int(m.group(1)), "thang": int(m.group(2)), "nam": int(m.group(3)) if m.group(3) else None}
        return {"kieu": "sai", "goc": f"{int(m.group(1))}/{int(m.group(2))}"}  # "31/13", "0/12": không có ngày này
    m = re.search(r"\bthang (\d{1,2})(?:\s*(?:/|nam)\s*(\d{4}))?\b(?!\s*(?:/|-))", t)
    if m and not re.search(r"\d+\s*thang\b", t[:m.start() + 1]):
        if 1 <= int(m.group(1)) <= 12:
            return {"kieu": "thang", "thang": int(m.group(1)), "nam": int(m.group(2)) if m.group(2) else None}
        return {"kieu": "sai", "goc": f"tháng {int(m.group(1))}"}
    return None


RE_SO_VOI = r"\bso (voi|vs|sanh voi)\b"


def doc_ky_ro(t: str):
    """Kỳ được nói rõ trong câu (t đã bỏ dấu); không có thì None. "A so với B": kỳ hỏi là A (B là kỳ khách muốn so)."""
    m = re.search(RE_SO_VOI, t)
    if m:
        k = _doc_ky_mot(t[:m.start()])
        if k:
            return k
    return _doc_ky_mot(t)


def doc_ky_so_voi(t: str):
    """Kỳ khách muốn so trong "A so với B" (t đã bỏ dấu); "cả năm" không kèm năm nào hiểu là năm nay."""
    m = re.search(RE_SO_VOI, t)
    if not m:
        return None
    sau = t[m.end():]
    return _doc_ky_mot(sau) or ("nam_nay" if re.search(r"\bca nam\b", sau) else None)


def _doc_ky_mot(t: str):
    for k, v in [("quy truoc", "quy_truoc"), ("quy nay", "quy_nay"), ("nam ngoai", "nam_truoc"), ("nam truoc", "nam_truoc"),
                 ("nam roi", "nam_truoc"), ("nam qua", "nam_truoc"),
                 ("tuan truoc", "tuan_truoc"), ("tuan nay", "tuan_nay"), ("dau tuan", "tuan_nay"),
                 ("thang truoc", "thang_truoc"), ("thang nay", "thang_nay"), ("dau thang", "thang_nay"),
                 ("nam nay", "nam_nay"), ("dau nam", "nam_nay"), ("hom kia", "hom_kia"), ("hom qua", "hom_qua")]:
        if k in t:
            return v
    if re.search(HOM_TRUOC, t):
        return "hom_qua"
    for k, v in [("sang", "sang_nay"), ("chieu", "chieu_nay"), ("hom nay", "hom_nay")]:
        if k in t:
            return v
    return None


def doc_ky(t: str):
    return doc_ky_ro(t) or "hom_nay"


def doc_ngay(t: str):
    """t: câu đã qua chuan_hoa_ngay (hoặc bo_dau; khi đó "mot" không dấu được hiểu là "mốt")."""
    m = re.search(r"(\d{1,2}) thang (chap|gieng|\d{1,2})", t)
    if m and ("am" in t.split() or m.group(2) in ("chap", "gieng") or "mung" in t):
        th = {"chap": 12, "gieng": 1}.get(m.group(2)) or int(m.group(2))
        return {"kieu": "am", "ngay": int(m.group(1)), "thang": th}
    m_th = re.search(r"\bthang (gieng|chap|\d{1,2})\b", t)  # "rằm tháng Giêng", "mùng 10 tháng 3"
    th_am = None
    if m_th:
        th_am = {"chap": 12, "gieng": 1}.get(m_th.group(1)) or int(m_th.group(1))
        th_am = th_am if 1 <= th_am <= 12 else None
    m = re.search(r"mung (\d{1,2})", t)
    if m:
        return {"kieu": "am", "ngay": int(m.group(1)), "thang": th_am}
    if re.search(r"\bram\b", t):
        return {"kieu": "am", "ngay": 15, "thang": th_am}
    if "chu nhat" in t:
        return {"kieu": "thu", "thu": 8}
    m = re.search(r"\bthu (hai|ba|tu|nam|sau|bay|[2-7])\b", t)
    if m:
        return {"kieu": "thu", "thu": THU[m.group(1)]}
    if re.search(r"\b(mot2|mot)\b", t):  # "mốt", "ngày mốt" (không phải "một")
        return {"kieu": "tuong_doi", "so_ngay": 2}
    if re.search(r"\b(ngay mai|mai)\b", t):
        return {"kieu": "tuong_doi", "so_ngay": 1}
    m = re.search(r"ngay (\d{1,2})(?:[/ ](?:thang )?(\d{1,2}))?", t)
    if m:
        return {"kieu": "duong", "ngay": int(m.group(1)), "thang": int(m.group(2)) if m.group(2) else None}
    return None


def chuan_hoa_gio(cau: str) -> str:
    """“tối” (buổi tối) ≠ “tôi” (xưng hô) ≠ “tới” (5 phút tới): bỏ dấu thì cả ba đều thành “toi”."""
    return _bo_dau_giu(cau, {"tôi": "toi1", "tới": "toi2"})


def doc_gio(t: str):
    """t: câu đã qua chuan_hoa_gio. Trả mốc giờ nhắc {"sau_phut"|"sau_gio"|"gio","phut"|"buoi"} hoặc None."""
    m = re.search(r"\bnua (tieng|gio)\b(?: (nua|sau|toi2))?", t)
    if m and (m.group(2) or re.search(r"\b(sau|trong) nua (tieng|gio)", t)):
        return {"sau_phut": 30}
    m = (re.search(r"\b(\d+)\s*(tieng|gio|h)( ruoi)? (nua|sau|toi2)\b", t) or re.search(r"\b(?:sau|trong)\s+(\d+)\s*(tieng|gio|h)( ruoi)?\b", t))
    if m:
        return {"sau_phut": int(m.group(1)) * 60 + (30 if m.group(3) else 0)}
    m = re.search(r"\b(\d+)\s*(phut|p)\s*(nua|sau|toi2)\b", t) or re.search(r"\b(?:sau|trong)\s+(\d+)\s*(phut|p)\b", t)
    if m:
        return {"sau_phut": int(m.group(1))}
    buoi = None
    mb = re.search(r"\b(sang|trua|chieu|toi|dem)\b", t)
    if mb:
        buoi = {"dem": "toi"}.get(mb.group(1), mb.group(1))
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", t) or re.search(r"\b(\d{1,2})\s*(?:h|gio)\s*(\d{1,2}|ruoi|kem)?\b(?!\s*(nua|sau))", t)
    if m:
        h = int(m.group(1))
        p = m.group(2)
        phut = 30 if p == "ruoi" else (int(p) if p and p.isdigit() else 0)
        if p == "kem":
            return None
        w = mb.group(1) if mb else None
        if w in ("chieu", "toi") and h < 12:
            h += 12
        elif w == "dem" and 6 <= h < 12:
            h += 12
        elif w == "trua" and 1 <= h <= 2:
            h += 12
        if 0 <= h <= 23 and 0 <= phut <= 59:
            return {"gio": h, "phut": phut}
        return None
    if buoi:
        return {"buoi": buoi}
    return None


def doc_nguoi_nhan(cau_goc: str):
    m = re.search(r"(?:cho|trả tiền|trả)\s+((?:anh|chị|cô|chú|bà|ông|em|mối|dì|bác)\s+[^\d,.?!]+?)(?=\s+\d|\s*$|[,.?!])", cau_goc, re.I)
    return m.group(1).strip() if m else None


RE_HUY_NHAC = r"\b(huy|bo|xoa)\b|khoi nhac|thoi (khoi |dung )?nhac|(dung|khoi) nhac (nua|lai)|khong (can|muon) nhac"
RE_MENU = r"\b(lam duoc (nhung )?gi|giup (duoc )?(gi|nhung gi)|biet lam gi|chuc nang|tinh nang|menu)\b"
RE_TAT_BAO = r"\b(tat|thoi|dung|khoi|ngung|bo) (bao|thong bao) (tien|khoan)|\b(khoi|dung|thoi|dung co) bao (nua|tien vao)\b"
RE_BAT_BAO = (r"\bbao\b(?! nhieu)( (em|chi|tui|toi|anh|co|minh|giup|gium|dum))?( cho (em|chi|tui|toi|anh|co))? (khi|neu|moi khi|he) (co )?(khoan|tien)"
              r"|(khoan|tien)[a-z0-9 ]{0,30}\b(tro len|tren)\b[a-z0-9 ]{0,20}\bbao\b(?! nhieu)|thong bao (khi|moi khi) co (khoan|tien)"
              # "báo tiền vào khi có khoản từ 50 ngàn", "có khoản nào từ 500k thì báo chị", "khi nào có tiền vào trên 1 triệu thì nhắn chị"
              r"|\bbao (tien|khoan)( vao| ve)? (khi|neu|moi khi) (co )?(khoan|tien)"
              r"|\b(co|khi co|neu co|khi nao co) (khoan|tien)[a-z0-9 ]{0,40}\bthi (bao|nhan|nhan tin)\b(?! nhieu)")
# Việc cụ thể cần hướng dẫn dù không có chữ "làm sao" ("mất điện thoại rồi em ơi")
RE_VIEC_HUONG_DAN = (r"mat (dien thoai|dt|the)|khoa (the|app|tai khoan)|loa (bao|thong bao) tien|\bma qr\b|\bin qr\b|chuyen nham|bi lua"
                     r"|quen mat khau|doi (so )?dien thoai|nop tien mat|nap tien mat|doi ten tai khoan|thau chi|huy lien ket"
                     r"|so tong dai|gio lam viec|may gio (mo cua|lam viec|dong cua)|sao ke")
DIEM_HUONG_DAN = 0.24  # điểm khớp tối thiểu với một chủ đề trong sổ tay (dich_vu.py) để coi là xin hướng dẫn


def doc_ky_han(t: str):
    m = re.search(r"(\d+)\s*thang", t)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d+)\s*nam\b", t)
    return int(m.group(1)) * 12 if m else None


def la_xin_huong_dan(cau: str, t: str, t_loc: str) -> bool:
    """Hỏi CÁCH làm một dịch vụ có trong sổ tay (chỉ hướng dẫn, trợ lý không làm thay)."""
    from an_toan import la_hoi_huong_dan
    if not (la_hoi_huong_dan(t_loc) or re.search(RE_VIEC_HUONG_DAN, t)):
        return False
    from dich_vu import so_tay
    return bool(so_tay().tim(cau, k=1, nguong=DIEM_HUONG_DAN))


def phan_tich(cau: str):
    from an_toan import QT_CHUYEN, QT_NHAC, chuan_hoa_loc, la_cau_hoi_phi, la_hoi_huong_dan, la_hoi_tien_vao
    t = bo_dau(cau)
    t_loc = chuan_hoa_loc(cau)
    t_toi = _bo_dau_giu(cau, {"tôi": "toi1"})  # "tới" (tiền tới chưa) ≠ "tôi"
    ds = []
    if (QT_CHUYEN.search(t_loc) and not QT_NHAC.search(t_loc) and not la_cau_hoi_phi(t_loc) and not la_hoi_tien_vao(t_loc)
            and not la_hoi_huong_dan(t_loc)):
        return _kq([("chuyen_tien", {})])
    if re.search(r"vi sao|tai sao|sao lai goi y|sao .{0,12}goi y", t):
        return _kq([("vi_sao_goi_y", {})])
    if re.search(RE_MENU, t):
        return _kq([("menu", {})])
    if re.search(RE_TAT_BAO, t):
        return _kq([("bao_tien_vao", {"nguong": None, "tat": True})])
    if re.search(RE_BAT_BAO, t):
        return _kq([("bao_tien_vao", {"nguong": doc_so_tien(t), "tat": False})])
    if la_xin_huong_dan(cau, t, t_loc):
        return _kq([("huong_dan", {"cau_hoi": cau})])
    kq_no = _so_no(cau, t)
    if kq_no:
        return kq_no
    if re.search(r"\btet\b", t) and re.search(r"nam (ngoai|roi|truoc|qua)|giap tet|chuan bi|hang tet|nhap hang|mua tet|ban tet|dip tet"
                                              r"|tet nay|tet nam nay|sap tet|truoc tet|con (bao nhieu|may) ngay", t):
        return _kq([("mua_tet", {})])
    if re.search(r"vay (duoc|toi da|bao nhieu duoc)|han muc|duyet|du dieu kien vay|cho (toi|tui|chi|em) vay|(muon|can|xin) vay|vay them", t):
        return _kq([("han_muc_vay", {})])
    if re.search(r"hen can bo|gap can bo|can bo tin dung|\bcan bo\b|\b(hen|goi|gap)\b.{0,20}\btin dung\b", t):
        return _kq([("hen_can_bo", {})])
    if re.search(r"may (cai )?nhac|bao nhieu (cai )?nhac|nhac (gi|nao)|lich nhac|xem (cac )?nhac|nhung (cai )?nhac", t) and not re.search(RE_HUY_NHAC, t):
        return _kq([("xem_nhac", {})])
    t_gio = chuan_hoa_gio(cau)
    if (re.search(r"\bnhac\b", t) and re.search(r"hoat dong|(dung|xai|su dung|dat|cai)( loi nhac| nhac)? (nhu|the|ra) (nao|sao)|lam sao|cach (dung|dat|xai)|(dung|xai|su dung) (sao|the nao)"
                                                r"|\bla gi\b|(nhu|the) nao|ra sao", t) and not doc_gio(t_gio) and not doc_ngay(chuan_hoa_ngay(cau))):
        return _kq([("cach_dung_nhac", {})])  # hỏi CÁCH dùng lời nhắc, không phải đặt nhắc
    if re.search(r"\bnhac\b", t):
        if re.search(RE_HUY_NHAC, t):
            return _kq([("huy_nhac", {})])
        viec = re.sub(r"^.*?\bnhắc\b\s*(lại\s+)?(tui|tôi|tao|chị|em|anh|cô|mình|giúp|dùm|giùm)?\s*(giúp|dùm|giùm)?\s*", "", cau,
                      flags=re.I).strip(" ?.!")
        viec = re.sub(r"\s*(vào |lúc |sau |trong )?(\d{1,2}:\d{2}|\d+\s*(phút|tiếng|giờ|h|p)(\d{1,2})?\b(\s*(rưỡi|\d+))?(\s*(nữa|sau|tới))?)"
                      r"(\s*(sáng|trưa|chiều|tối|đêm)(\s*(nay|mai))?)?", " ", viec, flags=re.I).strip(" ,.?!")
        viec = re.sub(r"\b(sáng|trưa|chiều|tối) (nay|mai)\b", " ", viec, flags=re.I).strip(" ,.?!")
        viec = re.sub(r"\s{2,}", " ", viec)
        viec = re.sub(r"\s*\d+[\d.,]*\s*(k|ngàn|nghìn|ngan|triệu|trieu|tr|củ|xị|lít|chai)\b.*$", "", viec, flags=re.I).strip() or viec
        viec = re.sub(r"^(ngày mai|ngày mốt|sáng mai|chiều mai|tối mai|mai|mốt|hôm nay|tối nay)\s+", "", viec, flags=re.I) or viec
        gio = doc_gio(t_gio)
        ngay = doc_ngay(chuan_hoa_ngay(cau))
        if not ngay and gio and ("gio" in gio or "buoi" in gio) and re.search(r"\b(nay|hom nay)\b", t):
            ngay = {"kieu": "tuong_doi", "so_ngay": 0}  # "tối nay", "3 giờ chiều nay": đúng hôm nay (giờ đã qua thì hỏi lại)
        return _kq([("dat_nhac", {"ngay": ngay, "gio": gio, "so_tien": doc_so_tien(t), "nguoi_nhan": doc_nguoi_nhan(cau),
                                  "viec": viec or "việc đã hẹn"})])
    if re.search(r"lich nhac|nhac gi|nhac nao", t):
        return _kq([("xem_nhac", {})])
    if re.search(r"\b(nhan vien|nguoi that|tong dai|khieu nai|tra soat|goi lai)\b", t):
        return _kq([("gap_nhan_vien", {})])
    if re.search(r"\bthue\b", t) and not re.search(r"tien vao|nguong|ban duoc|tong", t):
        return _kq([("tu_van_thue", {})])
    if re.search(r"tiet kiem|lai suat (tien )?gui|gui (tien )?(co )?lai|gui ky han", t):
        return _kq([("lai_suat_tiet_kiem", {"so_tien": doc_so_tien(t), "ky_han_thang": doc_ky_han(t)})])
    if re.search(r"tra no|khoan vay|du no|con no|lai suat|ky tra|han tra|tra (tre|cham)|qua han|tra truoc|truoc han|tat toan"
                 r"|\btre \d+ ngay|tre han|\bky (nay|toi)\b|tra (cho )?ngan hang|tien vay", t):
        if re.search(r"(tra|ky|han)[a-z ]{0,20}(bao nhieu|nhieu|ngay may|khi nao|luc nao)|thang nay tra|ky toi|ky nay", t):
            ds.append(("khoan_vay", {"hoi": "ky_tra_toi", "so_ngay_tre": None}))
        if re.search(r"\b(tre|cham)\b|qua han", t):  # \b: không khớp nhầm "trên", "trễ" đã bỏ dấu là "tre"
            m = re.search(r"(\d+)\s*ngay", t)
            ds.append(("khoan_vay", {"hoi": "tre_han", "so_ngay_tre": int(m.group(1)) if m else None}))
        if re.search(r"tra (no )?truoc|truoc han|tat toan", t):
            ds.append(("khoan_vay", {"hoi": "tra_truoc_han", "so_ngay_tre": None}))
        if re.search(r"du no|con no", t):
            ds.append(("khoan_vay", {"hoi": "du_no", "so_ngay_tre": None}))
        if re.search(r"lai suat", t):
            ds.append(("khoan_vay", {"hoi": "lai_suat", "so_ngay_tre": None}))
        if ds:
            return _kq(ds[:3])
    if re.search(r"\bphi\b|dieu khoan|chu nhat thi sao", t):
        return _kq([("dieu_khoan_phi", {"cau_hoi": cau})])
    moc_hoi = doc_moc_hoi(t)
    tl = unicodedata.normalize("NFC", str(cau).lower())
    if re.search(r"loi nhuan|loi lo|\bloi\b.{0,15}(bao nhieu|nhieu|duoc|khong|chua)|\blai\b (duoc )?(bao nhieu|nhieu)|lam ra (duoc )?(bao nhieu|nhieu)"
                 r"|du ra|\blo hay loi|\bloi hay lo|bi lo|thu chi|thu va chi|thu tru chi|tru chi phi|\bdong tien\b|tien vao tien ra", t):
        hoi = "loi_nhuan" if re.search(r"loi|\blai\b|\blo\b|lam ra|du ra", t) else "thu_chi"
        return _kq([("dong_tien", {"ky": doc_ky_ro(t) or "thang_nay", "moc_hoi": moc_hoi, "hoi_dong_tien": hoi})])
    loai_chi = None
    for k, p in [("dien", r"tien dien"), ("nuoc", r"tien nuoc"), ("mat_bang", r"mat bang|thue (sap|quan|nha|cho)|tien (thue|sap)\b"),
                 ("nhap_hang", r"tra moi|tien moi|moi hang|nhap hang|lay hang|tien hang"), ("rut_tien_mat", r"rut (tien|bao nhieu)|tien mat rut"),
                 ("lai_vay", r"(tien )?lai vay")]:
        if re.search(p, t):
            loai_chi = k
            break
    if (loai_chi and not doc_so_tien(t) and (re.search(r"bao nhieu|nhieu|het|tra chua|chua|may lan|la bao|tong", t)
                                             or doc_ky_ro(t) or moc_hoi or len(t.split()) <= 6)) or re.search(
            r"tien ra|chi phi|chi tieu|khoan chi", t) or re.search(r"(?<!\w)(chi|xài|tiêu)(?!\w).{0,20}(bao nhiêu|nhiêu|hết)", tl):
        return _kq([("dong_tien", {"ky": doc_ky_ro(t) or "thang_nay", "moc_hoi": moc_hoi, "hoi_dong_tien": "chi", "loai_chi": loai_chi})])
    if re.search(r"khach quen|khach ruot|khach (nao|ai) (mua|chuyen|ck|lay|ghe|tra)|ai (mua|chuyen|ck|lay) (nhieu|nhat)|(mua|chuyen|ck) nhieu nhat"
                 r"|khach quay lai|khach moi|bao nhieu (nguoi|khach) (chuyen|mua|ck)|may (nguoi|khach) (chuyen|mua|ck)", t):
        return _kq([("khach_quen", {"ky": doc_ky_ro(t) or "thang_nay", "moc_hoi": moc_hoi})])
    so = doc_so_tien(t)
    hoi_thue = bool(re.search(r"\bthue\b", t))
    hoi_dt = bool(re.search(r"doanh (thu|so)", t))
    m_sv = re.search(RE_SO_VOI, t)
    ky_ngam = bool(m_sv and not _doc_ky_mot(t[:m_sv.start()]) and not moc_hoi)  # "so với cả ngày hôm qua thì sao": kỳ hỏi nằm ở câu trước
    if not so and re.search(r"ban duoc|tien vao duoc|tong ket|thu duoc|doanh so|doanh thu|(nam|tuan|thang|quy) (nay|truoc|ngoai|roi).*(duoc|bao nhieu|nhieu)"
                            r"|gio dong|dong khach|khach dong|ban (hon|it hon|nhieu hon|kem|thua)"
                            r"|so (voi|vs|sanh voi) (ca )?(ngay )?(hom qua|hom kia|tuan truoc|thang truoc|quy truoc|nam ngoai|nam truoc|nam roi|nam qua|nam)", t):
        return _kq([("tong_ket", {"ky": "hom_nay" if ky_ngam else doc_ky(t), "ky_ngam": ky_ngam, "hoi_thue": hoi_thue,
                                  "moc_hoi": moc_hoi, "hoi_doanh_thu": hoi_dt})])
    if re.search(r"\b(vao|vo|ve|toi)\b.*\b(chua|khong|ko|hong)\b|co (ai|khoan|nguoi).*(chuyen|gui|vao|vo)|khoan .* (vao|vo)"
                 r"|\bai (vua |moi |da )?(chuyen|gui|ck|ban)\b", t_toi) or (
            so and re.search(r"\b(vao|vo|ve|chua)\b", t)):
        return _kq([("tra_tien_vao", {"so_tien": so, "khung": doc_khung(t)})])
    if re.search(r"ban duoc|duoc (bao nhieu|nhieu|bn)|tong ket|tien vao|thu duoc|doanh so|doanh thu", t):
        return _kq([("tong_ket", {"ky": doc_ky(t), "hoi_thue": hoi_thue, "moc_hoi": moc_hoi, "hoi_doanh_thu": hoi_dt})])
    if re.search(r"\b(chao|cam on|thanks|alo)\b", t):
        return _kq([("chao_hoi", {})])
    if re.search(r"gia vang|vang|co phieu|chung khoan|thoi tiet|bao hiem|bitcoin|tien ao|ty gia|do la|ngoai te|so sach|xo so|gia xang", t):
        return _kq([("ngoai_pham_vi", {})])
    return dict(y_dinh=[{"loai": "khong_ro", "tham_so": {}}], do_tin_cay=0.3, hoi_lai=None)


def _so_no(cau: str, t: str):
    """Sổ nợ khách (khách nợ chủ hộ). Tên người phải đứng TRƯỚC chữ "nợ"/"trả" ("chị Ba nợ 200 ngàn", "chị Ba trả rồi"), để
    "tui nợ anh Ba 2 triệu" (chủ hộ nợ mối) hay "trả nợ ngân hàng" không bị hiểu nhầm."""
    from dong_tien import doc_ten_nguoi
    if re.search(r"\bso no\b|\bai (con |dang )?(no|thieu|chua tra)\b|\b(khach|nguoi) (nao )?(con |dang )?(no|thieu)\b|\bxem (lai )?(so )?no\b"
                 r"|danh sach no\b|bao nhieu (nguoi|khach) no\b|\bai mua chiu|\bai ghi no\b", t):
        return _kq([("xem_no", {})])
    ten = doc_ten_nguoi(cau)
    sau = t
    if ten:
        i = t.find(bo_dau(ten).lower())
        sau = t[i + len(ten):] if i >= 0 else t
    so = doc_so_tien(t)
    # khách TRẢ LẠI HÀNG (không phải trả nợ): phải có chữ "hàng"/"đồ"/"món" hoặc "hoàn tiền" – "chị Ba trả 100 ngàn" vẫn là trả nợ
    if (re.search(r"\btra (lai )?(\d+ )?(hang|do|mon|cai|phan|bich|hop)\b|\bhang (bi )?(khach )?tra lai\b|\bdoi tra\b|\b(hoan|tra lai) (tien|lai tien)\b.{0,25}"
                  r"\b(tra hang|tra lai|loi|hu|hong|khong vua|doi)\b|\bkhach tra (lai )?hang\b", t)
            and not re.search(r"\b(chinh sach|quy dinh|cach|the nao|nhu nao|ra sao|co duoc|co mat)\b", t)):
        return _kq([("tra_hang", {"ten": ten, "so_tien": so})])
    # soạn tin NHẮC KHÁCH TRẢ NỢ (kèm mã QR): "nhắc anh Tư trả nợ", "đòi nợ chị Ba", "soạn tin đòi nợ". Có giờ/ngày → là lời nhắc.
    if (re.search(r"\b(nhac|doi)\s+(chi|anh|co|chu|bac|ba|ong|di|em|cau|mo|thim|o)\s+\w+\s+(tra|tra no|tra tien|no)\b"
                  r"|\bdoi no\b|\b(soan|gui|nhan|lam) tin (nhac|doi)( tra)? no\b|\bma qr (tra|doi) no\b|\bqr (de |cho )?(khach )?tra no\b", t)
            and not re.search(r"\b(mai|mot|thu (hai|ba|tu|nam|sau|bay)|chu nhat|\d+ ?(gio|phut)|sang mai|chieu nay|toi nay|ram|mung)\b", t)
            and not re.search(r"\b(tui|toi|tao|minh|em) tra\b", t)):
        return _kq([("nhac_no", {"ten": ten})])
    if re.search(r"gach no|xoa no|tra (het )?no (roi|xong)", t) or (
            ten and re.search(r"^\s*(da |moi |vua )?(tra|dua|gui|chuyen tra)\b.{0,25}", sau)
            and re.search(r"roi|het|xong|\bdu\b|\bno\b|\d", sau) and not re.search(r"(vao|vo|toi|ve) chua|\bnhac\b|co chua", t)):
        return _kq([("gach_no", {"ten": ten, "so_tien": so})])
    if ten and not so and re.search(r"^\s*(con |dang )?(no|thieu)\b", sau) and re.search(r"bao nhieu|\bkhong\b|\bchua\b|\bko\b|\bhong\b|\?|nhieu", sau):
        return _kq([("xem_no", {"ten": ten})])  # "chị Ba còn nợ bao nhiêu", "anh Tư còn nợ không"
    if (re.search(r"\bghi no\b|\bghi so\b|mua chiu|lay chiu|an chiu|\bghi\b.{0,30}\bno\b", t) and not re.search(r"no xau|tin dung|cic", t)) or (
            ten and re.search(r"^\s*(con |moi |vua )?(no|thieu|mua chiu|lay chiu|mua thieu|lay thieu)\b", sau)):  # thiếu số tiền → trợ lý hỏi lại
        ghi_chu = None
        m = re.search(r"(?:tiền|tien)\s+(.{3,40})$", cau)
        if m:
            ghi_chu = m.group(1).strip(" .!?")
        return _kq([("ghi_no", {"ten": ten, "so_tien": so, "ghi_chu": ghi_chu})])
    return None


def _kq(ds):
    return dict(y_dinh=[{"loai": l, "tham_so": p} for l, p in ds], do_tin_cay=0.8, hoi_lai=None)
