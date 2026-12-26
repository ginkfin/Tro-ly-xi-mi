"""SỐ LIỆU CHO APP NGÂN HÀNG A – dùng CHUNG dữ liệu giả lập với bot (du_lieu.py), thêm phần app ngân hàng cần mà bot
không có: tiền ra (trả mối hàng, nhập hàng, điện nước, trả nợ đúng lịch khoản vay) và số dư.

Tiền vào lấy từ sinh_giao_dich với ĐÚNG mốc dàn dựng của bot (đọc từ máy chủ giả lập) → giao dịch trong app khớp con số bot
trả lời trên Zalo (vd khoản 120.000 đồng của chị Lan 4 phút trước mốc). Tiền ra sinh tất định theo ngày (cùng ngày luôn ra cùng
số). Tất cả là GIẢ LẬP. Không nạp thư viện học máy để app nhẹ.
"""
import hashlib
from datetime import date, datetime, time, timedelta

import pandas as pd

from du_lieu import HO_MAU, KHOAN_VAY, TZ, CauHinhDemo, sinh_giao_dich
from lien_ket import HO_LIEN_KET
from nghiep_vu import _lich_tra

GIO_SOM_NHAT = time(7, 0)  # như bot: trước 7 giờ sáng coi như 7 giờ
SO_NGAY_SO_DU = 60  # số dư = số dư đầu kỳ (60 ngày trước) + tiền vào − tiền ra trong 60 ngày

TAI_KHOAN = {  # thông tin tài khoản giả lập (số tài khoản, họ tên có dấu, số dư đầu kỳ, mức số dư chủ hộ hay giữ lại)
    "lan": dict(stk="1900261101", ho_ten="NGUYỄN THỊ LAN", so_du_dau=18_500_000, muc_giu=20_000_000),
    "tam": dict(stk="1900261102", ho_ten="TRẦN VĂN TÂM", so_du_dau=32_000_000, muc_giu=35_000_000),
    "hoa": dict(stk="1900261103", ho_ten="LÊ THỊ HOA", so_du_dau=45_000_000, muc_giu=55_000_000),
}
MO_TA_VAO = {"ban_hang": "Nhận tiền", "giai_ngan": "Giải ngân khoản vay", "tu_chuyen": "Tự chuyển vào",
             "hoan_tien": "Hoàn tiền giao dịch", "san_tmdt": "Sàn TMĐT trả doanh thu", "rut_vi": "Rút tiền ví về"}


def gio_hien_tai(demo=None):
    """Giờ của app – cùng quy tắc với bot: giờ thật Việt Nam, sớm nhất 7 giờ; bot tập dượt --ngay/--gio thì theo bot."""
    demo = demo or {}
    thuc = datetime.now(TZ).replace(tzinfo=None)
    d = date.fromisoformat(demo["ngay_co_dinh"]) if demo.get("ngay_co_dinh") else thuc.date()
    if demo.get("gio_co_dinh"):
        return datetime.combine(d, time.fromisoformat(demo["gio_co_dinh"]))
    return max(datetime.combine(d, thuc.time()), datetime.combine(d, GIO_SOM_NHAT))


KHONG_DAN_DUNG = datetime(2000, 1, 1)  # mốc ngoài mọi ngày demo → dữ liệu tự nhiên, không dàn dựng khoản 120.000


def moc_cua_bot(demo, now=None):
    """Mốc dàn dựng bot đã ghi vào máy chủ, truyền NGUYÊN như bot dùng (mốc hôm qua → bot không dàn dựng hôm nay, app cũng
    vậy). Bot chưa từng chạy trên máy này → dữ liệu tự nhiên (không dùng kịch bản 9:45 của web, kẻo cả ngày không có khoản nào
    sau 9:41)."""
    try:
        return datetime.fromisoformat(demo["moc"]) if demo and demo.get("moc") else KHONG_DAN_DUNG
    except ValueError:
        return KHONG_DAN_DUNG


def tien_vao(now, moc=None):
    gd = sinh_giao_dich(CauHinhDemo(now.date(), now.time().replace(microsecond=0), moc_dan_dung=moc))
    return gd


def _hat(ma, d, ten):
    """Số ngẫu nhiên tất định trong [0, 1) theo (hộ, ngày, loại) – cùng ngày luôn ra cùng số tiền."""
    return int(hashlib.sha1(f"{ma}|{d.isoformat()}|{ten}".encode()).hexdigest()[:8], 16) / 0x100000000


