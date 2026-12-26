"""Sinh dữ liệu GIẢ LẬP 100% cho bản mẫu. Không dùng dữ liệu khách hàng thật.

- 3 hộ mẫu có giao dịch chi tiết: chị Lan (quán bún), anh Tâm (tạp hóa), cô Hoa (sạp vải, mới mở 4 tháng).
- 297 hộ tổng hợp theo tháng để phân cụm (tổng cộng 300 hộ).
"""
from dataclasses import dataclass
from functools import lru_cache
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from am_lich import am_sang_duong

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
NGAN_HANG = "Ngân hàng A"

HO_MAU = {
    "lan": dict(ten="Chị Lan", goi="chị", nghe="Quán bún", mo_ta="Bán buổi sáng, nhiều giao dịch nhỏ"),
    "tam": dict(ten="Anh Tâm", goi="anh", nghe="Tạp hóa", mo_ta="Bán đều cả ngày"),
    "hoa": dict(ten="Cô Hoa", goi="cô", nghe="Sạp vải", mo_ta="Mới mở tài khoản 4 tháng, bán theo mùa Tết, mùa cưới"),
}

# Khoản vay giả lập (Hợp đồng mẫu của "Ngân hàng A")
KHOAN_VAY = {
    "lan": dict(so_hd="HDV-2026-0315-***", goc=60_000_000, ngay_giai_ngan=date(2026, 3, 15),
                so_ky=24, lai_suat=0.095, ngay_tra=25),
    "tam": dict(so_hd="HDV-2025-0610-***", goc=100_000_000, ngay_giai_ngan=date(2025, 6, 10),
                so_ky=36, lai_suat=0.09, ngay_tra=10),
}

HO = ["NGUYEN", "TRAN", "LE", "PHAM", "HOANG", "HUYNH", "PHAN", "VU", "VO", "DANG", "BUI", "DO", "HO", "NGO", "DUONG"]
LOT = ["VAN", "THI", "MINH", "NGOC", "THANH", "DUC", "HOANG", "THU", "QUOC", "KIM"]
TEN = ["AN", "BINH", "CUONG", "DUNG", "HA", "HAI", "HANH", "HIEU", "HOA", "HUNG", "KHANH", "LINH", "LONG",
       "MAI", "NAM", "NGA", "PHUC", "QUAN", "SON", "TAM", "THAO", "TRANG", "TUAN", "VY", "YEN"]

# Nhịp theo tháng dương lịch của 3 kiểu hộ (trung bình = 1)
NHIP_KIEU = {
    "an_uong": [1.02, 0.90, 1.01, 1.00, 1.01, 1.00, 1.00, 1.01, 1.00, 1.00, 1.01, 1.04],
    "tap_hoa": [1.09, 0.97, 0.99, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.02],
    "theo_mua": [1.53, 1.05, 0.93, 0.94, 0.66, 0.65, 0.65, 0.93, 0.93, 1.30, 1.31, 1.29],
}


def che_ten(ten: str) -> str:
    """NGUYEN VAN AN -> NGUYEN V*** A*"""
    p = str(ten or "").split()
    if not p:  # nhiều sao kê không có cột tên người chuyển; Thông tư 64 (Phụ lục 01 mục 3.7) để tên là ô tùy chọn
        return "người không rõ tên"
    if len(p) == 1:
        return p[0][0] + "***"
    return " ".join([p[0]] + [x[0] + "***" for x in p[1:-1]] + [p[-1][0] + "*" * (len(p[-1]) - 1)])


_CAN_TEN = np.array([len(HO), len(LOT), len(TEN)])
_HO_A = np.array(HO, dtype=object)
_LOT_CHE = np.array([x[0] + "***" for x in LOT], dtype=object)
_TEN_CHE = np.array([x[0] + "*" * (len(x) - 1) for x in TEN], dtype=object)


def _ten_ngau_nhien(rng, n):
    """n tên ngẫu nhiên, đã che (vd NGUYEN V*** A*).

    Rút một lần cả mảng chỉ số: cho ra đúng chuỗi ngẫu nhiên như gọi rng.choice từng tên
    (đã kiểm), nhưng nhanh hơn hàng chục lần.
    """
    if n == 0:
        return np.empty(0, dtype=object)
    i = rng.integers(0, np.tile(_CAN_TEN, n)).reshape(n, 3)
    return _HO_A[i[:, 0]] + " " + _LOT_CHE[i[:, 1]] + " " + _TEN_CHE[i[:, 2]]


