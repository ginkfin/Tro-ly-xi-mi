"""Các hàm NGHIỆP VỤ CHỈ ĐỌC. Mọi con số trong câu trả lời đều do các hàm này tính.
Không có hàm nào ghi dữ liệu hay chuyển tiền."""
import calendar
from datetime import date, datetime, time, timedelta

import pandas as pd

from am_lich import ngay_am_sap_toi
from du_lieu import KHOAN_VAY

LOAI_NOI_BO = {"giai_ngan", "tu_chuyen", "hoan_tien", "ca_nhan", "san_tmdt", "rut_vi", "nop_tm", "thu_no"}  # ca_nhan: chủ hộ đánh dấu tiền người nhà / cá nhân; san_tmdt: sàn TMĐT đã khấu trừ thuế thay (bên thứ ba); rut_vi: rút tiền ví về, chủ hộ đã báo tiền ví đó; thu_no: khách trả nợ mua chịu (doanh thu đã tính lúc bán chịu)
# Các nguồn chủ hộ TỰ GHI (sổ phía Xì Mi, so_xi_mi.py) và dấu của từng nguồn khi tính doanh thu:
#   tien_mat (+) tiền mặt bán hàng; vi (+) tiền bán qua ví điện tử; ban_chiu (+) bán chịu – doanh thu tính NGÀY BÁN dù chưa thu tiền
#   (Nghị định 68/2026 Điều 5 khoản 1); no_cu (+) khách trả khoản nợ ghi TRƯỚC khi dùng Xì Mi – lúc bán chưa tính nên khi khách trả mới
#   ghi, nhưng vào NGÀY BÁN (ngày ghi nợ, có thể năm trước – Điều 5 khoản 3); tra_hang (−) hàng bán bị trả lại (cùng điều, không tính doanh thu); anh_nh (+) tiền vào ngân hàng CHƯA nối với Xì Mi,
#   chủ hộ gửi ảnh lịch sử giao dịch và tự xác nhận. Mục cũ không có nguon = tiền mặt.
NGUON_GHI_TAY = ("tien_mat", "vi", "ban_chiu", "no_cu", "tra_hang", "anh_nh", "chi")  # chi: tiền chợ, chi phí chủ hộ ghi – KHÔNG vào doanh thu
DAU_NGUON = {"tien_mat": 1, "vi": 1, "ban_chiu": 1, "no_cu": 1, "tra_hang": -1, "anh_nh": 1, "chi": 0, "dau_ky": 0}


def nguon_cua(m):
    return m.get("nguon") or "tien_mat"


def cong_ghi_tay(ds):
    """Tổng từng nguồn tự ghi + phần cộng vào doanh thu (trả hàng là số trừ). Trả dict(tien_mat, so_tien_mat, tien_vi, so_tien_vi,
    ban_chiu, so_ban_chiu, tra_hang, so_tra_hang, anh_nh, so_anh_nh, doanh_thu)."""
    out = {}
    for ng, ten in (("tien_mat", "tien_mat"), ("vi", "tien_vi"), ("ban_chiu", "ban_chiu"), ("no_cu", "no_cu"), ("tra_hang", "tra_hang"),
                    ("anh_nh", "anh_nh"), ("chi", "chi")):
        x = [m for m in (ds or ()) if nguon_cua(m) == ng]
        out[ten] = sum(int(m["so_tien"]) for m in x)
        out["so_" + ten] = len(x)
    out["doanh_thu"] = out["tien_mat"] + out["tien_vi"] + out["ban_chiu"] + out["no_cu"] - out["tra_hang"] + out["anh_nh"]
    return out
THU = {2: "Thứ Hai", 3: "Thứ Ba", 4: "Thứ Tư", 5: "Thứ Năm", 6: "Thứ Sáu", 7: "Thứ Bảy", 8: "Chủ nhật"}


# ---------- định dạng ----------
def tien(x) -> str:
    return f"{int(round(x)):,}".replace(",", ".") + " đồng"


def so(x) -> str:
    return f"{int(x):,}".replace(",", ".")


