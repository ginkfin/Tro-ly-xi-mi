"""SỔ PHÍA XÌ MI – những gì Xì Mi tự lưu cho từng hộ, ngoài kết nối ngân hàng (ket_noi_ngan_hang.py):
- tiền mặt và tiền bán qua ví điện tử chủ hộ tự ghi (ngân hàng không thấy, nhưng vẫn là doanh thu);
- cài đặt của chủ hộ (ngưỡng hỏi khoản chưa rõ);
- đếm lượt hỏi cần AI theo từng máy Zalo, từng ngày (giới hạn chi phí);
- cờ "đã gửi" của tin chủ động (cảnh báo ngưỡng thuế, nhắc cuối tháng, nhắc gia hạn) để mỗi tin chỉ gửi một lần;
- lần cuối mỗi máy Zalo nhắn Xì Mi (quy định tin chủ động 48 giờ / 7 ngày của Zalo OA).

Không lưu giao dịch ngân hàng: mỗi lần trả lời, Xì Mi đọc lại qua Open API bằng vé chủ hộ đã cấp. Chủ hộ ngừng dùng Xì Mi
(hủy liên kết máy cuối cùng) → xoa_ho() xóa hết phần của hộ.

Bản demo lưu chung tệp máy chủ giả lập (khóa "xi_mi"); ngoài đời là cơ sở dữ liệu riêng của Xì Mi.
"""
import secrets
import threading
import time
from datetime import date

import cau_hinh_thue as ct
import nghiep_vu as nv
import tach_bach as tb


