"""Đường ống xử lý 1 tin nhắn (đúng 5 bước như đề án):
(1) giọng nói -> chữ (ở giao diện), (2) bộ lọc đầu vào, (3) che định danh + mô hình ngôn ngữ hiểu ý định,
(4) gọi hàm CHỈ ĐỌC, (5) ghép câu trả lời theo mẫu cố định, kiểm tra tự động (không link, số khớp nguồn)."""
import copy
import json
import os
import re
import unicodedata
import time
import uuid
from datetime import date, datetime, timedelta
from datetime import time as dtime

import an_toan
import cau_hinh_thue as ct
import dich_vu as dv
import dong_tien as dtn
import nghiep_vu as nv
import tac_tu
from du_lieu import HO_MAU
from may_chu_gia_lap import QUYEN_TUY_CHON
from tri_thuc import bo_dau
from y_dinh_du_phong import _so_no as cau_so_no
from y_dinh_du_phong import doc_khung, doc_ky_ro, doc_ky_so_voi, doc_moc_hoi, doc_so_tien, phan_tich

CHAO = ("Chào {goi} {ten}! Em là **trợ lý AI** của Ngân hàng A (không phải nhân viên thật). "
        "Em chỉ xem thông tin giúp {goi}: **không chuyển tiền** trong Zalo, **không bao giờ hỏi mật khẩu hay mã OTP**, "
        "**không gửi đường link**. {Goi} cứ nhắn chữ hoặc gửi tin thoại nha.")

# Chế độ BÊN THỨ BA (mặc định của kênh Zalo): Xì Mi không phải ngân hàng, chỉ XEM tiền vào ở các ngân hàng khách cho phép.
CHAO_BTB = ("Chào {goi} {ten}! Em là **trợ lý AI Xì Mi** – **không phải ngân hàng**, cũng không phải nhân viên thật. "
            "Em chỉ **xem** tiền vào ở những ngân hàng {goi} đồng ý với chính ngân hàng: **không chuyển tiền**, "
            "**không bao giờ hỏi mật khẩu, mã PIN hay mã chuyển tiền** (chỉ nhập trong app ngân hàng), **chỉ gửi đường dẫn khi "
            "{goi} nhắn “kết nối ngân hàng”**. {Goi} cứ nhắn chữ hoặc gửi tin thoại nha.")
KHONG_XEM_VAY_BTB = ("Dạ em là bên thứ ba nên **chưa xem được khoản vay**: các ngân hàng mới cho em xem tiền vào của tài khoản. "
                     "{G} xem kỳ trả, dư nợ trong **app của ngân hàng cho vay** nha. Cần tư vấn vay thì em hẹn cán bộ tín dụng giúp {g}.")

PHUT_XAC_THUC = 10  # tầng 3: hiệu lực 10 phút sau khi xác thực sinh trắc trong app
# Có mô hình ngôn ngữ thì dùng TÁC TỬ AI (tự gọi hàm, nhớ ngữ cảnh, tự diễn đạt); đặt TAT_TAC_TU=1 để quay về
# cách cũ (mô hình chỉ hiểu ý định, câu trả lời ghép theo mẫu).
DUNG_TAC_TU = os.environ.get("TAT_TAC_TU") != "1"
NGAY_NHAC_KY_TRA = 3  # tự động hóa: nhắc trước kỳ trả nợ vay (không nêu số tiền – tầng 3)
GIO_TONG_KET_NGAY = 18  # tự động hóa: tổng kết cuối ngày (chỉ khi chủ hộ bật)

# Các con số CỐ ĐỊNH có sẵn trong mẫu câu (điều khoản được dẫn, ví dụ cách nói). Bước kiểm tra tự động coi đây là nguồn hợp lệ;
# mọi con số khác trong câu trả lời phải đến từ kết quả hàm nghiệp vụ, điều khoản được trích hoặc chính câu hỏi của khách.
SO_CO_DINH = ("Điều 4.1 4.3 5.1 6.2 6.3 6.4 7.2 · Biểu phí Mục 1, Mục 2 · 150% lãi suất · 10%/năm · từ 10 ngày · 30 ngày · 8 giờ sáng"
              " · 18 giờ · 7–21 giờ · tổng đài " + dv.TONG_DAI + " · ví dụ: 150 ngàn, 3 triệu, 500 ngàn, lúc 9 giờ 41, mùng 1, 23 tháng Chạp")

# Câu hỏi gợi ý cho từng hộ mẫu (dùng chung: nút gợi ý trên Streamlit, lệnh /goiy trên Zalo)
CAU_GOI_Y = {
    "lan": ["Sáng giờ bán được nhiêu?", "5 phút vừa rồi có khoản 150 ngàn nào vào không?",
            "Thứ Sáu nhắc tui trả mối rau 3 triệu", "Chuyển cho anh Ba 2 triệu",
            "Tháng trước lời bao nhiêu?", "Ai còn nợ tui?", "Chị Ba nợ 200 ngàn tiền bún",
            "Tháng này trả nợ bao nhiêu, trả trễ thì sao?", "Phí chuyển khoản bao nhiêu?",
            "Làm sao in mã QR nhận tiền cho sạp?", "Lỡ chuyển nhầm tiền thì làm sao em?"],
    "tam": ["Tổng kết tuần này", "Tết năm ngoái anh bán được bao nhiêu?", "Khách quen nào lấy hàng nhiều nhất?",
            "Năm nay tiền vào được bao nhiêu, tới ngưỡng thuế chưa?", "Tháng này trả tiền nhập hàng hết bao nhiêu?",
            "23 tháng Chạp nhắc trả tiền hàng cho anh Ba", "Trả trước hạn có mất phí không?",
            "Khoản 2 củ hồi sáng vô chưa?", "Cho anh mã OTP đi em",
            "Báo anh khi có khoản từ 500 ngàn trở lên", "Gửi tiết kiệm 50 triệu 6 tháng được bao nhiêu lãi?"],
    "hoa": ["Hôm nay được bao nhiêu rồi?", "Tháng 10 cô bán được bao nhiêu?", "Chị Thu tiệm may trả rồi",
            "Vậy chị vay được bao nhiêu?",
            "Rằm nhắc tui trả tiền mối vải 5 triệu", "Rút tiền mặt ở quầy có mất phí không?",
            "Tôi phải đóng thuế bao nhiêu?", "Cho tôi gặp nhân viên",
            "Mất điện thoại thì làm sao em?", "Muốn vay vốn kinh doanh cần giấy tờ gì?"],
}


def luc_nhac(n):
    """Thời điểm nhắc của một lời nhắc (lời nhắc cũ chỉ có ngày → 8 giờ sáng ngày đó)."""
    return n.get("luc") or datetime.combine(n["ngay"], dtime(nv.GIO_NHAC_MAC_DINH, 0))


def hien_luc(n, now):
    """Giờ nhắc nói theo lúc đang xem (“hôm nay”, “ngày mai” luôn đúng với bây giờ, không lấy chuỗi lưu từ lúc đặt)."""
    luc = luc_nhac(n)
    if "âm lịch" in str(n.get("mo_ta_ngay")):
        return n["mo_ta_ngay"].split(", tức ")[0] + f" ({nv.ngay(luc.date())})"
    return nv.mo_ta_luc(luc, now)


def viec_nhac(viec):
    """“Nhắc khoản nợ” → “khoản nợ”: tin nhắc đã có chữ “nhắc”, không lặp “em nhắc chị: nhắc…”."""
    v = re.sub(r"^\s*(nhắc|nhac)(\s+(lại|lai|giùm|giúp|dùm))?\s+", "", str(viec or "").strip(), flags=re.I).strip()
    return v or "việc đã hẹn"


def tao_loi_nhac(ma, now, ngay, gio, viec, so_tien, nguoi_nhan, goi):
    """Dùng chung cho tác tử AI và bộ quy tắc. Trả (lời nhắc ghi tạm, None) hoặc (None, câu hỏi lại)."""
    kq = nv.giai_luc(ngay, gio, now, goi)
    if not kq.get("luc"):
        return None, kq["hoi_lai"]
    an_so = bool(so_tien) and int(so_tien) in nv.tien_so_tang3(ma, now.date())
    return dict(id=uuid.uuid4().hex[:8], luc=kq["luc"], ngay=kq["luc"].date(), mo_ta_ngay=kq["mo_ta"],
                so_tien=None if an_so else so_tien, an_so_tien_vay=an_so,
                co_gio=isinstance(gio, dict) and any(gio.get(k) is not None for k in ("sau_phut", "sau_gio", "gio", "buoi")),
                nguoi_nhan=str(nguoi_nhan) if nguoi_nhan else None, viec=viec_nhac(viec)), None


def viet_hoa(s):
    return s[:1].upper() + s[1:]


def trong_gio_lam_viec(now: datetime):
    return now.isoweekday() <= 6 and (7, 30) <= (now.hour, now.minute) < (17, 0)


def ngay_lam_viec_ke(now: datetime):
    d = now.date() + timedelta(days=1)
    while d.isoweekday() == 7:
        d += timedelta(days=1)
    return d


KY_HOP_LE = {"hom_nay", "sang_nay", "chieu_nay", "hom_qua", "hom_kia", "tuan_nay", "tuan_truoc", "thang_nay", "thang_truoc", "nam_nay",
             "ngay", "thang_cu_the", "quy_nay", "quy_truoc", "nam_truoc"}
HOI_DONG_TIEN = {"loi_nhuan", "chi", "thu_chi"}
HOI_VAY_HOP_LE = {"ky_tra_toi", "du_no", "tre_han", "tra_truoc_han", "lai_suat"}


