"""MÁY CHỦ NGÂN HÀNG GIẢ LẬP – một tệp JSON dùng chung giữa App Ngân hàng A và bot Zalo chạy trên CÙNG laptop.

Ngoài đời, app ngân hàng và kênh Zalo đều nói chuyện với máy chủ của ngân hàng. Bản demo thay máy chủ bằng tệp
du_lieu_zalo/may_chu_ngan_hang.json (nằm trong .gitignore, không lên GitHub). Tệp giữ:
- ma_lien_ket: mã liên kết app cấp – mỗi lần bấm một mã riêng, dùng được 5 phút TÍNH TỪ LÚC CẤP, chỉ một lần;
- lien_ket: máy Zalo nào đang liên kết với hộ nào (bot ghi khi liên kết; app xóa khi khách bấm "hủy liên kết");
- dang_nhap_sai: đếm sai mật khẩu đăng nhập app theo số điện thoại (sai 5 lần khóa 10 phút);
- demo: mốc dàn dựng kịch bản của bot (để app hiện ĐÚNG giao dịch mà bot đang trả lời).

- so_no: sổ nợ khách của từng hộ (chủ hộ ghi/gạch qua Zalo, app xem);
- nhat_ky: nhật ký bảo mật của từng hộ (đăng nhập, cấp mã, liên kết, nhập sai mã, hủy) – app hiện ở "Hoạt động gần đây".
- dien_thoai: hộp của điện thoại giả lập theo số điện thoại – SMS (mã OTP ngân hàng gửi), thông báo đẩy của app ngân hàng,
  yêu cầu mở app (đường dẫn của ngân hàng bấm trên laptop → mở app trên điện thoại giả lập), nhịp "đang mở".

An toàn dữ liệu (nâng cấp 14/12):
- Hai tiến trình (bot, app) cùng ghi → mỗi lần đọc–sửa–ghi giữ khóa tệp (.lock, tạo độc quyền), ghi nguyên tử (tệp tạm rồi thay).
  Việc sửa sổ nợ làm TRỌN trong một lần khóa (sua_so_no) → hai máy Zalo cùng hộ ghi nợ cùng lúc không mất khoản nào.
- Mỗi lần ghi xong giữ thêm bản dự phòng (.bak). Tệp chính hỏng (sửa tay, tắt máy ngang) → cất tệp hỏng sang
  may_chu_ngan_hang.hong-<giờ>.json, đọc từ bản dự phòng; KHÔNG BAO GIỜ coi tệp hỏng/đọc lỗi là "rỗng" rồi ghi đè mất dữ liệu.
- Windows: phần mềm diệt virus / đồng bộ đám mây có thể giữ tệp vài chục mili giây → thử lại thay vì báo lỗi.
Không truyền thu_muc → giữ trong bộ nhớ (dùng cho kiểm thử).
"""
import hashlib
import json
import os
import threading
import time
from contextlib import contextmanager
from datetime import datetime

from lien_ket import CHU_KY_GIAY, SO_LAN_SAI_TOI_DA, THOI_GIAN_KHOA, ma_ngau_nhien, tim_ho

TEN_TEP = "may_chu_ngan_hang.json"
HAN_MA_GIAY = CHU_KY_GIAY  # mã app cấp dùng được 5 phút tính từ lúc cấp
GIU_MA_HET_HAN_GIAY = 3600  # giữ mã hết hạn thêm 1 giờ để báo "hết hạn" thay vì "sai", rồi xóa
SO_SU_KIEN_GIU = 60  # nhật ký bảo mật: giữ 60 sự kiện gần nhất mỗi hộ
CHAM_CACH_GIAY = 60  # "hoạt động lần cuối" của máy Zalo: ghi tối đa 1 lần/phút/máy (không ghi tệp mỗi tin nhắn)
CHO_THU_LAI = (0.02, 0.04, 0.06, 0.1, 0.15, 0.2, 0.25, 0.3)  # ≈1,1 giây – luôn ngắn hơn ngưỡng khóa kẹt 5 giây