def _lam_tron(x, buoc=10_000):
    return int(round(x / buoc) * buoc)


# Loại chi. CHI_PHI = chi cho việc kinh doanh (dùng để tính "thu − chi qua tài khoản"); các loại còn lại là tiền ra
# nhưng KHÔNG phải chi phí (rút tiền mặt, chuyển sang tài khoản cá nhân, trả gốc vay).
TEN_LOAI_CHI = {"nhap_hang": "Nhập hàng, trả mối", "mat_bang": "Thuê mặt bằng / sạp", "dien": "Tiền điện", "nuoc": "Tiền nước",
                "lai_vay": "Lãi vay", "goc_vay": "Trả gốc vay", "rut_tien_mat": "Rút tiền mặt",
                "chuyen_ca_nhan": "Chuyển sang tài khoản cá nhân"}
CHI_PHI = ("nhap_hang", "mat_bang", "dien", "nuoc", "lai_vay")
MAT_BANG = {"lan": (4_500_000, "Chuyển tiền thuê mặt bằng quán"), "hoa": (2_800_000, "Nộp tiền thuê sạp chợ")}  # anh Tâm: nhà riêng


def tien_ra(ma, vao_theo_ngay: pd.Series, tu: date, den: datetime):
    """Tiền ra giả lập từ ngày `tu` tới thời điểm `den` (danh sách dict: thoi_gian, so_tien âm, mo_ta, loai_chi; khoản trả
    nợ có thêm goc, lai)."""
    ra = []
    d = tu
    lich_vay = {k["han_thuc"]: k for k in _lich_tra(KHOAN_VAY[ma])} if ma in KHOAN_VAY else {}
    kv = KHOAN_VAY.get(ma)
    while d <= den.date():
        truoc = vao_theo_ngay.get(d - timedelta(days=1), 0)
        h = lambda ten: _hat(ma, d, ten)  # noqa: E731
        if ma == "lan" and truoc:  # quán bún: sáng sớm trả tiền mối (thịt, bún, rau) bằng 45–60% doanh thu hôm qua
            ra.append((datetime.combine(d, time(5, 40 + int(h("gio") * 15))), _lam_tron(truoc * (0.45 + 0.15 * h("ty"))),
                       "Chuyển tiền mối hàng (thịt, bún, rau)", "nhap_hang"))
        if ma == "tam" and d.toordinal() % 2 == 0:  # tạp hóa: 2 ngày nhập hàng một lần ~65% doanh thu 2 ngày
            hai = truoc + vao_theo_ngay.get(d - timedelta(days=2), 0)
            if hai:
                ra.append((datetime.combine(d, time(8, 10 + int(h("gio") * 40))), _lam_tron(hai * (0.58 + 0.12 * h("ty"))),
                           "Thanh toán nhập hàng đại lý", "nhap_hang"))
        if ma == "hoa" and d.weekday() == 1:  # sạp vải: thứ Ba nhập vải ~65% doanh thu tuần trước
            tuan = sum(vao_theo_ngay.get(d - timedelta(days=i), 0) for i in range(1, 8))
            if tuan:
                ra.append((datetime.combine(d, time(10, 5 + int(h("gio") * 40))), _lam_tron(tuan * (0.58 + 0.12 * h("ty"))),
                           "Thanh toán nhập vải", "nhap_hang"))
        if d.day == 1 and ma in MAT_BANG:
            ra.append((datetime.combine(d, time(19, 40)), MAT_BANG[ma][0], MAT_BANG[ma][1], "mat_bang"))
        if d.day == 5:
            ra.append((datetime.combine(d, time(20, 15)), _lam_tron(650_000 + 700_000 * h("dien")), "Thanh toán tiền điện", "dien"))
        if d.day == 8:
            ra.append((datetime.combine(d, time(20, 30)), _lam_tron(120_000 + 180_000 * h("nuoc")), "Thanh toán tiền nước", "nuoc"))
        if d in lich_vay:  # trả nợ đúng kỳ theo lịch của khoản vay (khớp câu trả lời của bot về khoản vay)
            k = lich_vay[d]
            ra.append((datetime.combine(d, time(7, 30)), round(k["goc"] + k["lai"]), f"Trả nợ kỳ {k['ky']} – {kv['so_hd']}",
                       "tra_no", round(k["goc"]), round(k["lai"])))
        d += timedelta(days=1)
    out = []
    for r in ra:
        if r[0] <= den and r[1] > 0:
            x = dict(thoi_gian=r[0], so_tien=-r[1], mo_ta=r[2], loai="tien_ra", loai_chi=r[3])
            if r[3] == "tra_no":
                x.update(goc=r[4], lai=r[5])
            out.append(x)
    return out