# Khách quen: mỗi hộ có một nhóm người hay chuyển khoản lặp lại (đời thật: khách ăn sáng mỗi ngày, quán nhỏ lấy sỉ, tiệm may).
# Gán SAU khi sinh giao dịch, bằng bộ số ngẫu nhiên riêng → không đổi số tiền, giờ giấc của bất kỳ giao dịch nào.
KHACH_QUEN = {  # (số người, tỷ lệ giao dịch do khách quen chuyển)
    "lan": (18, 0.30), "tam": (30, 0.40), "hoa": (12, 0.25),
}


def _nhom_khach_quen(stt, so_nguoi):
    rng = np.random.default_rng([2026, 55, stt])
    ten, da_co = [], set()
    while len(ten) < so_nguoi:
        t = che_ten(f"{HO[rng.integers(len(HO))]} {LOT[rng.integers(len(LOT))]} {TEN[rng.integers(len(TEN))]}")
        if t not in da_co:
            da_co.add(t)
            ten.append(t)
    w = 1 / np.arange(1, so_nguoi + 1) ** 0.8  # vài người chuyển rất thường xuyên, còn lại thỉnh thoảng
    return np.array(ten, dtype=object), np.cumsum(w / w.sum())


def _gan_khach_quen(stt, ma, names):
    """Thay tên người chuyển của một phần giao dịch bằng khách quen. Hai bộ số ngẫu nhiên riêng, rút theo thứ tự thời gian
    → giao dịch của một ngày giữ nguyên người chuyển dù dữ liệu kéo dài thêm ngày mới."""
    so_nguoi, ty_le = KHACH_QUEN[ma]
    ten, tich_luy = _nhom_khach_quen(stt, so_nguoi)
    n = len(names)
    co = np.random.default_rng([2026, 56, stt]).random(n) < ty_le
    chon = np.searchsorted(tich_luy, np.random.default_rng([2026, 57, stt]).random(n))
    out = names.copy()
    out[co] = ten[np.minimum(chon[co], so_nguoi - 1)]
    return out


@lru_cache(maxsize=None)
def _ngay_tet(nam):
    return am_sang_duong(1, 1, nam)


def _gan_tet(d: date):
    """Số ngày từ d tới mùng 1 Tết gần nhất (âm: trước Tết, dương: sau Tết)."""
    t = _ngay_tet(d.year if d.month < 7 else d.year + 1)
    return (d - t).days


@dataclass
class CauHinhDemo:
    hom_nay: date
    gio_demo: time  # đồng hồ mô phỏng (Streamlit) hoặc giờ thật lúc nhận tin (kênh Zalo)
    # Kênh Zalo chạy theo giờ thật: mốc bắt đầu demo (lúc bật bot hoặc nhắn /batdau). Kịch bản của chị Lan được dàn dựng
    # quanh mốc này thay vì cố định 9:45, nên demo đúng ở bất kỳ giờ nào sau 7 giờ sáng.
    moc_dan_dung: datetime | None = None