def tien_lam_tron(x) -> str:
    if x >= 1_000_000_000:
        return "khoảng " + f"{x / 1e9:.2f}".replace(".", ",") + " tỷ đồng"
    if x >= 1_000_000:
        return "khoảng " + f"{x / 1e6:.1f}".replace(".", ",") + " triệu đồng"
    return "khoảng " + f"{round(x, -4):,.0f}".replace(",", ".") + " đồng"


def pt(ty_le) -> str:
    """0.095 -> "9,5"; 0.09 -> "9"; 0.005 -> "0,5" (phần trăm, dấu phẩy thập phân, bỏ ",0")."""
    s = f"{ty_le * 100:.1f}".replace(".", ",")
    return s[:-2] if s.endswith(",0") else s


def gio(t) -> str:
    return f"{t.hour} giờ {t.minute:02d}"


def ngay(d: date, co_thu=True) -> str:
    s = f"{d.day}/{d.month}/{d.year}"
    return (THU[d.isoweekday() + 1] + ", " + s) if co_thu else s


# ---------- khung thời gian ----------
def khung_thoi_gian(spec, now: datetime):
    spec = spec or {"kieu": "hom_nay"}
    k = spec.get("kieu", "hom_nay")
    d0 = datetime.combine(now.date(), time(0, 0))
    if k == "x_phut_truoc":  # chặn tham số bất thường từ mô hình (âm, quá lớn)
        p = min(max(abs(int(spec.get("so_phut") or 5)), 1), 24 * 60)
        return now - timedelta(minutes=p), now, f"{p} phút qua"
    if k == "x_gio_truoc":
        g = min(max(abs(int(spec.get("so_gio") or 1)), 1), 24)
        return now - timedelta(hours=g), now, f"{g} giờ qua"
    if k == "sang_nay":
        return d0, min(now, d0 + timedelta(hours=12)), "sáng nay"
    if k == "chieu_nay":
        return d0 + timedelta(hours=12), min(now, d0 + timedelta(hours=18)), "chiều nay"
    if k == "toi_nay":
        return d0 + timedelta(hours=18), now, "tối nay"
    if k == "tu_gio":
        g, p = min(max(int(spec.get("gio") or 0), 0), 23), min(max(int(spec.get("phut") or 0), 0), 59)
        return d0 + timedelta(hours=g, minutes=p), now, f"từ {g} giờ {p:02d}"
    if k == "hom_qua":
        hq = now.date() - timedelta(days=1)
        return d0 - timedelta(days=1), d0, f"hôm qua ({hq.day}/{hq.month})"
    if k == "hom_kia":
        hk = now.date() - timedelta(days=2)
        return d0 - timedelta(days=2), d0 - timedelta(days=1), f"hôm kia ({hk.day}/{hk.month})"
    return d0, now, "hôm nay"


# ---------- tra tiền vào ----------
def tra_tien_vao(gd: pd.DataFrame, now: datetime, so_tien=None, khung=None):
    a, b, mo_ta = khung_thoi_gian(khung or ({"kieu": "hom_nay"}), now)
    vao = gd[(gd["thoi_gian"] <= now)]
    trong = vao[(vao["thoi_gian"] >= a) & (vao["thoi_gian"] <= b)]
    if so_tien:
        khop = trong[trong["so_tien"] == int(so_tien)]
    else:
        khop = trong
    gan_nhat = vao.iloc[-1] if len(vao) else None
    return dict(
        mo_ta=mo_ta, so_tien=int(so_tien) if so_tien else None,
        so_khop=len(khop), tong_khop=int(khop["so_tien"].sum()),
        cac_khoan=[dict(gio=gio(r.thoi_gian), so_tien=int(r.so_tien), nguoi=r.nguoi_chuyen,
                        **({"ngan_hang": r.ngan_hang_nhan} if "ngan_hang_nhan" in khop.columns else {}))
                   for r in khop.tail(5).itertuples()][::-1],
        gan_nhat=None if gan_nhat is None else dict(gio=gio(gan_nhat.thoi_gian), so_tien=int(gan_nhat.so_tien),
                                                    **({"ngan_hang": gan_nhat.ngan_hang_nhan} if "ngan_hang_nhan" in vao.columns else {})),
    )


