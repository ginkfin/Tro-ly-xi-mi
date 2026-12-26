"""KÊNH ZALO BOT PLATFORM – chạy trợ lý thật trong Zalo cho buổi demo (AIC 2026, đội Xì Mi).

Bot hỏi tin mới bằng getUpdates (không cần máy chủ công khai, chạy thẳng trên laptop), đưa từng tin qua ĐÚNG lõi trợ lý
mà giao diện Streamlit dùng (tro_ly.py: bộ lọc → che định danh → hiểu ý định → hàm chỉ đọc → kiểm tra số liệu),
rồi trả lời bằng sendMessage. Tài liệu API: https://bot.zaloplatforms.com/docs/

- Mỗi tài khoản Zalo (mỗi điện thoại) là một cuộc trò chuyện riêng. Lần đầu khách LIÊN KẾT bằng số điện thoại + mã liên kết
  (6 ký tự chữ + số, lien_ket.py: mã App Ngân hàng A cấp qua máy chủ giả lập, mã theo giờ, hoặc mã phiếu in sẵn) → bot biết là hộ chị Lan / anh Tâm /
  cô Hoa và nhớ tới khi khách nhắn “hủy liên kết”. Người trình diễn đổi nhanh bằng /ho lan|tam|hoa.
- Zalo Bot không có nút bấm: nút của trợ lý đổi thành lựa chọn nhắn số (1, 2, 3…) hoặc nhắn đúng chữ (“xác nhận”, “vì sao”…).
- Giọng nói: ưu tiên micro nói-thành-chữ của bàn phím Zalo (bot nhận chữ); tin thoại thì bot tải về, nhờ Gemini chép lời.
- Giờ thật (giờ Việt Nam), sớm nhất 7 giờ sáng. Kịch bản chị Lan dàn dựng quanh lúc bắt đầu demo: lúc bật bot hoặc nhắn /batdau.
- Triển khai thật cho ngân hàng vẫn là Zalo OA đã xác thực (gói Tăng trưởng) + tin mẫu ZBS – xem đề án.

Chạy:   python kenh_zalo.py                   (khóa ZALO_BOT_TOKEN, GEMINI_API_KEY trong .streamlit/secrets.toml)
        python kenh_zalo.py --du-phong        (không gọi Gemini: hiểu ý định bằng quy tắc)
        python kenh_zalo.py --ngay 17/12/2026 (tập dượt như đang ở ngày thi; giờ vẫn là giờ thật)
CHỈ CHẠY MỘT BẢN BOT cho mỗi token: hai máy cùng hỏi getUpdates sẽ giành tin của nhau.
"""
import argparse
import hashlib
import json
import os
import re
import secrets
import sys
import threading
import time
import tomllib
import traceback
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as dtime, timedelta

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)

import dich_vu as dv  # noqa: E402
import an_toan  # noqa: E402
from an_toan import BoLocDauVao, che_cho_nhat_ky, doi_dau_che  # noqa: E402
from du_lieu import HO_MAU, TZ, CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop  # noqa: E402
from dia_chi_demo import cong_hom_thu, url_ngan_hang
from ket_noi_ngan_hang import KET_NOI_MAC_DINH, REDIRECT_URI, KetNoiNganHang  # noqa: E402
from open_api_gia_lap import (GHI_CHU_QR, KIEU_DONG_Y, MA_NH, TAI_KHOAN_NH, TIEN_TO_DINH_DANH, LoiApi, OpenApiGiaLap,  # noqa: E402
                              ten_chu_tk, ten_nh, tim_ngan_hang)
import dong_tien as dtn  # noqa: E402
import nghiep_vu as nv  # noqa: E402
import tach_bach as tb  # noqa: E402
import cau_hinh_thue as ct  # noqa: E402
import thue_ho as th  # noqa: E402
import ma_qr  # noqa: E402
from so_xi_mi import SoXiMi  # noqa: E402
from y_dinh_du_phong import doc_so_tien  # noqa: E402
import sao_ke_pdf  # noqa: E402
import sao_ke as sk  # noqa: E402
from ket_noi_ngan_hang import ma_sao_ke, ten_khong_dau  # noqa: E402
from phan_cum import MoHinhCum  # noqa: E402
from tri_thuc import KhoDieuKhoan, bo_dau  # noqa: E402
from tro_ly import CAU_GOI_Y, TroLy, trang_thai_moi, viet_hoa  # noqa: E402
import lien_ket as lk  # noqa: E402
from may_chu_gia_lap import MayChu, ma_may  # noqa: E402
import doan_loai as dl  # noqa: E402
import hoi_dap as hd  # noqa: E402
from them_26_12 import ThemMoi, chuan_viet_tat, doi_giong, quy_tac_chac  # noqa: E402

API_GOC = "https://bot-api.zaloplatforms.com/bot{token}/{ham}"
THU_MUC_DL = os.path.join(THU_MUC, "du_lieu_zalo")  # bản đồ máy → hộ mẫu, nhật ký (đã có trong .gitignore)
# Máy Zalo → hộ đã liên kết nằm trong máy chủ ngân hàng giả lập (du_lieu_zalo/may_chu_ngan_hang.json, dùng chung với
# App Ngân hàng A). Liên kết tạo bằng luồng cũ (ban_do_ho.json, lien_ket_zalo.json – chưa qua mã) không còn được tin.
GIO_SOM_NHAT = dtime(7, 0)  # trước 7 giờ sáng: coi như 7 giờ (giờ thi chắc chắn sau 7 giờ)
QUET_NHAC_GIAY = 10  # chu kỳ quét lời nhắc: "5 phút nữa" tới sau 5 phút đến 5 phút 10 giây
QUET_KET_NOI_GIAY = 2  # chu kỳ hỏi kết quả kết nối ngân hàng (khách vừa duyệt trong app B, bấm Đồng ý ở A): báo trong vài giây
GIO_GUI_CHU_DONG = (7, 21)  # tin chủ động chỉ gửi trong khung giờ này, không làm phiền ban đêm
TOI_DA_KY_TU = 2000  # giới hạn của sendMessage
# Nhật ký trò chuyện (du_lieu_zalo/nhat_ky.jsonl): che số điện thoại, số tài khoản, tên người trước khi ghi; xóa dòng cũ hơn
# NGAY_GIU_NHAT_KY ngày (mặc định 30) khi bật bot và mỗi ngày. Máy phát triển cần bản đầy đủ để sửa lỗi: NHAT_KY_DAY_DU=1.
NGAY_GIU_NHAT_KY = int(os.environ.get("NGAY_GIU_NHAT_KY") or 30)
NHAT_KY_DAY_DU = os.environ.get("NHAT_KY_DAY_DU") == "1"
GIU_DANG_SOAN_GIAY, GIU_DANG_SOAN_TOI_DA = 4, 8  # gửi lại dấu "đang soạn" mỗi 4 giây, tối đa 8 lần (~32 giây)
CHAO_LAI_SAU = timedelta(hours=6)  # im lặng lâu thì chào lại (đầu mỗi phiên phải báo đang nói chuyện với AI)
MA_HO = list(HO_MAU)  # ["lan", "tam", "hoa"] – thứ tự trong menu

# Nhắn chữ thay cho bấm nút (đã bỏ dấu). Từ đơn chỉ tính khi cả tin ngắn (≤ 2 từ, vd “có ạ”, “hủy đi”);
# cụm từ tính khi nằm trong tin ≤ 6 từ (vd “vì sao vậy em”). Tránh hiểu nhầm câu hỏi thường như “hôm nay có khoản nào…”.
TU_KHOA_NUT = {
    "xac_nhan_nhac": ["xac nhan", "dong y", "ok", "oke", "dung roi", "chuan roi"],
    "sua_nhac": ["sua", "sua lai"],
    "huy_nhac_cho": ["huy", "bo di", "thoi"],
    "xac_thuc_app": ["da xac thuc", "xac thuc xong", "xac thuc roi", "xong roi"],
    "hen_can_bo": ["hen can bo", "hen", "hen giup", "dat hen", "co hen", "goi tu van", "co", "dong y", "ok"],
    "vi_sao": ["vi sao", "tai sao", "sao vay"],
    "khong_nhac": ["khong nhac nua", "khong nhac", "dung nhac", "tat goi y"],
    "ket_thuc_nv": ["ket thuc", "quay lai tro ly", "xong"],
    "bat_tong_ket": ["co", "co nhe", "co em", "dong y", "ok", "oke", "bat", "bat di", "nhan di", "co nhan"],
    "khong_tong_ket": ["khong", "khong can", "thoi", "khoi", "ko"],
    "xac_nhan_no": ["dung", "dung roi", "xac nhan", "dong y", "ok", "oke", "ghi di", "gach di", "chuan roi", "u"],
    "huy_no_cho": ["thoi", "khong", "huy", "bo di", "ko", "sai roi"],
    "gach_no_goi_y": ["dung", "dung roi", "phai", "dung la", "gach di", "ok", "u", "uh", "co"],
    "bo_qua_goi_y_no": ["khong", "khong phai", "ko", "ko phai", "sai", "chua"],
    "xac_nhan_tm": ["dung", "dung roi", "phai", "ghi di", "ok", "u", "co", "xac nhan"],
    "huy_tm": ["thoi", "khong", "huy", "sai", "ko"],
}
LENH_GACH = {"batdau": "bat_dau", "start": "bat_dau", "ho": "doi_ho", "goiy": "goi_y", "trogiup": "goi_y",
             "help": "goi_y", "nghen": "nghen", "tatai": "tat_ai", "batai": "bat_ai", "lich": "chay_lich", "menu": "menu", "khoanla": "khoan_la", "trano": "tra_no", "moi": "nguoi_moi",
             "huylienket": "huy_lien_ket", "dangxuat": "huy_lien_ket"}  # lệnh có dấu "/" ở đầu
LENH_CHU = {"bat dau": "bat_dau", "bat dau lai": "bat_dau", "bat dau demo": "bat_dau", "lam lai tu dau": "bat_dau",
            "doi ho": "doi_ho", "chon ho": "doi_ho", "doi ho mau": "doi_ho",
            "goi y": "goi_y", "cau hoi mau": "goi_y", "goi y cau hoi": "goi_y", "huong dan": "goi_y", "tro giup": "goi_y",
            "menu": "menu", "chuc nang": "menu",
            "chay lich": "chay_lich", "bat tong ket cuoi ngay": "bat_tk", "tat tong ket cuoi ngay": "tat_tk",
            "huy lien ket": "huy_lien_ket", "go lien ket": "huy_lien_ket", "dang xuat": "huy_lien_ket",
            "huy lien ket tro ly": "huy_lien_ket", "huy lien ket zalo": "huy_lien_ket"}
# Ý định có tra dữ liệu thật: sau câu trả lời ĐẦU TIÊN loại này mới mời bật tổng kết cuối ngày (cho thấy ích lợi trước, cài đặt sau)
Y_DINH_CO_DU_LIEU = {"tra_tien_vao", "tong_ket", "thong_ke_tien_vao"}


# ------------------------------------------------------------------ chế độ bên thứ ba (Open API nhiều ngân hàng)
# "ben_thu_ba" (mặc định): Xì Mi là bên thứ ba, đọc tiền vào ở các ngân hàng khách cho phép qua Open API giả lập.
# "ngan_hang": bản Vòng 2 – trợ lý của một ngân hàng (giữ để so sánh và để chạy bộ kiểm thử cũ).
CHE_DO_MAC_DINH = (os.environ.get("XI_MI_CHE_DO") or "ben_thu_ba").strip()
_RE_KET_NOI = re.compile(r"^(?:xin |cho em |em muon |toi muon |tui muon |muon |giup )?(?:ket noi|lien ket|noi|them|mo ket noi)"
                         r"(?: them)?(?: voi)? (?:ngan hang|nh|tai khoan ngan hang|tai khoan|bank)(?: (?P<nh>.+))?$")
_RE_THU_HOI = re.compile(r"^(?:thu hoi|ngat|ngat ket noi|huy ket noi|bo ket noi|go ket noi|dung xem|thoi xem)"
                         r"(?: quyen)?(?: xem)?(?: (?:voi |o )?(?:ngan hang|nh|tai khoan))?(?: (?P<nh>.+))?$")
_RE_XEM_KN = re.compile(r"^(?:em )?(?:(?:dang|da) )?(?:ket noi|xem|doc)(?: duoc)? (?:voi )?(?:nhung |may |cac )?ngan hang nao"
                        r"|^(?:cac |nhung )?ngan hang (?:da|dang) ket noi|^(?:xem|danh sach|ds) (?:cac )?ket noi(?: ngan hang)?$"
                        r"|^(?:xem )?(?:danh sach|ds) ngan hang|^ngan hang cua (?:toi|tui|chi|anh|co|em)$|^xem ket noi$")


_TU_THUA_CHON_NH = {"ngan", "hang", "nh", "ket", "noi", "chon", "so", "lam", "va", "voi", "and", "roi", "nua", "ca"}


def chon_nhieu_nh(t):
    """Khách chọn NHIỀU ngân hàng một lúc (tin đã chuẩn hóa): '1 và 2', '1,3', '2 1', 'a và c', 'ngân hàng A, B', 'cả 3',
    'tất cả' → [mã ngân hàng] theo thứ tự nhắn, ít nhất 2. Một ngân hàng hoặc tin khác → None."""
    t = re.sub(r"^(ket noi|chon)\s+", "", t.strip())
    if re.fullmatch(rf"(tat ca|het|ca ba|ca {len(MA_NH)})( (ngan hang|nh|luon))?( luon)?", t):
        return list(MA_NH)
    ds = []
    for x in re.split(r"[\s,;&+/.-]+", t):
        if not x or x in _TU_THUA_CHON_NH:
            continue
        if x.isdigit() and 1 <= int(x) <= len(MA_NH):
            nh = MA_NH[int(x) - 1]
        elif x in MA_NH:
            nh = x
        else:
            return None
        if nh not in ds:
            ds.append(nh)
    return ds if len(ds) >= 2 else None


def lenh_ngan_hang(t):
    """('ket_noi' | 'thu_hoi' | 'xem', mã ngân hàng hoặc None) nếu tin nhắn (đã chuẩn hóa) là lệnh về ngân hàng; không thì None."""
    if _RE_XEM_KN.search(t):
        return "xem", None
    m = _RE_KET_NOI.match(t)
    if m:
        return "ket_noi", tim_ngan_hang(m.group("nh") or "")
    m = _RE_THU_HOI.match(t)
    if m and (m.group("nh") or re.search(r"\b(ngan hang|nh)\b", t)):
        return "thu_hoi", tim_ngan_hang(m.group("nh") or "")
    return None


_RE_TACH = re.compile(r"\btach( bach)?( (cac )?(khoan )?tien( hang)?)?\b|\btien hang (that|thang nay|thang truoc|thang roi)\b"
                      r"|\bkhong phai (la )?tien hang\b|\bso tach\b|\bdoanh thu (that|de (ke )?khai|ke khai|ghi so)\b"
                      r"|\bkhoan nao (khong phai|la tien ca nhan)\b|\btien ca nhan (thang|lan)\b")
_RE_XEM_CHUA_RO = re.compile(r"\b(xem|hoi|kiem tra|duyet) (cac |nhung )?khoan (chua ro|can xem|la)\b|^khoan chua ro$"
                             r"|\bkhoan nao (chua ro|chua chac|em chua ro)\b|^(nhung|cac|may) khoan chua (ro|chac)\b|\bkhoan chua ro (nao|la gi|dau)\b")
_RE_QR_QUAY = re.compile(r"\b(ma )?qr (quay|ban hang|tien hang)\b|\b(so|tai khoan) (phu|dinh danh)\b|\bcua tien hang\b")


_RE_SDT = re.compile(r"(?:\b(?:so dien thoai|so dt|sdt|so)\s+)?(?<!\d)((?:0|84)(?:[\s.-]?\d){9})(?!\d)")
_RE_GIA_HAN = re.compile(r"^(?:xin |cho em |em muon |toi muon |muon )?gia han(?: quyen xem)?(?: (?:ngan hang|nh|tai khoan))?(?: (?P<nh>.+))?$")
_RE_THUE = re.compile(r"\bthue\b.*\b(nam nay|nam \d{4}|bao nhieu|bao nhiu|nhieu|uoc tinh|tam tinh|phai (nop|dong)|nop|dong|nguong"
                      r"|1 ty|mot ty|vuot|cua (toi|tui|chi|anh|co|em|minh))\b|^thue( nam nay)?$|\bnguong (thue|1 ty|mot ty|mien thue)\b"
                      r"|\b(da |sap )?vuot (nguong )?(1 ty|mot ty)\b|\bdoanh thu (de )?tinh thue\b"
                      r"|\b(toi|cham|cach|gan|den|moc)\b.{0,20}\b(1 ty|mot ty)\b|^doanh thu( ca)? nam \d{4}$"
                      r"|\bchi tiet (cach tinh )?thue\b|\bthue chi tiet\b|\bcach tinh thue\b")
_RE_KHONG_THUE = re.compile(r"\b(khai|cach khai|etax|o dau|the nao|nhu nao|sao de|huong dan|tu van|ma so thue|hoa don)\b")
_RE_TIEN_MAT = re.compile(r"\btien mat\b")
_RE_KHONG_PHAI_BAN = re.compile(r"\b(rut|chi|tra|mua|nhap hang|cho muon|gui|nop vao|dua|bi mat|lam mat|tieu)\b")
_RE_XEM_TIEN_MAT = re.compile(r"\b(xem|ds|danh sach|bao nhieu|tong|da ghi|thang nay|thang truoc)\b")
_RE_XOA_TIEN_MAT = re.compile(r"\b(xoa|bo|huy|ghi nham|nham)\b.*\btien mat\b|\btien mat\b.*\b(ghi nham|xoa|nham)\b")
# Tiền khách trả vào VÍ của chủ hộ (loa MoMo…): ngân hàng không thấy → chủ hộ tự báo như tiền mặt. "tien vi" = "tiền ví" đã bỏ dấu.
_RE_TIEN_VI = re.compile(r"\b(momo|shopee ?pay|zalo ?pay|viettel ?money|vnpay|tien (o |trong |qua |ban qua )?vi|vi dien tu)\b")
_TEN_VI = (("momo", "MoMo"), ("shopee", "ShopeePay"), ("zalo", "ZaloPay"), ("viettel", "Viettel Money"), ("vnpay", "VNPay"))
_RE_KHONG_PHAI_BAN_VI = re.compile(r"\b(chuyen|nap|rut|chi|tra|mua|nhap hang|cho muon|gui|nop vao|dua|bi mat|lam mat|tieu|thanh toan"
                                   r"|lien ket|ket noi|phi)\b")
_RE_XOA_TIEN_VI = re.compile(r"\b(xoa|huy|ghi nham|nham)\b")
_RE_GIAI_TRINH = re.compile(r"\bgiai trinh\b|\b(cac |nhung )?khoan (khong tinh|bi loai|loai ra|khong phai doanh thu)\b")
_RE_NGUONG_HOI = re.compile(r"\b(doi |dat |chinh |xem )?nguong hoi\b|\bchi hoi (cac |nhung )?khoan (tu|tren|lon hon)\b"
                            r"|\bhoi (cac |nhung )?khoan (tu|tren|lon hon)\b")


def tach_sdt(t):
    """(tin đã bỏ số điện thoại, số điện thoại 0xxxxxxxxx hoặc None) – "kết nối ngân hàng C số 0901234567"."""
    m = _RE_SDT.search(t)
    if not m:
        return t, None
    so = re.sub(r"\D", "", m.group(1))
    so = "0" + so[2:] if so.startswith("84") else so
    return " ".join((t[:m.start()] + " " + t[m.end():]).split()), so


_RE_NGAY_DM = re.compile(r"\b(?:ngay |hom |bua )?(\d{1,2})\s*/\s*(\d{1,2})(?:\s*/\s*(\d{2,4}))?\b")
_THU_TUAN = {"thu hai": 0, "thu 2": 0, "thu ba": 1, "thu 3": 1, "thu tu": 2, "thu 4": 2, "thu nam": 3, "thu 5": 3, "thu sau": 4,
             "thu 6": 4, "thu bay": 5, "thu 7": 5, "chu nhat": 6, "cn": 6}
_RE_THU_TUAN = re.compile(r"\b(thu (?:hai|ba|tu|nam|sau|bay|[2-7])|chu nhat|cn)\b")
_RE_NGHI = re.compile(r"\bnghi( ban)?\b")
_RE_DU_LIEU = re.compile(r"\b(xi mi|em) (dang )?(giu|luu|co) (nhung )?(gi|du lieu gi)\b|\bdu lieu cua (toi|tui|chi|em|minh|co|anh)\b"
                         r"|^xem du lieu\b|\bthong tin (em|xi mi) (dang )?(giu|luu)\b")
_RE_SUA_KHOAN = re.compile(r"^(?:sua|doi)(?: nhan)?(?: lai)? (?:khoan|giao dich)\b")
_RE_QUEN_NGUOI = re.compile(r"^(?:quen|bo nho|xoa) nguoi\b|\b(?:xem )?(?:nhung |cac )?nguoi (?:em|da) (?:da )?nho\b")
# "khoản 2 triệu hôm qua là tiền mẹ gửi", "2tr đó tiền riêng, không phải tiền bán", "khoản 1tr5 là tiền bán" (Hùng test 26/12: câu này rơi
# vào AI, AI nói "đã ghi nhận" mà sổ không đổi) → bắt bằng quy tắc, tìm đúng khoản, hỏi xác nhận rồi gắn nhãn thật.
_NGUOI_NHA = r"(?:me|ma|ba|bo|cha|con|vo|chong|chau|ong|ong noi|ba noi|ong ngoai|ba ngoai|nguoi nha|anh trai|chi gai|em gai|em trai|di|cau|co|chu|bac|ban)"
_RE_TACH_CA_NHAN = re.compile(
    r"\btien (?:rieng|nha|ca nhan|nguoi nha|gia dinh|cua nha)\b"
    r"|\b(?:khong|ko|k|hong|chang|cha|kg)\s+(?:phai\s+)?(?:la\s+)?tien\s+(?:ban|hang|ban hang|khach)\b"
    rf"|\b(?:cua|la|do|tu)\s+{_NGUOI_NHA}(?:\s+(?:toi|tui|em|minh|tao|chau|con))?\s+(?:gui|cho|chuyen|bieu|ck|tra)\b"
    rf"|\btien\s+(?:cua\s+)?(?:me|ma|ba|bo|cha|vo|chong|con|ong noi|ba noi|ong ngoai|ba ngoai)\b"
    rf"|^(?:khoan\s+)?\S*\s*(?:\S+\s+){{0,4}}{_NGUOI_NHA}(?:\s+(?:toi|tui|em|minh|tao))?\s+(?:gui|cho|bieu)\b")
_RE_TACH_TU_CHUYEN = re.compile(r"\b(?:toi|tui|em|minh|tao|chi|co) tu chuyen\b|\btu chuyen (?:qua|sang|tu|giua)\b|\btai khoan (?:khac )?(?:cua )?(?:toi|tui|em|minh)\b")
_RE_TACH_TIEN_HANG = re.compile(r"\b(?:la|dung la|chinh la|thi la|do la)\s+tien\s+(?:ban|hang|ban hang|khach tra|khach)\b")
_RE_TACH_LOAI_TRU = re.compile(r"\b(?:no|thieu|tra no|vay|muon|tien mat|momo|vi|chi|mua|nhac|coc|hui)\b")

_RE_HOI_AI_CHUYEN = re.compile(r"\b(?:khoan|may khoan|cac khoan|nhung khoan|tien)\b.{0,40}\b(?:cua ai|ai chuyen|ai gui|ai ck|noi dung (?:gi|la gi|ra sao)|tu dau ra|tu ai|nguoi nao)\b"
                               r"|\b(?:cua ai|ai chuyen|ai gui)\b.{0,20}\b(?:khoan|may khoan|cac khoan|nhung khoan)\b")
_RE_SAO_GIAM = re.compile(r"\b(sao|tai sao|vi sao|lam sao ma|sao lai)\b.{0,30}\b(doanh thu|so|tien ban|thue)\b.{0,25}\b(giam|it hon|thap hon|bot|tut|hut|mat)\b")
_RE_THOI_XEM_NH = re.compile(r"\b(khong|thoi|ngung|het|dung) (muon )?(cho )?(em |xi mi )?(xem|doc|coi) (ngan hang|tai khoan)( nua)?\b")

def doc_tach_loi(t, t_so):
    """Câu chủ hộ tự nói một khoản tiền vào là loại gì. Trả (nhãn, số tiền, ngày | lùi ngày | None) hoặc None.
    nhãn: ca_nhan (tiền người nhà, tiền riêng) | tu_chuyen | tien_hang. Cần có số tiền và có chữ "khoản" hoặc lời rõ ràng."""
    if _RE_TACH_LOAI_TRU.search(t) or _RE_SUA_KHOAN.search(t):
        return None
    nhan = ("ca_nhan" if _RE_TACH_CA_NHAN.search(t) else "tu_chuyen" if _RE_TACH_TU_CHUYEN.search(t)
            else "tien_hang" if _RE_TACH_TIEN_HANG.search(t) and re.search(r"\bkhoan\b", t) else None)
    if not nhan:
        return None
    t2, ngay = tach_ngay(t_so)
    so = doc_so_tien(t2)
    if not so or so < 1000:
        return None
    lui = 2 if re.search(r"\bhom kia\b", t) else 1 if re.search(r"\bhom qua\b", t) else 0 if re.search(r"\b(?:hom nay|sang nay|toi nay|chieu nay|vua (?:roi|nay))\b", t) else None
    return nhan, int(so), ngay[0] if ngay else lui


_RE_SO_DT = re.compile(r"\bso (doanh thu|s1a|ke toan|ban hang|sach)\b|\b(gui|xuat|tai|lay) so\b")


def tach_ngay(t):
    """(tin đã bỏ phần ngày, [(ngày, tháng, năm|None)]) – 'tiền mặt ngày 15/12 500k', 'nghỉ ngày 15/12, 16/12'."""
    ds = [(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None) for m in _RE_NGAY_DM.finditer(t)]
    return " ".join(_RE_NGAY_DM.sub(" ", t).split()), ds


def ngay_tu_bo(bo, hom_nay: date):
    """(ngày, tháng, năm|None) → date; không năm mà ngày chưa tới thì là năm trước; sai → None."""
    d, m, y = bo
    y = (y + 2000 if y and y < 100 else y) or hom_nay.year
    try:
        x = date(y, m, d)
    except ValueError:
        return None
    if bo[2] is None and x > hom_nay:
        x = date(y - 1, m, d)
    return x if x <= hom_nay else None


# Trả lời câu "em đọc được N khoản trong ảnh, ghi không?" bằng lời thường (Hùng test 25/12: nhắn "ghi 7 khoản này vào doanh thu"
# thay vì "1" → bot bỏ luôn danh sách, trả lời như hỏi doanh thu).
_TU_GHI_ANH = {"1", "ghi", "ghi di", "ghi luon", "ghi het", "ghi tat ca", "ghi het di", "ghi tat ca di", "ghi giup", "ghi gium", "ghi vao",
               "ghi vao di", "luu", "luu lai", "dong y", "ok", "oke", "okay", "co", "u", "uh", "um", "duoc", "dung", "dung roi", "chuan",
               "chuan roi", "tien hang", "toan tien hang"}
_TU_KHONG_GHI_ANH = {"0", "khong", "ko", "k", "thoi", "khong ghi", "dung ghi", "bo qua", "bo het", "huy", "khong can", "thoi khoi",
                     "khong ghi nua", "thoi khong ghi"}
_RE_GHI_ANH = re.compile(r"\b(ghi|luu)\b.*\b(khoan|het|tat ca|doanh thu|anh|nay|lai)\b")
_RE_GHI_KHAC = re.compile(r"\b(no|tien mat|momo|vi|nhac|ban chiu|tra hang|xoa|sua|chu|nguoi)\b")
_RE_XEM_SK_CHO = re.compile(r"\b(liet ke|ke ra|in ra|chi tiet|danh sach|khoan nao|nhung khoan|cac khoan|xem (lai|het|truoc|qua)|co nhung gi|gom nhung gi|giao dich nao)\b")
GIAY_NHO_LENH_GHI_ANH = 180  # nhắn "ghi …" rồi gửi ảnh trong vòng 3 phút → đọc xong ghi luôn, không hỏi lại


def la_lenh_ghi_anh(t):
    """Tin (đã chuẩn hóa) là lời bảo GHI các khoản đọc từ ảnh: "ghi", "ghi hết", "ghi 7 khoản này vào doanh thu", "lưu lại"… –
    không lẫn với ghi nợ, ghi tiền mặt, tiền ví, xóa / sửa."""
    if _RE_GHI_KHAC.search(t):
        return False
    return t in {"ghi", "ghi di", "ghi luon", "ghi het", "ghi tat ca", "ghi het di", "ghi tat ca di", "ghi giup", "ghi gium", "ghi vao",
                 "ghi vao di", "luu", "luu lai"} or bool(_RE_GHI_ANH.search(t))


_RE_SO_TRON = re.compile(r"(?<![\d.,/:])(\d{1,4})(?![\d.,/:])"
                         r"(?!\s*(?:gio|h\b|phut|ngay|thang|nam|lan|mon|khach|nguoi|cai|ly|to|phan|dong|d\b|vnd|%))")


def so_tien_ghi(t_so):
    """Số tiền trong tin báo tiền mặt / tiền ví → (số đồng, hiểu_là_ngàn). Có đơn vị hoặc đủ số (800k, 1tr2, 800.000) → (số, False).
    Chỉ có số trần 1–4 chữ số ("tiền momo hôm nay 800" – Hùng test 25/12) → hiểu theo cách nói ở chợ là NGÀN: (800_000, True),
    để câu trả lời nói rõ em hiểu thế nào (ghi nhầm thì xóa được). Không có số → (None, False)."""
    so = doc_so_tien(t_so)
    if so:
        return so, False
    m = _RE_SO_TRON.search(t_so)
    if m and int(m.group(1)) > 0:
        return int(m.group(1)) * 1000, True
    return None, False


def lenh_xi_mi(t, t_so):
    """Lệnh phía Xì Mi xử lý bằng quy tắc (không qua AI). t: tin đã chuẩn hóa; t_so: tin bỏ dấu còn giữ dấu chấm của số tiền.
    Trả ('thue',) | ('ghi_tien_mat', so_tien, lui_ngay | (ngày, tháng, năm)) | ('xem_tien_mat', thang_truoc) | ('xoa_tien_mat', ngày?) |
    ('ghi_tien_vi', so_tien, lui_ngay, ten_vi) | ('xem_tien_vi', thang_truoc) | ('xoa_tien_vi',) |
    ('giai_trinh', thang_truoc) | ('nguong_hoi', so_tien hoặc None) | ('nghi_thu', thu, bo) | ('nghi_ngay', [ngày]) | ('du_lieu',) |
    ('sua_khoan', so_tien, ngày?) | ('quen_nguoi',) | ('so_doanh_thu', thang | 'ca_nam' | None) | None."""
    if re.search(r"\b(tron|ne|lach|giau) (bot )?(thue|doanh thu)\b|\bkhai\b.{0,25}\b(thap|it|bot|giam|thieu)\b(?! nhat)"
                 r"|\b(khoi|khong|dung|tranh|ne|lach|lam sao (de )?(khoi|khong|dung)|giu)( bi| cho| de)? (vuot|qua|toi|cham)( moc| nguong)? (1|mot) ty\b"
                 r"|\b(giu|ep|giam|ha|lam) (doanh thu|so)( cho)? (duoi|thap hon|it hon) (moc |nguong )?(1|mot) ty\b", t):
        return ("khai_thap",)
    if _RE_DU_LIEU.search(t):
        return ("du_lieu",)
    if re.search(r"\bsao ke\b", t):
        if re.search(r"\b(xoa|huy|bo|ghi nham)\b", t):
            return ("xoa_sao_ke", "vua" if re.search(r"\b(vua|moi|lan cuoi|gan nhat)\b", t) else
                    (re.sub(r"^.*?\bsao ke\b\s*", "", t).strip() or None))
        if re.search(r"\b(xem|da gui|da ghi|nao|danh sach|ds)\b", t) or t in ("sao ke",):
            return ("xem_sao_ke",)
        if re.search(r"\b(doc|gui|file|excel|tai|nhap|up|cach|the nao|nhu nao|duoc khong)\b", t):
            return ("huong_dan_sao_ke",)
    if re.search(r"\b(xoa|huy|bo)\b.{0,25}\b(anh|ngan hang chua noi)\b", t) and not _RE_TIEN_MAT.search(t):
        return ("xoa_anh_nh",)
    if _RE_QUEN_NGUOI.search(t):
        return ("quen_nguoi",)
    if _RE_SUA_KHOAN.search(t):
        t2, ngay = tach_ngay(t_so)
        lui = 2 if re.search(r"\bhom kia\b", t) else 1 if re.search(r"\bhom qua\b", t) else None
        return ("sua_khoan", doc_so_tien(t2), ngay[0] if ngay else lui)
    if _RE_SO_DT.search(t) and not _RE_TIEN_MAT.search(t) and not re.search(r"\bso no\b", t):
        m_nam = re.search(r"\bnam (\d{4})\b", t)
        nam = (int(m_nam.group(1)),) if m_nam else ("truoc",) if re.search(r"\bnam (ngoai|truoc|roi)\b", t) else ()
        m = re.search(r"\bthang (\d{1,2})(?: (?:nam )?(\d{4}))?\b", t)
        if m and 1 <= int(m.group(1)) <= 12:
            return ("so_doanh_thu", int(m.group(1))) + ((int(m.group(2)),) if m.group(2) else nam)
        if nam or re.search(r"\bca nam\b|\bnam nay\b|\b12 thang\b", t):
            return ("so_doanh_thu", "ca_nam") + nam
        return ("so_doanh_thu", "thang_truoc" if re.search(r"thang (truoc|roi)", t) else None)
    if _RE_NGHI.search(t) and not re.search(r"\bnhac\b|\bnghi (gi|sao|the nao|ve)\b|\b(may|bao nhieu) ngay\b", t):
        bo = bool(re.search(r"\b(bo|thoi|khong) nghi\b|\bco ban\b|\bhet nghi\b", t))
        m = _RE_THU_TUAN.search(t)
        _, ngay = tach_ngay(t_so)
        if ngay:
            return ("nghi_ngay", ngay)
        if re.search(r"\bhom qua\b", t):
            return ("nghi_ngay", ["hom_qua"])
        if re.search(r"\bhom kia\b", t):
            return ("nghi_ngay", ["hom_kia"])
        if m:
            return ("nghi_thu", _THU_TUAN[m.group(1)], bo)
    if _RE_TIEN_MAT.search(t):
        t_so2, ngay = tach_ngay(t_so)
        if _RE_XOA_TIEN_MAT.search(t):
            return ("xoa_tien_mat",) + ((ngay[0],) if ngay else ())
        so, ngan = so_tien_ghi(t_so2)
        if so and so >= 1000 and not _RE_KHONG_PHAI_BAN.search(t) and not re.search(r"\b(bao nhieu|nhieu|xem|\?)\b", t):
            lui = 2 if re.search(r"\bhom kia\b", t) else 1 if re.search(r"\bhom qua\b", t) else 0
            return ("ghi_tien_mat", so, ngay[0] if ngay else lui) + (("hieu_la_ngan",) if ngan else ())
        if _RE_XEM_TIEN_MAT.search(t) or t in ("tien mat",):
            return ("xem_tien_mat", bool(re.search(r"thang (truoc|roi)", t)))
        return None
    m_vi = _RE_TIEN_VI.search(t)
    if m_vi:
        if _RE_XOA_TIEN_VI.search(t):
            return ("xoa_tien_vi",)
        t_so2, ngay = tach_ngay(t_so)
        so, ngan = so_tien_ghi(t_so2)
        if so and so >= 1000 and not _RE_KHONG_PHAI_BAN_VI.search(t) and not re.search(r"\b(bao nhieu|nhieu|xem|\?)\b", t):
            lui = 2 if re.search(r"\bhom kia\b", t) else 1 if re.search(r"\bhom qua\b", t) else 0
            ten = next((ten for k, ten in _TEN_VI if k in m_vi.group(0)), "ví")
            return ("ghi_tien_vi", so, ngay[0] if ngay else lui, ten) + (("hieu_la_ngan",) if ngan else ())
        if _RE_XEM_TIEN_MAT.search(t) or t in ("tien vi", "momo"):
            return ("xem_tien_vi", bool(re.search(r"thang (truoc|roi)", t)))
        return None
    if _RE_GIAI_TRINH.search(t):
        return ("giai_trinh", bool(re.search(r"thang (truoc|roi)", t)))
    if _RE_NGUONG_HOI.search(t):
        so = doc_so_tien(t_so)
        return ("nguong_hoi", so if so and so >= 1000 else None)
    if _RE_THUE.search(t) and not _RE_KHONG_THUE.search(t):
        m = re.search(r"\bnam (\d{4})\b", t)
        return ("thue", int(m.group(1))) if m else ("thue", "truoc") if re.search(r"\bnam (ngoai|truoc|roi)\b", t) else ("thue",)
    return None


