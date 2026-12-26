"""MỞ SỔ KHÔNG CẦN NỐI NGÂN HÀNG, và các chỗ hụt tìm ra khi đóng vai 5 kiểu hộ (26/12/2026, đợt 2).

Đợt trước bot đứng im nếu khách chưa nối ngân hàng: bà bán rau chỉ có tiền mặt, người gửi ảnh, gửi sao kê đều bị trả về menu ngân hàng. Tệp này sửa:

1. MỞ SỔ bằng một câu: khách nhắn "chị Hạnh bán bún bò" là có sổ riêng, ghi được tiền mặt, tiền khách thiếu, tiền chi, ảnh, sao kê, chốt, tính thuế.
   Nhắn việc trước ("tiền mặt hôm nay 1tr2", gửi ảnh, gửi sao kê) thì em mở sổ rồi làm luôn việc đó. Sổ nằm trong tệp máy chủ, bật lại bot vẫn còn.
2. SỐ TỪ ĐẦU NĂM: không ai bắt đầu dùng vào ngày 1/1. Chủ hộ nhắn "từ đầu năm 600 triệu" thì mốc 1 tỷ mới canh đúng. Chưa có số đó thì em nói là chưa
   biết, không nói "chưa phải nộp thuế".
3. GHI TRÙNG: hai máy cùng ghi một số tiền trong ngày thì hỏi lại; "à nhầm 1tr8" sửa khoản vừa ghi; "ai ghi tiền mặt hôm nay" xem lại từng lần ghi.
4. DÁN TIN BÁO TIỀN VÀO của ngân hàng (biến động số dư): đọc bằng quy tắc, không gửi cho AI, rồi hỏi lại trước khi ghi.
5. NHẮC CHỐT đúng giờ chủ hộ muốn, còn nhớ sau khi bật lại bot.

Không làm: xuất hóa đơn, khai thuế thay, sổ tiền cọc riêng (chỉ trả lời cho đúng).
"""
import re
import secrets
import unicodedata
from datetime import date, datetime, timedelta

import cau_hinh_thue as ct
import ghi_nhieu as gn
import hoi_dap as hd
import lien_ket as lk
import nghiep_vu as nv
import tro_ly as tl_goc
from du_lieu import HO_MAU
from tri_thuc import bo_dau
from y_dinh_du_phong import doc_so_tien

CHUA_BIET_TEN = "CHUA BIET TEN CHU TAI KHOAN"  # chủ hộ tự mở sổ: chưa có tên trên tài khoản cho tới khi gửi sao kê
MA_HO_GOC = tuple(HO_MAU)  # ba hộ mẫu
PHUT_TRUNG = 10  # cùng máy, cùng số tiền trong 10 phút: hỏi có phải gửi trùng không
GIO_NHAC_MAC_DINH, GIO_NHAC_MUON_NHAT = 18, 21  # trễ hơn 21 giờ thì không nhắn, tránh làm phiền


def _hoa(s):
    return s[:1].upper() + s[1:] if s else s


# ------------------------------------------------------------------ đọc câu giới thiệu: "chị Hạnh bán bún bò"
_GOI = {"chị": "chị", "anh": "anh", "cô": "cô", "chú": "chú", "bác": "bác", "bà": "bà", "ông": "ông", "dì": "dì", "cậu": "cậu", "thím": "thím", "mợ": "mợ"}
_GOI_KD = {"chi": "chị", "anh": "anh", "co": "cô", "chu": "chú", "bac": "bác", "ong": "ông", "di": "dì", "thim": "thím"}
_DONG_TU = {"ban", "mo", "lam", "la", "ten", "kinh", "buon", "co", "dang", "chuyen", "o", "ne", "day", "mua", "nha", "nay", "muon", "can", "tiem", "quan", "sap",
            "shop", "em", "toi", "tui", "minh", "va", "thoi", "do", "ghi", "chot", "chi", "co", "khong", "oi", "a", "duoc", "roi", "thu", "tra", "no", "thieu", "ho"}
_AN_UONG = re.compile(r"\b(bun|pho|com|chao|mi quang|mi cay|hu tieu|banh (?:mi|canh|cuon|xeo|trang|bao|gio|beo|uot)|xoi|che|tra sua|ca phe|cafe|cf|coffee|nuoc (?:mia|ep|giai khat|uong)|sinh to|nhau|"
                      r"quan an|do an|an (?:vat|sang|trua|toi)|lau|nuong|oc|ga ran|giai khat|nha hang|pizza|kem|sup|bo kho|nem|goi cuon|bot chien|vit lon|chan ga)\b")
_DICH_VU = re.compile(r"\b(sua (?:xe|dien|may|khoa|nha|chua|quan ao|giay)|cat toc|goi dau|lam toc|salon|uon toc|hot toc|toc|nail|mong|spa|massage|giat|rua xe|cho thue|photo|photocopy|in an|"
                      r"day (?:hoc|kem|them)|may do|may va|trang diem|chup anh|lam dep|xam|gym|giu xe|internet|dich vu)\b")
_HANG = re.compile(r"\b(tap hoa|quan ao|vai|rau|cu qua|trai cay|hoa qua|thit|ca|tom|trung|hoa|giay dep|dep|my pham|dien thoai|phu kien|vat lieu|xay dung|banh|keo|sua|thuoc|gao|gia vi|do kho|hai san|"
                   r"do gia dung|gia dung|do choi|sach|van phong pham|dien nuoc|cay canh|phan bon|thuc an|noi that|dong ho|vang|bac|tui xach|non|mu|do cung|nhang|dau|mam|nuoc mam|ruou|bia|thuoc la|vlxd|"
                   r"phu tung|online|hang)\b")
TEN_NGANH = {"an_uong": "ăn uống", "hang_hoa": "bán hàng hóa", "dich_vu": "dịch vụ"}


def _thuong(s):
    return " ".join(re.sub(r"[^\w\s]", " ", bo_dau(str(s or "")).lower()).split())


def doan_nganh(nghe):
    """Món bán → nhóm tính thuế: ăn uống | dịch vụ | hàng hóa."""
    t = _thuong(nghe)
    return "an_uong" if _AN_UONG.search(t) else "dich_vu" if _DICH_VU.search(t) else "hang_hoa"


def co_mon_ban(s):
    t = _thuong(s)
    return bool(_AN_UONG.search(t) or _DICH_VU.search(t) or _HANG.search(t))


_DIA_DIEM = {"cho", "duong", "hem", "phuong", "quan", "khu", "cau", "xa", "huyen", "ap", "thon"}
_CAT_DIA_DIEM = re.compile(r"\s+(?:ở|tại|gần|bên|kế|ngoài|trong|trên|dưới|đầu|cuối|chợ|đường|hẻm|được|mới|lâu|từ|khoảng|cũng|nhưng|mà|không|nên|để)\s+.*$", re.I)
_DAU_CAU = re.compile(r"^(?:dạ|vâng|alo|a lô|xin chào|chào|hi|hello|em ơi|em oi|ơi|ừ|à|ờ|thì|xì mi|bot|shop)(?:\s+(?:em|bạn|shop|xì mi))?[\s,.]+", re.I)
_BO_TRUOC = re.compile(r"^(?:[,.\s-]|(?:có|đang|chuyên|thì|là|nhà|mình|em|tôi|tui|hay|bán|mở|làm|kinh doanh|buôn bán|buôn|nghề|ban|mo|lam|một|cái|quán bán|tiệm bán|sạp bán|shop bán|hàng quán)(?=\s))+", re.I)
_BO_SAU = re.compile(r"(?:\s+|^)(?:nha|nhé|nhe|ạ|em|á|nè|đó|thôi|không à|à|hết|nữa|nghen|nghe|thui|đi)$", re.I)
_KHONG_PHAI_MON = re.compile(r"\b(hoi|muon|khong|ko|gi|sao|nao|vi|the|duoc|biet|hieu|giup|cho|thi|nhung|ai|dau|may|bao nhieu|loi|lo|on|chao|ok|co|tu|den|toi|hom|ngay|nam|thang|dung|phai|roi|vang|da|uh|u|yes|sai|thoi|xong|chua|that|chac|cam on|cam|tam biet|chot|menu|so)\b")


def doc_gioi_thieu(cau):
    """"chị Hạnh bán bún bò" → dict(goi, ten, nghe). Phần nào không thấy thì "" (goi, ten) hoặc None (nghe)."""
    s = " ".join(re.sub(r"[^\w\s,.\-]", " ", unicodedata.normalize("NFC", str(cau or ""))).split())
    while _DAU_CAU.match(s):
        s = _DAU_CAU.sub("", s, count=1)
    m = re.match(r"^(?:tôi|tui|em|mình|(chị|anh|cô|chú|bác|bà|ông|dì))?\s*\b(?:tên\s+là|tên|là)\s+", s, flags=re.I)
    goi_dau = (m.group(1) or "").lower() if m else ""  # "chị tên Mận bán trái cây" → vẫn nhớ là chị
    s = s[m.end():] if m else s
    s = re.sub(r"^(?:tôi|tui|em|mình|toi|minh)\s+", "", s, flags=re.I)
    co_dau = bo_dau(s).lower() != s.lower()
    tu, goi, ten = s.split(), "", ""
    for i, w in enumerate(tu):
        g = _GOI.get(w.strip(",.").lower()) or (None if co_dau else _GOI_KD.get(w.strip(",.").lower()))
        if not g or i + 1 >= len(tu) or (i and _thuong(tu[i - 1]) in _DIA_DIEM and _thuong(tu[i - 1]) != "quan"):
            continue
        k = tu[i + 1].strip(",.")
        if _thuong(k) in _DONG_TU or not re.fullmatch(r"[^\W\d_]{1,10}", k):
            if i == 0:  # "chị bán bún": có cách gọi, không có tên
                goi, tu = g, tu[1:]
                break
            continue
        goi, ten, j = g, _hoa(k.lower()), i + 2
        if not tu[i + 1].endswith((",", ".")) and j < len(tu) and tu[j][:1].isupper() and re.fullmatch(r"[^\W\d_]{1,10}[,.]?", tu[j]) and _thuong(tu[j]) not in _DONG_TU and not co_mon_ban(" ".join(tu[j:j + 2])):
            ten, j = _hoa(k.lower()) + " " + _hoa(tu[j].strip(",.").lower()), j + 1
        tu = tu[:i] + tu[j:]
        break
    if not ten and (not goi or goi_dau):  # "Nguyễn Thị Hạnh, bán bún", "Hạnh bán bún"
        n = 0
        while n < min(5, len(tu)) and tu[n][:1].isupper() and re.fullmatch(r"[^\W\d_]+[,.]?", tu[n]) and _thuong(tu[n]) not in _DONG_TU and not co_mon_ban(" ".join(tu[n:n + 2])):
            n += 1
        if n and (n < len(tu)) and (tu[n - 1].endswith((",", ".")) or _thuong(tu[n]) in ("ban", "mo", "lam", "kinh", "buon")):
            ten, tu = _hoa(tu[n - 1].strip(",.").lower()), tu[n:]
    goi = goi or goi_dau
    con = _CAT_DIA_DIEM.sub("", " ".join(tu) + " ").strip()
    con = _BO_TRUOC.sub("", con).strip(" ,.-")
    while _BO_SAU.search(con):
        con = _BO_SAU.sub("", con).strip(" ,.-")
    ok = con and len(con) <= 40 and re.fullmatch(r"[^\W\d_]+(?:[ ,\-]+[^\W\d_]+){0,6}", con) and (co_mon_ban(con) or len(con) >= 3 and not _KHONG_PHAI_MON.search(_thuong(con)))
    return dict(goi=goi, ten=ten, nghe=con if ok else None)


# ------------------------------------------------------------------ đưa một hộ tự mở sổ vào các bảng tra (HO_MAU…) của bot
def dang_ky(ma, h):
    ten = f"{_hoa(h['goi'])} {h['ten']}" if h.get("ten") else "Bạn ơi"
    HO_MAU[ma] = dict(ten=ten, goi=h.get("goi") or "bạn", nghe=_hoa(h["nghe"]) if co_mon_ban(h["nghe"]) else "Cửa hàng",  # chữ lạ khách gõ không vào lời dặn của AI
                      mo_ta="Hộ tự mở sổ, chưa nối ngân hàng", rieng=True,
                      quay=_hoa(h["nghe"]) + (f" {h['goi']} {h['ten']}" if h.get("ten") and h.get("goi") and h["goi"] != "bạn" else f" {h['ten']}" if h.get("ten") else ""))
    lk.HO_LIEN_KET[ma] = dict(sdt=f"rieng-{ma}", chu_tk=h.get("chu_tk") or CHUA_BIET_TEN, ma_phieu="")
    ct.NGANH_HO[ma] = h.get("nganh") or "hang_hoa"
    tl_goc.CAU_GOI_Y[ma] = ["Tiền mặt hôm nay 1tr2", "Chốt", "Cô Tư nợ 200k", "Thuế năm nay", "Xuất sổ Excel"]


