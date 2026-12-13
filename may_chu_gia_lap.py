"""MÁY CHỦ NGÂN HÀNG GIẢ LẬP – một tệp JSON dùng chung giữa App Ngân hàng Demo và bot Zalo chạy trên CÙNG laptop.

Ngoài đời, app ngân hàng và kênh Zalo đều nói chuyện với máy chủ của ngân hàng. Bản demo thay máy chủ bằng tệp
du_lieu_zalo/may_chu_ngan_hang.json (nằm trong .gitignore, không lên GitHub). Tệp giữ:
- ma_lien_ket: mã liên kết app cấp – mỗi lần bấm một mã riêng, dùng được 5 phút TÍNH TỪ LÚC CẤP, chỉ một lần;
- lien_ket: máy Zalo nào đang liên kết với hộ nào (bot ghi khi liên kết; app xóa khi khách bấm "hủy liên kết");
- dang_nhap_sai: đếm sai mật khẩu đăng nhập app theo số điện thoại (sai 5 lần khóa 10 phút);
- demo: mốc dàn dựng kịch bản của bot (để app hiện ĐÚNG giao dịch mà bot đang trả lời).

Hai tiến trình (bot, app) cùng ghi nên mỗi lần đọc–sửa–ghi đều giữ khóa tệp (.lock, tạo độc quyền) và ghi nguyên tử
(ghi tệp tạm rồi thay thế). Không truyền thu_muc → giữ trong bộ nhớ (dùng cho kiểm thử).
"""
import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager

from lien_ket import CHU_KY_GIAY, SO_LAN_SAI_TOI_DA, THOI_GIAN_KHOA, ma_ngau_nhien

TEN_TEP = "may_chu_ngan_hang.json"
HAN_MA_GIAY = CHU_KY_GIAY  # mã app cấp dùng được 5 phút tính từ lúc cấp
GIU_MA_HET_HAN_GIAY = 3600  # giữ mã hết hạn thêm 1 giờ để báo "hết hạn" thay vì "sai", rồi xóa


def ma_may(chat_id):
    """Nhãn ngắn của một máy Zalo (không lưu tên, không lộ mã người dùng Zalo)."""
    return hashlib.sha1(str(chat_id).encode()).hexdigest()[:6]