# ---------- tổng kết ----------
def _quy(d: date):
    return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def _ngay_vn(d: date, nam_nay: int):
    return f"{THU[d.isoweekday() + 1]} {d.day}/{d.month}" + ("" if d.year == nam_nay else f"/{d.year}")


def _ky(ky, now: datetime, ngay=None):
    """Trả (đầu kỳ, cuối kỳ, mô tả, đầu kỳ so sánh, cuối kỳ so sánh, mô tả kỳ so sánh). ky="ngay" cần ngay (date);
    ky="thang_cu_the" cần ngay = ngày bất kỳ trong tháng đó."""
    d = now.date()
    d0 = datetime.combine(d, time(0))
    if ky == "ngay" and isinstance(ngay, date) and ngay != d:
        a = datetime.combine(ngay, time(0))
        b = min(a + timedelta(days=1), now) if ngay <= d else a
        tr = ngay - timedelta(days=7)
        return (a, b, _ngay_vn(ngay, d.year), a - timedelta(days=7), b - timedelta(days=7),
                f"{THU[tr.isoweekday() + 1]} tuần trước, {tr.day}/{tr.month}")
    if ky == "ngay":
        ky = "hom_nay"
    if ky == "thang_cu_the" and isinstance(ngay, date):
        dau = ngay.replace(day=1)
        if dau == d.replace(day=1):
            ky = "thang_nay"
        else:
            sau = (dau + timedelta(days=32)).replace(day=1)
            dau2 = (dau - timedelta(days=1)).replace(day=1)
            nam = "" if dau.year == d.year else f"/{dau.year}"
            return (datetime.combine(dau, time(0)), min(datetime.combine(sau, time(0)), now), f"tháng {dau.month}{nam}",
                    datetime.combine(dau2, time(0)), datetime.combine(dau, time(0)), f"tháng {dau2.month}")
    if ky == "thang_cu_the":
        ky = "thang_nay"
    if ky in ("quy_nay", "quy_truoc"):
        # So sánh CÂN KỲ: quý so với CÙNG QUÝ năm trước (cùng mùa vụ, cùng độ dài) – không so quý với quý liền trước hay với cả năm.
        q = _quy(d)
        so_q = lambda x: (x.month - 1) // 3 + 1  # noqa: E731
        if ky == "quy_truoc":
            q2 = _quy(q - timedelta(days=1))
            q2_nt = q2.replace(year=q2.year - 1)
            return (datetime.combine(q2, time(0)), datetime.combine(q, time(0)), f"quý {so_q(q2)}/{q2.year}",
                    datetime.combine(q2_nt, time(0)), datetime.combine(q.replace(year=q.year - 1), time(0)),
                    f"quý {so_q(q2)}/{q2_nt.year}")
        q_nt = q.replace(year=q.year - 1)
        troi = now - datetime.combine(q, time(0))  # quý đang dở: so đúng số ngày đã qua của cùng quý năm trước
        return (datetime.combine(q, time(0)), now, f"quý {so_q(q)}/{q.year} (đến nay)",
                datetime.combine(q_nt, time(0)), datetime.combine(q_nt, time(0)) + troi,
                f"cùng kỳ quý {so_q(q)}/{q_nt.year}")
    if ky == "nam_truoc":
        return (datetime.combine(date(d.year - 1, 1, 1), time(0)), datetime.combine(date(d.year, 1, 1), time(0)),
                f"năm {d.year - 1}", datetime.combine(date(d.year - 2, 1, 1), time(0)),
                datetime.combine(date(d.year - 1, 1, 1), time(0)), f"năm {d.year - 2}")
    if ky in ("hom_nay", "sang_nay", "chieu_nay"):
        a, b, mt = khung_thoi_gian({"kieu": ky}, now)
        lech = timedelta(days=1)  # kỳ đang dở: so ĐÚNG khung giờ đó của hôm qua, không so với cả ngày hôm qua
        gio = lambda t: f"{t.hour}:{t.minute:02d}"  # noqa: E731
        return a, b, mt, a - lech, b - lech, f"cùng giờ hôm qua, từ {gio(a)} đến {gio(b)}"
    if ky == "hom_qua":
        hq = d - timedelta(days=1)
        return (d0 - timedelta(days=1), d0, f"hôm qua ({hq.day}/{hq.month})",
                d0 - timedelta(days=2), d0 - timedelta(days=1), "hôm kia")
    if ky == "hom_kia":
        hk = d - timedelta(days=2)
        return (d0 - timedelta(days=2), d0 - timedelta(days=1), f"hôm kia ({hk.day}/{hk.month})",
                d0 - timedelta(days=3), d0 - timedelta(days=2), "ngày trước đó")
    if ky == "tuan_nay":
        a = d0 - timedelta(days=d.weekday())
        return a, now, "tuần này", a - timedelta(days=7), now - timedelta(days=7), "cùng kỳ tuần trước"
    if ky == "tuan_truoc":
        a = d0 - timedelta(days=d.weekday() + 7)
        return a, a + timedelta(days=7), "tuần trước", a - timedelta(days=7), a, "tuần trước nữa"
    if ky == "thang_truoc":
        dau = (d.replace(day=1) - timedelta(days=1)).replace(day=1)
        a = datetime.combine(dau, time(0))
        b = datetime.combine(d.replace(day=1), time(0))
        dau2 = (dau - timedelta(days=1)).replace(day=1)
        return a, b, f"tháng {dau.month}", datetime.combine(dau2, time(0)), a, f"tháng {dau2.month}"
    if ky == "nam_nay":
        a = datetime.combine(date(d.year, 1, 1), time(0))
        try:
            now_ly = now.replace(year=d.year - 1)
        except ValueError:
            now_ly = now.replace(year=d.year - 1, day=28)
        return a, now, f"năm {d.year} (đến nay)", datetime.combine(date(d.year - 1, 1, 1), time(0)), now_ly, "cùng kỳ năm trước"
    # thang_nay (mặc định)
    a = datetime.combine(d.replace(day=1), time(0))
    thang_truoc = (d.replace(day=1) - timedelta(days=1))
    ngay_ss = min(d.day, calendar.monthrange(thang_truoc.year, thang_truoc.month)[1])
    a2 = datetime.combine(thang_truoc.replace(day=1), time(0))
    b2 = datetime.combine(thang_truoc.replace(day=ngay_ss), now.time())
    return a, now, f"tháng {d.month}", a2, b2, "cùng kỳ tháng trước"


