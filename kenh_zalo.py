"""KÊNH ZALO BOT PLATFORM – chạy trợ lý thật trong Zalo cho buổi demo (AIC 2026, đội Xì Mi).

Bot hỏi tin mới bằng getUpdates (không cần máy chủ công khai, chạy thẳng trên laptop), đưa từng tin qua ĐÚNG lõi trợ lý
mà giao diện Streamlit dùng (tro_ly.py: bộ lọc → che định danh → hiểu ý định → hàm chỉ đọc → kiểm tra số liệu),
rồi trả lời bằng sendMessage. Tài liệu API: https://bot.zaloplatforms.com/docs/

- Mỗi tài khoản Zalo (mỗi điện thoại) là một cuộc trò chuyện riêng, tự chọn hộ mẫu: chị Lan / anh Tâm / cô Hoa.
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
from an_toan import BoLocDauVao  # noqa: E402
from du_lieu import HO_MAU, TZ, CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop  # noqa: E402
from phan_cum import MoHinhCum  # noqa: E402
from tri_thuc import KhoDieuKhoan, bo_dau  # noqa: E402
from tro_ly import CAU_GOI_Y, TroLy, trang_thai_moi, viet_hoa  # noqa: E402

API_GOC = "https://bot-api.zaloplatforms.com/bot{token}/{ham}"
THU_MUC_DL = os.path.join(THU_MUC, "du_lieu_zalo")  # bản đồ máy → hộ mẫu, nhật ký (đã có trong .gitignore)
GIO_SOM_NHAT = dtime(7, 0)  # trước 7 giờ sáng: coi như 7 giờ (giờ thi chắc chắn sau 7 giờ)
GIO_GUI_CHU_DONG = (7, 21)  # tin chủ động chỉ gửi trong khung giờ này, không làm phiền ban đêm
TOI_DA_KY_TU = 2000  # giới hạn của sendMessage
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
}
LENH_GACH = {"batdau": "bat_dau", "start": "bat_dau", "ho": "doi_ho", "goiy": "goi_y", "trogiup": "goi_y",
             "help": "goi_y", "lich": "chay_lich", "menu": "menu", "khoanla": "khoan_la", "moi": "nguoi_moi"}  # lệnh có dấu "/" ở đầu
LENH_CHU = {"bat dau": "bat_dau", "bat dau lai": "bat_dau", "bat dau demo": "bat_dau", "lam lai tu dau": "bat_dau",
            "doi ho": "doi_ho", "chon ho": "doi_ho", "doi ho mau": "doi_ho",
            "goi y": "goi_y", "cau hoi mau": "goi_y", "goi y cau hoi": "goi_y", "huong dan": "goi_y", "tro giup": "goi_y",
            "menu": "menu", "chuc nang": "menu",
            "chay lich": "chay_lich", "bat tong ket cuoi ngay": "bat_tk", "tat tong ket cuoi ngay": "tat_tk"}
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
_RE_DAM = re.compile(r"(?<![\w*])\*\*(?=[^\s*])([^*\n]+?)(?<=[^\s*])\*\*(?![\w*])")


def dinh_dang_zalo(txt):
    """Markdown của trợ lý (**đậm**, _nghiêng_, gạch đầu dòng) Zalo hiểu được. Riêng dấu * dùng để che tên, số hợp đồng
    (NGUYEN T*** H***, HDV-2026-0315-***) đổi thành • để Zalo không hiểu nhầm là in đậm/nghiêng."""
    giu = []

    def _giu(m):
        giu.append(m.group(1))
        return f"\x00{len(giu) - 1}\x00"
    txt = txt.replace("\\*", "•")  # mô hình có thể viết tên che dạng T\*\*\* (thoát markdown)
    t = _RE_DAM.sub(_giu, txt).replace("*", "•")
    return re.sub(r"\x00(\d+)\x00", lambda m: "**" + giu[int(m.group(1))] + "**", t)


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


def menu_chon_ho():
    dong = "\n".join(f"{i} – {h['ten']}, {h['nghe'].lower()} ({h['mo_ta'].lower()})" for i, h in enumerate(HO_MAU.values(), 1))
    return f"Chọn một hộ mẫu để trò chuyện (nhắn số):\n{dong}"


CHAO_DEMO = ("Chào bạn! Đây là **bản mẫu dự thi AIC 2026** của đội Xì Mi: trợ lý AI của “Ngân hàng Demo” "
             "(ngân hàng giả định, **dữ liệu 100% giả lập**, không phải ngân hàng thật).\n\n"
             "Ngoài đời, chủ hộ bật trợ lý trong app ngân hàng (đồng ý, xác thực vân tay) rồi gửi mã liên kết vào đây. "
             "Ở bản demo, bạn nhận vai một chủ hộ đã bật sẵn.")
CACH_DUNG = "_Nhắn **menu** để xem việc em làm được, /ho để đổi hộ, /batdau để làm lại từ đầu._"
TU_DUNG_LA_TOI = {"1", "dung", "dung la toi", "dung roi", "la toi", "phai", "dung vay", "co", "ok", "oke", "xac nhan"}
TU_KHONG_PHAI = {"2", "khong", "khong phai", "khong phai toi", "ko", "khong phai minh"}


def man_hinh_lien_ket(ten_zalo):
    ten = f"“{ten_zalo}”" if ten_zalo else "này"
    return ("📱 _[Mô phỏng màn hình app Ngân hàng Demo]_\n"
            f"Liên kết **Trợ lý trên Zalo** với tài khoản Zalo {ten}?\n"
            "1 – Đúng là tôi\n2 – Không phải tôi\n\n"
            "_Ngoài đời bước này bấm trong app, để kẻ gian không thể dụ chủ hộ đọc mã liên kết rồi nối Zalo của chúng vào tài khoản._")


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
                 thu_muc=THU_MUC_DL, ghi_tep=True):
        self.api = api
        self.ai = ai
        self.dung_ai = bool(ai) and dung_ai
        self.dong_ho = dong_ho or (lambda: datetime.now(TZ).replace(tzinfo=None))
        self.ngay_co_dinh, self.gio_co_dinh = ngay_co_dinh, gio_co_dinh
        self.thu_muc, self.ghi_tep = thu_muc, ghi_tep
        self.bo_loc, self.kho = BoLocDauVao(), KhoDieuKhoan()
        self._cum, self._khoa_cum = {}, threading.Lock()
        self.phien = {}  # chat_id -> dict(ho, tt, nut_cho, cho_chon_ho, lan_cuoi)
        self._khoa, self._khoa_chung = {}, threading.Lock()
        self.da_nhan = []  # message_id đã xử lý (chống xử lý trùng)
        self.moc = self.gio()  # mốc dàn dựng kịch bản chị Lan
        if ghi_tep:
            os.makedirs(thu_muc, exist_ok=True)
        for chat_id, ma in self._doc_ban_do().items():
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

    def mo_hinh_cum(self, d: date):
        with self._khoa_cum:
            if d not in self._cum:
                ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(d), d)
                self._cum = {d: MoHinhCum(ft, nh)}
            return self._cum[d]

    def tro_ly(self, now):
        gd = sinh_giao_dich(CauHinhDemo(now.date(), now.time(), moc_dan_dung=self.moc))
        return TroLy(gd, self.mo_hinh_cum(now.date()), self.bo_loc, self.kho, ai=self.ai if self.dung_ai else None)

    # ---------- phiên trò chuyện
    def _phien_moi(self, ma=None):
        return dict(ho=ma, tt=trang_thai_moi(), nut_cho=[], cho_chon_ho=ma is None, lan_cuoi=None, cho_lien_ket=None, da_moi_tk=False)

    def _duong_dan(self, ten):
        return os.path.join(self.thu_muc, ten)

    def _doc_ban_do(self):
        if not self.ghi_tep or not os.path.exists(self._duong_dan("ban_do_ho.json")):
            return {}
        try:
            with open(self._duong_dan("ban_do_ho.json"), encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return {}

    def _luu_ban_do(self):
        if not self.ghi_tep:
            return
        with self._khoa_chung:
            ban_do = {k: p["ho"] for k, p in self.phien.items() if p["ho"]}
            with open(self._duong_dan("ban_do_ho.json"), "w", encoding="utf-8") as f:
                json.dump(ban_do, f, ensure_ascii=False, indent=1)

    def _ghi_nhat_ky(self, chat_id, ho, vao, r, ms):
        if not self.ghi_tep:
            return
        dong = dict(luc=self.dong_ho().strftime("%d/%m/%Y %H:%M:%S"), may=hashlib.sha1(chat_id.encode()).hexdigest()[:6],
                    ho=ho, vao=vao, ra=r.get("tra_loi", ""), nguon_y_dinh=r.get("nguon_y_dinh", ""),
                    kiem_tra=r.get("kiem_tra"), ms=ms, vet=r.get("vet", []))
        with self._khoa_chung:
            with open(self._duong_dan("nhat_ky.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(dong, ensure_ascii=False, default=str) + "\n")

    def _khoa_may(self, chat_id):
        with self._khoa_chung:
            return self._khoa.setdefault(chat_id, threading.Lock())

    # ---------- gửi tin
    def gui(self, chat_id, txt):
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
            try:
                self.api.dang_soan(chat_id)
            except Exception:  # noqa: BLE001
                pass
            now = self.gio()
            p = self.phien.setdefault(chat_id, self._phien_moi())
            p["ten_zalo"] = nguoi.get("display_name") or nguoi.get("name")  # chỉ để hiện trên màn hình liên kết mô phỏng, không ghi tệp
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

    def _xu_ly_chu(self, chat_id, p, cau, now, vet_truoc=None, ms_truoc=0, mo_dau=""):
        t, l = chuan_lenh(cau), lenh(cau)
        # lệnh điều khiển demo
        if l == "bat_dau":
            self.bat_dau_lai_demo()
            now = self.gio()
            ma = p["ho"]
            p.update(self._phien_moi(ma))
            if ma:
                self.chao_ho(chat_id, p, now)
            else:
                self.gui(chat_id, f"{CHAO_DEMO}\n\n{menu_chon_ho()}")
            return
        if l == "nguoi_moi":  # tập dượt: đưa máy này về như lần đầu quét QR (chưa nhận vai, chưa liên kết)
            p.update(self._phien_moi(None))
            self._luu_ban_do()
            self.gui(chat_id, f"{CHAO_DEMO}\n\n{menu_chon_ho()}")
            return
        if p.get("cho_lien_ket") and l is None:  # màn hình liên kết mô phỏng: chờ "Đúng là tôi" / "Không phải tôi"
            if t in TU_DUNG_LA_TOI:
                p.update(self._phien_moi(p["cho_lien_ket"]))
                self._luu_ban_do()
                self.chao_ho(chat_id, p, now)
            elif t in TU_KHONG_PHAI:
                p.update(self._phien_moi(None))
                self.gui(chat_id, "Dạ em đã hủy liên kết (mô phỏng). _Ngoài đời, nếu mình không yêu cầu liên kết mà thấy màn hình này "
                                  f"thì bấm “Không phải tôi” và gọi tổng đài {dv.TONG_DAI}._\n\n" + menu_chon_ho())
            else:
                self.gui(chat_id, "Bạn nhắn **1** (Đúng là tôi) để hoàn tất liên kết mô phỏng, hoặc **2** để hủy nha.")
            return
        if l == "doi_ho" or p["cho_chon_ho"]:
            truc_tiep = l == "doi_ho" and t.startswith("ho ")  # “/ho hoa”: chọn luôn (lệnh của người trình diễn)
            ma = chon_ho(t[3:] if truc_tiep else cau)
            if ma and (truc_tiep or p["ho"] is not None):  # đổi vai giữa chừng: không cần liên kết lại
                p.update(self._phien_moi(ma))
                self._luu_ban_do()
                self.chao_ho(chat_id, p, now)
                return
            if ma:  # lần đầu nhận vai → mô phỏng bước liên kết trong app (“Đúng là tôi”)
                p.update(self._phien_moi(None), cho_lien_ket=ma, cho_chon_ho=False)
                self.gui(chat_id, man_hinh_lien_ket(p.get("ten_zalo")))
                return
            if l == "doi_ho" or p["ho"] is None:
                p["cho_chon_ho"] = True
                self.gui(chat_id, ("" if p["ho"] else CHAO_DEMO + "\n\n") + menu_chon_ho())
                return
            p["cho_chon_ho"] = False  # đang có hộ mà nhắn câu hỏi thay vì chọn → bỏ menu, trả lời câu hỏi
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
        if p["ho"] is None or p["cho_chon_ho"] or p.get("cho_lien_ket"):
            self.gui(chat_id, man_hinh_lien_ket(p.get("ten_zalo")) if p.get("cho_lien_ket") else CHAO_DEMO + "\n\n" + menu_chon_ho())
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
        if p.get("cho_lien_ket"):
            self.gui(chat_id, man_hinh_lien_ket(p.get("ten_zalo")))
            return
        if p["ho"] is None or p["cho_chon_ho"]:
            p["cho_chon_ho"] = True
            self.gui(chat_id, (CHAO_DEMO + "\n\n" if p["ho"] is None else "") + menu_chon_ho())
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
    def chay_lich_mot_may(self, chat_id, p, now, bat_ke_gio=False):
        if not p.get("ho"):
            return 0
        if not bat_ke_gio and not (GIO_GUI_CHU_DONG[0] <= self.dong_ho().hour < GIO_GUI_CHU_DONG[1]):
            return 0
        so = 0
        for r in self.tro_ly(now).tin_chu_dong(p["ho"], now, p["tt"]):
            self.gui_ket_qua(chat_id, p, r, "(lịch nền: tin chủ động)", chu_dong=True)
            so += 1
        return so

    def chay_lich(self):
        now = self.gio()
        for chat_id, p in list(self.phien.items()):
            with self._khoa_may(chat_id):
                try:
                    self.chay_lich_mot_may(chat_id, p, now)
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
    kenh = KenhZalo(api, ai=ai, dung_ai=not args.du_phong, ngay_co_dinh=ngay, gio_co_dinh=gio)
    kenh.tro_ly(kenh.gio())  # sinh dữ liệu, huấn luyện K-means trước khi khách nhắn
    ten_ai = f"{ai.ten} ({getattr(ai, 'model', None) or 'Flash'})" if kenh.dung_ai else "bộ dự phòng (quy tắc)"
    if kenh.dung_ai and hasattr(ai, "tom_tat_chi_phi"):
        ten_ai += f" – chi phí {ai.tom_tat_chi_phi()}"
    print(f"Bot Zalo: {(toi or {}).get('account_name', '?')} | AI: {ten_ai} | "
          f"giờ bot: {kenh.gio():%d/%m/%Y %H:%M} | mốc demo chị Lan: {kenh.moc:%H:%M} (nhắn /batdau để đặt lại)", flush=True)
    print("Đang chờ tin nhắn… (Ctrl+C để dừng). Nhớ: chỉ chạy MỘT bản bot cho mỗi token.", flush=True)

    def lich_nen():
        while True:
            time.sleep(60)
            kenh.chay_lich()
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
    try:
        sys.exit(chay(ap.parse_args()))
    except KeyboardInterrupt:
        print("Đã dừng bot.")