# ĐỒNG Ý + QUYỀN CỦA TRỢ LÝ (Luật Bảo vệ dữ liệu cá nhân 91/2025: báo trước, xin đồng ý, cho rút lại; dùng tối thiểu dữ liệu).
# Tiền vào/ra là việc chính của trợ lý nên bắt buộc; 3 mục dưới khách tự chọn trong app, đổi lúc nào cũng được.
PHIEN_BAN_DIEU_KHOAN = "v1"
QUYEN_TUY_CHON = {"so_no": "sổ nợ khách", "khoan_vay": "khoản vay", "loi_nhac": "lời nhắc"}
# Điện thoại giả lập: giữ 40 tin / 40 thông báo gần nhất mỗi số; nhịp "đang mở" ghi tối đa 10 giây một lần, quá 25 giây coi như tắt
SO_TIN_DIEN_THOAI = 40
NHIP_GHI_GIAY = 10
NHIP_SONG_GIAY = 25


def _thu_lai(viec):
    """Windows: diệt virus/OneDrive đang mở tệp → PermissionError trong chốc lát. Thử lại rồi mới chịu thua."""
    for cho in CHO_THU_LAI:
        try:
            return viec()
        except PermissionError:
            time.sleep(cho)
    return viec()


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
                except (FileExistsError, PermissionError):  # Windows: tệp khóa cũ đang chờ xóa → coi như đang bận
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

    def _doc_tep(self, duong):
        def doc():
            with open(duong, encoding="utf-8") as f:
                return json.load(f)
        d = _thu_lai(doc)
        if not isinstance(d, dict):
            raise ValueError("nội dung không phải bảng dữ liệu")
        return d

    def _doc(self):
        if not self.duong_dan:
            return json.loads(json.dumps(self._bo_nho))
        try:
            return self._doc_tep(self.duong_dan)
        except FileNotFoundError:  # chưa có (lần đầu) hoặc người dùng cố ý xóa để làm lại từ đầu
            return {}
        except (ValueError, UnicodeDecodeError) as e:  # tệp hỏng → cất đi, lấy bản dự phòng; tuyệt đối không ghi đè
            return self._khoi_phuc(e)
        # PermissionError sau khi đã thử lại → để lỗi nổi lên (bot/app báo bận) chứ không trả rỗng rồi ghi đè mất dữ liệu

    def _khoi_phuc(self, loi):
        cat = self.duong_dan.replace(".json", f".hong-{datetime.now():%Y%m%d-%H%M%S}.json")
        try:
            os.replace(self.duong_dan, cat)
        except OSError:
            cat = None
        try:
            d = self._doc_tep(self.duong_dan + ".bak")
            print(f"[máy chủ giả lập] tệp dữ liệu hỏng ({loi}) → đã khôi phục từ bản dự phòng"
                  + (f"; tệp hỏng cất ở {os.path.basename(cat)}" if cat else ""), flush=True)
            return d
        except (OSError, ValueError, UnicodeDecodeError):
            print(f"[máy chủ giả lập] tệp dữ liệu hỏng ({loi}), không có bản dự phòng dùng được → bắt đầu trống"
                  + (f"; tệp hỏng cất ở {os.path.basename(cat)}" if cat else ""), flush=True)
            return {}

    def _ghi_tep(self, duong, noi_dung):
        tam = f"{duong}.{os.getpid()}.tmp"
        with open(tam, "w", encoding="utf-8") as f:
            f.write(noi_dung)
        try:
            _thu_lai(lambda: os.replace(tam, duong))
        except OSError:
            try:
                os.remove(tam)
            except OSError:
                pass
            raise

    def _ghi(self, du_lieu):
        if not self.duong_dan:
            self._bo_nho = json.loads(json.dumps(du_lieu))
            return
        noi_dung = json.dumps(du_lieu, ensure_ascii=False, indent=1)
        self._ghi_tep(self.duong_dan, noi_dung)
        try:  # bản dự phòng = bản tốt vừa ghi; hỏng bản này không ảnh hưởng tệp chính
            self._ghi_tep(self.duong_dan + ".bak", noi_dung)
        except OSError:
            pass

    @contextmanager
    def _sua(self):
        with self._giu_khoa():
            d = self._doc()
            yield d
            self._ghi(d)

    def doc(self):
        with self._giu_khoa():
            return self._doc()

    # ---------- nhật ký bảo mật (ghi trong CÙNG lần khóa với việc chính → không thêm vòng đọc–ghi)
    @staticmethod
    def _su_kien(d, ma_ho, loai, mo_ta, chat_id=None, bay_gio=None):
        if not ma_ho:
            return
        ds = d.setdefault("nhat_ky", {}).setdefault(ma_ho, [])
        ds.append(dict(luc=time.time() if bay_gio is None else bay_gio, loai=loai, mo_ta=mo_ta,
                       may=ma_may(chat_id) if chat_id else None))
        del ds[:-SO_SU_KIEN_GIU]

    def ghi_su_kien(self, ma_ho, loai, mo_ta, chat_id=None, bay_gio=None):
        with self._sua() as d:
            self._su_kien(d, ma_ho, loai, mo_ta, chat_id, bay_gio)

    def nhat_ky(self, ma_ho, so=8):
        """Sự kiện bảo mật gần nhất của hộ (mới nhất trước)."""
        return list(reversed((self.doc().get("nhat_ky") or {}).get(ma_ho, [])[-so:]))

    # ---------- mã liên kết do app cấp
    def cap_ma(self, ma_ho, bay_gio=None, han_giay=None):
        """Cấp một mã mới cho hộ ma_ho. Trả (mã, hết_hạn_epoch). han_giay: mã chủ hộ mời người nhà dùng lâu hơn mã trong app."""
        han_giay = han_giay or HAN_MA_GIAY
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            ds = d.setdefault("ma_lien_ket", {})
            for m in [m for m, v in ds.items() if v["het_han"] + GIU_MA_HET_HAN_GIAY < e]:
                del ds[m]
            ma = ma_ngau_nhien()
            while ma in ds:
                ma = ma_ngau_nhien()
            ds[ma] = dict(ho=ma_ho, cap_luc=e, het_han=e + han_giay, dung_luc=None, may=None)
            self._su_kien(d, ma_ho, "cap_ma", f"Cấp mã liên kết Zalo (dùng được đến {datetime.fromtimestamp(e + han_giay):%H:%M})",
                          bay_gio=e)
        return ma, e + han_giay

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
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            d.setdefault("lien_ket", {})[str(chat_id)] = dict(ho=ma_ho, luc=e, cach=cach, may=ma_may(chat_id), hoat_dong=e)
            self._su_kien(d, ma_ho, "lien_ket", f"Liên kết Zalo •••{ma_may(chat_id)}" + (f" ({cach})" if cach else ""),
                          chat_id, e)

    def huy(self, chat_id, ly_do="Zalo tự hủy liên kết"):
        with self._sua() as d:
            v = d.setdefault("lien_ket", {}).pop(str(chat_id), None)
            if v:
                self._su_kien(d, v["ho"], "huy_zalo", f"{ly_do} (Zalo •••{ma_may(chat_id)})", chat_id)

    def huy_theo_may(self, ma_ho, nhan_may):
        """App hủy một thiết bị (theo nhãn ngắn) hoặc tất cả (nhan_may=None) của hộ ma_ho. Trả số thiết bị đã hủy."""
        with self._sua() as d:
            lk = d.setdefault("lien_ket", {})
            bo = [c for c, v in lk.items() if v["ho"] == ma_ho and (nhan_may is None or v.get("may") == nhan_may)]
            for c in bo:
                self._su_kien(d, ma_ho, "huy_app", f"Hủy liên kết Zalo •••{lk[c].get('may')} từ app", c)
                del lk[c]
            return len(bo)

    def cham(self, chat_id, bay_gio=None):
        """Bot gọi mỗi khi máy Zalo đã liên kết nhắn tin → cập nhật "hoạt động lần cuối" (tối đa 1 lần/phút để đỡ ghi tệp)."""
        e = time.time() if bay_gio is None else bay_gio
        v = self.doc().get("lien_ket", {}).get(str(chat_id))
        if not v or e - (v.get("hoat_dong") or 0) < CHAM_CACH_GIAY:
            return
        with self._sua() as d:
            v = d.get("lien_ket", {}).get(str(chat_id))
            if v:
                v["hoat_dong"] = e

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

    def ghi_dang_nhap(self, sdt, dung, bay_gio=None, viec="dang_nhap"):
        """Ghi kết quả nhập mật khẩu (viec="dang_nhap" | "lay_ma"). Trả số lần thử còn lại (0 = vừa bị khóa)."""
        e = time.time() if bay_gio is None else bay_gio
        ho = tim_ho(sdt)
        with self._sua() as d:
            ds = d.setdefault("dang_nhap_sai", {})
            for k in [k for k, v in ds.items() if (v.get("khoa_den") or 0) < e
                      and (not v.get("so_lan") or e - (v.get("luc") or 0) > 86400)]:
                del ds[k]  # dọn số đã hết khóa / sai lẻ tẻ quá 1 ngày (kể cả số gõ bậy không thuộc hộ nào)
            if dung:
                ds.pop(sdt, None)
                if viec == "dang_nhap":
                    self._su_kien(d, ho, "dang_nhap", "Đăng nhập app", bay_gio=e)
                return SO_LAN_SAI_TOI_DA
            v = ds.setdefault(sdt, dict(so_lan=0, khoa_den=None))
            v["so_lan"] += 1
            v["luc"] = e
            con = SO_LAN_SAI_TOI_DA - v["so_lan"]
            if con <= 0:
                v.update(so_lan=0, khoa_den=e + THOI_GIAN_KHOA.total_seconds())
                self._su_kien(d, ho, "khoa_dang_nhap", f"Sai mật khẩu {SO_LAN_SAI_TOI_DA} lần → khóa đăng nhập "
                              f"{int(THOI_GIAN_KHOA.total_seconds() // 60)} phút", bay_gio=e)
            else:
                self._su_kien(d, ho, "dang_nhap_sai", ("Sai mật khẩu khi đăng nhập" if viec == "dang_nhap" else
                                                        "Sai mật khẩu khi lấy mã liên kết") + f" (còn {con} lần thử)", bay_gio=e)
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
    def doc_so_no(self, ma_ho, mau=None):
        """None = hộ chưa từng có sổ; [] = sổ trống. Có mau (hàm tạo sổ mẫu) → hộ chưa có sổ thì nạp sổ mẫu đúng một lần
        (kiểm lại trong khóa: bot và app cùng nạp một lúc cũng không đè nhau)."""
        ds = (self.doc().get("so_no") or {}).get(ma_ho)
        if ds is not None or mau is None:
            return ds
        with self._sua() as d:
            so = d.setdefault("so_no", {})
            if so.get(ma_ho) is None:
                so[ma_ho] = mau()
            return json.loads(json.dumps(so[ma_ho]))

    def luu_so_no(self, ma_ho, ds):
        with self._sua() as d:
            d.setdefault("so_no", {})[ma_ho] = ds

    def sua_so_no(self, ma_ho, ham, mau=None):
        """Đọc sổ → ham(sổ) sửa tại chỗ → lưu, TRỌN trong một lần khóa. Trả kết quả của ham.
        (Trước 14/12 bot đọc sổ, sửa, rồi lưu cả sổ ở hai lần khóa khác nhau → hai máy cùng hộ ghi cùng lúc thì mất khoản.)"""
        with self._sua() as d:
            so = d.setdefault("so_no", {})
            if so.get(ma_ho) is None:
                so[ma_ho] = mau() if mau else []
            return ham(so[ma_ho])

    # ---------- đồng ý + quyền của trợ lý (theo hộ)
    def quyen(self, ma_ho):
        """Quyền khách cho trợ lý. Hộ chưa từng đồng ý trong app (liên kết bằng mã phiếu/mã theo giờ của bản demo, hoặc liên kết
        trước khi có bước đồng ý) → mặc định cho phép đủ, đánh dấu mac_dinh=True."""
        q = (self.doc().get("quyen") or {}).get(ma_ho)
        if not isinstance(q, dict):
            return dict(dong_y=False, mac_dinh=True, **{k: True for k in QUYEN_TUY_CHON})
        return dict(q, mac_dinh=False, **{k: bool(q.get(k)) for k in QUYEN_TUY_CHON})

    @staticmethod
    def _mo_ta_quyen(q):
        return ", ".join(f"{ten}: {'có' if q.get(k) else 'không'}" for k, ten in QUYEN_TUY_CHON.items())

    def dong_y(self, ma_ho, cac_quyen, phien_ban=PHIEN_BAN_DIEU_KHOAN, bay_gio=None):
        """Khách bấm Đồng ý trong app: lưu phiên bản điều khoản, lúc đồng ý, quyền từng mục; ghi nhật ký bảo mật."""
        e = bay_gio or time.time()
        q = dict(dong_y=True, phien_ban=phien_ban, luc=e, **{k: bool(cac_quyen.get(k)) for k in QUYEN_TUY_CHON})
        with self._sua() as d:
            d.setdefault("quyen", {})[ma_ho] = q
            self._su_kien(d, ma_ho, "dong_y", f"Đồng ý điều khoản trợ lý {phien_ban} ({self._mo_ta_quyen(q)})", bay_gio=e)
        return q

    def doi_quyen(self, ma_ho, muc, bat, bay_gio=None):
        """Bật/tắt một quyền tùy chọn trong app. Có hiệu lực ngay ở tin nhắn sau."""
        if muc not in QUYEN_TUY_CHON:
            raise ValueError(muc)
        with self._sua() as d:
            q = d.setdefault("quyen", {}).get(ma_ho)
            if not isinstance(q, dict):
                return None
            if bool(q.get(muc)) == bool(bat):
                return q
            q[muc] = bool(bat)
            self._su_kien(d, ma_ho, "doi_quyen", f"{'Bật' if bat else 'Tắt'} quyền xem {QUYEN_TUY_CHON[muc]} của trợ lý", bay_gio=bay_gio)
            return q

    def rut_dong_y(self, ma_ho, bay_gio=None):
        """Rút lại đồng ý: xóa đồng ý và hủy liên kết mọi máy Zalo của hộ. Trả số máy đã hủy."""
        with self._sua() as d:
            (d.setdefault("quyen", {})).pop(ma_ho, None)
            lk = d.setdefault("lien_ket", {})
            bo = [c for c, v in lk.items() if v["ho"] == ma_ho]
            for c in bo:
                del lk[c]
            self._su_kien(d, ma_ho, "rut_dong_y", f"Rút lại đồng ý cho trợ lý; hủy liên kết {len(bo)} máy Zalo", bay_gio=bay_gio)
            return len(bo)

    # ---------- ĐIỆN THOẠI GIẢ LẬP của khách (bản demo chạy trên một laptop: tin nhắn SMS, thông báo đẩy của app ngân hàng)
    # Ngoài đời: ngân hàng gửi SMS qua nhà mạng tới số điện thoại khách đăng ký, và đẩy thông báo tới app ngân hàng trên điện
    # thoại khách. Bản demo: ngân hàng ghi vào "hộp" của số điện thoại đó trong máy chủ giả lập; giao diện điện thoại trong
    # app_ngan_hang.py (vài giây đọc một lần) hiện thông báo trượt từ trên xuống, có tiếng "ting", và hiện tin trong app Tin nhắn.
    @staticmethod
    def _dt(d, sdt):
        x = d.setdefault("dien_thoai", {}).setdefault(str(sdt), {})
        x.setdefault("tin_nhan", [])
        x.setdefault("thong_bao", [])
        return x

    @classmethod
    def them_tin_nhan(cls, d, sdt, tu, noi_dung, bay_gio, ma_otp=None):
        """Ghi một SMS vào máy của số `sdt` (trong lần khóa của nơi gọi). Kèm thông báo của app Tin nhắn. Trả mã tin."""
        x = cls._dt(d, sdt)
        ma = "tn" + format(int(bay_gio * 1000), "x") + format(len(x["tin_nhan"]) % 4096, "03x")
        x["tin_nhan"].append(dict(ma=ma, luc=bay_gio, tu=tu, noi_dung=noi_dung, ma_otp=ma_otp, da_doc=False))
        del x["tin_nhan"][:-SO_TIN_DIEN_THOAI]
        cls.them_thong_bao(d, sdt, "tin_nhan", tu, noi_dung, bay_gio, mo=dict(app="tin_nhan", tu=tu), ma_otp=ma_otp)
        return ma

    @classmethod
    def them_thong_bao(cls, d, sdt, app, tieu_de, noi_dung, bay_gio, mo=None, ma_otp=None):
        """Thông báo đẩy tới máy của số `sdt`: app ('a'/'b'/'c' = app ngân hàng, 'tin_nhan'), bấm vào thì mở `mo`."""
        x = cls._dt(d, sdt)
        ma = "tb" + format(int(bay_gio * 1000), "x") + format(len(x["thong_bao"]) % 4096, "03x")
        x["thong_bao"].append(dict(ma=ma, luc=bay_gio, app=app, tieu_de=tieu_de, noi_dung=noi_dung, mo=mo or dict(app=app),
                                   ma_otp=ma_otp))
        del x["thong_bao"][:-SO_TIN_DIEN_THOAI]
        return ma

    def dien_thoai(self, sdt):
        """Hộp của điện thoại số `sdt`: dict(tin_nhan, thong_bao, mo_app, nhip) – bản sao để đọc."""
        x = (self.doc().get("dien_thoai") or {}).get(str(sdt)) or {}
        return dict(tin_nhan=list(x.get("tin_nhan") or []), thong_bao=list(x.get("thong_bao") or []),
                    mo_app=x.get("mo_app"), nhip=x.get("nhip"))

    def doc_tin_nhan(self, sdt, tu):
        """Khách mở cuộc trò chuyện với `tu` trong app Tin nhắn → đánh dấu đã đọc."""
        with self._sua() as d:
            for t in self._dt(d, sdt)["tin_nhan"]:
                if t["tu"] == tu:
                    t["da_doc"] = True

    def nhip_dien_thoai(self, sdt, bay_gio=None, bat_buoc=False):
        """Giao diện điện thoại giả lập đang mở (ghi tối đa 1 lần / NHIP_GHI_GIAY; bat_buoc: vừa đổi chủ máy → ghi ngay) – để trang
        ủy quyền biết mà mở app trên đó."""
        e = time.time() if bay_gio is None else bay_gio
        cu = ((self.doc().get("dien_thoai") or {}).get(str(sdt)) or {}).get("nhip") or 0
        if e - cu < NHIP_GHI_GIAY and not bat_buoc:
            return
        with self._sua() as d:
            self._dt(d, sdt)["nhip"] = e

    def dien_thoai_dang_mo(self, bay_gio=None):
        """Số điện thoại của điện thoại giả lập vừa mở gần nhất (còn nhịp trong NHIP_SONG_GIAY), không có → None."""
        e = time.time() if bay_gio is None else bay_gio
        ds = [(x.get("nhip") or 0, s) for s, x in (self.doc().get("dien_thoai") or {}).items()]
        ds = [(n, s) for n, s in ds if e - n <= NHIP_SONG_GIAY]
        return max(ds)[1] if ds else None

    def mo_app_tren_dien_thoai(self, sdt, viec, bay_gio=None):
        """Đường dẫn của ngân hàng được bấm trên máy có app → mở app trên điện thoại giả lập (app-to-app). viec: dict(nh, ...)."""
        e = time.time() if bay_gio is None else bay_gio
        with self._sua() as d:
            self._dt(d, sdt)["mo_app"] = dict(viec, luc=e, ma="mo" + format(int(e * 1000), "x"))

    def nhan_mo_app(self, sdt, ma):
        """Điện thoại đã mở app theo yêu cầu `ma` → xóa yêu cầu (không mở lại lần nữa)."""
        with self._sua() as d:
            x = self._dt(d, sdt)
            if (x.get("mo_app") or {}).get("ma") == ma:
                x["mo_app"] = None

    def xoa_dien_thoai(self, sdt):
        """Lệnh tập dượt /moi: dọn hộp tin nhắn, thông báo của số này (như điện thoại mới)."""
        with self._sua() as d:
            x = self._dt(d, sdt)
            x.update(tin_nhan=[], thong_bao=[], mo_app=None)