def rut_bot(ma, giao_dich, den):
    """Chủ hộ rút tiền ra tiêu: thứ Tư rút tiền mặt, Chủ nhật chuyển phần dư trên mức hay giữ sang tài khoản cá nhân
    → số dư dao động quanh một mức hợp lý thay vì tăng mãi. Chạy theo số dư thực (giao dịch đã sắp xếp cũ → mới)."""
    tk = TAI_KHOAN[ma]
    bal, ra, i = tk["so_du_dau"], [], 0
    if not giao_dich:
        return ra
    d = giao_dich[0]["thoi_gian"].date()
    while d <= den.date():
        for gio_rut, ten in ((time(17, 30), "rut"), (time(21, 0), "chuyen")):
            moc = datetime.combine(d, gio_rut)
            while i < len(giao_dich) and giao_dich[i]["thoi_gian"] <= moc:
                bal += giao_dich[i]["so_tien"]
                i += 1
            if moc > den:
                continue
            if ten == "rut" and d.weekday() == 2 and bal > tk["muc_giu"] * 0.5:
                st = _lam_tron(min(bal * 0.15, 2_000_000 + 3_000_000 * _hat(ma, d, "rut")), 500_000)
                ra.append(dict(thoi_gian=moc, so_tien=-st, mo_ta="Rút tiền mặt tại ATM", loai="tien_ra", loai_chi="rut_tien_mat"))
                bal -= st
            if ten == "chuyen" and d.weekday() == 6 and bal > tk["muc_giu"] * 1.2:
                st = _lam_tron(bal - tk["muc_giu"], 1_000_000)
                ra.append(dict(thoi_gian=moc, so_tien=-st, mo_ta="Chuyển sang tài khoản cá nhân", loai="tien_ra",
                               loai_chi="chuyen_ca_nhan"))
                bal -= st
        d += timedelta(days=1)
    return ra


def so_lieu(ma, now, moc=None, gd=None):
    """Mọi số liệu app cần cho một hộ: giao dịch (vào + ra, mới nhất trước), số dư, tiền vào hôm nay."""
    if ma not in TAI_KHOAN:  # sổ khách tự mở: không có tài khoản giả lập nào
        return dict(giao_dich=[], so_du=0, vao_hom_nay=0, so_khoan_hom_nay=0, tai_khoan={}, ho=HO_MAU.get(ma), lien_ket=HO_LIEN_KET.get(ma))
    gd = tien_vao(now, moc) if gd is None else gd
    g = gd[gd["ho"] == ma]
    tu = now.date() - timedelta(days=SO_NGAY_SO_DU)
    g60 = g[g["thoi_gian"] >= datetime.combine(tu, time(0))]
    vao_ngay = g.groupby(g["thoi_gian"].dt.date)["so_tien"].sum()
    ra = tien_ra(ma, vao_ngay, tu, now)
    vao = [dict(thoi_gian=r.thoi_gian.to_pydatetime(), so_tien=int(r.so_tien),
                mo_ta=(f"{MO_TA_VAO['ban_hang']} từ {r.nguoi_chuyen}" if r.loai == "ban_hang" else MO_TA_VAO.get(r.loai, "Tiền vào")),
                ngan_hang=r.ngan_hang_gui, loai="tien_vao") for r in g60.itertuples()]
    tang = sorted(vao + ra, key=lambda x: x["thoi_gian"])
    ds = sorted(tang + rut_bot(ma, tang, now), key=lambda x: x["thoi_gian"], reverse=True)
    so_du = TAI_KHOAN[ma]["so_du_dau"] + sum(x["so_tien"] for x in ds)
    hom_nay = [x for x in vao if x["thoi_gian"].date() == now.date()]
    return dict(giao_dich=ds, so_du=so_du, vao_hom_nay=sum(x["so_tien"] for x in hom_nay), so_khoan_hom_nay=len(hom_nay),
                tai_khoan=TAI_KHOAN[ma], ho=HO_MAU[ma], lien_ket=HO_LIEN_KET[ma])


def tien(x, dau=False):
    s = f"{abs(int(x)):,}".replace(",", ".") + " đ"
    return (("+" if x > 0 else "−") + s) if dau else s


def stk_dep(stk):
    return f"{stk[:4]} {stk[4:8]} {stk[8:]}"
