"""PHẦN THÊM NGÀY 26/12/2026 cho kênh Zalo – sau khi đóng vai chủ quán bún dùng thử bot và hỏi ý các chuyên gia.

KenhZalo kế thừa lớp ThemMoi; mỗi tin của khách đã liên kết đi qua _phan_them() trước các lệnh cũ. Tắt cả gói: đặt XI_MI_TIN_GON=0.

1. CHỐT SỔ: "chốt" → tiền chuyển khoản hôm nay → hỏi tiền mặt → MỘT con số, còn cách mốc 1 tỷ bao nhiêu, và hỏi khoản chưa chắc.
2. Nhắn mỗi số tiền ("hai triệu") thì hỏi lại là tiền gì, không trả lời "em không chuyển tiền được".
3. Hỏi đáp về chính Xì Mi (hoi_dap.py): phí, lừa đảo, có báo thuế không, ai coi được, nối được ngân hàng nào…
4. Ghi tiền chợ ("trả tiền thịt 1tr8") và "hôm nay lời bao nhiêu".
5. Mời người nhà coi chung sổ bằng mã dùng một lần.
6. Xuất sổ ra Excel theo mẫu S1a-HKD, trên 1 tỷ thì S2a-HKD (xuat_so.py), gửi thẳng tệp qua Zalo.
7. Gõ tắt ("hnay", "dc", "bn", "tm") được đổi ra chữ đủ trước khi hiểu.
8. Ghi NHIỀU khoản từ một câu nói (ghi_nhieu.py): "tiền mặt hai triệu ba, trả tiền thịt một triệu tám, chú Bảy còn thiếu 135".
"""
import os
import re
import sys
import unicodedata
from datetime import date, datetime, timedelta
from datetime import time as dtime

import cau_hinh_thue as ct
import doan_loai as dl
import ghi_nhieu as gn
import hoi_dap as hd
import lien_ket as lk
import nghiep_vu as nv
import tach_bach as tb
import thue_ho as th
import xuat_so as xs
from ho_moi import HoMoi, _RE_LAY_THIEU
from du_lieu import HO_MAU
from tri_thuc import bo_dau
from y_dinh_du_phong import doc_so_tien, phan_tich

_chu_ra_so = gn.chuan_so_noi  # hiểu thêm số nói kiểu chợ: "triệu tám", "hai trăm rưỡi", "ba chục"


TEN_NGANH_GON = {"an_uong": "Dịch vụ ăn uống", "hang_hoa": "Bán hàng hóa", "dich_vu": "Dịch vụ"}
HAN_MA_NGUOI_NHA = 24 * 3600  # mã mời người nhà: dùng một lần, chủ hộ được báo ngay khi có người vào và gỡ được
GIO_KHUYA = 4  # trước 4 giờ sáng: "chốt" là chốt cho ngày vừa bán


def _hoa(s):
    return s[:1].upper() + s[1:] if s else s


# ------------------------------------------------------------------ gõ tắt
_VIET_TAT = [(re.compile(m, re.I), t) for m, t in (
    (r"\b(?:h\.?nay|hnay|hn|hum nay|hôm nay nay)\b", "hôm nay"), (r"\bhqua\b", "hôm qua"), (r"\b(?:dc|đc|đươc)\b", "được"),
    (r"\b(?:bn|bnh|bnhiu|bnhiêu|bnhieu|bao nhiu)\b", "bao nhiêu"), (r"\bnhiu\b", "nhiêu"), (r"\b(?:tmat|tm)\b", "tiền mặt"),
    (r"\bthu mặt\b", "thu tiền mặt"), (r"\b(?:ko|hok|hông|hổng|hem)\b", "không"), (r"(?<!\d)(?<!\d )\bk\b", "không"),
    (r"\b(?:rùi|òi)\b", "rồi"), (r"(?<=\s)r(?=\s|$)", "rồi"), (r"(?<=\s)e(?=\s|$)", "em"),
    (r"\b(?:bữa|bửa|bua|hum) (?:kia|kìa)\b", "hôm kia"), (r"\b(?:bữa|bửa|bua) qua\b", "hôm qua"), (r"\b(?:bữa|bửa|bua) nay\b", "hôm nay"), (r"\bcn\b", "chủ nhật"),
    (r"\b(?:t|thứ |thu )2\b(?!\s*(?:tr|k|ng|đ))", "thứ hai"), (r"\b(?:t|thứ |thu )3\b(?!\s*(?:tr|k|ng|đ))", "thứ ba"), (r"\b(?:t|thứ |thu )4\b(?!\s*(?:tr|k|ng|đ))", "thứ tư"),
    (r"\b(?:t|thứ |thu )5\b(?!\s*(?:tr|k|ng|đ))", "thứ năm"), (r"\b(?:t|thứ |thu )6\b(?!\s*(?:tr|k|ng|đ))", "thứ sáu"), (r"\b(?:t|thứ |thu )7\b(?!\s*(?:tr|k|ng|đ))", "thứ bảy"))]


def chuan_viet_tat(cau):
    """Đổi chữ gõ tắt hay gặp ra chữ đủ. Lệnh bắt đầu bằng "/" giữ nguyên."""
    s = unicodedata.normalize("NFC", str(cau or ""))
    if s.strip().startswith("/"):
        return s
    for mau, thay in _VIET_TAT:
        s = mau.sub(thay, s)
    s = re.sub(r"^\s*nay\b", "hôm nay", s, flags=re.I)
    m = re.match(r"^\s*tổng(?: cộng| tiền)?(?: bán)?(?: được)? (hôm nay|hôm qua|tuần này|tháng này)\s*[?.!]*$", s, re.I)
    return f"{m.group(1)} bán được bao nhiêu" if m else s


# ------------------------------------------------------------------ số tiền trơ trọi: "hai triệu", "2tr", "500 ngàn"
_DON_VI_CHU = {"ty", "trieu", "tr", "cu", "chai", "k", "ngan", "nghin", "ng", "xi", "lit", "tram", "ruoi", "dong", "d", "vnd"}
_DONG_Y = re.compile(r"(dung|phai|u|um|uh|ok|oke|chuan|co|ghi di|ghi|xac nhan|dong y)( roi| vay| do| em| a| het| nha| di)*")
_DEM_THEM = {"nha", "nhe", "em", "a", "da", "khoang", "tam", "chung", "duoc", "la", "u", "tien", "mat", "thoi", "do", "co", "hom", "nay", "ban", "roi", "tat", "ca"}


def _tach_chu_so(cau):
    t = _chu_ra_so(bo_dau(str(cau or "")).lower())
    return t, re.sub(r"([a-z])(\d)", r"\1 \2", re.sub(r"(\d)([a-z])", r"\1 \2", t))


def chi_la_so_tien(cau):
    """Cả tin chỉ là một số tiền có đơn vị ("hai triệu", "2tr5", "1.200.000đ") → số đồng, không thì None."""
    t, tach = _tach_chu_so(cau)
    chu = re.findall(r"[a-z]+", tach)
    so = doc_so_tien(t)
    return so if so and so >= 1000 and all(x in _DON_VI_CHU for x in chu) and (chu or so >= 10_000) else None


def tien_mat_tra_loi(cau):
    """Câu trả lời cho "tiền mặt hôm nay được bao nhiêu": số đồng | 0 (không có) | None (không phải câu trả lời)."""
    t, tach = _tach_chu_so(cau)
    gon = " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())
    if re.fullmatch(r"(da |hom nay |nay )*(khong|ko|k|hong|chua|0|zero)( co| ban| thu| gi| dong)*( tien mat| gi| dong nao| het| em| a| nha)*", gon):
        return 0
    chu = re.findall(r"[a-z]+", tach)
    if any(x not in _DON_VI_CHU and x not in _DEM_THEM for x in chu):
        return None
    so = doc_so_tien(t)
    if so is None:
        m = re.search(r"(?<![\d.,])(\d{2,4})(?![\d.,])", t)  # "850" = 850 ngàn, như cách ghi tiền mặt
        so = int(m.group(1)) * 1000 if m else None
    return so if so and 1000 <= so <= 500_000_000 else None


def quy_tac_chac(cau):
    """Câu ngắn, đúng một việc, quy tắc đọc ra đủ tên và số tiền: "cô Tư nợ 200k", "chú Bảy trả nợ rồi", "ai còn nợ tui", "khoản 150 ngàn vô chưa"."""
    t = " ".join(re.sub(r"[^\w\s.,]", " ", bo_dau(str(cau or "")).lower()).split())
    if len(t.split()) > 9 or re.search(r"\b(khong phai|nham|a khong|ma|nhung|hay la|voi|roi con)\b", t):
        return False
    try:
        kq = phan_tich(cau)
    except Exception:  # noqa: BLE001
        return False
    ds = kq.get("y_dinh") or []
    if len(ds) != 1 or kq.get("do_tin_cay", 0) < 0.7 or len(gn.cac_so_tien(cau)) > 1:
        return False
    loai, p = ds[0].get("loai"), ds[0].get("tham_so") or {}
    return bool((loai == "ghi_no" and p.get("ten") and p.get("so_tien")) or (loai == "gach_no" and p.get("ten")) or loai == "xem_no"
                or (loai == "tra_tien_vao" and p.get("so_tien") and re.search(r"\b(vo|vao|toi|ve|nhan)( duoc)? chua\b", t)))


# ------------------------------------------------------------------ tiền chợ, chi phí trả tay
_RE_CHI = re.compile(r"^(?:(?:hom nay|sang nay|chieu nay|toi nay|moi|vua|da|em|toi|tui|chi|co) )*"
                     r"(tra tien (?!no\b|lai\b|hang cho khach)|tra moi |tra cong |mua (?!chiu|thieu|no\b)|dong tien |nap gas|do (?:xang|gas)|di cho|lay hang|nhap hang|dua .{1,24} di cho|chi tien |chi (?=\d)"
                     r"|luong (?:cho )?[a-z]|tra luong |tien (?:dien|nuoc|nha|mat bang|gas|rac|ship|xang|thue nha|thue sap|thue quan|wifi|mang|dien thoai|cho|bun|gao|thit|rau|ca|da|hop|bao bi|tui|cong|ve sinh|sua xe)\b)")
_RE_KHONG_CHI = re.compile(r"\b(nhac|bao nhieu|nhieu|chua|momo mua|khach|ban duoc|no|thieu|tien vao|chuyen|ck)\b")