def go_ra(ma):
    if ma in MA_HO_GOC:
        return
    for bang in (HO_MAU, lk.HO_LIEN_KET, ct.NGANH_HO, tl_goc.CAU_GOI_Y):
        bang.pop(ma, None)


def thieu_dau_nam(kho, ma, nam):
    """Ngày mở sổ nếu hộ tự mở sổ giữa năm `nam`, chưa báo số từ đầu năm và cũng chưa gửi sao kê từ đầu năm → không được kết luận trên hay dưới 1 tỷ.
    Đủ số thì None."""
    x = kho.doc().get("xi_mi") or {}
    h = (x.get("ho_moi") or {}).get(ma) or {}
    if not h.get("ngay"):
        return None
    mo = date.fromisoformat(h["ngay"])
    if mo <= date(nam, 1, 10) or str(nam) in (((x.get("cai_dat") or {}).get(ma) or {}).get("dau_ky") or {}):
        return None
    dau = min([r[0][:10] for tk in ((x.get("sao_ke") or {}).get(ma) or {}).values() for r in tk.get("dong") or [] if r[0][:4] == str(nam)] or ["9999"])
    return mo if dau > f"{nam}-01-31" else None


# ------------------------------------------------------------------ tin báo tiền vào (biến động số dư) khách dán vào
_RE_CONG = re.compile(r"(?<![\w.,])\+\s?(?:VND|VNĐ)?\s?(\d{1,3}(?:[.,]\d{3})+|\d{4,12})(?:[.,]00)?(?=\D|$)", re.I)
_RE_TRU = re.compile(r"(?<![\w.,])-\s?(?:VND|VNĐ)?\s?(\d{1,3}(?:[.,]\d{3})+|\d{4,12})(?=\D|$)", re.I)
_RE_DAU_NH = re.compile(r"\b(?:SDC?|So ?du|Số dư|TK|tài khoản|tai khoan|GD|PS|Ref|ND|VND|VNĐ)\b", re.I)
_RE_NGAY_NH = re.compile(r"(?<!\d)(\d{1,2})[/\-](\d{1,2})(?:[/\-](\d{4}|\d{2}))?(?!\d)")
_RE_GIO_NH = re.compile(r"(?<!\d)([01]?\d|2[0-3])[:h]([0-5]\d)(?::\d{2}|p)?(?!\d)", re.I)
_RE_ND_NH = re.compile(r"(?:\bND|Noi dung|Nội dung|Ref|\bCT|MBVCB[.\d]*)\s*[:.]?\s*(.{3,120})", re.I)


def doc_tin_ngan_hang(cau, now):
    """Tin báo biến động số dư khách dán vào → dict(ngan_hang, cac_khoan=[dict(so_tien, ngay, gio, noi_dung)], ra=[số tiền ra]) hoặc None nếu không phải."""
    s = unicodedata.normalize("NFC", str(cau or ""))
    vao = list(_RE_CONG.finditer(s))
    ra = [int(re.sub(r"\D", "", m.group(1))) for m in _RE_TRU.finditer(s)]
    if not (vao or ra) or not _RE_DAU_NH.search(s) or len(s) > 6000:
        return None
    ten = hd.ten_ngan_hang(_thuong(s[:4000]))
    ks = []
    for i, m in enumerate(vao[:40]):
        a = vao[i - 1].end() if i else 0
        b = vao[i + 1].start() if i + 1 < len(vao) else len(s)
        sau, truoc = s[m.end():b], s[a:m.start()]
        so_dong = truoc.rfind("\n", 0, max(0, len(truoc) - 1))
        truoc_gan = truoc[so_dong + 1:] if i else truoc
        d = _RE_NGAY_NH.search(sau) or _RE_NGAY_NH.search(truoc_gan)
        g = _RE_GIO_NH.search(sau) or _RE_GIO_NH.search(truoc_gan)
        ngay = None
        if d:
            nam = int(d.group(3) or now.year)
            nam += 2000 if nam < 100 else 0
            try:
                ngay = date(nam, int(d.group(2)), int(d.group(1)))
                if not d.group(3) and ngay > now.date():
                    ngay = date(nam - 1, ngay.month, ngay.day)
            except ValueError:
                ngay = None
        nd = _RE_ND_NH.search(sau)
        nd = re.split(r"\n|\bSDC?\b|\bSo du\b|\bSố dư\b", nd.group(1))[0] if nd else ""
        nd = re.sub(r"\b\d{6,}\b", "", re.sub(r"^\W*(?:(?:MBVCB|FT|REF)[.\d]*|\d{5,})?\W*(?:ND\W+)?", "", nd, flags=re.I))
        ks.append(dict(so_tien=int(re.sub(r"\D", "", m.group(1))), ngay=f"{ngay:%d/%m/%Y}" if ngay else None, gio=f"{int(g.group(1)):02d}:{g.group(2)}" if g else None,
                       noi_dung=" ".join(nd.split())[:60]))
    return dict(ngan_hang=ten[0] if len(ten) == 1 else "", cac_khoan=[k for k in ks if 1000 <= k["so_tien"] <= 2_000_000_000], ra=ra)


# ------------------------------------------------------------------ các câu mới hiểu thêm
_RE_MO_SO = re.compile(r"^(?:4|(?:cho |em |toi |tui |minh |muon |giup |toi muon |tui muon )*(?:mo|lap|tao) (?:cho |giup )?(?:toi |tui |minh |mot |cuon |1 )*so(?: (?:moi|ban hang|rieng|cua toi|cho toi|luon|di|nha|ghi tay))*"
                       r"|ghi so(?: luon| thoi| duoc khong)?|.*\b(?:khong|chua|ko|hong) (?:co |muon |can |dam |thich )*(?:xai |noi |dung |ket noi |lien ket )?(?:tai khoan )?ngan hang\b(?!.*\b(?:nao|gi)\b).*"
                       r"|.*\bban tien mat (?:khong|thoi|het)\b.*|.*\b(?:cho|giup) (?:toi|tui|minh|em) (?:chi )?ghi so\b.*|.*\b(?:muon|can) (?:ghi|mo|lam|giu|co) (?:mot |cuon |cai )*so\b.*|.*\bchi (?:co |xai |ban |thu )?tien mat\b.*)$")
_RE_DOI_SO = re.compile(r"^(?:em oi )?(?:cho |giup )?(?:toi |tui |em |chi |minh )?(?:muon )?(?:mo|lap|tao)(?: cho| giup)?(?: toi| tui| minh| mot| cuon| 1)* so(?: (?:moi|rieng|cua toi|cua tui|cho toi|ban hang|luon|di|nha|khac|ghi tay))*$")
_RE_NHAM = re.compile(r"^(?:(?:a|o|oi|u|uh|ah|thoi|chet|y|da|em|toi|tui|chi|co) )*(?:(?:ghi|go|bam|noi|nhap|nhan) )?(?:nham|lon|lo tay|sai|sai so)(?: (?:roi|so|tien|tien mat|mat|ma|em|chu|dung ra|phai))*(?: (?:la|thanh|phai la|dung la|moi dung))*(?P<con>.*)$")
_RE_XOA_HET_TM = re.compile(r"\b(?:xoa|bo|huy)\b.*\b(?:het|tat ca|toan bo|sach)\b.*\btien mat\b|\btien mat\b.*\b(?:xoa|bo) het\b")
_RE_AI_GHI = re.compile(r"\b(?:ai|may nao|nguoi nao) (?:da |vua )?(?:ghi|nhap)\b|\b(?:hom nay|bua nay) (?:da )?ghi (?:nhung |duoc )?(?:gi|khoan nao)\b|\bxem (?:lai )?(?:cac |nhung )?(?:khoan|lan)? ?(?:da |vua )?ghi(?: hom nay)?$|\bda ghi (?:nhung )?gi\b")
_RE_GIO_NHAC = re.compile(r"\bnhac\b.{0,20}\bchot\b.{0,20}?\b(?:luc |vao )?(\d{1,2}) ?(?:gio|h|g)\b(?: ?(\d{2}))?(?P<buoi> (?:toi|dem|chieu|sang))?")
_RE_NHAC_MOT_LAN = re.compile(r"\b(?:mai|mot|ngay \d|thu (?:hai|ba|tu|nam|sau|bay)|chu nhat)\b")
_RE_DAU_NAM = re.compile(r"\b(?:tu )?dau nam\b")
_RE_LAY_THIEU = re.compile(r"^\s*(" + gn._TEN[1:-1] + r")\s+(?:lấy|mua|lấy hàng|mua hàng|đặt|ăn|uống|xài|dùng)\s+(.{1,40}?)[,\s]+(?:còn\s+|chưa\s+trả\s+|mới\s+)*(?:thiếu|nợ|chịu|chưa trả)\s+(\S*\d.*)$", re.I)
_RE_GOI_LA = re.compile(r"^(?:goi|keu|xung)(?: (?:toi|tui|minh|em|lai))*(?: (?:la|bang))? (?P<goi>chi|anh|co|chu|bac|ba|ong|di)\b(?P<ten>(?: [a-z]+){0,2})$")
_RE_DOI_NGANH = re.compile(r"^(?:doi|sua|chinh|sai) (?:lai )?(?:nganh|nghe)\b|\bnganh nay (?:sai|khong dung)\b")
_RE_NOI_NH = re.compile(r"^(?:em |toi |tui )?(?:muon )?(?:ket noi|noi|lien ket|them|kn)(?: (?:them|voi|cac))* (?:ngan hang|nh)\b|^(?:ket noi|lien ket)$|^noi (?:vietcombank|mb|bidv|agribank|acb|techcombank)")
_RE_XEM_HO_MAU = re.compile(r"^(?:cho )?(?:toi |tui |em )?(?:xem|coi|vao|thu|dung thu|xem thu|qua) (?:thu )?(?:ho|so|quan) mau$|^xem thu noi ngan hang$")
_RE_VE_SO = re.compile(r"^(?:ve|quay ve|quay lai|tro ve|tro lai|vao|mo) (?:lai )?so (?:cua )?(?:toi|tui|minh|em)$|^(?:ve|quay ve|tro ve|quay lai) (?:lai )?so(?: cu| cua toi| cua tui)?$")
_RE_VO_CHUA = re.compile(r"\b(?:vo|vao|toi|ve|nhan(?: duoc)?|chuyen)\b.{0,12}\bchua\b|\bco khoan\b.*\b(?:vao|vo|khong)\b|\btien vao\b.*\b(?:chua|bao nhieu|khong)\b|\bkhach .{0,20}\b(?:chuyen|ck)\b.*\b(?:chua|khong)\b")
_RE_THU_NGAY = re.compile(r"\b(?:thứ\s+(?:hai|ba|tư|năm|sáu|bảy|bẩy)|chủ\s+nhật)(?:\s+(?:vừa rồi|tuần trước|tuần rồi|rồi|này))?(?!\s*(?:triệu|trăm|ngàn|nghìn|chục|mươi))", re.I)
_RE_MAI_NGHI = re.compile(r"^(?:em oi )?(?:ngay )?(?P<n>mai|mot)(?: (?:em|toi|tui|chi|co|anh|quan|tiem|minh))* (?:nghi|dong cua)(?: ban| quan| tiem)?(?: (?:roi|nha|em|a))*$")
_RE_HOAN = re.compile(r"^(?:(?:hom nay|moi|vua|da) )*(?:hoan|tra)(?: lai)?(?: tien)?(?: lai)?(?: cho)? khach\b(?!.*\b(?:chua|bao nhieu|nhieu)\b)")
_RE_BAN_MON = re.compile(r"^(?:(?:hom nay|sang nay|chieu nay|nay|moi|em|toi|tui|chi) )*ban (?:duoc )?(\d{1,4}) (to|ly|phan|cai|suat|hop|o|cay|ky|kg|goi|trai|cap|don|chai|lon|bo|met|doi|con|bich|thung|qua|dia|cuon)\b.*\d")
_RE_GIA_DINH = re.compile(r"\b(?:mot|1|moi|ca) nam\b.*\bthue\b|\bthue\b.*\b(?:mot|1|moi|ca) nam\b")
_RE_CHI_LOI = re.compile(r"\bchi tieu\b|\btien chi\b|\b(?:da |tong )?chi (?:het |ra |tieu )?(?:duoc )?(?:bao nhieu|nhieu|gi|may)\b|\b(?:loi|lai|lo)\b.{0,14}\b(?:bao nhieu|nhieu|khong)\b|\bcon (?:du|lai)(?: duoc)? (?:bao nhieu|nhieu)\b|\bxem (?:khoan |tien )?chi\b")
_KHEN = {"ok", "oke", "okay", "ok em", "oke em", "da", "u", "uh", "um", "vang", "duoc roi", "tot", "tot qua", "hay", "hay qua", "gioi", "gioi qua", "tuyet", "tuyet voi", "xong", "xong roi", "hieu roi", "ro roi", "biet roi", "duoc do", "nhanh qua", "tien qua", "hay ghe"}
_RE_QUY = re.compile(r"\bquy (?:nay|[1-4]|truoc)\b")
_KY = (r"(?:hom kia|tuan (?:nay|truoc|roi|qua|ngoai)|thang (?:nay|truoc|roi|ngoai|qua|\d{1,2}(?: (?:nam )?20\d\d)?)|nam (?:nay|ngoai|truoc|roi|20\d\d)|quy (?:nay|truoc|[1-4])|ngay \d{1,2}(?: (?:thang )?\d{1,2})?|"
       r"(?:thu (?:hai|ba|tu|nam|sau|bay)|chu nhat)(?: (?:vua roi|tuan truoc|tuan roi|roi|nay))?)")