TANG_2 = {"tuan_nay", "tuan_truoc", "thang_nay", "thang_truoc", "nam_nay", "thang_cu_the", "quy_nay", "quy_truoc", "nam_truoc"}


CHUYEN_TUI = {"rut_vi", "nop_tm"}  # xac_nhan: chủ hộ rút ví về / nộp tiền mặt vào, chưa trả lời – tiền đã bán từ trước


def la_chuyen_tui(gd):
    """Khoản chủ hộ chuyển tiền của mình từ túi này sang túi kia (rút ví về, nộp tiền mặt) mà chưa trả lời: tạm tính tiền hàng
    khi tính THUẾ, nhưng không phải một lần bán → không cộng vào "bán được", không báo như khoản khách trả."""
    return gd["xac_nhan"].isin(CHUYEN_TUI) if "xac_nhan" in gd else pd.Series(False, index=gd.index)


def ghi_tay_trong_ky(ghi_tay, a, b):
    """Các nguồn chủ hộ tự ghi có NGÀY nằm trong [a, b] (theo ngày): tiền mặt, tiền ví, bán chịu, trả hàng, ngân hàng chưa nối."""
    tu, den = a.date().isoformat(), b.date().isoformat()
    return cong_ghi_tay([m for m in (ghi_tay or ()) if tu <= str(m["ngay"]) <= den])


def du_lieu_tu(gd: pd.DataFrame):
    """Ngày đầu tiên tài khoản có giao dịch bán hàng (cô Hoa mới mở tài khoản 4 tháng)."""
    ban = gd[gd["loai"] == "ban_hang"]
    return ban["thoi_gian"].min().date() if len(ban) else None