def _sinh_ngay(rng, ma, d: date, den_gio: float | None):
    """Sinh giao dịch bán hàng của 1 hộ trong 1 ngày. Trả list (giờ thập phân, số tiền)."""
    wd = d.weekday()
    cuoi_tuan = wd >= 5
    k = _gan_tet(d)
    if ma == "lan":
        if 0 <= k <= 3:  # nghỉ Tết
            return []
        n = rng.normal(52, 7) * (1.3 if cuoi_tuan else 1.0) * NHIP_KIEU["an_uong"][d.month - 1]
        n = max(int(n), 0)
        gio = np.clip(rng.normal(7.3, 1.1, n), 5.75, 10.9)
        gia = rng.choice([35, 40, 45, 50, 60, 70, 80, 90, 100, 120],
                         p=[.22, .22, .16, .12, .08, .07, .05, .03, .03, .02], size=n) * 1000
    elif ma == "tam":
        if 0 <= k <= 2:
            return []
        he_so = 1.35 if -20 <= k < 0 else 1.0
        n = rng.normal(46, 6) * (1.1 if cuoi_tuan else 1.0) * NHIP_KIEU["tap_hoa"][d.month - 1] * he_so
        n = max(int(n), 0)
        gio = np.where(rng.random(n) < 0.5, rng.normal(8, 1.3, n), rng.normal(18, 1.6, n))
        gio = np.clip(gio, 6.5, 21.5)
        gia = np.round(np.exp(rng.normal(np.log(85_000), 0.7, n)), -3)
        gia = np.clip(gia, 10_000, 2_000_000)
    else:  # hoa
        if 0 <= k <= 5:
            return []
        he_thang = {8: 0.82, 9: 0.98, 10: 1.25, 11: 1.40, 12: 1.38, 1: 1.5}.get(d.month, 1.0)
        n = rng.normal(11, 2.5) * (1.2 if cuoi_tuan else 1.0) * he_thang
        n = max(int(n), 0)
        gio = np.clip(rng.normal(13, 2.8, n), 7.5, 18.5)
        gia = np.round(np.exp(rng.normal(np.log(520_000), 0.6, n)), -4)
        gia = np.clip(gia, 50_000, 8_000_000)
    rows = list(zip(gio, gia))
    if den_gio is not None:
        rows = [r for r in rows if r[0] < den_gio]
    return rows


@lru_cache(maxsize=4)
def giao_dich_ca_ngay(hom_nay: date) -> pd.DataFrame:
    """Giao dịch tiền vào của 3 hộ mẫu tới HẾT ngày hom_nay (chưa cắt theo giờ demo). KHÔNG sửa bảng trả về (dùng chung).

    Mỗi hộ có bộ sinh số ngẫu nhiên riêng (hạt giống cố định) và sinh trọn từng ngày, nên giao dịch của một ngày
    không đổi khi đổi giờ mô phỏng hay đổi ngày demo (trừ cô Hoa: luôn có đúng 4 tháng dữ liệu tính tới hôm nay)."""
    bat_dau = {"lan": date(2025, 1, 1), "tam": date(2025, 1, 1), "hoa": hom_nay - timedelta(days=122)}
    khoi, rec = [], []
    for stt, (ma, d0) in enumerate(bat_dau.items()):
        rng = np.random.default_rng([2026, stt])
        d = d0
        while d <= hom_nay:
            rows = _sinh_ngay(rng, ma, d, None)
            names = _ten_ngau_nhien(rng, len(rows))
            khac_nh = rng.random(len(rows)) < 0.62
            if rows:
                g = np.array([r[0] for r in rows], dtype=float)
                giay = np.minimum(np.rint(g * 3600), 23 * 3600 + 59 * 60).astype("int64")
                khoi.append((ma, np.datetime64(d, "s") + giay.astype("timedelta64[s]"),
                             np.array([r[1] for r in rows]).astype("int64"), names, khac_nh))
            d += timedelta(days=1)
    # Giao dịch có mã nội bộ (bị loại khỏi tổng kết)
    for ma, kv in KHOAN_VAY.items():
        rec.append((ma, datetime.combine(kv["ngay_giai_ngan"], time(10, 5)), kv["goc"], "GIAI NGAN KHOAN VAY",
                    NGAN_HANG, "giai_ngan"))
    for ma, ten_tk in [("lan", "LE THI LAN"), ("tam", "TRAN MINH TAM"), ("hoa", "PHAM THI HOA")]:
        for m in range(6):
            d = hom_nay - timedelta(days=17 + 31 * m)
            if ma == "hoa" and d < bat_dau["hoa"]:
                continue
            rec.append((ma, datetime.combine(d, time(20, 15)), 5_000_000, che_ten(ten_tk) + " (TK cá nhân)",
                        NGAN_HANG, "tu_chuyen"))
        rec.append((ma, datetime.combine(hom_nay - timedelta(days=9), time(14, 2)), 35_000,
                    "HOAN TIEN MA DS-88213", NGAN_HANG, "hoan_tien"))
    ten_theo_ho = {}
    for k in khoi:
        ten_theo_ho.setdefault(k[0], []).append(k[3])
    ten_theo_ho = {ma: _gan_khach_quen(list(bat_dau).index(ma), ma, np.concatenate(ds)) for ma, ds in ten_theo_ho.items()}
    ban = pd.DataFrame({
        "ho": np.concatenate([np.full(len(k[1]), k[0], dtype=object) for k in khoi]),
        "thoi_gian": np.concatenate([k[1] for k in khoi]),
        "so_tien": np.concatenate([k[2] for k in khoi]),
        "nguoi_chuyen": np.concatenate([ten_theo_ho[ma] for ma in dict.fromkeys(k[0] for k in khoi)]),
        "ngan_hang_gui": np.where(np.concatenate([k[4] for k in khoi]), "Ngân hàng khác", NGAN_HANG),
        "loai": "ban_hang",
    })
    df = pd.concat([ban, pd.DataFrame(rec, columns=list(ban.columns))], ignore_index=True)
    df["thoi_gian"] = pd.to_datetime(df["thoi_gian"])
    return df.sort_values(["ho", "thoi_gian"], kind="stable").reset_index(drop=True)