_DUOI = r"(?: (?:roi|vay|em|nha|a|ta|ha|the|tong cong|tat ca|het|tien|xi mi|toi gio|den gio|toi nay|den nay))*$"
_RE_BAN_KY = re.compile(rf"^(?:em oi |xi mi oi |em |xi mi )?(?P<ky>{_KY})(?: (?:em|toi|tui|chi|co|anh|chu|quan|tiem|minh|nha|tong|tong cong|toi gio|den gio|den nay|toi nay))* (?:ban|thu|vo|kiem|vao)(?: hang)?(?: duoc)?"
                        rf"(?: tong cong| tong| het)? (?:bao nhieu|nhieu)(?: tien)?{_DUOI}|^(?:ban|thu|kiem) (?:duoc )?(?:bao nhieu|nhieu)(?: tien)?(?: trong)? (?P<ky2>{_KY}){_DUOI}"
                        rf"|^(?:tong ket|tong cong|tong|doanh thu|tien ban|cong)(?: cua| tien| ban)* (?P<ky3>{_KY})(?: (?:duoc |la )?(?:bao nhieu|nhieu))?{_DUOI}")
_RE_TONG_NGAY = re.compile(rf"^(?:em oi |xi mi oi |em )?(?:xem )?(?:tong ket|tong cong|tong|doanh thu|tien ban)(?: cua| tien| ban| ngay)* (?P<ngay>hom nay|bua nay|hom qua|bua qua)(?: (?:duoc |la )?(?:bao nhieu|nhieu))?{_DUOI}")
_RE_SO_SANH = re.compile(r"^(?:em oi |xi mi oi |em )?(?:ban )?(?P<k>tuan nay|thang nay|quy nay|nam nay)\b.{0,24}\bso (?:voi|sanh)\b.{0,16}\b(?:truoc|roi|ngoai)\b|^so (?:voi|sanh)(?: voi)? (?P<k2>tuan|thang|quy|nam) (?:truoc|roi|ngoai)\b")
_RE_NGAY_NHAT = re.compile(r"\bngay nao\b.*\b(?:nhieu|chay|dong|cao|dat|it|e|vang|thap) nhat\b|\bngay (?:ban )?(?:chay|dong|nhieu|vang|e|it) nhat\b")
_THU = {"hai": 0, "ba": 1, "tu": 2, "nam": 3, "sau": 4, "bay": 5}