def tong_ket(gd: pd.DataFrame, now: datetime, ky="hom_nay", ngay=None):
    a, b, mo_ta, a2, b2, mo_ta2 = _ky(ky, now, ngay)
    tang = 2 if ky in TANG_2 else 1
    if b <= a:  # hỏi "chiều nay" lúc 9 giờ sáng, hoặc một ngày chưa tới: kỳ hỏi chưa bắt đầu
        return dict(ky=ky, mo_ta=mo_ta, chua_toi=True, tong=0, so_khoan=0, mo_ta_ss=mo_ta2, tong_ss=0, chenh_pt=None,
                    gio_dong=None, gio_dong_den=None, so_khoan_loai_ra=0, tang=tang)
    tu = du_lieu_tu(gd)
    if tu and b.date() <= tu:  # cả kỳ nằm trước ngày tài khoản có dữ liệu
        return dict(ky=ky, mo_ta=mo_ta, chua_toi=False, chua_co_du_lieu=True, du_lieu_tu=ngay_ngan(tu), tong=0, so_khoan=0,
                    mo_ta_ss=mo_ta2, tong_ss=0, chenh_pt=None, gio_dong=None, gio_dong_den=None, so_khoan_loai_ra=0, tang=tang)
    # khoản chủ hộ RÚT TIỀN VÍ về mà chưa trả lời (xac_nhan "rut_vi"): tạm tính tiền hàng khi tính THUẾ, nhưng không phải lần bán
    # trong kỳ (tiền đã nằm trong ví) → không cộng vào "bán được"; tiền bán qua ví tính theo các lần chủ hộ báo.
    rut = la_chuyen_tui(gd)
    ban = gd[~gd["loai"].isin(LOAI_NOI_BO) & ~rut]
    k1 = ban[(ban["thoi_gian"] >= a) & (ban["thoi_gian"] < b + timedelta(seconds=1))]
    k2 = ban[(ban["thoi_gian"] >= a2) & (ban["thoi_gian"] < b2 + timedelta(seconds=1))]
    trong = (gd["thoi_gian"] >= a) & (gd["thoi_gian"] <= b)
    rut_ky = gd[trong & rut & (gd["xac_nhan"] == "rut_vi")] if "xac_nhan" in gd else gd[trong & rut]
    nop_ky = gd[trong & rut & (gd["xac_nhan"] == "nop_tm")] if "xac_nhan" in gd else gd[trong & rut]
    san_ky = gd[trong & (gd["loai"] == "san_tmdt")]  # tiền sàn trả về: vẫn là doanh thu năm, nhưng trả theo tuần → để riêng
    loai_ra = gd[trong & gd["loai"].isin(LOAI_NOI_BO - {"san_tmdt", "thu_no"})]
    thu_no_ky = gd[trong & (gd["loai"] == "thu_no")]  # khách trả nợ cũ: tiền có vào nhưng đã tính doanh thu lúc bán chịu
    gio_dong = None
    if len(k1):
        gio_dong = int(k1["thoi_gian"].dt.hour.value_counts().idxmax())
    t1, t2 = int(k1["so_tien"].sum()), int(k2["so_tien"].sum())
    thieu_ss = bool(tu and a2.date() < tu)  # kỳ so sánh có đoạn trước khi có dữ liệu → không so
    them = {}
    if "ngan_hang_nhan" in k1.columns:  # bên thứ ba gom nhiều ngân hàng: tách tổng theo ngân hàng nhận
        theo = k1.groupby("ngan_hang_nhan")["so_tien"].agg(["sum", "count"]).sort_values("sum", ascending=False)
        them["theo_ngan_hang"] = [dict(ngan_hang=str(k), tong=int(v["sum"]), so_khoan=int(v["count"])) for k, v in theo.iterrows()]
    return dict(**them, ky=ky, mo_ta=mo_ta, chua_toi=False, tong=t1, so_khoan=len(k1), mo_ta_ss=mo_ta2, tong_ss=t2,
                khoang=(a, b), khoang_ss=(a2, b2),
                chenh_pt=None if t2 == 0 or thieu_ss else round((t1 - t2) / t2 * 100),
                gio_dong=gio_dong, gio_dong_den=None if gio_dong is None else gio_dong + 1,
                so_khoan_loai_ra=len(loai_ra), co_ca_nhan=bool((loai_ra["loai"] == "ca_nhan").any()),
                co_san=bool(len(san_ky)), san_ky=dict(tong=int(san_ky["so_tien"].sum()), so=len(san_ky)),
                rut_vi_cho=dict(tong=int(rut_ky["so_tien"].sum()), so=len(rut_ky),
                                luc=[x.strftime("%H:%M") for x in rut_ky["thoi_gian"]]),
                nop_tm_cho=dict(tong=int(nop_ky["so_tien"].sum()), so=len(nop_ky),
                                luc=[x.strftime("%H:%M") for x in nop_ky["thoi_gian"]]), tang=tang,
                thu_no=dict(tong=int(thu_no_ky["so_tien"].sum()), so=len(thu_no_ky)),
                du_lieu_tu=ngay_ngan(tu) if tu and a.date() < tu else None)


