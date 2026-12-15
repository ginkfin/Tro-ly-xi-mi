"""KÊNH ZALO BOT PLATFORM – chạy trợ lý thật trong Zalo cho buổi demo (AIC 2026, đội Xì Mi).

Bot hỏi tin mới bằng getUpdates (không cần máy chủ công khai, chạy thẳng trên laptop), đưa từng tin qua ĐÚNG lõi trợ lý
mà giao diện Streamlit dùng (tro_ly.py: bộ lọc → che định danh → hiểu ý định → hàm chỉ đọc → kiểm tra số liệu),
rồi trả lời bằng sendMessage. Tài liệu API: https://bot.zaloplatforms.com/docs/

- Mỗi tài khoản Zalo (mỗi điện thoại) là một cuộc trò chuyện riêng. Lần đầu khách LIÊN KẾT bằng số điện thoại + mã liên kết
  (6 ký tự chữ + số, lien_ket.py: mã App Ngân hàng Demo cấp qua máy chủ giả lập, mã theo giờ, hoặc mã phiếu in sẵn) → bot biết là hộ chị Lan / anh Tâm /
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
import sys
import threading
import time
import tomllib
import traceback
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time as dtime, timedelta

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)

import dich_vu as dv  # noqa: E402
from ai_claude import tao_ai  # noqa: E402
from an_toan import BoLocDauVao, che_cho_nhat_ky, doi_dau_che  # noqa: E402
from du_lieu import HO_MAU, TZ, CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop  # noqa: E402
from phan_cum import MoHinhCum  # noqa: E402
from tri_thuc import KhoDieuKhoan, bo_dau  # noqa: E402
from tro_ly import CAU_GOI_Y, TroLy, trang_thai_moi, viet_hoa  # noqa: E402
import lien_ket as lk  # noqa: E402
from may_chu_gia_lap import MayChu, ma_may  # noqa: E402

API_GOC = "https://bot-api.zaloplatforms.com/bot{token}/{ham}"
THU_MUC_DL = os.path.join(THU_MUC, "du_lieu_zalo")  # bản đồ máy → hộ mẫu, nhật ký (đã có trong .gitignore)
# Máy Zalo → hộ đã liên kết nằm trong máy chủ ngân hàng giả lập (du_lieu_zalo/may_chu_ngan_hang.json, dùng chung với
# App Ngân hàng Demo). Liên kết tạo bằng luồng cũ (ban_do_ho.json, lien_ket_zalo.json – chưa qua mã) không còn được tin.
GIO_SOM_NHAT = dtime(7, 0)  # trước 7 giờ sáng: coi như 7 giờ (giờ thi chắc chắn sau 7 giờ)
QUET_NHAC_GIAY = 10  # chu kỳ quét lời nhắc: "5 phút nữa" tới sau 5 phút đến 5 phút 10 giây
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
}
LENH_GACH = {"batdau": "bat_dau", "start": "bat_dau", "ho": "doi_ho", "goiy": "goi_y", "trogiup": "goi_y",
             "help": "goi_y", "lich": "chay_lich", "menu": "menu", "khoanla": "khoan_la", "trano": "tra_no", "moi": "nguoi_moi",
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


class LoiZalo(Exception):
    def __init__(self, ma, mo_ta=""):
        super().__init__(f"Zalo {ma}: {mo_ta}")
        self.ma, self.mo_ta = ma, mo_ta


# ------------------------------------------------------------------ gọi API Zalo Bot
class ApiZalo:
    def __init__(self, token):
        self.token = token

    def goi(self, ham, cho=30, **tham_so):
        req = urllib.request.Request(API_GOC.format(token=self.token, ham=ham),
                                     data=json.dumps(tham_so, ensure_ascii=False).encode("utf-8"),
                                     headers={"Content-Type": "application/json"}, method="POST")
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
                 ("mật khẩu", "thông tin đăng nhập")):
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
            ra.append(doan[:toi_da])
            doan = doan[toi_da:]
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
    for ma, h in HO_MAU.items():
        if t in (ma, bo_dau(h["ten"]), bo_dau(h["ten"].split()[-1]), bo_dau(h["nghe"])):
            return ma
    return None


def danh_sach_ho_trinh_dien():
    """Chỉ cho người trình diễn (lệnh /ho): đổi nhanh hộ mẫu không cần nhập mã."""
    dong = "\n".join(f"/ho {ma} – {h['ten']}, {h['nghe'].lower()}" for ma, h in HO_MAU.items())
    return f"Lệnh người trình diễn – đổi nhanh hộ mẫu:\n{dong}"


CHAO_DEMO = ("Chào bạn! Đây là **bản mẫu dự thi AIC 2026** của đội Xì Mi: trợ lý AI của “Ngân hàng Demo” "
             "(ngân hàng giả định, **dữ liệu 100% giả lập**, không phải ngân hàng thật).\n\n"
             "Để em biết đúng tài khoản của bạn, mình **liên kết Zalo này với tài khoản ngân hàng** trước nha. "
             "Chỉ làm **một lần**, lần sau nhắn là em nhận ra ngay.")
HOI_SDT = ("👉 **Bước 1/2:** nhắn **số điện thoại** bạn đã đăng ký với Ngân hàng Demo.\n\n"
           "_Bản demo: dùng số điện thoại trên phiếu đội Xì Mi phát, hoặc trong tab “App Ngân hàng Demo” trên web._")
CACH_DUNG = "_Nhắn **menu** để xem việc em làm được, nhắn **hủy liên kết** để gỡ Zalo này khỏi tài khoản._"
TU_DONG_Y_HUY = {"1", "huy", "huy di", "dong y", "co", "ok", "oke", "xac nhan", "huy lien ket"}
TU_GIU_LIEN_KET = {"2", "khong", "ko", "giu", "giu lai", "thoi", "khong huy"}


def hoi_ma(sdt):
    return (f"👉 **Bước 2/2:** nhắn **mã liên kết trợ lý** (6 ký tự gồm chữ và số, vd K7M-4QP) ngân hàng cấp cho số {lk.che_sdt(sdt)}.\n"
            "Mã này xem trong app Ngân hàng Demo, mục **Trợ lý trên Zalo**. Lỡ nhập sai số thì nhắn lại số điện thoại.\n\n"
            "🔒 Em chỉ hỏi mã liên kết này **một lần** lúc liên kết. Em không bao giờ hỏi mật khẩu "
            "hay mã giao dịch chuyển tiền, ai hỏi những thứ đó là lừa đảo.")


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
class KenhZalo:
    def __init__(self, api, ai=None, dung_ai=True, dong_ho=None, ngay_co_dinh=None, gio_co_dinh=None,
                 thu_muc=THU_MUC_DL, ghi_tep=True, khoa_lien_ket=None, dong_ho_epoch=None, cho_phep_ma_phieu=True,
                 may_chu=None):
        self.api = api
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
        if ghi_tep:
            os.makedirs(thu_muc, exist_ok=True)
        # máy chủ ngân hàng giả lập: liên kết, mã app cấp, mốc demo (dùng chung với App Ngân hàng Demo)
        self.may_chu = may_chu or MayChu(thu_muc if ghi_tep else None)
        self.bat_dau_lai_demo()  # mốc dàn dựng kịch bản chị Lan (ghi cả vào máy chủ để app hiện đúng giao dịch)
        for chat_id, ma in self.may_chu.tat_ca_lien_ket().items():
            if ma in HO_MAU:
                self.phien[chat_id] = self._phien_moi(ma)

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

    def tro_ly(self, now):
        gd = sinh_giao_dich(CauHinhDemo(now.date(), now.time(), moc_dan_dung=self.moc))
        return TroLy(gd, self.mo_hinh_cum(now.date()), self.bo_loc, self.kho, ai=self.ai if self.dung_ai else None,
                     so_no=self.may_chu)  # sổ nợ khách lưu ở máy chủ giả lập: bật lại bot vẫn còn, app ngân hàng xem được

    # ---------- phiên trò chuyện
    def _phien_moi(self, ma=None):
        # lk: bước liên kết khi chưa có hộ (None = chưa chào; {"buoc": "sdt"} hoặc {"buoc": "ma", "sdt": ...})
        return dict(ho=ma, tt=trang_thai_moi(), nut_cho=[], lan_cuoi=None, da_moi_tk=False, lk=None, cho_huy_lk=False,
                    sai=0, khoa_den=None)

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
                        self.api.gui_chu(chat_id, "⚠️ Ngân hàng Demo không bao giờ hỏi thông tin bảo mật qua Zalo. "
                                                  "Ai hỏi những thông tin đó là lừa đảo, đừng cung cấp nha.")
                elif e.ma in (400, None):  # định dạng không hợp lệ → gửi chữ thường
                    self.api.gui_chu(chat_id, bo_dinh_dang(doan))
                else:
                    raise

    def gui_ket_qua(self, chat_id, p, r, vao, ms_them=0, mo_dau="", chu_dong=False):
        nut = r.get("nut") or []
        if nut or not chu_dong:  # tin chủ động không nút thì không xóa lựa chọn khách đang dở
            p["nut_cho"] = [n["id"] for n in nut]
        self.gui(chat_id, mo_dau + them_lua_chon(r["tra_loi"], nut))
        ms = int(r.get("thoi_gian_ms", 0)) + ms_them
        self._ghi_nhat_ky(chat_id, p["ho"], vao, r, ms)
        yd = ",".join(y.get("loai", "") for y in r.get("y_dinh") or []) or "-"
        kt = r.get("kiem_tra") or {}
        cp = getattr(self.ai, "chi_phi", None) if self.dung_ai else None
        tien = f", Claude hôm nay ~{cp.get('usd_ngay', 0):.4f} USD" if cp else ""
        print(f"[{self.dong_ho():%H:%M:%S}] {hashlib.sha1(chat_id.encode()).hexdigest()[:6]} {p['ho']}: {vao[:50]!r} → {yd} "
              f"({ms} ms, {r.get('nguon_y_dinh', '')[:40]}, số khớp nguồn: {kt.get('so_lieu_khop_nguon', '-')}{tien})", flush=True)

    def chao_ho(self, chat_id, p, now):
        """Làm quen (quy trình đã chốt): chào, báo là AI + "3 không", mời hỏi thử MỘT câu; cài đặt để sau câu trả lời đầu."""
        ma = p["ho"]
        tl = self.tro_ly(now)
        self.gui(chat_id, f"{tl.loi_chao(ma)}\n\n{moi_hoi_thu(ma)}\n\n{CACH_DUNG}")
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
        if self._da_bi_huy_tu_app(chat_id, p):
            return
        try:
            url_anh = tim_url_anh(msg)
            if msg.get("text") and ("text" in ten_sk or not ten_sk):
                self._xu_ly_chu(chat_id, p, str(msg["text"]), now)
            elif msg.get("voice_url"):
                self._xu_ly_thoai(chat_id, p, msg["voice_url"], now)
            elif url_anh or "image" in ten_sk or "photo" in ten_sk:
                self._xu_ly_anh(chat_id, p, url_anh, now, ten_sk, msg)
            elif "unsupported" in ten_sk:
                print(f"[{self.dong_ho():%H:%M:%S}] tin không đọc được (tài khoản thuộc nhóm đặc biệt của Zalo)", flush=True)
            else:
                self.gui(chat_id, "Dạ em đọc được **tin chữ**, **tin thoại** và **ảnh bill**. Nhắn **menu** để xem việc em làm được nha.")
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
        """Khách bấm “hủy liên kết” trong App Ngân hàng Demo (vd mất điện thoại) → máy chủ không còn liên kết này.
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
        p["lk"] = {"buoc": "sdt"}
        self.gui(chat_id, "🔒 Liên kết Zalo này với tài khoản ngân hàng **đã bị hủy từ app Ngân hàng Demo**, nên em không "
                          "trả lời thông tin tài khoản nữa.\n\nNếu chính bạn vừa hủy thì không cần làm gì thêm. Muốn dùng lại thì "
                          "liên kết lại nha.\n\n" + HOI_SDT)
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
        dau = nhac_lai if lkp else CHAO_DEMO + ("\n\n" + nhac_lai if nhac_lai else "")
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

    def _huy_lien_ket(self, chat_id, p):
        G = viet_hoa(HO_MAU[p["ho"]]["goi"])
        p.update(self._phien_moi(None))
        self.may_chu.huy(chat_id)
        p["lk"] = {"buoc": "sdt"}
        self.gui(chat_id, f"Dạ em đã **hủy liên kết** Zalo này. {G} muốn dùng lại thì nhắn số điện thoại rồi mã liên kết mới nha.\n\n"
                          f"_Nếu {G.lower()} không tự hủy mà thấy tin này, gọi ngay tổng đài {dv.TONG_DAI}._")

    def _xu_ly_chu(self, chat_id, p, cau, now, vet_truoc=None, ms_truoc=0, mo_dau=""):
        t, l = chuan_lenh(cau), lenh(cau)
        # lệnh điều khiển demo (người trình diễn)
        if l == "bat_dau":
            self.bat_dau_lai_demo()
            now = self.gio()
            ma = p["ho"]
            p.update(self._phien_moi(ma))
            if ma:
                self.chao_ho(chat_id, p, now)
            else:
                self._moi_lien_ket(chat_id, p)
            return
        if l == "nguoi_moi":  # tập dượt: đưa máy này về như lần đầu quét QR (chưa liên kết)
            p.update(self._phien_moi(None))
            self.may_chu.huy(chat_id, "Lệnh người trình diễn đưa máy về chưa liên kết")
            self._moi_lien_ket(chat_id, p)
            return
        if l == "doi_ho" and (cau or "").strip().startswith("/"):  # “/ho tam”: người trình diễn đổi nhanh, không cần mã
            ma = chon_ho(t[3:]) if t.startswith("ho ") else None
            if ma:
                p.update(self._phien_moi(ma))
                self.may_chu.lien_ket(chat_id, ma, "lệnh người trình diễn")
                self.chao_ho(chat_id, p, now)
            else:
                self.gui(chat_id, danh_sach_ho_trinh_dien())
            return
        # chưa liên kết → mọi tin nhắn đi vào các bước liên kết (trước bộ lọc: mã liên kết không phải câu hỏi)
        if p["ho"] is None:
            self._buoc_lien_ket(chat_id, p, cau, now)
            return
        if l == "huy_lien_ket":
            p["cho_huy_lk"] = True
            G = viet_hoa(HO_MAU[p["ho"]]["goi"])
            self.gui(chat_id, f"{G} muốn **hủy liên kết** Zalo này với tài khoản ngân hàng? Hủy rồi thì muốn dùng lại phải nhập "
                              "lại số điện thoại và mã liên kết mới.\n\n👉 Nhắn số để chọn:\n1 – Hủy liên kết\n2 – Giữ lại")
            return
        if p.get("cho_huy_lk"):
            p["cho_huy_lk"] = False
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
                              "thì nhắn **hủy liên kết**, rồi liên kết lại bằng số điện thoại và mã của tài khoản đó nha.")
            return
        ma = p["ho"]
        g, G = HO_MAU[ma]["goi"], viet_hoa(HO_MAU[ma]["goi"])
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
            self.gui(chat_id, f"{dv.danh_muc(g)}\n\n{CACH_DUNG}")
            return
        if l == "tra_no":  # lệnh của người trình diễn: giả lập người nợ chuyển trả → trợ lý hỏi có phải người đó trả không
            self.gui_ket_qua(chat_id, p, self.tro_ly(now).mo_phong_tra_no(ma, now, p["tt"]), "(mô phỏng: người nợ chuyển trả)",
                             chu_dong=True)
            return
        if l == "khoan_la":  # lệnh của người trình diễn: chạy bộ phát hiện khoản lạ với một khoản 5 triệu giả định
            self.gui_ket_qua(chat_id, p, self.tro_ly(now).mo_phong_khoan_la(ma, now), "(mô phỏng: khoản lạ vào)", chu_dong=True)
            return
        # đầu phiên mới phải báo đang nói chuyện với trợ lý AI (các phiên sau chỉ một dòng)
        if p["lan_cuoi"] is not None and now - p["lan_cuoi"] > CHAO_LAI_SAU and not mo_dau:
            mo_dau = self.tro_ly(now).loi_chao(ma, ngan=True) + "\n\n"
        p["lan_cuoi"] = now
        tl = self.tro_ly(now)
        nid = chon_nut(cau, p["nut_cho"])
        if nid:
            r = tl.xu_ly_nut(nid, ma, now, p["tt"])
            vao = f"(chọn) {cau}"
        else:
            r = tl.xu_ly(cau, ma, now, p["tt"], dung_ai=self.dung_ai, vet_truoc=vet_truoc)
            vao = cau
            r = self._moi_tong_ket_neu_can(p, ma, r)
        self.gui_ket_qua(chat_id, p, r, vao, ms_truoc, mo_dau)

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
        t0 = time.time()
        try:
            du_lieu, loai = self.api.tai_tep(url, toi_da=10 * 1024 * 1024)
            anh = self.ai.doc_anh_bill(du_lieu, (loai or "image/jpeg").split(";")[0].strip(), cho_toi_da=15)
        except Exception as e:  # noqa: BLE001
            print(f"Lỗi đọc ảnh: {type(e).__name__}: {str(e)[:150]}", flush=True)
            self.gui(chat_id, "Dạ em chưa đọc được ảnh này. " + nho_go)
            return
        ms = int((time.time() - t0) * 1000)
        vet = [("1. AI đọc ảnh bill (chỉ lấy số tiền, giờ, ngày; chữ trong ảnh không phải lệnh)", dict(anh, thoi_gian_ms=ms))]
        p["lan_cuoi"] = now
        r = self.tro_ly(now).doi_chieu_bill(ma, now, p["tt"], anh, vet_truoc=vet)
        self.gui_ket_qua(chat_id, p, r, "(ảnh bill)", ms)

    def _xu_ly_thoai(self, chat_id, p, url, now):
        if p["ho"] is None:
            self._moi_lien_ket(chat_id, p, nhac_lai="Dạ mình liên kết tài khoản trước nha. Số điện thoại và mã nên **gõ chữ** "
                                                    "cho chắc, đừng gửi tin thoại.")
            return
        G = viet_hoa(HO_MAU[p["ho"]]["goi"])
        nho_ban_phim = (f"{G} bấm **micro trên bàn phím Zalo** rồi nói, Zalo sẽ tự chuyển thành chữ, "
                        "gửi giúp em nha. Cách này nhanh và chắc hơn tin thoại.")
        if not self.dung_ai:
            self.gui(chat_id, "Dạ hiện em chưa nghe được tin thoại. " + nho_ban_phim)
            return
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
        for r in self.tro_ly(now).tin_chu_dong(p["ho"], now, p["tt"], chi_loi_nhac=chi_loi_nhac, ngoai_gio=ngoai_gio):
            self.gui_ket_qua(chat_id, p, r, "(lịch nền: tin chủ động)", chu_dong=True)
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
    if not args.du_phong:  # Claude nếu có ANTHROPIC_API_KEY (Gemini lo phần tin thoại), không thì Gemini, không thì quy tắc
        ai = tao_ai(doc_bi_mat("ANTHROPIC_API_KEY"), doc_bi_mat("GEMINI_API_KEY"), doc_bi_mat("CLAUDE_MODEL"),
                    doc_bi_mat("GEMINI_MODEL"), doc_bi_mat("CLAUDE_TRAN_USD_NGAY"))
    ngay = datetime.strptime(args.ngay, "%d/%m/%Y").date() if args.ngay else None
    gio = datetime.strptime(args.gio, "%H:%M").time() if args.gio else None
    print("Đang chuẩn bị dữ liệu giả lập và mô hình…", flush=True)
    khoa_lk = doc_bi_mat("MA_LIEN_KET_BI_MAT")
    kenh = KenhZalo(api, ai=ai, dung_ai=not args.du_phong, ngay_co_dinh=ngay, gio_co_dinh=gio,
                    khoa_lien_ket=khoa_lk, cho_phep_ma_phieu=not args.khong_ma_phieu)
    kenh.tro_ly(kenh.gio())  # sinh dữ liệu, huấn luyện K-means trước khi khách nhắn
    ten_ai = f"{ai.ten} ({getattr(ai, 'model', None) or 'Flash'})" if kenh.dung_ai else "bộ dự phòng (quy tắc)"
    if kenh.dung_ai and hasattr(ai, "tom_tat_chi_phi"):
        ten_ai += f" – chi phí {ai.tom_tat_chi_phi()}"
    print(f"Bot Zalo: {(toi or {}).get('account_name', '?')} | AI: {ten_ai} | "
          f"giờ bot: {kenh.gio():%d/%m/%Y %H:%M} | mốc demo chị Lan: {kenh.moc:%H:%M} (nhắn /batdau để đặt lại)", flush=True)
    print(f"Liên kết tài khoản: số điện thoại + mã (chữ + số) | máy chủ giả lập: {kenh.may_chu.duong_dan} | mã theo giờ: khóa "
          + ("riêng (MA_LIEN_KET_BI_MAT)" if khoa_lk else "MẶC ĐỊNH công khai – chỉ hợp cho demo")
          + (" | mã phiếu: TẮT" if args.khong_ma_phieu else " | mã phiếu dự phòng: BẬT"), flush=True)
    print("Đang chờ tin nhắn… (Ctrl+C để dừng). Nhớ: chỉ chạy MỘT bản bot cho mỗi token.", flush=True)

    def lich_nen():
        lan = 0
        while True:  # lời nhắc quét mỗi QUET_NHAC_GIAY giây (lệch tối đa chừng đó); tin chủ động khác vẫn mỗi phút
            time.sleep(QUET_NHAC_GIAY)
            lan += 1
            kenh.chay_lich(chi_loi_nhac=lan % (60 // QUET_NHAC_GIAY) != 0)
    threading.Thread(target=lich_nen, daemon=True).start()

    tho = ThreadPoolExecutor(max_workers=4)
    cho_loi = 2
    while True:
        try:
            for sk in api.lay_tin_moi(30):
                tho.submit(kenh.xu_ly_su_kien, sk)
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