class HoMoi:
    """Phần thêm vào KenhZalo (qua ThemMoi). Dùng: self.may_chu, self.so, self.kn, self.gui."""
    CACH_MOI = "chủ hộ mời coi chung"  # cách liên kết của máy vào sổ bằng mã chủ hộ mời (người nhà)


    # ---------------------------------------------------------------- lưu, nạp hộ tự mở sổ
    def _ho_moi_luu(self):
        return (self.may_chu.doc().get("xi_mi") or {}).get("ho_moi") or {}

    def nap_ho_moi(self):
        """Bật bot: đưa các hộ tự mở sổ vào bảng tra trước khi nhớ lại các máy đã liên kết."""
        for ma, h in self._ho_moi_luu().items():
            try:
                dang_ky(ma, h)
            except Exception as e:  # noqa: BLE001 – một hộ hỏng không được làm bot không bật
                print(f"Bỏ qua một sổ hỏng: {type(e).__name__}", flush=True)

    @staticmethod
    def _la_so_rieng(ma):
        return bool(ma) and bool((HO_MAU.get(ma) or {}).get("rieng"))

    def _co_so(self, ma):
        """Có gì để trả lời khi chưa nối ngân hàng: hộ tự mở sổ, hoặc hộ đã ghi tay, đã gửi sao kê."""
        return self._la_so_rieng(ma) or bool(self.kn.sao_ke_cua(ma)) or bool(self.so.ghi_tay(ma))

    def _sua_ho_moi(self, ma, **moi):
        with self.may_chu._sua() as d:
            h = d.setdefault("xi_mi", {}).setdefault("ho_moi", {}).get(ma)
            if h is None:
                return
            h.update(moi)
            h = dict(h)
        dang_ky(ma, h)

    def _xoa_ho_moi(self, ma):
        if not self._la_so_rieng(ma):
            return
        with self.may_chu._sua() as d:
            x = d.setdefault("xi_mi", {})
            (x.get("ho_moi") or {}).pop(ma, None)
            for c in [c for c, m in (x.get("ve_so") or {}).items() if m == ma]:
                x["ve_so"].pop(c)
        go_ra(ma)

    def _ngay_mo_so(self, ma):
        n = (self._ho_moi_luu().get(ma) or {}).get("ngay")
        return date.fromisoformat(n) if n else None

    def _dan_do_ai(self, p):
        """Sổ khách tự mở có thể là số thật: lần đầu gửi ảnh, PDF thì nói rõ AI bên ngoài đọc. Trả câu dặn (một lần), không thì ""."""
        ma = p.get("ho")
        if not self._la_so_rieng(ma) or self.so.da_gui(ma, "dan_do_ai"):
            return ""
        self.so.danh_dau_gui(ma, "dan_do_ai")
        return f"\n_🔒 AI bên ngoài đọc tệp này giúp em. Đây là bản dự thi, {self._xung(p)[0]} đừng gửi giấy tờ thật của người khác nha._"

    # xem hộ mẫu rồi quay về sổ của mình
    def _ve_so(self, chat_id):
        ma = ((self.may_chu.doc().get("xi_mi") or {}).get("ve_so") or {}).get(str(chat_id))
        return ma if self._la_so_rieng(ma) else None

    def _nho_ve_so(self, chat_id, ma):
        if self._la_so_rieng(ma):
            with self.may_chu._sua() as d:
                d.setdefault("xi_mi", {}).setdefault("ve_so", {})[str(chat_id)] = ma
                # nhớ máy này vào sổ bằng cách nào: người nhà (mã mời) quay về vẫn là người nhà, không thành chủ quán
                cach = ((d.get("lien_ket") or {}).get(str(chat_id)) or {}).get("cach") or ""
                d["xi_mi"].setdefault("ve_so_cach", {})[str(chat_id)] = cach

    def _quay_ve_so(self, chat_id, p, now):
        ma = self._ve_so(chat_id)
        if not ma:
            return False
        self.kn.huy_cho(chat_id=chat_id)
        with self.may_chu._sua() as d:
            (d["xi_mi"].get("ve_so") or {}).pop(str(chat_id), None)
            cach = (d["xi_mi"].get("ve_so_cach") or {}).pop(str(chat_id), "")
        p.update(self._phien_moi(ma))
        self.may_chu.lien_ket(chat_id, ma, cach if cach == self.CACH_MOI else "quay về sổ của mình")
        p["lan_cuoi"] = now
        g, G = self._xung(p)
        self.gui(chat_id, f"Dạ em mở lại sổ **{self._goc.ten_quay(ma)}**. Sổ vẫn còn nguyên. Nhắn **chốt** để xem hôm nay.")
        return True

    # ---------------------------------------------------------------- mở sổ (máy chưa liên kết)
    HOI_MO_SO = ("Em mở sổ liền, không cần nối ngân hàng. Bạn cho em biết **tên và bán gì**, nhắn một câu như:\n**chị Hạnh bán bún bò**\n\n"
                 "_Em chỉ giữ câu này và những gì bạn ghi vào sổ. Trả lời là bạn đồng ý; muốn xóa thì nhắn **hủy liên kết**._")

    def _viec_ghi(self, cau, t):
        """Người mới nhắn thẳng một việc ghi sổ ("tiền mặt hôm nay 1tr2", "chốt", "cô Tư nợ 200k") → True."""
        import them_26_12 as tm
        if not re.search(r"[a-z]", t) or lk.chuan_sdt(cau)[0]:
            return False
        c = self.viet_lai(tm.chuan_viet_tat(cau))
        t2 = self._goc.chuan_lenh(c)
        m = tm._RE_CHOT.match(t2)
        if m and "thang" not in t2.split() and (not m.group("con").strip() or tm.tien_mat_tra_loi(m.group("con")) is not None):
            return True
        if _RE_DAU_NAM.search(t2) and gn.cac_so_tien(re.sub(r"năm", " ", c)):
            return True
        if doc_tin_ngan_hang(cau, self.gio()) or gn.nen_tach(c, t2) or tm.doc_khoan_chi(c) or tm.chi_la_so_tien(c) or self._ban_tron(c):
            return True
        lnh = self._goc.lenh_xi_mi(t2, bo_dau(c).lower())
        if lnh and lnh[0] in ("ghi_tien_mat", "ghi_tien_vi"):
            return True
        return bool(gn.cac_so_tien(c)) and tm.quy_tac_chac(c) and not _RE_VO_CHUA.search(t2)

    def _mo_so(self, chat_id, p, cau, t, now):
        """Các tin của người chưa có sổ. Trả True nếu đã xử lý."""
        lkp = p.get("lk") or {}
        ma_so = lk.tach_ma(cau)  # mã mời, mã trên phiếu: "K7M-4TR" không phải 4 triệu
        if ma_so and ("-" in cau and lk.la_ma_hop_le(ma_so) or self.may_chu.trang_thai_ma(ma_so) or any(h["ma_phieu"] == ma_so for h in list(lk.HO_LIEN_KET.values()))):
            return False
        if self._ve_so(chat_id) and (_RE_VE_SO.match(t) or t == "5"):
            return self._quay_ve_so(chat_id, p, now)
        if lkp.get("buoc") == "mo_so":
            if t in ("thoi", "khong", "0", "huy", "quay lai", "de sau"):
                p["lk"] = {"buoc": "chon_nh"}
                self.gui(chat_id, "Dạ, khi nào cần thì nhắn **mở sổ** nha.\n\n" + self._goc.MENU_NGAN_HANG)
                return True
            if t in ("1", "2", "3"):  # đổi ý, chọn ngân hàng
                p["lk"] = {"buoc": "chon_nh"}
                return False
            if self._viec_ghi(cau, t):  # nhắn thêm một việc nữa thay vì trả lời: giữ việc mới, hỏi lại
                lkp["cho"] = ("chu", cau)
                self.gui(chat_id, "Dạ em nhớ rồi. " + self.HOI_MO_SO.split("\n\n")[0])
                return True
            x = doc_gioi_thieu(cau)
            khoa = hd.tim(t, cau)
            if khoa and not (x["nghe"] and co_mon_ban(x["nghe"])):
                self.gui(chat_id, hd.cau(khoa, "bạn", "Bạn", t) + "\n\nGiờ bạn cho em biết tên và bán gì nha, ví dụ **chị Hạnh bán bún bò**.")
                return True
            for k in ("goi", "ten", "nghe"):
                x[k] = x[k] or lkp.get(k)
            if x["nghe"] and not x["ten"] and not co_mon_ban(x["nghe"]) and len(x["nghe"].split()) <= 2 and x["nghe"][:1].isupper() and not lkp.get("hoi_lai"):
                x["ten"], x["nghe"] = _hoa(x["nghe"].split()[-1]), None  # chỉ nhắn tên: "Hạnh"
            if x["nghe"] and not (co_mon_ban(x["nghe"]) or lkp.get("hoi_lai") or x["goi"] and x["ten"] or re.search(r"\b(ban|mo|lam|buon)\b", t)):
                x["nghe"] = None  # chữ lạ, chưa chắc là món bán ("ờ", "đúng"): hỏi lại một lần
            if not x["nghe"]:
                lkp.update(goi=x["goi"], ten=x["ten"], hoi_lai=True)
                ai = f"{x['goi'] or ''} {x['ten']}".strip() if x["ten"] else x["goi"] or "bạn"
                self.gui(chat_id, f"Dạ {ai}. Mình **bán gì** để em tính thuế cho đúng? Ví dụ **bún bò**, **tạp hóa**, **quần áo**, **cắt tóc**.")
                return True
            self._mo_so_xong(chat_id, p, x, now)
            return True
        if p.get("kn"):
            return False  # đang dở bước nối ngân hàng
        x = doc_gioi_thieu(cau) if len(t.split()) >= 3 and not re.search(r"\d|\b(?:no|thieu|tra|nhac|goi|hoi|mua|lay|cho|gui)\b", t) else {}
        if x.get("ten") and x.get("nghe") and (x.get("goi") or re.search(r"\b(?:ban|mo|lam)\b", t)) and co_mon_ban(x["nghe"]) and not hd.tim(t, cau) and not self._ve_so(chat_id):
            self._mo_so_xong(chat_id, p, x, now, da_bao=False)
            return True
        viec = _RE_MO_SO.match(t)
        if viec and hd.tim(t, cau) not in (None, "ngan_hang_that", "goi_lai", "la_gi", "cai_giup"):
            return False
        if viec or self._viec_ghi(cau, t):
            if self._ve_so(chat_id):
                self._quay_ve_so(chat_id, p, now)
                if not viec:
                    self._xu_ly_chu(chat_id, p, cau, now)
                return True
            self._bat_dau_mo_so(chat_id, p, None if viec else ("chu", cau))
            return True
        return False

    def _bat_dau_mo_so(self, chat_id, p, cho=None):
        moi = not p.get("lk")
        p["lk"] = dict(buoc="mo_so", cho=cho)
        dau = "Chào bạn! Em là **Xì Mi**, trợ lý AI giữ sổ bán hàng, **không phải ngân hàng**, **không chuyển tiền được**.\n\n" if moi else ""
        self.gui(chat_id, dau + self.HOI_MO_SO)

    def _mo_so_xong(self, chat_id, p, x, now, da_bao=True):
        cho = (p.get("lk") or {}).get("cho")
        nghe = " ".join(x["nghe"].split())[:40]
        ma = "r" + secrets.token_hex(5)
        h = dict(goi=x["goi"] or "bạn", ten=x["ten"] or "", nghe=nghe, nganh=doan_nganh(nghe), luc=self.dong_ho_epoch(), ngay=now.date().isoformat())
        with self.may_chu._sua() as d:
            d.setdefault("xi_mi", {}).setdefault("ho_moi", {})[ma] = h
        dang_ky(ma, h)
        p.update(self._phien_moi(ma))
        self.may_chu.lien_ket(chat_id, ma, "tự mở sổ")
        p["lan_cuoi"] = now
        g, G = self._xung(p)
        dong = [f"✅ Em mở sổ rồi: **{self._goc.ten_quay(ma)}**. Chỉ Zalo này coi được.",
                f"Em tính thuế theo nhóm **{TEN_NGANH[h['nganh']]}**, không đúng thì nhắn **đổi ngành**." + ("" if x["ten"] else " Muốn em gọi cho phải thì nhắn **gọi tôi là chị Hạnh**.")]
        if not da_bao:
            dong.append(f"_Em là trợ lý AI, không phải ngân hàng. Em chỉ giữ câu này và những gì {g} ghi vào sổ; muốn xóa hết thì nhắn **hủy liên kết**._")
        if not cho:
            dong.append(f"\nGiờ {g} nhắn thử **tiền mặt hôm nay 1tr2**, hoặc gửi **ảnh lịch sử chuyển khoản**, **file sao kê**. Cuối ngày nhắn **chốt**.")
        self.gui(chat_id, "\n".join(dong))
        if cho and cho[0] == "chu":
            self._xu_ly_chu(chat_id, p, cho[1], now)
        elif cho and cho[0] == "anh":
            self._xu_ly_anh(chat_id, p, cho[1], now, cho[2], cho[3])
        elif cho and cho[0] == "tep":
            self._xu_ly_tep(chat_id, p, cho[1], now, cho[2])
    def _giu_viec(self, chat_id, p, viec, now):
        """Người chưa có sổ gửi ảnh, gửi file: tải về ngay (đường dẫn của Zalo mau hết hạn), hỏi mở sổ, mở xong đọc luôn."""
        url = viec[1] if viec[0] == "anh" else self._url_tep(viec[1])
        if url:
            try:
                self._tep_giu[url] = self.api.tai_tep(url, toi_da=10 * 1024 * 1024)
            except Exception as e:  # noqa: BLE001 – lát nữa tải lại, không được thì hỏi khách gửi lại
                print(f"Chưa tải trước được tệp: {type(e).__name__}", flush=True)
        if self._ve_so(chat_id):
            self._quay_ve_so(chat_id, p, now)
            (self._xu_ly_anh(chat_id, p, viec[1], now, viec[2], viec[3]) if viec[0] == "anh" else self._xu_ly_tep(chat_id, p, viec[1], now, viec[2]))
            return
        lkp = p.get("lk") or {}
        if lkp.get("buoc") == "mo_so":
            lkp["cho"] = viec
            self.gui(chat_id, "Dạ em nhận rồi. " + self.HOI_MO_SO.split("\n\n")[0])
            return
        self._bat_dau_mo_so(chat_id, p, viec)

    def _tai(self, url, **kw):
        """Tải tệp khách gửi; tệp đã tải sẵn lúc chờ mở sổ thì dùng luôn."""
        san = self._tep_giu.pop(url, None)
        return san if san else self.api.tai_tep(url, **kw)

    @staticmethod
    def _url_tep(msg):
        u = next((msg[k] for k in ("file_url", "url", "file") if isinstance(msg.get(k), str) and msg[k].lower().startswith("https://")), None)
        return u or ((msg["file"].get("url") or msg["file"].get("file_url")) if isinstance(msg.get("file"), dict) else None)

    # tên trên tài khoản quán dùng (sao kê): hỏi một lần cho mỗi tên
    def _nhan_ten_tk(self, ma, ten):
        h = self._ho_moi_luu().get(ma) or {}
        if not h.get("chu_tk"):
            self._sua_ho_moi(ma, chu_tk=str(ten)[:60])
        elif _thuong(ten) != _thuong(h["chu_tk"]):
            self._sua_ho_moi(ma, ten_khac=([*(h.get("ten_khac") or []), str(ten)[:60]])[-5:])

    def _ten_tk_quen(self, ma, ten):
        h = self._ho_moi_luu().get(ma) or {}
        return _thuong(ten) in {_thuong(x) for x in [h.get("chu_tk"), *(h.get("ten_khac") or [])] if x}

    # ---------------------------------------------------------------- tin của khách ĐÃ có sổ (gọi đầu _phan_them)
    def _phan_ho_moi(self, chat_id, p, cau, t, now):
        """Trả True nếu đã trả lời."""
        import them_26_12 as tm
        ma = p["ho"]
        g, G = self._xung(p)
        rieng = self._la_so_rieng(ma)
        dang_hoi = any(p.get(k) for k in ("cho_tach", "cho_sua", "cho_quen", "cho_anh", "cho_sk", "cho_ghi", "cho_so", "cho_ten_sk", "kn"))
        if p.get("cho_trung"):
            c, p["cho_trung"] = p["cho_trung"], None
            if t in ("1", "moi", "khoan moi", "ghi them", "them", "khac", "khoan khac", "ghi"):
                self.so.ghi_tien_mat(ma, date.fromisoformat(c["ngay"]), c["so"], nguon=c["nguon"], vi=c.get("vi") or "")
                if c.get("chot"):
                    self._chot(chat_id, p, now, ngay=date.fromisoformat(c["ngay"]))
                else:
                    self.gui(chat_id, f"Dạ em ghi thêm **{nv.tien(c['so'])}**.")
                return True
            if t in ("2", "0", "trung", "trung roi", "cung mot khoan", "bo", "bo qua", "khong", "thoi", "dung", "phai", "u"):
                if c.get("chot"):
                    self._chot(chat_id, p, now, ngay=date.fromisoformat(c["ngay"]))
                else:
                    self.gui(chat_id, "Dạ em không ghi thêm, sổ giữ nguyên.")
                return True
            self.gui(chat_id, f"ℹ️ Khoản **{nv.tien(c['so'])}** lúc nãy em **chưa ghi thêm**.")
        if p.get("cho_nganh"):
            p["cho_nganh"] = False
            nganh = {"1": "an_uong", "an uong": "an_uong", "2": "hang_hoa", "ban hang": "hang_hoa", "ban hang hoa": "hang_hoa", "hang hoa": "hang_hoa", "3": "dich_vu", "dich vu": "dich_vu"}.get(t)
            if nganh:
                self._sua_ho_moi(ma, nganh=nganh)
                tl = ct.TY_LE_NGANH[nganh]
                self.gui(chat_id, f"Dạ, từ giờ em tính theo nhóm **{TEN_NGANH[nganh]}**: trên 1 tỷ một năm thì GTGT {self._pt(tl['gtgt'])}, TNCN {self._pt(tl['tncn'])} phần vượt.")
                return True
        if p.get("cho_sua_so"):
            muc, p["cho_sua_so"] = p["cho_sua_so"], None
            so = tm.tien_mat_tra_loi(cau)
            if so:
                self._doi_so(chat_id, p, now, muc, so)
                return True
            if re.fullmatch(r"(?:xoa|bo|huy)(?: di| no| khoan do| luon| nha)*", t):
                m = self.so.xoa_muc(ma, muc)
                self.gui(chat_id, f"Dạ em xóa khoản **{nv.tien(int(m['so_tien']))}** rồi." if m else "Dạ khoản đó đã xóa rồi.")
                return True
        if _RE_VE_SO.match(t) and self._ve_so(chat_id):
            return self._quay_ve_so(chat_id, p, now)
        if _RE_DOI_SO.match(t):
            if rieng:
                self.gui(chat_id, f"Sổ **{self._goc.ten_quay(ma)}** đang mở sẵn rồi {g}. Cứ nhắn **tiền mặt 2 triệu** hoặc **chốt** là em ghi.\nCần làm lại từ đầu thì nhắn **hủy liên kết** trước nha.")
                return True
            if self._ve_so(chat_id):
                return self._quay_ve_so(chat_id, p, now)
            ten = self._goc.ten_quay(ma)  # đang xem hộ mẫu (hoặc sổ người nhà) mà muốn có sổ của mình
            p.update(self._phien_moi(None))
            self.may_chu.huy(chat_id, "rời sổ này để mở sổ riêng")
            p["lk"] = {"buoc": "mo_so", "cho": None}
            self.gui(chat_id, f"Dạ, em rời sổ **{ten}**. " + self.HOI_MO_SO)
            return True
        if re.fullmatch(r"(?:xoa|bo|huy) (?:cac |het )?(?:tin|khoan tu tin)(?: ngan hang)?(?: vua (?:ghi|dan|gui))?", t):
            bo = self.so.xoa_lo_cuoi(ma, "anh_nh")
            self.gui(chat_id, f"Dạ em xóa {len(bo)} khoản vừa ghi từ tin ngân hàng, tổng **{nv.tien(sum(int(m['so_tien']) for m in bo))}**." if bo else "Dạ chưa có khoản nào ghi từ tin ngân hàng.")
            return True
        if rieng and self._phan_so_rieng(chat_id, p, cau, t, now):
            return True

        # tin báo tiền vào của ngân hàng, dán nguyên văn
        x = doc_tin_ngan_hang(cau, now)
        if x:
            self._doc_tin_dan(chat_id, p, x, now)
            return True
        # "từ đầu năm 600 triệu", "từ đầu năm tiền mặt 200 triệu"
        if _RE_DAU_NAM.search(t) and not re.search(r"\b(bao nhieu|nhieu|the nao|chua)\b", t):
            con = re.sub(r"(?:từ\s+)?đầu\s+năm(?:\s+(?:tới|đến)\s+(?:giờ|nay|hôm nay|bây giờ))?|(?:tu\s+)?dau\s+nam(?:\s+(?:toi|den)\s+(?:gio|nay|hom nay|bay gio))?", " ", unicodedata.normalize("NFC", cau), flags=re.I)
            so = [v for _, _, v in gn.cac_so_tien(con)]
            if len(so) == 1 and 1_000_000 <= so[0] <= 100_000_000_000:
                self._ghi_dau_nam(chat_id, p, so[0], "tien_mat" if re.search(r"\btien mat\b", t) else "tat_ca", now)
                return True
        # "nhắc chốt lúc 9 giờ tối"
        m = _RE_GIO_NHAC.search(t)
        if m and not _RE_NHAC_MOT_LAN.search(t):
            self._dat_gio_nhac(chat_id, p, int(m.group(1)), (m.group("buoi") or "").strip())
            return True
        # "tháng này bán được bao nhiêu", "ngày nào bán nhiều nhất": cùng một cách cộng với chốt sổ và sổ doanh thu
        m = _RE_TONG_NGAY.match(t)
        if m:
            self._ban_ngay(chat_id, p, now, now.date() - timedelta(days="qua" in m.group("ngay").split()))
            return True
        m, m2 = _RE_BAN_KY.match(t), _RE_SO_SANH.match(t)
        if m or m2:
            k = self._khoang((m.group("ky") or m.group("ky2") or m.group("ky3")) if m else m2.group("k") or m2.group("k2") + " nay", now)
            if k:
                self._ban_ky(chat_id, p, now, k)
                return True
        if _RE_NGAY_NHAT.search(t) and "thue" not in t.split():
            m = re.search(_KY, t)
            self._ngay_nhat(chat_id, p, now, (self._khoang(m.group(0), now) if m else None) or self._khoang("thang nay", now), it=bool(re.search(r"\b(it|e|vang|thap) nhat\b", t)))
            return True
        so_c = gn.cac_so_tien(cau)
        m = _RE_THU_NGAY.search(unicodedata.normalize("NFC", cau))
        if m and so_c and re.search(r"\b(?:tien mat|momo|zalopay|tien vi)\b", t) and not re.search(r"\b(?:nhac|bao nhieu|nhieu|chua|khoan|xoa|xem)\b", t):
            k = self._khoang(_thuong(m.group(0)), now)  # "chủ nhật tiền mặt 2tr" → ngày chủ nhật vừa rồi, không phải hôm nay
            if k:
                c2 = unicodedata.normalize("NFC", cau)
                moi = " ".join((c2[:m.start()] + " " + c2[m.end():]).split()) + f" ngày {k['tu']:%d/%m}"
                if self._lenh_xi_mi(chat_id, p, moi, self._goc.chuan_lenh(moi), now):
                    return True
        if dang_hoi:
            return False
        if t in _KHEN and not p.get("nut_cho"):
            self.gui(chat_id, f"Dạ. Cuối ngày {g} nhớ nhắn em một chữ **chốt** nha.")
            return True
        m = _RE_MAI_NGHI.match(t)
        if m:
            d = now.date() + timedelta(days=1 if m.group("n") == "mai" else 2)
            self.so.dat_nghi_ngay(ma, [d])
            self.gui(chat_id, f"Dạ, em ghi **{nv.THU[d.isoweekday() + 1]} {d:%d/%m} nghỉ bán**, hôm đó em không nhắc chốt sổ.")
            return True
        if _RE_HOAN.match(t) and len(so_c) == 1:
            self.so.ghi_tra_hang(ma, now.date(), so_c[0][2])
            self.gui(chat_id, f"➖ Dạ em trừ **{nv.tien(so_c[0][2])}** tiền hoàn cho khách khỏi tiền bán hôm nay. Ghi nhầm thì nhắn **ai ghi hôm nay** để xem lại.")
            return True
        m = _RE_BAN_MON.match(t)
        if m and len(so_c) == 1 and not re.search(r"\b(?:bao nhieu|nhieu|no|thieu)\b", t):
            tong = int(m.group(1)) * so_c[0][2]
            if 1000 <= tong <= 500_000_000 and so_c[0][2] <= 50_000_000:
                self._hoi_tien_gi(chat_id, p, tong, now, dau=f"{m.group(1)} × {nv.tien(so_c[0][2])} = ")  # "bán 40 tô 45k": máy nhân giùm
                return True
        if _RE_GIA_DINH.search(t) and re.search(r"\b(?:ban|doanh thu|thu|vao)\b", t):
            so_n = [v for _, _, v in gn.cac_so_tien(re.sub(r"(?:một|1|mỗi|cả|mot|moi|ca)\s+(?:năm|nam)", " ", unicodedata.normalize("NFC", cau), flags=re.I)) if v >= 10_000_000]
            if len(so_n) == 1:
                self._thue_gia_dinh(chat_id, p, so_n[0], now)
                return True
        if _RE_CHI_LOI.search(t) and not self.kn.da_ket_noi(ma) and "thue" not in t.split() and "vay" not in t.split():
            m = re.search(_KY, t)
            self._chi_loi_ky(chat_id, p, now, (self._khoang(m.group(0), now) if m else None) or self._khoang(f"ngay {now.day}" if not re.search(r"\bhom qua\b", t) else f"ngay {(now - timedelta(days=1)).day}", now))
            return True
        if _RE_XOA_HET_TM.search(t):
            ngay = now.date() - timedelta(days=1 if re.search(r"\b(hom|bua) qua\b", t) else 0)
            ds = self.so.tien_mat(ma, ngay, ngay)
            for m in ds:
                self.so.xoa_muc(ma, m["id"])
            nao = "hôm nay" if ngay == now.date() else f"ngày {ngay:%d/%m}"
            self.gui(chat_id, (f"Dạ em xóa **{len(ds)} lần ghi** tiền mặt {nao}, tổng **{nv.tien(sum(int(m['so_tien']) for m in ds))}** ("
                               + ", ".join(nv.tien(int(m["so_tien"])) for m in ds) + f").\nNhắn lại số đúng, ví dụ **tiền mặt {nao} 1tr8**.") if ds else f"Dạ {nao} chưa ghi tiền mặt lần nào.")
            return True
        if _RE_AI_GHI.search(t) and "no" not in t.split():
            self._xem_lan_ghi(chat_id, p, now, now.date() - timedelta(days=1 if re.search(r"\b(hom|bua) qua\b", t) else 0))
            return True
        m = re.fullmatch(r"(?:xoa|bo|huy)(?: dong| khoan| so| cai| lan)? (\d{1,2})", t)
        if m and p.get("ds_ghi") and 1 <= int(m.group(1)) <= len(p["ds_ghi"]):
            muc = next((x for x in self.so.ghi_tay(ma) if x.get("id") == p["ds_ghi"][int(m.group(1)) - 1]), None)
            if muc and nv.nguon_cua(muc) in ("ban_chiu", "no_cu", "tra_hang"):
                self.gui(chat_id, f"Dòng này dính tới sổ nợ, xóa ở đây thì hai sổ lệch nhau. {G} nhắn, ví dụ **{muc.get('ten') or 'cô Tư'} trả nợ rồi**, hoặc chọn **Ghi nhầm** khi em hỏi.")
                return True
            muc = self.so.xoa_muc(ma, muc["id"]) if muc else None
            self.gui(chat_id, f"Dạ em xóa {self._ten_muc(muc)} **{nv.tien(int(muc['so_tien']))}** rồi. Nhắn **ai ghi hôm nay** để xem lại." if muc else "Dạ dòng đó đã xóa rồi.")
            return True
        # "à nhầm 1tr8"
        m = _RE_NHAM.match(t)
        if m:
            con = m.group("con").strip()
            s = _thuong(re.split(r"\b(?:nhầm|nham|lộn|lon|sai|lỡ tay)\b", unicodedata.normalize("NFC", cau), maxsplit=1, flags=re.I)[-1]) if con else ""
            so = tm.tien_mat_tra_loi(re.split(r"\b(?:nhầm|nham|lộn|lon|sai|lỡ tay)\b", unicodedata.normalize("NFC", cau), maxsplit=1, flags=re.I)[-1]) if con else None
            muc = self._vua_ghi(ma, chat_id)
            if so and muc:
                self._doi_so(chat_id, p, now, muc["id"], so)
                return True
            if not s and muc and len(t.split()) <= 6:
                p["cho_sua_so"] = muc["id"]
                self.gui(chat_id, f"Khoản vừa ghi là **{self._ten_muc(muc)} {nv.tien(int(muc['so_tien']))}**. Số đúng là bao nhiêu {g}? Muốn bỏ luôn thì nhắn **xóa**.")
                return True
        # khai thuế theo quý
        if _RE_QUY.search(t) and re.search(r"\b(thue|dong|nop|khai)\b", t):
            self._thue_quy(chat_id, p, now, t)
            return True
        return False

    @staticmethod
    def _pt(x):
        return f"{x * 100:g}%".replace(".", ",")

    def _phan_so_rieng(self, chat_id, p, cau, t, now):
        """Câu chỉ có ở hộ tự mở sổ."""
        ma = p["ho"]
        g, G = self._xung(p)
        if _RE_NOI_NH.match(t):
            self.gui(chat_id, f"Bản dự thi chưa nối được ngân hàng thật, nên em chưa đọc thẳng tài khoản của {g} được.\n• Khách chuyển khoản thì {g} gửi **ảnh lịch sử giao dịch**, "
                              f"**file sao kê**, hoặc **dán tin báo tiền vào** của ngân hàng, em đọc.\n• Muốn coi phần nối ngân hàng chạy ra sao thì nhắn **xem hộ mẫu**. Sổ của {g} em vẫn giữ.")
            return True
        if _RE_XEM_HO_MAU.match(t):
            self._nho_ve_so(chat_id, ma)
            p.update(self._phien_moi(None))
            self.may_chu.huy(chat_id, "tạm xem hộ mẫu")
            p["lk"] = {"buoc": "chon_nh"}
            self.gui(chat_id, f"Dạ em cất sổ của {g} lại. Lúc nào muốn mở thì nhắn **về sổ của tôi**.\n\n👉 Giờ {g} nối thử một ngân hàng giả lập, y như khách thật. Nhắn số:\n"
                              + "\n".join(f"{i} – {self._goc.ten_nh(nh)}" for i, nh in enumerate(self._goc.MA_NH, 1)))
            return True
        if _RE_DOI_NGANH.search(t):
            p["cho_nganh"] = True
            self.gui(chat_id, f"Quán {g} thuộc nhóm nào?\n1 – Ăn uống\n2 – Bán hàng hóa (mua về bán lại)\n3 – Dịch vụ (cắt tóc, sửa xe, giặt ủi…)")
            return True
        m = _RE_GOI_LA.match(t)
        if m:
            n = len((m.group("ten") or "").split())
            ten = " ".join(_hoa(w.strip(",.!").lower()) for w in cau.split()[-n:]) if n else ""
            goi = {"ba": "bà", **_GOI_KD}.get(m.group("goi"), "bạn")
            self._sua_ho_moi(ma, goi=goi, **({"ten": ten[:20]} if ten else {}))
            self.gui(chat_id, f"Dạ {goi} {ten}".rstrip() + ", em nhớ rồi.")
            return True
        if not self.kn.da_ket_noi(ma):
            m = re.match(r"^(?:(?:hom nay|bua nay|sang nay|chieu nay|toi nay|nay|khach|co|duoc|tien) )*(?:chuyen khoan|ck|quet ma|quet qr)\b(?!.*\b(?:chua|khong|bao nhieu|nhieu|cho|nham)\b)", t)
            so = gn.cac_so_tien(cau)
            if m and len(so) == 1:
                self.so.ghi_tien_mat(ma, now.date(), so[0][2], ghi_chu="chuyển khoản, chủ hộ báo", nguon="anh_nh")
                self.gui(chat_id, f"🏦 Đã ghi **{nv.tien(so[0][2])}** khách chuyển khoản hôm nay. Số này {g} báo, em không tự kiểm được. Ghi nhầm thì nhắn **nhầm** kèm số đúng.")
                return True
        return False

    # ---------------------------------------------------------------- bán được bao nhiêu trong tuần, tháng, quý, năm, một ngày bất kỳ
    @staticmethod
    def _khoang(ky, now):
        """Chữ chỉ khoảng thời gian (đã bỏ dấu) → dict(tu, den, ten, truoc=(tu, den, tên) để so cùng độ dài, nam=năm nếu là cả năm)."""
        nay = datetime(now.year, now.month, now.day)
        cuoi = lambda d: d - timedelta(seconds=1)  # noqa: E731
        dau_thang = lambda y, m: datetime(y + (m - 1) // 12, (m - 1) % 12 + 1, 1)  # noqa: E731
        w = ky.split()

        def mot_ngay(d):
            return dict(tu=d, den=min(now, cuoi(d + timedelta(days=1))), ten=("Hôm nay" if d == nay else f"{nv.THU[d.isoweekday() + 1]} {d:%d/%m}"), mot=True,
                        truoc=(d - timedelta(days=7), cuoi(d - timedelta(days=6)), f"{nv.THU[d.isoweekday() + 1].lower()} tuần trước đó"))
        try:
            if ky == "hom kia":
                return mot_ngay(nay - timedelta(days=2))
            if w[0] == "ngay":
                so = [int(x) for x in w if x.isdigit()]
                d = datetime(now.year, so[1] if len(so) > 1 else now.month, so[0])
                if d > nay:
                    d = datetime(now.year - 1, d.month, d.day) if len(so) > 1 else datetime(dau_thang(now.year, now.month - 1).year, dau_thang(now.year, now.month - 1).month, so[0])
                return mot_ngay(d)
            if w[0] in ("thu", "chu"):
                k = 6 if w[0] == "chu" else _THU[w[1]]
                lui = (now.weekday() - k) % 7
                lui = lui if lui or w[-1] == "nay" else 7
                if "tuan" in w:
                    lui = now.weekday() - k + 7
                return mot_ngay(nay - timedelta(days=lui))
            if w[0] == "tuan":
                t2 = nay - timedelta(days=now.weekday())
                if w[1] == "nay":
                    return dict(tu=t2, den=now, ten="Tuần này tới giờ", truoc=(t2 - timedelta(days=7), now - timedelta(days=7), "cùng lúc này tuần trước"))
                return dict(tu=t2 - timedelta(days=7), den=cuoi(t2), ten="Tuần trước", truoc=(t2 - timedelta(days=14), cuoi(t2 - timedelta(days=7)), "tuần trước nữa"))
            if w[0] in ("thang", "quy"):
                n = 1 if w[0] == "thang" else 3
                hien = now.month if n == 1 else (now.month - 1) // 3 + 1
                y, k = now.year, hien
                if w[1].isdigit():
                    k = int(w[1])
                    if not 1 <= k <= 12 // n:
                        return None
                    y = int(w[-1]) if len(w) > 2 else now.year - (k > hien)
                elif w[1] != "nay":
                    k = hien - 1
                a, b = dau_thang(y, (k - 1) * n + 1), dau_thang(y, k * n + 1)
                a0 = dau_thang(a.year, a.month - n)
                ten = f"{'Tháng' if n == 1 else 'Quý'} {(a.month - 1) // n + 1}" + (f"/{a.year}" if a.year != now.year else "")
                if a > now:
                    return None
                if b > now:
                    return dict(tu=a, den=now, ten=ten + " tới giờ", truoc=(a0, min(a0 + (now - a), cuoi(a)), f"cùng khoảng ngày {'tháng' if n == 1 else 'quý'} trước"))
                return dict(tu=a, den=cuoi(b), ten=ten, truoc=(a0, cuoi(a), f"{'tháng' if n == 1 else 'quý'} {(a0.month - 1) // n + 1}"))
            y = int(w[1]) if w[1].isdigit() else now.year - (w[1] != "nay")
            return dict(tu=datetime(y, 1, 1), den=min(now, datetime(y, 12, 31, 23, 59, 59)), ten=f"Năm {y}" + (" tới giờ" if y == now.year else ""), nam=y,
                        truoc=(datetime(y - 1, 1, 1), min(datetime(y - 1, 1, 1) + (now - datetime(y, 1, 1)), datetime(y - 1, 12, 31, 23, 59, 59)), "cùng khoảng ngày năm trước"))
        except (ValueError, KeyError, IndexError):
            return None

    def _ban_ky(self, chat_id, p, now, k):
        """Một con số cho tuần, tháng, quý, năm: cùng cách cộng với chốt sổ, sổ doanh thu, thuế."""
        import tach_bach as tb
        import thue_ho as th
        ma = p["ho"]
        g, G = self._xung(p)
        gd, ghi = self.kn.giao_dich_ho(ma, now)[0], self.so.ghi_tay(ma)
        co_nh = bool(self.kn.da_ket_noi(ma) or self.kn.sao_ke_cua(ma))
        s = tb.so_doanh_thu(gd, ghi, k["tu"].date(), k["den"].date())
        cong = lambda *kh: sum(x.get(y, 0) for x in s["dong"] for y in kh)  # noqa: E731
        tong = s["tong"]
        d = None
        if k.get("nam"):
            d = th.doanh_thu_nam(gd, k["nam"], k["den"], ghi)
            if d["tong"] <= ct.nguong(k["nam"])["mien"] and self._chua_biet_dau_nam(ma, k["nam"]):
                self.gui(chat_id, self._tin_chua_du(ma, d, k["nam"], g, G))
                return
            tong = d["tong"]
        if not tong:
            self.gui(chat_id, (self._thieu_nh(ma) + "\n" if self._thieu_nh(ma) else "") + f"{k['ten']} em chưa có số nào của {g}." + (f" {G} mở sổ từ {self._ngay_mo_so(ma):%d/%m}." if self._la_so_rieng(ma) else ""))
            return
        ck, dong = cong("ck", "san"), f"{k['ten']} {g} bán được **{nv.tien(tong)}**"
        if co_nh and k.get("truoc") and len(gd) and gd["thoi_gian"].min() <= k["truoc"][0] + timedelta(days=1):
            v = gd[(gd["thoi_gian"] >= k["truoc"][0]) & (gd["thoi_gian"] <= k["truoc"][1]) & gd["loai"].isin(["ban_hang", "san_tmdt"])]
            cu = int(v["so_tien"].sum()) if len(v) else 0
            lech = round((ck - cu) * 100 / cu) if cu else 0
            if abs(lech) >= 3:
                dong += f". Chuyển khoản {'nhiều' if lech > 0 else 'ít'} hơn {k['truoc'][2]} {abs(lech)}%"
        elif not co_nh and k.get("truoc"):  # sổ toàn ghi tay: so tổng của hai khoảng, chỉ khi khoảng trước có đủ số
            cu = tb.so_doanh_thu(gd, ghi, k["truoc"][0].date(), k["truoc"][1].date())
            lech = round((tong - cu["tong"]) * 100 / cu["tong"]) if cu["tong"] and len(cu["dong"]) >= len(s["dong"]) * 0.8 else 0
            if abs(lech) >= 3:
                dong += f", {'nhiều' if lech > 0 else 'ít'} hơn {k['truoc'][2]} {abs(lech)}%"
        dong = [dong + "."]
        phan = [(ck, "chuyển khoản"), (cong("tien_mat"), "tiền mặt"), (cong("tien_vi"), "tiền ví"), (cong("ban_chiu"), "bán thiếu"), (cong("no_cu"), "nợ cũ khách trả"),
                (cong("anh_nh"), "ngân hàng chưa nối" if co_nh else f"chuyển khoản {g} báo"), ((d or {}).get("dau_ky", 0), f"số {g} báo từ đầu năm")]
        co = [f"{ten} {nv.tien(x)}" for x, ten in phan if x] + ([f"trừ hàng trả lại {nv.tien(cong('tra_hang'))}"] if cong("tra_hang") else [])
        if len(co) > 1:
            dong.append("Gồm " + "; ".join(co) + ".")
        elif co_nh and not cong("tien_mat"):
            cach = "từ đầu năm tiền mặt 200 triệu" if k.get("nam") == now.year else f"tiền mặt ngày {k['den']:%d/%m} 1tr2" if k.get("mot") else ""
            dong.append("Toàn là chuyển khoản, chưa có tiền mặt." + (f" {G} nhớ được thì nhắn **{cach}**." if cach else ""))
        if co_nh and len(gd):
            them = self._theo_nh_gio(gd, k["tu"], k["den"])
            if them:
                dong.append(them)
        if not k.get("mot") and len(s["dong"]) > 1:
            x = max(s["dong"], key=lambda y: y["tong"])
            dong.append(f"Bán nhiều nhất là {nv.THU[x['ngay'].isoweekday() + 1]} {x['ngay']:%d/%m}: {nv.tien(x['tong'])}.")
        if k.get("nam") == now.year:
            mien = ct.nguong(now.year)["mien"]
            dong.append(f"Còn cách mốc 1 tỷ **{nv.tien(mien - tong)}**." if tong <= mien else "**Đã vượt mốc 1 tỷ**. Nhắn **thuế năm nay** để xem phải làm gì.")
        if self._thieu_nh(ma):
            dong.append(self._thieu_nh(ma))
        self.gui(chat_id, "\n".join(dong))

    def _chi_loi_ky(self, chat_id, p, now, k):
        """Sổ ghi tay: bán bao nhiêu, chi bao nhiêu, còn lại bao nhiêu trong một khoảng."""
        import tach_bach as tb
        ma = p["ho"]
        g, G = self._xung(p)
        ban = tb.so_doanh_thu(self.kn.giao_dich_ho(ma, now)[0], self.so.ghi_tay(ma), k["tu"].date(), k["den"].date())["tong"]
        ds = self.so.ghi_tay(ma, k["tu"].date(), k["den"].date(), nguon="chi")
        if not ds:
            self.gui(chat_id, f"{k['ten']} {g} bán **{nv.tien(ban)}**, chưa ghi khoản chi nào nên em chưa tính được còn lại bao nhiêu.\nMua gì, trả gì thì nhắn em, ví dụ **mua thịt 1tr8**.")
            return
        chi = sum(int(m["so_tien"]) for m in ds)
        gop = {}
        for m in ds:
            ten = str(m.get("ghi_chu") or "khoản chi").strip() or "khoản chi"
            gop[ten] = gop.get(ten, 0) + int(m["so_tien"])
        lon = sorted(gop.items(), key=lambda x: -x[1])
        self.gui(chat_id, f"{k['ten']} {g} bán **{nv.tien(ban)}**, chi **{nv.tien(chi)}**, còn lại **{'−' if chi > ban else ''}{nv.tien(abs(ban - chi))}**.\n"
                 + "\n".join(f"• {ten}: {nv.tien(v)}" for ten, v in lon[:5]) + (f"\n• và {len(lon) - 5} khoản khác" if len(lon) > 5 else "")
                 + f"\n_Chưa trừ khoản {g} chưa ghi, nên chưa phải tiền lời cuối cùng._")

    def _thue_gia_dinh(self, chat_id, p, so, now):
        """"bán 1 tỷ 2 một năm thì đóng thuế bao nhiêu": tính theo nhóm ngành của quán."""
        import thue_ho as th
        g, G = self._xung(p)
        nganh = ct.NGANH_HO.get(p["ho"], "khac")
        nam, mien = now.year, ct.nguong(now.year)["mien"]
        if so <= mien:
            self.gui(chat_id, f"Bán **{nv.tien(so)}** một năm thì **không phải nộp thuế**, vì chưa quá 1 tỷ. {G} chỉ báo doanh thu một lần, chậm nhất **{ct.han_thong_bao_doanh_thu(nam):%d/%m/%Y}**.")
            return
        t = th.uoc_tinh_thue(so, nganh, nam)
        self.gui(chat_id, f"Bán **{nv.tien(so)}** một năm, nhóm {TEN_NGANH.get(nganh, 'khác')}, thì thuế khoảng **{nv.tien(t['tong'])}** một năm:\n• GTGT trên toàn bộ tiền bán: {nv.tien(t['gtgt'])}\n"
                 + (f"• TNCN trên phần vượt 1 tỷ: {nv.tien(t['tncn'])}" if t["tncn"] is not None else "• TNCN: trên 3 tỷ tính theo tiền lời, em chưa tính được")
                 + (f"\nKhoản nào xuất hóa đơn thì được giảm, ít nhất còn khoảng {nv.tien(t['tong_hd'])}." if t["giam_gtgt"] else "") + f"\n_Số ước tính cho năm {nam}, {g} tự khai._")

    def _ngay_nhat(self, chat_id, p, now, k, it=False):
        """"ngày nào bán nhiều nhất": ba ngày đứng đầu của khoảng thời gian, và thứ nào trong tuần thường đông."""
        import tach_bach as tb
        ma = p["ho"]
        g, G = self._xung(p)
        s = tb.so_doanh_thu(self.kn.giao_dich_ho(ma, now)[0], self.so.ghi_tay(ma), k["tu"].date(), min(k["den"], now).date())
        ds = [x for x in s["dong"] if x["ngay"] != now.date() or not it]  # hôm nay chưa bán xong, không tính là ngày ế
        if len(ds) < 2:
            self.gui(chat_id, f"{k['ten']} em mới có số của {len(ds)} ngày, chưa đủ để so. {G} chốt sổ thêm vài bữa rồi hỏi lại em nha.")
            return
        dau = sorted(ds, key=lambda x: x["tong"], reverse=not it)[:3]
        theo = {}
        for x in ds:
            theo.setdefault(x["ngay"].isoweekday() + 1, []).append(x["tong"])
        tb_thu = {a: sum(b) / len(b) for a, b in theo.items() if len(b) >= 2}
        them = ""
        if len(tb_thu) >= 5:
            a = (min if it else max)(tb_thu, key=tb_thu.get)
            them = f"\nTính trung bình thì **{nv.THU[a]}** {'vắng' if it else 'đông'} nhất, {nv.tien_lam_tron(tb_thu[a])} một ngày."
        self.gui(chat_id, f"{k['ten']} {g} bán {'ít' if it else 'nhiều'} nhất:\n" + "\n".join(f"{i}. {nv.THU[x['ngay'].isoweekday() + 1]} {x['ngay']:%d/%m}: **{nv.tien(x['tong'])}**" for i, x in enumerate(dau, 1)) + them)

    # ---------------------------------------------------------------- ghi trùng, sửa khoản vừa ghi, xem ai ghi
    TEN_NGUON = {"tien_mat": "tiền mặt", "vi": "tiền ví", "chi": "chi", "ban_chiu": "bán thiếu", "no_cu": "nợ cũ khách trả", "tra_hang": "khách trả hàng", "anh_nh": "chuyển khoản"}

    def _ten_muc(self, m):
        return self.TEN_NGUON.get(nv.nguon_cua(m), "khoản")

    def _may_nao(self, m, chat_id):
        return "máy này" if m.get("may") in (None, self._goc.ma_may(chat_id)) else "máy khác"

    def _luc(self, m):
        return datetime.fromtimestamp(m.get("luc") or 0, self._goc.TZ).strftime("%H:%M")

    def _hoi_neu_trung(self, chat_id, p, ngay, so, nguon="tien_mat", vi="", chot=False):
        """Số này hôm đó đã ghi rồi (máy khác ghi, hoặc máy này vừa ghi trong 10 phút) → hỏi lại, trả True."""
        may = self._goc.ma_may(chat_id)
        for m in reversed(self.so.ghi_tay(p["ho"], ngay, ngay, nguon=nguon)):
            khac = m.get("may") not in (None, may)
            if int(m["so_tien"]) == int(so) and (khac or self.dong_ho_epoch() - (m.get("luc") or 0) <= PHUT_TRUNG * 60):
                p["cho_trung"] = dict(so=int(so), ngay=ngay.isoformat(), nguon=nguon, vi=vi, chot=chot)
                p["nut_cho"], p["chot"] = [], None
                ai = "một máy khác coi chung sổ này" if khac else "máy này"
                self.gui(chat_id, f"⚠️ **{nv.tien(int(so))}** {self.TEN_NGUON[nguon]} {ngay:%d/%m} đã được {ai} ghi lúc {self._luc(m)}. Đây là:\n1 – Khoản khác, ghi thêm\n2 – Cùng một khoản, đừng ghi nữa")
                return True
        return False

    def _vua_ghi(self, ma, chat_id, phut=30):
        """Lần ghi tay gần nhất của máy này trong 30 phút (tiền mặt, ví, chi, chuyển khoản báo tay)."""
        may, e, ra = self._goc.ma_may(chat_id), self.dong_ho_epoch(), None
        for m in self.so.ghi_tay(ma):
            if (nv.nguon_cua(m) in ("tien_mat", "vi", "chi") or nv.nguon_cua(m) == "anh_nh" and not m.get("dau_vet")) and m.get("may") in (None, may) \
                    and 0 <= e - (m.get("luc") or 0) <= phut * 60 and (ra is None or (m.get("luc") or 0) >= (ra.get("luc") or 0)):
                ra = m
        return ra

    def _doi_so(self, chat_id, p, now, muc, so):
        m = self.so.sua_muc(p["ho"], muc, int(so))
        if not m:
            self.gui(chat_id, "Dạ khoản đó đã xóa rồi, " + self._xung(p)[0] + " ghi lại giúp em nha.")
            return
        self.gui(chat_id, f"✏️ Dạ em sửa {self._ten_muc(m)} từ {nv.tien(m['cu'])} thành **{nv.tien(int(so))}**." + (" Nhắn **chốt** để xem lại tổng." if m["ngay"] == now.date().isoformat() else ""))

    def _xem_lan_ghi(self, chat_id, p, now, ngay):
        g, G = self._xung(p)
        ds = [m for m in self.so.ghi_tay(p["ho"], ngay, ngay) if nv.nguon_cua(m) != "dau_ky"]
        nao = "Hôm nay" if ngay == now.date() else f"Ngày {ngay:%d/%m}"
        if not ds:
            self.gui(chat_id, f"Dạ {nao.lower()} chưa ai ghi khoản nào. Nhắn **tiền mặt {'hôm nay' if ngay == now.date() else f'ngày {ngay:%d/%m}'} 1tr2** là em ghi.")
            return
        p["ds_ghi"] = [m["id"] for m in ds[-12:]]
        dong = "\n".join(f"{i}. {self._luc(m)} {self._ten_muc(m)} **{nv.tien(int(m['so_tien']))}**" + (f" ({m['ten'] if m.get('ten') else m['ghi_chu'][:30]})" if m.get("ten") or nv.nguon_cua(m) == "chi" and m.get("ghi_chu") else "")
                         + f", {self._may_nao(m, chat_id)} ghi" for i, m in enumerate(ds[-12:], 1))
        self.gui(chat_id, f"📒 {nao} đã ghi **{len(ds)} lần**:\n{dong}\nSai dòng nào thì nhắn, ví dụ **xóa dòng {len(ds[-12:])}**.")

    # ---------------------------------------------------------------- tin báo tiền vào dán vào
    def _doc_tin_dan(self, chat_id, p, x, now):
        ma = p["ho"]
        g, G = self._xung(p)
        if not x["cac_khoan"]:
            self.gui(chat_id, f"Tin này là tiền **ra** {nv.tien(x['ra'][0])}, không phải tiền bán. Muốn ghi tiền chi thì nhắn, ví dụ **chi {nv.so(x['ra'][0] // 1000)}k tiền hàng**." if x["ra"]
                     else "Dạ em không thấy số tiền vào trong tin này.")
            return
        nh_bd = _thuong(x["ngan_hang"])
        cu = p.get("cho_anh") if (p.get("cho_anh") or {}).get("tu") else None  # đang chờ trả lời tin dán trước: gộp lại hỏi một lần
        ds, trung = list(cu["ds"]) if cu else [], 0
        co_san = len(ds)
        for k in x["cac_khoan"]:
            d = datetime.strptime(k["ngay"], "%d/%m/%Y").date() if k["ngay"] else None
            khong_ngay = d is None
            d = d if d and d <= now.date() else now.date()
            vet = f"{nh_bd}|{d.isoformat()}|{k.get('gio') or ''}|{k['so_tien']}"
            if self.so.da_co_dau_vet(ma, vet) or any(y["dau_vet"] == vet for y in ds):
                trung += 1
                continue
            ds.append(dict(k, ngay_d=d.isoformat(), khong_ngay=khong_ngay, dau_vet=vet))
        if len(ds) == co_san:
            self.gui(chat_id, "Dạ tin này em đọc rồi, nên không ghi lại." if co_san else "Dạ tin này em **đã ghi rồi**, nên không ghi lại.")
            return
        ten_nh = x["ngan_hang"] if not cu or cu["nh"] == x["ngan_hang"] else ""
        p["cho_anh"], p["nut_cho"], p["cho_tach"] = dict(nh=ten_nh, ds=ds, tu="từ tin ngân hàng"), [], None

        def mot(y):
            return (f"{y['ngay_d'][8:10]}/{y['ngay_d'][5:7]}" + (f" {y['gio']}" if y.get("gio") else "") + f" · **{nv.tien(y['so_tien'])}**" + (f" · “{y['noi_dung']}”" if y.get("noi_dung") else "")
                    + (" _(không thấy ngày, tính hôm nay)_" if y["khong_ngay"] else ""))
        ten = f" **{ten_nh}**" if ten_nh else ""
        dau = f"✂️ Tin{ten} này có tiền vào:\n{mot(ds[0])}\n\n1 – Ghi vào tiền bán\n0 – Không phải tiền bán" if len(ds) == 1 else \
            (f"✂️ Em đọc được **{len(ds)} khoản tiền vào**{ten}:\n" + "\n".join(f"{i}. {mot(y)}" for i, y in enumerate(ds, 1)) + f"\nTổng **{nv.tien(sum(y['so_tien'] for y in ds))}**."
             "\n\n1 – Ghi hết vào tiền bán\n**bỏ 2** – bỏ khoản 2, ghi phần còn lại\n0 – Không ghi")
        self.gui(chat_id, dau + (f"\n_({trung} khoản đã ghi trước, em bỏ qua.)_" if trung else ""))

    # ---------------------------------------------------------------- doanh thu từ đầu năm, trước khi dùng Xì Mi
    def _moc_dau_nam(self, ma, kieu, now):
        """Số "từ đầu năm" tính tới hết ngày nào: hôm trước ngày mở sổ (hộ tự mở) / hôm trước lần ghi tiền mặt đầu tiên của năm."""
        dau = date(now.year, 1, 1)
        mo = self._ngay_mo_so(ma)
        ngay = [date.fromisoformat(m["ngay"]) for m in self.so.ghi_tay(ma) if nv.nguon_cua(m) == "tien_mat" and m["ngay"][:4] == str(now.year)]
        moc = min([x for x in ([mo] if mo and mo.year == now.year else []) + (ngay if kieu == "tien_mat" or not mo else [])] or [now.date()])
        return max(dau, moc - timedelta(days=1))

    def _ghi_dau_nam(self, chat_id, p, so, kieu, now):
        ma = p["ho"]
        g, G = self._xung(p)
        den = self._moc_dau_nam(ma, kieu, now)
        self.so.dat_dau_ky(ma, now.year, so, kieu, den)
        import thue_ho as th
        d = th.doanh_thu_nam(self.kn.giao_dich_ho(ma, now)[0], now.year, now, self.so.ghi_tay(ma))
        mien = ct.nguong(now.year)["mien"]
        self.gui(chat_id, f"Dạ em ghi: từ đầu năm tới {den:%d/%m} {g} {'có tiền mặt' if kieu == 'tien_mat' else 'bán'} khoảng **{nv.tien(so)}**, số {g} báo.\nCả năm giờ là **{nv.tien(d['tong'])}**, "
                 + (f"còn cách mốc 1 tỷ **{nv.tien(mien - d['tong'])}**." if d["tong"] <= mien else "**đã vượt mốc 1 tỷ**. Nhắn **thuế năm nay** để xem phải làm gì.") + "\n_Nhớ ra số khác thì nhắn lại, em lấy số sau._")

    def _dau_nam_da_bao(self, ma, nam):
        return (self.so._doc("cai_dat").get(ma) or {}).get("dau_ky", {}).get(str(nam))

    def _chua_biet_dau_nam(self, ma, nam):
        return self._la_so_rieng(ma) and bool(thieu_dau_nam(self.may_chu, ma, nam))

    def _tin_chua_du(self, ma, d, nam, g, G):
        """Trả lời "thuế năm nay" khi chưa biết số từ đầu năm."""
        mo = self._ngay_mo_so(ma)
        han = ct.han_thong_bao_doanh_thu(nam)
        if mo.year > nam:
            return (f"🧾 {G} mở sổ từ {mo:%d/%m/%Y} nên em **chưa có số năm {nam}**. {G} gửi file sao kê năm {nam}, em cộng giúp.\nMốc cần nhớ: cả năm **từ 1 tỷ trở xuống thì không phải nộp**, "
                    f"chỉ báo doanh thu chậm nhất **{han:%d/%m/%Y}**.")
        return (f"🧾 Từ ngày mở sổ ({mo:%d/%m}) {g} bán được **{nv.tien(d['tong'])}**.\nEm **chưa biết từ đầu năm {nam}** {g} bán bao nhiêu, nên chưa nói được có phải nộp thuế không. {G} nhắn, ví dụ "
                f"**từ đầu năm 600 triệu**, nhớ khoảng thôi cũng được.\nMốc cần nhớ: cả năm **từ 1 tỷ trở xuống thì không phải nộp**, chỉ báo doanh thu chậm nhất **{han:%d/%m/%Y}**.")

    def _dong_ca_nam(self, ma, d, now, g):
        """Dòng "Cả năm" của tin chốt sổ: nói thật phần nào chưa có."""
        mien = ct.nguong(now.year)["mien"]
        if d["tong"] > mien:
            return f"\nCả năm: {nv.tien(d['tong'])}, **đã vượt mốc 1 tỷ**. Nhắn **thuế năm nay** để xem phải làm gì."
        if self._chua_biet_dau_nam(ma, now.year):
            return f"\nTừ ngày mở sổ: {nv.tien(d['tong'])}. Để em canh mốc 1 tỷ, {g} nhắn giúp **từ đầu năm 600 triệu** (nhớ khoảng thôi)."
        dong = f"\nCả năm: {nv.tien(d['tong'])}, còn cách mốc 1 tỷ **{nv.tien(mien - d['tong'])}**."
        tm = [m["ngay"] for m in self.so.tien_mat(ma) if m["ngay"][:4] == str(now.year)]
        khoa = f"hoi_dau_nam:{now.year}"
        if tm and min(tm) > f"{now.year}-01-31" and not self._dau_nam_da_bao(ma, now.year) and not self.so.da_gui(ma, khoa):
            self.so.danh_dau_gui(ma, khoa)
            dau = date.fromisoformat(min(tm))
            dong += f"\n_Số này chưa có tiền mặt trước ngày {dau:%d/%m}. Nhớ khoảng bao nhiêu thì nhắn **từ đầu năm tiền mặt 200 triệu**, em canh mốc cho đúng._"
        return dong

    def _tin_du_lieu_gon(self, ma, p, now):
        """"Xì Mi giữ gì của tôi": đủ mọi thứ đang giữ, ngắn, kèm cách sửa và xóa."""
        import dong_tien as dtn
        g, G = self._xung(p)
        s = [f"🗂️ Em đang giữ của {g}:"]
        mo = self._ngay_mo_so(ma)
        if mo:
            s.append(f"• Sổ **{self._goc.ten_quay(ma)}**, mở ngày {mo:%d/%m/%Y}")
        ket = self.kn.mo_ta_ket_noi(ma)
        s.append("• Quyền xem: " + (", ".join(f"{x['ten']} (tới {self._goc.ngay_vn(x['het_han'])})" for x in ket) if ket else "chưa nối ngân hàng nào"))
        gt = nv.cong_ghi_tay([m for m in self.so.ghi_tay(ma) if str(m["ngay"])[:4] == str(now.year)])
        phan = [f"{ten} {gt['so_' + k]} lần" for k, ten in (("tien_mat", "tiền mặt"), ("tien_vi", "tiền ví"), ("ban_chiu", "bán thiếu"), ("no_cu", "nợ cũ khách trả"), ("tra_hang", "trả hàng"),
                                                             ("anh_nh", "chuyển khoản từ ảnh, tin dán, số báo tay"), ("chi", "tiền chi")) if gt["so_" + k]]
        s.append(f"• {G} ghi năm {now.year}: " + (", ".join(phan) if phan else "chưa có gì"))
        sk = [x for x in self.kn.sao_ke_cua(ma).values() if x.get("dong")]
        if sk:
            s.append("• Sao kê: " + ", ".join(f"{x.get('ten')} {len(x['dong'])} giao dịch" for x in sk))
        nh = self.kn.doc_nhan(ma, day_du=True)
        if nh.get("khoan") or nh.get("nguoi"):
            s.append(f"• {G} đã chỉ em phân loại {len(nh.get('khoan') or {})} khoản, nhớ {len(nh.get('nguoi') or {})} người chuyển")
        no = [x for x in self.may_chu.doc_so_no(ma, mau=lambda: dtn.so_no_mau(ma, now)) if x["con_lai"] > 0]
        s.append(f"• Sổ nợ: {len(no)} người, {nv.tien(sum(x['con_lai'] for x in no))}. Lời nhắc: {len(p['tt'].get('nhac') or [])}")
        s.append(f"Lịch sử ngân hàng nối với em thì em **không lưu**, {g} hỏi em mới đọc. Nhật ký trò chuyện tự xóa sau {self._goc.NGAY_GIU_NHAT_KY} ngày.\n"
                 "Sửa thì nhắn **ai ghi hôm nay**, **sửa khoản 200k**, **quên người**. Xóa hết thì nhắn **hủy liên kết**.")
        return "\n".join(s)

    # ---------------------------------------------------------------- giờ nhắc chốt sổ (còn nhớ sau khi bật lại bot)
    def _dat_gio_nhac(self, chat_id, p, gio, buoi):
        g, G = self._xung(p)
        if gio < 12 and buoi != "sang":  # "9 giờ", "9 giờ tối" → 21 giờ
            gio += 12
        if not 7 <= gio <= GIO_NHAC_MUON_NHAT:
            self.gui(chat_id, f"Dạ em chỉ nhắn trong khoảng 7 giờ sáng tới {GIO_NHAC_MUON_NHAT} giờ tối, để khỏi làm phiền lúc khuya. {G} chọn giờ khác giúp em, ví dụ **nhắc chốt lúc {GIO_NHAC_MUON_NHAT} giờ**.")
            return
        p["tt"]["tong_ket_cuoi_ngay"], p["da_moi_tk"], p["gio_nhac"] = True, True, gio
        self._luu_nhac(chat_id, p)
        self.gui(chat_id, f"🌙 Dạ, mỗi ngày **{gio} giờ** em nhắc {g} chốt sổ. Muốn tắt thì nhắn **đừng nhắc chốt**.")

    def _luu_nhac(self, chat_id, p):
        """Ghi lại bật/tắt và giờ nhắc của máy này nếu vừa đổi."""
        ma = p.get("ho")
        if not ma:
            return
        moi = int(p.get("gio_nhac") or GIO_NHAC_MAC_DINH) if p["tt"].get("tong_ket_cuoi_ngay") else None
        may = self._goc.ma_may(chat_id)
        if self.so.gio_nhac(ma, may) != moi:
            self.so.dat_gio_nhac(ma, may, moi)

    def _nho_nhac(self, chat_id, p):
        """Bật bot: nhớ lại máy này có bật nhắc chốt không, mấy giờ."""
        gio = self.so.gio_nhac(p.get("ho"), self._goc.ma_may(chat_id)) if p.get("ho") else None
        if gio:
            p["tt"]["tong_ket_cuoi_ngay"], p["da_moi_tk"], p["gio_nhac"] = True, True, gio

    # ---------------------------------------------------------------- thuế theo quý
    def _thue_quy(self, chat_id, p, now, t):
        import thue_ho as th
        ma = p["ho"]
        g, G = self._xung(p)
        m = re.search(r"\bquy ([1-4])\b", t)
        quy = int(m.group(1)) if m else (now.month - 1) // 3 + 1
        nam = now.year
        if "truoc" in t.split() and not m:
            quy, nam = (quy - 1, nam) if quy > 1 else (4, nam - 1)
        if (nam, quy) > (now.year, (now.month - 1) // 3 + 1):
            quy, nam = quy, nam - 1  # đang tháng 1 mà hỏi quý 4: quý 4 năm trước
        dau, cuoi = datetime(nam, 3 * quy - 2, 1), (datetime(nam, 3 * quy + 1, 1) if quy < 4 else datetime(nam + 1, 1, 1)) - timedelta(seconds=1)
        gd, ghi = self.kn.giao_dich_ho(ma, now)[0], self.so.ghi_tay(ma)
        d = th.doanh_thu_nam(gd, nam, min(now, cuoi), ghi)
        mien, han = ct.nguong(nam)["mien"], ct.han_khai_quy(nam, quy)
        if self._thieu_nh(ma):
            self.gui(chat_id, self._thieu_nh(ma))
            return
        if d["tong"] <= mien:
            if self._chua_biet_dau_nam(ma, nam):
                self.gui(chat_id, self._tin_chua_du(ma, d, nam, g, G))
                return
            self.gui(chat_id, f"Quán {g} năm {nam}{' tới giờ' if nam == now.year else ''} bán {nv.tien(d['tong'])}, **dưới 1 tỷ nên không đóng thuế theo quý**. {G} chỉ báo doanh thu một lần, chậm nhất **{ct.han_thong_bao_doanh_thu(nam):%d/%m/%Y}**.")
            return
        truoc = th.doanh_thu_nam(gd, nam, dau - timedelta(seconds=1), ghi) if quy > 1 else None
        nganh = ct.NGANH_HO.get(ma, "khac")
        ca, cu = th.uoc_tinh_thue(d["tong"], nganh, nam, san=d["san_tmdt"]), th.uoc_tinh_thue(truoc["tong"], nganh, nam, san=truoc["san_tmdt"]) if truoc else None
        ban = d["tong"] - (truoc["tong"] if truoc else 0)
        thue = ca["tong"] - (cu["tong"] if cu else 0)
        self.gui(chat_id, f"🧾 Quý {quy}/{nam}{' tới giờ' if now <= cuoi else ''} {g} bán **{nv.tien(ban)}**. Thuế quý này khoảng **{nv.tien(thue)}**"
                 + (", gồm cả phần các quý trước vì quý này mới vượt 1 tỷ" if truoc and truoc["tong"] <= mien else "") + ("" if ca["tncn"] is not None else " (chưa gồm thuế thu nhập)")
                 + f".\nKhai chậm nhất **{han:%d/%m/%Y}** trên app **eTax Mobile**, chưa quen thì nhờ đại lý thuế.\n_Số ước tính, {g} tự khai. Nhắn **thuế năm nay** để xem cả năm._")

    # ---------------------------------------------------------------- chưa nối ngân hàng mà hỏi tiền vào
    def _chan_khong_nh(self, chat_id, p, t):
        """Hộ có sổ nhưng chưa nối ngân hàng nào: câu hỏi "khoản 150 ngàn vô chưa" phải nói thật là em không coi được. Trả True nếu đã trả lời."""
        g, G = self._xung(p)
        if _RE_VO_CHUA.search(t):
            self.gui(chat_id, f"🔎 Em **không coi được ngân hàng** của {g}, nên không biết tiền vào chưa. {G} mở app ngân hàng xem số dư cho chắc, đừng chỉ tin ảnh khách đưa.")
            return True
        return False

    def _bill_khong_nh(self, chat_id, p, anh):
        """Ảnh bill khách đưa mà hộ chưa nối ngân hàng: đọc được số, nhưng không xác nhận tiền đã vào."""
        g, G = self._xung(p)
        so = anh.get("so_tien")
        self.gui(chat_id, "🔎 " + (f"Ảnh ghi **{nv.tien(int(so))}**" + (f" lúc {anh['gio']}" if anh.get("gio") else "") + ". " if so else "")
                 + f"Em **không coi được ngân hàng** của {g} nên không biết tiền đã vào chưa. Ảnh có thể là giả, {g} mở app ngân hàng xem số dư rồi hãy giao hàng."
                 + (f"\nTiền vào rồi thì nhắn **chuyển khoản {nv.so(int(so) // 1000)}k**, em ghi." if so and self._la_so_rieng(p["ho"]) else ""))