def ngay_ngan(d: date):
    return f"{d.day}/{d.month}/{d.year}"


# ---------- khoản vay ----------
def _lich_tra(kv):
    gd = kv["ngay_giai_ngan"]
    lich = []
    du_no = kv["goc"]
    goc_ky = kv["goc"] / kv["so_ky"]
    truoc = gd
    for i in range(1, kv["so_ky"] + 1):
        y, m = gd.year + (gd.month - 1 + i) // 12, (gd.month - 1 + i) % 12 + 1
        han = date(y, m, min(kv["ngay_tra"], calendar.monthrange(y, m)[1]))
        han_thuc = han + timedelta(days=1) if han.isoweekday() == 7 else han  # Điều 4.3
        so_ngay = (han - truoc).days
        lai = du_no * kv["lai_suat"] * so_ngay / 365
        lich.append(dict(ky=i, han=han, han_thuc=han_thuc, goc=goc_ky, lai=lai, du_no_dau=du_no, so_ngay=so_ngay))
        du_no -= goc_ky
        truoc = han
    return lich


def thong_tin_vay(ma_ho, hom_nay: date, hoi="ky_tra_toi", so_ngay_tre=None):
    kv = KHOAN_VAY.get(ma_ho)
    if not kv:
        return dict(co_vay=False)
    lich = _lich_tra(kv)
    toi = next((k for k in lich if k["han_thuc"] >= hom_nay), None)
    da_tra = [k for k in lich if k["han_thuc"] < hom_nay]
    du_no = kv["goc"] - sum(k["goc"] for k in da_tra)
    kq = dict(co_vay=True, so_hd=kv["so_hd"], lai_suat=kv["lai_suat"], du_no=round(du_no),
              so_ky_con=len(lich) - len(da_tra), hoi=hoi)
    if toi:
        kq.update(ky_toi=dict(han=toi["han_thuc"], doi_ngay=toi["han_thuc"] != toi["han"], goc=round(toi["goc"]),
                              lai=round(toi["lai"]), tong=round(toi["goc"] + toi["lai"]), con_ngay=(toi["han_thuc"] - hom_nay).days))
    if hoi == "tre_han" and toi:
        n = int(so_ngay_tre or 10)
        phat_goc = toi["goc"] * kv["lai_suat"] * 1.5 * n / 365
        phat_lai = toi["lai"] * 0.10 * n / 365
        kq["tre"] = dict(so_ngay=n, phat_goc=round(phat_goc), phat_lai=round(phat_lai),
                         tong_phat=round(phat_goc) + round(phat_lai), anh_huong_cic=n >= 10,
                         mac_dinh=so_ngay_tre is None)
    if hoi == "tra_truoc_han":
        thang = (hom_nay.year - kv["ngay_giai_ngan"].year) * 12 + hom_nay.month - kv["ngay_giai_ngan"].month
        ty_le = 0.01 if thang < 12 else (0.005 if thang < 24 else 0.0)
        kq["tra_truoc"] = dict(thang_thu=thang + 1, ty_le=ty_le)
    return kq