class SoXiMi:
    def __init__(self, kho, dong_ho_epoch=None):
        self.kho = kho
        self.dong_ho_epoch = dong_ho_epoch or time.time
        self._may = threading.local()

    def dat_may(self, may):
        """Kênh Zalo báo máy nào đang nhắn (theo luồng xử lý)."""
        self._may.ma = may

    def sua_muc(self, ma_ho, ma_muc, so_tien):
        """Sửa số tiền của một lần tự ghi. Trả bản sao của mục kèm "cu" = số cũ, hoặc None."""
        with self.kho._sua() as d:
            for m in self._x(d)["tien_mat"].get(ma_ho) or []:
                if m.get("id") == ma_muc:
                    cu, m["so_tien"] = int(m["so_tien"]), int(so_tien)
                    return dict(m, cu=cu)
        return None

    # ---------------- doanh thu từ đầu năm chủ hộ báo (phần trước khi dùng Xì Mi) ----------------
    def dat_dau_ky(self, ma_ho, nam, so_tien, kieu, den: date):
        """kieu: "tat_ca" (mọi tiền bán) | "tien_mat". den: số này tính tới hết ngày nào."""
        with self.kho._sua() as d:
            self._x(d)["cai_dat"].setdefault(ma_ho, {}).setdefault("dau_ky", {})[str(nam)] = dict(so_tien=int(so_tien), kieu=kieu, den=den.isoformat())

    # ---------------- giờ nhắc chốt sổ của từng máy (nhớ sau khi bật lại bot) ----------------
    def gio_nhac(self, ma_ho, may):
        return (((self._doc("cai_dat").get(ma_ho) or {}).get("nhac_chot")) or {}).get(may)

    def dat_gio_nhac(self, ma_ho, may, gio):
        with self.kho._sua() as d:
            c = self._x(d)["cai_dat"].setdefault(ma_ho, {}).setdefault("nhac_chot", {})
            c.pop(may, None)
            if gio:
                c[may] = int(gio)

    @staticmethod
    def _x(d):
        x = d.setdefault("xi_mi", {})
        for k in ("tien_mat", "cai_dat", "luot_ai", "da_gui", "tuong_tac"):
            x.setdefault(k, {})
        return x

    def _doc(self, khoa):
        return ((self.kho.doc().get("xi_mi") or {}).get(khoa) or {})

    # ---------------- tiền chủ hộ tự ghi: tiền mặt + tiền bán qua ví điện tử ----------------
    # Ngân hàng không thấy hai khoản này nhưng vẫn là doanh thu. Chung một danh sách, mỗi mục có nguon = "tien_mat" | "vi"
    # (mục cũ không có nguon = tiền mặt). Tiền ví chỉ cộng MỘT lần, lúc chủ hộ báo; khi chủ hộ rút ví về ngân hàng, Xì Mi hỏi
    # khoản đó đã báo chưa (ket_noi_ngan_hang.phan_loai, xac_nhan "rut_vi").
    def ghi_tien_mat(self, ma_ho, ngay: date, so_tien: int, ghi_chu="", nguon="tien_mat", vi="", **them):
        """Một lần chủ hộ tự ghi. nguon: tien_mat | vi | ban_chiu (bán chịu, doanh thu ngày bán) | tra_hang (hàng bị trả lại, số
        trừ – vẫn lưu số dương) | anh_nh (tiền vào ngân hàng chưa nối, chủ hộ gửi ảnh). them: ten (người mua chịu / trả hàng),
        ma_no (khoản nợ trong sổ nợ), dau_vet (ngày giờ + số tiền đọc từ ảnh, để chặn ghi trùng)."""
        if not isinstance(so_tien, int) or isinstance(so_tien, bool) or so_tien <= 0:
            raise ValueError("số tiền phải là số nguyên dương")
        if nguon not in nv.NGUON_GHI_TAY:
            raise ValueError("nguồn không hợp lệ")
        may = getattr(self._may, "ma", None)  # máy Zalo đang nhắn (nhãn ngắn): để biết ai ghi, và hỏi lại khi hai máy ghi cùng một số
        if may:
            them = dict(them, may=may)
        muc = dict(id=secrets.token_hex(4), ngay=ngay.isoformat(), so_tien=int(so_tien), luc=self.dong_ho_epoch(),
                   boi="chu_ho", ghi_chu=str(ghi_chu)[:80], nguon=nguon, **({"vi": str(vi)[:20]} if nguon == "vi" and vi else {}),
                   **{k: (str(v)[:60] if isinstance(v, str) else v) for k, v in them.items() if k in ("ten", "ma_no", "dau_vet", "lo", "may") and v})
        with self.kho._sua() as d:
            self._x(d)["tien_mat"].setdefault(ma_ho, []).append(muc)
        return muc

    def ghi_ban_chiu(self, ma_ho, ngay: date, so_tien: int, ten, ma_no=None, ghi_chu=""):
        return self.ghi_tien_mat(ma_ho, ngay, int(so_tien), ghi_chu or f"bán chịu cho {ten}", nguon="ban_chiu", ten=ten, ma_no=ma_no)

    def ghi_no_cu(self, ma_ho, ngay: date, so_tien: int, ten, ma_no=None):
        """Khách trả khoản nợ ghi từ trước khi dùng Xì Mi: lúc bán chưa tính doanh thu → tính vào NGÀY BÁN `ngay`
        (ngày ghi nợ – Nghị định 68/2026 Điều 5: doanh thu tính lúc bán, không phải lúc thu tiền)."""
        return self.ghi_tien_mat(ma_ho, ngay, int(so_tien), f"bán chịu {ten} (nợ cũ, khách đã trả)", nguon="no_cu", ten=ten, ma_no=ma_no)

    def ghi_tra_hang(self, ma_ho, ngay: date, so_tien: int, ten="", ma_no=None, ghi_chu=""):
        return self.ghi_tien_mat(ma_ho, ngay, int(so_tien), ghi_chu or ("khách trả hàng" + (f": {ten}" if ten else "")),
                                 nguon="tra_hang", ten=ten, ma_no=ma_no)

    def bo_ban_chiu(self, ma_ho, ma_no, so_tien):
        """Chủ hộ báo GHI NHẦM khoản nợ: bỏ phần doanh thu bán chịu đã cộng cho khoản nợ `ma_no`, tối đa `so_tien`, lần ghi mới
        nhất trước. Trả số tiền đã bỏ."""
        con, bo = int(so_tien), 0
        with self.kho._sua() as d:
            ds = self._x(d)["tien_mat"].get(ma_ho) or []
            for i in range(len(ds) - 1, -1, -1):
                m = ds[i]
                if con <= 0:
                    break
                if nv.nguon_cua(m) == "ban_chiu" and m.get("ma_no") == ma_no:
                    lay = min(con, int(m["so_tien"]))
                    m["so_tien"] = int(m["so_tien"]) - lay
                    con -= lay
                    bo += lay
                    if m["so_tien"] <= 0:
                        ds.pop(i)
        return bo

    def xoa_muc(self, ma_ho, ma_muc):
        """Xóa một lần tự ghi theo mã. Trả mục đã xóa hoặc None."""
        with self.kho._sua() as d:
            ds = self._x(d)["tien_mat"].get(ma_ho) or []
            for i, m in enumerate(ds):
                if m.get("id") == ma_muc:
                    return ds.pop(i)
        return None

    def xoa_lo_cuoi(self, ma_ho, nguon="anh_nh"):
        """Xóa cả lần ghi gần nhất của nguồn `nguon` theo lô (các khoản ghi cùng lúc từ một ảnh). Trả danh sách mục đã xóa."""
        with self.kho._sua() as d:
            ds = self._x(d)["tien_mat"].get(ma_ho) or []
            cuoi = next((m for m in reversed(ds) if nv.nguon_cua(m) == nguon), None)
            if not cuoi:
                return []
            lo = cuoi.get("lo")
            bo = [m for m in ds if nv.nguon_cua(m) == nguon and (m.get("lo") == lo if lo else m is cuoi)]
            ds[:] = [m for m in ds if not any(m is x for x in bo)]
            return bo

    def da_co_dau_vet(self, ma_ho, dau_vet):
        return any(m.get("dau_vet") == dau_vet for m in (self._doc("tien_mat").get(ma_ho) or []))

    def ghi_tien_vi(self, ma_ho, ngay: date, so_tien: int, vi=""):
        return self.ghi_tien_mat(ma_ho, ngay, so_tien, nguon="vi", vi=vi)

    def xoa_tien_mat_cuoi(self, ma_ho, nguon="tien_mat", ngay: date | None = None):
        """Xóa lần ghi gần nhất của nguồn `nguon` (chủ hộ ghi nhầm); có `ngay` thì lần ghi gần nhất của ngày đó. Trả mục đã xóa
        hoặc None."""
        with self.kho._sua() as d:
            ds = self._x(d)["tien_mat"].get(ma_ho) or []
            for i in range(len(ds) - 1, -1, -1):
                if nv.nguon_cua(ds[i]) == nguon and (ngay is None or ds[i]["ngay"] == ngay.isoformat()):
                    return ds.pop(i)
            return None

    def ghi_tay(self, ma_ho, tu: date | None = None, den: date | None = None, nguon=None):
        """Các lần chủ hộ tự ghi (nguon=None: cả tiền mặt lẫn tiền ví – dùng khi tính doanh thu)."""
        ds = list(self._doc("tien_mat").get(ma_ho) or [])
        if nguon is None:  # số "từ đầu năm" chủ hộ báo: chỉ doanh thu CẢ NĂM dùng tới (thue_ho.doanh_thu_nam), sổ từng ngày thì không
            ds += [dict(id=f"dau_ky{n}", ngay=x["den"], so_tien=int(x["so_tien"]), nguon="dau_ky", kieu=x["kieu"], ghi_chu="", luc=0)
                   for n, x in ((self._doc("cai_dat").get(ma_ho) or {}).get("dau_ky") or {}).items()]
        return [m for m in ds if (tu is None or m["ngay"] >= tu.isoformat()) and (den is None or m["ngay"] <= den.isoformat())
                and (nguon is None or (m.get("nguon") or "tien_mat") == nguon)]

    def tien_mat(self, ma_ho, tu: date | None = None, den: date | None = None):
        return self.ghi_tay(ma_ho, tu, den, nguon="tien_mat")

    def tien_vi(self, ma_ho, tu: date | None = None, den: date | None = None):
        return self.ghi_tay(ma_ho, tu, den, nguon="vi")

    # ---------------- ngày nghỉ bán (để không hỏi "hôm đó quên ghi?") ----------------
    def ngay_nghi(self, ma_ho):
        """dict(thu: [0..6] thứ nghỉ cố định hằng tuần (0 = thứ Hai), ngay: ['YYYY-MM-DD'] từng ngày nghỉ chủ hộ đã báo)."""
        c = self._doc("cai_dat").get(ma_ho) or {}
        return dict(thu=list(c.get("nghi_thu") or []), ngay=list(c.get("nghi_ngay") or []))

    def dat_nghi_thu(self, ma_ho, thu: int, bo=False):
        with self.kho._sua() as d:
            c = self._x(d)["cai_dat"].setdefault(ma_ho, {})
            ds = set(c.get("nghi_thu") or [])
            (ds.discard if bo else ds.add)(int(thu))
            c["nghi_thu"] = sorted(ds)

    def dat_nghi_ngay(self, ma_ho, cac_ngay):
        with self.kho._sua() as d:
            c = self._x(d)["cai_dat"].setdefault(ma_ho, {})
            c["nghi_ngay"] = sorted(set(c.get("nghi_ngay") or []) | {x.isoformat() for x in cac_ngay})[-400:]

    # ---------------- khoản trả nợ bằng chuyển khoản chưa thấy tiền về ----------------
    # Chủ hộ gạch nợ "chuyển khoản" mà Xì Mi chưa thấy khoản tiền vào tương ứng: nhớ lại để khi tiền về, hỏi "có phải X trả nợ"
    # (không thì khoản đó bị tính doanh thu lần thứ hai – đã tính lúc bán chịu).
    def cho_thu_no(self, ma_ho):
        return list((self._doc("cai_dat").get(ma_ho) or {}).get("cho_thu_no") or [])

    def them_cho_thu_no(self, ma_ho, ten, so_tien, ngay: date):
        with self.kho._sua() as d:
            c = self._x(d)["cai_dat"].setdefault(ma_ho, {})
            c["cho_thu_no"] = (list(c.get("cho_thu_no") or []) + [dict(id=secrets.token_hex(3), ten=ten, so_tien=int(so_tien),
                                                                       ngay=ngay.isoformat())])[-20:]

    def bo_cho_thu_no(self, ma_ho, ma):
        with self.kho._sua() as d:
            c = self._x(d)["cai_dat"].setdefault(ma_ho, {})
            c["cho_thu_no"] = [x for x in (c.get("cho_thu_no") or []) if x.get("id") != ma]

    # ---------------- cài đặt ----------------
    def nguong_hoi(self, ma_ho):
        return int((self._doc("cai_dat").get(ma_ho) or {}).get("nguong_hoi") or tb.NGUONG_CAN_XEM)

    def dat_nguong_hoi(self, ma_ho, so_tien):
        so_tien = int(so_tien)
        if not ct.NGUONG_HOI_TOI_THIEU <= so_tien <= ct.NGUONG_HOI_TOI_DA:
            raise ValueError("ngoài khoảng cho phép")
        with self.kho._sua() as d:
            self._x(d)["cai_dat"].setdefault(ma_ho, {})["nguong_hoi"] = so_tien
        return so_tien

    # ---------------- lượt hỏi cần AI (theo máy Zalo, theo ngày) ----------------
    def luot_ai(self, may, ngay: date):
        return int((self._doc("luot_ai").get(str(may)) or {}).get(ngay.isoformat()) or 0)

    def them_luot_ai(self, may, ngay: date):
        with self.kho._sua() as d:
            m = self._x(d)["luot_ai"].setdefault(str(may), {})
            for k in [k for k in m if k != ngay.isoformat()]:  # chỉ giữ ngày hôm nay
                del m[k]
            m[ngay.isoformat()] = int(m.get(ngay.isoformat()) or 0) + 1
            return m[ngay.isoformat()]

    def dat_lai_luot_ai(self):
        """Lệnh /batdau của người trình diễn: đếm lại từ 0 cho mọi máy."""
        with self.kho._sua() as d:
            self._x(d)["luot_ai"].clear()

    def dat_lai_demo(self):
        """Lệnh /batdau của người trình diễn (chạy lại kịch bản): xóa tiền mặt đã ghi, cài đặt, cờ tin chủ động, lượt AI."""
        with self.kho._sua() as d:
            x = self._x(d)
            rieng = x.get("ho_moi") or {}  # sổ khách tự mở không phải kịch bản mẫu: giữ nguyên
            for k in ("tien_mat", "cai_dat", "da_gui"):
                x[k] = {ma: v for ma, v in x[k].items() if ma in rieng}
            x["luot_ai"].clear()

    # ---------------- cờ "đã gửi" của tin chủ động ----------------
    def da_gui(self, ma_ho, khoa):
        return khoa in (self._doc("da_gui").get(ma_ho) or {})

    def danh_dau_gui(self, ma_ho, *khoa):
        with self.kho._sua() as d:
            m = self._x(d)["da_gui"].setdefault(ma_ho, {})
            for k in khoa:
                m[k] = self.dong_ho_epoch()

    # ---------------- lần cuối khách nhắn (theo máy Zalo) ----------------
    def cham(self, may, e=None):
        """Ghi lúc máy `may` vừa nhắn. Tối đa 1 lần ghi tệp mỗi phút cho mỗi máy."""
        e = self.dong_ho_epoch() if e is None else e
        cu = self._doc("tuong_tac").get(str(may))
        if cu is not None and 0 <= e - cu < 60:
            return
        with self.kho._sua() as d:
            self._x(d)["tuong_tac"][str(may)] = e

    def tuong_tac(self, may):
        return self._doc("tuong_tac").get(str(may))

    # ---------------- xóa dữ liệu ----------------
    def xoa_ho(self, ma_ho, cac_may=()):
        """Chủ hộ ngừng dùng Xì Mi: xóa tiền mặt đã ghi, cài đặt, cờ tin chủ động của hộ và lượt AI của các máy đã liên kết."""
        with self.kho._sua() as d:
            x = self._x(d)
            for k in ("tien_mat", "cai_dat", "da_gui"):
                x[k].pop(ma_ho, None)
            for m in cac_may:
                x["luot_ai"].pop(str(m), None)
                x["tuong_tac"].pop(str(m), None)