def sinh_giao_dich(cfg: CauHinhDemo) -> pd.DataFrame:
    """Giao dịch đã xảy ra tới giờ mô phỏng (cắt từ bảng trọn ngày) + dàn dựng kịch bản demo của chị Lan:
    không có khoản 150.000 nào gần đây; khoản gần nhất là 120.000 đồng, 4 phút trước mốc demo
    (Streamlit: mốc 9:45 → khoản 120.000 lúc 9:41; kênh Zalo: mốc = lúc bắt đầu demo, giờ thật)."""
    cutoff = datetime.combine(cfg.hom_nay, cfg.gio_demo)
    df = giao_dich_ca_ngay(cfg.hom_nay)
    df = df[df["thoi_gian"] <= cutoff]
    d0 = datetime.combine(cfg.hom_nay, time(0))
    t = df["thoi_gian"]
    lan_hn = (df["ho"] == "lan") & (t >= d0) & (df["loai"] == "ban_hang")
    if cfg.moc_dan_dung is None:  # Streamlit: giờ mô phỏng cố định
        bo = lan_hn & (t >= cutoff - timedelta(minutes=5))  # 5 phút cuối chưa có khoản nào
        moc = d0 + timedelta(hours=9, minutes=45) if cutoff - d0 >= timedelta(hours=9, minutes=45) else None
        het = cutoff
    else:  # kênh Zalo: giờ thật, dàn dựng trong 1 giờ kể từ mốc
        bo = pd.Series(False, index=df.index)
        moc = cfg.moc_dan_dung if d0 <= cfg.moc_dan_dung <= cutoff else None
        het = moc + timedelta(hours=1) if moc else None
    them = None
    if moc is not None:
        bo |= lan_hn & (df["so_tien"] == 150_000) & (t > moc - timedelta(minutes=20)) & (t <= het)
        bo |= lan_hn & (t >= moc - timedelta(minutes=4)) & (t <= het)
        them = pd.DataFrame([dict(ho="lan", thoi_gian=moc - timedelta(minutes=4) + timedelta(seconds=12), so_tien=120_000,
                                  nguoi_chuyen=che_ten("NGUYEN THI HANH"), ngan_hang_gui="Ngân hàng khác", loai="ban_hang")])
    df = df[~bo]
    if them is not None:
        them["thoi_gian"] = pd.to_datetime(them["thoi_gian"]).astype(df["thoi_gian"].dtype)
        them["so_tien"] = them["so_tien"].astype(df["so_tien"].dtype)
        df = pd.concat([df, them], ignore_index=True).sort_values(["ho", "thoi_gian"], kind="stable")
    return df.reset_index(drop=True)


# ---------------- Dữ liệu tổng hợp cho phân cụm ----------------