# ---------- nhắc lịch ----------
GIO_BUOI = {"sang": 8, "trua": 12, "chieu": 15, "toi": 19}  # chỉ nói buổi, không nói giờ → giờ mặc định của buổi
GIO_NHAC_MAC_DINH = 8  # chỉ nói ngày (ngày mai, thứ Sáu…) → nhắc lúc 8 giờ sáng ngày đó
PHUT_NHAC_TOI_DA = 60 * 24 * 366  # "N phút/tiếng nữa" tối đa khoảng một năm


def tien_so_tang3(ma_ho, hom_nay: date):
    """Các số tiền của khoản vay chỉ được nói sau khi xác thực trong app (tầng 3): tin nhắc gửi lúc khác không được chứa."""
    r = thong_tin_vay(ma_ho, hom_nay, "tat_ca")
    if not r.get("co_vay"):
        return set()
    s = {r["du_no"]}
    if r.get("ky_toi"):
        s |= {r["ky_toi"]["goc"], r["ky_toi"]["lai"], r["ky_toi"]["tong"]}
    return {int(x) for x in s if x}


def mo_ta_luc(luc: datetime, now: datetime) -> str:
    """15:27 hôm nay (Thứ Ba, 15/12/2026) | 08:00 sáng mai (Thứ Tư, 16/12/2026) | 08:00, Thứ Sáu, 25/12/2026."""
    gio = f"{luc.hour:02d}:{luc.minute:02d}"
    d = luc.date()
    if d == now.date():
        return f"{gio} hôm nay ({ngay(d)})"
    if d == now.date() + timedelta(days=1):
        return f"{gio} ngày mai ({ngay(d)})"
    return f"{gio}, {ngay(d)}"