def doc_khoan_chi(cau):
    """"trả tiền thịt 1tr8", "mua gas 450k", "đưa thằng Tí 200 ngàn đi chợ" → (số đồng, ghi chú) hoặc None."""
    t = " ".join(re.sub(r"[^\w\s.,]", " ", bo_dau(str(cau or "")).lower()).split())
    if not _RE_CHI.match(t) or _RE_KHONG_CHI.search(t):
        return None
    so = doc_so_tien(t)
    if not so and len(gn.cac_so_tien(cau)) == 1:
        so = gn.cac_so_tien(cau)[0][2]  # "mua bún 450" = 450 ngàn
        cau = re.sub(r"\s*\d{2,3}\s*$", "", cau)
    if not so or so < 1000:
        return None
    ghi = re.sub(r"\s*\d[\d.,]*\s*(?:tỷ|triệu|tr|củ|k|ngàn|nghìn|ngan|nghin|trieu|cu|xị|lít|đồng|đ)?\d*(?:\s*(?:trăm|ngàn|nghìn|k|rưỡi))*", " ",
                 unicodedata.normalize("NFC", str(cau)), flags=re.I)
    ghi = re.sub(r"^\s*(?:hôm nay|sáng nay|chiều nay|tối nay|mới|vừa|đã|nay)\s+", "", " ".join(ghi.split()), flags=re.I)
    return so, re.sub(r"^(?:trả|chi)\s+(?=tiền)", "", ghi, flags=re.I).strip(" ,.")[:60]


_RE_NGHI_NAY = re.compile(r"^(?:em oi )?(?P<ngay>hom nay|bua nay|hom qua|bua qua)(?: (?:em|toi|tui|chi|co|anh|quan|tiem|minh))* (?:nghi|dong cua)(?: ban| quan| tiem)?(?: (?:roi|nha|em|a))*$"
                          r"|^nghi ban (?P<ngay2>hom nay|bua nay|hom qua|bua qua)$")
_RE_NO_TRON = re.compile(r"\b(thiếu|nợ)\s+(\d{2,3})(?=\s*(?:nha|nhe|em|ạ|a)?\s*[.!]?\s*$)", re.I)  # "chú Bảy thiếu 135" = 135 ngàn
_RE_BAN_THIEU = re.compile(rf"^\s*(?:bán|cho)\s+(?:thiếu|chịu|nợ)\s+(?:cho\s+)?{gn._TEN}\s+(\S*\d.*)$|^\s*cho\s+{gn._TEN}\s+(?:thiếu|nợ|chịu|mua thiếu)\s+(\S*\d.*)$", re.I)
_RE_MINH_NO = re.compile(rf"^\s*(?:(?:tôi|tui|em|chị|mình|cô)\s+)?(?:còn\s+|đang\s+)?(?:nợ|thiếu)\s+(?:tiền\s+)?{gn._TEN}(?=\s|$)", re.I)  # "nợ chú Bảy 200k": CHỦ QUÁN nợ người ta
_RE_THOI_NH = re.compile(r"^(?:toi |tui |em |chi |co )?(?:muon )?(?:ngung|thoi|bo|tat|go|xoa|khong|dung)(?: (?:cho|khong|xem|doc|noi|xai|ket noi|quyen))* (?:ngan hang|nh) (?P<nh>[abc123])\b")
_RE_SUA_TM = re.compile(r"\b(?:sua|doi|ghi) lai (?:so )?tien mat\b|\bsua (?:so )?tien mat\b|\btien mat (?:hom nay )?(?:la|dung la|moi dung)\b.*\b(?:moi dung|chu khong phai|khong phai)\b|\bsua tien mat\b|^tong (?:cong )?(?:so )?tien mat(?: (?:hom nay|nay|ca ngay))?(?: (?:la|duoc|co))* \d")
_RE_CHOT = re.compile(r"^(?:em |xi mi )?(?:chot|cong so|cong tien|tinh so)(?: so| tien| don| ngay| bu)*(?P<qua> (?:ngay )?(?:hom qua|bua qua|toi qua))?(?: (?:hom nay|bua nay|ngay|ngay hom nay|cuoi ngay))?"
                      r"(?: (?:giup|gium|dum|di|nha|nhe|a|em|chi|anh|co|toi|tui|voi|luon))*(?P<con>.*)$")
_DUOI = r"(?: (?:roi|vay|em|nha|a|ta|ha|the|tong cong|tat ca|het|tien))*$"
_RE_BAN_NGAY = re.compile(r"^(?:em oi |xi mi oi |em |xi mi )?(?P<ngay>hom nay|bua nay|ngay hom nay|sang gio|sang toi gio|tu sang (?:toi|den) gio|nay gio|hom qua|bua qua|ngay hom qua)"
                          r"(?: (?:em|toi|tui|chi|co|anh|chu|quan|tiem|minh|nha|tong|tong cong))* (?:ban|thu|vo|kiem|vao)(?: hang)?(?: duoc)?(?: tong cong| tong)? (?:bao nhieu|nhieu)(?: tien)?" + _DUOI
                          + r"|^(?:ban|thu) (?:duoc )?(?:bao nhieu|nhieu)(?: tien)? (?P<ngay2>hom nay|bua nay|hom qua|bua qua)" + _DUOI)
_RE_TAT_NHAC = re.compile(r"\b(dung|khoi|tat|khong can|bo|ngung|thoi)\b.{0,12}\b(nhac|nhan)\b.{0,14}\b(chot|chot so|toi|moi toi|nua)\b|^tat nhac$")
_RE_BAT_NHAC = re.compile(r"^(?!.*\b(dung|khoi|tat|khong|ngung|thoi)\b).*\b(bat |nho |hay )?nhac\b.{0,14}\bchot\b(?!.*\b(luc|gio|phut|mai|ngay \d)\b)")
_RE_MOI_NHA = re.compile(r"^(?:em )?(?:moi|them|cho) (?:them )?(?:nguoi nha|nguoi coi chung|nguoi phu|con(?: gai| trai)?|chong|vo|chau|ong xa|ba xa|nhan vien)(?: (?:toi|tui|em|chi))?"
                         r"(?: (?:coi|xem|ghi|xai|vao|vo)(?: chung| cung)?)?(?: (?:voi|di|nha|so|so nay|duoc khong))*$")
_RE_AI_COI = re.compile(r"\b(ai|nhung ai|may (nguoi|may|zalo)) (dang )?(coi|xem|vao) (chung|so)\b|\bgo (nguoi|may) (coi chung|khac|cu)\b")
_RE_EXCEL = re.compile(r"\b(excel|xlsx|file so|tep so)\b|\bin (so|ra|ra giay)\b|\b(xuat|tai|gui) (file|tep)\b(?!.*\bsao ke\b)")
_RE_LOI = re.compile(r"\b(loi|lai|lo)\b.{0,14}\b(bao nhieu|nhieu|nhieu tien|khong|duoc)\b|\bcon lai (duoc )?bao nhieu\b")
_RE_XEM_CHI = re.compile(r"\b(xem|hom nay|thang nay) (tien )?(chi|tien cho)\b|\bchi (het )?bao nhieu\b|\bkhoan chi\b")
_RE_NOP_THUE = re.compile(r"\b(nop|khai|bao)\b.*\b(o dau|the nao|lam sao|sao|khi nao|bao gio|ngay nao|giay to|to khai|mau nao|cai gi|gi)\b|\bhan (nop|khai|bao)\b|\b(khi nao|bao gio|ngay nao|o dau)\b.{0,20}\b(nop|khai|bao)\b.*\bthue\b")


_RE_HOI_THUE = re.compile(r"\b(phai|co|bi|can)\b.{0,12}\b(dong|nop|dinh|chiu|tinh) thue\b.{0,14}\b(khong|hong|ko|chua|ha)\b|\b(co|bi) dinh thue\b")
_RE_XEM_SO = re.compile(r"^(?:cho )?(?:chi |toi |tui |em |co )?(?:xem|coi) so(?: sach| cai| ban hang)?(?: thang nay)?(?: (?:voi|di|nha|em))*$")
_RE_SO_NGUOI_KHAC = re.compile(r"\b(?:so|doanh thu|ban duoc|tien ban)\b.{0,16}\b(?:cua|ben|nha|quan|tiem|sap) (?:co|anh|chi|chu|ba|ong|bac|di) ([a-z]+)\b")


def doi_giong(txt):
    """Câu soạn từ bản Vòng 2 (trợ lý của Ngân hàng A) → giọng bên thứ ba."""
    txt = re.sub(r"\*\*app Ngân hàng A\*\*|\bapp Ngân hàng A\b", "**app ngân hàng**", txt)
    return re.sub(r"tổng đài \**1800 0000\**", "tổng đài ngân hàng", txt)