class MayChu:
    def __init__(self, thu_muc=None):
        self.duong_dan = os.path.join(thu_muc, TEN_TEP) if thu_muc else None
        self._bo_nho = {}
        self._khoa_luong = threading.Lock()
        if thu_muc:
            os.makedirs(thu_muc, exist_ok=True)

    # ---------- đọc / ghi an toàn giữa hai tiến trình
    @contextmanager
    def _giu_khoa(self):
        with self._khoa_luong:
            if not self.duong_dan:
                yield
                return
            tep_khoa = self.duong_dan + ".lock"
            bat_dau = time.time()
            while True:
                try:
                    os.makedirs(os.path.dirname(self.duong_dan), exist_ok=True)  # thư mục bị xóa lúc đang chạy
                    fd = os.open(tep_khoa, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.close(fd)
                    break
                except FileExistsError:
                    try:  # khóa kẹt (tiến trình chết giữa chừng) quá 5 giây thì gỡ
                        if time.time() - os.path.getmtime(tep_khoa) > 5:
                            os.remove(tep_khoa)
                            continue
                    except OSError:
                        pass
                    if time.time() - bat_dau > 5:
                        raise TimeoutError("Máy chủ giả lập đang bận (không lấy được khóa tệp)")
                    time.sleep(0.02)
            try:
                yield
            finally:
                try:
                    os.remove(tep_khoa)
                except OSError:
                    pass

    def _doc(self):
        if not self.duong_dan:
            return json.loads(json.dumps(self._bo_nho))
        try:
            with open(self.duong_dan, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _ghi(self, du_lieu):
        if not self.duong_dan:
            self._bo_nho = json.loads(json.dumps(du_lieu))
            return
        tam = self.duong_dan + ".tmp"
        with open(tam, "w", encoding="utf-8") as f:
            json.dump(du_lieu, f, ensure_ascii=False, indent=1)
        os.replace(tam, self.duong_dan)

    @contextmanager
    def _sua(self):
        with self._giu_khoa():
            d = self._doc()
            yield d
            self._ghi(d)

    def doc(self):
        with self._giu_khoa():
            return self._doc()

    # ---------- mã liên kết do app cấp
    def cap_ma(self, ma_ho, bay_gio=None):
        """Cấp một mã mới cho hộ ma_ho. Trả (mã, hết_hạn_epoch)."""
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            ds = d.setdefault("ma_lien_ket", {})
            for m in [m for m, v in ds.items() if v["het_han"] + GIU_MA_HET_HAN_GIAY < e]:
                del ds[m]
            ma = ma_ngau_nhien()
            while ma in ds:
                ma = ma_ngau_nhien()
            ds[ma] = dict(ho=ma_ho, cap_luc=e, het_han=e + HAN_MA_GIAY, dung_luc=None, may=None)
        return ma, e + HAN_MA_GIAY

    def dung_ma(self, ma, ma_ho, bay_gio=None, chat_id=None):
        """Bot kiểm mã khách nhắn. Đúng hộ, còn hạn, chưa dùng → đánh dấu đã dùng, trả "dung".
        Mã của hộ khác hoặc không có → None (để bot thử các loại mã khác rồi báo "sai")."""
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            v = d.get("ma_lien_ket", {}).get(ma)
            if not v or v["ho"] != ma_ho:
                return None
            if v.get("dung_luc"):
                return "da_dung"
            if e > v["het_han"]:
                return "het_han"
            v["dung_luc"], v["may"] = e, ma_may(chat_id) if chat_id else None
            return "dung"

    def trang_thai_ma(self, ma):
        return self.doc().get("ma_lien_ket", {}).get(ma)

    # ---------- liên kết máy Zalo ↔ hộ
    def lien_ket(self, chat_id, ma_ho, cach="", bay_gio=None):
        with self._sua() as d:
            d.setdefault("lien_ket", {})[str(chat_id)] = dict(ho=ma_ho, luc=time.time() if bay_gio is None else bay_gio,
                                                             cach=cach, may=ma_may(chat_id))

    def huy(self, chat_id):
        with self._sua() as d:
            d.setdefault("lien_ket", {}).pop(str(chat_id), None)

    def huy_theo_may(self, ma_ho, nhan_may):
        """App hủy một thiết bị (theo nhãn ngắn) hoặc tất cả (nhan_may=None) của hộ ma_ho. Trả số thiết bị đã hủy."""
        with self._sua() as d:
            lk = d.setdefault("lien_ket", {})
            bo = [c for c, v in lk.items() if v["ho"] == ma_ho and (nhan_may is None or v.get("may") == nhan_may)]
            for c in bo:
                del lk[c]
            return len(bo)

    def ho_cua(self, chat_id):
        v = self.doc().get("lien_ket", {}).get(str(chat_id))
        return v["ho"] if v else None

    def tat_ca_lien_ket(self):
        return {c: v["ho"] for c, v in self.doc().get("lien_ket", {}).items()}

    def thiet_bi(self, ma_ho):
        """Danh sách máy Zalo đang liên kết với hộ (mới nhất trước) – để app hiện và cho hủy."""
        ds = [v for v in self.doc().get("lien_ket", {}).values() if v["ho"] == ma_ho]
        return sorted(ds, key=lambda v: -v.get("luc", 0))

    # ---------- đăng nhập app: đếm sai theo số điện thoại
    def dang_khoa_dang_nhap(self, sdt, bay_gio=None):
        """Còn bị khóa thì trả số giây còn lại, không thì 0."""
        e = time.time() if bay_gio is None else bay_gio
        v = self.doc().get("dang_nhap_sai", {}).get(sdt) or {}
        return max(0, int((v.get("khoa_den") or 0) - e))

    def ghi_dang_nhap(self, sdt, dung, bay_gio=None):
        """Ghi kết quả đăng nhập. Trả số lần thử còn lại (0 = vừa bị khóa)."""
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            ds = d.setdefault("dang_nhap_sai", {})
            if dung:
                ds.pop(sdt, None)
                return SO_LAN_SAI_TOI_DA
            v = ds.setdefault(sdt, dict(so_lan=0, khoa_den=None))
            v["so_lan"] += 1
            con = SO_LAN_SAI_TOI_DA - v["so_lan"]
            if con <= 0:
                v.update(so_lan=0, khoa_den=e + THOI_GIAN_KHOA.total_seconds())
            return max(con, 0)

    # ---------- mốc dàn dựng kịch bản demo của bot
    def ghi_moc(self, moc, ngay_co_dinh=None, gio_co_dinh=None):
        with self._sua() as d:
            d["demo"] = dict(moc=moc.isoformat() if moc else None,
                             ngay_co_dinh=ngay_co_dinh.isoformat() if ngay_co_dinh else None,
                             gio_co_dinh=gio_co_dinh.strftime("%H:%M") if gio_co_dinh else None,
                             cap_nhat=time.time())

    def doc_moc(self):
        return self.doc().get("demo") or {}

    # ---------- sổ nợ khách của từng hộ (chủ hộ ghi/gạch qua Trợ lý Zalo; app chỉ xem)
    def doc_so_no(self, ma_ho):
        """None = hộ chưa từng có sổ (để nạp sổ mẫu một lần); [] = sổ trống."""
        return (self.doc().get("so_no") or {}).get(ma_ho)

    def luu_so_no(self, ma_ho, ds):
        with self._sua() as d:
            d.setdefault("so_no", {})[ma_ho] = ds