def _so_nguyen(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def giai_luc(ngay_spec, gio_spec, now: datetime, goi="chị"):
    """Đổi mốc ngày + mốc giờ của một lời nhắc ra thời điểm cụ thể.
    gio_spec: {"sau_phut": 5} | {"sau_gio": 2} | {"gio": 15, "phut": 30} (24 giờ) | {"buoi": "toi"} | None.
    Trả dict(luc, mo_ta) hoặc dict(loi, hoi_lai) – không bao giờ trả một mốc đã qua."""
    g = gio_spec if isinstance(gio_spec, dict) else {}
    sau_phut, sau_gio = _so_nguyen(g.get("sau_phut")), _so_nguyen(g.get("sau_gio"))
    if sau_phut or sau_gio:  # "5 phút nữa", "2 tiếng nữa": tính từ bây giờ, không cần ngày
        phut = (sau_phut or 0) + 60 * (sau_gio or 0)
        if not 1 <= phut <= PHUT_NHAC_TOI_DA:
            return dict(loi="khoảng thời gian không hợp lệ", hoi_lai=f"Dạ {goi} muốn em nhắc sau bao lâu nữa ạ?")
        luc = (now + timedelta(minutes=phut)).replace(microsecond=0)  # giữ cả giây: "5 phút nữa" là đúng 5 phút, không làm tròn xuống
        khoang = (f"{phut} phút nữa" if phut < 60 else
                  f"{phut // 60} tiếng{f' {phut % 60} phút' if phut % 60 else ''} nữa")
        return dict(luc=luc, mo_ta=f"{mo_ta_luc(luc, now)}, tức {khoang}")
    co_ngay = bool(ngay_spec)
    if co_ngay:
        d, mo_ta_ngay = giai_ngay(ngay_spec, now.date())
        if not d:
            return dict(loi="chưa rõ ngày nhắc", hoi_lai=f"Dạ {goi} muốn em nhắc vào ngày nào, mấy giờ ạ?")
    else:
        d, mo_ta_ngay = now.date(), None
    gio, phut = _so_nguyen(g.get("gio")), _so_nguyen(g.get("phut")) or 0
    buoi = g.get("buoi") if g.get("buoi") in GIO_BUOI else None
    if gio is None and buoi:
        gio = GIO_BUOI[buoi]
    if gio is None:
        if not co_ngay:
            return dict(loi="chưa rõ ngày giờ nhắc", hoi_lai=f"Dạ {goi} muốn em nhắc lúc nào ạ? (Ví dụ: 5 phút nữa, 3 giờ chiều nay, sáng mai)")
        if d == now.date():  # "hôm nay" mà không nói giờ: không tự đoán, hỏi lại
            return dict(loi="chưa rõ giờ nhắc trong hôm nay", hoi_lai=f"Dạ hôm nay {goi} muốn em nhắc lúc mấy giờ ạ?")
        gio = GIO_NHAC_MAC_DINH
    if not (0 <= gio <= 23 and 0 <= phut <= 59):
        return dict(loi="giờ không hợp lệ", hoi_lai=f"Dạ {goi} muốn em nhắc lúc mấy giờ ạ?")
    luc = datetime.combine(d, time(gio, phut))
    if luc <= now:
        if co_ngay:  # khách nói rõ ngày (hôm nay) mà giờ đó đã qua → hỏi lại, không dời ngày giùm
            return dict(loi="giờ nhắc đã qua", hoi_lai=f"Dạ {gio:02d}:{phut:02d} hôm nay đã qua rồi, {goi} muốn em nhắc lúc nào ạ?")
        luc += timedelta(days=1)  # chỉ nói giờ ("lúc 8 giờ") mà giờ đó đã qua → hiểu là ngày mai
    mo_ta = mo_ta_luc(luc, now)
    if mo_ta_ngay and "âm lịch" in mo_ta_ngay:
        mo_ta = f"{luc.hour:02d}:{luc.minute:02d}, {mo_ta_ngay}"
    return dict(luc=luc, mo_ta=mo_ta)


def giai_ngay(spec, hom_nay: date):
    """spec: {"kieu":"thu","thu":6} | {"kieu":"tuong_doi","so_ngay":1} | {"kieu":"duong","ngay":5,"thang":1}
    | {"kieu":"am","ngay":23,"thang":12}. Trả (date, mô tả)."""
    if not spec:
        return None, None
    k = spec.get("kieu")
    if k == "thu":
        t = int(spec.get("thu") or 0)
        if not 2 <= t <= 8:
            return None, None
        iso = t - 1  # Thứ Hai=1 ... Chủ nhật=7
        delta = (iso - hom_nay.isoweekday()) % 7
        delta = delta or 7
        d = hom_nay + timedelta(days=delta)
        return d, f"{THU[t]} ({d.day}/{d.month})"
    if k == "tuong_doi":
        n = int(spec.get("so_ngay") or 0)
        d = hom_nay + timedelta(days=n)
        return d, ngay(d)
    if k == "duong":
        dd = int(spec.get("ngay") or 0)
        if spec.get("thang"):  # có tháng: năm nay, chưa qua thì năm sau
            mm = int(spec["thang"])
            ung_vien = [(hom_nay.year, mm), (hom_nay.year + 1, mm)]
        else:  # "ngày 5" không kèm tháng: tháng này, đã qua thì tháng sau (không phải năm sau)
            sau = hom_nay.replace(day=1) + timedelta(days=32)
            ung_vien = [(hom_nay.year, hom_nay.month), (sau.year, sau.month)]
        for y, mm in ung_vien:
            try:
                d = date(y, mm, dd)
            except ValueError:
                continue
            if d >= hom_nay:
                return d, ngay(d)
        return None, None
    if k == "am":
        dd = int(spec.get("ngay") or 0)
        mm = spec.get("thang")
        mm = int(mm) if mm else None
        if not 1 <= dd <= 30:
            return None, None
        d = ngay_am_sap_toi(dd, mm, hom_nay)
        if not d:
            return None, None
        ten_thang = {1: "Giêng", 11: "Mười Một", 12: "Chạp"}.get(mm, str(mm)) if mm else None
        am = (f"{'mùng ' if dd <= 10 else ''}{dd} tháng {ten_thang} âm lịch" if mm else f"{'mùng ' if dd <= 10 else ''}{dd} âm lịch")
        if dd == 15 and not mm:
            am = "rằm (15 âm lịch)"
        return d, f"{am}, tức {ngay(d)}"
    return None, None