class ThemMoi(HoMoi):
    """Các hàm thêm vào KenhZalo. Dùng lại: self.kn, self.so, self.may_chu, self.gui, self.ai (của KenhZalo)."""

    @property
    def _goc(self):  # tệp kenh_zalo (đang chạy trực tiếp thì là __main__)
        return sys.modules.get("kenh_zalo") or sys.modules["__main__"]

    @staticmethod
    def _xung(p):
        g = HO_MAU[p["ho"]]["goi"] if p.get("ho") else "bạn"
        return g, _hoa(g)

    # ---------------------------------------------------------------- cửa vào: tin của khách ĐÃ liên kết
    @staticmethod
    def viet_lai(cau):
        """"chú Bảy thiếu 135" → "chú Bảy thiếu 135 ngàn" (nói tiền thiếu ở quán không ai nói 135 đồng)."""
        cau = gn.ten_so_ra_chu(cau)  # "chú 7" → "chú Bảy"
        m = re.match(rf"^\s*(?:xóa|bỏ|gạch|xoa|bo|gach)\s+(?:(?:tên|nợ|ten|no)\s+(?:của\s+)?)?{gn._TEN}\s+(?:(?:ra\s+)?khỏi|trong|khoi)\s+(?:sổ|so)(?:\s+(?:nợ|no))?\s*$", cau, re.I)
        if m:  # "xóa cô Tư khỏi sổ nợ" → hỏi trả rồi hay ghi nhầm
            cau = f"{m.group(1)} trả rồi"
        m = _RE_LAY_THIEU.match(cau)  # "chị Mai lấy 5 cây vải thiếu 4 triệu" → "chị Mai nợ 4 triệu"
        if m and len(gn.cac_so_tien(cau)) == 1:
            cau = f"{m.group(1)} nợ {m.group(m.lastindex)}"
        m = _RE_BAN_THIEU.match(cau)  # "bán thiếu cho anh Tư 150k", "cho anh Tư thiếu 150k" → "anh Tư nợ 150k"
        if m:
            cau = f"{m.group(1) or m.group(3)} nợ {m.group(2) or m.group(4)}"
        return _RE_NO_TRON.sub(r"\1 \2 ngàn", cau) if not re.search(r"\b(tô|ly|cái|phần|kg)\b", cau, re.I) else cau

    def _phan_them(self, chat_id, p, cau, t, now):
        """Trả True nếu đã trả lời xong."""
        ma = p["ho"]
        g, G = self._xung(p)
        if p.get("cho_ghi"):
            if self._tra_loi_ghi_nhieu(chat_id, p, cau, t, now):
                return True
        if self._phan_ho_moi(chat_id, p, cau, t, now):  # hộ tự mở sổ, ghi trùng, dán tin ngân hàng, giờ nhắc, số từ đầu năm (ho_moi.py)
            return True
        m = _RE_THOI_NH.match(t)
        if m:
            self._lenh_ngan_hang(chat_id, p, f"thu hồi ngân hàng {m.group('nh').upper()}", f"thu hoi ngan hang {m.group('nh')}", now)
            return True
        m = _RE_NGHI_NAY.match(t)
        if m:
            d = now.date() - timedelta(days="qua" in (m.group("ngay") or m.group("ngay2")).split())
            self.so.dat_nghi_ngay(ma, [d])
            self.gui(chat_id, f"Dạ, em ghi **{d:%d/%m} nghỉ bán**. Hôm đó có bán thì {g} nhắn **tiền mặt ngày {d:%d/%m} 500k**.")
            return True
        if p.get("chot") or not any(p.get(k) for k in ("cho_tach", "cho_sua", "cho_anh", "cho_sk", "kn")):
            if gn.nen_tach(cau, t) and self._ghi_nhieu(chat_id, p, cau, now):
                return True
            if len(gn.cac_so_tien(gn.bo_ngay_gio(cau))) >= 2:
                lnh = self._goc.lenh_xi_mi(t, bo_dau(cau).lower())
                if (lnh and lnh[0] in ("ghi_tien_mat", "ghi_tien_vi") or doc_khoan_chi(cau)) and not _RE_SUA_TM.search(t) and not re.search(r"\bkhong phai\b|\bsua\b|\bnham\b", t):
                    self.gui(chat_id, f"Em thấy **{len(gn.cac_so_tien(gn.bo_ngay_gio(cau)))} số tiền** trong câu này mà chưa chắc số nào là gì, nên em **chưa ghi**. {G} nhắn từng khoản giúp em, ví dụ **tiền mặt 800k**.")
                    return True
        if p.get("chot"):
            if p["chot"].get("hoi_ngay") != now.date().isoformat():
                p["chot"] = None
            else:
                ngay, x = date.fromisoformat(p["chot"]["ngay"]), tien_mat_tra_loi(cau)
                if x is None and p["chot"].get("doan") and re.fullmatch(r"(dung|phai|u|um|uh|ok|oke|chuan)( roi| vay| do| em| a)*", t):
                    x = p["chot"]["doan"]
                if x is not None:
                    self._chot(chat_id, p, now, tien_mat=x, ngay=ngay)
                    return True
                m = re.fullmatch(r"(?:khoang |tam )?(\d{1,2}(?:[.,]\d)?)", str(cau).strip().lower())
                if m and float(m.group(1).replace(",", ".")) <= 50:  # "2" → hỏi lại cho chắc, không tự hiểu là 2 triệu
                    p["chot"]["doan"] = int(round(float(m.group(1).replace(",", ".")) * 1_000_000))
                    self.gui(chat_id, f"Ý {g} là **{nv.tien(p['chot']['doan'])}** tiền mặt phải không? Nhắn **đúng**, hoặc nhắn lại số cho em.")
                    return True
                if t in ("de sau", "bo qua", "thoi", "khong biet", "khong nho", "quen roi"):
                    self._chot(chat_id, p, now, tien_mat=0, chua_ro_tm=True, ngay=ngay)
                    return True
                if not re.search(r"\b(momo|zalopay|vi|no|thieu|tra hang)\b", t):
                    p["chot"] = None  # nhắn câu khác: thôi chờ tiền mặt, trả lời câu đó
        if p.get("cho_so"):
            so, p["cho_so"] = p["cho_so"], None
            if t in ("1", "tien mat"):
                self.so.ghi_tien_mat(ma, now.date(), so)
                self.gui(chat_id, f"💵 Đã ghi **{nv.tien(so)}** tiền mặt hôm nay. Ghi nhầm thì nhắn **xóa tiền mặt vừa ghi**.")
                return True
            if t in ("2", "tien vi", "momo"):
                self.so.ghi_tien_vi(ma, now.date(), so, vi="ví")
                self.gui(chat_id, f"📱 Đã ghi **{nv.tien(so)}** tiền ví hôm nay. Ghi nhầm thì nhắn **xóa tiền ví vừa ghi**.")
                return True
            if t in ("3", "tien chi", "chi"):
                self.so.ghi_tien_mat(ma, now.date(), so, nguon="chi")
                self.gui(chat_id, f"🧺 Đã ghi **chi {nv.tien(so)}** hôm nay. Ghi nhầm thì nhắn **xóa khoản chi vừa ghi**.")
                return True
            if t in ("4", "sua lai") and self.so.tien_mat(ma, now.date(), now.date()):
                self._sua_tien_mat(chat_id, p, now, so)
                return True
            if t in ("0", "khong", "thoi", "khong phai"):
                self.gui(chat_id, "Dạ em không ghi gì.")
                return True
        if p.get("cho_ten_sk"):
            c, p["cho_ten_sk"] = p["cho_ten_sk"], None
            if t in ("1", "phai", "dung", "dung roi", "co", "u", "ok"):
                if self._la_so_rieng(ma):
                    self._nhan_ten_tk(ma, c["s"]["chu_tk"])
                self._sau_khi_doc_sao_ke(chat_id, p, dict(c["s"], chu_tk=""), c["ten_tep"], now)
                return True
            if t in ("0", "2", "khong", "khong phai", "sai"):
                self.gui(chat_id, f"Dạ vậy em không ghi file này. {G} gửi sao kê của tài khoản đứng tên quán nha.")
                return True
        if p.get("cho_go"):
            p["cho_go"] = False
            if t in ("1", "go", "dong y", "co", "ok") and not self._la_may_duoc_moi(chat_id):
                bo = [c for c, h in self.may_chu.tat_ca_lien_ket().items() if h == ma and c != str(chat_id)]
                for c in bo:
                    self.may_chu.huy(c, "Chủ hộ gỡ người coi chung")
                self.gui(chat_id, f"Dạ em đã gỡ **{len(bo)} Zalo**. Từ giờ chỉ còn máy này coi được sổ.")
                return True
        if p.get("cho_goi_lai"):
            p["cho_goi_lai"] = False
            _, sdt = self._goc.tach_sdt(t)
            if sdt:
                return self._ghi_goi_lai(chat_id, p, sdt, now)
        if t.isdigit():
            return False  # số chọn của các câu hỏi khác (khoản chưa rõ, kết nối, ảnh, nút…)

        m = _RE_CHOT.match(t)
        if m and "thang" not in t.split() and "nam" not in t.split():
            con = m.group("con").strip()
            x = tien_mat_tra_loi(con) if con else None
            if not con or x is not None:
                khuya = now.hour < GIO_KHUYA and not re.search(r"\bhom nay\b|\bbua nay\b", t)  # quán dọn hàng sau nửa đêm: chốt cho ngày vừa bán
                self._chot(chat_id, p, now, tien_mat=x, ngay=now.date() - timedelta(days=1) if m.group("qua") or khuya else None, khuya=khuya and not m.group("qua"))
                return True
        m = _RE_BAN_NGAY.match(t)
        if m:
            self._ban_ngay(chat_id, p, now, now.date() - timedelta(days=1) if "qua" in (m.group("ngay") or m.group("ngay2")).split() else now.date())
            return True
        if _RE_TAT_NHAC.search(t):
            p["tt"]["tong_ket_cuoi_ngay"], p["da_moi_tk"] = False, True
            self.gui(chat_id, f"Dạ em không nhắc nữa. Khi cần {g} cứ nhắn **chốt**.")
            return True
        if _RE_BAT_NHAC.search(t):
            p["tt"]["tong_ket_cuoi_ngay"], p["da_moi_tk"] = True, True
            self.gui(chat_id, f"🌙 Dạ, mỗi tối {p.get('gio_nhac') or 18} giờ em nhắc {g} **chốt sổ**. Muốn giờ khác thì nhắn **nhắc chốt lúc 9 giờ tối**.")
            return True
        if t in ("menu day du", "xem het", "tat ca chuc nang"):
            return False  # menu cũ, đủ mọi lệnh
        if t in ("menu", "chuc nang", "huong dan", "tro giup", "giup", "help", "/menu", "goi y"):
            self.gui(chat_id, self._menu_gon(g, G, self._la_so_rieng(ma)))
            return True
        if _RE_MOI_NHA.match(t):
            self._moi_nguoi_nha(chat_id, p)
            return True
        m = _RE_SO_NGUOI_KHAC.search(t)
        if m and m.group(1) != bo_dau(HO_MAU[ma]["ten"]).lower().split()[-1] and m.group(1) not in ("nay", "em", "minh", "oi", "a") and "no" not in t.split():
            self.gui(chat_id, f"Dạ em chỉ giữ sổ của **quán {g}**. Em không xem được sổ của người khác, và cũng không cho người khác xem sổ của {g}.")
            return True
        if _RE_XEM_SO.match(t):
            return self._lenh_xi_mi(chat_id, p, "sổ doanh thu", "so doanh thu", now)
        if _RE_AI_COI.search(t):
            self._ai_dang_coi(chat_id, p)
            return True
        if _RE_EXCEL.search(t) and not re.search(r"\b(gui|doc|nhan) (file|sao ke)\b.*\b(duoc khong|the nao|cach)\b", t) and "sao ke" not in t:
            m = re.search(r"\bthang (\d{1,2})(?: (?:nam )?(\d{4}))?\b", t)
            nam = re.search(r"\bnam (\d{4})\b", t)
            nam = int(nam.group(1)) if nam else int(m.group(2)) if m and m.group(2) else "truoc" if re.search(r"\bnam (ngoai|truoc|roi)\b", t) else None
            ky = int(m.group(1)) if m and 1 <= int(m.group(1)) <= 12 else "thang_truoc" if re.search(r"thang (truoc|roi)", t) else \
                "ca_nam" if nam or re.search(r"\bca nam\b|\bnam nay\b", t) or "thang nay" not in t else None
            self._xuat_excel(chat_id, p, now, ky, nam)
            return True
        if re.search(r"\b(xoa|huy|bo)\b.*\bkhoan chi\b|\bghi nham (khoan )?chi\b", t):
            m = self.so.xoa_tien_mat_cuoi(ma, nguon="chi")
            self.gui(chat_id, f"Dạ em đã xóa khoản chi **{nv.tien(m['so_tien'])}**" + (f" ({m['ghi_chu']})" if m.get("ghi_chu") else "") + "." if m
                     else f"Dạ {g} chưa ghi khoản chi nào.")
            return True
        m = _RE_MINH_NO.match(cau)
        if m and gn.cac_so_tien(cau) and not re.search(r"\b(nhac|bao nhieu|chua|khong)\b", t):
            ten, so = m.group(1), gn.cac_so_tien(cau)[0][2]
            self.gui(chat_id, f"Nghe như **{g} đang nợ {ten} {nv.tien(so)}** phải không? Sổ nợ của em chỉ ghi khách nợ {g}.\n• {G} nợ {ten}: nhắn **thứ Sáu nhắc trả {ten} "
                              f"{nv.so(so // 1000)}k**, em nhắc ngày trả.\n• {ten[:1].upper() + ten[1:]} nợ {g}: nhắn **{ten} nợ {nv.so(so // 1000)}k**.")
            return True
        if _RE_SUA_TM.search(t):
            so = doc_so_tien(_chu_ra_so(bo_dau(cau).lower()))
            if so and 1000 <= so <= 500_000_000:
                self._sua_tien_mat(chat_id, p, now, so)
            else:
                self.gui(chat_id, f"Dạ {g} nhắn kèm số đúng, ví dụ **sửa tiền mặt 1tr8**.")
            return True
        chi = doc_khoan_chi(cau)
        if chi:
            so, ghi = chi
            self.so.ghi_tien_mat(ma, now.date(), so, ghi_chu=ghi, nguon="chi")
            tong = sum(int(m["so_tien"]) for m in self.so.ghi_tay(ma, now.date(), now.date(), nguon="chi"))
            self.gui(chat_id, f"🧺 Đã ghi **chi {nv.tien(so)}**" + (f" ({ghi})" if ghi else "") + f". Hôm nay chi **{nv.tien(tong)}**.\n"
                              "_Em chỉ ghi sổ, không chuyển tiền. Ghi nhầm thì nhắn **xóa khoản chi vừa ghi**._")
            return True
        if (_RE_LOI.search(t) and re.search(r"\b(hom nay|bua nay|ngay)\b", t)) or (_RE_XEM_CHI.search(t) and not re.search(r"\bthang\b", t)):
            if self._loi_hom_nay(chat_id, p, now):
                return True
        if self._hoi_dap(chat_id, p, cau, t, now):
            return True
        if _RE_HOI_THUE.search(t):
            return self._lenh_xi_mi(chat_id, p, "thuế năm nay", "thue nam nay", now)
        so = chi_la_so_tien(cau) or self._ban_tron(cau)
        if so and not any(p.get(k) for k in ("cho_tach", "cho_sua", "cho_anh", "cho_sk", "kn")) and not self._goc.chon_nut(cau, p.get("nut_cho") or []):
            self._hoi_tien_gi(chat_id, p, so, now)
            return True
        return False

    def _hoi_tien_gi(self, chat_id, p, so, now, dau=""):
        g, G = self._xung(p)
        p["nut_cho"], p["cho_so"] = [], so
        da = sum(int(x["so_tien"]) for x in self.so.tien_mat(p["ho"], now.date(), now.date()))
        self.gui(chat_id, dau + f"**{nv.tien(so)}** là tiền gì vậy {g}?\n1 – Tiền mặt bán {'thêm ' if da else ''}hôm nay\n2 – Tiền khách trả vào ví (MoMo…)\n3 – Tiền {g} chi ra"
                          + (f"\n4 – Sửa lại tiền mặt hôm nay (đang ghi {nv.tien(da)})" if da else "") + "\n0 – Không ghi")

    # ---------------------------------------------------------------- ghi nhiều khoản từ một câu nói
    def _ghi_nhieu(self, chat_id, p, cau, now):
        """Tách câu kể nhiều khoản, đọc lại để chủ hộ nhắn "đúng" một lần. Trả False nếu không tách được (để cách hiểu cũ lo)."""
        g, G = self._xung(p)
        ds, nguon = gn.tach_bang_quy_tac(cau, dau_chot=bool(p.get("chot"))), "quy tắc"
        if ds is None and self.dung_ai and self._con_luot_ai(chat_id, now):
            ds, nguon = gn.tach_bang_ai(cau, self.ai), "AI"
            self.so.them_luot_ai(chat_id, now.date())
        if not ds or all(x["loai"] == "khong_ro" for x in ds):
            return False
        ngay = now.date() - timedelta(days=1) if re.match(r"^(ngay )?(hom qua|bua qua)\b", bo_dau(cau).lower().strip()) else now.date()
        if p.get("chot"):
            ngay = date.fromisoformat(p["chot"]["ngay"])
        for x in ds:
            if x["loai"] == "chuyen_khoan" and self.kn.da_ket_noi(p["ho"]):
                x["tu_thay"] = True  # ngân hàng đang nối: tiền chuyển khoản em tự cộng, ghi thêm là cộng hai lần
        p["cho_ghi"] = dict(ds=ds, ngay=ngay.isoformat(), hoi_ngay=now.date().isoformat(), chot=bool(p.get("chot")), nguon=nguon)
        p["chot"], p["nut_cho"] = None, []
        self._doc_lai_nhieu(chat_id, p, now)
        return True

    def _doc_lai_nhieu(self, chat_id, p, now, dau=""):
        g, G = self._xung(p)
        c = p["cho_ghi"]
        ngay = date.fromisoformat(c["ngay"])
        dong = "\n".join(f"{i}. {gn.dong(x, nv.tien)}" for i, x in enumerate(c["ds"], 1))
        la = [i for i, x in enumerate(c["ds"], 1) if x["loai"] == "khong_ro"]
        self.gui(chat_id, dau + f"📝 Em nghe được **{len(c['ds'])} khoản** {'hôm nay' if ngay == now.date() else f'ngày {ngay:%d/%m}'}:\n{dong}\n\n"
                          + (f"Khoản ❓ là tiền gì thì {g} nhắn **{la[0]} là tiền mặt**, hoặc **{la[0]} là tiền chi**, **{la[0]} là chuyển khoản**.\n" if la else "") +
                          f"Đúng hết thì {g} nhắn **đúng**. Sai khoản nào thì nhắn **bỏ {len(c['ds'])}** hoặc **sửa 1 thành 500k**.")

    def _tra_loi_ghi_nhieu(self, chat_id, p, cau, t, now):
        c, ma = p["cho_ghi"], p["ho"]
        g, G = self._xung(p)
        if c["hoi_ngay"] != now.date().isoformat():
            p["cho_ghi"] = None
            return False
        m = re.fullmatch(r"(?:bo|xoa|sai)(?: khoan| dong| so| cai)? (\d)", t)
        if m and 1 <= int(m.group(1)) <= len(c["ds"]):
            c["ds"].pop(int(m.group(1)) - 1)
            if c["ds"]:
                self._doc_lai_nhieu(chat_id, p, now, "Dạ, em bỏ ra rồi.\n")
            else:
                p["cho_ghi"] = None
                self.gui(chat_id, "Dạ em bỏ hết, không ghi gì.")
            return True
        m = re.match(r"^(?:sua |doi )?(?:khoan |dong |so )?(\d) (?:thanh|la|lai|bang) (.+)$", t)
        if m and 1 <= int(m.group(1)) <= len(c["ds"]):
            so = [v for _, _, v in gn.cac_so_tien(cau)][-1:] or [None]
            if so[0]:
                c["ds"][int(m.group(1)) - 1]["so_tien"] = so[0]
                self._doc_lai_nhieu(chat_id, p, now, "Dạ, em sửa rồi.\n")
                return True
            loai = next((v for k, v in (("tien mat", "tien_mat"), ("chuyen khoan", "chuyen_khoan"), ("ck", "chuyen_khoan"), ("momo", "vi"), ("vi", "vi"), ("chi", "chi"), ("tien hang", "chi"), ("tien cho", "chi"))
                         if re.search(rf"\b{k}\b", m.group(2))), None)
            if loai:  # "2 là tiền mặt": nói rõ khoản em chưa hiểu
                x = c["ds"][int(m.group(1)) - 1]
                x["loai"] = loai
                if loai == "chuyen_khoan" and self.kn.da_ket_noi(ma):
                    x["tu_thay"] = True
                self._doc_lai_nhieu(chat_id, p, now, "Dạ, em hiểu rồi.\n")
                return True
        if t in ("khong", "thoi", "huy", "sai", "sai roi", "khong phai", "sai het", "0"):
            p["cho_ghi"] = None
            self.gui(chat_id, f"Dạ em không ghi gì. {G} nói lại giúp em nha.")
            return True
        if not _DONG_Y.fullmatch(t):
            p["cho_ghi"] = None  # nhắn câu khác: bỏ, không ghi gì, và nói rõ để chủ hộ khỏi tưởng đã ghi
            self.gui(chat_id, f"ℹ️ {len(c['ds'])} khoản lúc nãy em **chưa ghi**, vì {g} chưa nhắn **đúng**.")
            return False
        p["cho_ghi"] = None
        ngay, xong, chu_y = date.fromisoformat(c["ngay"]), 0, []
        tl = self.tro_ly(now, ma, khong_doc=True)
        for x in c["ds"]:
            loai, v, ten = x["loai"], int(x["so_tien"]), x.get("ten")
            if loai in ("ban_thieu", "tra_no", "tra_hang") and tl.chan_quyen(ma, "so_no", g, G):
                chu_y.append(f"{ten or 'Khoản trả hàng'}: quyền sổ nợ đang tắt nên em chưa ghi")
                continue
            if loai == "tien_mat":
                self.so.ghi_tien_mat(ma, ngay, v)
            elif loai == "vi":
                self.so.ghi_tien_vi(ma, ngay, v, vi="ví")
            elif loai == "chi":
                self.so.ghi_tien_mat(ma, ngay, v, ghi_chu=x.get("ghi_chu") or "", nguon="chi")
            elif loai == "chuyen_khoan" and not x.get("tu_thay"):
                self.so.ghi_tien_mat(ma, ngay, v, ghi_chu="chuyển khoản, chủ hộ báo", nguon="anh_nh")
            elif loai == "tra_hang":
                self.so.ghi_tra_hang(ma, ngay, v, ten=ten or "")
            elif loai in ("ban_thieu", "tra_no"):
                cu = self._tim_no(tl, ma, p, now, ten)
                if loai == "tra_no" and not cu:
                    chu_y.append(f"**{ten}** chưa có trong sổ nợ nên em chưa gạch")
                    continue
                p["tt"]["no_cho"] = dict(hanh_dong="ghi" if loai == "ban_thieu" else "gach", ten=cu["ten"] if cu else ten, so_tien=min(v, cu["con_lai"]) if loai == "tra_no" else v,
                                         ghi_chu=None, **({"ngay": ngay} if loai == "ban_thieu" else {}))
                tl.xac_nhan_so_no(ma, now, p["tt"])
            else:
                continue
            xong += 1
        them = ("\n⚠️ " + "; ".join(chu_y) + ".") if chu_y else ""
        if c.get("chot") or ngay != now.date():
            if them:
                self.gui(chat_id, f"✅ Đã ghi **{xong} khoản**.{them}")
            self._chot(chat_id, p, now, ngay=ngay)
        else:
            self.gui(chat_id, f"✅ Đã ghi **{xong} khoản** vào sổ hôm nay.{them}\nNhắn **chốt** để xem hôm nay {g} bán được bao nhiêu.")
        return True

    @staticmethod
    def _tim_no(tl, ma, p, now, ten):
        import dong_tien as dtn
        return dtn.tim_no(tl.doc_so_no(ma, p["tt"], now), ten)

    def _sua_tien_mat(self, chat_id, p, now, so):
        """"sửa tiền mặt 1tr8": thay toàn bộ tiền mặt hôm nay bằng số mới."""
        ma, ngay = p["ho"], now.date()
        g, G = self._xung(p)
        cu = self.so.tien_mat(ma, ngay, ngay)
        for m in cu:
            self.so.xoa_muc(ma, m["id"])
        self.so.ghi_tien_mat(ma, ngay, int(so))
        truoc = sum(int(m["so_tien"]) for m in cu)
        self.gui(chat_id, f"✏️ Dạ, tiền mặt hôm nay là **{nv.tien(int(so))}**" + (f" (trước đó ghi {nv.tien(truoc)})" if cu else "") + ". Nhắn **chốt** để xem lại tổng.")

    @staticmethod
    def _ban_tron(cau):
        """"hôm nay bán 3 triệu", "hồi nãy thu được 500 ngàn tiền rau câu nữa" (không nói tiền mặt hay chuyển khoản) → số đồng, để hỏi lại."""
        t = " ".join(re.sub(r"[^\w\s.,]", " ", bo_dau(cau).lower()).split())
        if (re.match(r"^(?:(?:hom nay|bua nay|sang nay|chieu nay|toi nay|hoi nay|luc nay|nay|moi|vua|da|em|toi|tui|chi|co) )*(?:ban|thu)(?: them)?(?: duoc)?(?: them)? \d", _chu_ra_so(t))
                and not re.search(r"\b(chuyen khoan|ck|tien mat|momo|zalopay|vi|bao nhieu|chua|khong|to|ly|phan|khach|nhac)\b", t) and len(gn.cac_so_tien(cau)) == 1):
            return gn.cac_so_tien(cau)[0][2]
        return None

    # ---------------------------------------------------------------- 1. chốt sổ
    def _thieu_nh(self, ma):
        """Câu báo ngân hàng không đọc được ở lần đọc vừa rồi ("" nếu đủ). Số thiếu mà không nói là lỗi nặng nhất với người giữ sổ."""
        ds = self.kn.thieu.get(ma) or []
        if not ds:
            return ""
        ten = " và ".join(f"**{self._goc.ten_nh(x)}**" for x in ds)
        return f"⚠️ {ten} đang nghẽn, em chưa đọc được. Số này **chưa có** tiền vào ở đó, {HO_MAU[ma]['goi']} nhắn lại sau ít phút nha."

    def _tinh_ngay(self, ma, ngay, now):
        """Số của một ngày – CÙNG cách tính với sổ doanh thu và thuế (tach_bach.so_doanh_thu)."""
        gd = self.kn.giao_dich_ho(ma, now)[0]
        x = next(iter(tb.so_doanh_thu(gd, self.so.ghi_tay(ma), ngay, ngay)["dong"]), {})
        v = gd[gd["thoi_gian"].dt.date == ngay] if len(gd) else gd
        ban = v[v["loai"].isin(["ban_hang", "san_tmdt"])] if len(v) else v
        bo = []
        for loai, ten in (("tu_chuyen", "{g} tự chuyển"), ("ca_nhan", "tiền người nhà"), ("thu_no", "khách trả nợ cũ"), ("rut_vi", "rút từ ví về"),
                          ("nop_tm", "nộp tiền mặt vào"), ("giai_ngan", "tiền vay"), ("hoan_tien", "tiền hoàn lại")):
            s = int(v.loc[v["loai"] == loai, "so_tien"].sum()) if len(v) else 0
            if s:
                bo.append((ten, s))
        return dict(x, gd=gd, so_khoan=len(ban), so_nh=int(ban["ngan_hang_nhan"].nunique()) if len(ban) else 0, bo=bo, ck=x.get("ck", 0) + x.get("san", 0),
                    tong=x.get("tong", 0))

    def _ten_nguon(self, ma):
        """Tên các ngân hàng đang được cộng vào sổ: nối Open API, sao kê chủ hộ gửi, ảnh lịch sử chủ hộ gửi."""
        ds = [f"{x['ten']}" for x in self.kn.mo_ta_ket_noi(ma)] + [f"{t.get('ten') or 'Ngân hàng khác'} (sao kê)" for t in self.kn.sao_ke_cua(ma).values()]
        for m in self.so.ghi_tay(ma, nguon="anh_nh"):
            t = str(m.get("dau_vet") or "").split("|")[0].strip()
            ten = ("Ngân hàng " + t.upper() if len(t) <= 4 else t.title()) + " (ảnh)" if t else "ngân hàng khác (ảnh)"
            if ten not in ds and ten.replace(" (ảnh)", " (sao kê)") not in ds:
                ds.append(ten)
        return ds

    @staticmethod
    def _theo_nh_gio(gd, tu, den, gio=False):
        """"Theo ngân hàng: A 1.980.000 đồng · B 340.000 đồng. Đông khách nhất khoảng 7–8 giờ." (có từ bản trước 26/12, giữ lại)."""
        try:
            v = gd[(gd["thoi_gian"] >= tu) & (gd["thoi_gian"] <= den) & gd["loai"].isin(["ban_hang", "san_tmdt"])] if gd is not None and len(gd) else None
            if v is None or not len(v):
                return ""
            out = []
            nh = v.groupby("ngan_hang_nhan")["so_tien"].sum().sort_values(ascending=False)
            if len(nh) > 1:
                out.append("Theo ngân hàng: " + " · ".join(f"{ten} {nv.tien(int(x))}" for ten, x in nh.items()) + ".")
            if gio and len(v) >= 8:
                h = int(v["thoi_gian"].dt.hour.value_counts().idxmax())
                out.append(f"Đông khách nhất khoảng {h}–{h + 1} giờ.")
            return " ".join(out)
        except Exception:  # noqa: BLE001 – chỉ là dòng thêm
            return ""

    def _ban_ngay(self, chat_id, p, now, ngay):
        """"hôm nay bán được bao nhiêu" → cùng một con số với "chốt", không hỏi gì thêm."""
        ma, nay = p["ho"], ngay == now.date()
        g, G = self._xung(p)
        s = self._tinh_ngay(ma, ngay, now)
        co_nh = bool(self.kn.da_ket_noi(ma) or self.kn.sao_ke_cua(ma))
        if not co_nh and not s["tong"]:
            self.gui(chat_id, f"{'Hôm nay' if nay else f'Hôm qua {ngay:%d/%m}'} {g} chưa ghi khoản nào. Nhắn **{'chốt' if nay else 'chốt hôm qua'}**, hoặc **tiền mặt {'hôm nay' if nay else 'hôm qua'} 2 triệu**, em cộng liền.")
            return
        phan = [f"chuyển khoản {nv.tien(s['ck'])}" + (f" ({s['so_khoan']} khoản" + (f", {s['so_nh']} ngân hàng" if s["so_nh"] > 1 else "") + ")" if s["so_khoan"] else "")] if co_nh else []
        phan += [f"{ten} {nv.tien(s[k])}" for k, ten in (("tien_mat", "tiền mặt"), ("tien_vi", "tiền ví"), ("ban_chiu", "bán thiếu"), ("no_cu", "nợ cũ khách trả"),
                                                        ("anh_nh", "ngân hàng chưa nối" if co_nh else f"chuyển khoản {g} báo")) if s.get(k)]
        if s.get("tra_hang"):
            phan.append(f"trừ hàng trả lại {nv.tien(s['tra_hang'])}")
        dong = [(f"Tới {now.hour} giờ {now.minute:02d} hôm nay" if nay else f"Hôm qua {ngay:%d/%m}") + f" {g} bán được **{nv.tien(s['tong'])}**.", "Gồm " + "; ".join(phan) + "."]
        if co_nh:  # bản của Hùng có: chia theo ngân hàng, giờ đông khách
            them = self._theo_nh_gio(s["gd"], datetime.combine(ngay, datetime.min.time()), now if nay else datetime.combine(ngay, datetime.max.time()), gio=True)
            if them:
                dong.append(them)
        if s["bo"]:
            dong.append("Em đã bỏ ra " + ", ".join(f"{nv.tien(v)} {ten.format(g=g)}" for ten, v in s["bo"]) + ".")
        if nay and now.hour >= 1:
            qua = next(iter(tb.so_doanh_thu(s["gd"][s["gd"]["thoi_gian"] <= now - timedelta(days=1)], [], ngay - timedelta(days=1), ngay - timedelta(days=1))["dong"]), None)
            if qua and qua.get("ck"):
                lech = round((s["ck"] - qua["ck"] - qua.get("san", 0)) * 100 / (qua["ck"] + qua.get("san", 0)))
                if abs(lech) >= 5:
                    dong.append(f"Chuyển khoản {'nhiều' if lech > 0 else 'ít'} hơn giờ này hôm qua {abs(lech)}%.")
        if self._thieu_nh(ma):
            dong.append(self._thieu_nh(ma))
        if not s.get("tien_mat"):
            dong.append(f"Chưa có tiền mặt: " + (f"cuối ngày {g} nhắn **chốt** để em cộng cho đủ." if nay else f"nhắn **chốt hôm qua** để em cộng thêm."))
        self.gui(chat_id, "\n".join(dong))

    def _chot(self, chat_id, p, now, tien_mat=None, chua_ro_tm=False, ngay=None, khuya=False):
        ma, nay = p["ho"], now.date()
        ngay = ngay or nay
        g, G = self._xung(p)
        if tien_mat and self._hoi_neu_trung(chat_id, p, ngay, int(tien_mat), chot=True):
            return
        if tien_mat:
            self.so.ghi_tien_mat(ma, ngay, int(tien_mat))
        co_nh = bool(self.kn.da_ket_noi(ma) or self.kn.sao_ke_cua(ma))  # có ngân hàng hay sao kê để tự đọc tiền chuyển khoản
        co_tm = tien_mat is not None or bool(self.so.tien_mat(ma, ngay, ngay)) or (not co_nh and bool(self.so.ghi_tay(ma, ngay, ngay, nguon="anh_nh")))
        s = self._tinh_ngay(ma, ngay, now)
        p["nut_cho"] = []
        if not co_tm:
            p["chot"] = dict(ngay=ngay.isoformat(), hoi_ngay=nay.isoformat())
            if not co_nh:
                self.gui(chat_id, f"📒 Chốt sổ {'hôm qua ' if ngay != nay else ''}{ngay:%d/%m} nha {g}." + (" Qua nửa đêm rồi nên em chốt cho ngày vừa bán." if khuya else "")
                         + f"\n{'Hôm nay' if ngay == nay else 'Hôm đó'} bán được bao nhiêu {g}? Nhắn số, ví dụ **2 triệu**.\nCó khách chuyển khoản thì nhắn **tiền mặt 1 triệu, chuyển khoản 800k**. Không bán thì nhắn **không có**.")
                return
            dong = [f"📒 Chốt sổ {'hôm qua ' if ngay != nay else ''}{ngay:%d/%m} nha {g}." + (" Qua nửa đêm rồi nên em chốt cho ngày vừa bán." if khuya else ""), f"Chuyển khoản: **{nv.tien(s['ck'])}**" + (f" ({s['so_khoan']} khoản" + (f", {s['so_nh']} ngân hàng" if s["so_nh"] > 1 else "") + ")" if s["so_khoan"] else "") + "."]
            if s["bo"]:
                dong.append("Em đã bỏ ra " + ", ".join(f"{nv.tien(v)} {ten.format(g=g)}" for ten, v in s["bo"]) + ".")
            if self._thieu_nh(ma):
                dong.append(self._thieu_nh(ma))
            dong.append(f"\nTiền mặt {'hôm nay' if ngay == nay else 'hôm đó'} được bao nhiêu {g}? Nhắn số, ví dụ **2 triệu**. Không có thì nhắn **không có**.")
            self.gui(chat_id, "\n".join(dong))
            return
        p["chot"] = None
        if not s["tong"] and not co_nh:  # sổ ghi tay, chủ hộ nói không bán: ghi ngày nghỉ, không khoe "0 đồng"
            self.so.dat_nghi_ngay(ma, [ngay])
            self.gui(chat_id, f"Dạ, em ghi {'hôm nay' if ngay == nay else f'ngày {ngay:%d/%m}'} **không bán**. Có bán thì {g} nhắn **tiền mặt {'hôm nay' if ngay == nay else f'ngày {ngay:%d/%m}'} 1tr2**, em ghi lại.")
            return
        dong = [f"✅ {'Hôm nay' if ngay == nay else f'Ngày {ngay:%d/%m}'} {g} bán được **{nv.tien(s['tong'])}**"]
        phan = [f"• Chuyển khoản: {nv.tien(s['ck'])}"] if co_nh else []
        if s.get("tien_mat"):
            phan.append(f"• Tiền mặt {g} báo: {nv.tien(s['tien_mat'])}")
        elif chua_ro_tm:
            phan.append("• Tiền mặt: chưa có số, khi nào nhớ thì nhắn em")
        for k, ten in (("tien_vi", f"Tiền ví {g} báo"), ("ban_chiu", "Bán thiếu, chưa thu"), ("no_cu", "Nợ cũ khách trả"), ("anh_nh", "Ngân hàng chưa nối" if co_nh else f"Khách chuyển khoản, {g} báo")):
            if s.get(k):
                phan.append(f"• {ten}: {nv.tien(s[k])}")
        if s.get("tra_hang"):
            phan.append(f"• Trừ hàng khách trả lại: {nv.tien(s['tra_hang'])}")
        chi = sum(int(m["so_tien"]) for m in self.so.ghi_tay(ma, ngay, ngay, nguon="chi"))
        if len(phan) > 1:
            dong += phan
        if chi:
            dong.append(f"Chi {g} ghi: {nv.tien(chi)}, còn lại **{nv.tien(s['tong'] - chi) if s['tong'] >= chi else '−' + nv.tien(chi - s['tong'])}**.")
        d = th.doanh_thu_nam(s["gd"], now.year, now, self.so.ghi_tay(ma))
        if self._thieu_nh(ma):  # đang thiếu một ngân hàng: không nói con số cả năm, không cảnh báo mốc thuế trên số thiếu
            self.gui(chat_id, "\n".join(dong) + f"\n\n{self._thieu_nh(ma)}\nTiền mặt em ghi rồi, chốt lại không phải nhập nữa.")
            return
        dong.append(self._dong_ca_nam(ma, d, now, g))
        muc = th.muc_canh_bao(d["tong"], now.year)
        if muc and not self.so.da_gui(ma, f"thue:{now.year}:{muc}"):
            self.so.danh_dau_gui(ma, *[f"thue:{now.year}:{m}" for m in ct.MOC_CANH_BAO if m <= muc])
            if muc < 1:
                dong.append(f"⚠️ Đã qua {muc * 100:.0f}% mốc 1 tỷ, {g} để ý giúp em nha.")
        truoc_do = ngay - timedelta(days=1)
        if (ngay == nay and self.so.tien_mat(ma, ngay - timedelta(days=30), ngay - timedelta(days=2)) and not self.so.tien_mat(ma, truoc_do, truoc_do)
                and truoc_do.isoformat() not in {d.isoformat() if hasattr(d, "isoformat") else str(d) for d in (self.so.ngay_nghi(ma) or {}).get("ngay", [])}):
            dong.append(f"📅 Hôm qua chưa có tiền mặt. Nhớ được thì {g} nhắn **chốt hôm qua**.")
        truoc = (self.so._doc("da_gui").get(ma) or {}).get("chot_cuoi")
        tu = datetime.fromtimestamp(truoc, self._goc.TZ).replace(tzinfo=None) if truoc else datetime.combine(ngay - timedelta(days=1), dtime(0))
        tu = max(tu, datetime.combine(nay - timedelta(days=7), dtime(0)))  # lâu ngày không chốt: chỉ hỏi khoản trong tuần, khoản cũ để "xem khoản chưa rõ"
        self.so.danh_dau_gui(ma, "chot_cuoi", f"chot:{ngay.isoformat()}")
        ds = self._khoan_hoi(p, s["gd"], tu, now, gioi_han=50)
        cuoi = (now.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        if not ds and ngay == nay and (cuoi.day - now.day) <= ct.SO_NGAY_NHAC_CUOI_THANG and not self.so.da_gui(ma, f"cuoi_thang:{now:%Y-%m}"):
            con = tb.khoan_can_xem(s["gd"], *tb.ky_thang(now)[:2], nguong=self.so.nguong_hoi(ma), gioi_han=10_000, no=self._no_khop(ma, now, s["gd"]))
            self.so.danh_dau_gui(ma, f"cuoi_thang:{now:%Y-%m}")
            if con:
                dong.append(f"📒 Sắp hết tháng, còn **{len(con)} khoản** em chưa chắc là tiền bán ({nv.tien(sum(k['so_tien'] for k in con))}). Rảnh thì nhắn **xem khoản chưa rõ**.")
        moi_nhac = not ds and not p["tt"].get("tong_ket_cuoi_ngay") and not p.get("da_moi_tk")
        if moi_nhac:  # lần chốt đầu, không còn gì để hỏi: mời bật câu nhắc mỗi tối
            p["da_moi_tk"] = True
            self.gui_ket_qua(chat_id, p, dict(tra_loi="\n".join(dong) + "\n\n" + self._goc.moi_tong_ket(ma), nut=list(self._goc.NUT_MOI_TONG_KET), nguon_y_dinh="quy tắc (chốt sổ)"),
                             "(chốt sổ)")
            return
        self.gui(chat_id, "\n".join(dong))
        if ds:
            hoi = dl.gan_doan(ds[:ct.SO_KHOAN_HOI_MOI_TOI], self.ai if self.dung_ai and self._con_luot_ai(chat_id, now) else None)  # chủ quán đã thấy con số rồi mới chờ AI đoán
            p["cho_tach"] = dict(ds=hoi, i=0, n=len(hoi), da=0, con_ngoai=len(ds) - len(hoi), chot=ngay.isoformat(), tong=s["tong"])
            self.gui(chat_id, tb.tin_hoi_khoan(hoi[0], 1, len(hoi), g, G, self.so.tien_vi(ma), self.so.tien_mat(ma)))

    def _xong_tach_gon(self, ma, g, cho, now):
        """Câu kết sau khi hỏi xong các khoản: ngắn, và nếu số của ngày vừa chốt đổi thì nói số mới."""
        if not ct.TIN_GON:
            return self._xong_tach(g, cho)
        s = f"Xong rồi {g}."
        if cho.get("chot"):
            ngay = date.fromisoformat(cho["chot"])
            moi = self._tinh_ngay(ma, ngay, now)["tong"]
            if moi != cho.get("tong"):
                s += f" Ngày {ngay:%d/%m} còn **{nv.tien(moi)}**."
        con = int(cho.get("con_ngoai") or 0)
        return s + (f" Còn {con} khoản nhỏ hơn, rảnh thì nhắn **xem khoản chưa rõ**." if con else "" if cho.get("chot") else
                    f" Các tháng trước thì nhắn **xem khoản chưa rõ cả năm**.")

    def _khoan_hoi(self, p, gd, tu, den, gioi_han=20):
        """Các khoản cần hỏi từ lúc `tu`, lớn nhất trước (chưa đoán loại)."""
        ma = p["ho"]
        return [dict(k, ma_nh=self._ma_nh_cua(gd, k["ma_gd"])) for k in tb.khoan_can_xem(gd, tu, den, nguong=self.so.nguong_hoi(ma), gioi_han=gioi_han,
                                                                                       no=self._no_khop(ma, den, gd)) if k["thoi_gian"] >= tu.isoformat()]

    @staticmethod
    def tra_loi_dung(p, cau, t):
        """Đang hỏi khoản chưa rõ mà khách nhắn "đúng" / "phải" → số tương ứng với loại em đoán. Đọc chữ CÒN DẤU vì "dừng" bỏ dấu cũng thành "dung"."""
        c = p.get("cho_tach")
        if not c:
            return t
        k = c["ds"][c["i"]]
        s = unicodedata.normalize("NFC", str(cau or "")).lower().strip(" .!?")
        if any(k.get(x) for x in ("rut_vi", "nop_tm", "trung_ten", "no_ten")):
            return t  # các câu hỏi này có lựa chọn riêng, "đúng" không đủ rõ → để câu hỏi cũ xử lý
        if re.fullmatch(r"(đúng|phải|ừ|ừm|uh|ok|oke|chuẩn|đúng rồi|phải rồi|đúng vậy|đúng đó)( rồi| vậy| đó| em| nha| ạ)*", s):
            loai = (k.get("doan") or {}).get("loai") or "ban_hang"  # chưa đoán được: "có phải tiền bán không" → "đúng" là tiền bán
            return {"ban_hang": "1", "nguoi_nha": "3" if not k.get("la_vi") else "2"}.get(loai, "2")
        return t

    # ---------------------------------------------------------------- 3. hỏi đáp về Xì Mi (cả trước khi nối ngân hàng)
    def _hoi_dap(self, chat_id, p, cau, t, now, khoa=None):
        g, G = self._xung(p)
        da_noi = bool(p.get("ho"))
        if da_noi and (_RE_NOP_THUE.search(t) and ("thue" in t.split() or (p.get("chu_de") or ("", 0))[0] == "thue" and self.dong_ho_epoch() - p["chu_de"][1] < 600)):
            self._huong_dan_khai(chat_id, p, now)
            return True
        khoa = khoa or hd.tim(t, cau)
        if not khoa:
            return False
        if khoa == "goi_lai":
            _, sdt = self._goc.tach_sdt(t)
            if sdt:
                return self._ghi_goi_lai(chat_id, p, sdt, now)
            p["cho_goi_lai"] = True
            self.gui(chat_id, f"Dạ {g} nhắn **số điện thoại**, đội Xì Mi gọi lại chỉ từng bước.\nTrong lúc chờ, " + (
                f"{g} chỉ cần nhớ một chữ: cuối ngày nhắn **chốt**." if da_noi else f"{g} nhắn **xem thử** để coi em làm được gì."))
            return True
        if khoa == "ngung":
            if not da_noi:
                self.gui(chat_id, "Dạ em chưa giữ gì của bạn cả, bạn không cần làm gì thêm.")
                return True
            self._xu_ly_chu(chat_id, p, "hủy liên kết", now)
            return True
        self.gui(chat_id, hd.cau(khoa, g, G, t) + ("" if da_noi else "\n\nMuốn dùng luôn thì nhắn **mở sổ**. Muốn coi trước thì nhắn **xem thử**."))
        return True

    def _huong_dan_khai(self, chat_id, p, now):
        """"phải nộp giấy tờ gì cho thuế", "khai ở đâu": theo doanh thu năm cần báo (tháng 1 thì là năm trước)."""
        ma = p["ho"]
        g, G = self._xung(p)
        nam = now.year - 1 if now.month == 1 else now.year
        den = now if nam == now.year else datetime(nam, 12, 31, 23, 59, 59)
        d = th.doanh_thu_nam(self.kn.giao_dich_ho(ma, now)[0], nam, den, self.so.ghi_tay(ma))
        han = ct.han_thong_bao_doanh_thu(nam)
        p["chu_de"] = ("thue", self.dong_ho_epoch())
        if d["tong"] <= ct.nguong(nam)["mien"] and self._chua_biet_dau_nam(ma, nam):
            self.gui(chat_id, self._tin_chua_du(ma, d, nam, g, G))
        elif d["tong"] <= ct.nguong(nam)["mien"]:
            self.gui(chat_id, f"Quán {g} năm {nam}{' tới giờ' if nam == now.year else ''} bán {nv.tien(d['tong'])}, **dưới 1 tỷ nên không phải nộp thuế**. {G} chỉ cần **báo doanh thu** một lần, "
                              f"chậm nhất **{han:%d/%m/%Y}** (mẫu 01/TKN-CNKD).\nKhai trên app **eTax Mobile** hoặc tại cơ quan thuế quản lý. Số để điền: nhắn "
                              f"**thuế năm {nam}**. Sổ để giữ: nhắn **xuất sổ Excel**.\n_Em không khai thay được, việc đó phải là đại lý thuế._")
        else:
            self.gui(chat_id, f"Quán {g} năm {nam}{' tới giờ' if nam == now.year else ''} bán {nv.tien(d['tong'])}, **trên 1 tỷ**. Hộ trên 1 tỷ phải **khai thuế theo quý** và dùng **hóa đơn điện tử**; quý 4 "
                              f"khai chậm nhất **{han:%d/%m/%Y}**.\nKhai trên app **eTax Mobile** hoặc tại cơ quan thuế quản lý. Chưa quen thì {g} nhờ **đại lý thuế**, em "
                              f"đưa sẵn số: nhắn **thuế năm {nam}**.")

    def _ghi_goi_lai(self, chat_id, p, sdt, now):
        p["tt"].setdefault("phieu", []).append(dict(loai="goi_lai", sdt=sdt, luc=now.strftime("%d/%m/%Y %H:%M")))
        self.gui(chat_id, f"Dạ em ghi rồi, đội Xì Mi gọi lại số {lk.che_sdt(sdt).replace('*', '•')} trong giờ hành chính.\n_(Bản dự thi: phiếu hẹn chỉ mô phỏng.)_")
        return True

    # ---------------------------------------------------------------- 4. tiền chợ, tiền lời trong ngày
    def _loi_hom_nay(self, chat_id, p, now):
        ma, ngay = p["ho"], now.date()
        g, G = self._xung(p)
        ds = self.so.ghi_tay(ma, ngay, ngay, nguon="chi")
        if not ds:
            return False
        s = self._tinh_ngay(ma, ngay, now)
        chi = sum(int(m["so_tien"]) for m in ds)
        con = s["tong"] - chi
        dong = "\n".join(f"• {m.get('ghi_chu') or 'khoản chi'}: {nv.tien(int(m['so_tien']))}" for m in ds[-6:])
        self.gui(chat_id, f"Hôm nay bán **{nv.tien(s['tong'])}**, {g} ghi chi **{nv.tien(chi)}**, còn lại **{'−' if con < 0 else ''}{nv.tien(abs(con))}**.\n{dong}\n"
                          f"_Chưa trừ khoản {g} chưa ghi (tiền công, mặt bằng, hàng tồn), nên chưa phải tiền lời cuối cùng._")
        return True

    # ---------------------------------------------------------------- 5. mời người nhà coi chung
    def _la_may_duoc_moi(self, chat_id):
        """Máy này vào sổ bằng mã chủ hộ mời (người nhà) – không được mời thêm người hay gỡ máy khác, kể cả máy chủ quán."""
        try:
            return ((self.may_chu.doc().get("lien_ket") or {}).get(str(chat_id)) or {}).get("cach") == self.CACH_MOI
        except Exception:  # noqa: BLE001
            return False

    def _moi_nguoi_nha(self, chat_id, p):
        g, G = self._xung(p)
        if self._la_may_duoc_moi(chat_id):
            self.gui(chat_id, "Dạ máy này vào sổ bằng mã mời, nên chỉ **chủ quán** mời thêm người được. Bạn nhờ chủ quán nhắn **mời người nhà** nha.")
            return
        ma_moi, _ = self.may_chu.cap_ma(p["ho"], bay_gio=self.dong_ho_epoch(), han_giay=HAN_MA_NGUOI_NHA)
        self.gui(chat_id, f"Dạ {g} chuyển tin ngay dưới cho người nhà. Mã dùng **một lần**, trong **24 giờ**.\nNgười có mã xem và ghi chung sổ này với {g}. "
                          f"Muốn gỡ thì nhắn **ai đang coi chung**.")
        self.gui(chat_id, f"Mở Zalo, nhắn cho bot Xì Mi đúng mã **{lk.hien_ma(ma_moi)}** để coi chung sổ {self._goc.ten_quay(p['ho'])}.")

    def _nhan_ma_moi(self, chat_id, p, ma_so, now):
        """Máy chưa liên kết nhắn mã chủ hộ mời (hoặc mã app ngân hàng cấp). Trả True nếu đã xử lý."""
        den = self._dang_khoa(p)
        if den:
            self._bao_khoa(chat_id, den)
            return True
        v = self.may_chu.trang_thai_ma(ma_so)
        if not v:
            return False
        kq = self.may_chu.dung_ma(ma_so, v["ho"], self.dong_ho_epoch(), chat_id)
        if kq != "dung":
            self.gui(chat_id, "Mã này " + ("**đã dùng rồi**" if kq == "da_dung" else "**đã hết hạn**") + ". Bạn nhờ chủ quán nhắn **mời người nhà** để lấy mã mới nha.")
            return True
        ma = v["ho"]
        khac = [c for c, h in self.may_chu.tat_ca_lien_ket().items() if h == ma]
        p.update(self._phien_moi(ma))
        self.may_chu.lien_ket(chat_id, ma, self.CACH_MOI)
        g, G = self._xung(p)
        self.gui(chat_id, f"✅ Bạn đã vào coi chung sổ **{self._goc.ten_quay(ma)}**. Em là trợ lý AI Xì Mi, chỉ xem tiền vào và ghi sổ, không chuyển tiền được.\n"
                          "Nhắn **chốt** để xem hôm nay bán được bao nhiêu.")
        p["lan_cuoi"] = now
        for c in khac:
            try:
                self.gui(c, f"👨‍👩‍👧 Vừa có thêm **một Zalo** vào coi chung sổ bằng mã {g} mời. Không phải người {g} mời thì nhắn **ai đang coi chung** để gỡ.")
            except Exception as e:  # noqa: BLE001 – báo không tới thì thôi, không chặn người mới
                print(f"Không báo được máy khác: {e}", flush=True)
        return True

    def _ai_dang_coi(self, chat_id, p):
        g, G = self._xung(p)
        n = len(self.may_chu.thiet_bi(p["ho"]))
        if n <= 1:
            self.gui(chat_id, f"Hiện chỉ có máy này coi được sổ của {g}. Muốn thêm người thì nhắn **mời người nhà**.")
            return
        if self._la_may_duoc_moi(chat_id):  # người nhà không gỡ được máy chủ quán
            self.gui(chat_id, f"Đang có **{n} Zalo** coi chung sổ này. Máy này vào bằng mã mời nên chỉ **chủ quán** gỡ được máy khác. "
                              "Muốn thôi coi sổ thì nhắn **hủy liên kết**.")
            return
        p["cho_go"] = True
        self.gui(chat_id, f"Đang có **{n} Zalo** coi chung sổ này: máy {g} đang nhắn và {n - 1} máy khác.\n1 – Gỡ hết máy khác\n0 – Giữ nguyên")

    # ---------------------------------------------------------------- 6. xuất sổ Excel
    def _xuat_excel(self, chat_id, p, now, ky, nam=None):
        ma = p["ho"]
        g, G = self._xung(p)
        if ky == "thang_truoc" and now.month == 1:
            ky, nam = 12, now.year - 1
        nam = now.year - 1 if nam == "truoc" else nam
        if nam is None:
            nam = now.year - 1 if (isinstance(ky, int) and ky > now.month) or (ky == "ca_nam" and now.month == 1) else now.year
        if not now.year - 1 <= nam <= now.year:
            self.gui(chat_id, f"Dạ em chỉ xuất được sổ năm {now.year - 1} và {now.year} thôi {g} ạ.")
            return False
        den_nam = now if nam == now.year else datetime(nam, 12, 31, 23, 59, 59)
        thang = list(range(1, den_nam.month + 1)) if ky == "ca_nam" else [den_nam.month - 1 if ky == "thang_truoc" else ky or den_nam.month]
        if any(not 1 <= m <= den_nam.month for m in thang):
            self.gui(chat_id, f"Dạ tháng đó chưa tới {g} ơi.")
            return False
        gd, ghi = self.kn.giao_dich_ho(ma, now)[0], self.so.ghi_tay(ma)
        bat_dau = min([m["ngay"] for m in ghi if nv.nguon_cua(m) != "dau_ky" and m["ngay"][:4] == str(nam)] + ([f"{gd['thoi_gian'].min():%Y-%m-%d}"] if len(gd) else []) or [f"{den_nam:%Y-%m-%d}"])
        if self._la_so_rieng(ma) and ky == "ca_nam" and bat_dau[:4] == str(nam):
            thang = [m for m in thang if m >= int(bat_dau[5:7])]  # sổ mở giữa năm: không in các tháng trống
        if self._thieu_nh(ma):  # sổ thiếu một ngân hàng mà đem in, ký thì hại chủ hộ → không xuất
            self.gui(chat_id, self._thieu_nh(ma) + "\nXuất sổ lúc này thì sổ bị thiếu, nên em chưa gửi file.")
            return False
        cac = []
        for m in thang:
            den = min(den_nam.date(), (date(nam, m + 1, 1) if m < 12 else date(nam + 1, 1, 1)) - timedelta(days=1))
            s = tb.so_doanh_thu(gd, ghi, date(nam, m, 1), den)
            cac.append(dict(ten=f"Tháng {m}", ky=f"tháng {m}/{nam}", dong=s["dong"], tam_tinh=s["tam_tinh"]))
        tong = sum(x["tong"] for k in cac for x in k["dong"])
        d = th.doanh_thu_nam(gd, nam, den_nam, ghi)
        nganh = ct.NGANH_HO.get(ma, "khac")
        t = th.uoc_tinh_thue(d["tong"], nganh, nam, san=d["san_tmdt"])
        mau = "S2a" if t["vuot"] and t["tncn"] is not None else "S1a"  # trên 1 tỷ: nộp theo tỷ lệ → S2a (Thông tư 152 Điều 5); trên 3 tỷ (theo thu nhập): chưa làm
        ten = f"So_doanh_thu_{mau}_{'ca_nam' if ky == 'ca_nam' else 'thang_' + str(thang[0])}_{nam}.xlsx"
        tep = xs.tao_so(_hoa(self._goc.ten_quay(ma)), cac, dict(nganh=_hoa(TEN_NGANH_GON.get(nganh) or t["ty_le"]["ten"]), gtgt=t["ty_le"]["gtgt"], tncn=t["ty_le"]["tncn"],
                                                                thue_gtgt=t["gtgt"], thue_tncn=t["tncn"], giam=t["giam_tncn"]) if mau == "S2a" else None)
        noi = f"cả năm {nam}" if ky == "ca_nam" else f"tháng {thang[0]}/{nam}"
        cau = f"📒 Sổ doanh thu {noi} theo mẫu {mau}-HKD" + (" (quán trên 1 tỷ)" if mau == "S2a" else "") + f": **{nv.tien(tong)}**. {G} in ra, điền địa chỉ, mã số thuế rồi ký."
        if mau == "S2a":
            cau += f"\nCột số hiệu {g} điền số hóa đơn. Số thuế trong sổ là ước tính."
        elif t["vuot"]:
            cau += "\n_Doanh thu trên 3 tỷ thì hộ dùng mẫu S2b tới S2e (tính theo lời lãi), em chưa làm được các mẫu đó._"
        if self._la_so_rieng(ma) and ky == "ca_nam" and bat_dau[:4] == str(nam) and bat_dau[5:] > "01-10":
            cau += f"\nSổ này bắt đầu từ {bat_dau[8:10]}/{bat_dau[5:7]}. Phần trước đó {g} giữ sổ cũ."
        if hasattr(self.api, "gui_tep"):
            try:
                self.gui(chat_id, cau)
                self.api.gui_tep(chat_id, ten, tep, "")
                return True
            except Exception as e:  # noqa: BLE001
                print(f"Không gửi được tệp sổ: {type(e).__name__}: {str(e)[:150]}", flush=True)
        noi_luu = os.path.join(self.thu_muc, "so_xuat")
        os.makedirs(noi_luu, exist_ok=True)
        with open(os.path.join(noi_luu, ten), "wb") as f:
            f.write(tep)
        self.gui(chat_id, f"Em làm xong file rồi nhưng chưa gửi qua Zalo được. _(Bản demo: file nằm ở du_lieu_zalo/so_xuat/{ten} trên máy chạy bot.)_")
        return False

    # ---------------------------------------------------------------- menu gọn
    @staticmethod
    def _menu_gon(g, G, rieng=False):
        return (f"{G} nhắn mấy câu này là đủ dùng:\n• **chốt**: cộng tiền bán hôm nay\n• **tiền mặt 2 triệu**, **cô Tư nợ 200k**, **mua thịt 1tr8**: ghi sổ\n"
                "• **thuế năm nay**: còn cách mốc 1 tỷ bao nhiêu\n• **xem khoản chưa rõ**: tách tiền nhà ra\n• **xuất sổ Excel**: lấy file để in\n"
                + ("• Khách chuyển khoản: gửi **ảnh lịch sử**, **file sao kê**, hoặc dán tin báo tiền vào\n" if rieng else "• **kết nối ngân hàng**, hoặc gửi sao kê, gửi ảnh\n")
                + "• **mời người nhà**: con cháu coi chung\n\nNhắn **menu đầy đủ** để xem hết.")

    # ---------------------------------------------------------------- tin tự gửi KHÔNG đọc ngân hàng (Thông tư 64, Phụ lục 01 mục 3)
    def _nhac_chot(self, chat_id, p, now):
        """Tối: chỉ nhắc chủ hộ nhắn "chốt". Không đọc ngân hàng, không nêu số. Trả số tin đã gửi."""
        ma, ngay = p["ho"], now.date().isoformat()
        if (not p["tt"].get("tong_ket_cuoi_ngay") or now.hour < int(p.get("gio_nhac") or 18) or self.so.da_gui(ma, f"chot:{ngay}")
                or self.so.da_gui(ma, f"nhac_chot:{ngay}:{chat_id}")):
            return 0
        g, G = self._xung(p)
        nghi = self.so.ngay_nghi(ma)
        if ngay in nghi["ngay"] or now.weekday() in nghi["thu"]:
            return 0  # chủ hộ đã báo hôm nay nghỉ bán
        self.so.danh_dau_gui(ma, f"nhac_chot:{ngay}:{chat_id}")
        self.gui(chat_id, f"🌙 {G} ơi, chốt sổ hôm nay chưa? Nhắn **chốt** là em cộng liền.")
        return 1

    def _tin_khong_doc(self, ma, now):
        """[(khóa, tin)] nhắc hạn báo doanh thu, hạn khai quý, cuối tháng – không đọc ngân hàng, chỉ nhắc chủ hộ hỏi để em tính."""
        g = HO_MAU[ma]["goi"]
        G, ra = _hoa(g), []
        for nam, quy, han in [(n, None, ct.han_thong_bao_doanh_thu(n)) for n in (now.year - 1, now.year)] + [
                (now.year, q, ct.han_khai_quy(now.year, q)) for q in (1, 2, 3)]:
            con = (han - now.date()).days
            if not 0 <= con <= max(ct.NGAY_NHAC_HAN_THUE):
                continue
            if quy and not self.so.da_gui(ma, f"thue:{nam}:1.0"):
                continue  # chưa lần nào thấy hộ vượt 1 tỷ → không khai quý
            moc = min(m for m in ct.NGAY_NHAC_HAN_THUE if con <= m)
            goc = f"han_thue:{nam}:{quy or 'nam'}"
            if self.so.da_gui(ma, f"{goc}:{moc}"):
                continue
            viec = f"khai thuế quý {quy}/{nam}" if quy else f"báo doanh thu năm {nam}"
            ra.append(([f"{goc}:{m}" for m in ct.NGAY_NHAC_HAN_THUE if m >= moc],
                       f"⏰ {G} ơi, " + ("**hôm nay** là hạn" if con <= 0 else f"còn **{con} ngày** nữa (hạn {han:%d/%m/%Y}) là hạn") + f" **{viec}** với cơ quan thuế.\n"
                       f"Nhắn **thuế năm {nam}** để em tính số cho {g} điền."))
        cuoi = (now.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        khoa = f"cuoi_thang:{now:%Y-%m}"
        chot_cuoi = (self.so._doc("da_gui").get(ma) or {}).get("chot_cuoi") or 0
        if ((cuoi.day - now.day) < ct.SO_NGAY_NHAC_CUOI_THANG and not self.so.da_gui(ma, khoa) and self.dong_ho_epoch() - chot_cuoi > 3 * 86400):
            ra.append(([khoa], f"📒 Sắp hết tháng {now.month} rồi {g}. Nhắn **xem khoản chưa rõ** để em hỏi mấy khoản lớn, khoản nào là tiền nhà thì mình tách ra nha."))
        return ra