def _dac_trung_tu_giao_dich(g: pd.DataFrame, hom_nay: date):
    ban = g[g["loai"] == "ban_hang"].copy()
    ban["ngay"] = ban["thoi_gian"].dt.date
    d0, d1 = ban["ngay"].min(), hom_nay
    so_ngay = (d1 - d0).days + 1
    gia_tb = ban["so_tien"].mean()
    so_khoan = len(ban) / so_ngay
    theo_ngay = ban.groupby("ngay")["so_tien"].sum()
    idx = pd.date_range(d0, d1).date
    theo_ngay = theo_ngay.reindex(idx, fill_value=0)
    wd = np.array([d.weekday() for d in idx])
    cuoi_tuan = theo_ngay[wd >= 5].mean() / max(theo_ngay[wd < 5].mean(), 1)
    # tiền vào bình quân mỗi ngày theo tháng (tháng đầu có thể chưa trọn nên dùng bình quân ngày)
    s_ngay = pd.Series(theo_ngay.values, index=pd.to_datetime(list(idx)))
    thang = s_ngay.groupby(s_ngay.index.to_period("M")).mean()
    thang = thang[thang.index < pd.Period(hom_nay, "M")]  # bỏ tháng hiện tại chưa trọn
    mua_vu = np.nan
    if len(thang) >= 12:
        t12 = thang.iloc[-12:]
        mua_vu = t12.max() / t12.mean()
    nhip = (thang / thang.mean()) if len(thang) else thang
    return dict(gia_tb=gia_tb, so_khoan_ngay=so_khoan, ty_le_cuoi_tuan=cuoi_tuan, mua_vu=mua_vu,
                so_thang=len(thang)), nhip


def sinh_ho_tong_hop(giao_dich: pd.DataFrame, hom_nay: date):
    """Trả (bảng đặc trưng 300 hộ, bảng nhịp tháng dài)."""
    rng = np.random.default_rng(7)
    thang_cuoi = pd.Period(hom_nay, "M") - 1
    cac_thang = pd.period_range(pd.Period("2025-01", "M"), thang_cuoi, freq="M")
    rows, nhip_rows = [], []
    kieu_ds = (["an_uong"] * 99) + (["tap_hoa"] * 99) + (["theo_mua"] * 99)
    for i, kieu in enumerate(kieu_ds):
        if kieu == "an_uong":
            gia = np.exp(rng.normal(np.log(42_000), 0.22)); sk = np.exp(rng.normal(np.log(68), 0.28)); ct = rng.normal(1.30, 0.08)
        elif kieu == "tap_hoa":
            gia = np.exp(rng.normal(np.log(120_000), 0.25)); sk = np.exp(rng.normal(np.log(52), 0.25)); ct = rng.normal(1.10, 0.06)
        else:
            gia = np.exp(rng.normal(np.log(650_000), 0.35)); sk = np.exp(rng.normal(np.log(10), 0.35)); ct = rng.normal(1.20, 0.10)
        base = np.array(NHIP_KIEU[kieu])
        series = np.array([base[p.month - 1] for p in cac_thang]) * rng.normal(1, 0.06 if kieu != "theo_mua" else 0.09, len(cac_thang))
        series = series / series.mean()
        mv = series[-12:].max() / series[-12:].mean()
        rows.append(dict(ma=f"H{i + 1:03d}", ten=f"Hộ tổng hợp {i + 1:03d}", kieu_sinh=kieu, gia_tb=gia,
                         so_khoan_ngay=sk, ty_le_cuoi_tuan=ct, mua_vu=mv, so_thang=len(cac_thang), ho_mau=False))
        for p, v in zip(cac_thang, series):
            nhip_rows.append(dict(ma=f"H{i + 1:03d}", thang=p.month, ky=str(p), nhip=v))
    for ma in ["lan", "tam", "hoa"]:
        dt, nhip = _dac_trung_tu_giao_dich(giao_dich[giao_dich["ho"] == ma], hom_nay)
        rows.append(dict(ma=ma, ten=HO_MAU[ma]["ten"] + " – " + HO_MAU[ma]["nghe"], kieu_sinh="ho_mau", ho_mau=True, **dt))
        for p, v in nhip.items():
            nhip_rows.append(dict(ma=ma, thang=p.month, ky=str(p), nhip=float(v)))
    return pd.DataFrame(rows), pd.DataFrame(nhip_rows)