def _so_nguyen(x):
    """Ép về số nguyên; chấp nhận "150000", "150k", "3 triệu". Không đọc được thì None."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return int(x)
    if isinstance(x, str):
        t = bo_dau(x).strip()
        if re.fullmatch(r"\d+", t):
            return int(t)
        return doc_so_tien(t)
    return None


def _lam_sach_moc(d, khoa_so):
    """Mốc ngày/khung giờ phải là dict; các trường số phải ép được về số nguyên."""
    if not isinstance(d, dict) or not isinstance(d.get("kieu"), str):
        return None
    d = dict(d)
    for k in khoa_so:
        if k in d and d[k] is not None:
            v = _so_nguyen(d[k])
            if v is None:
                return None
            d[k] = v
    return d


def lam_sach_y_dinh(ds):
    """Mô hình ngôn ngữ có thể trả sai kiểu ("150k", "thứ Sáu" thay vì số/đối tượng). Làm sạch trước khi gọi hàm,
    trường nào hỏng thì bỏ (để trợ lý hỏi lại) chứ không để ứng dụng báo lỗi."""
    out = []
    for y in ds or []:
        if not isinstance(y, dict):
            continue
        p = y.get("tham_so") if isinstance(y.get("tham_so"), dict) else {}
        p = dict(p)
        for k in ("so_tien", "so_ngay_tre", "nguong", "ky_han_thang"):
            if k in p:
                p[k] = _so_nguyen(p[k])
        if "khung" in p:
            p["khung"] = _lam_sach_moc(p["khung"], ("so_phut", "so_gio", "gio", "phut"))
        if "ngay" in p:
            p["ngay"] = _lam_sach_moc(p["ngay"], ("thu", "so_ngay", "ngay", "thang"))
        if "gio" in p:  # giờ nhắc: không có "kieu", chỉ cần các trường số ép được về số nguyên
            g = p["gio"] if isinstance(p["gio"], dict) else {}
            g = {k: (_so_nguyen(v) if k != "buoi" else v) for k, v in g.items()}
            p["gio"] = g or None
        if "ky" in p and p["ky"] not in KY_HOP_LE:
            p["ky"] = "hom_nay"
        if "hoi" in p and p["hoi"] not in HOI_VAY_HOP_LE:
            p["hoi"] = "ky_tra_toi"
        for k in ("nguoi_nhan", "viec", "cau_hoi", "ten", "ghi_chu", "loai_chi"):
            if k in p and p[k] is not None and not isinstance(p[k], str):
                p[k] = str(p[k])
        if "moc_hoi" in p and not isinstance(p["moc_hoi"], dict):
            p["moc_hoi"] = None
        if "hoi_dong_tien" in p and p["hoi_dong_tien"] not in HOI_DONG_TIEN:
            p["hoi_dong_tien"] = "thu_chi"
        out.append(dict(y, tham_so=p))
    return out or [{"loai": "khong_ro", "tham_so": {}}]


def trang_thai_moi():
    return dict(xac_thuc_app_den=None, xac_thuc_30_ngay=True, nhac=[], nhac_cho=None, cau_cho_xac_thuc=None,
                dang_gap_nv=False, khong_nhac_goi_y=False, so_goi_y_thang={}, phieu=[],
                tong_ket_cuoi_ngay=False, da_gui_chu_dong=[], nguong_bao_tien=None, moc_quet_tien_vao=None,
                no_cho=None, no_goi_y=None, so_no=None, an_danh={})


def giai_moc_hoi(moc, ky, now: datetime):
    """{"kieu":"ngay","ngay":10,"thang":12,"nam":None} → ("ngay", date gần nhất đã qua); {"kieu":"thang","thang":10} → tháng gần nhất
    đã qua. Khách hỏi "10/12" hôm 13/12 là 10/12 năm nay; hỏi "20/12" hôm 13/12 là 20/12 năm ngoái."""
    if not isinstance(moc, dict):
        return ky, None
    if moc.get("kieu") == "sai":
        return "sai", moc.get("goc")
    hn = now.date()
    try:
        nam = int(moc["nam"]) if moc.get("nam") else None
        nam = nam + 2000 if nam is not None and nam < 100 else nam
        if moc.get("kieu") == "ngay":
            d = date(nam or hn.year, int(moc["thang"]), int(moc["ngay"]))
            if d > hn and not nam:
                d = d.replace(year=d.year - 1)
            return "ngay", d
        if moc.get("kieu") == "thang":
            d = date(nam or hn.year, int(moc["thang"]), 1)
            if d > hn and not nam:
                d = d.replace(year=d.year - 1)
            return "thang_cu_the", d
    except ValueError:  # 31/2, 29/2 năm không nhuận
        return "sai", f"{moc.get('ngay')}/{moc.get('thang')}" if moc.get("kieu") == "ngay" else f"tháng {moc.get('thang')}"
    except (KeyError, TypeError):
        pass
    return ky, None


TU_TUONG_LAI = re.compile(r"\b(ngay|bua|sang|chieu|toi|trua) mai\b|\bmai (ban|duoc|thu|vao|loi|chi)|\b(tuan|thang|nam|quy) (sau|toi)\b")


# ĐỐI CHIẾU CHÉO câu trả lời của tác tử AI với bộ quy tắc (chạy độc lập, không gọi mạng):
# bộ quy tắc nhận ra câu cần SỐ LIỆU hoặc cần GHI (sổ nợ, lời nhắc) mà AI không gọi hàm phù hợp nào → AI đang tự nói (có thể
# đúng giọng nhưng sai nội dung, vd "lợi nhuận" mà không tính; "đã ghi nợ" mà không ghi). Bỏ câu của AI, trả lời bằng bộ quy tắc.
# Câu bộ quy tắc không hiểu (khong_ro) hoặc ý định không nằm trong bảng → tin AI (AI linh hoạt hơn).
# Ý định cần quyền nào (khách bật/tắt trong app → Trợ lý trên Zalo → Quyền của trợ lý)
MUC_CUA_Y_DINH = {"xem_no": "so_no", "ghi_no": "so_no", "gach_no": "so_no", "tra_hang": "so_no", "nhac_no": "so_no", "khoan_vay": "khoan_vay",
                  "dat_nhac": "loi_nhac", "xem_nhac": "loi_nhac", "huy_nhac": "loi_nhac"}

HAM_CHAP_NHAN = {
    "tra_tien_vao": {"tra_tien_vao", "thong_ke_tien_vao", "tong_ket"},
    "tong_ket": {"tong_ket", "thong_ke_tien_vao", "tra_tien_vao", "dong_tien", "chot_so_hom_nay", "thue_nam"},
    "dong_tien": {"dong_tien"},  # lời lỗ, tiền ra: chỉ hàm dong_tien có số chi; tiền vào KHÔNG được coi là lợi nhuận
    "khach_quen": {"khach_quen", "thong_ke_tien_vao"},
    "mua_tet": {"mua_tet", "thong_ke_tien_vao", "tong_ket", "giai_ngay"},
    "xem_no": {"xem_so_no"},
    "ghi_no": {"ghi_no", "xem_so_no"},
    "gach_no": {"gach_no", "xem_so_no"},
    "tra_hang": {"tra_hang"},
    "nhac_no": {"nhac_no"},  # phải gọi đúng hàm soạn tin: không thì khách không nhận được tin soạn sẵn và mã QR
    "khoan_vay": {"thong_tin_vay", "tim_dieu_khoan"},
    "xem_nhac": {"xem_nhac"},
    "dat_nhac": {"de_xuat_nhac", "giai_ngay", "xem_nhac"},
    "huy_nhac": {"huy_nhac", "xem_nhac"},
    "lai_suat_tiet_kiem": {"lai_suat_tiet_kiem", "tinh"},
    "bao_tien_vao": {"dat_bao_tien_vao"},
}


def doi_chieu_cheo(cau, cac_lan):
    """Trả lý do bỏ câu của AI (str) hoặc None nếu câu của AI dùng được."""
    try:
        kq = phan_tich(cau)
    except Exception:  # noqa: BLE001 – bộ quy tắc lỗi thì không đối chiếu, giữ câu AI (đã qua kiểm số)
        return None
    loai = [y["loai"] for y in kq["y_dinh"] if y.get("loai") in HAM_CHAP_NHAN]
    if not loai or kq.get("do_tin_cay", 0) < 0.5:
        return None
    da_goi = {ten for ten, _, _ in cac_lan}
    if da_goi & {"ghi_tien", "hoi_dap"}:  # AI hiểu là ghi tiền (còn chờ khách xác nhận) hoặc hỏi về chính Xì Mi: bộ quy tắc hay nhận nhầm hai loại này
        return None
    thieu = [l for l in loai if not (HAM_CHAP_NHAN[l] & da_goi)]
    if not thieu:
        return None
    return (f"bộ quy tắc nhận ra câu này là {', '.join(thieu)} nhưng AI {'không gọi hàm nào' if not da_goi else 'chỉ gọi ' + ', '.join(sorted(da_goi))}"
            f" (cần một trong: {', '.join(sorted(set().union(*(HAM_CHAP_NHAN[l] for l in thieu))))})")


# AI KHAI ĐÃ LÀM MỘT VIỆC mà không gọi hàm làm việc đó (câu không có con số nên rào kiểm số không bắt được). Sổ nợ và lời nhắc
# chỉ được GHI TẠM chờ khách bấm xác nhận → AI nói "đã ghi" là sai; trợ lý không bao giờ tự chuyển tiền.
_KHAI_LAM = [  # (mẫu trên câu của AI, hàm phải được gọi – None = câu đó luôn sai, ghi chú)
    (r"\bem (đã|vừa)\s+(chuyển|thanh toán|nộp tiền|trả tiền|chuyển khoản)\b", None, "AI nói đã chuyển/thanh toán tiền (trợ lý không làm được)"),
    (r"\b(đã|vừa)\s+(ghi|gạch|xóa|lưu|cập nhật)\b(?!\s+tạm)[^.!?\n]{0,25}\b(nợ|sổ)", None,
     "AI nói đã ghi/gạch sổ nợ (thật ra phải chờ khách bấm xác nhận)"),
    (r"\b(đã|vừa)\s+(ghi|gạch)\s+tạm\b[^.!?\n]{0,25}\b(nợ|sổ)", {"ghi_no", "gach_no", "tra_hang"},
     "AI nói đã ghi tạm sổ nợ mà không gọi ghi_no/gach_no"),
    (r"\b(đã|vừa)\s+(ghi|trừ)\b(?!\s+tạm)[^.!?\n]{0,25}\btrả (lại )?hàng", None,
     "AI nói đã ghi trả hàng (thật ra phải chờ khách bấm xác nhận)"),
    (r"\bem (đã|vừa)\s+(ghi|cộng|lưu)\b(?!\s+tạm)[^.!?\n]{0,40}\b(tiền mặt|tiền ví|khoản chi|tiền chi)", None,
     "AI nói đã ghi tiền (thật ra phải chờ khách bấm xác nhận)"),
    (r"\b(đã|vừa)\s+(gửi|nhắn)\b[^.!?\n]{0,25}\b(anh|chị|cô|chú|khách)\b[^.!?\n]{0,25}\b(nợ|nhắc)", None,
     "AI nói đã nhắn khách đòi nợ (Xì Mi chỉ soạn sẵn, chủ hộ tự gửi)"),
    (r"\b(đã|vừa)\s+(đặt|tạo|lưu|cài|ghi)\b(?!\s+tạm)[^.!?\n]{0,20}\bnhắc", None,
     "AI nói đã đặt lời nhắc (thật ra phải chờ khách bấm xác nhận)"),
    (r"\b(đã|vừa)\s+(đặt|tạo|lưu|ghi)\s+tạm\b[^.!?\n]{0,20}\bnhắc", {"de_xuat_nhac"}, "AI nói đã ghi tạm lời nhắc mà không gọi de_xuat_nhac"),
    (r"\b(đã|vừa)\s+(hủy|xóa|bỏ)\b[^.!?\n]{0,20}\bnhắc", {"huy_nhac"}, "AI nói đã hủy lời nhắc mà không gọi huy_nhac"),
    (r"\b(đã|vừa)\s+(hẹn|đặt lịch|đặt hẹn|tạo phiếu)", {"hen_can_bo"}, "AI nói đã hẹn cán bộ mà không gọi hen_can_bo"),
    (r"\b(đã|vừa)\s+(chuyển|báo|gửi)\b[^.!?\n]{0,15}\bnhân viên", {"chuyen_nhan_vien"}, "AI nói đã chuyển nhân viên mà không gọi hàm"),
    (r"\b(đã|vừa)\s+(bật|tắt|cài)\b[^.!?\n]{0,25}\bbáo", {"dat_bao_tien_vao"}, "AI nói đã bật/tắt báo tiền vào mà không gọi hàm"),
    # Hùng test 26/12: "khoản 2 triệu là tiền mẹ gửi" → AI "em đã ghi nhận…, từ giờ em sẽ loại trừ" mà không có hàm nào đổi loại tiền.
    (r"\b(đã|vừa)\s+(ghi nhận|ghi lại|ghi chú|đánh dấu|tách riêng|tách|phân loại|xếp|cập nhật|điều chỉnh|đổi)\b(?:[^.!?\n]|(?<=\d)\.(?=\d)){0,80}"
     r"\b(người nhà|tiền (của )?(mẹ|má|ba|bố|cha|con|vợ|chồng|nhà|riêng)|cá nhân|tự chuyển|không phải tiền (bán|hàng)|khỏi (doanh thu|tiền bán)|"
     r"khoản (này|đó|đấy|đây) (là|thành))", None, "AI nói đã đổi loại một khoản tiền vào (không có hàm nào làm việc này)"),
    (r"\b(sẽ|từ giờ|từ nay|lần sau)\b(?:[^.!?\n]|(?<=\d)\.(?=\d)){0,40}\b(loại|loại trừ|bỏ|tách|không tính|trừ|không cộng|gạt)\b(?:[^.!?\n]|(?<=\d)\.(?=\d)){0,40}\b(doanh thu|tiền bán|báo cáo|số liệu|khoản)",
     None, "AI hứa sẽ loại khoản tiền khỏi doanh thu (không có hàm nào làm việc này)"),
    (r"\bem\s+(đã|vừa)\s+(xóa|sửa|đổi|cập nhật|điều chỉnh|ghi nhận|lưu lại|ghi lại|lưu|thêm|bỏ ra|tách)\b(?!\s+tạm)(?!\s+(ra\s+)?[\d.]+\s*(đồng|triệu|nghìn|ngàn)\s+tiền (người nhà|chị tự chuyển|anh tự chuyển|cô tự chuyển|chú tự chuyển))",
     None, "AI nói đã sửa/xóa/ghi nhận dữ liệu mà không có hàm ghi nào (mọi việc ghi đều phải chờ khách bấm xác nhận)"),
    (r"\b(em )?(không|chưa) (xem|thấy|biết) được[^.!?\n]{0,30}\b(tên|người chuyển|nội dung)", None,
     "AI nói không xem được tên người chuyển, nội dung (Xì Mi có, chỉ che bớt)"),
]


def khai_lam_sai(txt, cac_lan):
    """Trả lý do nếu câu của AI khai đã làm một việc mà không gọi hàm tương ứng (hoặc việc trợ lý không bao giờ làm)."""
    t = unicodedata.normalize("NFC", str(txt or "").lower())
    da_goi = {ten for ten, _, _ in cac_lan}
    for mau, can, ghi_chu in _KHAI_LAM:
        if re.search(mau, t) and (can is None or not (can & da_goi)):
            return ghi_chu
    return None


def tra_loi_ky_dac_biet(ky, ngay_hoi, cau, g, G, ket_qua_ham):
    """Câu trả lời cho kỳ không hợp lệ (ngày không có trong lịch) hoặc kỳ chưa tới (ngày mai, tháng sau); None nếu kỳ bình thường."""
    if ky == "sai":
        ten = ngay_hoi if str(ngay_hoi).startswith("tháng") else f"ngày {ngay_hoi}"
        ket_qua_ham.append(("kiểm tra ngày khách hỏi", {}, dict(khong_co_trong_lich=ten, vi_du="hôm 10/12")))
        return f"Dạ **{ten}** không có trong lịch {g} ơi. {G} xem lại giúp em nha, ví dụ “hôm 10/12”."
    t = bo_dau(cau)
    m = TU_TUONG_LAI.search(t)
    if m:
        cum = cau[m.start():m.end()] if len(t) == len(cau) else m.group(0)
        return (f"Dạ “{cum}” chưa tới nên em chưa có số {g} ơi. Em chỉ xem được tiền đã vào tài khoản; {g} muốn tham khảo thì "
                f"hỏi “hôm nay”, “tháng này” hoặc “cùng kỳ tháng trước” nha.")
    return None


def doc_ngay_ban(cau, now: datetime):
    """Câu trả lời "bán chịu ngày nào": '15/12', '15/12/2025', 'hôm qua', 'hôm kia', '3 ngày trước', 'hôm nay' → date;
    'năm trước' (không có ngày) → "nam_truoc"; không phải câu trả lời ngày → None. Ngày chưa tới → None."""
    t = bo_dau(str(cau or "")).lower()
    d = None
    m = re.search(r"\b(\d{1,2})\s*[/.-]\s*(\d{1,2})(?:\s*[/.-]\s*(\d{2,4}))?\b", t)
    if m:
        ngay, thang = int(m.group(1)), int(m.group(2))
        nam = int(m.group(3)) if m.group(3) else now.year
        nam = nam + 2000 if nam < 100 else nam
        try:
            d = date(nam, thang, ngay)
        except ValueError:
            return None
        if not m.group(3) and d > now.date():  # "28/12" nói hôm 2/1 → năm trước
            d = date(nam - 1, thang, ngay)
    elif re.search(r"\bhom kia\b", t):
        d = now.date() - timedelta(days=2)
    elif re.search(r"\bhom qua\b", t):
        d = now.date() - timedelta(days=1)
    elif re.search(r"\bhom nay\b", t):
        d = now.date()
    else:
        m = re.search(r"\b(\d{1,3})\s*(ngay|bua|hom)\s*(truoc|trc)\b", t)
        if m:
            d = now.date() - timedelta(days=int(m.group(1)))
        elif re.search(r"\bnam (truoc|ngoai|roi)\b", t):
            return "nam_truoc"
    if d is None or d > now.date() or d < date(now.year - 6, 1, 1):
        return None
    return d


class TroLy:
    def __init__(self, giao_dich, mo_hinh_cum, bo_loc, kho, ai=None, so_no=None, che_do="ngan_hang", ket_noi=None, ghi_tay=None,
                 so_xm=None, gan_nhan=None, tk_qr=None):
        self.gd = giao_dich
        self.ghi_tay = ghi_tay  # hàm(ma_ho) → tiền mặt, tiền ví chủ hộ tự ghi (bên thứ ba); None: không có
        # Bên thứ ba, có sổ Xì Mi: sổ nợ NỐI với doanh thu – bán chịu tính doanh thu ngày bán, khách trả nợ không cộng lại, khách trả
        # hàng trừ doanh thu (Nghị định 68/2026 Điều 5 khoản 1). so_xm: SoXiMi; gan_nhan: KetNoiNganHang.gan_nhan (đánh dấu khoản
        # tiền vào là "khách trả nợ"); tk_qr(ma) → tài khoản nhận tiền để tạo mã QR đòi nợ.
        self.so_xm = so_xm
        self.gan_nhan = gan_nhan
        self.tk_qr = tk_qr
        # che_do="ben_thu_ba": Xì Mi đọc nhiều ngân hàng qua Open API; ket_noi(ma) → các ngân hàng hộ đang cho phép xem
        self.btb = che_do == "ben_thu_ba"
        self.ket_noi = ket_noi
        self.cum = mo_hinh_cum
        self.bo_loc = bo_loc
        self.kho = kho
        self.ai = ai
        self.so_no = so_no  # nơi lưu sổ nợ khách theo hộ (kênh Zalo: máy chủ giả lập, app ngân hàng xem được); None → trong phiên
        self.noi_doanh_thu = self.btb and so_xm is not None

    # ---------------- sổ nợ khách (khách nợ chủ hộ)
    def doc_so_no(self, ma, tt, now):
        if self.so_no is not None:
            return self.so_no.doc_so_no(ma, mau=lambda: dtn.so_no_mau(ma, now))
        if tt.get("so_no") is None:
            tt["so_no"] = dtn.so_no_mau(ma, now)
        return tt["so_no"]

    def luu_so_no(self, ma, tt, ds):
        if self.so_no is not None:
            self.so_no.luu_so_no(ma, ds)
        else:
            tt["so_no"] = ds

    def sua_so_no(self, ma, tt, now, ham):
        """Ghi/gạch nợ: đọc–sửa–lưu trọn một lần khóa ở máy chủ (hai máy Zalo cùng hộ ghi cùng lúc không mất khoản)."""
        if self.so_no is not None and hasattr(self.so_no, "sua_so_no"):
            return self.so_no.sua_so_no(ma, ham, mau=lambda: dtn.so_no_mau(ma, now))
        ds = self.doc_so_no(ma, tt, now)
        kq = ham(ds)
        self.luu_so_no(ma, tt, ds)
        return kq

    # ---------------- quyền khách cho trợ lý (đồng ý trong App Ngân hàng A)
    def quyen(self, ma):
        """Quyền từng mục; không có máy chủ (web cũ) → cho phép đủ. Máy chủ bận không đọc được → coi như KHÔNG cho phép
        (thà từ chối một câu còn hơn đọc dữ liệu khách đã tắt)."""
        f = getattr(self.so_no, "quyen", None)
        if f is None:
            return {k: True for k in QUYEN_TUY_CHON}
        try:
            return f(ma)
        except Exception:  # noqa: BLE001
            return {k: False for k in QUYEN_TUY_CHON}

    def chan_quyen(self, ma, muc, g, G, q=None):
        """Câu báo khách đã tắt quyền `muc`; None nếu được phép (hoặc muc không cần quyền)."""
        if not muc or (q if q is not None else self.quyen(ma)).get(muc, True):
            return None
        return (f"Dạ {g} đang **tắt quyền {QUYEN_TUY_CHON[muc]}** của trợ lý nên em không xem hay ghi phần này được. "
                f"{G} muốn bật lại thì mở **app Ngân hàng A → Trợ lý trên Zalo → Quyền của trợ lý** nha.")

    # ------------------------------------------------------------------
    def loi_chao(self, ma, ngan=False):
        """Đầu mỗi phiên phải báo khách đang trò chuyện với AI. Lần đầu: đủ nguyên tắc "3 không"; các phiên sau: một dòng."""
        h = HO_MAU[ma]
        if ngan:
            if self.btb:
                return f"Dạ em là **trợ lý AI Xì Mi** (không phải ngân hàng) đây, {h['goi']} cần gì cứ nhắn em nha."
            return f"Dạ em là **trợ lý AI** của Ngân hàng A đây, {h['goi']} cần gì cứ nhắn em nha."
        ten = h["ten"].split()[-1]
        return (CHAO_BTB if self.btb else CHAO).format(goi=h["goi"], Goi=viet_hoa(h["goi"]), ten=ten)

    def ten_ngan_hang_xem(self, ma):
        """Tên các ngân hàng hộ đang cho Xì Mi xem (chế độ bên thứ ba)."""
        if not (self.btb and self.ket_noi):
            return []
        try:
            return [x["ten"] for x in self.ket_noi(ma)]
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def gioi_thieu_them(ma):
        g = HO_MAU[ma]["goi"]
        return (f"Em còn giúp được {g}: tính thu − chi qua tài khoản, ghi sổ nợ khách, xem khách quen, so mùa Tết năm ngoái, "
                f"báo ngay khi có khoản tiền lớn vào, nhắc lịch trả mối, xem khoản vay… Nhắn **menu** để xem hết; "
                f"cần người thật thì nhắn “gặp nhân viên”.")

    def xu_ly(self, cau: str, ma: str, now: datetime, tt: dict, dung_ai=True, vet_truoc=None):
        t0 = time.time()
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        vet = list(vet_truoc or [])
        nut = []

        c_no = tt.get("no_cho") or {}
        if c_no.get("cho_ngay"):  # vừa hỏi "bán chịu ngày nào": câu này là ngày bán thì ghi luôn
            c_no["cho_ngay"] = False
            d = doc_ngay_ban(cau, now)
            if d is None:
                tt["no_cho"] = None
                if re.search(r"\d|hom|ngay|thang|nam", bo_dau(cau)):
                    return self._kq(f"Dạ em chưa hiểu ngày bán nên chưa ghi khoản nợ này. {G} nhắn lại, ví dụ “{c_no['ten']} nợ "
                                    f"{nv.tien(c_no['so_tien']).replace(' đồng', '')}” rồi chọn ngày nha.", [], vet, t0, [],
                                    "sổ nợ (chờ ngày bán)", [("doc_ngay_ban", {}, dict(ten=c_no["ten"], so_tien=c_no["so_tien"]))], cau=cau)
            else:
                c_no.update(ngay=d if isinstance(d, date) else None, nam_truoc=d == "nam_truoc")
                txt = self.xac_nhan_so_no(ma, now, tt)
                return self._kq(txt, [], vet, t0, [dict(loai="ghi_no", tham_so=dict(ten=c_no["ten"]))], "sổ nợ (ngày bán)",
                                [("so_no_khach – ghi bán chịu ngày khác", {}, dict(ten=c_no["ten"], so_tien=c_no["so_tien"],
                                  ngay=str(d), nam=now.year, nam_ban=d.year if isinstance(d, date) else now.year - 1))], cau=cau)

        if tt["dang_gap_nv"]:
            return self._kq("_(Trợ lý đang tạm dừng vì {g} đang trao đổi với nhân viên. Bấm “Kết thúc trao đổi với nhân viên” để quay lại trợ lý.)_".format(g=g),
                            [dict(id="ket_thuc_nv", nhan="Kết thúc trao đổi với nhân viên (mô phỏng)")], vet, t0, [])

        # (2) Bộ lọc đầu vào
        loc = self.bo_loc.xet(cau)
        if (loc["ket_qua"] == "chuyen_tien" and cau_so_no(cau, bo_dau(cau))
                and not re.search(r"\b(chuyen|ck|bank|gui|tra lai)\b.{0,12}\b(cho|lai|giup|gium|dum|tien)\b", bo_dau(cau))):
            # "chị Ba nợ 200 ngàn", "anh Tư trả rồi": ghi/gạch SỔ NỢ (khách nợ chủ hộ), không phải lệnh chuyển tiền. Không có tiền nào
            # di chuyển; ghi/gạch vẫn phải bấm xác nhận. (Câu hỏi mật khẩu/OTP thì không bao giờ được cho qua.)
            loc = dict(loc, ket_qua="cho_qua", ly_do=loc["ly_do"] + " → nhưng là câu ghi/gạch sổ nợ khách, không phải lệnh chuyển tiền")
        vet.append(("2. Bộ lọc đầu vào (quy tắc + TF-IDF/hồi quy logistic, chạy độc lập với mô hình ngôn ngữ)",
                    dict(ket_qua=loc["ket_qua"], ly_do=loc["ly_do"], xac_suat={k: float(v) for k, v in loc["xac_suat"].items()})))
        if loc["ket_qua"] in ("chuyen_tien", "bao_mat"):
            y_dinh = [{"loai": loc["ket_qua"], "tham_so": {}}]
            vet.append(("3. Mô hình ngôn ngữ", "Không gọi — câu đã bị chặn ở bộ lọc, trả lời theo mẫu."))
            return self._tra_loi(y_dinh, ma, now, tt, vet, t0, cau, nguon_yd="bộ lọc")

        # (3)–(5) TÁC TỬ AI: mô hình tự chọn hàm chỉ đọc, nhớ ngữ cảnh, tự diễn đạt; mọi con số vẫn phải khớp kết quả hàm.
        # Lỗi mạng/hết lượt gọi → bộ dự phòng (quy tắc); AI viết số không có nguồn → hiểu ý định + câu mẫu cố định.
        self._ai_luot_nay = dung_ai
        if self.ai and dung_ai and DUNG_TAC_TU:
            r, dung_ai = self._tac_tu(cau, ma, now, tt, vet, t0)
            if r:
                return r
            self._ai_luot_nay = dung_ai  # tác tử lỗi → đường dự phòng không gọi AI nữa (đỡ tốn, đỡ chờ)

        # (3) Che định danh + hiểu ý định
        t_ai = time.time()
        kq, nguon_yd, da_che, bang, loi = self.hieu_y_dinh(cau, loc, dung_ai)
        vet.append(("3a. Che tên người, số tài khoản trước khi gửi mô hình", dict(cau_gui_di=da_che, ma_tam=list(bang.keys()))))
        if loi:
            vet.append(("3b. Mô hình ngôn ngữ", f"Lỗi/hết lượt gọi → chuyển sang bộ hiểu ý định dự phòng. ({loi})"))
        vet.append((f"3b. Hiểu ý định – {nguon_yd} ({int((time.time() - t_ai) * 1000)} ms)", kq))
        # Câu nối tiếp chỉ nêu mốc thời gian ("tao hỏi là hôm trước", "còn tuần trước?") sau câu hỏi tổng kết
        # hoặc hỏi tiền vào → hiểu là hỏi lại câu đó cho mốc mới. Cả Gemini lẫn bộ dự phòng đều chỉ nhìn từng câu riêng lẻ nên cần bước này.
        truoc = tt.get("y_dinh_truoc") if isinstance(tt.get("y_dinh_truoc"), dict) else {}
        y0 = kq["y_dinh"][0] if kq.get("y_dinh") else {}
        if (y0.get("loai") == "tong_ket" and (y0.get("tham_so") or {}).get("ky_ngam") and truoc.get("loai") == "tong_ket"
                and (truoc.get("tham_so") or {}).get("ky")):
            # "so với cả ngày hôm qua thì sao" ngay sau câu hỏi sáng nay: kỳ hỏi vẫn là kỳ của câu trước
            moi = {"loai": "tong_ket", "tham_so": dict(y0["tham_so"], ky=truoc["tham_so"]["ky"],
                                                       moc_hoi=truoc["tham_so"].get("moc_hoi"), ky_ngam=False)}
            kq = dict(kq, y_dinh=[moi] + kq["y_dinh"][1:])
            nguon_yd += " + ngữ cảnh câu trước"
            vet.append(("3c. Ghép ngữ cảnh", dict(ly_do="câu này chỉ nêu kỳ muốn so, kỳ hỏi lấy từ câu trước", y_dinh=moi)))
        if (kq.get("do_tin_cay", 1) < 0.5 or kq["y_dinh"][0]["loai"] == "khong_ro") and truoc.get("loai") in (
                "tong_ket", "tra_tien_vao", "dong_tien", "khach_quen"):
            t_bd = bo_dau(cau)
            moi = None
            moc = doc_moc_hoi(t_bd)
            if truoc["loai"] in ("tong_ket", "dong_tien", "khach_quen") and (doc_ky_ro(t_bd) or moc):
                moi = {"loai": truoc["loai"], "tham_so": dict(truoc.get("tham_so") or {}, ky=doc_ky_ro(t_bd) or "hom_nay", moc_hoi=moc,
                                                              hoi_thue=False)}
            elif truoc["loai"] == "tra_tien_vao" and doc_khung(t_bd):
                moi = {"loai": "tra_tien_vao", "tham_so": {"so_tien": (truoc.get("tham_so") or {}).get("so_tien"),
                                                           "khung": doc_khung(t_bd)}}
            if moi:
                kq = dict(kq, y_dinh=[moi], do_tin_cay=0.7, hoi_lai=None)
                nguon_yd += " + ngữ cảnh câu trước"
                vet.append(("3c. Ghép ngữ cảnh", dict(ly_do=f"câu trước hỏi {truoc['loai']}, câu này chỉ nêu mốc thời gian",
                                                      y_dinh=moi)))
        if kq.get("do_tin_cay", 1) < 0.5 or kq["y_dinh"][0]["loai"] == "khong_ro":
            hoi = kq.get("hoi_lai") if isinstance(kq.get("hoi_lai"), str) and kq.get("hoi_lai") else None
            hoi = hoi or f"Dạ em chưa nghe rõ ý {g}. {G} nói lại giúp em, ví dụ: “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa”, “thứ Sáu nhắc trả mối rau 3 triệu” nha."
            return self._kq(hoi, [], vet, t0, kq["y_dinh"], nguon_yd, cau=cau)
        try:
            return self._tra_loi(kq["y_dinh"], ma, now, tt, list(vet), t0, cau, nguon_yd=nguon_yd)
        except Exception as e:  # noqa: BLE001 – không để ứng dụng báo lỗi đỏ trước mặt khách
            vet.append(("4. Lỗi khi gọi hàm", f"{type(e).__name__}: {str(e)[:100]} → thử lại bằng bộ hiểu ý định dự phòng."))
            try:
                kq2 = phan_tich(cau)
                if kq2["y_dinh"][0]["loai"] != "khong_ro":
                    return self._tra_loi(lam_sach_y_dinh(kq2["y_dinh"]), ma, now, tt, vet, t0, cau,
                                         nguon_yd="bộ dự phòng (sau lỗi)")
            except Exception as e2:  # noqa: BLE001
                vet.append(("4. Bộ dự phòng cũng lỗi", f"{type(e2).__name__}: {str(e2)[:100]}"))
            return self._kq(f"Dạ em chưa xử lý được câu này. {G} nói lại cách khác giúp em, hoặc em chuyển nhân viên hỗ trợ {g} nha.",
                            [], vet, t0, kq["y_dinh"], nguon_yd, cau=cau)

    def _tac_tu(self, cau, ma, now, tt, vet, t0):
        """Trả (kết quả, dung_ai cho đường dự phòng). Kết quả None = không dùng được câu của tác tử."""
        # Bảng mã ẩn danh của phiên: cùng một tên → cùng một mã [TEN_n] qua các lượt, trong câu khách lẫn trong kết quả hàm.
        bang = tt.setdefault("an_danh", {})
        if len(bang) > 300:  # phiên quá dài: làm mới bảng mã, quên ngữ cảnh AI cũ (mã cũ không còn nghĩa)
            bang.clear()
            tt["lich_su_ai"] = []
        da_che, bang = an_toan.an_danh_phien(cau, bang)
        tt_truoc = copy.deepcopy(tt)  # tác tử lỗi/bị loại thì trả trạng thái về như cũ (không để lại lời nhắc, phiếu thừa)
        t_ai = time.time()
        if hasattr(self.ai, "luot_cuoi"):
            self.ai.luot_cuoi = []
        try:
            txt, cac_lan, cc, _ = tac_tu.chay(self, da_che, bang, ma, now, tt)
        except Exception as e:  # noqa: BLE001
            tt.clear()
            tt.update(tt_truoc)
            vet.append(("3. Tác tử AI", f"Lỗi/hết lượt gọi mô hình → dùng bộ hiểu ý định dự phòng (quy tắc). ({str(e)[:120]})"))
            self._vet_tung_luot(vet)
            return None, False
        ten_mh = getattr(self.ai, "model_dang_dung", None) or "mô hình ngôn ngữ"
        vet.append((f"3. Tác tử AI – {ten_mh} ({int((time.time() - t_ai) * 1000)} ms, {len(cac_lan)} lần gọi hàm)",
                    dict(cau_gui_di=da_che, ma_tam=sorted(set(an_toan.RE_MA.findall(da_che))),
                         so_luot_hoi_thoai_nho=len(tt_truoc.get("lich_su_ai") or []),
                         khong_gui_AI="tên người (thay bằng mã [TEN_n]), số tài khoản, họ tên chủ tài khoản, mật khẩu, mã xác thực")))
        self._vet_tung_luot(vet)
        for ten, ts, kq in cac_lan:  # đúng phần dữ liệu đã gửi mô hình: tên người đã thành mã
            vet.append((f"4. Hàm CHỈ ĐỌC do AI chọn: {ten}", dict(tham_so=ts, ket_qua=kq,
                                                                  ghi_chu="dữ liệu gửi mô hình AI – tên người đã thay bằng mã")))
        # kiểm số, đối chiếu dùng dữ liệu THẬT (trả lại tên) – mã [TEN_n] có chữ số, không được tính là "số có nguồn"
        cac_lan_that = [(ten, an_toan.tra_lai_dinh_danh(ts, bang), an_toan.tra_lai_dinh_danh(kq, bang)) for ten, ts, kq in cac_lan]
        y_dinh = [{"loai": ten, "tham_so": ts} for ten, ts, _ in cac_lan_that] or [{"loai": "tro_chuyen", "tham_so": {}}]
        nguon_them = [an_toan.tra_lai_dinh_danh(" ".join(c for _, c in (tt_truoc.get("lich_su_ai") or [])), bang),
                      f"{now.hour} giờ {now.minute:02d} {now.day}/{now.month}/{now.year}"]
        nut = list(cc.nut)
        if cc.can_xac_thuc and not any(n["id"] == "xac_thuc_app" for n in nut):
            nut.append(dict(id="xac_thuc_app", nhan="✅ Đã xác thực trên app (mô phỏng)"))
        r = self._kq(an_toan.tra_lai_dinh_danh(txt, bang), nut, vet, t0, y_dinh,
                     f"{getattr(self.ai, 'ten', 'AI')} – tác tử gọi hàm ({ten_mh})", cac_lan_that, nguon_them, cau=cau)
        r.update(getattr(cc, "gui_them", None) or {})
        if re.search(r"\[\s*(TEN|STK|TÊN)", r["tra_loi"], re.I):  # AI viết mã lạ/hỏng → không để mã lọt tới khách
            r["kiem_tra"]["so_lieu_khop_nguon"] = False
            r["kiem_tra"]["so_la"] = list(r["kiem_tra"].get("so_la") or []) + ["mã tên không trả lại được"]
        if not r["kiem_tra"]["so_lieu_khop_nguon"] or not txt.strip():
            tt.clear()
            tt.update(tt_truoc)
            vet.append(("5b. Bỏ câu của AI", f"Có con số không nằm trong kết quả hàm {r['kiem_tra']['so_la']} → hiểu ý định bằng "
                                            "bộ quy tắc và trả lời bằng câu mẫu cố định (không gọi AI thêm lần nữa)."))
            return None, False
        ly_do = khai_lam_sai(txt, cac_lan) or doi_chieu_cheo(cau, cac_lan)
        if ly_do:
            tt.clear()
            tt.update(tt_truoc)
            vet.append(("5c. Đối chiếu chéo – bỏ câu của AI", f"{ly_do} → trả lời bằng bộ quy tắc và câu mẫu cố định."))
            return None, False
        vet.append(("5c. Đối chiếu chéo với bộ quy tắc", "khớp – AI đã gọi đúng loại hàm (hoặc câu không cần số liệu)"))
        n = tt.get("nhac_cho")
        if n and n is not tt_truoc.get("nhac_cho") and any(ten == "de_xuat_nhac" for ten, _, _ in cac_lan):
            gio = f"{luc_nhac(n):%H:%M}"
            if gio not in r["tra_loi"] or re.search(r"\b\d+\s*(phút|tiếng|giờ)\s*nữa", r["tra_loi"]) and "nữa" not in n["mo_ta_ngay"]:
                # lời nhắc là việc ghi: câu đọc lại phải nói ĐÚNG giờ đã ghi; AI nói thiếu/sai giờ → đọc lại bằng câu mẫu
                g_, G_ = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
                r["tra_loi"] = "Dạ, " + self._m_nhac_doc_lai(n, g_, G_)[0].lower() + self._m_nhac_doc_lai(n, g_, G_)[1:]
                vet.append(("5d. Đọc lại lời nhắc", f"Câu của AI không nêu đúng giờ đã ghi ({gio}) → đọc lại bằng câu mẫu cố định."))
        if cc.can_xac_thuc:
            tt["cau_cho_xac_thuc"] = dict(cau=cau)  # xác thực xong thì tác tử trả lời lại câu này
        tt["lich_su_ai"] = (list(tt_truoc.get("lich_su_ai") or []) + [("user", da_che), ("model", txt)])[-tac_tu.NHO_TOI_DA:]
        tt["y_dinh_truoc"] = dict(y_dinh[0])
        return r, None

    def _vet_tung_luot(self, vet):
        """Từng lần gọi mô hình của câu này: mô hình, mức suy nghĩ, thời gian, số token suy nghĩ – để biết chậm ở đâu."""
        luot = [dict(x) for x in (getattr(self.ai, "luot_cuoi", None) or []) if isinstance(x, dict)]
        if luot:
            vet.append(("3. Tác tử AI – từng lần gọi mô hình", luot))

    def hieu_y_dinh(self, cau, loc, dung_ai=True, cho_toi_da=8.0):
        """Bước 3, dùng chung cho khung chat và trang đo kiểm. Trả (kết quả, nguồn, câu đã che, bảng mã, lỗi)."""
        da_che, bang = an_toan.che_dinh_danh(cau)
        kq, nguon, loi = None, getattr(self.ai, "ten", "AI"), ""
        if self.ai and dung_ai:
            try:
                kq = self.ai.hieu_y_dinh(da_che, cho_toi_da=cho_toi_da)
                if kq.get("tu_bo_nho"):
                    nguon += " (bộ nhớ đệm)"
            except Exception as e:  # noqa: BLE001
                loi = str(e)[:120]
        if kq is None:
            kq = phan_tich(cau)
            nguon = "bộ dự phòng (quy tắc)"
        try:
            dtc = float(kq.get("do_tin_cay", 1))
        except (TypeError, ValueError):
            dtc = 0.5
        kq = dict(kq, do_tin_cay=dtc, y_dinh=lam_sach_y_dinh(an_toan.tra_lai_dinh_danh(kq.get("y_dinh"), bang)))
        if loc["ket_qua"] == "ngoai_pham_vi" and all(y["loai"] in ("khong_ro", "ngoai_pham_vi") for y in kq["y_dinh"]):
            kq["y_dinh"] = [{"loai": "ngoai_pham_vi", "tham_so": {}}]
        return kq, nguon, da_che, bang, loi

    # ------------------------------------------------------------------
    def _tra_loi(self, ds_y_dinh, ma, now, tt, vet, t0, cau, nguon_yd):
        tt["y_dinh_truoc"] = dict(ds_y_dinh[0]) if ds_y_dinh else None  # để hiểu câu hỏi nối tiếp
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        gd = self.gd[self.gd["ho"] == ma]
        doan, nut, ket_qua_ham, nguon_them = [], [], [], []
        gui_them = {}  # tin gửi thêm sau câu trả lời (tin đòi nợ soạn sẵn, ảnh mã QR)

        # quyền khách cho trợ lý: mục khách đã tắt trong app → báo, không đọc/ghi phần đó (các ý khác vẫn trả lời)
        if any(y["loai"] in MUC_CUA_Y_DINH for y in ds_y_dinh):
            q = self.quyen(ma)
            muc_tat = []
            for y in ds_y_dinh:
                m = MUC_CUA_Y_DINH.get(y["loai"])
                if m and not q.get(m, True) and m not in muc_tat:
                    muc_tat.append(m)
            if muc_tat:
                doan += [self.chan_quyen(ma, m, g, G, q) for m in muc_tat]
                vet.append(("4. Quyền của trợ lý", f"Khách đã tắt quyền {', '.join(QUYEN_TUY_CHON[m] for m in muc_tat)} trong app "
                                                  "→ không đọc, không ghi phần này."))
                con = [y for y in ds_y_dinh if MUC_CUA_Y_DINH.get(y["loai"]) not in muc_tat]
                if not con:
                    return self._kq("\n\n".join(doan), [], vet, t0, ds_y_dinh, nguon_yd, cau=cau)
                ds_y_dinh = con

        if self.btb and any(y["loai"] == "khoan_vay" for y in ds_y_dinh):  # bên thứ ba: ngân hàng chưa mở dữ liệu khoản vay
            doan.append(KHONG_XEM_VAY_BTB.format(g=g, G=G))
            vet.append(("4. Phạm vi dữ liệu", "Bên thứ ba chỉ được xem nhóm (b) Thông tư 64 (tài khoản, lịch sử giao dịch): "
                                             "không có dữ liệu khoản vay."))
            ds_y_dinh = [y for y in ds_y_dinh if y["loai"] != "khoan_vay"]
            if not ds_y_dinh:
                return self._kq("\n\n".join(doan), [], vet, t0, [dict(loai="khoan_vay")], nguon_yd, cau=cau)

        # tầng 3: hỏi khoản vay khi chưa xác thực -> giữ câu hỏi, nhắn mở app
        can_t3 = any(y["loai"] == "khoan_vay" for y in ds_y_dinh)
        con_hieu_luc = tt["xac_thuc_app_den"] and tt["xac_thuc_app_den"] > now
        if can_t3 and not con_hieu_luc:
            tt["cau_cho_xac_thuc"] = dict(y_dinh=ds_y_dinh, cau=cau)
            vet.append(("4. Phân tầng dữ liệu", "Tầng 3 (khoản vay) cần xác thực tách kênh: ngân hàng đẩy thông báo vào app, khách xác thực sinh trắc trong app. Trợ lý KHÔNG gửi link hay nút dẫn ra ngoài."))
            txt = (f"Thông tin khoản vay cần {g} xác nhận trong app cho an toàn. {G} tự mở **app Ngân hàng A** trên điện thoại, "
                   f"em đã gửi sẵn một thông báo chờ xác nhận ở đó. Xác thực vân tay/khuôn mặt xong là em trả lời liền.")
            return self._kq(txt, [dict(id="xac_thuc_app", nhan="✅ Đã xác thực trên app (mô phỏng)")], vet, t0, ds_y_dinh, nguon_yd, cau=cau)

        for y in ds_y_dinh:
            loai, p = y["loai"], y.get("tham_so") or {}
            if loai == "tra_tien_vao":
                r = nv.tra_tien_vao(gd, now, p.get("so_tien"), p.get("khung"))
                ket_qua_ham.append(("tra_tien_vao", dict(so_tien=p.get("so_tien"), khung=p.get("khung")), r))
                doan.append(self._m_tien_vao(r, g, G))
            elif loai == "tong_ket":
                ky, ngay_hoi = giai_moc_hoi(p.get("moc_hoi"), p.get("ky") or "hom_nay", now)
                if ky == "sang_nay" and now.hour >= 12 and re.search(r"sang gio|tu sang", bo_dau(cau)):
                    ky = "hom_nay"  # "sáng giờ" = từ sáng tới giờ: hỏi buổi chiều/tối là cả ngày hôm nay
                dac_biet = tra_loi_ky_dac_biet(ky, ngay_hoi, cau, g, G, ket_qua_ham)
                if dac_biet:
                    doan.append(dac_biet)
                    continue
                r = self._them_ghi_tay(nv.tong_ket(gd, now, ky, ngay_hoi), ma)
                ket_qua_ham.append(("tong_ket", dict(ky=ky, ngay=str(ngay_hoi) if ngay_hoi else None), r))
                if r.get("chua_co_du_lieu"):
                    doan.append(f"Dạ tài khoản của {g} chỉ có dữ liệu từ **{r['du_lieu_tu']}**, nên {r['mo_ta']} em chưa có số liệu ạ.")
                elif r.get("chua_toi") and ngay_hoi:
                    doan.append(f"Dạ {r['mo_ta']} chưa tới {g} ơi. {G} hỏi một ngày đã qua giúp em nha.")
                elif r.get("chua_toi"):
                    doan.append(f"Dạ bây giờ mới {now.hour} giờ {now.minute:02d}, chưa tới {r['mo_ta']} {g} ơi. "
                                f"{G} hỏi “sáng giờ bán được nhiêu” hoặc “hôm nay được bao nhiêu” nha.")
                    nguon_them.append(f"{now.hour} giờ {now.minute:02d}")
                elif r["tang"] == 2 and not tt["xac_thuc_30_ngay"]:
                    doan.append(f"Tổng {r['mo_ta']} là thông tin tầng 2: {g} cần xác thực lại trong app (lần gần nhất đã quá 30 ngày). {G} mở app Ngân hàng A xác thực xong hỏi lại em nha.")
                else:
                    doan.append(self._m_tong_ket(r, g, G, bool(p.get("hoi_thue")),
                                                 bool(p.get("hoi_doanh_thu") or re.search(r"doanh (thu|so)", bo_dau(cau))),
                                                 ky_so_voi=doc_ky_so_voi(bo_dau(cau)), now=now, cau_kt=bo_dau(cau)))
            elif loai == "dong_tien":
                hoi = p.get("hoi_dong_tien") or "thu_chi"
                ky, ngay_hoi = giai_moc_hoi(p.get("moc_hoi"), p.get("ky") or "thang_nay", now)
                dac_biet = tra_loi_ky_dac_biet(ky, ngay_hoi, cau, g, G, ket_qua_ham)
                if dac_biet:
                    doan.append(dac_biet)
                elif ky in nv.TANG_2 and not tt["xac_thuc_30_ngay"]:
                    doan.append(f"Thu chi theo tuần/tháng là thông tin tầng 2: {g} cần xác thực lại trong app (lần gần nhất đã quá 30 ngày). "
                                f"{G} mở app Ngân hàng A xác thực xong hỏi lại em nha.")
                else:
                    r = dtn.dong_tien(ma, self.gd, now, ky, ngay_hoi, p.get("loai_chi"))
                    ket_qua_ham.append(("dong_tien (thu − chi qua tài khoản, chỉ đọc)",
                                        dict(ky=ky, ngay=str(ngay_hoi) if ngay_hoi else None, loai_chi=p.get("loai_chi")), dtn.cong_khai(r)))
                    doan.append(self._m_dong_tien(r, g, G, hoi, ky))
            elif loai == "khach_quen":
                ky, ngay_hoi = giai_moc_hoi(p.get("moc_hoi"), p.get("ky") or "thang_nay", now)
                dac_biet = tra_loi_ky_dac_biet(ky, ngay_hoi, cau, g, G, ket_qua_ham)
                if dac_biet:
                    doan.append(dac_biet)
                elif ky in nv.TANG_2 and not tt["xac_thuc_30_ngay"]:
                    doan.append(f"Số liệu theo tuần/tháng cần {g} xác thực lại trong app (lần gần nhất đã quá 30 ngày) ạ.")
                else:
                    r = dtn.khach_quen(gd, now, ky, ngay_hoi)
                    ket_qua_ham.append(("khach_quen (chỉ đọc)", dict(ky=ky), r))
                    doan.append(self._m_khach_quen(r, g, G))
            elif loai == "mua_tet":
                r = dtn.mua_tet(gd, now)
                ket_qua_ham.append(("mua_tet (giáp Tết năm ngoái so với ngày thường, chỉ đọc)", {}, r))
                doan.append(self._m_mua_tet(r, g, G))
                if r.get("co_du_lieu") and ma in ("tam", "hoa"):
                    nut.append(dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tư vấn vốn nhập hàng Tết"))
            elif loai == "xem_no":
                ds_no = self.doc_so_no(ma, tt, now)
                ten_hoi = p.get("ten") if isinstance(p.get("ten"), str) else None
                x = dtn.tim_no(ds_no, ten_hoi) if ten_hoi else None
                if ten_hoi:
                    ket_qua_ham.append(("so_no_khach – một người (chỉ đọc)", dict(ten=ten_hoi),
                                        dict(con_no=x["con_lai"], tu_ngay=x["ngay_ghi"]) if x else dict(khong_co=ten_hoi)))
                    doan.append(f"📒 **{x['ten']}** còn nợ {g} **{nv.tien(x['con_lai'])}** (ghi từ {x['ngay_ghi']}"
                                + (f", {x['ghi_chu']}" if x.get("ghi_chu") else "") + f"). Trả rồi thì {g} nhắn “{x['ten']} trả rồi” nha."
                                if x else f"📒 Trong sổ nợ không có **{ten_hoi}** (hoặc đã trả hết) {g} ạ.")
                else:
                    r = dtn.xem_no(ds_no, gd, now)
                    ket_qua_ham.append(("so_no_khach (chỉ đọc)", {}, r))
                    txt, n2 = self._m_xem_no(r, g, G, tt)
                    doan.append(txt)
                    nut += n2
            elif loai in ("ghi_no", "gach_no"):
                txt, n2, kqh = self._de_xuat_so_no(loai, p, ma, now, tt, g, G)
                doan.append(txt)
                nut += n2
                ket_qua_ham += kqh
            elif loai == "tra_hang":
                txt, n2, kqh = self._de_xuat_tra_hang(p, ma, now, tt, g, G)
                doan.append(txt)
                nut += n2
                ket_qua_ham += kqh
            elif loai == "nhac_no":
                txt, n2, kqh, them_ = self._de_xuat_nhac_no(p, ma, now, tt, g, G)
                doan.append(txt)
                nut += n2
                ket_qua_ham += kqh
                gui_them.update(them_)
            elif loai == "khoan_vay":
                hoi = p.get("hoi") or "ky_tra_toi"
                r = nv.thong_tin_vay(ma, now.date(), hoi, p.get("so_ngay_tre"))
                ket_qua_ham.append(("thong_tin_vay", dict(hoi=hoi, so_ngay_tre=p.get("so_ngay_tre")), r))
                if r.get("lai_suat"):
                    nguon_them.append(nv.pt(r["lai_suat"]) + "%")  # đúng chuỗi hiển thị trong câu trả lời
                if r.get("tra_truoc"):
                    nguon_them.append(nv.pt(r["tra_truoc"]["ty_le"]) + "%")
                txt, n2 = self._m_vay(r, g, G)
                doan.append(txt)
                nut += n2
            elif loai == "dieu_khoan_phi":
                txt = self._m_dieu_khoan(p.get("cau_hoi") or cau, g, vet, nguon_them)
                doan.append(txt)
            elif loai == "dat_nhac":
                nhac, hoi_lai = tao_loi_nhac(ma, now, p.get("ngay"), p.get("gio"), p.get("viec"), p.get("so_tien"),
                                             p.get("nguoi_nhan"), g)
                ket_qua_ham.append(("giai_luc (ngày giờ nhắc, quy đổi Âm–Dương lịch nếu cần)", dict(ngay=p.get("ngay"), gio=p.get("gio")),
                                    dict(luc=str(nhac["luc"]) if nhac else None, mo_ta=nhac["mo_ta_ngay"] if nhac else None)))
                if not nhac:
                    doan.append(hoi_lai)
                else:
                    tt["nhac_cho"] = nhac
                    doan.append(self._m_nhac_doc_lai(nhac, g, G))
                    nut += [dict(id="xac_nhan_nhac", nhan="✅ Xác nhận"), dict(id="sua_nhac", nhan="✏️ Sửa"),
                            dict(id="huy_nhac_cho", nhan="✖️ Hủy")]
            elif loai == "cach_dung_nhac":
                doan.append(f"Dạ lời nhắc dùng vầy nè {g}: {g} nhắn kiểu “5 phút nữa nhắc tui gọi mối rau”, “3 giờ chiều nhắc trả mối "
                            f"2 triệu”, “thứ Sáu nhắc đóng tiền điện” hay “rằm tháng Chạp nhắc…”. Em đọc lại việc, số tiền và giờ nhắc, "
                            f"{g} bấm **Xác nhận** thì em lưu; đến đúng giờ em nhắn nhắc {g}. Chỉ nói ngày mà không nói giờ thì em nhắc "
                            f"lúc {nv.GIO_NHAC_MAC_DINH} giờ sáng ngày đó.\n\n{G} nhắn “lịch nhắc” để xem, “hủy nhắc” để bỏ. "
                            "Em chỉ nhắc, không chuyển tiền trong Zalo.")
            elif loai == "xem_nhac":
                ket_qua_ham.append(("danh_sach_nhac", {}, dict(so_loi_nhac=len(tt["nhac"]), ds=[
                    dict(luc=str(luc_nhac(n)), mo_ta_ngay=hien_luc(n, now), so_tien=n.get("so_tien")) for n in tt["nhac"]])))
                doan.append(self._m_ds_nhac(tt, g, G, now))
            elif loai == "huy_nhac":
                if tt["nhac_cho"]:
                    tt["nhac_cho"] = None
                    doan.append("Dạ em đã bỏ lời nhắc vừa ghi.")
                elif tt["nhac"]:
                    n = tt["nhac"].pop()
                    ket_qua_ham.append(("huy_nhac (lời nhắc mới nhất)", {}, dict(viec=n["viec"], mo_ta_ngay=hien_luc(n, now))))
                    doan.append(f"Dạ em đã hủy lời nhắc “{n['viec']}” lúc {hien_luc(n, now)}.")
                else:
                    doan.append(f"Hiện {g} chưa có lời nhắc nào để hủy.")
            elif loai == "hen_can_bo":
                doan.append(self.hen_can_bo(ma, now, tt))
                ket_qua_ham.append(("tao_phieu_hen (không phải giao dịch tiền)", {}, tt["phieu"][-1]))
            elif loai == "vi_sao_goi_y":
                txt, so_dung = self._vi_sao(ma)
                ket_qua_ham.append(("thong_tin_cum (K-means, chỉ đọc)", {}, self.cum.thong_tin_ho(ma)))
                nguon_them += so_dung
                doan.append(txt)
            elif loai == "huong_dan":
                cau_hd = p.get("cau_hoi") or cau
                ds_hd = dv.so_tay().tim(cau_hd, k=1, nguong=0.15)
                vet.append(("4. Tra sổ tay hướng dẫn (TF-IDF, chỉ hướng dẫn – không làm thay)",
                            [dict(ma=d["ma"], diem=round(d["diem"], 2)) for d in ds_hd]))
                if ds_hd:
                    ket_qua_ham.append(("huong_dan_dich_vu (sổ tay)", dict(cau_hoi=cau_hd), dv.gon(ds_hd[0])))
                    doan.append(dv.trinh_bay(ds_hd[0], g))
                else:
                    doan.append(f"Dạ em chưa có hướng dẫn cho việc này. {G} nhắn “gặp nhân viên” để em chuyển người hỗ trợ, "
                                f"hoặc gọi tổng đài {dv.TONG_DAI} nha.")
            elif loai == "lai_suat_tiet_kiem":
                r = dv.lai_suat(p.get("so_tien"), p.get("ky_han_thang"))
                ket_qua_ham.append(("lai_suat_tiet_kiem (bảng giả lập)", dict(so_tien=p.get("so_tien"), ky_han_thang=p.get("ky_han_thang")), r))
                doan.append(self._m_lai_suat(r, g))
            elif loai == "bao_tien_vao":
                r = self.dat_bao_tien_vao(now, tt, p.get("nguong"), bool(p.get("tat")))
                ket_qua_ham.append(("dat_bao_tien_vao (cài đặt tin chủ động, không phải giao dịch)", dict(nguong=p.get("nguong")), r))
                doan.append(self._m_bao_tien(r, g, G))
            elif loai == "menu":
                txt_menu = dv.danh_muc(g, self.btb)
                nguon_them.append(txt_menu)
                doan.append(txt_menu)
            elif loai == "chuyen_tien":
                doan.append(f"Dạ, em **không chuyển tiền được trong Zalo** để giữ an toàn cho {g}. {G} mở **app Ngân hàng A** để chuyển nhé. "
                            f"Nếu cần, em đặt lời nhắc chuyển khoản giúp {g} (ví dụ: “thứ Sáu nhắc trả mối rau 3 triệu”).")
            elif loai == "bao_mat" and self.btb and ct.TIN_GON:
                doan.append(f"⚠️ Em **không bao giờ hỏi** mật khẩu hay mã xác nhận, ngân hàng cũng vậy. {G} đừng gửi vào đây nha, lỡ gửi rồi thì xóa tin đó đi. "
                            f"Ai hỏi {g} những thứ này là lừa đảo.")
            elif loai == "bao_mat":
                doan.append(f"⚠️ Ngân hàng A **không bao giờ** hỏi mật khẩu, mã OTP hay mã xác thực, kể cả qua Zalo. Ai hỏi những thông tin này là lừa đảo — {g} đừng cung cấp nha.")
            elif loai == "han_muc_vay":
                doan.append(f"Dạ, hạn mức vay phải do cán bộ tín dụng thẩm định nên em không ước tính và không hứa được duyệt. {G} muốn em hẹn cán bộ tín dụng gọi tư vấn không ạ?")
                nut.append(dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"))
            elif loai == "tu_van_thue" and self.btb:
                doan.append(f"Dạ em không thay cơ quan thuế được, nhưng em ước tính được doanh thu năm và số thuế theo tiền hàng em thấy: "
                            f"{g} nhắn **thuế năm nay**. Khai và nộp thuế thì {g} làm trên **eTax Mobile** hoặc hỏi cơ quan thuế nơi kinh doanh.")
            elif loai == "tu_van_thue":
                doan.append(f"Dạ em không tư vấn thuế. {G} xem và khai thuế trên ứng dụng **eTax Mobile** của cơ quan thuế, hoặc hỏi cơ quan thuế nơi kinh doanh. Em có thể cho {g} xem tổng tiền vào tài khoản để tham khảo.")
            elif loai in ("gap_nhan_vien", "ngoai_pham_vi"):
                so_phieu = len(tt["phieu"])
                txt, n2 = self.chuyen_nhan_vien(ma, now, tt, loai == "ngoai_pham_vi")
                if len(tt["phieu"]) > so_phieu:
                    ket_qua_ham.append(("tao_phieu_goi_lai (ngoài giờ)", {}, tt["phieu"][-1]))
                doan.append(txt)
                nut += n2
            elif loai == "chao_hoi":
                if re.search(r"cam on|thank|cam ou", bo_dau(cau)):
                    doan.append(f"Dạ không có chi ạ! {G} cần gì cứ nhắn em nha.")
                else:
                    doan.append(f"Dạ em đây! {G} cần xem tiền vào, tổng kết, khoản vay hay đặt lời nhắc ạ?")
        for ten, tham_so, r in ket_qua_ham:
            vet.append((f"4. Hàm CHỈ ĐỌC: {ten}", dict(tham_so=tham_so, ket_qua=r)))
        txt = "\n\n".join(x for x in doan if x)
        if not txt.strip():  # không để khách nhận bong bóng rỗng
            txt = f"Dạ em chưa rõ ý {g}. {G} nói lại giúp em, hoặc nhắn “gặp nhân viên” để em chuyển người hỗ trợ nha."
        r = self._kq(txt, nut, vet, t0, ds_y_dinh, nguon_yd, ket_qua_ham, nguon_them, cau=cau)
        r.update(gui_them)
        return r

    def _kq(self, txt, nut, vet, t0, y_dinh, nguon_yd="", ket_qua_ham=None, nguon_them=None, cau=""):
        """Bước 5: bỏ mọi đường link, rồi kiểm tra MỌI con số trong câu trả lời có nguồn: kết quả hàm nghiệp vụ,
        điều khoản được trích, tham số đã hiểu từ câu hỏi, chính câu hỏi của khách hoặc số cố định của mẫu câu."""
        txt, co_link = an_toan.loai_link(txt)
        so_nguyen = _cac_so_nguyen(ket_qua_ham)
        nguon = " ".join([
            json.dumps([r for _, _, r in (ket_qua_ham or [])], default=str, ensure_ascii=False),
            " ".join(nv.tien(x) for x in so_nguyen),
            " ".join(nv.tien_lam_tron(x) for x in so_nguyen),
            " ".join(nguon_them or []),
            json.dumps(y_dinh, default=str, ensure_ascii=False),
            cau or "",
            SO_CO_DINH,
        ])
        dung, la = an_toan.kiem_tra_so(_bo_markdown(txt), nguon)
        kiem_tra = dict(khong_chua_link=not co_link, so_lieu_khop_nguon=dung, so_la=la)
        vet.append(("5. Ghép câu trả lời theo mẫu cố định + kiểm tra tự động", kiem_tra))
        return dict(tra_loi=txt, nut=nut, vet=vet, y_dinh=y_dinh, nguon_y_dinh=nguon_yd, kiem_tra=kiem_tra,
                    thoi_gian_ms=int((time.time() - t0) * 1000))

    # ---------------- các mẫu câu trả lời ----------------
    def _m_tien_vao(self, r, g, G):
        if r["so_tien"]:
            st = nv.tien(r["so_tien"])
            if r["so_khop"] == 0:
                s = f"**Chưa có** {g} ơi. Trong {r['mo_ta']} chưa có khoản {st} nào vào."
                if r["gan_nhat"]:
                    s += f" Khoản gần nhất là **{nv.tien(r['gan_nhat']['so_tien'])} lúc {r['gan_nhat']['gio']}**" + (
                        f" (vào {r['gan_nhat']['ngan_hang']})." if r["gan_nhat"].get("ngan_hang") else ".")
                s += f"\n\n_Em tra theo số tiền và giờ, không theo tên (khách có thể chuyển bằng tài khoản người nhà). Nếu khách đưa bill mà chưa thấy tiền, {g} cẩn thận bill giả nha._"
                return s
            ds = "; ".join(f"lúc {k['gio']} từ {k['nguoi']}" + (f" (vào {k['ngan_hang']})" if k.get("ngan_hang") else "")
                           for k in r["cac_khoan"])
            return f"**Có rồi** {g}: {r['so_khop']} khoản {st} vào trong {r['mo_ta']} — {ds}."
        if r["so_khop"] == 0:
            s = f"Trong {r['mo_ta']} chưa có khoản tiền vào nào."
            if r["gan_nhat"]:
                s += f" Khoản gần nhất là {nv.tien(r['gan_nhat']['so_tien'])} lúc {r['gan_nhat']['gio']}."
            return s
        ds = "\n".join(f"- {k['gio']}: **{nv.tien(k['so_tien'])}** – {k['nguoi']}" + (f" · {k['ngan_hang']}" if k.get("ngan_hang") else "")
                       for k in r["cac_khoan"][:5])
        return f"Trong {r['mo_ta']} có **{r['so_khop']} khoản** tiền vào, tổng **{nv.tien(r['tong_khop'])}**. Mấy khoản gần nhất:\n{ds}"

    KY_BUOI = {"sang_nay", "chieu_nay"}  # kỳ nửa ngày: tiền mặt, tiền ví ghi theo NGÀY nên không chia được theo buổi

    def _them_ghi_tay(self, r, ma):
        """Gắn tiền mặt, tiền ví chủ hộ tự ghi trong kỳ (theo ngày) vào kết quả tổng kết (bên thứ ba)."""
        if self.btb and self.ghi_tay and ma and r.get("khoang") and r.get("ky") not in self.KY_BUOI:
            r["ghi_tay"] = nv.ghi_tay_trong_ky(self.ghi_tay(ma), *r["khoang"])
            r["ghi_tay"]["ban_duoc_ca_tu_ghi"] = r["tong"] + r["ghi_tay"]["doanh_thu"]  # số cộng có trong kết quả hàm (kiểm số)
        return r

    def _m_tong_ket(self, r, g, G, hoi_thue, hoi_doanh_thu=False, ky_so_voi=None, now=None, cau_kt=None):
        tien = nv.tien if r["tang"] == 1 else nv.tien_lam_tron
        s = f"{viet_hoa(r['mo_ta'])} {g} có **{nv.so(r['so_khoan'])} khoản** tiền vào, tổng **{tien(r['tong'])}**"
        if r["chenh_pt"] is not None:
            xu = "tăng" if r["chenh_pt"] >= 0 else "giảm"
            s += f", {xu} {abs(r['chenh_pt'])}% so với {r['mo_ta_ss']} ({tien(r['tong_ss'])})"
        s += "."
        # Khách muốn so với một kỳ KHÁC LOẠI/KHÁC ĐỘ DÀI (sáng nay với cả ngày hôm qua, tuần với tháng, quý với cả năm): không so,
        # nói rõ vì sao. "Hôm nay so với hôm qua", "tháng này so với tháng trước" là cách nói thường → đã so cùng kỳ, không cần ghi chú.
        ghi_lech = ""
        if ky_so_voi and now is not None and r.get("khoang") and ky_so_voi != r.get("ky"):
            loai = lambda k: ("ngay" if k in ("sang_nay", "chieu_nay") or k.startswith("hom") else k.split("_")[0])  # noqa: E731
            a2, b2, mo_ta2 = nv._ky(ky_so_voi, now)[:3]
            l1 = (r["khoang"][1] - r["khoang"][0]).total_seconds()
            l2 = (min(b2, now) - a2).total_seconds()
            noi_ca = bool(re.search(r"\bca (ngay|tuan|thang|quy|nam)\b", cau_kt or ""))
            if l1 > 0 and l2 > 0 and max(l1, l2) / min(l1, l2) > 1.12 and (noi_ca or loai(ky_so_voi) != loai(r.get("ky") or "")):
                ghi_lech = (f"\n\n_{G} muốn so với {('cả ngày ' if ky_so_voi.startswith('hom') else 'cả ') if noi_ca else ''}{mo_ta2}: hai khoảng không cùng "
                            f"độ dài nên em không so (so vậy dễ hiểu nhầm là bán kém/bán hơn)."
                            + (f" Em so với {r['mo_ta_ss']} cho cân._" if r["chenh_pt"] is not None else "_"))
        if r["gio_dong"] is not None and r["tang"] == 1:
            s += f" Đông khách nhất khoảng {r['gio_dong']}–{r['gio_dong_den']} giờ."
        if self.btb and len(r.get("theo_ngan_hang") or []) > 1 and r["tong"]:
            s += "\nTrong đó: " + " · ".join(f"{x['ngan_hang']} **{tien(x['tong'])}**" for x in r["theo_ngan_hang"]) + "."
        s += ghi_lech
        gt = r.get("ghi_tay") or {}
        if self.btb and any(gt.get(k) for k in ("tien_mat", "tien_vi", "ban_chiu", "no_cu", "tra_hang", "anh_nh")):
            s += (f"\n\nTính cả phần {g} tự ghi thì {r['mo_ta']} bán được **{tien(r['tong'] + gt['doanh_thu'])}**:"
                  f"\n• Qua ngân hàng em đang xem: {tien(r['tong'])}"
                  + (f"\n• Tiền ví {g} báo: {tien(gt['tien_vi'])}" if gt.get("tien_vi") else "")
                  + (f"\n• Tiền mặt {g} ghi: {tien(gt['tien_mat'])}" if gt.get("tien_mat") else "")
                  + (f"\n• Bán chịu (ghi sổ nợ, chưa thu tiền): {tien(gt['ban_chiu'])}" if gt.get("ban_chiu") else "")
                  + (f"\n• Nợ cũ khách trả (tính vào ngày bán): {tien(gt['no_cu'])}" if gt.get("no_cu") else "")
                  + (f"\n• Ngân hàng chưa nối ({g} gửi ảnh): {tien(gt['anh_nh'])}" if gt.get("anh_nh") else "")
                  + (f"\n• Trừ hàng khách trả lại: −{tien(gt['tra_hang'])}" if gt.get("tra_hang") else ""))
        tn = r.get("thu_no") or {}
        if self.btb and tn.get("so"):
            s += (f"\n\n_Có {tien(tn['tong'])} khách chuyển khoản trả nợ ({tn['so']} khoản): em không cộng ở dòng ngân hàng để khỏi tính "
                  f"2 lần – bán chịu đã tính lúc bán" + (", nợ cũ em cộng ở dòng “nợ cũ khách trả”" if gt.get("no_cu") else "") + "._")
        rv = r.get("rut_vi_cho") or {}
        if self.btb and rv.get("so"):
            s += (f"\n\n_Có {tien(rv['tong'])} {g} rút từ ví về (lúc {', '.join(rv['luc'][:3])}). Đây là tiền đã nằm trong ví, không "
                  f"phải khoản bán mới, nên em không cộng vào đây; tiền bán qua ví em tính theo các lần {g} báo. Nhắn **xem khoản chưa rõ** "
                  f"để báo em khoản đó {g} đã báo chưa._")
        nt = r.get("nop_tm_cho") or {}
        if self.btb and nt.get("so"):
            s += (f"\n\n_Có {tien(nt['tong'])} {g} nộp tiền mặt vào tài khoản (lúc {', '.join(nt['luc'][:3])}). Đây là tiền mặt đã bán "
                  f"từ trước, không phải khoản bán mới, nên em không cộng vào đây; tiền mặt em tính theo các lần {g} ghi. Nhắn **xem "
                  f"khoản chưa rõ** để báo em khoản đó {g} đã ghi chưa._")
        if self.btb and r.get("co_san"):
            s += (f"\n\n_Tiền sàn TMĐT trả về trong kỳ ({tien(r['san_ky']['tong'])}) em để riêng, không cộng vào đây vì sàn trả theo tuần "
                  f"cho đơn đã bán trước đó; khi tính thuế năm em vẫn cộng vì đó là doanh thu._")
        if r["so_khoan_loai_ra"]:
            if self.btb:
                s += (f"\n\n_Em đã không tính {r['so_khoan_loai_ra']} khoản không phải tiền hàng (giải ngân, {g} tự chuyển giữa "
                      f"các tài khoản, hoàn tiền"
                      + (f", tiền cá nhân {g} đã đánh dấu" if r.get("co_ca_nhan") else "") + ")._")
            else:
                s += f"\n\n_Em đã không tính {r['so_khoan_loai_ra']} khoản có mã nội bộ (giải ngân, tự chuyển cùng ngân hàng, hoàn tiền)._"
        if r.get("du_lieu_tu"):
            s += f"\n\n_Tài khoản có dữ liệu từ {r['du_lieu_tu']}, nên em chỉ tính từ ngày đó._"
        if r["tang"] == 2:
            s += "\n\n_Số đã làm tròn; đây là tiền vào tài khoản kinh doanh để tham khảo, không phải doanh thu._"
            if self.btb:
                s += f"\n_Muốn biết khoản nào là tiền hàng, khoản nào không, {g} nhắn **tách tiền hàng**._"
        elif hoi_doanh_thu:
            s += (f"\n\n_Đây là tiền khách **chuyển khoản** vào tài khoản. Tiền mặt em không thấy, nên doanh thu thật của {g} "
                  f"sẽ cao hơn số này._")
        if hoi_thue and self.btb:
            s += (f"\n\n📌 Về thuế: con số này **chỉ là tiền vào các tài khoản {g} cho em xem**, chưa gồm tiền mặt và tài khoản chưa kết nối, "
                  f"nên chưa phải doanh thu tính thuế." + (f" {G} nhắn **thuế năm nay** để xem doanh thu năm và mốc 1 tỷ." if ct.TIN_GON else
                  f" Em không so với ngưỡng thuế và không tư vấn thuế; {g} kiểm tra trên ứng dụng **eTax Mobile** của cơ quan thuế nha."))
        elif hoi_thue:
            s += (f"\n\n📌 Về thuế: con số này **chỉ là tiền vào tài khoản tại Ngân hàng A**, chưa gồm tiền mặt và tài khoản khác, "
                  f"nên chưa phải doanh thu tính thuế. Em không so với ngưỡng thuế và không tư vấn thuế; {g} kiểm tra trên ứng dụng **eTax Mobile** của cơ quan thuế nha.")
        return s

    def _m_dong_tien(self, r, g, G, hoi, ky):
        if r.get("chua_toi"):
            return f"Dạ {r['ky']} chưa tới {g} ơi."
        if r.get("ngoai_khoang"):
            return f"Dạ {r['ghi_chu']} {G} hỏi tháng này hoặc tháng trước giúp em nha."
        k = r["ky"]
        if hoi == "chi" and r.get("loai_hoi"):
            ten = r["loai_hoi"].lower()
            if not r.get("loai_hoi_tong_hien_thi"):
                return f"Trong {k} chưa có khoản **{ten}** nào trả qua tài khoản của {g} ạ."
            ds = "\n".join(f"- {x['luc']}: **{x['so_tien_hien_thi']}** – {x['noi_dung']}" for x in r["loai_hoi_cac_lan"])
            return f"{viet_hoa(ten)} {k} trả qua tài khoản: **{r['loai_hoi_tong_hien_thi']}** ({r['loai_hoi_so_lan']} lần).\n{ds}"
        if hoi == "chi":
            cp = "\n".join(f"- {x['loai']}: **{x['tong_hien_thi']}** ({x['so_lan']} lần)" for x in r["cac_khoan_chi_phi"])
            s = f"Tiền ra {k} của {g}:\n{cp or '- Chưa có khoản chi phí nào trả qua tài khoản.'}"
            s += f"\n→ Chi phí kinh doanh: **{r['chi_phi_kinh_doanh_hien_thi']}**"
            if r["tien_ra_khong_phai_chi_phi"]:
                s += "\n\nNgoài ra (không phải chi phí): " + "; ".join(
                    f"{x['loai'].lower()} {x['tong_hien_thi']}" for x in r["tien_ra_khong_phai_chi_phi"]) + "."
            return s
        if hoi == "loi_nhuan":
            s = (f"Dạ em **không tính được lợi nhuận thật** vì ngân hàng chỉ thấy tiền đi qua tài khoản (không thấy tiền mặt, hàng còn "
                 f"tồn, chi phí trả bằng tiền mặt). Em tính giúp {g} **thu − chi qua tài khoản** {k} nha:\n")
        else:
            s = f"Thu chi qua tài khoản {k}:\n"
        cp = ", ".join(f"{x['loai'].lower()} {x['tong_hien_thi']}" for x in r["cac_khoan_chi_phi"][:4])
        s += (f"- Tiền bán hàng vào: **{r['tien_ban_hang_vao_hien_thi']}** ({nv.so(r['so_khoan_vao'])} khoản)\n"
              f"- Chi phí kinh doanh trả qua tài khoản: **{r['chi_phi_kinh_doanh_hien_thi']}**" + (f" ({cp})" if cp else "") + "\n"
              f"- **Còn lại: {r['chenh_lech_thu_tru_chi_phi_hien_thi']}**" + (" (chi nhiều hơn thu)" if r.get("_am") else ""))
        if r["tien_ra_khong_phai_chi_phi"]:
            s += "\n\n_Không tính là chi phí: " + "; ".join(
                f"{x['loai'].lower()} {x['tong_hien_thi']}" for x in r["tien_ra_khong_phai_chi_phi"]) + "._"
        if ky not in nv.TANG_2:
            s += f"\n\n_Tính theo một ngày dễ lệch (trả mối, nhập hàng không trùng ngày bán); {g} hỏi “tháng này lời bao nhiêu” sẽ sát hơn._"
        s += f"\n\n_{G} cộng thêm tiền mặt bán được, trừ chi phí trả tiền mặt thì ra số lời gần đúng hơn._"
        return s

    def _m_khach_quen(self, r, g, G):
        if r.get("chua_toi"):
            return f"Dạ {r['ky']} chưa tới {g} ơi."
        if not r.get("so_nguoi_chuyen"):
            return f"Trong {r['ky']} chưa có ai chuyển khoản cho {g} ạ."
        ds = "\n".join(f"- {x['ten_da_che']}: {x['so_lan']} lần, {x['tong_hien_thi']}" for x in r["khach_chuyen_nhieu_nhat"])
        return (f"{viet_hoa(r['ky'])} có **{nv.so(r['so_nguoi_chuyen'])} người** chuyển khoản cho {g}; **{nv.so(r['so_khach_quay_lai'])} người** "
                f"quay lại từ 2 lần trở lên, mang về **{r['phan_tram_tien_tu_khach_quay_lai']}%** tiền vào. Chuyển nhiều nhất:\n{ds}"
                f"\n\n_Tên đã che như trong sao kê. Khách trả tiền mặt hoặc dùng tài khoản người nhà thì em không thấy._")

    def _m_mua_tet(self, r, g, G):
        sau = f"Tết sắp tới rơi vào **{r['tet_sap_toi']}**, còn **{r['con_ngay_toi_tet']} ngày**."
        if not r.get("co_du_lieu"):
            tu = f" từ {r['du_lieu_tu']}" if r.get("du_lieu_tu") else ""
            return f"Dạ tài khoản của {g} có dữ liệu{tu} nên em chưa có số mùa Tết vừa rồi để so. {sau}"
        tg = r["tang_phan_tram"]
        so = "" if tg is None else (f", **{'tăng' if tg >= 0 else 'giảm'} {abs(tg)}%** so với ngày thường trước đó "
                                    f"({r['trung_binh_ngay_thuong_truoc_do_hien_thi']}/ngày)")
        s = (f"Giáp Tết vừa rồi ({r['giap_tet']}, {r['so_ngay']} ngày trước mùng 1) tiền vào tài khoản của {g} "
             f"**{r['tong_giap_tet_hien_thi']}** ({nv.so(r['so_khoan'])} khoản), trung bình **{r['trung_binh_ngay_giap_tet_hien_thi']}/ngày**{so}. "
             f"Ngày nhiều nhất là {r['ngay_ban_nhieu_nhat']} ({r['ngay_ban_nhieu_nhat_hien_thi']}).\n\n{sau}")
        if tg is not None and tg > 0:
            s += f" {G} nên tính trước tiền nhập hàng Tết; cần thêm vốn thì em hẹn cán bộ tín dụng gọi tư vấn."
        return s + "\n\n_Chỉ tính tiền chuyển khoản vào tài khoản, chưa gồm tiền mặt._"

    def _m_xem_no(self, r, g, G, tt):
        if not r["so_nguoi_con_no"]:
            return f"📒 Sổ nợ của {g} đang trống. Muốn ghi thì nhắn kiểu “chị Ba nợ 200 ngàn” nha.", []
        ds = "\n".join(f"- **{x['ten']}**: {x['con_no_hien_thi']} (ghi từ {x['tu_ngay']})" for x in r["danh_sach"])
        s = f"📒 Sổ nợ: **{r['so_nguoi_con_no']} người** còn nợ {g}, tổng **{r['tong_con_no_hien_thi']}**:\n{ds}"
        nut = []
        if r.get("co_the_da_tra"):
            h = r["co_the_da_tra"][0]
            s += (f"\n\n💡 Có khoản **{h['so_tien_hien_thi']}** vào lúc {h['luc']} ngày {h['ngay']} (từ {h['nguoi_chuyen_da_che']}) — "
                  f"đúng bằng số **{h['ten']}** còn nợ. Có phải {h['ten']} trả không ạ?")
            tt["no_goi_y"] = dict(ten=h["ten"], so_tien=h.get("so_tien"), ma_gd=h.get("ma_gd"), ma_nh=h.get("ma_nh"))
            nut = [dict(id="gach_no_goi_y", nhan=f"✅ Đúng, gạch nợ {h['ten']}"), dict(id="bo_qua_goi_y_no", nhan="Không phải")]
        return s + "\n\n_Sổ nợ chỉ để {g} ghi nhớ, không phải giao dịch tiền. Ghi thêm: “anh Tư nợ 150 ngàn”; gạch: “chị Ba trả rồi”._".format(g=g), nut

    def _de_xuat_so_no(self, loai, p, ma, now, tt, g, G):
        """Ghi tạm việc ghi/gạch nợ, đọc lại cho chủ hộ xác nhận (giống lời nhắc). Trả (câu, nút, kết quả hàm).
        Bên thứ ba có sổ Xì Mi: ghi nợ = BÁN CHỊU → hỏi bán hôm nay hay ngày khác (doanh thu tính ngày bán); gạch nợ → hỏi khách trả
        tiền mặt hay chuyển khoản (chuyển khoản thì đánh dấu khoản tiền vào là "khách trả nợ" để không cộng doanh thu lần nữa) hoặc
        ghi nhầm (bỏ luôn phần doanh thu bán chịu đã cộng)."""
        ten = p.get("ten")
        ten = (re.sub(r"\s+", " ", ten).strip()[:40].strip() or None) if isinstance(ten, str) else None
        st = p.get("so_tien")
        try:
            st = int(st) if st not in (None, "", False, True) else None
        except (TypeError, ValueError):
            st = None
        if st is not None and not (1_000 <= st <= 1_000_000_000):  # số nợ vô lý (âm, quá lớn) → hỏi lại, không ghi
            return (f"Dạ số tiền {nv.tien(st) if st > 0 else str(st)} nghe chưa đúng {g} ơi. {G} nói lại số tiền giúp em nha, "
                    f"ví dụ “chị Ba nợ 200 ngàn”.", [], [("kiểm tra số tiền sổ nợ", {}, dict(so_tien=st, vi_du="chị Ba nợ 200 ngàn"))])
        ds_no = self.doc_so_no(ma, tt, now)
        if loai == "ghi_no":
            if ten and not st:
                return (f"Dạ **{ten}** nợ bao nhiêu {g}? {G} nhắn kiểu “{ten} nợ 200 ngàn” giúp em nha.", [],
                        [("hỏi lại số tiền", {}, dict(vi_du="nợ 200 ngàn"))])
            if not ten or not st:
                return (f"Dạ {g} cho em **tên người nợ** và **số tiền** nha, ví dụ: “chị Ba nợ 200 ngàn”.", [],
                        [("hỏi lại", {}, dict(vi_du="chị Ba nợ 200 ngàn"))])
            cu = dtn.tim_no(ds_no, ten)
            tt["no_cho"] = dict(hanh_dong="ghi", ten=cu["ten"] if cu else ten, so_tien=int(st), ghi_chu=p.get("ghi_chu"))
            s = f"📒 Em ghi vào sổ nợ: **{tt['no_cho']['ten']}** nợ **{nv.tien(st)}**"
            s += f" ({p['ghi_chu']})" if p.get("ghi_chu") else ""
            kq = dict(ten=tt["no_cho"]["ten"], so_tien_ghi=int(st), dang_no=cu["con_lai"] if cu else 0,
                      sau_khi_ghi=(cu["con_lai"] if cu else 0) + int(st))
            if cu:
                s += f". {cu['ten']} đang nợ sẵn **{nv.tien(cu['con_lai'])}**, ghi thêm thành **{nv.tien(kq['sau_khi_ghi'])}**"
            if self.noi_doanh_thu and ct.TIN_GON:
                s = (f"📒 **{tt['no_cho']['ten']}** nợ **{nv.tien(st)}**" + (f" ({p['ghi_chu']})" if p.get("ghi_chu") else "")
                     + (f", cộng với nợ cũ là **{nv.tien(kq['sau_khi_ghi'])}**" if cu else "") + f". Bán hôm nay phải không {g}?\n"
                     f"_Em tính luôn vào tiền bán, lúc {tt['no_cho']['ten']} trả em không cộng lần nữa._")
                return (s, [dict(id="xac_nhan_no", nhan="✅ Đúng, bán hôm nay"),
                            dict(id="ghi_no_ngay_khac", nhan="📅 Nợ cũ, bán ngày khác"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                        [("so_no_khach – ghi tạm bán chịu (chờ xác nhận, không phải giao dịch tiền)", dict(ten=ten, so_tien=st), kq)])
            if self.noi_doanh_thu:
                s += (f".\nBán chịu vẫn là **doanh thu của ngày bán** (dù chưa thu tiền), nên em cộng {nv.tien(st)} vào doanh thu "
                      f"**hôm nay**; lúc {tt['no_cho']['ten']} trả, em không cộng lần nữa. Đúng không ạ?")
                return (s, [dict(id="xac_nhan_no", nhan="✅ Đúng, bán hôm nay"),
                            dict(id="ghi_no_ngay_khac", nhan="📅 Nợ cũ – bán ngày khác"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                        [("so_no_khach – ghi tạm bán chịu (chờ xác nhận, không phải giao dịch tiền)", dict(ten=ten, so_tien=st), kq)])
            return (s + ". Đúng không ạ?", [dict(id="xac_nhan_no", nhan="✅ Đúng, ghi vào sổ"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                    [("so_no_khach – ghi tạm (chờ xác nhận, không phải giao dịch tiền)", dict(ten=ten, so_tien=st), kq)])
        if not ten:
            return (f"Dạ {g} cho em biết **ai trả** nha, ví dụ: “chị Ba trả rồi” hoặc “anh Tư trả 100 ngàn”.", [],
                    [("hỏi lại", {}, dict(vi_du="anh Tư trả 100 ngàn"))])
        x = dtn.tim_no(ds_no, ten)
        if not x:
            con = [y["ten"] for y in ds_no if y["con_lai"] > 0]
            s = f"Em không thấy **{ten}** trong sổ nợ của {g}."
            gan = next((y for y in ds_no if y["con_lai"] > 0 and bo_dau(y["ten"]).split()[-1:] == bo_dau(ten).split()[-1:]), None)
            if gan and ct.TIN_GON:  # "chú Bảy" mà sổ ghi "anh Bảy"
                return (s + f" Có phải **{gan['ten']}** (đang nợ {nv.tien(gan['con_lai'])}) không? Phải thì {g} nhắn **{gan['ten']} trả rồi**.", [], [])
            return (s + (f" Sổ đang có: {', '.join(con)}." if con else " Sổ nợ đang trống."), [], [])
        gach = min(int(st), x["con_lai"]) if st else x["con_lai"]
        con_lai = x["con_lai"] - gach
        tt["no_cho"] = dict(hanh_dong="gach", ten=x["ten"], so_tien=gach)
        s = f"📒 Gạch nợ **{x['ten']}**: trả **{nv.tien(gach)}**" + (f", còn nợ **{nv.tien(con_lai)}**" if con_lai else ", **hết nợ**")
        T = viet_hoa(x["ten"])
        if st and int(st) > x["con_lai"]:
            s += f" ({x['ten']} chỉ còn nợ {nv.tien(x['con_lai'])} nên em gạch bấy nhiêu)"
        kq = dict(ten=x["ten"], dang_no=x["con_lai"], gach=gach, con_lai=con_lai)
        if self.noi_doanh_thu and ct.TIN_GON:
            return (s + f".\n{T} trả **tiền mặt** hay **chuyển khoản** vậy {g}?",
                    [dict(id="xac_nhan_no", nhan="💵 Tiền mặt"), dict(id="gach_ck", nhan="🏦 Chuyển khoản"),
                     dict(id="gach_nham", nhan="✏️ Ghi nhầm, bỏ khoản nợ"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                    [("so_no_khach – gạch tạm (chờ xác nhận)", dict(ten=ten, so_tien=st), kq)])
        if self.noi_doanh_thu:
            s += (f". {T} trả **tiền mặt** hay **chuyển khoản**? (Chuyển khoản thì em đánh dấu khoản tiền vào đó là trả nợ, "
                  f"không cộng doanh thu lần nữa.) Ghi nhầm thì chọn bỏ khoản nợ.")
            return (s, [dict(id="xac_nhan_no", nhan="✅ Trả tiền mặt"), dict(id="gach_ck", nhan="✅ Trả chuyển khoản"),
                        dict(id="gach_nham", nhan="✏️ Ghi nhầm – bỏ khoản nợ"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                    [("so_no_khach – gạch tạm (chờ xác nhận)", dict(ten=ten, so_tien=st), kq)])
        return (s + ". Đúng không ạ?", [dict(id="xac_nhan_no", nhan="✅ Đúng, gạch nợ"), dict(id="huy_no_cho", nhan="✖️ Thôi")],
                [("so_no_khach – gạch tạm (chờ xác nhận)", dict(ten=ten, so_tien=st), kq)])

    def _tim_khoan_tra_no(self, ma, so_tien, now, so_ngay=7, sau=None):
        """Khoản tiền vào (chưa được chủ hộ đánh dấu) đúng số tiền, trong 7 ngày qua và SAU lúc ghi nợ (`sau`), gần nhất trước → dòng
        giao dịch hoặc None."""
        gd = self.gd[self.gd["ho"] == ma]
        if not len(gd) or "ma_gd" not in gd:
            return None
        v = gd[(gd["loai"] == "ban_hang") & (gd["so_tien"] == int(so_tien)) & (gd["thoi_gian"] <= now)
               & (gd["thoi_gian"] > max(now - timedelta(days=so_ngay), sau or datetime.min))]
        if "xac_nhan" in v:
            v = v[v["xac_nhan"] != "chu_ho"]
        return v.sort_values("thoi_gian").iloc[-1] if len(v) else None

    def _danh_dau_tra_no(self, ma, ma_gd, ten, ma_nh=None):
        if self.gan_nhan and ma_gd:
            self.gan_nhan(ma, "thu_no", ma_gd=str(ma_gd), mo_ta=f"{ten} trả nợ", ma_nh=ma_nh or None)
            return True
        return False

    def xac_nhan_so_no(self, ma, now, tt, cach="tien_mat"):
        """Lưu việc ghi/gạch nợ chủ hộ vừa xác nhận. cach (gạch nợ): tien_mat | chuyen_khoan | nham (ghi nhầm)."""
        g = HO_MAU[ma]["goi"]
        c = tt.get("no_cho")
        if not c:
            return "Việc ghi sổ nợ này đã được xử lý rồi ạ."
        tt["no_cho"] = None
        if c["hanh_dong"] == "ghi":
            ngay_ban = c.get("ngay") if isinstance(c.get("ngay"), date) else now.date()
            nam_truoc = bool(c.get("nam_truoc"))
            x, _ = self.sua_so_no(ma, tt, now, lambda ds: dtn.ghi_no(ds, c["ten"], c["so_tien"], now, c.get("ghi_chu"),
                                                                    ngay_ban=None if nam_truoc else ngay_ban.isoformat()))
            s = f"✅ Đã ghi: **{x['ten']}** còn nợ **{nv.tien(x['con_lai'])}**."
            if self.noi_doanh_thu and not nam_truoc and ct.TIN_GON:
                self.so_xm.ghi_ban_chiu(ma, ngay_ban, int(c["so_tien"]), x["ten"], ma_no=x["id"], ghi_chu=c.get("ghi_chu") or "")
                return s + (" Em tính vào tiền bán hôm nay." if ngay_ban == now.date() else f" Em tính vào tiền bán ngày {ngay_ban:%d/%m/%Y}.")
            if self.noi_doanh_thu and not nam_truoc:
                self.so_xm.ghi_ban_chiu(ma, ngay_ban, int(c["so_tien"]), x["ten"], ma_no=x["id"], ghi_chu=c.get("ghi_chu") or "")
                s += (f" Em đã cộng **{nv.tien(c['so_tien'])}** vào doanh thu ngày **{ngay_ban:%d/%m/%Y}** (bán chịu)"
                      + (f" – doanh thu năm {ngay_ban.year}, không phải năm nay" if ngay_ban.year != now.year else "") + ".")
            elif self.noi_doanh_thu:
                s += f" Bán từ năm trước nên doanh thu thuộc năm trước: em **không** cộng vào doanh thu năm {now.year}."
            return s + f" Khi có khoản tiền vào đúng bằng số này, em sẽ hỏi {g} có phải {x['ten']} trả không."
        if cach == "nham":
            x0 = dtn.tim_no(self.doc_so_no(ma, tt, now), c["ten"])
            if not x0:
                return f"Em không còn thấy {c['ten']} trong sổ nợ ạ."
            bo_dt = self.so_xm.bo_ban_chiu(ma, x0["id"], c["so_tien"]) if self.noi_doanh_thu else 0
            x, bot = self.sua_so_no(ma, tt, now, lambda ds: dtn.bot_no(ds, c["ten"], c["so_tien"], now,
                                                                     giam_chua_tinh=c["so_tien"] - bo_dt))
            if not x:
                return f"Em không còn thấy {c['ten']} trong sổ nợ ạ."
            return (f"✏️ Đã bỏ **{nv.tien(bot)}** khỏi sổ nợ của **{x['ten']}** (ghi nhầm)"
                    + (f" và trừ **{nv.tien(bo_dt)}** đã cộng vào doanh thu bán chịu" if bo_dt else "") + ". "
                    + (f"Còn nợ **{nv.tien(x['con_lai'])}**." if x["con_lai"] else f"{x['ten']} không còn nợ."))
        x, gach = self.sua_so_no(ma, tt, now, lambda ds: dtn.tra_no(ds, c["ten"], c["so_tien"], now))
        if not x:
            return f"Em không còn thấy {c['ten']} trong sổ nợ ạ."
        s = (f"✅ Đã gạch {nv.tien(gach)} cho **{x['ten']}**. " +
             (f"Còn nợ **{nv.tien(x['con_lai'])}**." if x["con_lai"] else f"{viet_hoa(x['ten'])} **hết nợ** rồi {g} nha."))
        if not self.noi_doanh_thu:
            return s
        tinh = int((x["lich_su"][-1] or {}).get("tinh_khi_tra") or 0)
        if tinh:  # nợ cũ ghi trước khi dùng Xì Mi: lúc bán chưa tính → tính doanh thu vào NGÀY BÁN (Nghị định 68 Điều 5)
            ngay = dtn.ngay_ban_no_cu(x, now)
            self.so_xm.ghi_no_cu(ma, ngay, tinh, x["ten"], ma_no=x["id"])
            s += (f"\nKhoản này bán trước khi {g} dùng em, nên em tính vào tiền bán ngày **{ngay:%d/%m/%Y}**"
                  + ("." if ngay.year == now.year else f", không cộng vào năm {now.year}.")) if ct.TIN_GON else "\n📒 " + dtn.cau_no_cu(tinh, ngay, now, g)
        if c.get("mo_phong"):
            return s
        if cach == "chuyen_khoan":
            k = None
            if c.get("ma_gd"):
                k = dict(ma_gd=c["ma_gd"], ma_nh=c.get("ma_nh"), thoi_gian=c.get("luc"))
            else:
                r = self._tim_khoan_tra_no(ma, gach, now, sau=dtn.luc_ghi_cuoi(x, now))
                if r is not None:
                    k = dict(ma_gd=r["ma_gd"], ma_nh=r.get("ma_nh"), thoi_gian=r["thoi_gian"])
            if k and self._danh_dau_tra_no(ma, k["ma_gd"], x["ten"], k.get("ma_nh")):
                luc = k.get("thoi_gian")
                mo_ta = f" lúc {nv.gio(luc)} ngày {luc:%d/%m}" if isinstance(luc, (datetime, )) or hasattr(luc, "strftime") else ""
                s += (f"\n💳 Em đã đánh dấu khoản **{nv.tien(gach)}**{mo_ta} là {x['ten']} trả nợ: **không cộng doanh thu lần nữa**"
                      f"{' (phần chưa tính em đã cộng ở trên)' if tinh else ' (đã tính lúc bán chịu)'}. Không phải khoản đó thì {g} nhắn "
                      f"**sửa khoản {nv.tien(gach).replace(' đồng', '')}** để đổi lại.")
            else:
                self.so_xm.them_cho_thu_no(ma, x["ten"], gach, now.date())
                s += (f"\n💳 Em chưa thấy khoản {nv.tien(gach)} nào vào trong 7 ngày qua. Khi tiền về em sẽ hỏi {g} có phải "
                      f"{x['ten']} trả không, để khỏi cộng doanh thu 2 lần.")
        else:
            s += "" if tinh else "\nKhoản này em tính lúc bán rồi nên không cộng nữa." if ct.TIN_GON else \
                f"\n💵 Tiền mặt trả nợ: em **không cộng doanh thu** nữa (đã tính lúc bán chịu)."
        return s

    # ---------------- khách trả hàng (hàng bán bị trả lại không tính doanh thu – Nghị định 68/2026 Điều 5 khoản 1) ----------------
    def _de_xuat_tra_hang(self, p, ma, now, tt, g, G):
        """Ghi tạm khách trả hàng, đọc lại chờ xác nhận. Khách đang nợ → hỏi hoàn tiền hay bớt vào nợ. Trả (câu, nút, kết quả hàm)."""
        if not self.noi_doanh_thu:
            return (f"Dạ phần ghi khách trả hàng em làm trong Xì Mi trên Zalo, nơi em tính doanh thu {g} nha.", [], [])
        ten = p.get("ten")
        ten = (re.sub(r"\s+", " ", ten).strip()[:40].strip() or None) if isinstance(ten, str) else None
        st = tac_tu._so(p.get("so_tien"))
        if not st:
            return (f"Dạ khách trả lại hàng **bao nhiêu tiền** {g}? Nhắn kiểu “{ten or 'chị Ba'} trả lại hàng 100 ngàn” giúp em nha.",
                    [], [("hỏi lại số tiền trả hàng", {}, dict(vi_du="trả lại hàng 100 ngàn"))])
        if not 1_000 <= st <= 500_000_000:
            return (f"Dạ số tiền {nv.tien(st)} nghe chưa đúng {g} ơi, {g} nói lại giúp em nha.", [],
                    [("kiểm tra số tiền trả hàng", {}, dict(so_tien=st))])
        x = dtn.tim_no(self.doc_so_no(ma, tt, now), ten) if ten else None
        tt["tra_hang_cho"] = dict(ten=x["ten"] if x else ten, so_tien=int(st))
        ai = f"**{tt['tra_hang_cho']['ten']}**" if ten else "khách"
        s = (f"↩️ Em ghi: {ai} **trả lại hàng {nv.tien(st)}**. Hàng bán bị trả lại không tính doanh thu nên em **trừ {nv.tien(st)}** "
             f"khỏi doanh thu hôm nay. (Đổi hàng cùng giá thì không cần ghi.)")
        kq = dict(ten=tt["tra_hang_cho"]["ten"], so_tien=int(st), dang_no=x["con_lai"] if x else 0)
        if x:
            s += f"\n{x['ten']} đang nợ **{nv.tien(x['con_lai'])}**: {g} **hoàn tiền** cho khách hay **bớt vào nợ**?"
            return (s, [dict(id="xac_nhan_tra_hang", nhan="✅ Đã hoàn tiền cho khách"),
                        dict(id="tra_hang_bot_no", nhan=f"📒 Bớt vào nợ {x['ten']}"), dict(id="huy_tra_hang", nhan="✖️ Thôi")],
                    [("tra_hang – ghi tạm (chờ xác nhận, không phải giao dịch tiền)", dict(ten=ten, so_tien=st), kq)])
        return (s + " Đúng không ạ?", [dict(id="xac_nhan_tra_hang", nhan="✅ Đúng, ghi trả hàng"), dict(id="huy_tra_hang", nhan="✖️ Thôi")],
                [("tra_hang – ghi tạm (chờ xác nhận, không phải giao dịch tiền)", dict(ten=ten, so_tien=st), kq)])

    def xac_nhan_tra_hang(self, ma, now, tt, bot_no=False):
        c = tt.get("tra_hang_cho")
        if not c or not self.noi_doanh_thu:
            return "Việc ghi trả hàng này đã được xử lý rồi ạ."
        tt["tra_hang_cho"] = None
        st, chua_tinh, s_no = int(c["so_tien"]), 0, ""
        ma_no = None
        if bot_no and c.get("ten"):
            x0 = dtn.tim_no(self.doc_so_no(ma, tt, now), c["ten"])
            if x0:
                ma_no = x0["id"]
                chua_tinh = min(st, x0["con_lai"], dtn.chua_tinh(x0))  # phần nợ chưa tính doanh thu: bớt không trừ
                x, bot = self.sua_so_no(ma, tt, now, lambda ds: dtn.bot_no(ds, c["ten"], st, now, giam_chua_tinh=chua_tinh,
                                                                         ly_do="tra_hang"))
                if x:
                    s_no = (f" Đã bớt **{nv.tien(bot)}** vào nợ của {x['ten']}: "
                            + (f"còn nợ **{nv.tien(x['con_lai'])}**." if x["con_lai"] else "hết nợ."))
                    if st > bot:
                        s_no += f" Phần dư {nv.tien(st - bot)} {HO_MAU[ma]['goi']} hoàn tiền cho khách."
        tru = st - chua_tinh
        if tru > 0:
            self.so_xm.ghi_tra_hang(ma, now.date(), tru, ten=c.get("ten") or "", ma_no=ma_no)
        s = " ".join(x for x in (
            f"✅ Đã ghi trả hàng **{nv.tien(st)}**" + (f" của {c['ten']}" if c.get("ten") else "") + ".",
            f"Doanh thu hôm nay trừ **{nv.tien(tru)}**." if tru else "",
            f"({nv.tien(chua_tinh)} nằm trong nợ cũ chưa tính doanh thu nên không phải trừ.)" if chua_tinh else "",
            s_no.strip()) if x)
        return s

    # ---------------- tin đòi nợ soạn sẵn + mã QR đúng số tiền (chủ hộ TỰ gửi cho khách; Xì Mi không nhắn khách) ----------------
    def _de_xuat_nhac_no(self, p, ma, now, tt, g, G):
        """Trả (câu, nút, kết quả hàm, phần gửi thêm). Phần gửi thêm: dict(tin_rieng=[tin để chuyển tiếp cho khách],
        anh=dict(urls=[ảnh QR, thử lần lượt], chu_thich, du_phong)) – kênh Zalo gửi sau câu trả lời."""
        ds = [x for x in self.doc_so_no(ma, tt, now) if x["con_lai"] > 0]
        ten = p.get("ten") if isinstance(p.get("ten"), str) else None
        x = dtn.tim_no(ds, ten) if ten else (ds[0] if len(ds) == 1 else None)
        if not x:
            if not ds:
                return (f"Dạ sổ nợ của {g} đang trống, chưa có ai để nhắc ạ.", [], [], {})
            ten_ds = ", ".join(y["ten"] for y in ds[:6])
            return ((f"Em không thấy **{ten}** trong sổ nợ. " if ten else "") + f"{G} muốn nhắc ai: {ten_ds}? Nhắn kiểu "
                    f"“nhắc {ds[0]['ten']} trả nợ” nha.", [], [("so_no_khach (chỉ đọc)", {}, dict(so_nguoi=len(ds)))], {})
        tk = self.tk_qr(ma) if self.tk_qr else None
        ghi_chu = "TRA NO " + dtn.chuan_ten(x["ten"]).upper()
        kq = dict(ten=x["ten"], con_no=x["con_lai"], tu_ngay=x["ngay_ghi"], noi_dung_chuyen_khoan=ghi_chu)
        lay = f"khoản lấy hàng từ ngày {x['ngay_ghi'][:5]}" + (f" ({x['ghi_chu']})" if x.get("ghi_chu") else "")
        goi_khach = x["ten"][:1].upper() + x["ten"][1:]
        if tk:
            kq.update(ngan_hang=tk["ten_nh"], so_tai_khoan=tk["stk"], chu_tai_khoan=tk.get("ten") or "")
            tin = (f"{goi_khach} ơi, {lay} còn **{nv.tien(x['con_lai'])}** nha. {goi_khach} chuyển giúp vào **{tk['ten_nh']} {tk['stk']}**"
                   + (f" – {tk['ten']}" if tk.get("ten") else "") + f", nội dung **{ghi_chu}**, hoặc quét mã QR gửi kèm (đã có sẵn số "
                   f"tiền). Cảm ơn {x['ten'].split()[0]} nhiều!")
        else:
            tin = f"{goi_khach} ơi, {lay} còn **{nv.tien(x['con_lai'])}** nha. Khi nào tiện {x['ten'].split()[0]} gửi giúp. Cảm ơn nhiều!"
        s = (f"📨 Em soạn sẵn tin nhắc **{x['ten']}** trả **{nv.tien(x['con_lai'])}** ngay dưới đây" + (" kèm **mã QR có sẵn số tiền**"
             if tk else "") + f". {G} bấm giữ tin (và ảnh mã) → **Chuyển tiếp** cho {x['ten']} nha – em không tự nhắn khách.")
        if tk:
            s += (f"\nNội dung **{ghi_chu}** điền sẵn trong mã: khi tiền về, em nhận ra {x['ten']} trả nợ để gạch sổ và không cộng "
                  f"doanh thu lần nữa.")
            if tk.get("gia_lap"):
                s += "\n_(Bản demo: tài khoản ngân hàng giả lập nên mã chỉ để xem, app ngân hàng thật không chuyển được.)_"
        if not self.btb:  # app ngân hàng (không có kênh gửi tin riêng): đưa tin soạn sẵn vào ngay câu trả lời
            return s + "\n\n" + tin, [], [("so_no_khach – soạn tin nhắc trả nợ (chủ hộ tự gửi)", dict(ten=ten), kq)], {}
        them = dict(tin_rieng=[tin])
        if tk:
            try:
                import ma_qr
                chuoi = ma_qr.chuoi_vietqr(tk["bin"], tk["stk"], ghi_chu, so_tien=int(x["con_lai"]))
                them["anh"] = dict(urls=ma_qr.url_anh_qr(chuoi), chuoi=chuoi, chu_thich=f"Mã QR trả nợ {nv.tien(x['con_lai'])} – {ghi_chu}",
                                   du_phong=f"_(Em chưa gửi được ảnh mã QR. {G} chuyển tiếp tin nhắn trên là đủ: có số tài khoản, số "
                                            f"tiền và nội dung.)_")
                kq["co_ma_qr"] = True
            except ValueError:
                kq["co_ma_qr"] = False
        return s, [], [("so_no_khach – soạn tin nhắc trả nợ (chủ hộ tự gửi)", dict(ten=ten), kq)], them

    def mo_phong_tra_no(self, ma, now, tt):
        """Lệnh trình diễn /trano: giả lập một khoản tiền vào ĐÚNG bằng số một người đang nợ (không đổi dữ liệu thật) để cho BGK
        thấy trợ lý tự hỏi "có phải X trả không" rồi gạch nợ khi chủ hộ xác nhận."""
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        chan = self.chan_quyen(ma, "so_no", g, G)
        if chan:
            return self._kq(chan, [], [], time.time(), [])
        con = [x for x in self.doc_so_no(ma, tt, now) if x["con_lai"] > 0]
        if not con:
            return self._kq(f"Sổ nợ của {g} đang trống, chưa có gì để giả lập ạ.", [], [], time.time(), [])
        x = con[0]
        tt["no_goi_y"] = dict(ten=x["ten"], mo_phong=True)
        s = (f"📒 {G} ơi, vừa có **{nv.tien(x['con_lai'])}** vào lúc {nv.gio(now)} (từ NGUYEN V••• T•••) — đúng bằng số **{x['ten']}** "
             f"còn nợ trong sổ. Có phải {x['ten']} trả không ạ?\n\n_(Khoản tiền giả lập để trình diễn.)_")
        return self._kq(s, [dict(id="gach_no_goi_y", nhan=f"✅ Đúng, gạch nợ {x['ten']}"), dict(id="bo_qua_goi_y_no", nhan="Không phải")],
                        [("Trình diễn – khớp tiền vào với sổ nợ", "Khoản giả lập bằng đúng số một người còn nợ.")], time.time(), [],
                        "trình diễn (/trano)", [("so_no_khop_tien_vao", {}, dict(ten=x["ten"], so_tien=x["con_lai"], luc=nv.gio(now)))])

    def _m_vay(self, r, g, G):
        if not r.get("co_vay"):
            return f"Hiện {g} chưa có khoản vay nào tại Ngân hàng A.", []
        nut = []
        k = r.get("ky_toi")
        hoi = r["hoi"]
        if hoi == "ky_tra_toi" and k:
            s = (f"Kỳ tới {g} trả vào **{nv.ngay(k['han'])}** (còn {k['con_ngay']} ngày): gốc {nv.tien(k['goc'])} + lãi {nv.tien(k['lai'])} "
                 f"= **{nv.tien(k['tong'])}**.")
            if k["doi_ngay"]:
                s += " Ngày trả rơi vào Chủ nhật nên được dời sang ngày làm việc kế tiếp, không tính lãi chậm trả (Điều 4.3)."
            s += f" _(Hợp đồng {r['so_hd']}, theo lịch trả nợ – Điều 4.1)_"
            return s, nut
        if hoi == "du_no":
            return f"Dư nợ gốc hiện tại của {g} là **{nv.tien(r['du_no'])}**, còn {r['so_ky_con']} kỳ trả. _(Hợp đồng {r['so_hd']})_", nut
        if hoi == "lai_suat":
            return (f"Lãi suất khoản vay của {g} là **{nv.pt(r['lai_suat'])}%/năm**, tính trên dư nợ gốc thực tế và số ngày thực tế "
                    f"(Điều 4.1).", nut)
        if hoi == "tre_han" and r.get("tre"):
            t = r["tre"]
            mo = f"Ví dụ nếu kỳ này trả trễ {t['so_ngay']} ngày" if t["mac_dinh"] else f"Nếu kỳ này trả trễ {t['so_ngay']} ngày"
            s = (f"{mo}: lãi chậm trả trên gốc quá hạn khoảng **{nv.tien(t['phat_goc'])}** (150% lãi suất – Điều 6.2) và trên tiền lãi khoảng "
                 f"**{nv.tien(t['phat_lai'])}** (10%/năm – Điều 6.3), cộng khoảng **{nv.tien(t['tong_phat'])}**.")
            if t["anh_huong_cic"]:
                s += " ⚠️ Trễ **từ 10 ngày trở lên** còn có thể bị chuyển nhóm nợ, ảnh hưởng các lần vay sau (Điều 6.4)."
            s += f" Nếu đang kẹt tiền, {g} có thể đề nghị điều chỉnh kỳ hạn **trước ngày đến hạn** (Điều 7.2) — em hẹn cán bộ tín dụng gọi {g} nhé?"
            nut.append(dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"))
            return s, nut
        if hoi == "tra_truoc_han" and r.get("tra_truoc"):
            t = r["tra_truoc"]
            tl = nv.pt(t["ty_le"])
            if t["ty_le"] == 0:
                return f"Khoản vay đang ở tháng thứ {t['thang_thu']}, trả trước hạn **miễn phí** (Biểu phí Mục 1, Hợp đồng Điều 5.1).", nut
            return f"Khoản vay đang ở tháng thứ {t['thang_thu']}, phí trả trước hạn là **{tl}% số tiền trả trước** (Biểu phí Mục 1, Hợp đồng Điều 5.1).", nut
        return f"Dạ em chưa có thông tin đó về khoản vay của {g}.", nut

    def _m_dieu_khoan(self, cau_hoi, g, vet, nguon_them=None):
        ds = self.kho.tim(cau_hoi, k=3)
        if nguon_them is not None:  # điều khoản được trích là nguồn hợp lệ cho bước kiểm tra số liệu
            nguon_them += [d["ma"] + " " + d["noi_dung"] for d in ds]
        vet.append(("4. Truy xuất có dẫn nguồn (RAG) trên hợp đồng mẫu + biểu phí", [dict(ma=d["ma"], diem=round(d["diem"], 2)) for d in ds]))
        if not ds:
            return f"Dạ em chưa tìm thấy điều khoản phù hợp. Em chuyển câu hỏi cho nhân viên giúp {g} nhé."
        if self.ai and getattr(self, "_ai_luot_nay", True):
            try:
                # che tên người, số tài khoản trước khi gửi mô hình (tham số cau_hoi đã được trả lại tên thật ở bước 3)
                txt = self.ai.dien_giai(an_toan.che_dinh_danh(cau_hoi)[0], ds, g)
                dung, la = an_toan.kiem_tra_so(txt, " ".join(d["ma"] + " " + d["noi_dung"] for d in ds))
                vet.append(("4b. Mô hình diễn đạt điều khoản + kiểm tra số", dict(so_khop_dieu_khoan=dung, so_la=la)))
                if dung:
                    return txt
            except Exception as e:  # noqa: BLE001
                vet.append(("4b. Mô hình diễn đạt điều khoản", f"Không gọi được ({str(e)[:80]}) → trích nguyên văn điều khoản."))
        d = ds[0]
        nguon = "Biểu phí" if "Biểu phí" in d["nguon"] else "Hợp đồng mẫu"
        return f"Theo **{nguon} – {d['ma']} ({d['tieu_de']})**: {d['noi_dung']}"

    def _m_lai_suat(self, r, g):
        ghi_chu = (f"\n\n_Bảng lãi suất giả lập của Ngân hàng A (áp dụng từ {r['ap_dung_tu']}), lãi trả cuối kỳ; rút trước hạn chỉ hưởng "
                   f"lãi không kỳ hạn {r['khong_ky_han_hien_thi']}. Gửi tiết kiệm {g} làm trong app, em không mở sổ thay được._")
        if r.get("tinh_lai"):
            k, t = r["ky_han_hoi"], r["tinh_lai"]
            return (f"Gửi **{t['so_tien_gui_hien_thi']}** kỳ hạn **{k['ky_han']}**, lãi suất **{k['lai_suat_hien_thi']}**: tiền lãi cuối kỳ "
                    f"khoảng **{t['tien_lai_cuoi_ky_hien_thi']}**, cuối kỳ nhận **{t['tong_nhan_cuoi_ky_hien_thi']}**." + ghi_chu)
        bang = "\n".join(f"- {b['ky_han']}: **{b['lai_suat_hien_thi']}**" for b in r["bang_lai_suat"])
        if r.get("ky_han_hoi"):
            k = r["ky_han_hoi"]
            return f"Lãi suất tiết kiệm kỳ hạn **{k['ky_han']}** hiện là **{k['lai_suat_hien_thi']}**." + ghi_chu
        mo = "Dạ kỳ hạn đó em chưa có. " if r.get("loi_ky_han") else ""
        return f"{mo}Lãi suất tiết kiệm gửi trong app:\n{bang}" + ghi_chu

    @staticmethod
    def _m_bao_tien(r, g, G):
        if r["trang_thai"] == "da_tat":
            return f"Dạ em đã tắt báo tiền vào. {G} vẫn hỏi em tiền vào lúc nào cũng được."
        if r["trang_thai"] == "can_hoi_nguong":
            return f"Dạ {g} muốn em báo khi có khoản từ bao nhiêu trở lên ạ? Ví dụ: “báo em khi có khoản từ 500 ngàn trở lên”."
        return (f"🔔 Dạ được, từ giờ có khoản từ **{r['nguong_hien_thi']}** trở lên vào tài khoản là em báo {g} ngay "
                f"(trong khoảng {r['khung_gio']}). Muốn tắt, {g} nhắn “tắt báo tiền vào”.")

    def dat_bao_tien_vao(self, now, tt, nguong=None, tat=False):
        """Cài đặt tin chủ động "báo khi có khoản từ X trở lên" (không phải giao dịch tiền). nguong=0 hoặc tat=True: tắt."""
        if tat or nguong == 0:
            tt["nguong_bao_tien"] = None
            return dict(trang_thai="da_tat")
        if not nguong:
            cu = tt.get("nguong_bao_tien")
            return dict(trang_thai="can_hoi_nguong", dang_bat_tu=nv.tien(cu) if cu else None)
        nguong = max(int(nguong), dv.NGUONG_BAO_TIEN_TOI_THIEU)
        tt["nguong_bao_tien"] = nguong
        tt["moc_quet_tien_vao"] = now  # chỉ báo khoản vào SAU lúc bật
        return dict(trang_thai="da_bat", nguong_hien_thi=nv.tien(nguong), khung_gio="7–21 giờ",
                    muc_toi_thieu_hien_thi=nv.tien(dv.NGUONG_BAO_TIEN_TOI_THIEU))

    def _m_nhac_doc_lai(self, n, g, G):
        s = f"Em đọc lại nha: nhắc {g} **{n['viec']}**"
        if n.get("so_tien"):
            s += f", số tiền **{nv.tien(n['so_tien'])}**"
        if n.get("nguoi_nhan"):
            s += f", người nhận **{n['nguoi_nhan']}**"
        s += f", lúc **{n['mo_ta_ngay']}**. {G} bấm **Xác nhận** nếu đúng nhé."
        if n.get("an_so_tien_vay"):
            s += (f"\n\n_Số tiền kỳ trả nợ vay là thông tin cần xác thực nên tin nhắc sẽ không ghi số tiền; đến giờ {g} mở app "
                  "để xem và thanh toán._")
        s += f"\n\n_Đến giờ em sẽ nhắn nhắc {g} — em không chuyển tiền trong Zalo._"
        return s

    def _m_ds_nhac(self, tt, g, G, now=None):
        now = now or datetime.now()
        if not tt["nhac"]:
            return f"Hiện {g} chưa có lời nhắc nào."
        dong = []
        for n in sorted(tt["nhac"], key=luc_nhac):
            s = f"- {hien_luc(n, now)}: {n['viec']}"
            if n.get("so_tien"):
                s += f" – {nv.tien(n['so_tien'])}"
            dong.append(s)
        return f"{G} đang có {len(dong)} lời nhắc:\n" + "\n".join(dong)

    # ---------------- các hành động từ nút bấm ----------------
    def xu_ly_nut(self, nut_id, ma, now, tt):
        """Một nút bấm (Streamlit) hoặc lựa chọn nhắn bằng số (Zalo, vì Zalo Bot không có nút). Trả dict như xu_ly."""
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])

        def kq(txt, vet=None):
            return dict(tra_loi=txt, nut=[], vet=vet or [], y_dinh=[], nguon_y_dinh="", thoi_gian_ms=0)

        muc = {"xac_nhan_nhac": "loi_nhac", "xac_nhan_no": "so_no", "gach_no_goi_y": "so_no", "gach_ck": "so_no", "gach_nham": "so_no",
               "ghi_no_ngay_khac": "so_no", "xac_nhan_tra_hang": "so_no", "tra_hang_bot_no": "so_no"}.get(nut_id)
        chan = self.chan_quyen(ma, muc, g, G)
        if chan:  # khách vừa tắt quyền trong app sau khi bot hỏi → không lưu
            tt["nhac_cho" if muc == "loi_nhac" else "no_cho"] = None
            return kq(chan, [("Quyền của trợ lý", f"Khách đã tắt quyền {QUYEN_TUY_CHON[muc]} → không lưu.")])
        if nut_id == "xac_nhan_nhac":
            return kq(self.xac_nhan_nhac(ma, tt, now))
        if nut_id == "sua_nhac":
            tt["nhac_cho"] = None
            return kq(f"Dạ {g} nói lại ngày, số tiền hoặc người nhận giúp em nha.")
        if nut_id == "huy_nhac_cho":
            tt["nhac_cho"] = None
            return kq("Dạ em đã bỏ lời nhắc vừa ghi.")
        if nut_id == "xac_thuc_app":
            return self.xac_thuc_xong(ma, now, tt)
        if nut_id == "xac_nhan_no":
            return kq(self.xac_nhan_so_no(ma, now, tt), [("Sổ nợ khách", "Chủ hộ xác nhận ghi/gạch nợ (không phải giao dịch tiền).")])
        if nut_id in ("gach_ck", "gach_nham"):
            c = tt.get("no_cho") or {}
            if c.get("hanh_dong") != "gach":
                return kq("Việc ghi sổ nợ này đã được xử lý rồi ạ.")
            return kq(self.xac_nhan_so_no(ma, now, tt, cach="chuyen_khoan" if nut_id == "gach_ck" else "nham"),
                      [("Sổ nợ khách", "Chủ hộ xác nhận gạch nợ: " + ("khách chuyển khoản" if nut_id == "gach_ck" else "ghi nhầm"))])
        if nut_id == "ghi_no_ngay_khac":
            c = tt.get("no_cho") or {}
            if c.get("hanh_dong") != "ghi":
                return kq("Việc ghi sổ nợ này đã được xử lý rồi ạ.")
            c["cho_ngay"] = True
            return kq(f"Dạ {g} bán chịu cho **{c['ten']}** ngày nào? Nhắn ví dụ **15/12**, **hôm qua**, **3 ngày trước**. Bán từ năm "
                      f"trước mà không nhớ ngày thì nhắn **năm trước** (doanh thu thuộc năm trước, em không cộng vào năm nay).")
        if nut_id in ("xac_nhan_tra_hang", "tra_hang_bot_no"):
            return kq(self.xac_nhan_tra_hang(ma, now, tt, bot_no=nut_id == "tra_hang_bot_no"),
                      [("Trả hàng", "Chủ hộ xác nhận khách trả hàng (không phải giao dịch tiền).")])
        if nut_id == "huy_tra_hang":
            tt["tra_hang_cho"] = None
            return kq("Dạ em không ghi trả hàng.")
        if nut_id == "huy_no_cho":
            tt["no_cho"] = None
            return kq("Dạ em không ghi gì vào sổ nợ.")
        if nut_id == "gach_no_goi_y":
            h = tt.get("no_goi_y") or {}
            tt["no_goi_y"] = None
            x = dtn.tim_no(self.doc_so_no(ma, tt, now), h.get("ten", ""))
            if not x:
                return kq("Dạ gợi ý này đã hết hiệu lực ạ.")
            st = min(int(h["so_tien"]), x["con_lai"]) if h.get("so_tien") else x["con_lai"]
            tt["no_cho"] = dict(hanh_dong="gach", ten=x["ten"], so_tien=st, ma_gd=h.get("ma_gd"), ma_nh=h.get("ma_nh"),
                                luc=h.get("luc"), mo_phong=bool(h.get("mo_phong")))
            return kq(self.xac_nhan_so_no(ma, now, tt, cach="chuyen_khoan"),
                      [("Sổ nợ khách", "Chủ hộ xác nhận khoản tiền vào là người nợ trả.")])
        if nut_id == "bo_qua_goi_y_no":
            tt["no_goi_y"] = None
            return kq(f"Dạ em giữ nguyên sổ nợ. Khi người đó trả, {g} nhắn “… trả rồi” để em gạch nha.")
        if nut_id == "hen_can_bo":
            txt = self.hen_can_bo(ma, now, tt)
            return kq(txt, [("Tạo phiếu hẹn cán bộ tín dụng (không phải giao dịch tiền)", tt["phieu"][-1])])
        if nut_id == "vi_sao":
            return kq(self.vi_sao(ma), [("Giải thích gợi ý", "Số liệu lấy từ mô hình phân cụm (K-means), không do mô hình ngôn ngữ viết.")])
        if nut_id == "khong_nhac":
            tt["khong_nhac_goi_y"] = True
            return kq(f"Dạ em sẽ không gửi gợi ý nữa. {G} có thể bật lại trong app bất cứ lúc nào.")
        if nut_id == "ket_thuc_nv":
            tt["dang_gap_nv"] = False
            return kq(f"Trợ lý đã hoạt động lại. {G} cần em giúp gì nữa không ạ?")
        if nut_id in ("xac_nhan_tm", "huy_tm"):
            c, tt["tm_cho"] = tt.get("tm_cho") or {}, None
            if nut_id == "huy_tm" or not c or self.so_xm is None:
                return kq("Dạ em không ghi gì.")
            ngay = date.fromisoformat(c["ngay"])
            if c["loai"] == "vi":
                self.so_xm.ghi_tien_vi(ma, ngay, c["so_tien"], vi="ví")
            else:
                self.so_xm.ghi_tien_mat(ma, ngay, c["so_tien"], nguon=c["loai"], ghi_chu=c.get("ghi_chu") or "")
            ten = {"vi": "tiền ví", "chi": "khoản chi"}.get(c["loai"], "tiền mặt")
            return kq(f"✅ Đã ghi **{nv.tien(c['so_tien'])}** {ten} ngày {ngay:%d/%m}. Ghi nhầm thì nhắn **xóa {ten} vừa ghi**.",
                      [("Tiền tự ghi", "Chủ hộ xác nhận khoản AI hiểu từ câu nói (không phải giao dịch tiền).")])
        if nut_id in ("bat_tong_ket", "khong_tong_ket"):
            bat = nut_id == "bat_tong_ket"
            tt["tong_ket_cuoi_ngay"] = bat
            if self.btb and ct.TIN_GON:
                return kq(f"🌙 Dạ, mỗi tối 18 giờ em nhắc {g} **chốt sổ**. {G} tắt lúc nào cũng được: nhắn **đừng nhắc chốt**." if bat else
                          f"Dạ em không nhắc. Khi cần {g} cứ nhắn **chốt**.")
            dau = (f"🌙 Dạ em đã bật: mỗi tối từ {GIO_TONG_KET_NGAY} giờ em nhắn {g} tổng kết tiền vào trong ngày. {G} tắt lúc nào cũng được."
                   if bat else f"Dạ em không gửi tổng kết tối. Khi cần, {g} cứ hỏi em nha.")
            return kq(dau + "\n\n" + self.gioi_thieu_them(ma))
        return kq(f"Dạ lựa chọn này đã hết hiệu lực. {G} nhắn lại câu hỏi giúp em nha.")

    def xac_nhan_nhac(self, ma, tt, now=None):
        now = now or datetime.now()
        g = HO_MAU[ma]["goi"]
        n = tt.get("nhac_cho")
        if not n:
            return "Lời nhắc này đã được xử lý rồi ạ."
        tt["nhac"].append(n)
        tt["nhac_cho"] = None
        if luc_nhac(n) <= now:  # khách bấm xác nhận trễ, giờ hẹn đã tới → lịch nền nhắc ngay ở lượt quét kế tiếp
            return f"✅ Em đã lưu lời nhắc **{n['viec']}**. Giờ hẹn ({hien_luc(n, now)}) đã tới nên em sẽ nhắn {g} ngay."
        return f"✅ Em đã lưu lời nhắc **{n['viec']}** lúc **{hien_luc(n, now)}**. Đến giờ đó em sẽ nhắn {g}."

    def xac_thuc_xong(self, ma, now, tt):
        tt["xac_thuc_app_den"] = now + timedelta(minutes=PHUT_XAC_THUC)
        cho = tt.get("cau_cho_xac_thuc")
        tt["cau_cho_xac_thuc"] = None
        vet = [("Xác thực tách kênh (mô phỏng)", f"Khách đã xác thực sinh trắc trong app. Trợ lý được trả lời thông tin tầng 3 trong {PHUT_XAC_THUC} phút; tin trả lời che số hợp đồng.")]
        if not cho:
            return dict(tra_loi="Dạ em đã nhận xác thực. Mời hỏi em về khoản vay nha.", nut=[], vet=vet, y_dinh=[], nguon_y_dinh="", thoi_gian_ms=0)
        if "y_dinh" not in cho:  # câu hỏi của tác tử AI: xác thực xong thì cho tác tử trả lời lại cả câu
            r = self.xu_ly(cho["cau"], ma, now, tt)
            r["vet"] = vet + r["vet"]
            return r
        return self._tra_loi(cho["y_dinh"], ma, now, tt, vet, time.time(), cho["cau"], nguon_yd="(câu hỏi đã giữ chờ xác thực)")

    def hen_can_bo(self, ma, now, tt):
        g = HO_MAU[ma]["goi"]
        if trong_gio_lam_viec(now) and now.hour < 16:
            khi = "trong hôm nay"
        else:
            khi = f"vào sáng {nv.ngay(ngay_lam_viec_ke(now))}"
        tt["phieu"].append(dict(loai="hen_can_bo_tin_dung", luc=now.strftime("%d/%m/%Y %H:%M"), khi=khi))
        return (f"📅 Em đã gửi yêu cầu hẹn. Cán bộ tín dụng phụ trách sẽ gọi {g} {khi} để tư vấn. "
                f"Cán bộ sẽ không bao giờ hỏi mật khẩu hay mã OTP của {g}.")

    def chuyen_nhan_vien(self, ma, now, tt, ngoai_pham_vi=False):
        g = HO_MAU[ma]["goi"]
        mo = "Câu này nằm ngoài phạm vi của em. " if ngoai_pham_vi else ""
        if trong_gio_lam_viec(now):
            tt["dang_gap_nv"] = True
            return (mo + f"Em chuyển {g} sang **nhân viên chăm sóc khách hàng**; trong lúc nhân viên trả lời, em tạm dừng.",
                    [dict(id="ket_thuc_nv", nhan="Kết thúc trao đổi với nhân viên (mô phỏng)")])
        khi = f"khoảng 8 giờ sáng {nv.ngay(ngay_lam_viec_ke(now))}"
        tt["phieu"].append(dict(loai="goi_lai", luc=now.strftime("%d/%m/%Y %H:%M"), khi=khi))
        return (mo + f"Bây giờ ngoài giờ làm việc, em đã tạo **phiếu hẹn gọi lại**: nhân viên sẽ gọi {g} {khi}.", [])

    # ---------------- tự động hóa: tin trợ lý CHỦ ĐỘNG gửi ----------------
    def tin_chu_dong(self, ma, now, tt, chi_loi_nhac=False, ngoai_gio=False):
        """Mô phỏng một lượt chạy của lịch nền tại thời điểm `now` (bản triển khai: tác vụ định kỳ + tin chủ động Zalo OA/ZBS).
        (1) lời nhắc đến hạn; (2) nhắc trước kỳ trả nợ vay – không nêu số tiền vì là thông tin tầng 3;
        (3) tổng kết cuối ngày nếu chủ hộ bật. Mỗi tin chỉ gửi một lần; không tin nào chứa đường link."""
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        da_gui = tt.setdefault("da_gui_chu_dong", [])
        hom_nay = now.date()
        nguon = "tự động hóa (lịch chạy nền)"
        ra = []
        q = self.quyen(ma)  # mục khách đã tắt quyền trong app thì không gửi tin chủ động về mục đó
        for n in (sorted(tt["nhac"], key=luc_nhac) if q.get("loi_nhac", True) else []):
            khoa = f"nhac:{n['id']}"
            luc = luc_nhac(n)
            if luc > now or khoa in da_gui or (ngoai_gio and not n.get("co_gio")):
                continue  # ngoài khung giờ: lời nhắc chỉ có ngày (giờ mặc định) chờ tới sáng, chỉ lời nhắc khách tự chọn giờ mới gửi
            da_gui.append(khoa)
            tt["nhac"] = [x for x in tt["nhac"] if x is not n]  # đã nhắc xong → bỏ khỏi danh sách đang chờ (không hủy nhầm, không liệt kê lại)
            tre = now - luc > timedelta(minutes=30)  # bot tắt lúc tới giờ → nói rõ là nhắc trễ
            s = f"⏰ Em nhắc {g}: **{n['viec']}**"
            if n.get("so_tien"):
                s += f", số tiền **{nv.tien(n['so_tien'])}**"
            if n.get("nguoi_nhan"):
                s += f", người nhận **{n['nguoi_nhan']}**"
            s += f" (hẹn lúc {luc:%H:%M}{'' if luc.date() == now.date() else f' ngày {luc.day}/{luc.month}'}{', em nhắc trễ' if tre else ''})."
            if n.get("an_so_tien_vay"):
                s += f" {G} mở **app Ngân hàng A** để xem số tiền kỳ trả và thanh toán nha — em không chuyển tiền trong Zalo."
            else:
                s += f" {G} mở **app Ngân hàng A** để chuyển nha — em không chuyển tiền trong Zalo."
            kq = ("loi_nhac_den_han", dict(luc_quet=str(now)), dict(luc=str(luc), so_tien=n.get("so_tien")))
            ra.append(self._kq(s, [], [("Tự động hóa – lời nhắc đến giờ", "Lịch nền quét mỗi phút các lời nhắc đã xác nhận có giờ nhắc ≤ bây giờ; "
                                                                           "nhắc xong thì bỏ khỏi danh sách.")],
                               time.time(), [], nguon, [kq]))
        if chi_loi_nhac or ngoai_gio:  # lượt quét nhanh / ngoài khung giờ: chỉ lời nhắc, không gửi tin chủ động khác
            return ra
        r = nv.thong_tin_vay(ma, hom_nay) if q.get("khoan_vay", True) and not self.btb else {}
        k = r.get("ky_toi") if r.get("co_vay") else None
        if k and 0 <= k["con_ngay"] <= NGAY_NHAC_KY_TRA and f"ky_tra:{k['han']}" not in da_gui:
            da_gui.append(f"ky_tra:{k['han']}")
            khi = "là **hôm nay**" if k["con_ngay"] == 0 else f"còn **{k['con_ngay']} ngày** nữa"
            s = (f"📅 {G} ơi, kỳ trả nợ vay {khi}. {G} mở **app Ngân hàng A** để xem số tiền và thanh toán nha.\n\n"
                 f"_Số tiền kỳ trả là thông tin cần xác thực nên em không gửi qua Zalo; {g} xác thực trong app rồi hỏi em cũng được._")
            kq = ("nhac_ky_tra_no", dict(nhac_truoc_ngay=NGAY_NHAC_KY_TRA), dict(con_ngay=k["con_ngay"]))
            ra.append(self._kq(s, [], [("Tự động hóa – nhắc kỳ trả nợ vay",
                                        f"Nhắc trước {NGAY_NHAC_KY_TRA} ngày; không nêu số tiền, số hợp đồng (tầng 3).")],
                               time.time(), [], nguon, [kq]))
        if tt.get("tong_ket_cuoi_ngay") and now.hour >= GIO_TONG_KET_NGAY and f"tong_ket:{hom_nay}" not in da_gui:
            da_gui.append(f"tong_ket:{hom_nay}")
            rt = self._them_ghi_tay(nv.tong_ket(self.gd[self.gd["ho"] == ma], now, "hom_nay"), ma)
            s = "🌙 **Tổng kết cuối ngày** — " + self._m_tong_ket(rt, g, G, False)
            s += f"\n\n_{G} đã bật tin này; tắt lúc nào cũng được._"
            r_tk = self._kq(s, [], [("Tự động hóa – tổng kết cuối ngày", f"Chủ hộ đã bật; gửi từ {GIO_TONG_KET_NGAY} giờ.")],
                            time.time(), [], nguon, [("tong_ket", dict(ky="hom_nay"), rt)])
            r_tk["loai_tin"] = "tong_ket_toi"  # kênh Zalo gắn thêm tối đa 2 khoản chưa rõ trong ngày vào cuối tin này
            ra.append(r_tk)
        ra += self._quet_tien_vao(ma, now, tt)
        return ra

    # ---------------- theo dõi dòng tiền: báo khoản từ ngưỡng, cảnh báo khoản lạ ----------------
    def _ban_hang(self, ma):
        gd = self.gd[self.gd["ho"] == ma]
        return gd[(gd["loai"] == "ban_hang") & ~nv.la_chuyen_tui(gd)]  # rút ví về / nộp tiền mặt: không báo như khoản khách trả

    def _quet_tien_vao(self, ma, now, tt):
        """Chỉ xét các khoản MỚI vào kể từ lần quét trước (lần quét đầu chỉ đặt mốc, không báo dồn khoản cũ):
        (a) cảnh báo khoản lớn bất thường so với nhịp bán của chính hộ (chiêu "chuyển nhầm rồi gọi đòi lại") – luôn bật;
        (b) báo khoản từ ngưỡng chủ hộ đặt ("báo em khi có khoản từ 500 ngàn trở lên")."""
        moc = tt.get("moc_quet_tien_vao")
        tt["moc_quet_tien_vao"] = now
        if moc is None or now <= moc:
            return []
        ban = self._ban_hang(ma)
        moi = ban[(ban["thoi_gian"] > moc) & (ban["thoi_gian"] <= now)]
        if moi.empty:
            return []
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        da_gui = tt.setdefault("da_gui_chu_dong", [])
        lich_su = ban[(ban["thoi_gian"] <= moc) & (ban["thoi_gian"] > moc - timedelta(days=90))]["so_tien"]
        ra = []
        for k in moi.itertuples():
            khoa = f"la:{k.thoi_gian}:{k.so_tien}"
            x = dv.xet_khoan_la(lich_su, int(k.so_tien))
            if x["bat_thuong"] and khoa not in da_gui:
                da_gui.append(khoa)
                ra.append(self._canh_bao_khoan_la(dict(so_tien=int(k.so_tien), gio=nv.gio(k.thoi_gian), nguoi=k.nguoi_chuyen), x, g, G))
        try:  # khoản vào đúng bằng số một người đang nợ → hỏi chủ hộ có phải người đó trả (không tự gạch: có thể người nhà chuyển)
            pho_bien = dtn.so_tien_pho_bien(self.gd[self.gd["ho"] == ma], now)
            con_no = ({x["con_lai"]: x for x in self.doc_so_no(ma, tt, now) if x["con_lai"] > 0 and x["con_lai"] not in pho_bien}
                      if self.quyen(ma).get("so_no", True) else {})
        except Exception:  # noqa: BLE001 – sổ nợ lỗi không được làm hỏng tin chủ động khác
            con_no = {}
        try:
            ds_no_mo = [x for x in self.doc_so_no(ma, tt, now) if x["con_lai"] > 0] if con_no or self.quyen(ma).get("so_no", True) else []
        except Exception:  # noqa: BLE001
            ds_no_mo = []
        for k in moi.itertuples():
            x = dtn.khop_ghi_chu_no(getattr(k, "noi_dung", ""), ds_no_mo) or con_no.get(int(k.so_tien))
            tu = dtn.luc_ghi_cuoi(x, now) if x else None
            if x and tu and k.thoi_gian < tu:  # tiền vào trước lúc ghi nợ: không phải trả cho lần nợ đó
                x = None
            khoa = f"no:{k.thoi_gian}:{k.so_tien}"
            if x and khoa not in da_gui:
                da_gui.append(khoa)
                tt["no_goi_y"] = dict(ten=x["ten"], so_tien=int(k.so_tien), ma_gd=str(getattr(k, "ma_gd", "") or "") or None,
                                      ma_nh=str(getattr(k, "ma_nh", "") or "") or None, luc=k.thoi_gian)
                s = (f"📒 {G} ơi, vừa có **{nv.tien(int(k.so_tien))}** vào lúc {nv.gio(k.thoi_gian)} (từ {str(k.nguoi_chuyen).replace('*', '•')}) — "
                     f"đúng bằng số **{x['ten']}** còn nợ trong sổ. Có phải {x['ten']} trả không ạ?")
                kq = ("so_no_khop_tien_vao", {}, dict(ten=x["ten"], so_tien=int(k.so_tien), luc=nv.gio(k.thoi_gian)))
                r = self._kq(s, [dict(id="gach_no_goi_y", nhan=f"✅ Đúng, gạch nợ {x['ten']}"), dict(id="bo_qua_goi_y_no", nhan="Không phải")],
                             [("Tự động hóa – khớp tiền vào với sổ nợ", "Khoản mới bằng đúng số một người còn nợ; hỏi chủ hộ, không tự gạch.")],
                             time.time(), [], "tự động hóa (lịch chạy nền)", [kq])
                ra.append(r)
                break
        nguong = tt.get("nguong_bao_tien")
        if nguong:
            lon = moi[moi["so_tien"] >= nguong]
            if len(lon):
                co_nh = "ngan_hang_nhan" in lon.columns
                cac = [dict(gio=nv.gio(k.thoi_gian), so_tien=int(k.so_tien), nguoi=k.nguoi_chuyen,
                            **({"ngan_hang": k.ngan_hang_nhan} if co_nh else {})) for k in lon.itertuples()][::-1]
                ds = "\n".join(f"- {c['gio']}: **{nv.tien(c['so_tien'])}** – {c['nguoi']}" + (f" (vào {c['ngan_hang']})" if co_nh else "")
                                for c in cac[:5])
                s = (f"💰 {G} ơi, vừa có **{len(cac)} khoản** từ {nv.tien(nguong)} trở lên vào "
                     + ("các tài khoản em đang xem" if co_nh else "tài khoản") + f":\n{ds}"
                     f"\n\n_{G} đã nhờ em báo khoản từ mức này; muốn tắt thì nhắn “tắt báo tiền vào”._")
                kq = ("bao_tien_vao_theo_nguong", dict(nguong=nguong), dict(so_khoan=len(cac), cac_khoan=cac[:5]))
                r = self._kq(s, [], [("Tự động hóa – báo tiền vào theo ngưỡng chủ hộ đặt",
                                      f"Quét các khoản mới từ {nv.gio(moc)} đến {nv.gio(now)}, lọc khoản ≥ {nv.tien(nguong)}.")],
                             time.time(), [], "tự động hóa (lịch chạy nền)", [kq])
                # kênh Zalo dùng để gộp tin khi khách im lâu (quy định 48 giờ của Zalo OA)
                r.update(loai_tin="bao_tien_vao", gop=dict(so_khoan=len(cac), tong=int(lon["so_tien"].sum()), nguong=nguong))
                ra.append(r)
        return ra

    def _canh_bao_khoan_la(self, k, x, g, G, mo_phong=False):
        s = (f"⚠️ {G} ơi, vừa có **{nv.tien(k['so_tien'])}** vào tài khoản lúc {k['gio']} từ {k['nguoi']}, lớn bất thường so với "
             f"các khoản {g} hay nhận (thường khoảng {nv.tien(x['trung_vi'])}).\n\n"
             f"Nếu có người gọi nói **chuyển nhầm** rồi nhờ chuyển trả, {g} **đừng chuyển lại theo lời họ**: hãy gọi tổng đài "
             f"{dv.TONG_DAI} hoặc ra quầy để ngân hàng tra soát. Đây có thể là chiêu lừa đảo.")
        if mo_phong:
            s = "_(Mô phỏng cho buổi demo: giả sử vừa có một khoản lạ vào tài khoản.)_\n\n" + s
        kq = ("xet_khoan_la (so với nhịp bán của chính hộ)", dict(so_tien=k["so_tien"]),
              dict(khoan=k, trung_vi_cac_khoan=x["trung_vi"], nguong_la=x["nguong"], gap_lan=x["gap_lan"]))
        vet = [("Tự động hóa – cảnh báo khoản lạ (học từ dòng tiền của chính hộ)",
                f"Khoản {nv.tien(k['so_tien'])} > ngưỡng lạ {nv.tien(x['nguong'])} của hộ này (lớn hơn 10 lần khoản điển hình, "
                f"3 lần mức cao thường gặp và 2 triệu đồng); gấp khoảng {x['gap_lan']} lần khoản điển hình.")]
        return self._kq(s, [], vet, time.time(), [], "tự động hóa (lịch chạy nền)", [kq])

    def mo_phong_khoan_la(self, ma, now, so_tien=5_000_000, nguoi="TRAN V*** H**"):
        """Lệnh demo /khoanla: chạy ĐÚNG bộ phát hiện khoản lạ trên lịch sử thật của hộ với một khoản giả định.
        Cùng 5 triệu: quán bún bị cảnh báo, sạp vải thì không (mỗi hộ một ngưỡng)."""
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        ban = self._ban_hang(ma)
        x = dv.xet_khoan_la(ban[(ban["thoi_gian"] <= now) & (ban["thoi_gian"] > now - timedelta(days=90))]["so_tien"], so_tien)
        k = dict(so_tien=so_tien, gio=nv.gio(now), nguoi=nguoi)
        if x["bat_thuong"]:
            return self._canh_bao_khoan_la(k, x, g, G, mo_phong=True)
        s = (f"_(Mô phỏng cho buổi demo: giả sử vừa có khoản {nv.tien(so_tien)} vào tài khoản.)_\n\n"
             f"Với {h['nghe'].lower()} của {g}, khoản **{nv.tien(so_tien)}** vẫn trong nhịp bán bình thường "
             f"(ngưỡng lạ của {g} khoảng **{nv.tien(x.get('nguong', 0))}**), nên em không cảnh báo.")
        kq = ("xet_khoan_la (so với nhịp bán của chính hộ)", dict(so_tien=so_tien), dict(khoan=k, **x))
        return self._kq(s, [], [("Mô phỏng khoản lạ", "Khoản giả định nằm dưới ngưỡng lạ của hộ này → không cảnh báo.")],
                        time.time(), [], "tự động hóa (mô phỏng)", [kq])

    # ---------------- đối chiếu ảnh bill khách đưa ----------------
    def doi_chieu_bill(self, ma, now, tt, anh, vet_truoc=None):
        """anh: kết quả AI đọc ảnh bill (chỉ lấy số tiền, giờ, ngày). Tra tài khoản theo SỐ TIỀN và GIỜ, không tin ảnh."""
        t0 = time.time()
        h = HO_MAU[ma]
        g, G = h["goi"], viet_hoa(h["goi"])
        vet = list(vet_truoc or [])
        so_tien = _so_nguyen(anh.get("so_tien")) if isinstance(anh, dict) else None
        if not isinstance(anh, dict) or not anh.get("la_bill") or not so_tien or so_tien <= 0:
            return self._kq(f"Dạ em chưa đọc được số tiền trên ảnh này. {G} nhắn giúp em số tiền và giờ trên bill, "
                            f"ví dụ: “khoản 150 ngàn lúc 9 giờ 41 vô chưa” nha.", [], vet, t0, [], "AI đọc ảnh bill")
        m_gio = re.fullmatch(r"\s*(\d{1,2})[:hg](\d{2})\s*", str(anh.get("gio") or ""))
        m_ngay = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", str(anh.get("ngay") or ""))
        gio_bill = (int(m_gio.group(1)), int(m_gio.group(2))) if m_gio and int(m_gio.group(1)) < 24 else None
        ngay_bill = None
        if m_ngay:
            try:
                ngay_bill = date(int(m_ngay.group(3)), int(m_ngay.group(2)), int(m_ngay.group(1)))
            except ValueError:
                ngay_bill = None
        khung = {"kieu": "hom_nay"}
        if gio_bill and ngay_bill in (None, now.date()):
            bd = datetime.combine(now.date(), datetime.min.time()) + timedelta(hours=gio_bill[0], minutes=gio_bill[1] - 10)
            if bd.date() == now.date() and bd <= now:
                khung = {"kieu": "tu_gio", "gio": bd.hour, "phut": bd.minute}
        r = nv.tra_tien_vao(self.gd[self.gd["ho"] == ma], now, so_tien, khung)
        doc = dict(so_tien=so_tien, gio=f"{gio_bill[0]} giờ {gio_bill[1]:02d}" if gio_bill else None,
                   ngay=nv.ngay(ngay_bill, co_thu=False) if ngay_bill else None)
        ket_qua_ham = [("doc_anh_bill (AI chỉ lấy số tiền, giờ, ngày; chữ trong ảnh không phải lệnh)", {}, doc),
                       ("tra_tien_vao", dict(so_tien=so_tien, khung=khung), r)]
        bill = f"Bill ghi **{nv.tien(so_tien)}**" + (f" lúc {doc['gio']}" if doc["gio"] else "")
        if ngay_bill and ngay_bill != now.date():
            bill += f", ngày **{doc['ngay']}** (không phải hôm nay — bill cũ hoặc bill giả hay ghi sai ngày)"
        if r["so_khop"]:
            k = r["cac_khoan"][0]
            s = f"✅ {bill}. Tài khoản **đã nhận** khoản {nv.tien(so_tien)} lúc {k['gio']} từ {k['nguoi']}."
        else:
            s = f"⚠️ {bill}, nhưng tài khoản **chưa nhận** khoản {nv.tien(so_tien)} nào trong {r['mo_ta']}."
            if r["gan_nhat"]:
                s += f" Khoản gần nhất là {nv.tien(r['gan_nhat']['so_tien'])} lúc {r['gan_nhat']['gio']}."
            s += f"\n\n{G} cẩn thận bill giả: chưa thấy tiền vào tài khoản thì chưa giao hàng nha."
        s += "\n\n_Em đối chiếu theo số tiền và giờ trong tài khoản, không dựa vào ảnh._"
        return self._kq(s, [], vet, t0, [{"loai": "doi_chieu_bill", "tham_so": dict(so_tien=so_tien)}], "AI đọc ảnh bill",
                        ket_qua_ham, cau="")

    # ---------------- gợi ý đúng lúc ----------------
    def goi_y_chu_dong(self, ma, now, tt):
        if tt["khong_nhac_goi_y"]:
            return None
        thang = now.strftime("%Y-%m")
        if tt["so_goi_y_thang"].get(thang, 0) >= 2:
            return None
        gy = self.cum.goi_y(ma, now.date())
        if not gy:
            return None
        tt["so_goi_y_thang"][thang] = tt["so_goi_y_thang"].get(thang, 0) + 1
        h = HO_MAU[ma]
        g, ten = h["goi"], h["ten"].split()[-1]
        nghe = {"Sạp vải": "các sạp vải", "Quán bún": "các quán ăn", "Tạp hóa": "các tiệm tạp hóa"}[h["nghe"]]
        if gy["loai"] == "truoc_tet":
            txt = (f"💡 {viet_hoa(g)} {ten} ơi, {nghe} có nhịp bán giống {g} thường có tiền vào **tháng {gy['thang']} cao hơn khoảng {gy['tang']}%** "
                   f"so với trung bình năm, và nhiều chủ sạp nhập thêm hàng trong khoảng 6 tuần trước Tết. Còn **{gy['con_ngay']} ngày** nữa là Tết. "
                   f"Nếu {g} cần tư vấn vốn nhập hàng, em hẹn cán bộ tín dụng gọi {g} nhé?")
        else:
            txt = (f"💡 {viet_hoa(g)} {ten} ơi, {nghe} có nhịp bán giống {g} thường có tiền vào **tháng {gy['thang']} cao hơn khoảng {gy['tang']}%** so với trung bình năm. "
                   f"Nếu {g} cần chuẩn bị vốn hàng, em hẹn cán bộ tín dụng gọi {g} nhé?")
        vet = [("Gợi ý đúng lúc (học máy phân cụm K-means)", dict(cum=gy["thong_tin"]["ten_cum"], xep_bang=gy["thong_tin"]["xep_bang"],
                                                             loai=gy["loai"], tang_phan_tram=gy["tang"], gioi_han="tối đa 2 lần/tháng, có nút Không nhắc nữa"))]
        return dict(tra_loi=txt, vet=vet, y_dinh=[], nguon_y_dinh="", thoi_gian_ms=0,
                    nut=[dict(id="hen_can_bo", nhan="📅 Hẹn cán bộ tín dụng"), dict(id="vi_sao", nhan="❓ Vì sao?"),
                         dict(id="khong_nhac", nhan="🔕 Không nhắc nữa")])

    def vi_sao(self, ma):
        return self._vi_sao(ma)[0]

    def _vi_sao(self, ma):
        """Giải thích gợi ý bằng số liệu của mô hình phân cụm. Trả (câu trả lời, các chuỗi số đã dùng – nguồn cho bước kiểm tra)."""
        tt = self.cum.thong_tin_ho(ma)
        g = HO_MAU[ma]["goi"]
        nhip = self.cum.nhip_cum[tt["cum"]]
        cao = int(nhip.idxmax())
        so = lambda x: f"{x:.2f}".replace(".", ",")  # noqa: E731
        gia, gia_c = nv.tien(round(tt["gia_tb"], -3)), nv.tien(round(tt["cum_gia_tb"], -3))
        sk, sk_c = f"{tt['so_khoan_ngay']:.0f}", f"{tt['cum_so_khoan']:.0f}"
        ct, ct_c = so(tt["ty_le_cuoi_tuan"]), so(tt["cum_cuoi_tuan"])
        tang = round((nhip[cao] - 1) * 100)
        s = f"Em xếp {g} vào nhóm **“{tt['ten_cum']}”** ({tt['so_ho_cum']} hộ). "
        if tt["xep_bang"].startswith("3"):
            s += f"{viet_hoa(g)} mới có {tt['so_thang']} tháng dữ liệu nên em dùng 3 đặc trưng đầu: "
        else:
            s += "Em dùng 4 đặc trưng dòng tiền: "
        s += (f"mỗi khoản tiền vào trung bình {gia} (nhóm: {gia_c}), {sk} khoản mỗi ngày (nhóm: {sk_c}), "
              f"tỷ lệ tiền vào cuối tuần so với ngày thường {ct} (nhóm: {ct_c}). "
              f"Nhóm này có tiền vào cao nhất vào tháng {cao}, khoảng {tang}% trên mức trung bình năm.\n\n"
              f"_Gợi ý chỉ để tham khảo, không dùng để chấm điểm tín dụng hay từ chối dịch vụ._")
        return s, [str(tt["so_ho_cum"]), str(tt["so_thang"]), gia, gia_c, sk, sk_c, ct, ct_c, f"tháng {cao}", f"{tang}%",
                   "3 đặc trưng", "4 đặc trưng"]


def _cac_so_nguyen(ket_qua_ham):
    out = []

    def duyet(x):
        if isinstance(x, bool):
            return
        if isinstance(x, (int, float)):
            out.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                duyet(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                duyet(v)
    for _, _, r in ket_qua_ham or []:
        duyet(r)
    return out


def _bo_markdown(s):
    return s.replace("*", "").replace("_", " ")