def nv_tien(x):
    return tb.nv.tien(int(x))


TEN_NHAN = {"tien_hang": "tiền hàng", "ca_nhan": "tiền cá nhân", "tu_chuyen": "tài khoản của chủ hộ (tự chuyển)",
            "thu_no": "khách trả nợ", "rut_vi": "rút ví (đã báo)", "nop_tm": "nộp tiền mặt (đã ghi)"}


def nhan_hien_tai(loai, xac, g):
    """Cách gọi nhãn hiện tại của một khoản tiền vào cho chủ hộ."""
    if loai == "ban_hang":
        return {"mac_dinh": "tiền hàng (tạm tính)", "chu_ho": f"tiền hàng ({g} đã xác nhận)", "qr_quay": "tiền hàng (qua số phụ)",
                "qr_ghi_chu": "tiền hàng (mã QR quầy)", "rut_vi": "rút ví về, chưa hỏi (tạm tính)",
                "nop_tm": "nộp tiền mặt, chưa hỏi (tạm tính)"}.get(xac, "tiền hàng")
    return {"ca_nhan": "tiền cá nhân", "tu_chuyen": f"{g} tự chuyển" + (" (trùng tên, chưa xác nhận)" if xac == "trung_ten" else ""),
            "thu_no": "khách trả nợ", "rut_vi": "rút ví (đã báo)", "nop_tm": "nộp tiền mặt (đã ghi)", "giai_ngan": "giải ngân khoản vay",
            "hoan_tien": "hoàn tiền", "san_tmdt": "tiền sàn TMĐT"}.get(loai, loai)


def sua_duoc(loai, xac):
    """Khoản chủ hộ đổi nhãn được: tiền hàng / cá nhân / trả nợ / rút ví / nộp tiền mặt, và tự chuyển do chủ hộ xác nhận hoặc chỉ trùng
    tên. Khoản xếp theo quy tắc chắc chắn (tài khoản của chính chủ hộ, giải ngân, hoàn tiền, tiền sàn) thì không."""
    return loai in ("ban_hang", "ca_nhan", "thu_no", "rut_vi", "nop_tm") or (loai == "tu_chuyen" and xac in ("chu_ho", "trung_ten"))


def ten_quay(ma):
    h = HO_MAU[ma]
    return h.get("quay") or f"{h['nghe']} {h['goi']} {h['ten'].split()[-1]}"


def lenh_tach_bach(t):
    """('xem_chua_ro',) | ('bao_cao', thang_truoc) | ('qr',) nếu là lệnh tách bạch tiền hàng; không thì None."""
    if _RE_XEM_CHUA_RO.search(t) or re.search(r"\bkhoan chua ro\b.*\b(ca nam|nam)\b", t):
        return ("xem_chua_ro", "ca_nam") if re.search(r"\b(ca nam|nam nay|nam ngoai|nam truoc|nam \d{4}|thang truoc|cac thang)\b", t) else ("xem_chua_ro",)
    if _RE_QR_QUAY.search(t):
        return ("qr",)
    if _RE_TACH.search(t):
        return ("bao_cao", bool(re.search(r"thang (truoc|roi)", t)))
    return None


def ngay_vn(epoch):
    return datetime.fromtimestamp(epoch, TZ).strftime("%d/%m/%Y")


class LoiZalo(Exception):
    def __init__(self, ma, mo_ta=""):
        super().__init__(f"Zalo {ma}: {mo_ta}")
        self.ma, self.mo_ta = ma, mo_ta


# ------------------------------------------------------------------ gọi API Zalo Bot
class ApiZalo:
    def __init__(self, token):
        self.token = token

    def gui_anh(self, chat_id, url_anh, chu_thich=""):
        """sendPhoto của Zalo Bot nhận ĐƯỜNG DẪN ảnh công khai (không tải tệp lên) → chỉ dùng khi có XI_MI_URL_ANH."""
        return self.goi("sendPhoto", chat_id=chat_id, photo=url_anh, caption=chu_thich[:2000])

    def goi(self, ham, cho=30, **tham_so):
        return self._gui_yeu_cau(urllib.request.Request(API_GOC.format(token=self.token, ham=ham),
                                                        data=json.dumps(tham_so, ensure_ascii=False).encode("utf-8"),
                                                        headers={"Content-Type": "application/json"}, method="POST"), cho)

    def _goi_kem_tep(self, ham, truong, ten_tep, du_lieu, loai, **tham_so):
        """Gửi tệp nằm trên máy (multipart/form-data): sendFile (trường "file", ≤ 50 MB), sendPhoto (trường "photo", ≤ 10 MB) – tài liệu
        bot.zaloplatforms.com/docs/apis/sendFile, đọc 26/12/2026."""
        ranh = "----XiMi" + secrets.token_hex(12)
        than = b"".join(f'--{ranh}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8") for k, v in tham_so.items() if v)
        than += (f'--{ranh}\r\nContent-Disposition: form-data; name="{truong}"; filename="{ten_tep}"\r\nContent-Type: {loai}\r\n\r\n'.encode("utf-8")
                 + du_lieu + f"\r\n--{ranh}--\r\n".encode("utf-8"))
        return self._gui_yeu_cau(urllib.request.Request(API_GOC.format(token=self.token, ham=ham), data=than, method="POST",
                                                        headers={"Content-Type": f"multipart/form-data; boundary={ranh}"}), 60)

    def gui_tep(self, chat_id, ten_tep, du_lieu, chu_thich=""):
        return self._goi_kem_tep("sendFile", "file", ten_tep, du_lieu, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 chat_id=chat_id, file_name=ten_tep, caption=chu_thich[:2000])

    def gui_anh_tep(self, chat_id, png, chu_thich=""):
        return self._goi_kem_tep("sendPhoto", "photo", "ma_qr.png", png, "image/png", chat_id=chat_id, caption=chu_thich[:2000])

    @staticmethod
    def _gui_yeu_cau(req, cho):
        try:
            with urllib.request.urlopen(req, timeout=cho) as r:
                kq = json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            try:
                kq = json.loads(e.read().decode("utf-8") or "{}")
            except Exception:  # noqa: BLE001
                kq = {}
            kq.setdefault("ok", False)
            kq.setdefault("error_code", e.code)
        if not kq.get("ok"):
            raise LoiZalo(kq.get("error_code"), kq.get("description") or "")
        return kq.get("result")

    def lay_tin_moi(self, cho_giay=30):
        try:
            kq = self.goi("getUpdates", cho=cho_giay + 15, timeout=str(cho_giay))
        except LoiZalo as e:
            if e.ma == 408:  # hết thời gian chờ mà không có tin mới
                return []
            raise
        if not kq:
            return []
        return kq if isinstance(kq, list) else [kq]

    def gui_chu(self, chat_id, text, parse_mode=None):
        ts = dict(chat_id=chat_id, text=text)
        if parse_mode:
            ts["parse_mode"] = parse_mode
        return self.goi("sendMessage", **ts)

    def dang_soan(self, chat_id):
        self.goi("sendChatAction", cho=10, chat_id=chat_id, action="typing")

    def tai_tep(self, url, toi_da=15 * 1024 * 1024):
        if not str(url).lower().startswith("https://"):
            raise ValueError("đường dẫn tệp không phải https")
        req = urllib.request.Request(url, headers={"User-Agent": "tro-ly-tieu-thuong-demo/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            du_lieu = r.read(toi_da + 1)
            loai = r.headers.get("Content-Type", "") or ""
        if len(du_lieu) > toi_da:
            raise ValueError("tệp ghi âm quá lớn")
        return du_lieu, loai


# ------------------------------------------------------------------ định dạng tin nhắn cho Zalo


def dinh_dang_zalo(txt):
    """Markdown của trợ lý (**đậm**, _nghiêng_, gạch đầu dòng) Zalo hiểu được. Riêng dấu * dùng để che tên, số hợp đồng
    (NGUYEN T*** H***, HDV-2026-0315-***) đổi thành • để Zalo không hiểu nhầm là in đậm/nghiêng."""
    return doi_dau_che(txt)


def lam_mem(txt):
    """Zalo có thể chặn tin chứa “từ ngữ nhạy cảm” (lỗi 423). Câu cảnh báo bảo mật vẫn giữ nghĩa khi đổi từ."""
    for a, b in (("mã OTP hay mã xác thực", "mã xác thực"), ("mã OTP", "mã xác thực"), ("OTP", "mã xác thực"),
                 ("mật khẩu", "thông tin đăng nhập"), ("Mật khẩu", "Thông tin đăng nhập")):
        txt = txt.replace(a, b)
    return txt


def bo_dinh_dang(txt):
    return dinh_dang_zalo(txt).replace("**", "").replace("_", "")


def chia_doan(txt, toi_da=TOI_DA_KY_TU):
    """Cắt tin dài thành nhiều tin ≤ 2000 ký tự, ưu tiên cắt giữa các đoạn."""
    ra, cur = [], ""
    for doan in txt.split("\n\n"):
        while len(doan) > toi_da:
            if cur:
                ra.append(cur)
                cur = ""
            cat = doan.rfind("\n", 0, toi_da + 1)  # cắt ở cuối dòng: sổ doanh thu không bị đứt giữa một con số
            cat = cat if cat > toi_da // 3 else toi_da
            ra.append(doan[:cat])
            doan = doan[cat:].lstrip("\n")
        moi = doan if not cur else cur + "\n\n" + doan
        if len(moi) > toi_da:
            ra.append(cur)
            cur = doan
        else:
            cur = moi
    if cur:
        ra.append(cur)
    return ra or [""]


def them_lua_chon(txt, nut):
    if not nut:
        return txt
    dong = "\n".join(f"{i} – {n['nhan']}" for i, n in enumerate(nut, 1))
    return f"{txt}\n\n👉 Nhắn số để chọn:\n{dong}"


def chuan_lenh(cau):
    t = re.sub(r"[^\w\s]", " ", bo_dau(cau or "")).strip()
    return " ".join(t.split())


def chon_nut(cau, nut_cho):
    """Tin nhắn của khách có phải là chọn một nút đang chờ không (nhắn số, hoặc nhắn đúng chữ của nút)."""
    if not nut_cho:
        return None
    t = chuan_lenh(cau)
    if t.isdigit():
        i = int(t)
        return nut_cho[i - 1] if 1 <= i <= len(nut_cho) else None
    so_tu = len(t.split())
    if so_tu > 6:
        return None
    for nid in nut_cho:
        for k in TU_KHOA_NUT.get(nid, []):
            if " " not in k and so_tu > 2:
                continue
            if re.search(rf"(^| ){k}( |$)", t):
                return nid
    return None


def lenh(cau):
    """Lệnh điều khiển demo trong tin nhắn (vd /batdau, /ho, “đổi hộ”), hoặc None nếu là câu hỏi bình thường."""
    t = chuan_lenh(cau)
    if (cau or "").strip().startswith("/"):
        return LENH_GACH.get(t.split()[0] if t else "")
    return LENH_CHU.get(t)


def chon_ho(cau):
    t = chuan_lenh(cau)
    if t.startswith("ho "):
        t = t[3:]
    if t in ("1", "2", "3"):
        return MA_HO[int(t) - 1]
    for ma, h in [(m, HO_MAU[m]) for m in MA_HO]:
        if t in (ma, bo_dau(h["ten"]), bo_dau(h["ten"].split()[-1]), bo_dau(h["nghe"])):
            return ma
    return None


def danh_sach_ho_trinh_dien():
    """Chỉ cho người trình diễn (lệnh /ho): đổi nhanh hộ mẫu không cần nhập mã."""
    dong = "\n".join(f"/ho {ma} – {h['ten']}, {h['nghe'].lower()}" for ma, h in [(m, HO_MAU[m]) for m in MA_HO])
    return f"Lệnh người trình diễn – đổi nhanh hộ mẫu:\n{dong}"


CHAO_DEMO = ("Chào bạn! Đây là **bản mẫu dự thi AIC 2026** của đội Xì Mi: trợ lý AI của “Ngân hàng A” "
             "(ngân hàng giả định, **dữ liệu 100% giả lập**, không phải ngân hàng thật).\n\n"
             "Để em biết đúng tài khoản của bạn, mình **liên kết Zalo này với tài khoản ngân hàng** trước nha. "
             "Chỉ làm **một lần**, lần sau nhắn là em nhận ra ngay.")
CHAO_DEMO_BTB = ("Chào bạn! Đây là **bản mẫu dự thi AIC 2026** của đội Xì Mi: **trợ lý AI Xì Mi** – một **bên thứ ba**, "
                 "không phải ngân hàng – xem giúp tiền vào ở các ngân hàng bạn cho phép (**dữ liệu 100% giả lập**, tên ngân hàng là giả định).\n\n"
                 "Để bắt đầu, bạn cho em **xem** tài khoản ở **một ngân hàng** (em chỉ xem, **không chuyển tiền được**). "
                 "Đồng ý xong là em nhận ra bạn luôn, lần sau nhắn không cần làm lại.")
# Mỗi ngân hàng một kiểu đồng ý (open_api_gia_lap.KIEU_DONG_Y) – câu tả ngắn cho danh sách chọn
MO_TA_KIEU = {"chuyen_huong": "mở app Ngân hàng {n} rồi bấm Đồng ý", "tren_app": "duyệt yêu cầu ngay trong app Ngân hàng {n}",
              "otp": "Ngân hàng {n} nhắn mã qua tin nhắn, bạn nhắn mã vào đây"}
MENU_NGAN_HANG = ("👉 Nhắn số để chọn ngân hàng:\n" + "\n".join(
    f"{i} – Ngân hàng {nh.upper()} · " + MO_TA_KIEU[KIEU_DONG_Y[nh]].format(n=nh.upper()) for i, nh in enumerate(MA_NH, 1))
    + "\n\n_Nhiều ngân hàng thì nhắn kiểu **1 và 2**, em làm lần lượt từng ngân hàng._"
    + "\n_Giám khảo có phiếu của đội: nhắn **mã trên phiếu** (vd K7M-4QP) để vào thẳng hộ mẫu._")
if ct.TIN_GON:  # tin ngắn cho người bán hàng (người mới đọc xong trong vài giây)
    CHAO_DEMO_BTB = ("Chào bạn! Em là **Xì Mi**, trợ lý AI giúp người bán hàng cộng tiền bán mỗi ngày và giữ sổ thuế.\n"
                     "Em **không phải ngân hàng**, **không chuyển tiền được**. _Bản dự thi AIC 2026._\n\n"
                     "Muốn coi em làm gì trước thì nhắn **xem thử**. Thắc mắc cứ hỏi, ví dụ **có tốn tiền không**.")
    MENU_NGAN_HANG = (f"👉 Bạn chọn một cách, nhắn số:\n**{len(MA_NH) + 1} – Mở sổ ghi luôn**, chưa cần ngân hàng\nHoặc nối ngân hàng, em tự đọc tiền vào:\n"
                      + "\n".join(f"{i} – {ten_nh(nh)}" for i, nh in enumerate(MA_NH, 1))
                      + "\n_Ba ngân hàng này là giả lập cho bản dự thi. Nối nhiều thì nhắn **1 và 2**. Có phiếu của đội thì nhắn mã trên phiếu._")
HOI_SDT = ("👉 **Bước 1/2:** nhắn **số điện thoại** bạn đã đăng ký với Ngân hàng A.\n\n"
           "_Bản demo: dùng số điện thoại trên phiếu đội Xì Mi phát, hoặc trong tab “App Ngân hàng A” trên web._")
CACH_DUNG = "_Nhắn **menu** để xem việc em làm được, nhắn **hủy liên kết** để gỡ Zalo này khỏi tài khoản._"
TU_DONG_Y_HUY = {"1", "huy", "huy di", "dong y", "co", "ok", "oke", "xac nhan", "huy lien ket"}
TU_GIU_LIEN_KET = {"2", "khong", "ko", "giu", "giu lai", "thoi", "khong huy"}


def _hoi_ma_goc(sdt):
    return (f"👉 **Bước 2/2:** nhắn **mã liên kết trợ lý** (6 ký tự gồm chữ và số, vd K7M-4QP) ngân hàng cấp cho số {lk.che_sdt(sdt)}.\n"
            "Mã này xem trong app Ngân hàng A, mục **Trợ lý trên Zalo**. Lỡ nhập sai số thì nhắn lại số điện thoại.\n\n"
            "🔒 Em chỉ hỏi mã liên kết này **một lần** lúc liên kết. Em không bao giờ hỏi mật khẩu "
            "hay mã giao dịch chuyển tiền, ai hỏi những thứ đó là lừa đảo.")


def hoi_ma(sdt):
    return _hoi_ma_goc(sdt) + ("\n\nKhông có mã thì nhắn **mở sổ**, em ghi sổ được liền, không cần số điện thoại." if ct.TIN_GON else "")


def bao_da_lien_ket(ma, sdt):
    h = lk.HO_LIEN_KET[ma]
    return (f"✅ Đã liên kết Zalo này với tài khoản kinh doanh của **{lk.che_ten_chu(h['chu_tk']).replace('*', '•')}** – SĐT {lk.che_sdt(sdt)}.\n"
            f"Từ giờ {HO_MAU[ma]['goi']} nhắn là em biết ngay, không cần nhập lại. Muốn gỡ thì nhắn **hủy liên kết**.")


def moi_hoi_thu(ma):
    G = viet_hoa(HO_MAU[ma]["goi"])
    return (f"{G} thử hỏi em một câu nha, ví dụ: _{CAU_GOI_Y[ma][0]}_\n"
            "Gõ hoặc bấm **micro trên bàn phím Zalo** rồi nói cũng được.")


def moi_tong_ket(ma):
    g = HO_MAU[ma]["goi"]
    if ct.TIN_GON:
        return f"—\n🌙 Mỗi tối 18 giờ em nhắc {g} **chốt sổ** nha?"
    return f"—\n🌙 {viet_hoa(g)} có muốn mỗi tối từ 18 giờ em nhắn **tổng kết tiền vào trong ngày** không?"


NUT_MOI_TONG_KET = [dict(id="bat_tong_ket", nhan="Có, nhắn mỗi tối"), dict(id="khong_tong_ket", nhan="Không cần")]


def tim_url_anh(msg):
    """Đường dẫn ảnh trong tin Zalo Bot (tài liệu chưa nói rõ tên trường nên dò các tên thường gặp; chỉ nhận https)."""
    for k in ("photo_url", "photo", "image_url", "image", "url", "thumb_url", "thumbnail"):
        v = msg.get(k)
        if isinstance(v, str) and v.lower().startswith("https://"):
            return v
        if isinstance(v, list) and v and isinstance(v[-1], dict):
            u = v[-1].get("url") or v[-1].get("file_url")
            if isinstance(u, str) and u.lower().startswith("https://"):
                return u
    for a in msg.get("attachments") or []:
        if isinstance(a, dict):
            pl = a.get("payload") if isinstance(a.get("payload"), dict) else {}
            u = a.get("url") or pl.get("url")
            if isinstance(u, str) and u.lower().startswith("https://"):
                return u
    return None


def mime_tin_thoai(loai, url):
    loai = (loai or "").split(";")[0].strip().lower()
    if loai.startswith("audio/"):
        return loai
    duoi = url.split("?")[0].lower().rsplit(".", 1)[-1]
    return {"mp3": "audio/mp3", "wav": "audio/wav", "ogg": "audio/ogg", "m4a": "audio/mp4", "mp4": "audio/mp4",
            "amr": "audio/amr", "webm": "audio/webm"}.get(duoi, "audio/aac")  # tin thoại Zalo thường là AAC


# ------------------------------------------------------------------ kênh Zalo
class KenhZalo(ThemMoi):
    def __init__(self, api, ai=None, dung_ai=True, dong_ho=None, ngay_co_dinh=None, gio_co_dinh=None,
                 thu_muc=THU_MUC_DL, ghi_tep=True, khoa_lien_ket=None, dong_ho_epoch=None, cho_phep_ma_phieu=True,
                 may_chu=None, che_do=None, tk_that=None):
        self.api = api
        # Tài khoản THẬT của người thử (XI_MI_TK_THAT trong secrets.toml, vd "ACB 123456789 NGUYEN VAN A"): mã QR đòi nợ dùng tài
        # khoản này để quét thử bằng app ngân hàng thật. Không có → tài khoản ngân hàng giả lập (mã chỉ để xem).
        self.tk_that = ma_qr.doc_tk_that(tk_that if tk_that is not None else os.environ.get("XI_MI_TK_THAT"))
        self.ai = ai
        self.dung_ai = bool(ai) and dung_ai
        self.dong_ho = dong_ho or (lambda: datetime.now(TZ).replace(tzinfo=None))
        self.ngay_co_dinh, self.gio_co_dinh = ngay_co_dinh, gio_co_dinh
        self.thu_muc, self.ghi_tep = thu_muc, ghi_tep
        self.bo_loc, self.kho = BoLocDauVao(), KhoDieuKhoan()
        self._cum, self._khoa_cum = {}, threading.Lock()
        self.phien = {}  # chat_id -> dict(ho, tt, nut_cho, lan_cuoi, lk, ...)
        # liên kết SĐT + mã (lien_ket.py): khóa bí mật chung với web, đồng hồ thật (giây) để tính mã theo giờ
        self.khoa_lien_ket = khoa_lien_ket
        self.dong_ho_epoch = dong_ho_epoch or time.time
        self.cho_phep_ma_phieu = cho_phep_ma_phieu
        self.ma_da_dung = set()  # (hộ, khung 5 phút) của mã theo giờ đã dùng → mỗi mã chỉ dùng một lần
        self.sai_theo_sdt = {}  # sdt -> [số lần sai, khóa đến] (chặn dò mã bằng nhiều tài khoản Zalo)
        self._khoa, self._khoa_chung = {}, threading.Lock()
        self._dang_soan = {}  # chat_id -> Event: đang xử lý tin của máy này (để gửi lại dấu "đang soạn")
        self.da_nhan = []  # message_id đã xử lý (chống xử lý trùng)
        self._ngay_don = None
        self._tep_giu = {}  # ảnh, tệp đã tải sẵn trong lúc chờ người mới mở sổ
        if ghi_tep:
            os.makedirs(thu_muc, exist_ok=True)
        # máy chủ ngân hàng giả lập: liên kết, mã app cấp, mốc demo (dùng chung với App Ngân hàng A)
        self.may_chu = may_chu or MayChu(thu_muc if ghi_tep else None)
        # bên thứ ba: Open API giả lập của 3 ngân hàng + kho token phía Xì Mi (cùng tệp máy chủ giả lập với app ngân hàng)
        self.che_do = che_do or CHE_DO_MAC_DINH
        self.btb = self.che_do == "ben_thu_ba"
        self.api_nh = self.kn = None
        if self.btb:
            self.api_nh = OpenApiGiaLap(self.may_chu, self._nguon_gd, dong_ho_epoch=self.dong_ho_epoch)
            self.kn = KetNoiNganHang(self.api_nh, self.may_chu, dong_ho_epoch=self.dong_ho_epoch)
        self.so = SoXiMi(self.may_chu, self.dong_ho_epoch)  # tiền mặt, cài đặt, lượt AI, cờ tin chủ động (phía Xì Mi)
        self.bat_dau_lai_demo()
        if self.btb:
            self.kn.nap_mac_dinh()  # chỉ đặt kết nối mẫu cho hộ chưa có kết nối nào (bật lại bot vẫn giữ kết nối cũ)  # mốc dàn dựng kịch bản chị Lan (ghi cả vào máy chủ để app hiện đúng giao dịch)
            self.nap_ho_moi()  # các sổ khách tự mở (ho_moi.py)
        for chat_id, ma in self.may_chu.tat_ca_lien_ket().items():
            if ma in HO_MAU:
                self.phien[chat_id] = self._phien_moi(ma)
                self._nho_nhac(chat_id, self.phien[chat_id])
                self.phien[chat_id]["tuong_tac"] = self.so.tuong_tac(chat_id)

    # ---------- đồng hồ, dữ liệu
    def gio(self):
        thuc = self.dong_ho()
        d = self.ngay_co_dinh or thuc.date()
        if self.gio_co_dinh:
            return datetime.combine(d, self.gio_co_dinh)
        return max(datetime.combine(d, thuc.time()), datetime.combine(d, GIO_SOM_NHAT))

    def bat_dau_lai_demo(self):
        self.moc = self.gio()
        try:
            self.may_chu.ghi_moc(self.moc, self.ngay_co_dinh, self.gio_co_dinh)
        except Exception as e:  # noqa: BLE001 – máy chủ giả lập lỗi thì app chỉ lệch giao dịch, bot vẫn chạy
            print(f"Không ghi được mốc demo vào máy chủ giả lập: {e}", flush=True)

    def mo_hinh_cum(self, d: date):
        with self._khoa_cum:
            if d not in self._cum:
                ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(d), d)
                self._cum = {d: MoHinhCum(ft, nh)}
            return self._cum[d]

    def _nguon_gd(self, den):
        """Giao dịch "ở phía các ngân hàng" tới thời điểm den (dữ liệu giả lập cũ, cùng mốc dàn dựng demo)."""
        return sinh_giao_dich(CauHinhDemo(den.date(), den.time(), moc_dan_dung=self.moc))

    def tro_ly(self, now, ma=None, khong_doc=False):
        """Trợ lý cho một lượt. Bên thứ ba: dữ liệu gom qua Open API từ các ngân hàng hộ `ma` cho phép (ma=None: mọi hộ)."""
        if self.btb:
            gd = self.kn.giao_dich([] if khong_doc else [ma] if ma else MA_HO, now)
        else:
            gd = sinh_giao_dich(CauHinhDemo(now.date(), now.time(), moc_dan_dung=self.moc))
        return TroLy(gd, self.mo_hinh_cum(now.date()), self.bo_loc, self.kho, ai=self.ai if self.dung_ai else None,
                     so_no=self.may_chu,  # sổ nợ khách lưu ở máy chủ giả lập: bật lại bot vẫn còn, app ngân hàng xem được
                     che_do=self.che_do, ket_noi=self.kn.mo_ta_ket_noi if self.btb else None,
                     ghi_tay=self.so.ghi_tay if self.btb else None,
                     so_xm=self.so if self.btb else None, gan_nhan=self.kn.gan_nhan if self.btb else None,
                     tk_qr=self._tk_qr if self.btb else None)

    def _tk_qr(self, ma):
        """Tài khoản nhận tiền cho mã QR đòi nợ: tài khoản thật của người thử (nếu khai) hoặc tài khoản CHÍNH (không phải số phụ
        tiền hàng – trả nợ không phải bán mới) ở ngân hàng đầu tiên đang kết nối."""
        if self.tk_that:
            return dict(self.tk_that, gia_lap=False)
        try:
            ds = self.kn.so_phu(ma)
        except Exception:  # noqa: BLE001
            ds = []
        for x in ds:
            bin_nh = ma_qr.BIN_GIA_LAP.get(x["nh"])
            if bin_nh and str(x.get("stk") or "").isdigit():
                return dict(bin=bin_nh, stk=str(x["stk"]), ten=bo_dau(ten_chu_tk(ma)).upper(), ten_nh=x["ten"], gia_lap=True)
        return None

    # ---------- phiên trò chuyện
    def _phien_moi(self, ma=None):
        # lk: bước liên kết khi chưa có hộ (None = chưa chào; {"buoc": "sdt"} hoặc {"buoc": "ma", "sdt": ...})
        # kn: bước kết nối ngân hàng đang dở – dict(nh, buoc 'sdt' | 'stk' | 'otp' | 'cho', …) (kiểu của từng ngân hàng)
        return dict(ho=ma, tt=trang_thai_moi(), nut_cho=[], lan_cuoi=None, da_moi_tk=False, lk=None, cho_huy_lk=False,
                    sai=0, khoa_den=None, cho_nh=None, cho_thu_hoi=None, kn=None,
                    muon_ghi_anh=None, cho_sk=None,  # cho_sk: file sao kê đã đọc, chờ chủ hộ xác nhận ghi  # lúc (epoch) khách nhắn "ghi …" khi chưa có ảnh chờ xác nhận: ảnh tới trong 3 phút thì ghi luôn
                    hang_nh=None,  # chọn nhiều ngân hàng một lúc: dict(dang=ngân hàng đang làm, con=[các ngân hàng làm sau])
                    tuong_tac=None,  # lúc (epoch) máy này nhắn lần cuối – quy định tin chủ động 48 giờ / 7 ngày của Zalo OA
                    gop_tien=None,  # khách im quá 48 giờ: báo tiền vào được gộp, gửi 1 tin/ngày
                    cho_tach=None, cho_sua=None, cho_quen=None, cho_anh=None,  # câu hỏi đang dở: /batdau, đổi hộ thì bỏ hết
                    chot=None, cho_so=None, cho_ten_sk=None, cho_go=False, cho_goi_lai=False, chu_de=None, cho_ghi=None,  # them_26_12.py
                    cho_trung=None, cho_nganh=False, cho_sua_so=None, gio_nhac=None, ds_ghi=None,  # ho_moi.py
                    het_luot_ai=None)  # ngày đã báo "hết lượt hỏi AI" (chỉ báo một lần mỗi ngày)

    def _duong_dan(self, ten):
        return os.path.join(self.thu_muc, ten)

    def _ghi_nhat_ky(self, chat_id, ho, vao, r, ms):
        if not self.ghi_tep:
            return
        dong = dict(luc=self.dong_ho().strftime("%d/%m/%Y %H:%M:%S"), may=hashlib.sha1(chat_id.encode()).hexdigest()[:6],
                    ho=ho, vao=vao, ra=r.get("tra_loi", ""), nguon_y_dinh=r.get("nguon_y_dinh", ""),
                    kiem_tra=r.get("kiem_tra"), ms=ms, vet=r.get("vet", []))
        if not NHAT_KY_DAY_DU:  # chỉ che phần định danh; số tiền, giờ, hàm đã gọi, thời gian xử lý giữ nguyên để còn sửa lỗi
            dong = dict(json.loads(json.dumps(dong, ensure_ascii=False, default=str)))
            dong.update(vao=che_cho_nhat_ky(dong["vao"]), ra=che_cho_nhat_ky(dong["ra"]), vet=che_cho_nhat_ky(dong["vet"]))
        with self._khoa_chung:
            with open(self._duong_dan("nhat_ky.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(dong, ensure_ascii=False, default=str) + "\n")

    def don_nhat_ky(self, so_ngay=None):
        """Xóa các dòng nhật ký trò chuyện cũ hơn `so_ngay` (mặc định NGAY_GIU_NHAT_KY). Trả số dòng đã xóa."""
        if not self.ghi_tep:
            return 0
        duong = self._duong_dan("nhat_ky.jsonl")
        moc = self.dong_ho() - timedelta(days=so_ngay or NGAY_GIU_NHAT_KY)
        with self._khoa_chung:
            if not os.path.exists(duong):
                return 0
            with open(duong, encoding="utf-8") as f:
                dong = f.readlines()
            giu = []
            for x in dong:
                try:
                    luc = datetime.strptime(json.loads(x)["luc"], "%d/%m/%Y %H:%M:%S")
                except Exception:  # noqa: BLE001 – dòng lạ thì giữ, không đoán
                    giu.append(x)
                    continue
                if luc >= moc:
                    giu.append(x)
            if len(giu) == len(dong):
                return 0
            tam = duong + ".tmp"
            with open(tam, "w", encoding="utf-8") as f:
                f.writelines(giu)
            os.replace(tam, duong)
        self._ngay_don = self.dong_ho().date()
        return len(dong) - len(giu)

    def _khoa_may(self, chat_id):
        with self._khoa_chung:
            return self._khoa.setdefault(chat_id, threading.Lock())

    # ---------- gửi tin
    def gui(self, chat_id, txt):
        xong = self._dang_soan.get(chat_id)
        if xong is not None:
            xong.set()  # sắp có tin trả lời → thôi gửi lại dấu "đang soạn"
        for doan in chia_doan(dinh_dang_zalo(txt)):
            try:
                self.api.gui_chu(chat_id, doan, parse_mode="markdown")
            except LoiZalo as e:
                if e.ma == 423:  # Zalo chặn vì "từ ngữ nhạy cảm" (vd. câu cảnh báo có chữ OTP) → đổi từ rồi gửi lại
                    try:
                        self.api.gui_chu(chat_id, lam_mem(doan), parse_mode="markdown")
                    except LoiZalo:
                        self.api.gui_chu(chat_id, ("⚠️ Em" if self.btb and ct.TIN_GON else "⚠️ Ngân hàng A") + " không bao giờ hỏi thông tin bảo mật qua Zalo. "
                                                  "Ai hỏi những thông tin đó là lừa đảo, đừng cung cấp nha.")
                elif e.ma in (400, None):  # định dạng không hợp lệ → gửi chữ thường
                    self.api.gui_chu(chat_id, bo_dinh_dang(doan))
                else:
                    raise

    def gui_thuong(self, chat_id, txt):
        """Gửi chữ thường, KHÔNG định dạng: dùng cho đường dẫn (dấu gạch dưới trong đường dẫn bị hiểu thành chữ nghiêng nếu gửi
        kiểu markdown, làm hỏng đường dẫn)."""
        self.api.gui_chu(chat_id, txt)

    def gui_ket_qua(self, chat_id, p, r, vao, ms_them=0, mo_dau="", chu_dong=False):
        nut = r.get("nut") or []
        if nut or not chu_dong:  # tin chủ động không nút thì không xóa lựa chọn khách đang dở
            p["nut_cho"] = [n["id"] for n in nut]
        if nut:  # có lựa chọn mới → thôi các câu hỏi sửa/quên/ảnh đang dở (nhắn số là chọn nút mới)
            p["cho_sua"] = p["cho_quen"] = p["cho_anh"] = None
        if self.btb and ct.TIN_GON:  # Xì Mi là bên thứ ba: không bảo khách mở "app Ngân hàng A" hay gọi tổng đài của một ngân hàng
            r = dict(r, tra_loi=doi_giong(r["tra_loi"]))
        thieu = self._thieu_nh(p.get("ho")) if self.btb and ct.TIN_GON and not chu_dong and "đồng" in r["tra_loi"] else ""
        self.gui(chat_id, mo_dau + them_lua_chon(r["tra_loi"] + (f"\n\n{thieu}" if thieu else ""), nut))
        for tin in r.get("tin_rieng") or []:  # tin soạn sẵn để chủ hộ chuyển tiếp (tin đòi nợ): gửi riêng một bong bóng
            self.gui(chat_id, tin)
        if r.get("anh"):
            self._gui_anh_thu_lan_luot(chat_id, r["anh"])
        ms = int(r.get("thoi_gian_ms", 0)) + ms_them
        self._ghi_nhat_ky(chat_id, p["ho"], vao, r, ms)
        yd = ",".join(y.get("loai", "") for y in r.get("y_dinh") or []) or "-"
        kt = r.get("kiem_tra") or {}
        cp = getattr(self.ai, "chi_phi", None) if self.dung_ai else None
        tien = f", Claude hôm nay ~{cp.get('usd_ngay', 0):.4f} USD" if cp else ""
        print(f"[{self.dong_ho():%H:%M:%S}] {hashlib.sha1(chat_id.encode()).hexdigest()[:6]} {p['ho']}: {vao[:50]!r} → {yd} "
              f"({ms} ms, {r.get('nguon_y_dinh', '')[:40]}, số khớp nguồn: {kt.get('so_lieu_khop_nguon', '-')}{tien})", flush=True)

    def _gui_anh_thu_lan_luot(self, chat_id, anh):
        """Gửi ảnh qua sendPhoto, thử lần lượt các đường dẫn (dịch vụ đầu lỗi thì dịch vụ sau); hỏng hết thì gửi câu dự phòng
        (không gửi đường dẫn – Xì Mi chỉ gửi đường dẫn khi khách nhắn “kết nối ngân hàng”). Trả True nếu gửi được ảnh."""
        if anh.get("chuoi") and hasattr(self.api, "gui_anh_tep"):  # tự vẽ mã trên máy rồi gửi thẳng tệp: không nhờ trang tạo QR bên ngoài
            try:
                png = ma_qr.png_ma_qr(anh["chuoi"], ["QUÉT ĐỂ TRẢ TIỀN"], [anh.get("chu_thich") or ""])
                if png:
                    self.api.gui_anh_tep(chat_id, png, anh.get("chu_thich") or "")
                    return True
            except Exception as e:  # noqa: BLE001
                print(f"[{self.dong_ho():%H:%M:%S}] Chưa gửi thẳng được ảnh mã QR: {str(e)[:120]}", flush=True)
        if hasattr(self.api, "gui_anh"):
            for url in anh.get("urls") or []:
                try:
                    self.api.gui_anh(chat_id, url, anh.get("chu_thich") or "")
                    return True
                except Exception as e:  # noqa: BLE001 – Zalo không tải được ảnh: thử dịch vụ sau
                    print(f"[{self.dong_ho():%H:%M:%S}] Zalo chưa gửi được ảnh từ {urlsplit(url).netloc}: {str(e)[:120]}", flush=True)
        if anh.get("du_phong"):
            self.gui(chat_id, anh["du_phong"])
        return False

    def chao_ho(self, chat_id, p, now):
        """Làm quen (quy trình đã chốt): chào, báo là AI + "3 không", mời hỏi thử MỘT câu; cài đặt để sau câu trả lời đầu."""
        ma = p["ho"]
        noi_lai = ""
        if self.btb and self._la_so_rieng(ma):
            g0 = HO_MAU[ma]["goi"]
            self.gui(chat_id, f"Chào {g0} {HO_MAU[ma]['ten'].split()[-1]}! Em đang giữ sổ **{ten_quay(ma)}**.\nCuối ngày {g0} nhắn **chốt**. Nhắn **menu** để xem việc khác.")
            p["lan_cuoi"] = now
            return
        if self.btb and not self.kn.ket_noi(ma) and not self.kn.dang_cho(ma):
            # Hộ MẪU dùng chung cho mọi giám khảo: một người hủy liên kết máy cuối (xóa dữ liệu, thu hồi mọi vé) hay thu hồi
            # hết ngân hàng thì người sau vào không còn gì để thử. Bản demo nối lại kết nối mẫu; dữ liệu cũ của hộ vẫn đã xóa.
            self.kn.nap_mac_dinh({ma: KET_NOI_MAC_DINH[ma]})
            noi_lai = ("_(Bản demo: hộ mẫu dùng chung cho giám khảo, nên em nối lại sẵn "
                       + ", ".join(ten_nh(x) for x in KET_NOI_MAC_DINH[ma]) + " như kịch bản.)_\n\n")
        tl = self.tro_ly(now, ma)
        them = ""
        if self.btb:
            ds = tl.ten_ngan_hang_xem(ma)
            them = noi_lai + ("🏦 Em đang được xem tiền vào ở: **" + ", ".join(ds) + "**. Muốn thêm ngân hàng thì nhắn **kết nối ngân hàng**.\n\n"
                    if ds else "🏦 Mình chưa cho em xem ngân hàng nào. Nhắn **kết nối ngân hàng** để bắt đầu nha.\n\n")
        if self.btb and ct.TIN_GON:
            g0 = HO_MAU[ma]["goi"]
            self.gui(chat_id, f"Chào {g0} {HO_MAU[ma]['ten'].split()[-1]}! Em là **trợ lý AI Xì Mi**, **không phải ngân hàng**: chỉ xem tiền vào, không chuyển tiền được.\n\n"
                              f"{noi_lai}" + (f"🏦 Em đang xem: **{', '.join(ds)}**.\n" if ds else "🏦 Chưa có ngân hàng nào. Nhắn **kết nối ngân hàng** để bắt đầu.\n")
                              + f"\nCuối ngày {g0} nhắn **chốt**, em cộng tiền bán giúp. Nhắn **menu** để xem việc khác.")
        else:
            self.gui(chat_id, f"{tl.loi_chao(ma)}\n\n{them}{moi_hoi_thu(ma)}\n\n{CACH_DUNG}")
        p["lan_cuoi"] = now
        gy = tl.goi_y_chu_dong(ma, now, p["tt"])  # gợi ý đúng lúc (cô Hoa trước Tết), tối đa 2 lần/tháng
        if gy:
            self.gui_ket_qua(chat_id, p, gy, "(trợ lý chủ động gửi gợi ý)")

    # ---------- xử lý một sự kiện từ Zalo
    def xu_ly_su_kien(self, sk):
        msg = sk.get("message") or {}
        ten_sk = sk.get("event_name") or ""
        nguoi = msg.get("from") or {}
        chat = msg.get("chat") or {}
        chat_id = str(chat.get("id") or nguoi.get("id") or "")
        if not chat_id or nguoi.get("is_bot"):
            return
        if (chat.get("chat_type") or "PRIVATE") != "PRIVATE":
            return  # bản mẫu chỉ trò chuyện 1-1
        mid = msg.get("message_id")
        with self._khoa_chung:
            if mid and mid in self.da_nhan:
                return
            if mid:
                self.da_nhan = (self.da_nhan + [mid])[-500:]
        with self._khoa_may(chat_id):
            xong = self._giu_dang_soan(chat_id)
            try:
                self._xu_ly_mot_tin(chat_id, msg, ten_sk)
            finally:
                self._het_dang_soan(chat_id, xong)

    # ---------- "đang soạn tin…": trả lời có AI mất vài giây → giữ dấu đang soạn tới khi gửi được câu trả lời
    def _giu_dang_soan(self, chat_id):
        xong = threading.Event()
        with self._khoa_chung:
            self._dang_soan[chat_id] = xong
        try:
            self.api.dang_soan(chat_id)
        except Exception:  # noqa: BLE001
            return xong

        def giu():
            for _ in range(GIU_DANG_SOAN_TOI_DA):
                if xong.wait(GIU_DANG_SOAN_GIAY):
                    return
                try:
                    self.api.dang_soan(chat_id)
                except Exception:  # noqa: BLE001
                    return
        threading.Thread(target=giu, daemon=True, name="dang-soan").start()
        return xong

    def _het_dang_soan(self, chat_id, xong):
        xong.set()
        with self._khoa_chung:
            if self._dang_soan.get(chat_id) is xong:
                del self._dang_soan[chat_id]

    def _xu_ly_mot_tin(self, chat_id, msg, ten_sk):
        now = self.gio()
        p = self.phien.setdefault(chat_id, self._phien_moi())
        p["tuong_tac"] = self.dong_ho_epoch()
        self.so.dat_may(ma_may(chat_id))
        try:
            self.so.cham(chat_id, p["tuong_tac"])
        except Exception as e:  # noqa: BLE001 – ghi lỗi không được chặn khách
            print(f"Không ghi được lần nhắn cuối: {e}", flush=True)
        if self._da_bi_huy_tu_app(chat_id, p):
            return
        try:
            url_anh = tim_url_anh(msg)
            if msg.get("text") and ("text" in ten_sk or not ten_sk):
                self._xu_ly_chu(chat_id, p, str(msg["text"]), now)
            elif "file" in ten_sk or msg.get("file_url") or msg.get("file_name"):  # tin dạng tệp (Zalo: message.file.received)
                self._xu_ly_tep(chat_id, p, msg, now, ten_sk)
            elif msg.get("voice_url"):
                self._xu_ly_thoai(chat_id, p, msg["voice_url"], now)
            elif url_anh or "image" in ten_sk or "photo" in ten_sk:
                self._xu_ly_anh(chat_id, p, url_anh, now, ten_sk, msg)
            elif "unsupported" in ten_sk:
                print(f"[{self.dong_ho():%H:%M:%S}] tin không đọc được (tài khoản thuộc nhóm đặc biệt của Zalo)", flush=True)
            else:
                print(f"[{self.dong_ho():%H:%M:%S}] tin loại lạ (sự kiện {ten_sk}; các trường: {sorted(msg.keys())})", flush=True)
                self.gui(chat_id, "Dạ em đọc được **tin chữ**, **tin thoại**, **ảnh bill / ảnh lịch sử giao dịch** và **file sao kê Excel**. "
                                  "Nhắn **menu** để xem việc em làm được nha.")
            self._luu_nhac(chat_id, p)
        except Exception as e:  # noqa: BLE001 – không để khách nhận im lặng
            traceback.print_exc()
            g = HO_MAU[p["ho"]]["goi"] if p.get("ho") else "bạn"
            try:
                self.gui(chat_id, f"Dạ em đang gặp trục trặc nhỏ, {g} nhắn lại giúp em hoặc nhắn “gặp nhân viên” nha.")
            except Exception:  # noqa: BLE001
                pass
            self._ghi_nhat_ky(chat_id, p.get("ho"), str(msg.get("text") or "(tin thoại)"),
                              dict(tra_loi="(lỗi)", vet=[("Lỗi", f"{type(e).__name__}: {str(e)[:200]}")]), 0)

    # ---------- liên kết Zalo ↔ tài khoản (số điện thoại + mã liên kết trợ lý)
    def _da_bi_huy_tu_app(self, chat_id, p):
        """Khách bấm “hủy liên kết” trong App Ngân hàng A (vd mất điện thoại) → máy chủ không còn liên kết này.
        Báo khách, đưa máy về chưa liên kết. Trả True nếu vừa xử lý xong (không xử lý tin nhắn này nữa)."""
        if not p.get("ho"):
            return False
        try:
            ho_mc = self.may_chu.ho_cua(chat_id)
        except Exception as e:  # noqa: BLE001 – máy chủ giả lập lỗi: giữ nguyên, không chặn khách
            print(f"Không đọc được máy chủ giả lập: {e}", flush=True)
            return False
        if ho_mc == p["ho"]:
            self._cham(chat_id)
            return False
        if ho_mc:  # liên kết đổi sang hộ khác (vd người trình diễn dùng /ho ở bot khác) → theo máy chủ
            p.update(self._phien_moi(ho_mc))
            return False
        p.update(self._phien_moi(None))
        p["lk"] = {"buoc": "chon_nh" if self.btb else "sdt"}
        if self.btb and ct.TIN_GON:
            self.gui(chat_id, "🔒 Zalo này **không còn coi được sổ** nữa: chủ quán đã gỡ, hoặc đã hủy trong app ngân hàng.\n\n" + MENU_NGAN_HANG)
            return True
        self.gui(chat_id, "🔒 Liên kết Zalo này với tài khoản ngân hàng **đã bị hủy từ app Ngân hàng A**, nên em không "
                          "trả lời thông tin tài khoản nữa.\n\nNếu chính bạn vừa hủy thì không cần làm gì thêm. Muốn dùng lại thì "
                          "liên kết lại nha.\n\n" + (MENU_NGAN_HANG if self.btb else HOI_SDT))
        return True

    def _cham(self, chat_id):
        """Báo máy chủ máy Zalo này vừa hoạt động (app hiện "hoạt động lần cuối"). Lỗi thì bỏ qua, không chặn khách."""
        try:
            self.may_chu.cham(chat_id)
        except Exception as e:  # noqa: BLE001
            print(f"Không ghi được hoạt động lên máy chủ giả lập: {e}", flush=True)

    def _bao_lien_ket_sai(self, chat_id, sdt, kq, bi_khoa):
        """Ghi vào nhật ký bảo mật của chủ số điện thoại: có máy Zalo nhập mã sai / bị khóa (app hiện ở “Hoạt động gần đây”).
        Khách trên Zalo vẫn chỉ nhận câu “số hoặc mã chưa đúng” – không lộ số nào đã đăng ký."""
        ho = lk.tim_ho(sdt)
        if not ho:
            return
        may = ma_may(chat_id)
        if bi_khoa:
            loai, mo_ta = "khoa_lien_ket", f"Zalo •••{may} nhập sai nhiều lần → tạm khóa liên kết 10 phút"
        else:
            loai = "lien_ket_sai"
            mo_ta = f"Zalo •••{may} " + {"het_han": "nhắn mã liên kết đã hết hạn",
                                          "da_dung": "nhắn mã liên kết đã dùng rồi"}.get(kq, "nhập mã liên kết chưa đúng")
        try:
            self.may_chu.ghi_su_kien(ho, loai, mo_ta, chat_id)
        except Exception as e:  # noqa: BLE001
            print(f"Không ghi được nhật ký bảo mật: {e}", flush=True)

    def _moi_lien_ket(self, chat_id, p, nhac_lai=""):
        """Chưa liên kết: chào (lần đầu) rồi hỏi số điện thoại, hoặc nhắc lại bước đang dở."""
        lkp = p.get("lk")
        if lkp and lkp.get("buoc") == "ma":
            self.gui(chat_id, (nhac_lai + "\n\n" if nhac_lai else "") + hoi_ma(lkp["sdt"]))
            return
        dau = nhac_lai if lkp else (CHAO_DEMO_BTB if self.btb else CHAO_DEMO) + ("\n\n" + nhac_lai if nhac_lai else "")
        if self.btb:  # bên thứ ba: không liên kết bằng mã nữa – chọn một ngân hàng, đồng ý theo kiểu của ngân hàng đó
            p["lk"], p["kn"] = {"buoc": "chon_nh"}, None
            ve = self._ve_so(chat_id) if ct.TIN_GON else None
            self.gui(chat_id, (dau + "\n\n" if dau else "") + MENU_NGAN_HANG + (f"\nNhắn **về sổ của tôi** để mở lại sổ **{ten_quay(ve)}**." if ve else ""))
            return
        p["lk"] = {"buoc": "sdt"}
        self.gui(chat_id, (dau + "\n\n" if dau else "") + HOI_SDT)

    def _dang_khoa(self, p, sdt=None):
        """Thời điểm hết khóa nếu máy này (hoặc số điện thoại này) đang bị khóa vì nhập sai nhiều lần."""
        bay_gio = self.dong_ho()
        moc = [x for x in (p.get("khoa_den"), (self.sai_theo_sdt.get(sdt) or [0, None])[1]) if x and x > bay_gio]
        return max(moc) if moc else None

    def _ghi_sai(self, p, sdt):
        """Đếm sai theo máy (tài khoản Zalo) VÀ theo số điện thoại; trả số lần thử còn lại (0 = vừa bị khóa)."""
        bay_gio = self.dong_ho()
        p["sai"] = p.get("sai", 0) + 1
        dem = self.sai_theo_sdt.setdefault(sdt, [0, None])
        dem[0] += 1
        con = lk.SO_LAN_SAI_TOI_DA - max(p["sai"], dem[0])
        if p["sai"] >= lk.SO_LAN_SAI_TOI_DA:
            p["khoa_den"], p["sai"] = bay_gio + lk.THOI_GIAN_KHOA, 0
        if dem[0] >= lk.SO_LAN_SAI_TOI_DA:
            dem[:] = [0, bay_gio + lk.THOI_GIAN_KHOA]
        return max(con, 0)

    def _bao_khoa(self, chat_id, den):
        self.gui(chat_id, f"⛔ Nhập sai quá {lk.SO_LAN_SAI_TOI_DA} lần nên em **tạm khóa liên kết** đến **{den:%H:%M}**. "
                          f"Nếu không phải bạn đang tự liên kết, gọi ngay tổng đài {dv.TONG_DAI}.")

    def _buoc_lien_ket(self, chat_id, p, cau, now):
        lkp = p.get("lk")
        sdt, con_lai = lk.chuan_sdt(cau)
        if lkp is None and not sdt:  # tin đầu tiên của máy mới (vd “xin chào”)
            self._moi_lien_ket(chat_id, p)
            return
        den = self._dang_khoa(p, sdt or (lkp or {}).get("sdt"))
        if den:
            self._bao_khoa(chat_id, den)
            return
        if sdt:  # nhắn số điện thoại (ở bước nào cũng được: nhập lại số khi lỡ sai)
            p["lk"] = {"buoc": "ma", "sdt": sdt}
            ma_so = lk.tach_ma(con_lai)
            if not ma_so:  # chỉ có số điện thoại → hỏi mã
                self.gui(chat_id, hoi_ma(sdt))
                return
            self._kiem_ma(chat_id, p, sdt, ma_so, now)  # gửi cả số điện thoại lẫn mã trong một tin
            return
        if lkp["buoc"] == "sdt":
            self.gui(chat_id, "Dạ em chưa thấy **số điện thoại** trong tin (10 số, vd 0900 000 001). "
                              "Mình cần liên kết tài khoản trước thì em mới trả lời được câu hỏi nha.\n\n" + HOI_SDT)
            return
        ma_so = lk.tach_ma(cau)
        if not ma_so:
            self.gui(chat_id, "Dạ em cần **mã liên kết** (6 ký tự gồm chữ và số, vd K7M-4QP) để hoàn tất liên kết, xong là em trả lời được ngay. "
                              f"Số điện thoại đang dùng: {lk.che_sdt(lkp['sdt'])} (nhắn số khác nếu lỡ nhập sai).")
            return
        self._kiem_ma(chat_id, p, lkp["sdt"], ma_so, now)

    def _kiem_ma(self, chat_id, p, sdt, ma_so, now):
        kq, ma, mot_lan = lk.xac_minh(sdt, ma_so, khoa=self.khoa_lien_ket, epoch=self.dong_ho_epoch(),
                                      da_dung=self.ma_da_dung, cho_phep_phieu=self.cho_phep_ma_phieu,
                                      may_chu=self.may_chu, chat_id=chat_id)
        print(f"[{self.dong_ho():%H:%M:%S}] {hashlib.sha1(chat_id.encode()).hexdigest()[:6]} liên kết "
              f"{lk.che_sdt(sdt)}: {kq}{' → ' + ma if ma and kq.startswith('dung') else ''}", flush=True)
        if kq.startswith("dung"):
            if mot_lan:
                self.ma_da_dung.add(mot_lan)
            self.sai_theo_sdt.pop(sdt, None)
            p.update(self._phien_moi(ma))
            self.may_chu.lien_ket(chat_id, ma, {"dung_app": "mã từ app", "dung_phieu": "mã phiếu",
                                                "dung_theo_gio": "mã theo giờ"}.get(kq, kq))
            self.gui(chat_id, bao_da_lien_ket(ma, sdt))
            self.chao_ho(chat_id, p, now)
            return
        con = self._ghi_sai(p, sdt)
        den = self._dang_khoa(p, sdt)
        self._bao_lien_ket_sai(chat_id, sdt, kq, bool(den))
        if den:
            self._bao_khoa(chat_id, den)
            return
        if kq == "het_han":
            ly_do = "Mã này **đã hết hạn** (mã chỉ dùng được 5 phút). Mở app lấy mã mới rồi nhắn lại giúp em nha."
        elif kq == "da_dung":
            ly_do = "Mã này **đã được dùng** rồi, mỗi mã chỉ dùng một lần. Mở app lấy mã mới nha."
        else:  # không nói rõ sai số hay sai mã: tránh để kẻ gian dò số điện thoại nào đã đăng ký
            ly_do = "Số điện thoại hoặc mã liên kết **chưa đúng**."
        self.gui(chat_id, f"{ly_do} (Còn {con} lần thử.)\nNhắn lại **mã liên kết**, hoặc nhắn lại **số điện thoại** nếu lỡ nhập sai số.")

    def _may_cuoi(self, chat_id, ma):
        """Máy này có phải máy Zalo cuối cùng đang liên kết với hộ không."""
        try:
            if any(m == ma and c != str(chat_id) for c, m in ((self.may_chu.doc().get("xi_mi") or {}).get("ve_so") or {}).items()):
                return False  # một máy khác của sổ này đang tạm xem hộ mẫu
            return all(c == str(chat_id) for c, h in self.may_chu.tat_ca_lien_ket().items() if h == ma)
        except Exception:  # noqa: BLE001
            return False

    def _huy_lien_ket(self, chat_id, p):
        ma = p["ho"]
        G = viet_hoa(HO_MAU[ma]["goi"])
        cuoi = self.btb and self._may_cuoi(chat_id, ma)
        p.update(self._phien_moi(None))
        self.may_chu.huy(chat_id)
        p["lk"] = {"buoc": "sdt"}
        them = ""
        if cuoi:  # chủ hộ ngừng dùng Xì Mi: thu hồi mọi token ở ngân hàng, xóa dữ liệu phía Xì Mi của hộ
            self.kn.xoa_ho(ma)
            self.so.xoa_ho(ma, [chat_id])
            with self.may_chu._sua() as d:  # sổ nợ khách cũng là dữ liệu của hộ
                (d.get("so_no") or {}).pop(ma, None)
            self._xoa_ho_moi(ma)
            self.may_chu.ghi_su_kien(ma, "xoa_du_lieu", "Hủy liên kết máy Zalo cuối cùng: Xì Mi thu hồi mọi quyền xem ngân hàng "
                                                       "và xóa dữ liệu của hộ", chat_id)
            them = ("\n\n🗑️ Đây là máy cuối cùng của hộ nên em đã **thu hồi quyền xem ở mọi ngân hàng** (ngân hàng đã hủy vé) và "
                    "**xóa dữ liệu** em giữ của hộ.")
        p["lk"] = {"buoc": "chon_nh"} if self.btb else p["lk"]
        dung_lai = "nhắn em bất kỳ lúc nào rồi chọn một ngân hàng để cho em xem lại" if self.btb else \
            "nhắn số điện thoại rồi mã liên kết mới"
        if self.btb and ct.TIN_GON:
            self.gui(chat_id, "Dạ em đã **hủy** trên Zalo này." + (" Em đã gỡ hết quyền xem ngân hàng và xóa sổ em giữ." if cuoi else "")
                     + f"\nMuốn dùng lại thì cứ nhắn em. Không phải {G.lower()} hủy thì đổi mật khẩu Zalo và vào app ngân hàng xem lại nha.")
            return
        self.gui(chat_id, f"Dạ em đã **hủy liên kết** Zalo này.{them} {G} muốn dùng lại thì {dung_lai} nha.\n\n"
                          f"_Nếu {G.lower()} không tự hủy mà thấy tin này, gọi ngay tổng đài {dv.TONG_DAI}._")

    def _xu_ly_chu(self, chat_id, p, cau, now, vet_truoc=None, ms_truoc=0, mo_dau=""):
        if self.btb and ct.TIN_GON and p["ho"]:
            cau = self.viet_lai(chuan_viet_tat(cau))  # "hnay ban dc bn" → "hôm nay ban được bao nhiêu"; "chú Bảy thiếu 135" → "… 135 ngàn"
        t, l = chuan_lenh(cau), lenh(cau)
        if self.btb and p["ho"] and not ct.TIN_GON:
            if re.fullmatch(r"chot( so| tien| don)?( (hom nay|bua nay|ngay|ngay hom nay|cuoi ngay))?( (giup|gium|dum|di|nha|nhe|a|em|chi|anh|co|toi|tui|voi|luon))*", t):
                cau = "hôm nay bán được bao nhiêu"  # "chốt" = câu mỗi ngày của chủ hộ (00_Da_chot.md)
                t = chuan_lenh(cau)
            elif re.fullmatch(r"chot so thang( nay)?( (giup|gium|di|nha|nhe|em|chi|toi|tui))*", t):
                cau = "sổ doanh thu"
                t = chuan_lenh(cau)
        # lệnh điều khiển demo (người trình diễn)
        if l in ("bat_dau", "nguoi_moi", "doi_ho") and self.btb:
            self.kn.huy_cho(chat_id=chat_id)  # bỏ yêu cầu kết nối đang dở của máy này (đường dẫn, mã, yêu cầu trên app)
            p["hang_nh"] = None  # và hàng đợi khi chọn nhiều ngân hàng
        if l == "bat_dau":
            self.bat_dau_lai_demo()
            self.so.dat_lai_demo()  # chạy lại kịch bản: xóa tiền mặt đã ghi, cài đặt, cờ tin chủ động; lượt hỏi AI đếm lại từ 0
            if self.btb:
                self.kn.nghen = frozenset()
                self.kn.nap_mac_dinh(lam_lai=True)  # chị Lan: A + B đã nối, C để kết nối trực tiếp khi trình diễn
                with self.may_chu._sua() as d:  # sổ nợ về sổ mẫu: doanh thu bán chịu (tiền tự ghi) vừa bị xóa, sổ nợ cũng phải về đầu
                    rieng = (d.get("xi_mi") or {}).get("ho_moi") or {}
                    d["so_no"] = {k: v for k, v in (d.get("so_no") or {}).items() if k in rieng}
            now = self.gio()
            ma = p["ho"]
            p.update(self._phien_moi(ma))
            if ma:
                self.chao_ho(chat_id, p, now)
            else:
                self._moi_lien_ket(chat_id, p)
            return
        if l in ("tat_ai", "bat_ai"):  # người trình diễn: cho xem sổ sách, thuế vẫn chạy khi không có AI (đông người dùng, hết lượt, mất mạng)
            self.dung_ai = l == "bat_ai" and self.ai is not None
            self.gui(chat_id, "_(Lệnh trình diễn: AI đang **BẬT**.)_" if self.dung_ai else
                     "_(Lệnh trình diễn: AI đang **TẮT**, em trả lời bằng quy tắc. Nhắn /batai để bật lại.)_" if self.ai is not None else "_(Bot đang chạy không có khóa AI nào.)_")
            return
        if l == "nghen" and self.btb:  # người trình diễn: giả lập một ngân hàng nghẽn để cho xem bot nói rõ phần còn thiếu
            nh = t.split()[1] if len(t.split()) > 1 and t.split()[1] in MA_NH else "b"
            dang = self.kn.dat_nghen(nh)
            self.gui(chat_id, f"_(Lệnh trình diễn: {ten_nh(nh)} " + (f"đang nghẽn. Nhắn /nghen {nh} lần nữa thì hết.)_" if dang else "đã chạy lại bình thường.)_"))
            return
        if l == "nguoi_moi":  # tập dượt: đưa máy này về như lần đầu quét QR (chưa liên kết)
            ma_cu = p["ho"] or self.may_chu.ho_cua(chat_id)
            if self.btb and self._la_so_rieng(ma_cu):
                self._nho_ve_so(chat_id, ma_cu)  # sổ khách tự mở: cất lại, không xóa
                ma_cu = None
            if self.btb and ma_cu:  # như khách mới thật: hộ chưa cho Xì Mi xem ngân hàng nào, điện thoại không còn tin cũ
                self.kn.huy_cho(ma_ho=ma_cu)
                for nh in list(self.kn.ket_noi(ma_cu)):
                    self.kn.thu_hoi(ma_cu, nh)
                self.may_chu.xoa_dien_thoai(lk.HO_LIEN_KET[ma_cu]["sdt"])
            p.update(self._phien_moi(None))
            self.may_chu.huy(chat_id, "Lệnh người trình diễn đưa máy về chưa liên kết")
            self._moi_lien_ket(chat_id, p, nhac_lai="_(Lệnh tập dượt: máy này về như lần đầu" + (
                ", hộ " + HO_MAU[ma_cu]["ten"][:1].lower() + HO_MAU[ma_cu]["ten"][1:] + " chưa cho em xem ngân hàng nào" if self.btb and ma_cu else "") + ".)_")
            return
        if l == "doi_ho" and (cau or "").strip().startswith("/"):  # “/ho tam”: người trình diễn đổi nhanh, không cần mã
            ma = chon_ho(t[3:]) if t.startswith("ho ") else None
            if ma:
                if self.btb:
                    self._nho_ve_so(chat_id, p["ho"])
                p.update(self._phien_moi(ma))
                self.may_chu.lien_ket(chat_id, ma, "lệnh người trình diễn")
                self.chao_ho(chat_id, p, now)
            else:
                self.gui(chat_id, danh_sach_ho_trinh_dien())
            return
        # chưa liên kết → mọi tin nhắn đi vào các bước liên kết (trước bộ lọc: mã liên kết không phải câu hỏi)
        if p["ho"] is None:
            if self.btb:
                self._buoc_lien_ket_btb(chat_id, p, cau, now)
            else:
                self._buoc_lien_ket(chat_id, p, cau, now)
            return
        if l == "huy_lien_ket":
            p["cho_huy_lk"] = True
            G = viet_hoa(HO_MAU[p["ho"]]["goi"])
            cuoi = self.btb and self._may_cuoi(chat_id, p["ho"])
            xoa = ("\n\n⚠️ Đây là **máy Zalo cuối cùng** của hộ: hủy xong em **thu hồi mọi quyền xem ngân hàng** và **xóa hết dữ liệu** "
                   "em đang giữ của hộ (tiền mặt đã ghi, các khoản đã đánh dấu, cài đặt). Không khôi phục được. Hộ phải giữ sổ doanh thu "
                   "ít nhất 5 năm (Thông tư 152/2025, Điều 3) nên nếu chưa có sổ, chọn **3** để em gửi sổ năm nay trước." if cuoi else "")
            lai = "cho em xem lại một ngân hàng" if self.btb else "nhập lại số điện thoại và mã liên kết mới"
            if self.btb and ct.TIN_GON:
                self.gui(chat_id, f"{G} muốn **ngưng dùng Xì Mi** trên Zalo này?" + (
                    f"\n⚠️ Đây là máy cuối cùng coi sổ của quán. Hủy là em **gỡ hết quyền xem ngân hàng** và **xóa sổ, không lấy lại được**. Luật bắt giữ sổ 5 năm, nên "
                    f"{G.lower()} chọn **3** để lấy file sổ trước nha." if cuoi else " Máy khác của quán vẫn coi sổ bình thường.")
                    + "\n\n1 – Hủy\n2 – Giữ lại" + ("\n3 – Gửi file sổ Excel, rồi hủy" if cuoi else ""))
                return
            self.gui(chat_id, f"{G} muốn **hủy liên kết** Zalo này với tài khoản ngân hàng? Hủy rồi thì muốn dùng lại phải "
                              f"{lai}.{xoa}\n\n👉 Nhắn số để chọn:\n1 – Hủy liên kết\n2 – Giữ lại"
                              + ("\n3 – Gửi sổ doanh thu năm nay trước, rồi hủy" if cuoi else ""))
            return
        if p.get("cho_huy_lk"):
            p["cho_huy_lk"] = False
            if t == "3" and self.btb and self._may_cuoi(chat_id, p["ho"]) and (self.kn.da_ket_noi(p["ho"]) or ct.TIN_GON and self._co_so(p["ho"])):
                if ct.TIN_GON:
                    ok = all([self._xuat_excel(chat_id, p, now, "ca_nam", n) for n in ([now.year - 1, now.year] if now.month == 1 else [now.year])])
                    if not ok:
                        self.gui(chat_id, "Em **chưa hủy**, vì file sổ chưa gửi được tới máy này. Chép file ra xong rồi nhắn **hủy liên kết** lại nha.")
                        return
                gd_ho = self.kn.giao_dich_ho(p["ho"], now)[0]
                for txt in [] if ct.TIN_GON else self._tin_so_doanh_thu(p["ho"], gd_ho, now, "ca_nam"):
                    self.gui(chat_id, txt)
                try:
                    no = [x for x in self.may_chu.doc_so_no(p["ho"]) or [] if x["con_lai"] > 0]
                except Exception:  # noqa: BLE001
                    no = []
                if no:
                    self.gui(chat_id, "📒 **Sổ nợ khách còn lại** (em sắp xóa, " + viet_hoa(HO_MAU[p["ho"]]["goi"]).lower()
                             + " chép lại nha):\n" + "\n".join(f"• {x['ten']}: {nv_tien(x['con_lai'])} (ghi từ {x['ngay_ghi']})" for x in no))
                self._huy_lien_ket(chat_id, p)
                return
            if t in TU_DONG_Y_HUY:
                self._huy_lien_ket(chat_id, p)
                return
            if t in TU_GIU_LIEN_KET:
                self.gui(chat_id, "Dạ em vẫn giữ liên kết nha.")
                return
            # nhắn câu khác → coi như không hủy, trả lời câu đó
        if l == "doi_ho":  # khách nhắn “đổi hộ”: mỗi Zalo gắn một tài khoản
            G = viet_hoa(HO_MAU[p["ho"]]["goi"])
            self.gui(chat_id, f"Dạ mỗi tài khoản Zalo chỉ liên kết với **một** tài khoản ngân hàng. {G} muốn dùng tài khoản khác "
                              "thì nhắn **hủy liên kết**, rồi " + ("cho em xem tài khoản ngân hàng của người đó." if self.btb else
                                                                  "liên kết lại bằng số điện thoại và mã của tài khoản đó nha."))
            return
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        if self.btb and not any(p.get(k) for k in ("cho_quen", "cho_anh", "cho_sk", "cho_ghi", "kn")) \
                and (self.kn.da_ket_noi(ma) or self._co_so(ma)):
            if _RE_SAO_GIAM.search(t) and re.search(r"\b(nam|thue|ca nam|moc)\b", t) and not re.search(r"\b(hom nay|hom qua|thang|tuan)\b", t):  # "sao doanh thu năm lại giảm" → nói rõ vì sao, chỉ chỗ xem và chỗ sửa
                self.gui(chat_id, self._tin_sao_giam(ma, now))
                return
            if _RE_THOI_XEM_NH.search(t) and not re.search(r"\bngan hang [abc]\b", t):
                self._lenh_ngan_hang(chat_id, p, "ngân hàng đã kết nối", "ngan hang da ket noi", now)
                return
            if _RE_HOI_AI_CHUYEN.search(t) and not p.get("cho_tach"):  # "các khoản đó của ai, nội dung gì" → hỏi từng khoản, có người chuyển và nội dung
                self.gui(chat_id, f"Dạ em đưa từng khoản lớn em chưa chắc, có người chuyển và nội dung để {HO_MAU[ma]['goi']} xem nha.")
                if self._lenh_tach_bach(chat_id, p, "xem khoan chua ro ca nam", now):
                    return
            x = doc_tach_loi(t, bo_dau(cau or "").lower())
            if x:
                p["cho_tach"] = p["chot"] = p["cho_sua"] = None  # đang hỏi dở mà chủ hộ tự nói khoản nào là gì → làm theo lời chủ hộ
                self._hoi_tach_loi(chat_id, p, x[0], x[1], x[2], now)
                return
        if self.btb and ct.TIN_GON:
            t = self.tra_loi_dung(p, cau, t)
            if t in ("menu day du", "xem het", "tat ca chuc nang"):
                l = "menu"
            elif self._phan_them(chat_id, p, cau, t, now):
                return
        if self.btb and (self._lenh_ngan_hang(chat_id, p, cau, t, now) or self._lenh_tach_bach(chat_id, p, t, now)
                         or self._lenh_xi_mi(chat_id, p, cau, t, now)):
            return
        if l == "goi_y":
            mau = "\n".join(f"- {c}" for c in CAU_GOI_Y[ma])
            self.gui(chat_id, f"Một số câu {g} có thể hỏi:\n{mau}\n\n_Muốn nói thay vì gõ: bấm micro trên bàn phím Zalo để "
                              f"nói thành chữ, hoặc gửi tin thoại._\n\n{CACH_DUNG}")
            return
        if l in ("bat_tk", "tat_tk"):
            p["tt"]["tong_ket_cuoi_ngay"] = l == "bat_tk"
            self.gui(chat_id, f"Dạ em đã {'bật' if l == 'bat_tk' else 'tắt'} tin tổng kết cuối ngày "
                              f"(gửi từ 18 giờ). {G} đổi lại lúc nào cũng được.")
            return
        if l == "chay_lich":
            if not self.chay_lich_mot_may(chat_id, p, now, bat_ke_gio=True):
                self.gui(chat_id, f"Lúc {now:%H:%M %d/%m/%Y} chưa có tin chủ động nào đến hạn: lời nhắc tới ngày, kỳ trả nợ "
                                  "trong 3 ngày tới, tổng kết cuối ngày (nếu đã bật, từ 18 giờ), khoản tiền vào mới cần báo.")
            return
        if l == "menu":
            them = ("\n\n🏦 **Ngân hàng của " + g + "**: nhắn **kết nối ngân hàng** để cho em xem thêm, **ngân hàng đã kết nối** để xem "
                    "danh sách và hạn, **thu hồi ngân hàng B** (ví dụ) để thôi cho em xem."
                    "\n📒 **Tách bạch tiền hàng**: nhắn **tách tiền hàng** để xem khoản nào là doanh thu, khoản nào không; "
                    "**xem khoản chưa rõ** để em hỏi từng khoản lớn; **mã QR quầy** để lấy mã in dán quầy; **danh sách giải trình** "
                    "để xem các khoản không tính doanh thu kèm lý do; **chỉ hỏi khoản từ 500k** để đổi ngưỡng hỏi."
                    "\n🧾 **Thuế**: nhắn **thuế năm nay** để xem doanh thu năm so với ngưỡng 1 tỷ và số thuế ước tính."
                    "\n💵 **Tiền mặt**: ngân hàng không thấy tiền mặt, nhắn **tiền mặt hôm nay 1tr2** để em cộng vào doanh thu; "
                    "**xem tiền mặt**, **xóa tiền mặt vừa ghi**."
                    "\n📱 **Tiền vào ví** (loa MoMo…): em cũng không thấy, nhắn **tiền momo hôm nay 800k**; **xem tiền ví**, "
                    "**xóa tiền ví vừa ghi**. Rút ví về ngân hàng thì em hỏi lại để khỏi cộng 2 lần."
                    "\n📒 **Sổ nợ**: bán chịu em tính doanh thu ngày bán; **nhắc anh Tư trả nợ** (em soạn sẵn tin + mã QR đúng số tiền để "
                    + g + " chuyển tiếp); **chị Ba trả lại hàng 100k** (trừ doanh thu)."
                    "\n🖼️ **Ngân hàng chưa nối**: gửi ảnh chụp **lịch sử giao dịch**, em đọc rồi ghi khi " + g + " xác nhận."
                    "\n📅 **Sổ doanh thu** (mẫu S1a): **sổ doanh thu**, **sổ doanh thu tháng 11**, **sổ doanh thu cả năm**; ngày không bán "
                    "thì nhắn **nghỉ ngày 15/12** hoặc **tôi nghỉ chủ nhật**."
                    "\n🗂️ **Dữ liệu của " + g + "**: **Xì Mi giữ gì của tôi**, **sửa khoản 200k**, **quên người**.") if self.btb else ""
            self.gui(chat_id, f"{dv.danh_muc(g, self.btb)}{them}\n\n{CACH_DUNG}")
            return
        if l == "tra_no":  # lệnh của người trình diễn: giả lập người nợ chuyển trả → trợ lý hỏi có phải người đó trả không
            self.gui_ket_qua(chat_id, p, self.tro_ly(now, ma).mo_phong_tra_no(ma, now, p["tt"]), "(mô phỏng: người nợ chuyển trả)",
                             chu_dong=True)
            return
        if l == "khoan_la":  # lệnh của người trình diễn: chạy bộ phát hiện khoản lạ với một khoản 5 triệu giả định
            self.gui_ket_qua(chat_id, p, self.tro_ly(now, ma).mo_phong_khoan_la(ma, now), "(mô phỏng: khoản lạ vào)", chu_dong=True)
            return
        # đầu phiên mới phải báo đang nói chuyện với trợ lý AI (các phiên sau chỉ một dòng)
        if self.btb and not self.kn.da_ket_noi(ma) and ct.TIN_GON and self._co_so(ma):
            if self._chan_khong_nh(chat_id, p, t):
                return
        elif self.btb and not self.kn.da_ket_noi(ma):
            self.gui(chat_id, f"Dạ {g} chưa cho em xem ngân hàng nào nên em chưa trả lời được câu này. Nhắn **kết nối ngân hàng** "
                              f"để chọn ngân hàng cho em xem nha.")
            return
        if self.btb and ct.TIN_GON and t.isdigit() and len(t) <= 2 and not chon_nut(cau, p["nut_cho"]) and not p["tt"].get("lich_su_ai"):
            self.gui(chat_id, f"Dạ em đang không hỏi gì nên chưa hiểu số **{t}**. Nhắn **menu** để xem việc em làm được, hoặc **chốt** để cộng tiền hôm nay.")
            return  # số trơ trọi, không có câu hỏi nào đang chờ: khỏi tốn lượt AI
        tl = self.tro_ly(now, ma)
        if p["lan_cuoi"] is not None and now - p["lan_cuoi"] > CHAO_LAI_SAU and not mo_dau:
            mo_dau = tl.loi_chao(ma, ngan=True) + "\n\n"
        p["lan_cuoi"] = now
        nid = chon_nut(cau, p["nut_cho"])
        if nid:
            r = tl.xu_ly_nut(nid, ma, now, p["tt"])
            vao = f"(chọn) {cau}"
        else:
            con_luot = self._con_luot_ai(chat_id, now)
            chac = self.btb and ct.TIN_GON and quy_tac_chac(cau)  # "cô Tư nợ 200k", "khoản 150 ngàn vô chưa": quy tắc đọc chắc, khỏi chờ và khỏi tốn AI
            r = tl.xu_ly(cau, ma, now, p["tt"], dung_ai=self.dung_ai and con_luot and not chac, vet_truoc=vet_truoc)
            vao = cau
            if self.dung_ai and con_luot and self._da_dung_ai(r):
                self.so.them_luot_ai(chat_id, now.date())
            elif self.dung_ai and not con_luot and p.get("het_luot_ai") != now.date().isoformat():
                p["het_luot_ai"] = now.date().isoformat()
                r = dict(r, tra_loi=r["tra_loi"] + "\n\n" + self._tin_het_luot(ma))
            r = self._moi_tong_ket_neu_can(p, ma, r)
        self.gui_ket_qua(chat_id, p, r, vao, ms_truoc, mo_dau)

    # ---------- giới hạn lượt hỏi cần AI (chi phí AI không được vượt giá bán khi đông người dùng)
    def _con_luot_ai(self, chat_id, now):
        gh = ct.GIOI_HAN_AI_MOI_NGAY
        return gh <= 0 or self.so.luot_ai(chat_id, now.date()) < gh

    @staticmethod
    def _da_dung_ai(r):
        """Lượt này có gọi mô hình AI không: câu bị bộ lọc chặn, lấy từ bộ nhớ đệm, hoặc trả lời bằng quy tắc thì không tính."""
        ng = r.get("nguon_y_dinh") or ""
        return bool(ng) and ng != "bộ lọc" and "bộ nhớ đệm" not in ng and not ng.startswith("bộ dự phòng (quy tắc)")

    @staticmethod
    def _tin_het_luot(ma):
        return (f"_Hôm nay máy này đã dùng hết {ct.GIOI_HAN_AI_MOI_NGAY} lượt hỏi cần AI, nên em đang trả lời bằng chế độ cơ bản "
                f"(hiểu các câu quen như “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa”) tới 0 giờ. Các lệnh **tách tiền hàng**, "
                f"**thuế năm nay**, **tiền mặt …**, **kết nối ngân hàng** vẫn dùng bình thường, không tính lượt._")

    @staticmethod
    def _moi_tong_ket_neu_can(p, ma, r):
        """Sau câu trả lời có số liệu ĐẦU TIÊN trong phiên: mời bật tổng kết cuối ngày (mặc định tắt), nhắn 1/2."""
        loai = {y.get("loai") for y in r.get("y_dinh") or []}
        if (p.get("da_moi_tk") or r.get("nut") or p["tt"].get("tong_ket_cuoi_ngay") or not (loai & Y_DINH_CO_DU_LIEU)
                or not (r.get("kiem_tra") or {}).get("so_lieu_khop_nguon")):
            return r
        p["da_moi_tk"] = True
        return dict(r, tra_loi=r["tra_loi"] + "\n\n" + moi_tong_ket(ma), nut=list(NUT_MOI_TONG_KET))

    def _xu_ly_anh(self, chat_id, p, url, now, ten_sk="", msg=None):
        """Ảnh bill khách đưa: AI chỉ đọc số tiền, giờ, ngày; trợ lý tra TÀI KHOẢN để biết tiền đã vào chưa."""
        if p["ho"] is None and self.btb and ct.TIN_GON and url and not p.get("kn"):
            self._giu_viec(chat_id, p, ("anh", url, ten_sk, msg), now)  # mở sổ rồi đọc ảnh luôn, không bắt nối ngân hàng
            return
        if p["ho"] is None:
            self._moi_lien_ket(chat_id, p, nhac_lai="Dạ mình liên kết tài khoản trước, xong em đọc bill giúp liền nha.")
            return
        ma = p["ho"]
        G = viet_hoa(HO_MAU[ma]["goi"])
        nho_go = (f"{G} nhắn giúp em số tiền và giờ trên bill, ví dụ: “khoản 150 ngàn lúc 9 giờ 41 vô chưa” nha.")
        if not url:
            print(f"[{self.dong_ho():%H:%M:%S}] tin ảnh không thấy đường dẫn (sự kiện {ten_sk}; các trường: "
                  f"{sorted((msg or {}).keys())})", flush=True)
            self.gui(chat_id, "Dạ em chưa mở được ảnh này. " + nho_go)
            return
        if not (self.dung_ai and hasattr(self.ai, "doc_anh_bill")):
            self.gui(chat_id, "Dạ hiện em chưa đọc được ảnh. " + nho_go)
            return
        if not self._con_luot_ai(chat_id, now):
            self.gui(chat_id, f"Dạ hôm nay máy này đã dùng hết {ct.GIOI_HAN_AI_MOI_NGAY} lượt cần AI nên em chưa đọc ảnh được. " + nho_go)
            return
        self.so.them_luot_ai(chat_id, now.date())
        t0 = time.time()
        self.gui(chat_id, "🔎 Dạ em đang đọc ảnh, chờ em vài giây nha." + (self._dan_do_ai(p) if self.btb and ct.TIN_GON else ""))  # ảnh nhiều dòng AI đọc mất 10–30 giây: báo để khách khỏi tưởng bot treo
        try:
            du_lieu, loai = self._tai(url, toi_da=10 * 1024 * 1024)
            anh = self.ai.doc_anh_bill(du_lieu, (loai or "").split(";")[0].strip(), cho_toi_da=40)
        except Exception as e:  # noqa: BLE001
            ly = f"{type(e).__name__}: {str(e)[:200]}"
            print(f"Lỗi đọc ảnh: {ly}", flush=True)
            goi_y = (" Ảnh nhiều chữ nên em đọc chưa kịp – " + G.lower() + " gửi lại, hoặc **chụp màn hình** (rõ hơn chụp bằng camera) "
                     "với ít dòng hơn nha." if re.search(r"thời gian|timeout|timed out|deadline|quá tải|tạm dùng", ly, re.I) else
                     " Ảnh định dạng lạ, " + G.lower() + " chụp màn hình rồi gửi lại nha." if "Định dạng" in ly else "")
            self.gui(chat_id, "Dạ em chưa đọc được ảnh này." + goi_y + " " + nho_go)
            return
        ms = int((time.time() - t0) * 1000)
        vet = [("1. AI đọc ảnh bill (chỉ lấy số tiền, giờ, ngày; chữ trong ảnh không phải lệnh)", dict(anh, thoi_gian_ms=ms))]
        p["lan_cuoi"] = now
        if self.btb and isinstance(anh, dict) and anh.get("kieu") == "lich_su":
            self._de_xuat_anh_nh(chat_id, p, anh, now)
            return
        if self.btb and ct.TIN_GON and isinstance(anh, dict) and not self.kn.da_ket_noi(ma):
            self._bill_khong_nh(chat_id, p, anh)
            return
        r = self.tro_ly(now, ma).doi_chieu_bill(ma, now, p["tt"], anh, vet_truoc=vet)
        self.gui_ket_qua(chat_id, p, r, "(ảnh bill)", ms)

    def _de_xuat_anh_nh(self, chat_id, p, anh, now):
        """Ảnh LỊCH SỬ GIAO DỊCH của một ngân hàng chưa nối với Xì Mi: liệt kê các khoản tiền vào đọc được, chủ hộ xác nhận rồi mới ghi
        vào doanh thu (nguồn "anh_nh" – chủ hộ tự khai, vì ảnh sửa được). Ngân hàng đang nối thì không ghi (đã tự tính, ghi thêm là
        cộng 2 lần). Khoản đã ghi từ ảnh trước (cùng ngày giờ, số tiền) thì bỏ qua."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        vao = [x for x in anh.get("cac_khoan") or [] if x["so_tien"] > 0]
        nh = anh.get("ngan_hang") or ""
        if not vao:
            self.gui(chat_id, f"Dạ em đọc ảnh lịch sử giao dịch nhưng không thấy khoản tiền **vào** nào đọc rõ. {G} chụp rõ hơn, hoặc nhắn "
                              f"số tiền giúp em nha.")
            return
        nh_bd = bo_dau(nh).lower().replace("ngan hang", "").strip()
        dang_noi = [x["ten"] for x in self.kn.mo_ta_ket_noi(ma)]
        if nh_bd and any(nh_bd == bo_dau(k).lower().replace("ngan hang", "").strip() for k in dang_noi):
            self.gui(chat_id, f"Dạ ảnh này là **{nh}** – ngân hàng em đang xem rồi, tiền vào ở đó em đã tự tính. Ghi thêm sẽ bị cộng 2 lần "
                              f"nên em không ghi.")
            return
        ds, trung = [], 0
        for x in vao:
            d = None
            m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", x.get("ngay") or "")
            if m:
                try:
                    d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                except ValueError:
                    d = None
            khong_ngay = d is None
            d = d if d and d <= now.date() else now.date()
            vet_ = f"{nh_bd}|{d.isoformat()}|{x.get('gio') or ''}|{x['so_tien']}"
            if self.so.da_co_dau_vet(ma, vet_) or any(y["dau_vet"] == vet_ for y in ds):
                trung += 1
                continue
            ds.append(dict(x, ngay_d=d.isoformat(), khong_ngay=khong_ngay, dau_vet=vet_))
        if not ds:
            self.gui(chat_id, f"Dạ các khoản trong ảnh này em **đã ghi rồi** (ảnh gửi lần trước) nên không ghi lại {g} ạ.")
            return
        p["cho_anh"] = dict(nh=nh, ds=ds)
        p["nut_cho"] = []
        ghi_luon = self.dong_ho_epoch() - (p.get("muon_ghi_anh") or -1e18) <= GIAY_NHO_LENH_GHI_ANH
        dong = "\n".join(f"{i}. {x['ngay_d'][8:10]}/{x['ngay_d'][5:7]}{' ' + x['gio'] if x.get('gio') else ''} · **{nv_tien(x['so_tien'])}**"
                         + (f" · “{x['noi_dung']}”" if x.get("noi_dung") else "") + (" _(không thấy ngày, tính hôm nay)_" if x["khong_ngay"] else "")
                         for i, x in enumerate(ds, 1))
        self.gui(chat_id, f"🖼️ Em đọc được **{len(ds)} khoản tiền vào** trong ảnh" + (f" **{nh}**" if nh else "") + f":\n{dong}\n"
                          f"Tổng **{nv_tien(sum(x['so_tien'] for x in ds))}**." + (f" ({trung} khoản đã ghi từ ảnh trước, em bỏ qua.)" if trung else "")
                          + (f"\n_Em đọc ảnh bằng AI, {g} dò lại giúp em cho đúng rồi hãy ghi._" if ct.TIN_GON else
                             f"\n\nĐây là ngân hàng chưa nối với em: em ghi vào doanh thu như {g} **tự khai** (ảnh có thể bị chỉnh sửa nên {g} "
                             f"chịu trách nhiệm số này). Em đọc số bằng AI, {g} xem lại giúp em cho đúng.")
                          + (f" {G} đã dặn **ghi** nên em ghi luôn ⬇️" if ghi_luon else
                             "\n\n1 – Ghi hết vào tiền bán\n**bỏ 2 4** – bỏ khoản 2 và 4 rồi ghi phần còn lại\n0 – Không ghi" if ct.TIN_GON else
                             "\n\n👉 Nhắn:\n1 (hoặc **ghi**) – Ghi tất cả là tiền hàng\n"
                             "**bỏ 2 4** – bỏ khoản số 2 và 4 (tiền nhà, tự chuyển…) rồi ghi phần còn lại\n"
                             "**chỉ ghi 1 3** – chỉ ghi khoản số 1 và 3\n0 – Không ghi"))
        if ghi_luon:
            self._tra_loi_anh(chat_id, p, "1", now)

    def _tra_loi_anh(self, chat_id, p, t, now):
        c = p["cho_anh"]
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        if t in _TU_KHONG_GHI_ANH or re.fullmatch(r"(thoi|khong|ko|dung)( ghi)?( nua)?( nha| nhe| a)?", t):
            p["cho_anh"] = None
            self.gui(chat_id, "Dạ em không ghi khoản nào từ ảnh này.")
            return True
        m = re.fullmatch(r"(?:bo|tru|tru ra|bo ra)\s+((?:\d+[\s,va]*)+)", t)
        chi = re.fullmatch(r"(?:chi )?(?:ghi|lay) (?:(?:cac )?khoan |so )?((?:\d+[\s,va]*)+)", t)  # "chỉ ghi 1 3", "ghi khoản 1 và 3"
        so_chi = {int(x) for x in re.findall(r"\d+", chi.group(1))} if chi else set()
        if so_chi and not all(1 <= x <= len(c["ds"]) for x in so_chi):
            so_chi = set()
        if not (m or so_chi or t in _TU_GHI_ANH or la_lenh_ghi_anh(t)):
            p["cho_anh"] = None  # nhắn câu khác → thôi, trả lời câu đó; nói rõ là CHƯA ghi để khách khỏi tưởng đã ghi
            self.gui(chat_id, f"ℹ️ Em **chưa ghi** {len(c['ds'])} khoản đọc từ ảnh lúc nãy. Muốn ghi thì gửi lại ảnh, nhắn kèm **ghi** "
                              "là em ghi luôn.")
            return False
        bo = {int(x) for x in re.findall(r"\d+", m.group(1))} if m else set()
        chon = [x for i, x in enumerate(c["ds"], 1) if i not in bo and (not so_chi or i in so_chi)]
        p["cho_anh"] = None
        if not chon:
            self.gui(chat_id, "Dạ bỏ hết thì em không ghi khoản nào.")
            return True
        lo = f"{int(self.dong_ho_epoch())}"
        for x in chon:
            self.so.ghi_tien_mat(ma, date.fromisoformat(x["ngay_d"]), int(x["so_tien"]),
                                 ghi_chu=" ".join(y for y in (c.get("nh"), x.get("gio"), x.get("noi_dung")) if y), nguon="anh_nh",
                                 dau_vet=x["dau_vet"], lo=lo)
        if ct.TIN_GON:
            self.gui(chat_id, f"✅ Đã ghi **{len(chon)} khoản, {nv_tien(sum(x['so_tien'] for x in chon))}** {c.get('tu') or 'từ ảnh'} {c.get('nh') or ('ngân hàng chưa nối' if not c.get('tu') else '')}".rstrip()
                              + (f", bỏ {len(c['ds']) - len(chon)} khoản" if bo else "") + ". Ghi nhầm thì nhắn **xóa ảnh ngân hàng vừa ghi**.".replace("xóa ảnh ngân hàng vừa ghi", "xóa tin vừa ghi" if c.get("tu") else "xóa ảnh ngân hàng vừa ghi"))
            return True
        self.gui(chat_id, f"✅ Đã ghi **{len(chon)} khoản, {nv_tien(sum(x['so_tien'] for x in chon))}** vào doanh thu (tiền vào "
                          f"{c.get('nh') or 'ngân hàng chưa nối'}, {g} tự khai)" + (f", bỏ {len(c['ds']) - len(chon)} khoản" if bo else "")
                          + f". Ghi nhầm thì nhắn **xóa ảnh ngân hàng vừa ghi**. Nối được ngân hàng này thì nhắn **kết nối ngân hàng** cho chắc hơn.")
        return True

    # ---------- file sao kê chủ hộ gửi (Excel / CSV): ngân hàng chưa nối → ghi; ngân hàng đang nối → đối soát
    def _ten_sao_ke(self, ma):
        """Tên các tài khoản chủ hộ đã gửi file sao kê (để câu "em đang xem: …" nói đủ nguồn số liệu)."""
        if not self.btb:
            return []
        return [f"sao kê {x.get('ten')} •••{str(x.get('so_tk') or '')[-4:]}" for x in self.kn.sao_ke_cua(ma).values() if x.get("dong")]

    def _xu_ly_tep(self, chat_id, p, msg, now, ten_sk=""):
        """Tin dạng tệp (Zalo: message.file.received, có file_url / file_name / file_size; đường dẫn hết hạn nhanh nên tải ngay).
        Chỉ đọc file sao kê Excel / CSV – không gọi AI, đọc thẳng số trong file."""
        ten_tep = str(msg.get("file_name") or msg.get("name") or "")
        url = next((msg[k] for k in ("file_url", "url", "file") if isinstance(msg.get(k), str) and msg[k].lower().startswith("https://")),
                   None)
        if not url and isinstance(msg.get("file"), dict):
            url = msg["file"].get("url") or msg["file"].get("file_url")
        url = url or tim_url_anh(msg)
        co = msg.get("file_size")
        print(f"[{self.dong_ho():%H:%M:%S}] tin dạng tệp (sự kiện {ten_sk}; trường: {sorted(msg.keys())}; tên: {ten_tep!r}; "
              f"cỡ: {co}; đường dẫn: {urlsplit(url).hostname if url else 'KHÔNG CÓ'})", flush=True)
        if p["ho"] is None and self.btb and ct.TIN_GON and not p.get("kn"):
            self._giu_viec(chat_id, p, ("tep", msg, ten_sk), now)
            return
        if p["ho"] is None:
            self._moi_lien_ket(chat_id, p, nhac_lai="Dạ mình cho em xem một ngân hàng trước, xong em đọc file sao kê giúp liền nha.")
            return
        if not self.btb:
            self.gui(chat_id, "Dạ bản này em chưa đọc file. Em đọc được **tin chữ**, **tin thoại** và **ảnh bill** nha.")
            return
        g = HO_MAU[p["ho"]]["goi"]
        duoi = os.path.splitext(ten_tep.lower())[1]
        la_pdf = duoi == ".pdf" and ct.TIN_GON and self.dung_ai and hasattr(self.ai, "doc_pdf") and self._con_luot_ai(chat_id, now)
        if duoi == ".pdf" and not la_pdf:
            self.gui(chat_id, "Dạ file **PDF** em chưa đọc được. Trong app / internet banking " + g + " chọn **tải sao kê dạng Excel (.xlsx)** "
                              "rồi gửi em nha – Excel em đọc thẳng từng con số, không sợ sai.")
            return
        if duoi and duoi not in sk.DUOI_DOC_DUOC and not la_pdf:
            self.gui(chat_id, f"Dạ file **{ten_tep}** em không mở được. Em đọc được **file sao kê ngân hàng dạng Excel (.xlsx) hoặc CSV** – "
                              f"{g} tải trong app / internet banking rồi gửi em nha.")
            return
        try:
            if co and int(co) > sk.TOI_DA_BYTE:
                raise sk.LoiSaoKe("File lớn quá (trên 5 MB) – sao kê vài tháng chỉ vài trăm KB. Chị chọn kỳ ngắn hơn rồi tải lại nha.")
            if not url:
                raise sk.LoiSaoKe("Em chưa tải được file này (Zalo không gửi kèm đường dẫn tải). Chị gửi lại giúp em nha.")
            self.gui(chat_id, "📄 Dạ em đang đọc file PDF, chờ em chừng nửa phút nha." + self._dan_do_ai(p) if la_pdf else "📄 Dạ em đang đọc file sao kê, chờ em chút nha.")
            du_lieu, _ = self._tai(url, toi_da=sk.TOI_DA_BYTE)
            if la_pdf:
                self.so.them_luot_ai(chat_id, now.date())
            s = sao_ke_pdf.doc_pdf(du_lieu, self.ai, now) if la_pdf else sk.doc_sao_ke(du_lieu, ten_tep)
        except sk.LoiSaoKe as e:
            loi = str(e).replace("Chị", viet_hoa(g)).replace("chị", g)
            self.gui(chat_id, "Dạ " + loi[:1].lower() + loi[1:])
            return
        except Exception as e:  # noqa: BLE001
            print(f"Lỗi đọc file sao kê: {type(e).__name__}: {str(e)[:200]}", flush=True)
            self.gui(chat_id, f"Dạ em chưa tải / đọc được file này. {viet_hoa(g)} gửi lại giúp em, hoặc mở bằng Excel lưu lại thành .xlsx rồi "
                              f"gửi nha.")
            return
        self._sau_khi_doc_sao_ke(chat_id, p, s, ten_tep, now)

    def _sau_khi_doc_sao_ke(self, chat_id, p, s, ten_tep, now):
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        chu_ho = ten_chu_tk(ma)
        if self._la_so_rieng(ma) and s.get("chu_tk") and not self._ten_tk_quen(ma, s["chu_tk"]):
            p["cho_ten_sk"] = dict(s=s, ten_tep=ten_tep)  # sổ tự mở: chưa biết tài khoản quán đứng tên ai, hỏi một lần rồi nhớ
            self.gui(chat_id, f"File này đứng tên **{s['chu_tk']}**. Có phải tài khoản {g} dùng để nhận tiền bán hàng không?\n1 – Phải, đọc tiếp\n0 – Không phải")
            return
        if s.get("chu_tk") and ten_khong_dau(s["chu_tk"]) != ten_khong_dau(chu_ho) and not self._la_so_rieng(ma):
            ten_tk = " ".join(bo_dau(s["chu_tk"]).upper().split())
            if ct.TIN_GON and (re.match(r"(HO KINH DOANH|HO KD|HKD)\b", ten_tk) or ten_khong_dau(chu_ho) in ten_khong_dau(s["chu_tk"])):
                p["cho_ten_sk"] = dict(s=s, ten_tep=ten_tep)  # tài khoản đứng tên quán theo giấy phép, không có họ tên chủ hộ → hỏi, không từ chối
                self.gui(chat_id, f"File này đứng tên **{s['chu_tk']}**. Có phải hộ của {g} không?\n1 – Phải, đọc tiếp\n0 – Không phải")
                return
            self.gui(chat_id, f"Dạ file sao kê này đứng tên **{lk.che_ten_chu(s['chu_tk']).replace('*', '•')}**, không phải chủ hộ "
                              f"(**{lk.che_ten_chu(chu_ho).replace('*', '•')}**), nên em không ghi. Doanh thu của hộ chỉ tính tài khoản đứng "
                              f"tên chủ hộ – tài khoản người nhà thì {g} tự ghi khoản nào là tiền hàng nha.")
            return
        nh = self._nh_dang_noi_sao_ke(ma, s)
        if nh:
            self._doi_soat_sao_ke(chat_id, p, s, nh, now)
            return
        self._de_xuat_sao_ke(chat_id, p, s, ten_tep, now)

    def _nh_dang_noi_sao_ke(self, ma, s):
        """Ngân hàng ĐANG nối mà file sao kê là của nó (tên đúng "Ngân hàng A/B/C" hoặc trùng số tài khoản đã nối) → mã; không → None.
        So tên chặt (không dò chữ "a" trong tên như "Á Châu")."""
        dang = self.kn.da_ket_noi(ma)
        ten = bo_dau(s.get("ngan_hang") or "").lower()
        nh = next((m for m in MA_NH if ten in (f"ngan hang {m}", m)), None)
        if nh in dang:
            return nh
        if s.get("so_tk"):
            for x in self.kn.so_phu(ma):
                if s["so_tk"] in (re.sub(r"\D", "", str(x.get("stk") or "")), re.sub(r"\D", "", str(x.get("so_phu") or ""))):
                    return x["nh"]
        return None

    def _doi_soat_sao_ke(self, chat_id, p, s, nh, now):
        """File sao kê của ngân hàng ĐANG nối: không ghi thêm (đã tự tính), so từng khoản tiền vào với dữ liệu Xì Mi lấy từ ngân hàng."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        ten = ten_nh(nh)
        gd = self.kn.giao_dich_ho(ma, now)[0]
        tu, den = s["tu"], s["den"]
        a, b = datetime.combine(tu.date(), dtime(0, 0)), datetime.combine(den.date(), dtime(23, 59, 59))
        cua_nh = gd[gd["ma_nh"] == nh] if len(gd) else gd
        bat_dau = cua_nh["thoi_gian"].min().to_pydatetime() if len(cua_nh) else None
        xm = cua_nh[(cua_nh["thoi_gian"] >= a) & (cua_nh["thoi_gian"] <= b)] if len(cua_nh) else cua_nh
        xm_vao = [dict(thoi_gian=r.thoi_gian.to_pydatetime(), so_tien=int(r.so_tien), ma_gd=str(r.ma_gd), noi_dung=str(r.noi_dung))
                  for r in xm.itertuples()]
        sk_vao = [x for x in s["giao_dich"] if x["so_tien"] > 0]
        truoc = [x for x in sk_vao if bat_dau and x["thoi_gian"] < bat_dau]
        sk_vao = [x for x in sk_vao if x not in truoc]
        kq = sk.doi_soat(sk_vao, xm_vao)

        def dong(x):
            return (f"• {x['thoi_gian']:%d/%m %H:%M} · {nv_tien(x['so_tien'])}" + (f" · “{x['noi_dung'][:40]}”" if x.get("noi_dung") else ""))
        n_k, n_s = len(kq["khop"]), len(sk_vao)
        t = [f"🔎 **Đối soát sao kê {ten}** ({tu:%d/%m}–{den:%d/%m/%Y}) với dữ liệu em lấy thẳng từ {ten}:",
             f"• Tiền vào theo sao kê: **{nv_tien(kq['tong_sk'])}** ({n_s} khoản) · theo Xì Mi: **{nv_tien(kq['tong_xm'])}** "
             f"({len(xm_vao)} khoản)",
             f"{'✅' if n_k == n_s and not kq['chi_xi_mi'] else '⚠️'} Khớp **{n_k}/{n_s}** khoản."]
        if n_k == n_s and not kq["chi_xi_mi"]:
            t.append(f"Sổ của {g} **khớp hoàn toàn** với sao kê ngân hàng – không thiếu, không thừa khoản nào.")
        if kq["lech"]:
            t += ["", f"🚩 **Lệch số tiền – cùng mã giao dịch** ({len(kq['lech'])} khoản):"]
            t += [f"• {a_['thoi_gian']:%d/%m %H:%M} · mã {a_.get('ma_gd')}: file ghi **{nv_tien(a_['so_tien'])}**, {ten} ghi **{nv_tien(b_['so_tien'])}**"
                  for a_, b_ in kq["lech"][:6]]
            t.append(f"_Cùng một giao dịch mà số khác nhau → **file sao kê đã bị sửa**. Em giữ số của {ten} (lấy thẳng qua Open API)._")
        if kq["chi_sao_ke"]:
            t += ["", f"**Có trong sao kê mà em không thấy** ({len(kq['chi_sao_ke'])} khoản, "
                      f"{nv_tien(sum(x['so_tien'] for x in kq['chi_sao_ke']))}):"] + [dong(x) for x in kq["chi_sao_ke"][:6]]
            if len(kq["chi_sao_ke"]) > 6:
                t.append(f"• … và {len(kq['chi_sao_ke']) - 6} khoản nữa")
            t.append(f"_Có thể {ten} chưa trả hết dữ liệu cho em, hoặc file đã bị sửa. Em không tự cộng – {g} kiểm lại trong app {ten}._")
        if kq["chi_xi_mi"]:
            t += ["", f"**Em có mà sao kê không có** ({len(kq['chi_xi_mi'])} khoản, {nv_tien(sum(x['so_tien'] for x in kq['chi_xi_mi']))}):"]
            t += [dong(x) for x in kq["chi_xi_mi"][:6]] + ([f"• … và {len(kq['chi_xi_mi']) - 6} khoản nữa"] if len(kq["chi_xi_mi"]) > 6 else [])
            t.append(f"_Có thể file sao kê thiếu dòng (tải chưa đủ kỳ) hoặc đã bị sửa – số em lấy thẳng từ {ten} qua Open API._")
        if truoc:
            t.append(f"\n_{len(truoc)} khoản trước ngày {bat_dau:%d/%m/%Y} (ngân hàng chưa trả dữ liệu xa tới đó cho em) nên không so được._")
        t.append(f"\n_File này là của ngân hàng em **đang xem** nên em **không ghi thêm** – tiền ở {ten} em đã tự tính._")
        self.gui(chat_id, "\n".join(t))

    def _de_xuat_sao_ke(self, chat_id, p, s, ten_tep, now):
        """File sao kê của ngân hàng CHƯA nối: phân loại như mọi tài khoản, đưa bảng tóm tắt, chờ chủ hộ xác nhận rồi mới ghi
        (đã dặn "ghi" trong 3 phút thì ghi luôn). Gửi lại cùng file: dòng đã ghi thì bỏ qua."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        ten = s["ngan_hang"] or "Ngân hàng (file không ghi tên)"
        ma_sk = ma_sao_ke(s["ngan_hang"], s["so_tk"])
        da = {r[6] for r in (self.kn.sao_ke_cua(ma).get(ma_sk) or {}).get("dong", [])}
        moi = {self.kn.dong_luu(ma_sk, x, i)[6] for i, x in enumerate(s["giao_dich"])} - da
        if not moi:
            self.gui(chat_id, f"Dạ file sao kê **{ten}** này em **đã ghi rồi** (gửi lần trước) nên không ghi lại {g} ạ. Nhắn **xem sao kê** "
                              f"để xem các file đã gửi.")
            return
        pl = self.kn.phan_loai_sao_ke(ma, s)
        pl = pl[pl["ma_gd"].isin(moi)] if len(pl) else pl
        vao = sum(x["so_tien"] for x in s["giao_dich"] if x["so_tien"] > 0)
        ra = -sum(x["so_tien"] for x in s["giao_dich"] if x["so_tien"] < 0)

        def nhom(dk):
            x = pl[dk] if len(pl) else pl
            return int(x["so_tien"].sum()) if len(x) else 0, len(x)
        if len(pl):
            ban = pl["loai"] == "ban_hang"
            nguong = self.so.nguong_hoi(ma)
            th_ = nhom(ban & pl["xac_nhan"].isin(["qr_ghi_chu", "qr_quay"]))
            tg = nhom(ban & pl["xac_nhan"].isin(["mac_dinh", "chu_ho"]))
            rv, nt = nhom(ban & (pl["xac_nhan"] == "rut_vi")), nhom(ban & (pl["xac_nhan"] == "nop_tm"))
            san = nhom(pl["loai"] == "san_tmdt")
            tc, tt = nhom(pl["loai"] == "tu_chuyen"), nhom((pl["loai"] == "tu_chuyen") & (pl["xac_nhan"] == "trung_ten"))
            khac = [(ten_l, nhom(pl["loai"] == l)) for l, ten_l in (("hoan_tien", "hoàn tiền"), ("giai_ngan", "giải ngân"),
                                                                     ("ca_nhan", "tiền cá nhân (đã đánh dấu)"), ("thu_no", "khách trả nợ"))]
            lon = nhom(ban & (pl["xac_nhan"] == "mac_dinh") & (pl["so_tien"] >= nguong))
        else:
            th_ = tg = rv = nt = san = tc = tt = lon = (0, 0)
            khac, nguong = [], self.so.nguong_hoi(ma)
        dt = th_[0] + tg[0] + rv[0] + nt[0] + san[0]
        tam = tg[0] + rv[0] + nt[0]
        trung = sum(self.kn.dong_luu(ma_sk, x, i)[6] in da for i, x in enumerate(s["giao_dich"]))
        t = [f"📄 Em đọc được sao kê **{ten}**" + (f" · tài khoản •••{s['so_tk'][-4:]}" if s.get("so_tk") else "")
             + (f" · chủ TK {lk.che_ten_chu(s['chu_tk']).replace('*', '•')}" if s.get("chu_tk") else "")
             + f" · {s['tu']:%d/%m}–{s['den']:%d/%m/%Y}: **{len(s['giao_dich'])} giao dịch** (tiền vào {nv_tien(vao)}, tiền ra {nv_tien(ra)})"
             + (f" – {trung} dòng đã ghi lần trước, em bỏ qua" if trung else "") + ".", "",
             "Em phân loại tiền vào như mọi tài khoản em đang xem:",
             f"✅ Tiền hàng: **{nv_tien(th_[0] + tg[0])}** ({th_[1] + tg[1]} khoản) – {th_[1]} khoản có nội dung TIEN HANG, "
             f"{tg[1]} khoản khách tự gõ (tạm tính)"]
        if san[1]:
            t.append(f"🛒 Tiền sàn TMĐT: **{nv_tien(san[0])}** ({san[1]} lần) – vẫn là doanh thu, sàn đã khấu trừ thuế thay")
        if rv[1]:
            t.append(f"💳 Rút tiền ví về: **{nv_tien(rv[0])}** ({rv[1]} lần) → em sẽ hỏi {g} đã báo tiền ví chưa (khỏi cộng 2 lần)")
        if nt[1]:
            t.append(f"💵 Nộp tiền mặt vào: **{nv_tien(nt[0])}** ({nt[1]} lần) → em sẽ hỏi {g} đã ghi tiền mặt chưa")
        kh = [f"tự chuyển {nv_tien(tc[0])}" + (f" (trong đó {tt[1]} khoản chỉ trùng tên {g}, em sẽ hỏi)" if tt[1] else "")] if tc[1] else []
        kh += [f"{ten_l} {nv_tien(x[0])}" for ten_l, x in khac if x[1]]
        if kh:
            t.append("➖ Không tính doanh thu: " + "; ".join(kh))
        if lon[1]:
            t.append(f"❓ {lon[1]} khoản từ {nv_tien(nguong)} trở lên không rõ nguồn ({nv_tien(lon[0])}) → em sẽ hỏi từng khoản")
        t.append(f"→ Doanh thu cộng thêm: **{nv_tien(dt)}**" + (f" (trong đó {nv_tien(tam)} tạm tính, {g} trả lời câu hỏi là chính xác)" if tam else ""))
        if ct.TIN_GON:
            bo = [f"{nv_tien(x)} {ten_l}" for x, ten_l in ((tc[0], f"{g} tự chuyển"), *((x[0], ten_l) for ten_l, x in khac)) if x]
            t = [f"📄 Em đọc được sao kê **{ten}** từ {s['tu']:%d/%m} đến {s['den']:%d/%m/%Y}: **{len(s['giao_dich'])} giao dịch**"
                 + (f", {trung} dòng đã ghi lần trước em bỏ qua" if trung else "") + ".", f"✅ Tiền bán cộng thêm: **{nv_tien(dt)}**"]
            if bo:
                t.append("➖ Bỏ ra: " + ", ".join(bo))
            if lon[1]:
                t.append(f"❓ {lon[1]} khoản lớn em chưa chắc ({nv_tien(lon[0])}), ghi xong em hỏi")
            if s.get("trang") == "PDF":
                t.append("🧮 Em cộng lại, khớp với số tổng in trong file." if s.get("da_do") else f"⚠️ File không in số tổng nên em không dò lại được, {g} xem kỹ con số này giúp em.")
            if rv[1] or nt[1]:
                t.append("💳 Có khoản rút ví hoặc nộp tiền mặt, em hỏi lại để khỏi cộng hai lần")
        else:
            t.append(f"\nĐây là ngân hàng **chưa nối** với em: em ghi như {g} **tự khai** (file có thể bị sửa). Sau này nối được ngân hàng này "
                     f"thì em lấy thẳng từ ngân hàng.")
        p["cho_sk"] = dict(s=s, ten_tep=ten_tep)
        p["nut_cho"] = []
        ghi_luon = self.dong_ho_epoch() - (p.get("muon_ghi_anh") or -1e18) <= GIAY_NHO_LENH_GHI_ANH
        t.append(f"{G} đã dặn **ghi** nên em ghi luôn ⬇️" if ghi_luon else "\n👉 Nhắn **1** (hoặc **ghi**) – ghi vào sổ · **0** – không ghi")
        self.gui(chat_id, "\n".join(t))
        if ghi_luon:
            p["muon_ghi_anh"] = None  # lời dặn "ghi" dùng cho một file (ảnh thì giữ 3 phút vì Zalo gửi nhiều ảnh một lượt)
            self._tra_loi_sao_ke(chat_id, p, "1", now)

    def _tra_loi_sao_ke(self, chat_id, p, t, now):
        c = p["cho_sk"]
        g = HO_MAU[p["ho"]]["goi"]
        if t in _TU_KHONG_GHI_ANH or re.fullmatch(r"(thoi|khong|ko|dung)( ghi)?( nua)?( nha| nhe| a)?", t):
            p["cho_sk"] = None
            self.gui(chat_id, "Dạ em không ghi file sao kê này.")
            return True
        if _RE_XEM_SK_CHO.search(t):  # "liệt kê ra cho tôi", "khoản nào", "chi tiết" (Hùng test 26/12: trước đây bỏ luôn file)
            self.gui(chat_id, self._liet_ke_sao_ke(p, c["s"]))
            return True
        if not (t in _TU_GHI_ANH or la_lenh_ghi_anh(t)):
            p["cho_sk"] = None
            p["sk_vua_bo"] = dict(c, luc=self.dong_ho_epoch())  # nhắn "ghi sao kê" trong 30 phút là ghi, khỏi gửi lại file
            self.gui(chat_id, f"ℹ️ Em **chưa ghi** file sao kê {c['s'].get('ngan_hang') or ''} lúc nãy. Muốn ghi thì nhắn **ghi sao kê**, "
                              f"khỏi gửi lại file.")
            return False
        p["cho_sk"] = None
        self._ghi_sao_ke(chat_id, p, c["s"], c["ten_tep"], now)
        return True

    def _liet_ke_sao_ke(self, p, s):
        """Danh sách giao dịch của file sao kê đang chờ ghi: tiền vào (❓ = khoản lớn em chưa chắc), tiền ra. Tên người đã che."""
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        nguong = self.so.nguong_hoi(ma)
        try:
            pl = self.kn.phan_loai_sao_ke(ma, s)
            hoi = set(pl[(pl["loai"] == "ban_hang") & (pl["xac_nhan"] == "mac_dinh") & (pl["so_tien"] >= nguong)]["ma_gd"]) if len(pl) else set()
            ma_dong = [self.kn.dong_luu(ma_sao_ke(s["ngan_hang"], s["so_tk"]), x, i)[6] for i, x in enumerate(s["giao_dich"])]
        except Exception:  # noqa: BLE001 – không phân loại được vẫn liệt kê
            hoi, ma_dong = set(), [None] * len(s["giao_dich"])
        dong = []
        for x, mg in sorted(zip(s["giao_dich"], ma_dong), key=lambda z: z[0]["thoi_gian"], reverse=True)[:30]:
            ten = lk.che_ten_chu(x.get("ten_doi_ung") or "").replace("*", "•") if x.get("ten_doi_ung") else ""
            nd = f" “{x['noi_dung']}”" if x.get("noi_dung") else ""
            dau = "❓" if mg in hoi else ("➖" if x["so_tien"] < 0 else "•")
            dong.append(f"{dau} {x['thoi_gian']:%d/%m %H:%M} · {'−' if x['so_tien'] < 0 else '+'}{nv_tien(abs(x['so_tien']))}"
                        + (f" · {ten}" if ten else "") + nd)
        con = len(s["giao_dich"]) - len(dong)
        return (f"📄 **{s.get('ngan_hang') or 'File sao kê'}** – {len(s['giao_dich'])} giao dịch (mới nhất trước):\n" + "\n".join(dong)
                + (f"\n… và {con} giao dịch cũ hơn." if con > 0 else "")
                + (f"\n\n❓ = khoản từ {nv_tien(nguong)} em chưa chắc là tiền bán, ghi xong em hỏi từng khoản." if hoi else "")
                + f"\n\n👉 Nhắn **1** (hoặc **ghi**) – ghi vào sổ · **0** – không ghi")

    def _ghi_sao_ke(self, chat_id, p, s, ten_tep, now):
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        ma_sk, moi, trung = self.kn.luu_sao_ke(ma, s, ten_tep)
        ten = s["ngan_hang"] or "ngân hàng trong file"
        # khoản chủ hộ từng ghi từ ẢNH của cùng ngân hàng trong khoảng ngày của file → bỏ (file đủ và chuẩn hơn ảnh)
        nh_bd = bo_dau(s["ngan_hang"] or "").lower().replace("ngan hang", "").strip()
        bo = [m for m in self.so.ghi_tay(ma, s["tu"].date(), s["den"].date(), nguon="anh_nh")
              if nh_bd and str(m.get("dau_vet") or "").split("|")[0] == nh_bd]
        for m in bo:
            self.so.xoa_muc(ma, m["id"])
        gd = self.kn.giao_dich_ho(ma, now)[0]
        cua = gd[gd["ma_nh"] == ma_sk] if len(gd) else gd
        tu, den = tb.ky_thang(now)[:2]
        hoi = [x for x in tb.khoan_can_xem(gd, datetime.combine(s["tu"].date(), dtime(0)), now, nguong=self.so.nguong_hoi(ma),
                                           gioi_han=10_000) if str(x.get("ngan_hang")) == str(cua["ngan_hang_nhan"].iloc[0])] if len(cua) else []
        if ct.TIN_GON:
            self.gui(chat_id, f"✅ Đã ghi sao kê **{ten}**: {moi} giao dịch" + (f", {trung} dòng đã có từ trước" if trung else "") + ". Ghi nhầm thì nhắn **xóa sao kê vừa ghi**."
                              + (f"\n🧹 Em bỏ {len(bo)} khoản {g} từng ghi từ ảnh {ten} mấy ngày này, để khỏi cộng hai lần." if bo else ""))
            if hoi:  # hỏi luôn khoản lớn nhất, không bắt chủ quán nhớ thêm một câu lệnh
                xem = dl.gan_doan([dict(k, ma_nh=ma_sk) for k in hoi[:ct.SO_KHOAN_HOI_MOI_TOI]], self.ai if self.dung_ai and self._con_luot_ai(chat_id, now) else None)
                p["cho_tach"] = dict(ds=xem, i=0, n=len(xem), da=0, con_ngoai=len(hoi) - len(xem))
                self.gui(chat_id, tb.tin_hoi_khoan(xem[0], 1, len(xem), g, viet_hoa(g), self.so.tien_vi(ma), self.so.tien_mat(ma)))
            return
        self.gui(chat_id, f"✅ Đã ghi sao kê **{ten}**: **{moi} giao dịch** mới ({s['tu']:%d/%m}–{s['den']:%d/%m/%Y})"
                          + (f", {trung} dòng đã có từ trước" if trung else "") + ". Từ giờ sổ doanh thu, tách tiền hàng, thuế năm đều tính "
                          f"cả tài khoản này."
                          + (f"\n🧹 Em bỏ {len(bo)} khoản {g} từng ghi từ ảnh {ten} trong khoảng ngày này ({nv_tien(sum(m['so_tien'] for m in bo))}) "
                             f"– file sao kê đủ và chuẩn hơn, giữ cả hai là cộng 2 lần." if bo else "")
                          + (f"\n❓ Có **{len(hoi)} khoản** em cần {g} xác nhận → nhắn **xem khoản chưa rõ**." if hoi else "")
                          + "\n_Ghi nhầm thì nhắn **xóa sao kê vừa ghi**._")

    def _lenh_sao_ke(self, chat_id, p, lnh, now):
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        ds = self.kn.sao_ke_cua(ma)
        if lnh[0] == "huong_dan_sao_ke":
            self.gui(chat_id, f"Dạ {g} gửi **file sao kê Excel (.xlsx) hoặc CSV** vào đây (bấm kẹp giấy 📎 → chọn file) là em đọc liền:\n"
                              f"• Ngân hàng **chưa nối** với em → em phân loại tiền hàng / không phải tiền hàng rồi hỏi {g} có ghi vào sổ không.\n"
                              f"• Ngân hàng **đang nối** → em **đối soát**: so từng khoản với dữ liệu em lấy từ ngân hàng, báo khớp hay lệch.\n"
                              f"File PDF em chưa đọc được – trong app ngân hàng {g} chọn tải bản Excel nha.")
            return
        if lnh[0] == "xem_sao_ke":
            if not ds:
                self.gui(chat_id, f"Dạ {g} chưa gửi file sao kê nào. Gửi file Excel / CSV vào đây là em đọc nha.")
                return
            self.gui(chat_id, "📄 **File sao kê " + g + " đã gửi** (ngân hàng chưa nối):\n" + "\n".join(
                f"• {x.get('ten')} •••{str(x.get('so_tk') or '')[-4:]}: {len(x['dong'])} giao dịch "
                f"({x['dong'][0][0][8:10]}/{x['dong'][0][0][5:7]}–{x['dong'][-1][0][8:10]}/{x['dong'][-1][0][5:7]}/{x['dong'][-1][0][:4]})"
                for x in ds.values() if x.get("dong")) + "\n_Nhắn **xóa sao kê vừa ghi** hoặc **xóa sao kê** (xóa hết) khi cần._")
            return
        if not ds:
            self.gui(chat_id, f"Dạ {g} chưa gửi file sao kê nào nên không có gì để xóa.")
            return
        cach = lnh[1] if len(lnh) > 1 else None
        if cach == "vua":
            moi = max(ds, key=lambda k: ds[k].get("luc") or 0)
            n = self.kn.xoa_sao_ke(ma, moi, chi_lo_cuoi=True)
            self.gui(chat_id, f"Dạ em đã xóa **{n} giao dịch** của lần gửi sao kê **{ds[moi].get('ten')}** gần nhất.")
            return
        chon = [k for k, x in ds.items() if cach and bo_dau(cach).lower().replace("ngan hang", "").strip()
                in bo_dau(x.get("ten") or "").lower()] if cach else list(ds)
        if not chon:
            self.gui(chat_id, f"Dạ em không thấy sao kê **{cach}**. Nhắn **xem sao kê** để xem các file đã gửi nha.")
            return
        n = sum(self.kn.xoa_sao_ke(ma, k) for k in chon)
        self.gui(chat_id, f"Dạ em đã xóa sao kê **{', '.join(ds[k].get('ten') for k in chon)}** ({n} giao dịch). Sổ, thuế không tính các "
                          f"giao dịch đó nữa.")

    def _xu_ly_thoai(self, chat_id, p, url, now):
        if p["ho"] is None and not (self.btb and ct.TIN_GON):
            self._moi_lien_ket(chat_id, p, nhac_lai="Dạ mình liên kết tài khoản trước nha. Số điện thoại và mã nên **gõ chữ** "
                                                    "cho chắc, đừng gửi tin thoại.")
            return
        G = viet_hoa(HO_MAU[p["ho"]]["goi"]) if p["ho"] else "Bạn"  # người mới nói "tôi là Hạnh, bán bún bò": nghe rồi mở sổ luôn
        nho_ban_phim = (f"{G} bấm **micro trên bàn phím Zalo** rồi nói, Zalo sẽ tự chuyển thành chữ, "
                        "gửi giúp em nha. Cách này nhanh và chắc hơn tin thoại.")
        if not self.dung_ai:
            self.gui(chat_id, "Dạ hiện em chưa nghe được tin thoại. " + nho_ban_phim)
            return
        if not self._con_luot_ai(chat_id, now):
            self.gui(chat_id, f"Dạ hôm nay máy này đã dùng hết {ct.GIOI_HAN_AI_MOI_NGAY} lượt cần AI nên em chưa nghe tin thoại được. "
                     + nho_ban_phim)
            return
        self.so.them_luot_ai(chat_id, now.date())
        t0 = time.time()
        try:
            du_lieu, loai = self.api.tai_tep(url)
            kq = self.ai.chep_loi(du_lieu, mime_tin_thoai(loai, url), cho_toi_da=12)
        except Exception as e:  # noqa: BLE001
            print(f"Lỗi chép tin thoại: {type(e).__name__}: {str(e)[:150]}", flush=True)
            self.gui(chat_id, "Dạ em chưa nghe được tin thoại này. " + nho_ban_phim)
            return
        ms = int((time.time() - t0) * 1000)
        van_ban, nghe_ro = kq.get("van_ban", ""), kq.get("nghe_ro", True)
        vet = [("1. Giọng nói → chữ (Gemini, tin thoại Zalo)", dict(van_ban=van_ban, nghe_ro=nghe_ro, thoi_gian_ms=ms))]
        if not van_ban or not nghe_ro:
            self.gui(chat_id, "Dạ em nghe chưa rõ. " + nho_ban_phim)
            return
        self._xu_ly_chu(chat_id, p, van_ban, now, vet_truoc=vet, ms_truoc=ms, mo_dau=f"🎙️ _Em nghe:_ “{van_ban}”\n\n")

    # ---------- bên thứ ba: kết nối / xem / thu hồi ngân hàng (lệnh xử lý bằng quy tắc, không qua AI)
    def _lenh_ngan_hang(self, chat_id, p, cau, t, now):
        """Trả True nếu tin nhắn là lệnh về ngân hàng (đã trả lời); False để xử lý như câu hỏi thường."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        if p.get("kn") and self._buoc_ket_noi(chat_id, p, cau, t, now):  # đang dở bước kết nối (số điện thoại, số tài khoản, mã)
            return True
        if p.get("cho_thu_hoi"):  # đang chờ xác nhận thu hồi
            nh, p["cho_thu_hoi"] = p["cho_thu_hoi"], None
            if t in ("1", "thu hoi", "dong y", "co", "ok", "oke", "xac nhan", "u", "uh", "dung"):
                self._thu_hoi(chat_id, p, nh)
                return True
            if t in ("2", "giu", "giu lai", "khong", "thoi", "ko", "khoi", "dung thu hoi"):
                self.gui(chat_id, f"Dạ em vẫn giữ kết nối **{ten_nh(nh)}** nha.")
                return True
        if p.get("cho_nh"):  # đang chờ chọn ngân hàng (nhắn số hoặc tên)
            cho, p["cho_nh"] = p["cho_nh"], None
            nh = None
            nhieu = chon_nhieu_nh(t) if cho["viec"] == "ket_noi" else None
            if nhieu:  # "1 và 2", "cả 3": kết nối lần lượt
                return self._ket_noi_lan_luot(chat_id, p, nhieu)
            if t.isdigit() and 1 <= int(t) <= len(cho["ds"]):
                nh = cho["ds"][int(t) - 1]
            elif len(t.split()) <= 4:
                nh = tim_ngan_hang(t)
            if nh:
                p["hang_nh"] = None
                return self._viec_ngan_hang(chat_id, p, cho["viec"], nh)
            if re.fullmatch(r"[\d\s,.;&+/-]+", t):  # nhắn số nhưng không có trong danh sách ("4", "0")
                p["cho_nh"] = cho
                self.gui(chat_id, f"Dạ {g} nhắn số từ **1** tới **{len(cho['ds'])}** giúp em nha"
                                  + (" (nhiều ngân hàng thì nhắn kiểu **1 và 2**)." if cho["viec"] == "ket_noi" else "."))
                return True
        # khách lỡ kèm số điện thoại ("kết nối ngân hàng C số 09…") → bỏ số đi rồi hiểu lệnh. Luồng chuyển hướng không cần số:
        # ngân hàng nhận ra khách qua bước đăng nhập trên trang của ngân hàng.
        t_bo_sdt, _ = tach_sdt(t)
        if t_bo_sdt.startswith("ket noi") and (nhieu := chon_nhieu_nh(t_bo_sdt)):  # "kết nối ngân hàng A và B"
            return self._ket_noi_lan_luot(chat_id, p, nhieu)
        lnh = lenh_ngan_hang(t_bo_sdt)
        m = _RE_GIA_HAN.match(t_bo_sdt) if not lnh else None
        if m:  # "gia hạn ngân hàng A" = kết nối lại ngân hàng đó (chỉ khi sắp hết hạn)
            lnh = ("ket_noi", tim_ngan_hang(m.group("nh") or ""))
        if not lnh:
            return False
        viec, nh = lnh
        if viec == "xem":
            self.gui(chat_id, self._mo_ta_ket_noi(ma))
            return True
        if nh is None:
            ds = MA_NH if viec == "ket_noi" else self.kn.da_ket_noi(ma)
            if not ds:
                self.gui(chat_id, f"Dạ hiện {g} chưa cho em xem ngân hàng nào nên không có gì để thu hồi.")
                return True
            dk = set(self.kn.da_ket_noi(ma))
            p["cho_nh"] = dict(viec=viec, ds=list(ds))
            dong = "\n".join(f"{i} – {ten_nh(x)}" + (" (đã kết nối)" if viec == "ket_noi" and x in dk else "")
                             for i, x in enumerate(ds, 1))
            self.gui(chat_id, f"{G} muốn {'kết nối' if viec == 'ket_noi' else 'thu hồi'} ngân hàng nào?\n\n👉 Nhắn số để chọn:\n{dong}"
                     + ("\n\n_Nhiều ngân hàng thì nhắn kiểu **1 và 2**, em làm lần lượt từng ngân hàng._" if viec == "ket_noi" else ""))
            return True
        return self._viec_ngan_hang(chat_id, p, viec, nh)

    def _viec_ngan_hang(self, chat_id, p, viec, nh):
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        ten = ten_nh(nh)
        if viec == "ket_noi":
            da = next((x for x in self.kn.mo_ta_ket_noi(ma) if x["nh"] == nh), None)
            gia_han = bool(da) and da["con_ngay"] < ct.NGAY_NHAC_HET_HAN[0]
            if da and not gia_han:
                self.gui(chat_id, f"Dạ **{ten}** đã kết nối rồi {g}, quyền xem còn tới **{ngay_vn(da['het_han'])}** "
                                  f"({da['con_ngay']} ngày). Còn {ct.NGAY_NHAC_HET_HAN[0]} ngày em sẽ nhắc {g} gia hạn.")
                return True
            return self._bat_dau_ket_noi(chat_id, p, nh, gia_han=da["con_ngay"] if gia_han else None)
        if viec == "thu_hoi":
            if nh not in self.kn.da_ket_noi(ma):
                self.gui(chat_id, f"Dạ em đang không xem **{ten}** nên không có gì để thu hồi.")
                return True
            p["cho_thu_hoi"] = nh
            self.gui(chat_id, f"{G} muốn **thu hồi** quyền xem **{ten}** của em? Thu hồi xong em không đọc dữ liệu ở đó nữa; "
                              f"muốn cho xem lại thì kết nối lại.\n\n👉 Nhắn số để chọn:\n1 – Thu hồi\n2 – Giữ lại")
            return True
        return False

    def _ket_noi_lan_luot(self, chat_id, p, ds, tiep_sau=None):
        """Khách chọn nhiều ngân hàng một lúc ("1 và 2"): mỗi ngân hàng một kiểu đồng ý riêng (đường dẫn / duyệt trong app / mã qua
        tin nhắn), làm song song dễ rối và lẫn mã → kết nối LẦN LƯỢT: bắt đầu ngân hàng đầu, các ngân hàng sau xếp hàng
        (p['hang_nh']); ngân hàng trước kết nối xong thì em tự chuyển sang ngân hàng sau. Ngân hàng đã kết nối (còn hạn dài) thì
        bỏ qua. tiep_sau: tên ngân hàng vừa xong (đang chuyển sang ngân hàng kế) hoặc None (khách vừa chọn)."""
        ma = p.get("ho")
        g = HO_MAU[ma]["goi"] if ma else "bạn"
        G = viet_hoa(g)
        da = {x["nh"] for x in self.kn.mo_ta_ket_noi(ma) if x["con_ngay"] >= ct.NGAY_NHAC_HET_HAN[0]} if ma else set()
        bo = [nh for nh in ds if nh in da]
        con = [nh for nh in ds if nh not in da]
        p["cho_nh"], p["hang_nh"] = None, None
        if not ma:
            self.kn.huy_cho(chat_id=chat_id)
            p["lk"] = {"buoc": "chon_nh"}
        ghi_bo = (f"**{', '.join(ten_nh(x) for x in bo)}** đã kết nối rồi nên em bỏ qua. ") if bo else ""
        if not con:
            self.gui(chat_id, f"Dạ {ghi_bo}Không còn ngân hàng nào cần kết nối {g} ạ.")
            return True
        if tiep_sau:
            dau = f"➡️ Xong **{tiep_sau}**. {ghi_bo}Giờ tới **{ten_nh(con[0])}** nha {g}:"
        elif len(con) == 1:
            dau = f"Dạ {ghi_bo}".strip() if ghi_bo else ""
        else:
            dau = (f"Dạ {ghi_bo}em kết nối **lần lượt từng ngân hàng** vì mỗi ngân hàng một kiểu đồng ý riêng: làm **{ten_nh(con[0])}** "
                   f"trước, xong em chuyển sang " + " rồi ".join(f"**{ten_nh(x)}**" for x in con[1:]) + " liền.")
        if dau:
            self.gui(chat_id, dau)
        if len(con) > 1:
            p["hang_nh"] = dict(dang=con[0], con=con[1:])
        if ma:
            return self._viec_ngan_hang(chat_id, p, "ket_noi", con[0])
        return self._bat_dau_ket_noi(chat_id, p, con[0])

    def _bo_anh_trung(self, chat_id, p, nh, now):
        """Vừa kết nối ngân hàng `nh`: các khoản chủ hộ từng GHI TỪ ẢNH lịch sử của chính ngân hàng đó (nguồn anh_nh – lúc ngân
        hàng còn chưa nối) nay ngân hàng trả thẳng → giữ cả hai là cộng doanh thu 2 lần. Bỏ các khoản ghi từ ảnh của ngân hàng này
        từ ngày đầu tiên ngân hàng có dữ liệu trở đi (số ngân hàng là chuẩn, ảnh sửa được); khoản cũ hơn ngân hàng không trả thì
        giữ. Khoản ghi từ ảnh không rõ ngân hàng: chỉ bỏ khi trùng đúng ngày, giờ, số tiền một khoản vào của ngân hàng vừa nối."""
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        ten = ten_nh(nh)
        sao_ke = {k: x for k, x in self.kn.sao_ke_cua(ma).items() if bo_dau(x.get("ten") or "").lower() in (f"ngan hang {nh}", nh)}
        ds = self.so.ghi_tay(ma, nguon="anh_nh")
        if not ds and not sao_ke:
            return
        nh_bd = bo_dau(ten).lower().replace("ngan hang", "").strip()
        gd = self.kn.giao_dich_ho(ma, now)[0]
        if sao_ke:  # file sao kê chủ hộ gửi lúc ngân hàng này chưa nối → bỏ phần ngân hàng nay trả thẳng
            api_nh = gd[gd["ma_nh"] == nh] if len(gd) else gd
            if len(api_nh):
                tu_api = api_nh["thoi_gian"].min().date().isoformat()
                n = sum(self.kn.cat_sao_ke_tu(ma, k, tu_api) for k in sao_ke)
                if n:
                    self.gui(chat_id, f"🧹 **{ten}** giờ đã nối nên em bỏ **{n} giao dịch** trong file sao kê {ten} {g} gửi trước đây (từ "
                                      f"{tu_api[8:10]}/{tu_api[5:7]}/{tu_api[:4]}): số liệu giờ lấy thẳng từ ngân hàng, giữ cả hai là cộng 2 lần.")
                    gd = self.kn.giao_dich_ho(ma, now)[0]
        if not ds:
            return
        vao = gd[(gd["ma_nh"] == nh) & (gd["so_tien"] > 0)] if len(gd) and "ma_nh" in gd else gd.iloc[0:0]
        tu = vao["thoi_gian"].min().date().isoformat() if len(vao) else None
        co = {(r.thoi_gian.date().isoformat(), f"{r.thoi_gian:%H:%M}", int(r.so_tien)) for r in vao.itertuples()}
        bo, giu = [], []
        for m in ds:
            phan = str(m.get("dau_vet") or "").split("|")
            if len(phan) != 4:
                continue
            if phan[0] and phan[0] == nh_bd:
                (bo if tu and m["ngay"] >= tu else giu).append(m)
            elif not phan[0] and phan[3].isdigit() and (phan[1], phan[2], int(phan[3])) in co:
                bo.append(m)
        for m in bo:
            self.so.xoa_muc(ma, m["id"])
        if bo:
            self.gui(chat_id, f"🧹 **{ten}** giờ đã nối nên em **bỏ {len(bo)} khoản, {nv_tien(sum(int(m['so_tien']) for m in bo))}** "
                              f"{g} từng ghi từ ảnh của {ten}: số liệu giờ lấy thẳng từ ngân hàng, giữ cả hai là bị cộng 2 lần."
                              + (f"\n_Em giữ lại {len(giu)} khoản ghi từ ảnh trước ngày {tu[8:10]}/{tu[5:7]}/{tu[:4]} vì {ten} chưa trả "
                                 f"dữ liệu xa tới đó._" if giu else ""))

    def _bo_hang(self, chat_id, p, nh):
        """Ngân hàng đang làm trong hàng đợi (chọn nhiều ngân hàng) KHÔNG kết nối được (từ chối, hết hạn, sai mã quá số lần…):
        dừng hàng đợi, nói các ngân hàng còn lại để khách tự làm sau – không tự nhảy sang ngân hàng khác khi khách còn đang dở."""
        h = p.get("hang_nh")
        if not h or h.get("dang") != nh:
            return
        p["hang_nh"] = None
        con = " và ".join(f"**{ten_nh(x)}**" for x in h["con"])
        cach = (" hoặc ".join(f"**{MA_NH.index(x) + 1}**" for x in h["con"]) if not p.get("ho") else
                " / ".join(f"**kết nối ngân hàng {ten_nh(x).replace('Ngân hàng ', '')}**" for x in h["con"]))
        self.gui(chat_id, f"_Còn {con} chưa kết nối. Muốn làm tiếp thì nhắn {cach}._")

    # ---------- kết nối ngân hàng theo KIỂU ĐỒNG Ý của từng ngân hàng (A chuyển hướng, B duyệt trên app, C mã qua tin nhắn)
    @staticmethod
    def _chon_nh_tu_tin(t):
        """Tin chọn ngân hàng khi chưa liên kết: '1' / '2' / '3', hoặc 'ngân hàng B', 'nh c'. Không phải → None."""
        if t in {str(i) for i in range(1, len(MA_NH) + 1)}:
            return MA_NH[int(t) - 1]
        if len(t.split()) <= 5 and ("ngan hang" in t or t.startswith("nh ") or t.startswith("ket noi")):
            lnh = lenh_ngan_hang(t)
            return (lnh[1] if lnh and lnh[0] == "ket_noi" else None) or tim_ngan_hang(t.replace("ket noi", "").strip())
        return None

    def _bat_dau_ket_noi(self, chat_id, p, nh, gia_han=None):
        """Bắt đầu kết nối ngân hàng `nh` theo kiểu của ngân hàng đó. Máy chưa liên kết (p['ho'] None) cũng dùng được: Xì Mi nhận
        ra hộ từ tên chủ tài khoản ngân hàng trả về. gia_han: số ngày quyền cũ còn lại (đang gia hạn) hoặc None."""
        ma = p.get("ho")
        g = HO_MAU[ma]["goi"] if ma else "bạn"
        G, ten = viet_hoa(g), ten_nh(nh)
        kieu = KIEU_DONG_Y.get(nh, "chuyen_huong")
        dau = (f"Dạ đây là {'đường dẫn' if kieu == 'chuyen_huong' else 'bước'} **gia hạn** quyền xem **{ten}** (quyền cũ còn "
               f"{gia_han} ngày; {g} đồng ý xong em mới bỏ quyền cũ, không bị gián đoạn).\n\n" if gia_han is not None else "")
        demo = urlsplit(url_ngan_hang()).hostname in ("localhost", "127.0.0.1") or not ma
        if kieu == "chuyen_huong":
            try:
                kq = self.kn.bat_dau(ma, nh, chat_id)
            except LoiApi as e:
                self.gui(chat_id, f"Dạ em chưa tạo được đường dẫn tới {ten} ({e.thong_diep}). {G} thử lại sau nha.")
                return True
            p["kn"] = dict(nh=nh, buoc="cho")
            if ct.TIN_GON:
                self.gui(chat_id, dau + f"Dạ {g} bấm đường dẫn ngay dưới, đăng nhập **{ten}** rồi bấm **Đồng ý**. Xong em nhắn liền.\n\n"
                                        f"🔒 Mật khẩu chỉ nhập trong app ngân hàng, đừng nhắn vào đây. Đường dẫn dùng **1 lần**, trong **10 phút**. Em xem tối đa "
                                        f"**180 ngày**, {g} gỡ lúc nào cũng được."
                                  + (f"\n_(Bản demo: bấm trên laptop của đội, app {ten} mở ở điện thoại giả lập.)_" if demo else ""))
                self.gui_thuong(chat_id, kq["url"])
                return True
            self.gui(chat_id, f"{dau or f'Dạ {g} bấm đường dẫn bên dưới để mở **{ten}** và đồng ý cho em xem nha.'}\n\n"
                              f"1️⃣ Bấm đường dẫn → **app {ten}** trên điện thoại tự mở (máy chưa cài app thì mở trang web của {ten}).\n"
                              f"2️⃣ Đăng nhập {ten} (vân tay hoặc mật khẩu – chỉ nhập trong app / trang ngân hàng, **không nhắn vào Zalo**).\n"
                              f"3️⃣ {ten} hiện: Xì Mi xin **xem** tài khoản và lịch sử giao dịch trong **180 ngày** → bấm **Đồng ý**.\n"
                              f"4️⃣ {ten} báo kết quả về Xì Mi, em nhắn {g} ngay trong Zalo.\n\n"
                              f"🔒 Đường dẫn dùng **1 lần**, trong **10 phút**. Em chỉ gửi đường dẫn khi {g} nhắn **kết nối ngân hàng**; "
                              f"tin nào khác gửi link bắt đăng nhập ngân hàng là giả mạo."
                              + (f"\n\n_(Bản demo: bấm đường dẫn ngay trên laptop của đội – app {ten} mở trên **điện thoại giả lập** "
                                 f"trong tab App ngân hàng; không mở điện thoại giả lập thì trang web {ten} mở ra.)_" if demo else ""))
            self.gui_thuong(chat_id, kq["url"])
            return True
        if kieu == "tren_app":
            p["kn"] = dict(nh=nh, buoc="sdt")
            self.gui(chat_id, f"{dau}Dạ {ten} cho {g} **duyệt ngay trong app {ten}**. {G} nhắn em **số điện thoại** đăng ký app "
                              f"{ten} nha (vd 0900 000 001).\n\n_Em chỉ dùng số này để {ten} biết gửi yêu cầu tới app nào. Mật khẩu, "
                              f"mã PIN thì không bao giờ nhắn vào Zalo._"
                              + ("\n_(Bản demo: số của chị Lan là 0900 000 001.)_" if demo else ""))
            return True
        p["kn"] = dict(nh=nh, buoc="stk")
        vd = TAI_KHOAN_NH["lan"].get(nh, "")
        self.gui(chat_id, f"{dau}Dạ {ten} xác nhận bằng **mã gửi qua tin nhắn**. {G} nhắn em **số tài khoản** của {g} ở {ten} nha "
                          f"(in trên thẻ, hoặc xem trong app {ten}).\n\n_{ten} sẽ nhắn mã tới **số điện thoại {g} đăng ký ở ngân hàng** – "
                          f"em không biết số đó, cũng không cần biết._"
                          + (f"\n_(Bản demo: tài khoản {ten} của chị Lan là {vd[:4]} {vd[4:7]} {vd[7:]}.)_" if demo and vd else ""))
        return True

    def _buoc_ket_noi(self, chat_id, p, cau, t, now):
        """Tin nhắn khi đang dở một bước kết nối (p['kn']). Trả True nếu đã xử lý; False để tin đi tiếp như câu hỏi thường (chỉ
        khi máy đã liên kết: đang chờ mã mà chủ hộ hỏi câu khác thì vẫn trả lời câu đó)."""
        kn = p["kn"]
        nh, ma = kn["nh"], p.get("ho")
        g = HO_MAU[ma]["goi"] if ma else "bạn"
        G, ten, ngan = viet_hoa(g), ten_nh(nh), ten_nh(nh).replace("Ngân hàng ", "")
        so = re.sub(r"\D", "", cau or "")
        # tin là một dãy số (có thể kèm vài chữ như “mã là”, “số tk”) – không phải câu hỏi chứa số như “khoản 150 ngàn vô chưa”
        la_day_so = bool(so) and len(re.sub(r"[\d\s.\-+]", "", cau or "")) <= 10
        lam_lai = f"nhắn **{MA_NH.index(nh) + 1}**" if not ma else f"nhắn **kết nối ngân hàng {ngan}**"
        if kn["buoc"] == "sdt":
            sdt, _ = lk.chuan_sdt(cau)
            if not sdt:
                if ma and not la_day_so:
                    return False
                self.gui(chat_id, f"Dạ em chưa thấy **số điện thoại** (10 số, vd 0900 000 001) để {ten} gửi yêu cầu tới app. "
                                  f"{G} nhắn lại giúp em nha.")
                return True
            try:
                kq = self.kn.bat_dau_app(ma, nh, sdt, chat_id)
            except LoiApi as e:
                if e.ma != "khong_co_tai_khoan":
                    self.gui(chat_id, f"Dạ {ten} đang bận ({e.thong_diep}). {G} thử lại sau ít phút nha.")
                    return True
                self.gui(chat_id, f"Dạ số {lk.che_sdt(sdt)} **chưa đăng ký app {ten}**. {G} kiểm lại rồi nhắn số khác nha"
                                  + (", hoặc nhắn số khác trong danh sách để chọn ngân hàng khác." if not ma else "."))
                return True
            kn.update(buoc="cho", so_khop=kq["so_khop"])
            self.gui(chat_id, f"📲 Em vừa gửi yêu cầu sang **app {ten}** trên điện thoại số {kq['sdt_che']}.\n\n"
                              f"🔢 Số khớp: **{kq['so_khop']}**\n\n"
                              f"1️⃣ Mở thông báo của {ten} (hoặc mở app {ten}) rồi đăng nhập.\n"
                              f"2️⃣ App hiện yêu cầu của **Xì Mi** kèm 3 số → chọn đúng số **{kq['so_khop']}**.\n"
                              f"3️⃣ Nhập **mã PIN** của app để đồng ý (chỉ nhập trong app, **không nhắn vào Zalo**).\n\n"
                              f"Yêu cầu tự hủy sau **5 phút**; {g} duyệt xong em báo ngay.\n"
                              f"⚠️ App không có số **{kq['so_khop']}** thì bấm **Từ chối**: đó không phải yêu cầu của em.")
            return True
        if kn["buoc"] == "stk":
            if not la_day_so or len(so) < 6 or len(so) > 19:
                if ma and not la_day_so:
                    return False
                self.gui(chat_id, f"Dạ em cần **số tài khoản** của {g} ở {ten} (dãy số in trên thẻ / trong app {ten}). "
                                  f"{G} nhắn lại giúp em nha.")
                return True
            try:
                kq = self.kn.bat_dau_otp(ma, nh, so, chat_id)
            except LoiApi as e:
                if e.ma != "khong_tim_thay_tk":
                    self.gui(chat_id, f"Dạ {ten} đang bận ({e.thong_diep}). {G} thử lại sau ít phút nha.")
                    return True
                self.gui(chat_id, f"Dạ {ten} báo **không có tài khoản số {so}**. {G} kiểm lại số tài khoản rồi nhắn lại nha.")
                return True
            kn.update(buoc="otp", sdt_che=kq["sdt_che"])
            self.gui(chat_id, f"📩 {ten} vừa nhắn **mã 6 số** tới số điện thoại {kq['sdt_che']} {g} đăng ký ở ngân hàng.\n"
                              f"{G} mở **tin nhắn** trên điện thoại rồi nhắn **6 số** đó vào đây cho em nha (mã dùng trong **5 phút**).\n\n"
                              f"🔒 Mã này chỉ để **cho em xem** tài khoản: tin của {ten} phải ghi rõ “cho XI MI XEM”. Em **không bao "
                              f"giờ** hỏi mã chuyển tiền hay mật khẩu – tin nào ghi chuyển tiền thì đừng đưa mã cho ai.")
            return True
        if kn["buoc"] == "otp":
            if not la_day_so or len(so) != 6:
                if ma and not la_day_so:
                    return False
                self.gui(chat_id, f"Dạ em đang chờ **mã 6 số** {ten} vừa nhắn tới số {kn.get('sdt_che', '')}. {G} nhắn đúng 6 số đó "
                                  f"nha. Chưa thấy tin thì {lam_lai} để em xin mã mới.")
                return True
            ev = self.kn.xac_nhan_otp(chat_id, so)
            if ev is None:
                p["kn"] = None
                self.gui(chat_id, f"Dạ mã này hết hiệu lực rồi. {G} {lam_lai} để em xin {ten} mã mới nha.")
                self._bo_hang(chat_id, p, nh)
            elif ev["ket_qua"] == "sai_otp":
                self.gui(chat_id, f"Dạ mã **chưa đúng** (còn {ev['con_lai']} lần thử). {G} xem lại **tin nhắn mới nhất** của {ten} rồi "
                                  "nhắn lại 6 số nha.")
            elif ev["ket_qua"] in ("otp_khoa", "otp_het_han"):
                p["kn"] = None
                ly = "nhập sai 5 lần nên " + ten + " đã **hủy mã**" if ev["ket_qua"] == "otp_khoa" else "mã đã **hết hạn** (quá 5 phút)"
                self.gui(chat_id, f"Dạ {ly}. {G} {lam_lai} để nhận mã mới nha.")
                self._bo_hang(chat_id, p, nh)
            else:
                self._bao_su_kien_ket_noi(chat_id, p, ev, now)
            return True
        # buoc == "cho": đang chờ ngân hàng báo (đường dẫn A, yêu cầu trên app B)
        if ma:
            return False
        viec = (f"{g} duyệt trong app {ten}, chọn số **{kn.get('so_khop')}**" if KIEU_DONG_Y.get(nh) == "tren_app" else
                f"{g} bấm đường dẫn em gửi, rồi bấm Đồng ý trong {ten}")
        self.gui(chat_id, f"Dạ em đang chờ {ten} báo kết quả ({viec}). Xong là em nhắn liền.\n\n_Muốn chọn ngân hàng khác thì nhắn "
                          f"số {', '.join(str(i) for i in range(1, len(MA_NH) + 1))}._")
        return True

    def _buoc_lien_ket_btb(self, chat_id, p, cau, now):
        """Máy Zalo chưa liên kết (bên thứ ba): chọn một ngân hàng rồi đồng ý theo kiểu của ngân hàng đó; ngân hàng trả tên chủ
        tài khoản → Xì Mi nhận ra hộ. Giữ đường cũ (số điện thoại + mã liên kết, mã trên phiếu giám khảo) nhưng không mời."""
        t = chuan_lenh(cau)
        lkp = p.get("lk") or {}
        if ct.TIN_GON and lkp.get("buoc") == "ma" and self._mo_so(chat_id, p, cau, chuan_lenh(chuan_viet_tat(cau)), now):
            return  # đang bị hỏi mã mà khách kể "anh Ba bán cơm", "tiền mặt 2 triệu": mở sổ, không để kẹt
        if lkp.get("buoc") == "ma":  # đường cũ đang dở: đã nhắn số điện thoại, đang chờ mã liên kết
            self._buoc_lien_ket(chat_id, p, cau, now)
            return
        if ct.TIN_GON:  # chưa nối ngân hàng vẫn trả lời: em là ai, có tốn tiền không, có phải lừa đảo không…
            t = chuan_lenh(chuan_viet_tat(cau))
            if self._mo_so(chat_id, p, cau, t, now):  # mở sổ, ghi sổ luôn mà không cần nối ngân hàng (ho_moi.py)
                return
            lkp = p.get("lk") or {}
            thu = t in ("xem thu", "dung thu", "vi du", "xem vi du", "thu di", "demo")
            khoa = None if thu else hd.tim(t, cau)
            if not (thu or khoa) and self.dung_ai and len(t.split()) >= 3 and not self._chon_nh_tu_tin(t) and not chon_nhieu_nh(t) and self._con_luot_ai(chat_id, now):
                khoa = hd.chon_bang_ai(an_toan.che_dinh_danh(cau)[0], self.ai)  # câu hỏi lạ: AI chọn câu trả lời soạn sẵn đúng ý
                self.so.them_luot_ai(chat_id, now.date())
            if thu or khoa:
                p["lk"] = p.get("lk") or {"buoc": "chon_nh"}
                if thu:
                    self.gui(chat_id, hd.CAU_XEM_THU.format(g="bạn", G="Bạn"))
                else:
                    self._hoi_dap(chat_id, p, cau, t, now, khoa)
                return
        nhieu = chon_nhieu_nh(t)
        if nhieu:  # "1 và 2", "cả 3": kết nối lần lượt
            self._ket_noi_lan_luot(chat_id, p, nhieu)
            return
        nh = self._chon_nh_tu_tin(t)
        if nh and lkp:
            self.kn.huy_cho(chat_id=chat_id)
            p["hang_nh"] = None
            self._bat_dau_ket_noi(chat_id, p, nh)
            return
        if p.get("kn") and self._buoc_ket_noi(chat_id, p, cau, t, now):
            return
        sdt, _ = lk.chuan_sdt(cau)
        ma_so = lk.tach_ma(cau)
        if sdt:  # đường cũ: số điện thoại (+ mã liên kết)
            p["lk"] = None
            self._buoc_lien_ket(chat_id, p, cau, now)
            return
        ho_phieu = next((m for m, h in list(lk.HO_LIEN_KET.items()) if h["ma_phieu"] == ma_so), None) if ma_so else None
        if ct.TIN_GON and ma_so and not ho_phieu:
            if self._nhan_ma_moi(chat_id, p, ma_so, now):  # mã chủ quán mời người nhà
                return
            if len(re.sub(r"[^A-Za-z0-9]", "", cau or "")) <= 10:  # cả tin là một mã mà không đúng: đếm sai, 5 lần thì khóa 10 phút
                p["sai"] = p.get("sai", 0) + 1
                if p["sai"] >= lk.SO_LAN_SAI_TOI_DA:
                    p["khoa_den"], p["sai"] = self.dong_ho() + lk.THOI_GIAN_KHOA, 0
                    self._bao_khoa(chat_id, p["khoa_den"])
                    return
                self.gui(chat_id, f"Mã này **chưa đúng** (còn {lk.SO_LAN_SAI_TOI_DA - p['sai']} lần thử). Bạn xem lại tin chủ quán gửi nha.")
                p["lk"] = p.get("lk") or {"buoc": "chon_nh"}
                return
        if ho_phieu and self.cho_phep_ma_phieu:  # mã trên phiếu giám khảo
            self._kiem_ma(chat_id, p, lk.HO_LIEN_KET[ho_phieu]["sdt"], ma_so, now)
            return
        if nh:  # tin đầu tiên đã là “1”, “ngân hàng C”: bắt đầu luôn
            p["lk"] = {"buoc": "chon_nh"}
            p["hang_nh"] = None
            self._bat_dau_ket_noi(chat_id, p, nh)
            return
        self._moi_lien_ket(chat_id, p, nhac_lai=("Dạ câu này em cần có sổ của bạn mới trả lời được. Nhắn **mở sổ** để dùng luôn, hoặc **xem thử** để coi trước." if ct.TIN_GON else
                                                 "Dạ mình cần cho em **xem một ngân hàng** trước thì em mới trả lời được nha.") if lkp else "")

    def _bao_su_kien_ket_noi(self, chat_id, p, e, now):
        """Báo kết quả một lần kết nối; khách đã chọn nhiều ngân hàng (hàng đợi p['hang_nh']) thì kết nối xong ngân hàng này em
        tự chuyển sang ngân hàng kế, không xong thì dừng hàng đợi và nói các ngân hàng còn lại."""
        h = p.get("hang_nh")
        self._bao_su_kien_ket_noi_mot(chat_id, p, e, now)  # máy chưa liên kết: kết nối xong thì phiên được làm mới (mất hàng đợi)
        if e["ket_qua"] in ("da_ket_noi", "da_gia_han") and p.get("ho"):
            try:
                self._bo_anh_trung(chat_id, p, e["nh"], now)
            except Exception as loi:  # noqa: BLE001 – dọn trùng lỗi không được chặn báo kết nối / hàng đợi
                print(f"Không dọn được khoản ghi từ ảnh trùng ngân hàng vừa nối: {loi}", flush=True)
        if not h or h.get("dang") != e.get("nh"):
            return
        if e["ket_qua"] in ("da_ket_noi", "da_gia_han") and p.get("ho"):
            p["hang_nh"] = None
            self._ket_noi_lan_luot(chat_id, p, h["con"], tiep_sau=ten_nh(e["nh"]))
            return
        p["hang_nh"] = h
        self._bo_hang(chat_id, p, e["nh"])

    def _bao_su_kien_ket_noi_mot(self, chat_id, p, e, now):
        """Báo khách kết quả một lần kết nối (sự kiện của KetNoiNganHang). Máy chưa liên kết + kết nối xong → gắn máy với hộ
        vừa nhận ra, chào như lần đầu."""
        nh = e["nh"]
        ten, ngan = ten_nh(nh), ten_nh(nh).replace("Ngân hàng ", "")
        kieu = e.get("loai") or "chuyen_huong"
        chua_biet = p.get("ho") is None
        if (p.get("kn") or {}).get("nh") == nh:
            p["kn"] = None
        if e["ket_qua"] in ("da_ket_noi", "da_gia_han") and chua_biet:
            ma = e["ho"]
            p.update(self._phien_moi(ma))
            self.may_chu.lien_ket(chat_id, ma, f"đồng ý ở {ten}")
            g = HO_MAU[ma]["goi"]
            if ct.TIN_GON:
                ds = [ten_nh(x) for x in self.kn.da_ket_noi(ma)]
                self.gui(chat_id, f"✅ Nối xong **{ten}**, tài khoản đứng tên **{lk.che_ten_chu(lk.HO_LIEN_KET[ma]['chu_tk']).replace('*', '•')}**. Từ giờ Zalo này "
                                  f"là của {g}, lần sau khỏi làm lại.\n" + (f"Em đang xem: {', '.join(ds)}.\n" if len(ds) > 1 else "")
                                  + f"\nGiờ {g} nhắn thử **chốt**, em cộng tiền bán hôm nay nha.")
                p["lan_cuoi"] = now
                return
            self.gui(chat_id, f"✅ Đã kết nối **{ten}**. Tài khoản vừa đồng ý đứng tên **"
                              f"{lk.che_ten_chu(lk.HO_LIEN_KET[ma]['chu_tk']).replace('*', '•')}**, nên từ giờ Zalo này là của {g} – "
                              f"lần sau nhắn là em nhận ra ngay, không cần làm lại.\nQuyền xem tới ngày **{ngay_vn(e['het_han'])}**; "
                              f"{g} thu hồi lúc nào cũng được trong app {ten} hoặc nhắn **thu hồi ngân hàng {ngan}**.")
            self.chao_ho(chat_id, p, now)
            return
        g = HO_MAU[p["ho"]]["goi"] if p.get("ho") else "bạn"
        G = viet_hoa(g)
        lam_lai = f"nhắn **{MA_NH.index(nh) + 1}**" if chua_biet else f"nhắn **kết nối ngân hàng {ngan}**"
        if e["ket_qua"] == "da_gia_han":
            txt = (f"✅ Đã **gia hạn** quyền xem **{ten}** tới ngày **{ngay_vn(e['het_han'])}**. Em đã hủy vé cũ ở ngân hàng, "
                   f"dữ liệu không bị gián đoạn.")
        elif e["ket_qua"] == "da_ket_noi" and ct.TIN_GON:
            txt = (f"✅ Nối xong **{ten}**. Từ giờ em cộng cả tiền vào ở đây.\n_Quyền xem tới {ngay_vn(e['het_han'])}. Muốn gỡ thì nhắn "
                   f"**thu hồi ngân hàng {ngan}**._")
        elif e["ket_qua"] == "da_ket_noi":
            txt = (f"✅ Đã kết nối **{ten}**. Từ giờ em cộng cả tiền vào ở {ten} khi trả lời.\n"
                   f"Quyền xem hết hạn ngày **{ngay_vn(e['het_han'])}**; {g} thu hồi lúc nào cũng được trong app {ten} "
                   f"hoặc nhắn **thu hồi ngân hàng {ngan}**.")
        elif e["ket_qua"] == "tu_choi":
            txt = (f"Dạ {ten} báo {g} đã **từ chối**{' trong app' if kieu == 'tren_app' else ' (hoặc hủy) ở trang ngân hàng'}. "
                   f"Em không xem gì ở {ten}.")
        elif e["ket_qua"] == "het_han_duyet":
            cai = {"tren_app": f"Yêu cầu trong app **{ten}** đã hết hạn (quá 5 phút) mà chưa duyệt",
                   "otp": f"Mã xác nhận của **{ten}** đã hết hạn (quá 5 phút)"}.get(kieu, f"Đường dẫn kết nối **{ten}** đã hết hạn (quá 10 phút)")
            txt = f"{cai}. {G} {lam_lai} để em gửi {'đường dẫn mới' if kieu == 'chuyen_huong' else 'yêu cầu mới'} nha."
        elif e["ket_qua"] == "sai_so_khop":
            txt = (f"⚠️ Trong app {ten} {g} đã chọn **số khác** số em gửi, nên ngân hàng **hủy yêu cầu** cho an toàn (lỡ có ai giả "
                   f"danh gửi yêu cầu). Nếu {g} vừa tự kết nối thì {lam_lai} để làm lại, nhớ chọn đúng số em gửi.")
        elif e["ket_qua"] == "sai_chu_tk":
            txt = (f"⚠️ Tài khoản vừa đồng ý ở **{ten}** **không đứng tên chủ hộ** đã đăng ký với em, nên em đã **hủy quyền xem "
                   f"ngay**, không đọc gì. Có thể đường dẫn / yêu cầu bị người khác dùng. {G} {lam_lai} để làm lại, và đừng chuyển "
                   f"đường dẫn hay mã cho ai nha.")
        elif e["ket_qua"] == "khong_ro_ho":
            txt = (f"Dạ tài khoản vừa đồng ý ở {ten} không thuộc hộ nào của bản demo (chỉ có 3 hộ mẫu: chị Lan, anh Tâm, cô Hoa), "
                   f"nên em đã hủy quyền xem, không đọc gì.")
        else:
            txt = f"Dạ em chưa kết nối được {ten}, {g} thử lại sau nha."
        self.gui(chat_id, txt + ("\n\n" + MENU_NGAN_HANG if chua_biet else ""))

    def _thu_hoi(self, chat_id, p, nh):
        ma = p["ho"]
        self.kn.thu_hoi(ma, nh)
        con = [ten_nh(x) for x in self.kn.da_ket_noi(ma)]
        self.gui(chat_id, f"Dạ em đã **thu hồi** quyền xem **{ten_nh(nh)}**: ngân hàng đã hủy token của em, từ giờ em không đọc dữ liệu "
                          f"ở đó nữa." + (f"\nEm còn xem: {', '.join(con)}." if con else "\nHiện em không xem ngân hàng nào."))

    def _mo_ta_ket_noi(self, ma):
        g = HO_MAU[ma]["goi"]
        ds = self.kn.mo_ta_ket_noi(ma)
        cho = self.kn.dang_cho(ma)
        co = {x["nh"] for x in ds}
        s = ("Em đang được xem tiền vào ở:\n" + "\n".join(f"• **{x['ten']}** – còn {x['con_ngay']} ngày (đến {ngay_vn(x['het_han'])})"
                                                          for x in ds)) if ds else f"Hiện {g} chưa cho em xem ngân hàng nào."
        if cho:
            e = self.dong_ho_epoch()
            viec = {"tren_app": "duyệt trong app", "otp": "nhắn mã 6 số"}
            s += f"\n\n⏳ Đang chờ {g}: " + ", ".join(
                f"{ten_nh(v['nh'])} ({viec.get(v.get('loai'), 'bấm đường dẫn')}, còn {max(1, int((v['han'] - e + 59) // 60))} phút)"
                for v in cho.values())
        chua = [ten_nh(x) for x in MA_NH if x not in co]
        if chua:
            s += f"\n\nChưa kết nối: {', '.join(chua)} – nhắn **kết nối ngân hàng** để thêm."
        s += (f"\n\n_{viet_hoa(g)} thu hồi lúc nào cũng được: nhắn **thu hồi ngân hàng …**, hoặc vào app ngân hàng → "
              f"**Ứng dụng được phép xem**._")
        return s

    # ---------- bên thứ ba: tách bạch tiền hàng (lệnh xử lý bằng quy tắc, không qua AI)
    def _lenh_tach_bach(self, chat_id, p, t, now):
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        cho = p.get("cho_tach")
        if cho:  # đang hỏi từng khoản chưa rõ
            k = cho["ds"][cho["i"]]
            sau = {"0": "de_sau", "de sau": "de_sau", "thoi": "de_sau", "dung": "de_sau"}
            if k.get("rut_vi"):  # rút tiền ví về: 1 đã báo (không cộng lại) / 2 chưa báo (tiền hàng) / 3 tiền riêng
                chon = {"1": "rut_vi", "da bao": "rut_vi", "2": "tien_hang", "chua bao": "tien_hang", "3": "ca_nhan",
                        "tien rieng": "ca_nhan", "tien ca nhan": "ca_nhan", **sau}.get(t)
            elif k.get("nop_tm"):  # nộp tiền mặt vào: 1 đã ghi (không cộng lại) / 2 chưa ghi (tiền hàng) / 3 tiền riêng
                chon = {"1": "nop_tm", "da ghi": "nop_tm", "2": "tien_hang", "chua ghi": "tien_hang", "3": "ca_nhan",
                        "tien rieng": "ca_nhan", "tien ca nhan": "ca_nhan", **sau}.get(t)
            elif k.get("trung_ten"):  # trùng họ tên chủ hộ: 1 tài khoản của mình / 2 khách trùng tên (nhớ theo tài khoản)
                chon = {"1": "tu_chuyen_nho", "2": "tien_hang_nho", **sau}.get(t)  # chỉ nhận số ("dung" = dừng, dễ nhầm "đúng")
            else:
                chon = {"1": "tien_hang", "tien hang": "tien_hang", "2": "ca_nhan", "tien ca nhan": "ca_nhan", "3": "ca_nhan_nho",
                        **sau}.get(t)
                if t in ("4", "tra no") and k.get("no_ten"):
                    chon = "tra_no"
            if chon is None:
                p["cho_tach"] = None  # nhắn câu khác → thôi hỏi, trả lời câu đó
            else:
                if chon == "de_sau":
                    p["cho_tach"] = None
                    self.gui(chat_id, f"Dạ để sau nha. Khi nào rảnh {g} nhắn **xem khoản chưa rõ** là em hỏi tiếp.")
                    return True
                if k.get("la_vi") and chon == "ca_nhan_nho":  # qua công ty ví: không có "người" để nhớ
                    self.gui(chat_id, f"Dạ khoản này chuyển qua ví nên em không nhớ người được, {g} nhắn **1** (tiền hàng) hoặc "
                                      f"**2** (tiền cá nhân) giúp em nha.\n\n"
                                      + tb.tin_hoi_khoan(k, cho.get("da", 0) + 1, cho["n"], g, G, self.so.tien_vi(ma),
                                                         self.so.tien_mat(ma)))
                    return True
                if chon == "tra_no":
                    xn = self._ghi_tra_no_tu_khoan(ma, k, now)
                    ds = cho["ds"][cho["i"] + 1:]
                    if not ds:
                        p["cho_tach"] = None
                        self.gui(chat_id, xn + "\n\n" + self._xong_tach_gon(ma, g, cho, now))
                        return True
                    p["cho_tach"] = dict(ds=ds, i=0, n=cho["n"], da=cho.get("da", 0) + 1, con_ngoai=cho.get("con_ngoai", 0))
                    self.gui(chat_id, xn + "\n\n" + tb.tin_hoi_khoan(ds[0], p["cho_tach"]["da"] + 1, cho["n"], g, G,
                                                                      self.so.tien_vi(ma), self.so.tien_mat(ma)))
                    return True
                nhan = {"tien_hang": "tien_hang", "rut_vi": "rut_vi", "nop_tm": "nop_tm", "tu_chuyen_nho": "tu_chuyen",
                        "tien_hang_nho": "tien_hang"}.get(chon, "ca_nhan")
                nho = chon in ("ca_nhan_nho", "tu_chuyen_nho", "tien_hang_nho")
                truoc = self._dt_nam_tam(ma, now) if nho else None
                self.kn.gan_nhan(ma, nhan, ma_gd=k["ma_gd"], mo_ta=f"{k['so_tien']}đ {k['thoi_gian'][:16]}", ma_nh=k.get("ma_nh"))
                if nho:  # nhớ theo người chuyển (số tài khoản, không thì tên)
                    self.kn.gan_nhan(ma, nhan, khoa_nguoi_=k["khoa_nguoi"], mo_ta=k["nguoi"])
                them_nho = self._bao_nho_nguoi(ma, now, truoc, k, chon, g) if nho else ""
                nguoi = k["nguoi"].replace("*", "•")
                xn = {"tien_hang": "✅ Dạ, em tính là **tiền bán**.", "ca_nhan": f"➖ Dạ, em bỏ **{nv_tien(k['so_tien'])}** ra, không tính là tiền bán.",
                      "ca_nhan_nho": f"➖ Dạ, em bỏ **{nv_tien(k['so_tien'])}** ra, không tính là tiền bán. Lần sau {nguoi} chuyển vào em tự bỏ ra luôn.",
                      "tien_hang_nho": "✅ Dạ, em tính là **tiền bán**. Lần sau tài khoản này chuyển em cũng tính vậy.",
                      "tu_chuyen_nho": f"➖ Dạ, đó là {g} tự chuyển nên em không tính. Lần sau em không hỏi nữa."}.get(chon) if ct.TIN_GON else None
                xn = xn or {"tien_hang": "✅ Đã ghi là **tiền hàng**.", "ca_nhan": "➖ Đã ghi là **tiền cá nhân** (không tính doanh thu).",
                      "rut_vi": f"➖ Đã ghi: tiền ví {g} **đã báo** – em không cộng lần nữa (đã tính lúc {g} báo).",
                      "nop_tm": f"➖ Đã ghi: tiền mặt {g} **đã ghi** – em không cộng lần nữa (đã tính lúc {g} ghi).",
                      "tu_chuyen_nho": f"➖ Đã ghi: tài khoản đó là của {g} – {g} tự chuyển, không tính doanh thu. Lần sau em không hỏi nữa.",
                      "tien_hang_nho": f"✅ Đã ghi là **tiền hàng** (khách trùng tên). Lần sau tiền từ tài khoản này em tính là tiền hàng.",
                      "ca_nhan_nho": f"➖ Đã ghi là **tiền cá nhân**, và em nhớ {k['nguoi'].replace('*', '•')}: lần sau tiền người "
                                     "này chuyển vào (không qua mã QR quầy) em tự tách ra."}[chon]
                xn += them_nho
                ds = [x for x in cho["ds"][cho["i"] + 1:]
                      if not (chon in ("ca_nhan_nho", "tu_chuyen_nho", "tien_hang_nho") and x["khoa_nguoi"] == k["khoa_nguoi"])]
                if not ds:
                    p["cho_tach"] = None
                    self.gui(chat_id, xn + "\n\n" + self._xong_tach_gon(ma, g, cho, now))
                    return True
                p["cho_tach"] = dict(ds=ds, i=0, n=cho["n"], da=cho.get("da", 0) + 1 + (len(cho["ds"]) - cho["i"] - 1 - len(ds)),
                                    con_ngoai=cho.get("con_ngoai", 0))
                self.gui(chat_id, xn + "\n\n" + tb.tin_hoi_khoan(ds[0], p["cho_tach"]["da"] + 1, cho["n"], g, G, self.so.tien_vi(ma),
                                                                  self.so.tien_mat(ma)))
                return True
        lnh = lenh_tach_bach(t)
        if not lnh:
            return False
        if not self.kn.da_ket_noi(ma) and not (ct.TIN_GON and self._co_so(ma)):
            self.gui(chat_id, f"Dạ {g} chưa cho em xem ngân hàng nào. Nhắn **kết nối ngân hàng** trước nha.")
            return True
        if lnh[0] == "qr" and not self.kn.da_ket_noi(ma):
            self.gui(chat_id, f"Mã QR quầy cần tài khoản ngân hàng đã nối với em. {G} dùng tạm mã QR trong app ngân hàng, nhớ gõ sẵn nội dung **TIEN HANG** để lúc gửi sao kê em nhận ra tiền bán.")
            return True
        if lnh[0] == "qr":
            dong = []
            ds_tk = self.kn.so_phu(ma)
            them, anh = self._tao_ma_qr(ma, ds_tk)
            for x in ds_tk:
                if x["so_phu"]:
                    dong.append(f"• **{x['ten']}**: mã trỏ vào **số phụ tiền hàng {x['so_phu']}** (tiền vẫn về tài khoản {x['stk']}), "
                                f"ghi chú in sẵn **{GHI_CHU_QR}**.")
                else:
                    dong.append(f"• **{x['ten']}**: mã trỏ vào tài khoản **{x['stk']}**, ghi chú in sẵn **{GHI_CHU_QR}** (ngân hàng này chưa "
                                "có tài khoản định danh).")
            self.gui(chat_id, "🧾 **Mã QR quầy**\n" + "\n".join(dong) +
                     f"\n\nKhách quét mã thì app tự điền ghi chú {GHI_CHU_QR} → em biết là **tiền hàng**. Đi qua số phụ thì còn "
                     f"**chắc chắn** hơn: ngân hàng ghi lại, không ai sửa được. Người nhà chuyển tiền thì {g} cho số tài khoản (không "
                     "qua mã quầy), hoặc tài khoản cá nhân riêng." + them)
            for url in anh:  # ảnh gửi SAU tin chữ (tin chữ nói "ảnh ngay dưới đây")
                try:
                    if os.path.exists(url):
                        with open(url, "rb") as f:
                            self.api.gui_anh_tep(chat_id, f.read(), "Mã QR quầy – in và dán ở quầy")
                        continue
                    self.api.gui_anh(chat_id, url, "Mã QR quầy – in và dán ở quầy")
                except Exception as e:  # noqa: BLE001
                    print(f"Không gửi được ảnh mã QR: {e}", flush=True)
            return True
        gd_ho = self.kn.giao_dich_ho(ma, now)[0]
        tu, den, mo_ta = tb.ky_thang(now, truoc=lnh[0] == "bao_cao" and lnh[1])
        nguong = self.so.nguong_hoi(ma)
        if lnh[0] == "xem_chua_ro":
            dau_nam = datetime(now.year - (now.month == 1), 1, 1)  # tháng 1 còn phải báo thuế năm trước
            ds = [dict(k, ma_nh=self._ma_nh_cua(gd_ho, k["ma_gd"]))
                  for k in tb.khoan_can_xem(gd_ho, dau_nam if len(lnh) > 1 else tb.ky_thang(now)[0], now, nguong=nguong,
                                            no=self._no_khop(ma, now, gd_ho))]
            if not ds and len(lnh) == 1 and tb.khoan_can_xem(gd_ho, dau_nam, now, nguong=nguong, gioi_han=1):
                self.gui(chat_id, f"Dạ tháng này hết khoản chưa rõ rồi {g}, nhưng các tháng trước còn. Nhắn **xem khoản chưa rõ cả năm** để em hỏi tiếp "
                                  f"các khoản lớn nhất, đỡ bị tính thuế oan.")
                return True
            if not ds:
                self.gui(chat_id, f"Dạ tháng này không có khoản lớn nào chưa rõ nguồn {g} ạ. Nhắn **tách tiền hàng** để xem bảng.")
                return True
            if ct.TIN_GON:  # AI (hoặc quy tắc) đoán loại tiền từ nội dung chuyển khoản, chủ hộ nhắn "đúng" là xong
                dl.gan_doan(ds, self.ai if self.dung_ai else None)
            p["cho_tach"] = dict(ds=ds, i=0, n=len(ds), da=0)
            self.gui(chat_id, tb.tin_hoi_khoan(ds[0], 1, len(ds), g, G, self.so.tien_vi(ma), self.so.tien_mat(ma)))
            return True
        ket = self.kn.mo_ta_ket_noi(ma)
        r = tb.bao_cao(gd_ho, tu, den, [x["ten"] for x in ket] + self._ten_sao_ke(ma),
                       [ten_nh(nh) for nh in MA_NH if nh not in TIEN_TO_DINH_DANH], nguong=nguong, tien_mat=self.so.ghi_tay(ma))
        self.gui(chat_id, tb.tin_bao_cao(r, mo_ta, den, g, G))
        return True

    @staticmethod
    def _xong_tach(g, cho):
        con = int((cho or {}).get("con_ngoai") or 0)
        if con:
            return (f"Xong {cho['n']} khoản hôm nay rồi {g}. Còn **{con} khoản** chưa rõ khác (đang tạm tính là tiền hàng): rảnh thì {g} "
                    f"nhắn **xem khoản chưa rõ** nha.")
        return (f"Xong các khoản cần xem rồi {g}. Nhắn **tách tiền hàng** để xem lại bảng tháng này, hoặc **xem khoản chưa rõ cả năm** để rà các "
                f"tháng trước.")

    def _them_khoan_chua_ro_toi(self, p, r, now):
        """Tin tổng kết tối: gắn câu hỏi cho tối đa SO_KHOAN_HOI_MOI_TOI khoản chưa rõ TRONG NGÀY (lớn nhất trước) – hỏi lúc chủ hộ
        còn nhớ, không nhắn lắt nhắt. Chủ hộ nhắn số là trả lời luôn (như “xem khoản chưa rõ”); khoản còn lại vẫn tạm tính."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        try:
            gd_ho = self.kn.giao_dich_ho(ma, now)[0]
            dau = now.replace(hour=0, minute=0, second=0, microsecond=0)
            ds = [dict(k, ma_nh=self._ma_nh_cua(gd_ho, k["ma_gd"]))
                  for k in tb.khoan_can_xem(gd_ho, dau, now, nguong=self.so.nguong_hoi(ma), gioi_han=10_000, no=self._no_khop(ma, now, gd_ho))
                  if k["thoi_gian"][:10] == now.date().isoformat()]
        except Exception:  # noqa: BLE001 – lỗi phần hỏi không được làm mất tin tổng kết
            traceback.print_exc()
            return r
        if not ds:
            return r
        hoi, con = ds[:ct.SO_KHOAN_HOI_MOI_TOI], len(ds) - min(len(ds), ct.SO_KHOAN_HOI_MOI_TOI)
        p["cho_tach"] = dict(ds=hoi, i=0, n=len(hoi), da=0, con_ngoai=con)
        txt = (r["tra_loi"] + f"\n\n—\n🔎 Hôm nay có **{len(ds)} khoản** em chưa rõ" + (f", em hỏi {len(hoi)} khoản lớn nhất" if con else "")
               + f". {G} trả lời giúp em lúc còn nhớ nha (không trả lời thì em tạm tính là tiền hàng):\n\n"
               + tb.tin_hoi_khoan(hoi[0], 1, len(hoi), g, G, self.so.tien_vi(ma), self.so.tien_mat(ma)))
        return dict(r, tra_loi=txt)

    def _no_khop(self, ma, now, gd_ho=None):
        """Danh sách để nhận ra khoản tiền vào là người nợ trả: người còn nợ trong sổ + khoản trả nợ chủ hộ báo "chuyển khoản" mà
        chưa thấy tiền về. Chỉ xét tiền vào SAU lúc ghi nợ; số nợ trùng số tiền khách hay chuyển (vd tô bún 60 ngàn) thì chỉ nhận theo
        nội dung "TRA NO …" (không thì hỏi nhầm cả trăm khoản). Rỗng nếu chủ hộ tắt quyền sổ nợ."""
        try:
            if not self.may_chu.quyen(ma).get("so_no", True):
                return []
            pho_bien = dtn.so_tien_pho_bien(gd_ho, now) if gd_ho is not None and len(gd_ho) else set()
            ds = [dict(ten=x["ten"], so_tien=x["con_lai"], nguon="so_no", id=x["id"], tu=dtn.luc_ghi_cuoi(x, now),
                       chi_ghi_chu=x["con_lai"] in pho_bien)
                  for x in self.may_chu.doc_so_no(ma, mau=lambda: dtn.so_no_mau(ma, now)) if x["con_lai"] > 0]
        except Exception:  # noqa: BLE001
            ds = []
        return ds + [dict(ten=x["ten"], so_tien=x["so_tien"], nguon="cho", id=x["id"], tu=datetime.fromisoformat(x["ngay"]))
                     for x in self.so.cho_thu_no(ma) if x["ngay"] >= (now.date() - timedelta(days=30)).isoformat()]  # quá 30 ngày thì thôi

    def _dt_nam_tam(self, ma, now):
        """(doanh thu năm, phần tạm tính) – để báo đúng số tiền thay đổi khi "nhớ người" gắn nhãn cho cả các khoản cũ của người đó."""
        try:
            d = th.doanh_thu_nam(self.kn.giao_dich_ho(ma, now)[0], now.year, now, self.so.ghi_tay(ma))
            return d["tong"], d["tam_tinh"]
        except Exception as e:  # noqa: BLE001 – chỉ để báo thêm, không chặn việc gắn nhãn
            print(f"Không tính được doanh thu năm để báo: {e}", flush=True)
            return None

    def _bao_nho_nguoi(self, ma, now, truoc, k, chon, g):
        """Nhãn "nhớ người" áp cho MỌI khoản của người đó (cả các khoản cũ chưa trả lời), nên doanh thu năm có thể đổi nhiều hơn khoản
        đang hỏi. Nói rõ số thật đã đổi để chủ hộ không bị bất ngờ khi xem "thuế năm nay"."""
        sau = self._dt_nam_tam(ma, now)
        if not truoc or not sau:
            return ""
        doi = truoc[0] - sau[0]
        if chon == "tien_hang_nho" or abs(doi) <= int(k["so_tien"]):
            return ""
        return (f"\n📌 Năm nay người này còn chuyển thêm **{nv_tien(doi - int(k['so_tien']))}** chưa ai trả lời, em cũng bỏ ra luôn. "
                f"Doanh thu năm giảm tổng cộng **{nv_tien(doi)}**. Nhầm thì {g} nhắn **quên người**.")

    def _ghi_tra_no_tu_khoan(self, ma, k, now):
        """Chủ hộ trả lời khoản tiền vào `k` là người nợ trả: đánh dấu khoản (không cộng ở dòng ngân hàng), gạch sổ nợ (hoặc bỏ khoản
        trả nợ đang chờ tiền về). Nợ cũ chưa tính doanh thu lúc bán → tính vào ngày bán (ngày ghi nợ, một lần). Trả câu báo."""
        g = HO_MAU[ma]["goi"]
        ten = k["no_ten"]
        self.kn.gan_nhan(ma, "thu_no", ma_gd=k["ma_gd"], mo_ta=f"{ten} trả nợ", ma_nh=k.get("ma_nh"))
        s = f"➖ Đã ghi: **{ten} trả nợ {nv_tien(k['so_tien'])}**."
        if k.get("no_nguon") == "cho":
            self.so.bo_cho_thu_no(ma, k.get("no_id"))
            return s + " Em không cộng doanh thu lần nữa (đã tính lúc bán chịu)."
        x, gach = self.may_chu.sua_so_no(ma, lambda ds: dtn.tra_no(ds, ten, k["so_tien"], now), mau=lambda: dtn.so_no_mau(ma, now))
        if not x:
            return s + " Em không cộng doanh thu lần nữa (đã tính lúc bán chịu)."
        tinh = int((x["lich_su"][-1] or {}).get("tinh_khi_tra") or 0)
        if tinh:  # nợ cũ: doanh thu tính vào NGÀY BÁN (ngày ghi nợ), không phải ngày trả (Nghị định 68 Điều 5)
            ngay = dtn.ngay_ban_no_cu(x, now)
            self.so.ghi_no_cu(ma, ngay, tinh, ten, ma_no=x["id"])
            s += " " + dtn.cau_no_cu(tinh, ngay, now, g)
        else:
            s += " Em không cộng doanh thu lần nữa (đã tính lúc bán chịu)."
        return s + f" Sổ nợ: {ten} " + (f"còn nợ **{nv_tien(x['con_lai'])}**." if x["con_lai"] else "**hết nợ**.")

    @staticmethod
    def _ma_nh_cua(gd_ho, ma_gd):
        x = gd_ho.loc[gd_ho["ma_gd"].astype(str) == str(ma_gd), "ma_nh"] if len(gd_ho) and "ma_nh" in gd_ho else []
        return str(x.iloc[0]) if len(x) else None

    def _tao_ma_qr(self, ma, ds_tk):
        """Tạo ảnh mã QR quầy (VietQR, ghi chú TIEN HANG) để in. Trả (câu thêm vào tin chữ, [đường dẫn ảnh cần gửi]).
        Zalo Bot chỉ gửi ảnh bằng đường dẫn công khai: có XI_MI_URL_ANH (máy chủ phục vụ thư mục du_lieu_zalo/ma_qr_quay) thì gửi
        ảnh vào Zalo; không thì báo nơi lưu cho người trình diễn."""
        if not self.ghi_tep:
            return "", []
        try:
            kq = ma_qr.tao_ma_quay(ma, os.path.join(self.thu_muc, "ma_qr_quay"), ds_tk, ten_quay(ma))
        except Exception as e:  # noqa: BLE001 – lỗi tạo ảnh không được làm hỏng câu trả lời
            print(f"Không tạo được ảnh mã QR: {e}", flush=True)
            return "", []
        if not kq:
            return "\n\n_(Máy chạy bot thiếu thư viện qrcode nên chưa tạo được ảnh mã để in: pip install qrcode.)_", []
        if hasattr(self.api, "gui_anh_tep"):  # Zalo Bot nhận tệp ảnh gửi thẳng từ máy
            return "\n\n🖨️ Em gửi ảnh mã ngay dưới đây, in ra dán ở quầy nha.", list(kq["anh"])
        goc = (os.environ.get("XI_MI_URL_ANH") or "").strip().rstrip("/")
        if goc and hasattr(self.api, "gui_anh"):
            return ("\n\n🖨️ Em gửi ảnh mã ngay dưới đây, in ra dán ở quầy nha.",
                    [f"{goc}/{os.path.basename(d)}" for d in kq["anh"]])
        return ("\n\n🖨️ Em đã tạo sẵn ảnh mã để in (" + str(len(kq["anh"])) + " mã, mỗi ngân hàng một mã)."
                "\n_(Bản demo chưa có máy chủ công khai nên chưa gửi ảnh qua Zalo được – mở tệp du_lieu_zalo/ma_qr_quay/"
                f"{ma}.html trên máy chạy bot để xem và in.)_", [])

    # ---------- phía Xì Mi: thuế, tiền mặt, danh sách giải trình, ngưỡng hỏi (quy tắc, không qua AI)
    def _lenh_xi_mi(self, chat_id, p, cau, t, now):
        if p.get("cho_sua") and self._tra_loi_sua(chat_id, p, t, now):
            return True
        if p.get("cho_quen") and self._tra_loi_quen(chat_id, p, t):
            return True
        if p.get("cho_anh") and self._tra_loi_anh(chat_id, p, t, now):
            return True
        if p.get("cho_sk") and self._tra_loi_sao_ke(chat_id, p, t, now):
            return True
        bo = p.get("sk_vua_bo")
        if bo and not p.get("cho_anh") and not p.get("cho_sk") and (re.fullmatch(r"(ghi|luu)( lai)? (file|tep|sao ke|file sao ke)( (vua gui|luc nay|do|nay|di|vao|vao so|nha))*", t)
                                                                     or t in ("ghi lai di", "ghi di", "ghi") and self.dong_ho_epoch() - bo["luc"] <= 600):
            p["sk_vua_bo"] = None
            if self.dong_ho_epoch() - bo["luc"] <= 1800:
                self._ghi_sao_ke(chat_id, p, bo["s"], bo["ten_tep"], now)
                return True
        if not p.get("cho_anh") and not p.get("cho_sk") and la_lenh_ghi_anh(t):  # "ghi 7 khoản này vào doanh thu" trước khi ảnh tới (Zalo gửi chữ trước ảnh)
            p["muon_ghi_anh"] = self.dong_ho_epoch()
            g0 = HO_MAU[p["ho"]]["goi"]
            self.gui(chat_id, f"Dạ {g0} gửi **ảnh lịch sử giao dịch** hoặc **file sao kê Excel** (ngân hàng chưa nối với em) lên nha: em "
                              f"đọc xong là **ghi luôn** vào doanh thu rồi gửi lại danh sách để {g0} xem – sai thì nhắn **xóa ảnh ngân hàng "
                              f"vừa ghi** / **xóa sao kê vừa ghi**. Gửi rồi thì em đang đọc, chờ em chút.")
            return True
        lnh = lenh_xi_mi(t, bo_dau(cau or "").lower())
        if not lnh:
            return False
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        viec = lnh[0]
        if viec == "khai_thap":
            self.gui(chat_id, f"Dạ em không giúp khai thấp hơn thực tế {g} ạ, khai thiếu có thể bị truy thu và phạt.\n\nCách đúng luật em làm được: "
                              f"tách tiền người nhà, tiền {g} tự chuyển, hàng khách trả lại ra khỏi doanh thu, kèm lý do để giải trình. {G} nhắn "
                              f"**xem khoản chưa rõ** nha.")
            return True
        if viec in ("ghi_tien_mat", "ghi_tien_vi") and isinstance(lnh[2], tuple):
            ngay = ngay_tu_bo(lnh[2], now.date())
            if ngay is None:
                self.gui(chat_id, f"Dạ ngày {lnh[2][0]}/{lnh[2][1]} chưa tới hoặc không có trong lịch {g} ơi, {g} xem lại giúp em nha.")
                return True
            lnh = (viec, lnh[1], (now.date() - ngay).days) + tuple(lnh[3:])
        if viec == "nghi_thu":
            _, thu, bo = lnh
            self.so.dat_nghi_thu(ma, thu, bo=bo)
            ten = nv.THU[thu + 2]
            self.gui(chat_id, f"Dạ em đã {'bỏ' if bo else 'nhớ'} ngày nghỉ cố định **{ten}** hằng tuần"
                              + (". Ngày đó có tiền vào thì em vẫn tính bình thường." if bo else
                                 f": ngày đó không có tiền vào em không hỏi {g} nữa. Bán lại thì nhắn **bỏ nghỉ {ten.lower()}**."))
            return True
        if viec == "nghi_ngay":
            ds = []
            for x in lnh[1]:
                d = now.date() - timedelta(days=1 if x == "hom_qua" else 2) if isinstance(x, str) else ngay_tu_bo(x, now.date())
                if d:
                    ds.append(d)
            if not ds:
                self.gui(chat_id, f"Dạ em chưa hiểu ngày nào {g} ơi. Nhắn ví dụ **nghỉ ngày 15/12** nha.")
                return True
            self.so.dat_nghi_ngay(ma, ds)
            self.gui(chat_id, f"Dạ em ghi {g} **nghỉ bán** ngày " + ", ".join(f"{d:%d/%m}" for d in ds)
                     + f" – em không hỏi mấy ngày đó nữa. Hôm đó có bán thu tiền mặt thì {g} nhắn **tiền mặt ngày {ds[0]:%d/%m} …** nha.")
            return True
        if viec == "du_lieu":
            self.gui(chat_id, self._tin_du_lieu_gon(ma, p, now) if ct.TIN_GON else self._tin_du_lieu(ma, p, now))
            return True
        if viec in ("xoa_sao_ke", "xem_sao_ke", "huong_dan_sao_ke"):
            self._lenh_sao_ke(chat_id, p, lnh, now)
            return True
        if viec == "xoa_anh_nh":
            bo = self.so.xoa_lo_cuoi(ma, "anh_nh")
            self.gui(chat_id, f"Dạ em đã xóa {len(bo)} khoản ghi từ ảnh lần gần nhất ({nv_tien(sum(m['so_tien'] for m in bo))})." if bo
                     else f"Dạ {g} chưa ghi khoản nào từ ảnh ngân hàng.")
            return True
        if viec == "quen_nguoi":
            self._hoi_quen_nguoi(chat_id, p)
            return True
        if viec == "xoa_tien_mat" and len(lnh) > 1:
            d = ngay_tu_bo(lnh[1], now.date())
            m = self.so.xoa_tien_mat_cuoi(ma, ngay=d) if d else None
            self.gui(chat_id, f"Dạ em đã xóa lần ghi **{nv_tien(m['so_tien'])}** tiền mặt ngày {d:%d/%m}." if m else
                     f"Dạ em không thấy lần ghi tiền mặt nào ngày {lnh[1][0]}/{lnh[1][1]} {g} ạ.")
            return True
        hieu_ngan = lnh[-1] == "hieu_la_ngan"
        if hieu_ngan:
            lnh = lnh[:-1]
        if viec == "ghi_tien_mat":
            _, so_tien, lui = lnh
            ngay = now.date() - timedelta(days=lui)
            if so_tien > 500_000_000:
                self.gui(chat_id, f"Dạ {nv_tien(so_tien)} trong một ngày lớn quá, em sợ gõ nhầm. {G} nhắn lại số tiền giúp em nha.")
                return True
            if ct.TIN_GON and self._hoi_neu_trung(chat_id, p, ngay, so_tien):
                return True
            self.so.ghi_tien_mat(ma, ngay, so_tien)
            if ct.TIN_GON:
                self.gui(chat_id, f"💵 Đã ghi **{nv_tien(so_tien)}** tiền mặt {'hôm nay' if not lui else f'ngày {ngay:%d/%m}'}. Ghi nhầm thì nhắn **xóa tiền mặt vừa ghi**"
                                  + (", số khác thì **sửa tiền mặt 1tr8**." if not lui else ".") + self._ghi_chu_ngan(hieu_ngan, so_tien, "tiền mặt"))
                return True
            tong, so = th.tong_tien_mat_thang(self.so.tien_mat(ma), *tb.ky_thang(now)[:2])
            self.gui(chat_id, f"💵 Đã ghi **{nv_tien(so_tien)}** tiền mặt ngày {ngay:%d/%m}. Tiền mặt tháng {now.month}: **{nv_tien(tong)}** "
                              f"({so} lần ghi) – em cộng vào doanh thu khi tính thuế.\n_Ghi nhầm thì nhắn **xóa tiền mặt vừa ghi**._"
                     + self._ghi_chu_ngan(hieu_ngan, so_tien, "tiền mặt"))
            return True
        if viec == "xoa_tien_mat":
            m = self.so.xoa_tien_mat_cuoi(ma)
            self.gui(chat_id, f"Dạ em đã xóa lần ghi **{nv_tien(m['so_tien'])}** tiền mặt ngày {m['ngay'][8:10]}/{m['ngay'][5:7]}."
                     if m else f"Dạ {g} chưa ghi tiền mặt lần nào nên không có gì để xóa.")
            return True
        if viec == "xem_tien_mat":
            tu, den, mo_ta = tb.ky_thang(now, truoc=lnh[1])
            ds = [m for m in self.so.tien_mat(ma) if tu.date().isoformat() <= m["ngay"] <= den.date().isoformat()]
            if not ds:
                self.gui(chat_id, f"Dạ {mo_ta} {g} chưa ghi tiền mặt. Bán thu tiền mặt thì nhắn, ví dụ **tiền mặt hôm nay 1tr2**.")
                return True
            dong = "\n".join(f"• {m['ngay'][8:10]}/{m['ngay'][5:7]}: {nv_tien(m['so_tien'])}" for m in ds[-15:])
            self.gui(chat_id, f"💵 **Tiền mặt {mo_ta}**: **{nv_tien(sum(m['so_tien'] for m in ds))}** ({len(ds)} lần ghi)\n{dong}"
                     + (f"\n… và {len(ds) - 15} lần trước đó." if len(ds) > 15 else ""))
            return True
        if viec == "ghi_tien_vi":
            _, so_tien, lui, vi = lnh
            ngay = now.date() - timedelta(days=lui)
            if so_tien > 500_000_000:
                self.gui(chat_id, f"Dạ {nv_tien(so_tien)} trong một ngày lớn quá, em sợ gõ nhầm. {G} nhắn lại số tiền giúp em nha.")
                return True
            if ct.TIN_GON and self._hoi_neu_trung(chat_id, p, ngay, so_tien, "vi", vi):
                return True
            self.so.ghi_tien_vi(ma, ngay, so_tien, vi=vi)
            if ct.TIN_GON:
                self.gui(chat_id, f"📱 Đã ghi **{nv_tien(so_tien)}** tiền {vi} {'hôm nay' if not lui else f'ngày {ngay:%d/%m}'}. Sau này {g} rút ví về ngân hàng, em hỏi lại "
                                  f"để khỏi cộng hai lần. Ghi nhầm thì nhắn **xóa tiền ví vừa ghi**." + self._ghi_chu_ngan(hieu_ngan, so_tien, "tiền ví"))
                return True
            tong, so = th.tong_tien_mat_thang(self.so.tien_vi(ma), *tb.ky_thang(now)[:2])
            self.gui(chat_id, f"📱 Đã ghi **{nv_tien(so_tien)}** tiền bán qua **{vi}** ngày {ngay:%d/%m}. Tiền ví tháng {now.month}: "
                              f"**{nv_tien(tong)}** ({so} lần báo) – em cộng vào doanh thu khi tính thuế.\n"
                              f"_Sau này {g} rút tiền ví về ngân hàng, em sẽ hỏi lại để khỏi cộng 2 lần. Ghi nhầm thì nhắn "
                              f"**xóa tiền ví vừa ghi**._" + self._ghi_chu_ngan(hieu_ngan, so_tien, "tiền ví"))
            return True
        if viec == "xoa_tien_vi":
            m = self.so.xoa_tien_mat_cuoi(ma, nguon="vi")
            self.gui(chat_id, f"Dạ em đã xóa lần báo **{nv_tien(m['so_tien'])}** tiền ví ngày {m['ngay'][8:10]}/{m['ngay'][5:7]}."
                     if m else f"Dạ {g} chưa báo tiền ví lần nào nên không có gì để xóa.")
            return True
        if viec == "xem_tien_vi":
            tu, den, mo_ta = tb.ky_thang(now, truoc=lnh[1])
            ds = self.so.tien_vi(ma, tu.date(), den.date())
            if not ds:
                self.gui(chat_id, f"Dạ {mo_ta} {g} chưa báo tiền ví. Khách trả vào ví (loa MoMo…) thì nhắn, ví dụ "
                                  f"**tiền momo hôm nay 800k**.")
                return True
            dong = "\n".join(f"• {m['ngay'][8:10]}/{m['ngay'][5:7]}: {nv_tien(m['so_tien'])}" + (f" ({m['vi']})" if m.get("vi") else "")
                             for m in ds[-15:])
            self.gui(chat_id, f"📱 **Tiền bán qua ví {mo_ta}**: **{nv_tien(sum(m['so_tien'] for m in ds))}** ({len(ds)} lần báo)\n{dong}"
                     + (f"\n… và {len(ds) - 15} lần trước đó." if len(ds) > 15 else ""))
            return True
        if viec == "nguong_hoi":
            so_tien = lnh[1]
            if so_tien is None:
                self.gui(chat_id, f"Dạ em đang hỏi {g} các khoản chưa rõ nguồn từ **{nv_tien(self.so.nguong_hoi(ma))}** trở lên. Muốn đổi "
                                  f"thì nhắn, ví dụ **chỉ hỏi khoản từ 500k** (từ {nv_tien(ct.NGUONG_HOI_TOI_THIEU)} tới "
                                  f"{nv_tien(ct.NGUONG_HOI_TOI_DA)}).")
                return True
            try:
                self.so.dat_nguong_hoi(ma, so_tien)
            except ValueError:
                self.gui(chat_id, f"Dạ ngưỡng hỏi đặt được từ {nv_tien(ct.NGUONG_HOI_TOI_THIEU)} tới {nv_tien(ct.NGUONG_HOI_TOI_DA)} {g} ạ.")
                return True
            self.gui(chat_id, f"Dạ từ giờ em chỉ hỏi các khoản chưa rõ nguồn từ **{nv_tien(so_tien)}** trở lên. Khoản nhỏ hơn vẫn được "
                              f"**tạm tính là tiền hàng** (như cơ quan thuế) – ngưỡng chỉ để bớt câu hỏi, không làm doanh thu giảm.")
            return True
        if not self.kn.da_ket_noi(ma) and not (ct.TIN_GON and self._co_so(ma)):
            self.gui(chat_id, f"Dạ {g} chưa cho em xem ngân hàng nào. Nhắn **kết nối ngân hàng** trước nha.")
            return True
        gd_ho = self.kn.giao_dich_ho(ma, now)[0]
        if viec == "giai_trinh":
            tu, den, mo_ta = tb.ky_thang(now, truoc=lnh[1])
            self.gui(chat_id, tb.tin_giai_trinh(tb.giai_trinh(gd_ho, tu, den, self.kn.doc_nhan(ma, day_du=True)), mo_ta, den, g, G))
            return True
        if viec == "thue":
            nam = now.year - 1 if len(lnh) > 1 and lnh[1] == "truoc" else lnh[1] if len(lnh) > 1 else now.year
            if not now.year - 1 <= nam <= now.year:
                self.gui(chat_id, f"Dạ em tính được doanh thu năm {now.year - 1} và {now.year} thôi {g} ạ.")
                return True
            d = th.doanh_thu_nam(gd_ho, nam, now if nam == now.year else datetime(nam, 12, 31, 23, 59, 59), self.so.ghi_tay(ma))
            if nam == now.year and now.month == 1:  # tháng 1: chủ hộ đang cần số của năm trước để báo thuế
                self.gui(chat_id, f"_Cần số cả năm {now.year - 1} để báo thuế thì {g} nhắn **thuế năm {now.year - 1}** nha._")
            p["chu_de"] = ("thue", self.dong_ho_epoch())
            if ct.TIN_GON and d["tong"] <= ct.nguong(nam)["mien"] and self._chua_biet_dau_nam(ma, nam):
                self.gui(chat_id, self._tin_chua_du(ma, d, nam, g, G))  # sổ mở giữa năm, chưa có số từ đầu năm: không kết luận trên hay dưới 1 tỷ
                return True
            if ct.TIN_GON and not re.search(r"\b(chi tiet|cach tinh)\b", t):
                thieu = self._thieu_nh(ma)
                self.gui(chat_id, th.tin_thue_gon(d, ct.NGANH_HO.get(ma, "khac"), g, G, dang_chay=nam == now.year, nguon=self._ten_nguon(ma)) + (f"\n{thieu}" if thieu else ""))
                return True
            self.gui(chat_id, th.tin_thue(d, ct.NGANH_HO.get(ma, "khac"), g, G, [x["ten"] for x in self.kn.mo_ta_ket_noi(ma)]
                                          + self._ten_sao_ke(ma)))
            return True
        if viec == "sua_khoan":
            self._hoi_sua_khoan(chat_id, p, gd_ho, lnh[1], lnh[2], now)
            return True
        if viec == "so_doanh_thu":
            for txt in self._tin_so_doanh_thu(ma, gd_ho, now, lnh[1], lnh[2] if len(lnh) > 2 else None):
                self.gui(chat_id, txt)
            return True
        return False

    # ---------- dữ liệu là của chủ hộ: xem, sửa, tải sổ
    def _tin_du_lieu(self, ma, p, now):
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        s = [f"🗂️ **Những gì Xì Mi đang giữ của {g}**"]
        ket = self.kn.mo_ta_ket_noi(ma) if self.btb else []
        s.append("🏦 Quyền xem ngân hàng: " + (", ".join(f"{x['ten']} (hết hạn {ngay_vn(x['het_han'])})" for x in ket) if ket else "chưa có")
                 + f". Em **không lưu** giao dịch ngân hàng: mỗi lần trả lời em đọc lại qua Open API bằng quyền {g} đã cấp.")
        gt = nv.cong_ghi_tay([m for m in self.so.ghi_tay(ma) if str(m["ngay"])[:4] == str(now.year)])
        phan = [f"{ten} {gt['so_' + k]} lần ({nv_tien(gt[k])})" for k, ten in
                (("tien_mat", "tiền mặt"), ("tien_vi", "tiền ví"), ("ban_chiu", "bán chịu"), ("no_cu", "nợ cũ khách trả"), ("tra_hang", "trả hàng"),
                 ("anh_nh", "tiền vào ngân hàng chưa nối"), ("chi", "khoản chi")) if gt["so_" + k]]
        s.append(f"✍️ {G} tự ghi năm {now.year}: " + ("; ".join(phan) if phan else "chưa ghi gì") + ".")
        sao_ke = self.kn.sao_ke_cua(ma) if self.btb else {}
        if sao_ke:
            s.append(f"📄 File sao kê {g} đã gửi (ngân hàng chưa nối): " + "; ".join(
                f"{x.get('ten')} •••{str(x.get('so_tk') or '')[-4:]} – {len(x['dong'])} giao dịch "
                f"({x['dong'][0][0][8:10]}/{x['dong'][0][0][5:7]}–{x['dong'][-1][0][8:10]}/{x['dong'][-1][0][5:7]})"
                for x in sao_ke.values() if x.get("dong")) + ". Nhắn **xóa sao kê** để xóa.")
        nh = self.kn.doc_nhan(ma, day_du=True)
        nguoi = nh.get("nguoi") or {}
        s.append(f"🏷️ Nhãn {g} đã gắn: {len(nh.get('khoan') or {})} khoản; em nhớ {len(nguoi)} người chuyển"
                 + (" (" + ", ".join(sorted({TEN_NHAN.get(v.get('nhan'), v.get('nhan')) for v in nguoi.values()})) + ")" if nguoi else "") + ".")
        try:
            no = [x for x in self.may_chu.doc_so_no(ma, mau=lambda: dtn.so_no_mau(ma, now)) if x["con_lai"] > 0]
            s.append(f"📒 Sổ nợ: {len(no)} người còn nợ, tổng {nv_tien(sum(x['con_lai'] for x in no))}.")
        except Exception:  # noqa: BLE001
            pass
        s.append(f"⏰ Lời nhắc trên máy này: {len(p['tt'].get('nhac') or [])}.")
        nghi = self.so.ngay_nghi(ma)
        s.append(f"⚙️ Cài đặt: hỏi khoản chưa rõ từ {nv_tien(self.so.nguong_hoi(ma))}"
                 + (f"; nghỉ cố định: {', '.join(nv.THU[x + 2] for x in nghi['thu'])}" if nghi["thu"] else "")
                 + f"; tổng kết tối: {'bật' if p['tt'].get('tong_ket_cuoi_ngay') else 'tắt'}.")
        s += ["", f"✏️ **Sửa**: **sửa khoản 200k** (đổi nhãn một khoản tiền vào), **quên người** (bỏ người em đã nhớ), "
                  f"**xóa tiền mặt ngày 15/12**, **xóa tiền ví vừa ghi**. Khoản ngân hàng báo thì chỉ đổi nhãn, không sửa số tiền hay ngày "
                  f"(sửa thì sổ không khớp sao kê khi thuế kiểm tra).",
              f"📥 **Lấy sổ**: **sổ doanh thu** (tháng này), **sổ doanh thu tháng 11**, **sổ doanh thu cả năm** – em gửi bằng tin nhắn "
              f"theo mẫu S1a-HKD.",
              f"🛑 **Ngừng / xóa**: **thu hồi ngân hàng B** (thôi cho em xem một ngân hàng), **hủy liên kết** (máy cuối cùng: em thu hồi hết "
              f"quyền và **xóa toàn bộ** dữ liệu trên). Nên lấy sổ trước: luật bắt hộ giữ sổ ít nhất 5 năm."]
        return "\n".join(s)

    def _hoi_sua_khoan(self, chat_id, p, gd_ho, so_tien, ngay, now):
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        if not so_tien:
            self.gui(chat_id, f"Dạ {g} muốn sửa khoản **bao nhiêu tiền**? Nhắn ví dụ **sửa khoản 200k** hoặc **sửa khoản 2tr hôm qua** nha.")
            return
        v = gd_ho[(gd_ho["so_tien"] == int(so_tien)) & (gd_ho["thoi_gian"] <= now) & (gd_ho["thoi_gian"] > now - timedelta(days=400 if ngay else 60))]
        if isinstance(ngay, int):
            v = v[v["thoi_gian"].dt.date == now.date() - timedelta(days=ngay)]
        elif isinstance(ngay, tuple) and ngay_tu_bo(ngay, now.date()):
            v = v[v["thoi_gian"].dt.date == ngay_tu_bo(ngay, now.date())]
        v = v.sort_values("thoi_gian", ascending=False).head(5)
        if not len(v):
            self.gui(chat_id, f"Dạ em không thấy khoản tiền vào **{nv_tien(so_tien)}** nào " + ("ngày đó" if ngay else "trong 60 ngày qua")
                     + f" {g} ạ." + ("" if ngay else " Khoản cũ hơn thì nhắn kèm ngày, ví dụ **sửa khoản 2tr ngày 10/3**."))
            return
        ds = [dict(ma_gd=str(r.ma_gd), ma_nh=str(r.ma_nh), so_tien=int(r.so_tien), luc=r.thoi_gian, nguoi=str(r.nguoi_chuyen),
                   ngan_hang=str(r.ngan_hang_nhan), loai=r.loai, xac=r.xac_nhan) for r in v.itertuples()]
        p["nut_cho"] = []
        if len(ds) == 1:
            self._hoi_nhan_moi(chat_id, p, ds[0])
            return
        p["cho_sua"] = dict(buoc="chon", ds=ds)
        dong = "\n".join(f"{i} – {x['luc']:%H:%M %d/%m} · {x['ngan_hang']} · {x['nguoi'].replace('*', '•')} · đang là: "
                         f"{nhan_hien_tai(x['loai'], x['xac'], g)}" for i, x in enumerate(ds, 1))
        self.gui(chat_id, f"Có {len(ds)} khoản **{nv_tien(so_tien)}**, {g} muốn sửa khoản nào?\n{dong}\n0 – Thôi")

    def _hoi_nhan_moi(self, chat_id, p, x):
        g = HO_MAU[p["ho"]]["goi"]
        if not sua_duoc(x["loai"], x["xac"]):
            p["cho_sua"] = None
            self.gui(chat_id, f"Dạ khoản {nv_tien(x['so_tien'])} lúc {x['luc']:%H:%M %d/%m} em xếp theo quy tắc là **"
                              f"{nhan_hien_tai(x['loai'], x['xac'], g)}** (theo số tài khoản / nội dung ngân hàng ghi) nên không đổi ở đây. "
                              f"Thấy sai thì {g} nhắn **gặp nhân viên** nha.")
            return
        p["cho_sua"] = dict(buoc="nhan", x=x)
        self.gui(chat_id, f"Khoản **{nv_tien(x['so_tien'])}** lúc {x['luc']:%H:%M %d/%m} vào {x['ngan_hang']}, từ "
                          f"{x['nguoi'].replace('*', '•')} – đang là: **{nhan_hien_tai(x['loai'], x['xac'], g)}**. Đổi thành:\n"
                          f"1 – Tiền hàng\n2 – Tiền cá nhân\n3 – Tiền {g} tự chuyển (tài khoản của {g})\n"
                          f"4 – Khách trả nợ (đã tính lúc bán chịu, không cộng lại)\n5 – Bỏ nhãn, để em tự phân loại lại\n0 – Thôi")

    def _tin_sao_giam(self, ma, now):
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        nhan = self.kn.doc_nhan(ma, day_du=True) if hasattr(self.kn, "doc_nhan") else {}
        k, n = nhan.get("khoan") or {}, nhan.get("nguoi") or {}
        dt = self._dt_nam_tam(ma, now)
        return (f"Doanh thu năm chỉ giảm khi có khoản được **bỏ ra khỏi tiền bán**: {g} (hoặc người nhà coi chung) trả lời là tiền người nhà, "
                f"tiền tự chuyển, khách trả nợ cũ; hoặc em **nhớ người chuyển** nên bỏ luôn các khoản cũ của người đó.\n"
                f"Hiện có **{len(k)} khoản** {g} đã chỉ em phân loại, em nhớ **{len(n)} người** chuyển."
                + (f" Doanh thu năm bây giờ: **{nv_tien(dt[0])}**." if dt else "")
                + f"\n👉 Nhắn **danh sách giải trình** để xem từng khoản không tính kèm lý do. Nhầm thì nhắn **quên người** hoặc **sửa khoản 2tr**.")

    _TEN_TACH = {"ca_nhan": "tiền người nhà / tiền riêng", "tu_chuyen": "tiền {g} tự chuyển", "tien_hang": "tiền bán hàng"}

    def _hoi_tach_loi(self, chat_id, p, nhan, so_tien, ngay, now):
        """Chủ hộ tự nói "khoản 2 triệu hôm qua là tiền mẹ gửi": tìm khoản tiền VÀO đúng số tiền (và ngày nếu có), đưa ra đủ giờ, ngân hàng,
        người chuyển, nội dung, hỏi xác nhận. Chưa xác nhận thì KHÔNG đổi gì (trước đây câu này rơi vào AI, AI nói đã ghi nhận mà sổ không đổi)."""
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        gd_ho = self.kn.giao_dich_ho(ma, now)[0]
        if gd_ho is None or not len(gd_ho):
            self.gui(chat_id, f"Dạ em chưa có tiền vào nào của {g} để tìm khoản đó.")
            return
        dau_nam = datetime(now.year - (now.month == 1), 1, 1)
        v = gd_ho[(gd_ho["so_tien"] == int(so_tien)) & (gd_ho["thoi_gian"] <= now) & (gd_ho["thoi_gian"] >= dau_nam)]
        d = None
        if isinstance(ngay, int):
            d = now.date() - timedelta(days=ngay)
        elif isinstance(ngay, tuple):
            d = ngay_tu_bo(ngay, now.date())
        if d:
            v = v[v["thoi_gian"].dt.date == d]
        v = v.sort_values("thoi_gian", ascending=False)
        ten_tach = self._TEN_TACH[nhan].format(g=g)
        if not len(v):
            self.gui(chat_id, f"Dạ em không thấy khoản tiền vào **{nv_tien(so_tien)}** nào " + (f"ngày {d:%d/%m}" if d else "từ đầu năm")
                     + f" {g} ạ. {G} nhắn **xem khoản chưa rõ** để em hỏi từng khoản lớn, hoặc nói kèm ngày, ví dụ "
                       f"**khoản {nv_tien(so_tien)} ngày 27/12 là tiền mẹ gửi**.")
            return
        ds = [dict(ma_gd=str(r.ma_gd), ma_nh=str(r.ma_nh), so_tien=int(r.so_tien), luc=r.thoi_gian, nguoi=str(r.nguoi_chuyen),
                   ngan_hang=str(r.ngan_hang_nhan), loai=r.loai, xac=r.xac_nhan, khoa_nguoi=str(getattr(r, "khoa_nguoi", "") or ""),
                   noi_dung=str(getattr(r, "noi_dung", "") or "")) for r in v.head(6).itertuples()]
        p["nut_cho"] = []
        if len(ds) == 1:
            self._hoi_xac_nhan_tach(chat_id, p, ds[0], nhan)
            return
        if nhan == "ca_nhan":  # chỉ một khoản có nội dung kiểu người nhà ("ME GUI CON") → hỏi thẳng khoản đó
            nha = [x for x in ds if dl.doan_quy_tac(x["noi_dung"]) == "nguoi_nha" and x["loai"] == "ban_hang"]
            if nha:  # khoản gần nhất có nội dung kiểu người nhà ("ME GUI CON") – thường là khoản chủ quán đang nói tới
                self._hoi_xac_nhan_tach(chat_id, p, nha[0], nhan,
                                        them=f"\n_Có {len(v) - 1} khoản {nv_tien(so_tien)} khác. Không phải khoản này thì nhắn **0** rồi nói kèm ngày, "
                                             f"ví dụ **khoản {nv_tien(so_tien).replace(' đồng', 'đ')} ngày 1/11 là tiền mẹ gửi**._")
                return
        p["cho_sua"] = dict(buoc="chon_tach", ds=ds, nhan=nhan)
        dong = "\n".join(f"{i} – {x['luc']:%H:%M %d/%m} · {x['ngan_hang']} · {x['nguoi'].replace('*', '•')}"
                         + (f" · “{x['noi_dung']}”" if x["noi_dung"] else "") + f" · đang là: {nhan_hien_tai(x['loai'], x['xac'], g)}"
                         for i, x in enumerate(ds, 1))
        them = f"\n_(Còn {len(v) - len(ds)} khoản cùng số tiền cũ hơn: nói kèm ngày để em tìm đúng.)_" if len(v) > len(ds) else ""
        self.gui(chat_id, f"Có {len(ds)} khoản **{nv_tien(so_tien)}** chuyển vào. Khoản nào là **{ten_tach}** {g}?\n{dong}\n0 – Thôi{them}")

    def _hoi_xac_nhan_tach(self, chat_id, p, x, nhan, them=""):
        g = HO_MAU[p["ho"]]["goi"]
        if not sua_duoc(x["loai"], x["xac"]):
            p["cho_sua"] = None
            self.gui(chat_id, f"Dạ khoản {nv_tien(x['so_tien'])} lúc {x['luc']:%H:%M %d/%m} em xếp theo quy tắc là **"
                              f"{nhan_hien_tai(x['loai'], x['xac'], g)}** (theo số tài khoản / nội dung ngân hàng ghi) nên không đổi ở đây. "
                              f"Thấy sai thì {g} nhắn **gặp nhân viên** nha.")
            return
        hien = nhan_hien_tai(x["loai"], x["xac"], g)
        nd = f", nội dung “{x['noi_dung']}”" if x.get("noi_dung") else ""
        dau = (f"Khoản **{nv_tien(x['so_tien'])}** lúc {x['luc']:%H:%M} ngày {x['luc']:%d/%m}, vào **{x['ngan_hang']}**, từ "
               f"{x['nguoi'].replace('*', '•')}{nd} – đang là: **{hien}**.")
        if nhan == "ca_nhan" and x["loai"] == "ca_nhan" or nhan == "tu_chuyen" and x["loai"] == "tu_chuyen" and x["xac"] != "trung_ten" \
                or nhan == "tien_hang" and x["loai"] == "ban_hang" and x["xac"] != "mac_dinh":
            p["cho_sua"] = None
            self.gui(chat_id, dau + " Khoản này em đã xếp đúng như vậy rồi, không cần đổi.")
            return
        ten_tach = self._TEN_TACH[nhan].format(g=g)
        p["cho_sua"] = dict(buoc="xac_tach", x=x, nhan=nhan)
        if nhan == "ca_nhan":
            self.gui(chat_id, dau + f"\n{viet_hoa(g)} nói đây là **{ten_tach}**: em bỏ ra khỏi tiền bán nha?\n\n"
                              f"1 – Đúng, chỉ khoản này\n2 – Đúng, và nhớ luôn người này (lần sau tự bỏ ra)\n0 – Thôi, giữ như cũ" + them)
            return
        self.gui(chat_id, dau + f"\nĐổi thành **{ten_tach}** nha {g}?\n\n1 – Đúng\n0 – Thôi, giữ như cũ" + them)

    def _tra_loi_sua(self, chat_id, p, t, now):
        c = p["cho_sua"]
        g = HO_MAU[p["ho"]]["goi"]
        if t in ("0", "thoi", "huy"):
            p["cho_sua"] = None
            self.gui(chat_id, "Dạ em giữ nguyên.")
            return True
        if re.fullmatch(r"(dung|phai|u|uh|um|ok|oke|chuan|dong y|co)( roi| vay| do| em| nha| a)*", t):
            if c["buoc"] == "xac_tach":
                t = "1"
            elif c["buoc"] in ("chon", "chon_tach"):
                self.gui(chat_id, f"Dạ {g} nhắn **số thứ tự** của khoản (1 tới {len(c['ds'])}) nha, 0 để thôi.")
                return True
        if not t.isdigit():
            p["cho_sua"] = None  # nhắn câu khác → thôi sửa, trả lời câu đó
            return False
        i = int(t)
        if c["buoc"] == "chon_tach":
            if not 1 <= i <= len(c["ds"]):
                self.gui(chat_id, f"Dạ {g} nhắn số từ 1 tới {len(c['ds'])} nha (0 để thôi).")
                return True
            self._hoi_xac_nhan_tach(chat_id, p, c["ds"][i - 1], c["nhan"])
            return True
        if c["buoc"] == "xac_tach":
            x, nhan, ma = c["x"], c["nhan"], p["ho"]
            nho = nhan == "ca_nhan" and i == 2 and x.get("khoa_nguoi")
            if i not in (1, 2) or i == 2 and nhan != "ca_nhan":
                self.gui(chat_id, f"Dạ {g} nhắn **1**" + (" hoặc **2**" if nhan == "ca_nhan" else "") + " nha (0 để thôi).")
                return True
            truoc = self._dt_nam_tam(ma, now)
            self.kn.gan_nhan(ma, nhan, ma_gd=x["ma_gd"], mo_ta=f"{x['so_tien']}đ {x['luc']:%Y-%m-%d %H:%M} – chủ hộ nói", ma_nh=x.get("ma_nh"))
            if nho:
                self.kn.gan_nhan(ma, nhan, khoa_nguoi_=x["khoa_nguoi"], mo_ta=x["nguoi"])
            sau = self._dt_nam_tam(ma, now)
            p["cho_sua"] = None
            s = (f"➖ Dạ, em bỏ **{nv_tien(x['so_tien'])}** lúc {x['luc']:%H:%M %d/%m} ra, không tính là tiền bán." if nhan != "tien_hang"
                 else f"✅ Dạ, em tính khoản **{nv_tien(x['so_tien'])}** lúc {x['luc']:%H:%M %d/%m} là **tiền bán**.")
            if nho:
                s += f" Lần sau {x['nguoi'].replace('*', '•')} chuyển vào em tự bỏ ra luôn."
            if truoc and sau and truoc[0] != sau[0]:
                doi = truoc[0] - sau[0]
                s += (f"\n🧾 Doanh thu năm: **{nv_tien(sau[0])}** ({'giảm' if doi > 0 else 'tăng'} {nv_tien(abs(doi))}"
                      + (", gồm cả các khoản cũ của người này" if nho and abs(doi) > x["so_tien"] else "") + ").")
            s += f"\n_Nhầm thì nhắn **sửa khoản {nv_tien(x['so_tien']).replace(' đồng', 'đ')}**" + (" hoặc **quên người**" if nho else "") + "._"
            self.gui(chat_id, s)
            return True
        if c["buoc"] == "chon":
            if not 1 <= i <= len(c["ds"]):
                self.gui(chat_id, f"Dạ {g} nhắn số từ 1 tới {len(c['ds'])} nha (0 để thôi).")
                return True
            self._hoi_nhan_moi(chat_id, p, c["ds"][i - 1])
            return True
        x = c["x"]
        nhan = {1: "tien_hang", 2: "ca_nhan", 3: "tu_chuyen", 4: "thu_no"}.get(i)
        if i == 5:
            self.kn.bo_nhan(p["ho"], ma_gd=x["ma_gd"])
            moi = "để em tự phân loại lại"
        elif nhan:
            self.kn.gan_nhan(p["ho"], nhan, ma_gd=x["ma_gd"], mo_ta=f"{x['so_tien']}đ – chủ hộ sửa", ma_nh=x.get("ma_nh"))
            moi = TEN_NHAN[nhan]
        else:
            self.gui(chat_id, f"Dạ {g} nhắn số từ 1 tới 5 nha (0 để thôi).")
            return True
        p["cho_sua"] = None
        self.gui(chat_id, f"✅ Đã đổi khoản **{nv_tien(x['so_tien'])}** lúc {x['luc']:%H:%M %d/%m} thành **{moi}**. Doanh thu và các bảng "
                          f"em tính lại theo nhãn mới.")
        return True

    def _hoi_quen_nguoi(self, chat_id, p):
        ma = p["ho"]
        g = HO_MAU[ma]["goi"]
        nguoi = sorted((self.kn.doc_nhan(ma, day_du=True).get("nguoi") or {}).items(), key=lambda kv: -(kv[1].get("luc") or 0))
        if not nguoi:
            self.gui(chat_id, f"Dạ em chưa nhớ người chuyển nào của {g} cả.")
            return
        ds = nguoi[:9]
        p["cho_quen"] = dict(ds=[k for k, _ in ds])
        p["nut_cho"] = []
        dong = "\n".join(f"{i} – {(v.get('mo_ta') or 'người chuyển').replace('*', '•')}: {TEN_NHAN.get(v.get('nhan'), v.get('nhan'))}"
                         + (f" (nhớ từ {datetime.fromtimestamp(v['luc'], TZ):%d/%m})" if v.get("luc") else "")
                         for i, (_, v) in enumerate(ds, 1))
        self.gui(chat_id, f"Em đang nhớ {len(nguoi)} người chuyển. {viet_hoa(g)} muốn em **quên** người nào (tiền của người đó em xếp lại "
                          f"như bình thường)?\n{dong}\n0 – Thôi")

    def _tra_loi_quen(self, chat_id, p, t):
        c = p["cho_quen"]
        if t in ("0", "thoi"):
            p["cho_quen"] = None
            self.gui(chat_id, "Dạ em vẫn nhớ như cũ.")
            return True
        if not t.isdigit() or not 1 <= int(t) <= len(c["ds"]):
            p["cho_quen"] = None
            return False
        self.kn.bo_nhan(p["ho"], khoa_nguoi_=c["ds"][int(t) - 1])
        p["cho_quen"] = None
        self.gui(chat_id, "✅ Em đã quên người đó. Tiền người đó chuyển vào em xếp lại như bình thường (không qua mã QR quầy thì "
                          "tạm tính là tiền hàng, khoản lớn em hỏi lại).")
        return True

    @staticmethod
    def _ghi_chu_ngan(hieu_ngan, so_tien, loai):
        """Câu dặn khi khách nhắn số trần ("800") và em hiểu là ngàn."""
        if not hieu_ngan:
            return ""
        return (f"\n_Em hiểu **{so_tien // 1000}** là **{nv_tien(so_tien)}** (ngàn đồng). Không phải thì nhắn **xóa {loai} vừa ghi** "
                f"rồi nhắn lại kèm đơn vị, ví dụ {so_tien // 1000}k._")

    def _tin_so_doanh_thu(self, ma, gd_ho, now, ky, nam=None):
        """Sổ doanh thu theo mẫu S1a-HKD (Thông tư 152/2025/TT-BTC), gửi bằng tin chữ: mỗi tháng một sổ (dài thì tách tin)."""
        g = HO_MAU[ma]["goi"]
        if ky == "thang_truoc" and now.month == 1:
            ky, nam = 12, now.year - 1
        if isinstance(ky, int) and nam is None and ky > now.month:
            nam = now.year - 1  # tháng 1 hỏi "sổ tháng 12" là tháng 12 năm trước
        nam = now.year - 1 if nam == "truoc" else nam or now.year
        if nam > now.year:
            return [f"Dạ năm {nam} chưa tới {g} ơi."]
        if nam < now.year:
            now = datetime(nam, 12, 31, 23, 59, 59)
        if ky == "ca_nam":
            thang = list(range(1, now.month + 1))
        elif ky == "thang_truoc":
            thang = [now.month - 1] if now.month > 1 else []
        else:
            thang = [ky or now.month]
        if not thang or any(m > now.month for m in thang):
            return [f"Dạ tháng đó chưa tới {g} ơi. Nhắn **sổ doanh thu** (tháng này) hoặc **sổ doanh thu tháng 11** nha."]
        ghi = self.so.ghi_tay(ma)
        ds, tong_nam = [], 0
        for m in thang:
            tu = date(now.year, m, 1)
            den = min(now.date(), (date(now.year, m + 1, 1) if m < 12 else date(now.year + 1, 1, 1)) - timedelta(days=1))
            so = tb.so_doanh_thu(gd_ho, ghi, tu, den)
            tong_nam += so["tong"]
            ds.append(tb.tin_so_doanh_thu(so, viet_hoa(ten_quay(ma)), f"tháng {m}/{now.year}", g))
        if ky == "ca_nam":
            d = th.doanh_thu_nam(gd_ho, now.year, now, ghi)
            ds.append(f"📒 Cộng {len(thang)} tháng năm {now.year}: **{nv_tien(tong_nam)}** (khớp số “thuế năm nay”: "
                      f"{nv_tien(d['tong'])}). Doanh thu năm trên 1 tỷ thì hộ ghi sổ theo mẫu S2a-HKD (chia theo ngành, có dòng thuế).")
        return ds

    def bao_ket_noi(self, chi_cho=False):
        """Lịch nền: báo khách kết quả khi ngân hàng chuyển khách về Xì Mi (đồng ý / từ chối), khách duyệt trong app, đường dẫn /
        mã quá hạn, và các kết nối vừa mất (khách thu hồi trong app ngân hàng, hết hạn). chi_cho=True: chỉ phần kết quả kết nối
        (luồng nhanh, vài giây một lần)."""
        for e in self.kn.kiem_tra_cho():
            chat_id = e.get("chat_id")
            p = self.phien.get(chat_id) if chat_id else None
            if not p or (not e.get("moi") and p.get("ho") != e["ho"]):
                continue
            with self._khoa_may(chat_id):
                self._bao_su_kien_ket_noi(chat_id, p, e, self.gio())
        if chi_cho:
            return
        for e in self.kn.kiem_tra_thu_hoi():
            ten = ten_nh(e["nh"])
            ly = {"da_thu_hoi": "đã bị **thu hồi** (trong app ngân hàng); em đã xóa các khoản đã đánh dấu thuộc ngân hàng này",
                  "het_han": f"đã **hết hạn** (tối đa 180 ngày). Các khoản {HO_MAU[e['ho']]['goi']} đã đánh dấu ở đó em giữ thêm "
                             f"{ct.NGAY_GIU_SAU_HET_HAN} ngày; nhắn **kết nối ngân hàng {ten.replace('Ngân hàng ', '')}** để gia hạn",
                  "khong_mo_duoc_ve": "không mở được (khóa mã hóa đã đổi). Nhắn **kết nối ngân hàng** để kết nối lại"
                  }.get(e.get("ly_do"), "không còn hiệu lực")
            for chat_id, p in list(self.phien.items()):
                if p.get("ho") == e["ho"]:
                    with self._khoa_may(chat_id):
                        self.gui(chat_id, f"ℹ️ Quyền xem **{ten}** của em {ly}. Em không còn đọc tài khoản ở đó; các câu trả lời "
                                          f"sau chỉ tính các ngân hàng còn kết nối.")

    # ---------- tự động hóa: tin chủ động theo HỘ (mỗi tin gửi một lần cho mọi máy Zalo của hộ)
    def _cua_so(self, p):
        """'mien_phi' (khách nhắn trong 48 giờ) | 'gop' (48 giờ – 7 ngày: tin tính phí → gộp) | 'dong' (quá 7 ngày: Zalo OA không cho
        gửi tin tư vấn nữa, phải dùng tin mẫu trả phí) theo quy định tin chủ động của Zalo OA. Chưa biết lần nhắn cuối → miễn phí."""
        luc = p.get("tuong_tac")
        if luc is None:
            return "mien_phi"
        gio = (self.dong_ho_epoch() - luc) / 3600
        if gio <= ct.GIO_MIEN_PHI_OA:
            return "mien_phi"
        return "gop" if gio <= ct.NGAY_TOI_DA_OA * 24 else "dong"

    def tin_theo_ho(self, now):
        """Lượt lịch nền đầy đủ: cảnh báo ngưỡng thuế, nhắc gia hạn quyền xem ngân hàng, nhắc cuối tháng các khoản chưa rõ.
        Chỉ trong khung giờ gửi tin chủ động; máy im quá 7 ngày thì bỏ qua (Zalo OA không cho gửi)."""
        if not (GIO_GUI_CHU_DONG[0] <= self.dong_ho().hour < GIO_GUI_CHU_DONG[1]):
            return 0
        may_theo_ho = {}
        for chat_id, p in self.phien.items():
            if p.get("ho") and self._cua_so(p) != "dong":
                try:
                    if self.may_chu.ho_cua(chat_id) != p["ho"]:
                        continue
                except Exception:  # noqa: BLE001
                    pass
                may_theo_ho.setdefault(p["ho"], []).append(chat_id)
        so = 0
        for ma, cac_may in may_theo_ho.items():
            for khoa, txt in self._tin_cua_ho(ma, now):
                for chat_id in cac_may:
                    with self._khoa_may(chat_id):
                        self.gui(chat_id, txt)
                        self._ghi_nhat_ky(chat_id, ma, "(lịch nền: tin theo hộ)", dict(tra_loi=txt, nguon_y_dinh="tự động hóa"), 0)
                self.so.danh_dau_gui(ma, *khoa)
                so += 1
        return so

    def _tin_cua_ho(self, ma, now):
        """[(các khóa cờ đã gửi, nội dung)] các tin đến hạn của hộ `ma`. Đánh dấu khóa SAU khi gửi (lỗi mạng thì lần sau gửi lại)."""
        if not self.kn.da_ket_noi(ma) and not (ct.TIN_GON and self._co_so(ma)):
            return []
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
        ra = []
        # (1) quyền xem ngân hàng sắp hết hạn: nhắc khi còn ≤ 7 ngày và ≤ 1 ngày (mỗi mốc một lần cho mỗi lần đồng ý)
        for x in self.kn.sap_het_han(max(ct.NGAY_NHAC_HET_HAN)):
            if x["ho"] != ma:
                continue
            con = x["con_giay"] / 86400
            moc = min([m for m in ct.NGAY_NHAC_HET_HAN if con <= m], default=None)
            if moc is None:
                continue
            khoa = f"het_han:{x['ma_dong_y']}:{moc}"
            if self.so.da_gui(ma, khoa):
                continue
            ten = ten_nh(x["nh"])
            con_ngay = max(1, int(-(-x["con_giay"] // 86400)))
            ra.append(([khoa] + [f"het_han:{x['ma_dong_y']}:{m}" for m in ct.NGAY_NHAC_HET_HAN if m > moc],
                       f"⏳ Quyền xem **{ten}** của em còn **{con_ngay} ngày** (hết hạn {ngay_vn(x['het_han'])}). Hết hạn thì em không "
                       f"đọc được tiền vào ở {ten} nữa, số doanh thu sẽ thiếu.\n\n👉 Nhắn **gia hạn ngân hàng {ten.replace('Ngân hàng ', '')}** "
                       f"rồi bấm Đồng ý trong app {ten} (như lần đầu). Duyệt xong em mới bỏ quyền cũ nên không bị gián đoạn."))
        if not ct.DOC_NEN:  # Thông tư 64: chỉ đọc ngân hàng khi chủ hộ chủ động hỏi → tin tự gửi không nêu số, chỉ nhắc
            return ra + self._tin_khong_doc(ma, now)
        gd_ho = None
        # (2) doanh thu năm chạm 80% / 90% / 100% ngưỡng 1 tỷ: báo mốc cao nhất, mỗi mốc một lần mỗi năm
        try:
            gd_ho = self.kn.giao_dich_ho(ma, now)[0]
            d = th.doanh_thu_nam(gd_ho, now.year, now, self.so.ghi_tay(ma))
            muc = th.muc_canh_bao(d["tong"], now.year)
            if muc and not self.so.da_gui(ma, f"thue:{now.year}:{muc}"):
                ra.append(([f"thue:{now.year}:{m}" for m in ct.MOC_CANH_BAO if m <= muc],
                           th.tin_canh_bao(d, muc, ct.NGANH_HO.get(ma, "khac"), g, G)))
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        # (4) trước hạn báo doanh thu năm (và khai thuế quý nếu doanh thu năm trên 1 tỷ): nhắc khi còn 7 ngày và 1 ngày, kèm con số
        if gd_ho is not None:
            try:
                ra += self._tin_han_thue(ma, now, gd_ho, g, G)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        # (5) mỗi tuần một lần: ngày không có tiền vào nào và chủ hộ không ghi gì → hỏi nghỉ bán hay quên ghi tiền mặt
        if gd_ho is not None:
            try:
                x = self._tin_ngay_thieu(ma, now, gd_ho, g, G)
                if x:
                    ra.append(x)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
        # (3) 3 ngày cuối tháng: còn khoản chưa rõ nguồn → nhắc xem lại trước khi chốt sổ tháng (một lần mỗi tháng)
        cuoi = (now.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        khoa = f"cuoi_thang:{now:%Y-%m}"
        if (cuoi.day - now.day) < ct.SO_NGAY_NHAC_CUOI_THANG and not self.so.da_gui(ma, khoa) and gd_ho is not None:
            ds = tb.khoan_can_xem(gd_ho, *tb.ky_thang(now)[:2], nguong=self.so.nguong_hoi(ma), gioi_han=10_000,
                                  no=self._no_khop(ma, now, gd_ho))
            if ds:
                tong = sum(k["so_tien"] for k in ds)
                ra.append(([khoa], f"📒 Sắp hết tháng {now.month} rồi {g}. Còn **{len(ds)} khoản chưa rõ nguồn**, tổng {nv_tien(tong)}, đang "
                                   f"được tạm tính là tiền hàng. Nhắn **xem khoản chưa rõ** để em hỏi từng khoản trước khi {g} chốt sổ "
                                   f"tháng – khoản nào là tiền nhà thì loại ra, đỡ bị tính thuế oan."))
        return ra

    def _tin_han_thue(self, ma, now, gd_ho, g, G):
        """[(khóa, tin)] nhắc hạn báo doanh thu năm trước/năm nay và hạn khai quý (hộ trên 1 tỷ) còn ≤ 7 / ≤ 1 ngày."""
        ra, nganh, ghi = [], ct.NGANH_HO.get(ma, "khac"), self.so.ghi_tay(ma)
        ky = [(nam, None, ct.han_thong_bao_doanh_thu(nam)) for nam in (now.year - 1, now.year)]
        ky += [(now.year, q, ct.han_khai_quy(now.year, q)) for q in (1, 2, 3)]
        for nam, quy, han in ky:
            con = (han - now.date()).days
            if not 0 <= con <= max(ct.NGAY_NHAC_HAN_THUE):
                continue
            moc = min(m for m in ct.NGAY_NHAC_HAN_THUE if con <= m)
            goc = f"han_thue:{nam}:{quy or 'nam'}"
            if self.so.da_gui(ma, f"{goc}:{moc}"):
                continue
            cuoi_ky = min(now, datetime(nam, 3 * quy + 1, 1) - timedelta(seconds=1) if quy else datetime(nam, 12, 31, 23, 59, 59))
            d = th.doanh_thu_nam(gd_ho, nam, cuoi_ky, ghi)
            if quy:
                if d["tong"] <= ct.nguong(nam)["mien"]:
                    continue  # chưa trên 1 tỷ: không khai quý
                d_truoc = th.doanh_thu_nam(gd_ho, nam, datetime(nam, 3 * quy - 2, 1) - timedelta(seconds=1), ghi) if quy > 1 else None
                txt = th.tin_nhac_han(d, han, con, nganh, g, G, quy=quy, d_truoc=d_truoc)
            else:
                txt = th.tin_nhac_han(d, han, con, nganh, g, G)
            ra.append(([f"{goc}:{m}" for m in ct.NGAY_NHAC_HAN_THUE if m >= moc], txt))
        return ra

    def _tin_ngay_thieu(self, ma, now, gd_ho, g, G):
        """(khóa, tin) hỏi các ngày 7 ngày qua không có tiền vào, không ghi gì (chưa hỏi lần nào); mỗi tuần tối đa một tin."""
        tuan = now.isocalendar()
        khoa_tuan = f"ngay_thieu:{tuan[0]}-W{tuan[1]:02d}"
        if self.so.da_gui(ma, khoa_tuan) or gd_ho is None or not len(gd_ho):
            return None
        tu = max(now.date() - timedelta(days=7), gd_ho["thoi_gian"].min().date())
        ds = [d for d in tb.ngay_thieu(gd_ho, self.so.ghi_tay(ma), tu, now.date() - timedelta(days=1), self.so.ngay_nghi(ma))
              if not self.so.da_gui(ma, f"ngay_thieu_d:{d.isoformat()}")]
        if not ds:
            return None
        ten = ", ".join(f"{tb.nv.THU[d.isoweekday() + 1]} {d:%d/%m}" for d in ds)
        vd = ds[0].strftime("%d/%m")
        txt = (f"📅 {G} ơi, {'ngày' if len(ds) == 1 else 'mấy ngày'} này em không thấy khoản tiền vào nào và {g} cũng chưa ghi gì: **{ten}**. "
               f"Sổ doanh thu cần ghi đủ những ngày có bán.\n• Hôm đó có bán thu tiền mặt → nhắn **tiền mặt ngày {vd} 500k** (số của {g})"
               f"\n• Hôm đó nghỉ bán → nhắn **nghỉ ngày {vd}**" + (f" (nhiều ngày: **nghỉ ngày {vd}, {ds[1]:%d/%m}**)" if len(ds) > 1 else "")
               + f"\n• Nghỉ cố định hằng tuần → nhắn ví dụ **tôi nghỉ chủ nhật**, em nhớ và không hỏi nữa.")
        return ([khoa_tuan] + [f"ngay_thieu_d:{d.isoformat()}" for d in ds], txt)

    # ---------- tự động hóa: tin chủ động
    def chay_lich_mot_may(self, chat_id, p, now, bat_ke_gio=False, chi_loi_nhac=False):
        if not p.get("ho"):
            return 0
        try:
            if self.may_chu.ho_cua(chat_id) != p["ho"]:  # đã hủy liên kết từ app → không gửi tin chủ động nữa
                return 0
        except Exception:  # noqa: BLE001
            pass
        # ngoài khung giờ: chỉ gửi lời nhắc chính khách hẹn giờ (khách tự chọn giờ đó), không gửi tin chủ động khác
        ngoai_gio = not bat_ke_gio and not (GIO_GUI_CHU_DONG[0] <= self.dong_ho().hour < GIO_GUI_CHU_DONG[1])
        so = 0
        if chi_loi_nhac and not any(n_ for n_ in p["tt"].get("nhac") or []):
            return 0  # lượt quét nhanh mà máy này không có lời nhắc nào → khỏi dựng trợ lý
        cua_so = "mien_phi" if bat_ke_gio else self._cua_so(p)
        if cua_so == "dong" and not chi_loi_nhac:  # quá 7 ngày khách không nhắn: Zalo OA không cho gửi tin tư vấn
            print(f"[{self.dong_ho():%H:%M:%S}] {ma_may(chat_id)}: khách im quá {ct.NGAY_TOI_DA_OA} ngày → dừng tin chủ động "
                  "(ngoài đời cần tin mẫu ZNS trả phí)", flush=True)
            return 0
        if self.btb and not ct.DOC_NEN and not bat_ke_gio and not p["tt"].get("nguong_bao_tien"):
            # không tự đọc ngân hàng (trừ khi chủ hộ tự bật "báo em khi có khoản từ …"): chỉ gửi lời nhắc đã hẹn và câu nhắc chốt sổ buổi tối
            for r in self.tro_ly(now, p["ho"], khong_doc=True).tin_chu_dong(p["ho"], now, p["tt"], chi_loi_nhac=True, ngoai_gio=ngoai_gio):
                self.gui_ket_qua(chat_id, p, r, "(lịch nền: lời nhắc)", chu_dong=True)
                so += 1
            tre = ngoai_gio and self.dong_ho().hour != int(p.get("gio_nhac") or 0)  # chủ hộ tự chọn nhắc lúc 21 giờ thì vẫn nhắn
            return so if tre or chi_loi_nhac else so + self._nhac_chot(chat_id, p, now)
        for r in self.tro_ly(now, p["ho"]).tin_chu_dong(p["ho"], now, p["tt"], chi_loi_nhac=chi_loi_nhac, ngoai_gio=ngoai_gio):
            if cua_so == "gop" and r.get("loai_tin") == "bao_tien_vao":  # quá 48 giờ: gộp báo tiền vào, 1 tin/ngày
                gop = p.get("gop_tien") or dict(ngay=now.date().isoformat(), so_khoan=0, tong=0, da_gui=False)
                if gop["ngay"] != now.date().isoformat():
                    gop = dict(ngay=now.date().isoformat(), so_khoan=0, tong=0, da_gui=False)
                gop["so_khoan"] += r["gop"]["so_khoan"]
                gop["tong"] += r["gop"]["tong"]
                gop["nguong"] = r["gop"]["nguong"]
                p["gop_tien"] = gop
                continue
            if r.get("loai_tin") == "tong_ket_toi" and self.btb and not p.get("cho_tach"):
                r = self._them_khoan_chua_ro_toi(p, r, now)
            self.gui_ket_qua(chat_id, p, r, "(lịch nền: tin chủ động)", chu_dong=True)
            so += 1
        gop = p.get("gop_tien")
        if (cua_so == "gop" and gop and not gop["da_gui"] and gop["so_khoan"] and gop["ngay"] == now.date().isoformat()
                and self.dong_ho().hour >= ct.GIO_GUI_TIN_GOP and not ngoai_gio and not chi_loi_nhac):
            G = viet_hoa(HO_MAU[p["ho"]]["goi"])
            txt = (f"📬 {G} ơi, hôm nay em ghi nhận **{gop['so_khoan']} khoản** từ {nv_tien(gop['nguong'])} trở lên, tổng "
                   f"**{nv_tien(gop['tong'])}**.\n_{G} chưa nhắn em hơn 2 ngày nên em gộp lại thành 1 tin mỗi ngày cho đỡ phiền. Nhắn em "
                   f"bất cứ gì là em báo từng khoản như cũ._")
            self.gui(chat_id, txt)
            self._ghi_nhat_ky(chat_id, p["ho"], "(lịch nền: tin gộp tiền vào)", dict(tra_loi=txt, nguon_y_dinh="tự động hóa"), 0)
            gop["da_gui"] = True
            so += 1
        return so

    def chay_lich(self, chi_loi_nhac=False):
        """chi_loi_nhac=True: lượt quét nhanh (mỗi QUET_NHAC_GIAY giây) chỉ gửi lời nhắc đến giờ; lượt đầy đủ mỗi phút gửi mọi tin chủ động."""
        now = self.gio()
        if self.ghi_tep and self._ngay_don != self.dong_ho().date():  # mỗi ngày dọn nhật ký trò chuyện một lần
            try:
                self.don_nhat_ky()
            except OSError as e:
                print(f"Không dọn được nhật ký trò chuyện: {e}", flush=True)
            self._ngay_don = self.dong_ho().date()
        if self.btb:
            try:
                self.bao_ket_noi()
            except Exception:  # noqa: BLE001 – lỗi phần kết nối không được làm dừng lời nhắc
                traceback.print_exc()
            if not chi_loi_nhac:
                try:
                    self.tin_theo_ho(now)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()
        for chat_id, p in list(self.phien.items()):
            with self._khoa_may(chat_id):
                try:
                    self.chay_lich_mot_may(chat_id, p, now, chi_loi_nhac=chi_loi_nhac)
                except Exception:  # noqa: BLE001
                    traceback.print_exc()


# ------------------------------------------------------------------ chạy
def doc_bi_mat(ten):
    p = os.path.join(THU_MUC, ".streamlit", "secrets.toml")
    if os.path.exists(p):
        try:
            with open(p, "rb") as f:
                v = tomllib.load(f).get(ten)
            if v:
                return str(v).strip()
        except Exception:  # noqa: BLE001
            print("Không đọc được .streamlit/secrets.toml (sai cú pháp TOML?)", flush=True)
    return (os.environ.get(ten) or "").strip() or None


def chay(args):
    token = doc_bi_mat("ZALO_BOT_TOKEN")
    if token and token.startswith("DAN_"):
        token = None  # vẫn là chữ mẫu trong secrets.toml
    if not token:
        print("Thiếu ZALO_BOT_TOKEN. Thêm dòng sau vào .streamlit/secrets.toml (không đưa file này lên GitHub):\n"
              '  ZALO_BOT_TOKEN = "token bot nhận từ Zalo Bot Manager"')
        return 2
    api = ApiZalo(token)
    try:
        toi = api.goi("getMe")
    except LoiZalo as e:
        print(f"Token không dùng được ({e}). Kiểm tra lại ZALO_BOT_TOKEN.")
        return 2
    except OSError as e:
        print(f"Không kết nối được Zalo ({e}). Kiểm tra mạng.")
        return 2
    try:
        api.goi("deleteWebhook")  # getUpdates chỉ chạy khi bot không đặt webhook
    except Exception:  # noqa: BLE001
        pass
    ai = None
    if not args.du_phong:  # các khóa có trong secrets.toml, xếp hàng theo AI_UU_TIEN (mặc định claude,gemini,viettel: Viettel chưa chạy với khóa thật nên để cuối); hết cả thì quy tắc
        from ai_viettel import tao_ai_noi_tiep
        ai = tao_ai_noi_tiep(dict(claude=doc_bi_mat("ANTHROPIC_API_KEY"), viettel=doc_bi_mat("VIETTEL_API_KEY"), gemini=doc_bi_mat("GEMINI_API_KEY"),
                                  model_claude=doc_bi_mat("CLAUDE_MODEL"), model_gemini=doc_bi_mat("GEMINI_MODEL"), model_viettel=doc_bi_mat("VIETTEL_MODEL"),
                                  tran_usd_ngay=doc_bi_mat("CLAUDE_TRAN_USD_NGAY")), doc_bi_mat("AI_UU_TIEN"))
    ngay = datetime.strptime(args.ngay, "%d/%m/%Y").date() if args.ngay else None
    gio = datetime.strptime(args.gio, "%H:%M").time() if args.gio else None
    print("Đang chuẩn bị dữ liệu giả lập và mô hình…", flush=True)
    khoa_lk = doc_bi_mat("MA_LIEN_KET_BI_MAT")
    kenh = KenhZalo(api, ai=ai, dung_ai=not args.du_phong, ngay_co_dinh=ngay, gio_co_dinh=gio,
                    khoa_lien_ket=khoa_lk, cho_phep_ma_phieu=not args.khong_ma_phieu, tk_that=doc_bi_mat("XI_MI_TK_THAT") or "")
    if kenh.tk_that:
        print(f"Mã QR đòi nợ dùng TÀI KHOẢN THẬT {kenh.tk_that['ten_nh']} •••{kenh.tk_that['stk'][-4:]} (XI_MI_TK_THAT) – chỉ để tự "
              "thử, đừng bật khi trình chiếu cho giám khảo.", flush=True)
    elif doc_bi_mat("XI_MI_TK_THAT"):
        print("[CẢNH BÁO] XI_MI_TK_THAT viết chưa đúng (ví dụ: \"ACB 123456789 NGUYEN VAN A\") → mã QR đòi nợ dùng tài khoản giả lập.",
              flush=True)
    kenh.tro_ly(kenh.gio())  # sinh dữ liệu, huấn luyện K-means trước khi khách nhắn
    ten_ai = f"{ai.ten} ({getattr(ai, 'model', None) or 'Flash'})" if kenh.dung_ai else "bộ dự phòng (quy tắc)"
    if kenh.dung_ai and hasattr(ai, "tom_tat_chi_phi"):
        ten_ai += f" – chi phí {ai.tom_tat_chi_phi()}"
    print(f"Bot Zalo: {(toi or {}).get('account_name', '?')} | AI: {ten_ai} | "
          f"giờ bot: {kenh.gio():%d/%m/%Y %H:%M} | mốc demo chị Lan: {kenh.moc:%H:%M} (nhắn /batdau để đặt lại)", flush=True)
    print(f"Liên kết tài khoản: số điện thoại + mã (chữ + số) | máy chủ giả lập: {kenh.may_chu.duong_dan} | mã theo giờ: khóa "
          + ("riêng (MA_LIEN_KET_BI_MAT)" if khoa_lk else "MẶC ĐỊNH công khai – chỉ hợp cho demo")
          + (" | mã phiếu: TẮT" if args.khong_ma_phieu else " | mã phiếu dự phòng: BẬT"), flush=True)
    if kenh.btb:  # hòm thư nhận mã ủy quyền ngân hàng gửi về (luồng chuyển hướng của Thông tư 64)
        from hom_thu_xi_mi import HomThu
        try:
            HomThu(kenh.may_chu).bat()
            print(f"Hòm thư Xì Mi (ngân hàng chuyển khách về đây): {REDIRECT_URI} | trang ngân hàng: {url_ngan_hang()}", flush=True)
        except OSError as e:
            print(f"[CẢNH BÁO] Không mở được hòm thư cổng {cong_hom_thu()} ({e}). Có chương trình khác đang dùng cổng này? "
                  "Khách bấm Đồng ý ở ngân hàng sẽ không về được Xì Mi.", flush=True)
    if kenh.dung_ai and hasattr(ai, "kiem_tra"):  # gọi thử một câu ngay lúc bật: biết khóa còn dùng được không, và chọn sẵn mô hình trả lời nhanh
        def thu_ai():
            duoc, mo_ta = ai.kiem_tra()
            print(f"AI sẵn sàng: {mo_ta}" if duoc else f"[CẢNH BÁO] AI CHƯA dùng được, bot đang trả lời bằng quy tắc: {mo_ta[:200]}", flush=True)
        threading.Thread(target=thu_ai, daemon=True).start()
    print("Đang chờ tin nhắn… (Ctrl+C để dừng). Nhớ: chỉ chạy MỘT bản bot cho mỗi token.", flush=True)

    def lich_nen():
        lan = 0
        while True:  # lời nhắc quét mỗi QUET_NHAC_GIAY giây (lệch tối đa chừng đó); tin chủ động khác vẫn mỗi phút
            time.sleep(QUET_NHAC_GIAY)
            lan += 1
            kenh.chay_lich(chi_loi_nhac=lan % (60 // QUET_NHAC_GIAY) != 0)
    threading.Thread(target=lich_nen, daemon=True).start()

    def ket_noi_nhanh():  # khách vừa duyệt trong app / bấm Đồng ý: báo trong vài giây, không đợi lượt quét lời nhắc
        while kenh.btb:
            time.sleep(QUET_KET_NOI_GIAY)
            try:
                kenh.bao_ket_noi(chi_cho=True)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
    threading.Thread(target=ket_noi_nhanh, daemon=True).start()

    tho = ThreadPoolExecutor(max_workers=4)
    cho_loi = 2
    while True:
        try:
            for su_kien in api.lay_tin_moi(30):
                tho.submit(kenh.xu_ly_su_kien, su_kien)
            cho_loi = 2
        except KeyboardInterrupt:
            print("Đã dừng bot.")
            return 0
        except LoiZalo as e:
            if e.ma == 401:
                print("Token hết hiệu lực hoặc sai (401). Dừng bot.")
                return 2
            print(f"Zalo báo lỗi {e} → thử lại sau {cho_loi} giây", flush=True)
            time.sleep(cho_loi)
            cho_loi = min(cho_loi * 2, 30)
        except OSError as e:
            print(f"Mất kết nối ({type(e).__name__}) → thử lại sau {cho_loi} giây", flush=True)
            time.sleep(cho_loi)
            cho_loi = min(cho_loi * 2, 30)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Chạy trợ lý trên Zalo Bot Platform (bản mẫu dự thi).")
    ap.add_argument("--du-phong", action="store_true", help="không gọi Gemini: hiểu ý định bằng quy tắc")
    ap.add_argument("--ngay", help="ngày giả định dd/mm/yyyy để tập dượt (giờ vẫn là giờ thật)")
    ap.add_argument("--gio", help="giờ cố định HH:MM (mặc định: giờ thật, sớm nhất 07:00)")
    ap.add_argument("--khong-ma-phieu", action="store_true",
                    help="chỉ nhận mã theo giờ trên web (tắt mã phiếu cố định in sẵn cho giám khảo)")
    try:
        sys.exit(chay(ap.parse_args()))
    except KeyboardInterrupt:
        print("Đã dừng bot.")
