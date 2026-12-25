"""DÒNG TIỀN, KHÁCH QUEN, MÙA TẾT, SỔ NỢ KHÁCH – nhu cầu thật của hộ kinh doanh ngoài "tiền vào chưa".

- dong_tien: tiền bán hàng vào, tiền ra theo loại (nhập hàng/trả mối, mặt bằng, điện, nước, lãi vay = CHI PHÍ; trả gốc vay,
  rút tiền mặt, chuyển sang tài khoản cá nhân = tiền ra nhưng KHÔNG phải chi phí) và "thu − chi phí qua tài khoản".
  Không gọi đó là lợi nhuận: ngân hàng không thấy tiền mặt, hàng tồn, chi phí trả tiền mặt.
- khach_quen: ai chuyển khoản nhiều nhất, bao nhiêu khách quay lại, phần tiền đến từ khách quay lại.
- mua_tet: giáp Tết năm ngoái bán thế nào so với ngày thường → chuẩn bị hàng Tết năm nay.
- Sổ nợ khách (khách nợ chủ hộ – "ghi sổ"): chỉ ghi/gạch khi chủ hộ xác nhận; KHÔNG phải giao dịch tiền.
Tất cả số liệu là giả lập; các hàm đọc dữ liệu chỉ đọc.
"""
import re
import uuid
from datetime import date, datetime, time, timedelta

import pandas as pd

import nghiep_vu as nv
import so_lieu_ngan_hang as sl
from am_lich import am_sang_duong
from an_toan import bo_dau

SO_NGAY_DONG_TIEN = sl.SO_NGAY_SO_DU  # tiền ra chỉ có trong 60 ngày gần nhất (giống sao kê trong app)


def _f(nhieu_ngay):
    return nv.tien_lam_tron if nhieu_ngay else nv.tien


# ------------------------------------------------------------------ dòng tiền
def dong_tien(ma, gd_tat_ca: pd.DataFrame, now: datetime, ky="thang_nay", ngay=None, loai_chi=None):
    """Thu − chi qua tài khoản trong một kỳ. gd_tat_ca: giao dịch tiền vào (đã cắt tới `now`) của mọi hộ hoặc riêng hộ `ma`."""
    a, b, mo_ta, *_ = nv._ky(ky, now, ngay)
    nhieu_ngay = ky in nv.TANG_2
    f = _f(nhieu_ngay)
    if b <= a:
        return dict(chua_toi=True, ky=mo_ta)
    if a < datetime.combine(now.date() - timedelta(days=SO_NGAY_DONG_TIEN), time(0)):
        return dict(ngoai_khoang=True, ky=mo_ta, ghi_chu=f"Em chỉ tổng hợp được tiền ra trong {SO_NGAY_DONG_TIEN} ngày gần nhất "
                                                       "(như sao kê trong app). Tiền vào thì xem được lâu hơn.")
    g = gd_tat_ca[gd_tat_ca["ho"] == ma]
    s = sl.so_lieu(ma, now, None, g)
    trong = [x for x in s["giao_dich"] if a <= x["thoi_gian"] < b + timedelta(seconds=1)]
    # thu = tiền bán hàng vào tài khoản: gồm tiền sàn TMĐT trả về (tiền bán online); không gồm khoản rút ví về chưa hỏi (tiền đã
    # nằm trong ví, không phải khoản bán mới) và các khoản nội bộ (tự chuyển, giải ngân, hoàn tiền, tiền cá nhân)
    ban = g[~g["loai"].isin(nv.LOAI_NOI_BO - {"san_tmdt", "thu_no"}) & ~nv.la_chuyen_tui(g)]  # thu − chi theo TIỀN: khách trả nợ là tiền vào thật
    ban = ban[(ban["thoi_gian"] >= a) & (ban["thoi_gian"] < b + timedelta(seconds=1))]
    thu = int(ban["so_tien"].sum())
    cong = {}
    for x in trong:
        if x["so_tien"] >= 0:
            continue
        if x.get("loai_chi") == "tra_no":
            for k, v in (("goc_vay", x["goc"]), ("lai_vay", x["lai"])):
                c = cong.setdefault(k, [0, 0])
                c[0] += v
                c[1] += 1
            continue
        c = cong.setdefault(x.get("loai_chi") or "khac", [0, 0])
        c[0] += -x["so_tien"]
        c[1] += 1
    chi_phi = sum(v[0] for k, v in cong.items() if k in sl.CHI_PHI)
    khong_phai = sum(v[0] for k, v in cong.items() if k not in sl.CHI_PHI)

    def dong(k):
        return dict(loai=sl.TEN_LOAI_CHI.get(k, "Khác"), so_lan=cong[k][1], tong_hien_thi=f(cong[k][0]), _tong=cong[k][0])
    cp = sorted((dong(k) for k in cong if k in sl.CHI_PHI), key=lambda x: -x["_tong"])
    kp = sorted((dong(k) for k in cong if k not in sl.CHI_PHI), key=lambda x: -x["_tong"])
    out = dict(ky=mo_ta, tien_ban_hang_vao_hien_thi=f(thu), so_khoan_vao=len(ban),
               chi_phi_kinh_doanh_hien_thi=f(chi_phi), cac_khoan_chi_phi=cp,
               chenh_lech_thu_tru_chi_phi_hien_thi=("âm " if thu < chi_phi else "") + f(abs(thu - chi_phi)),
               tien_ra_khong_phai_chi_phi=kp, tong_tien_ra_khong_phai_chi_phi_hien_thi=f(khong_phai) if kp else None,
               _thu=thu, _chi_phi=chi_phi, _am=thu < chi_phi, lam_tron=nhieu_ngay,
               ghi_chu="Đây là thu − chi QUA TÀI KHOẢN, không phải lợi nhuận: chưa gồm tiền mặt, hàng còn tồn, chi phí trả bằng "
                       "tiền mặt, công của chủ hộ. Trả gốc vay, rút tiền mặt, chuyển sang tài khoản cá nhân không tính là chi phí.")
    if loai_chi:
        k = _loai_chi(loai_chi)
        out["loai_hoi"] = sl.TEN_LOAI_CHI.get(k, loai_chi)
        out["loai_hoi_tong_hien_thi"] = f(cong[k][0]) if k in cong else None
        out["loai_hoi_so_lan"] = cong[k][1] if k in cong else 0
        out["loai_hoi_cac_lan"] = [dict(luc=f"{x['thoi_gian'].day}/{x['thoi_gian'].month} {nv.gio(x['thoi_gian'])}",
                                        so_tien_hien_thi=nv.tien(-x["so_tien"] if k not in ("goc_vay", "lai_vay") else x[k[:3]]),
                                        noi_dung=x["mo_ta"])
                                   for x in trong if x["so_tien"] < 0 and (x.get("loai_chi") == k or
                                                                           (k in ("goc_vay", "lai_vay") and x.get("loai_chi") == "tra_no"))][-5:]
    return out


TU_LOAI_CHI = [("nhap_hang", r"moi|nhap|hang|thit|rau|bun|dai ly|vai|nguyen lieu"), ("mat_bang", r"mat bang|thue (sap|quan|nha|cho)|sap cho|tien sap"),
               ("dien", r"dien"), ("nuoc", r"nuoc"), ("lai_vay", r"lai vay|tien lai"), ("goc_vay", r"goc|tra no|tra vay"),
               ("rut_tien_mat", r"rut"), ("chuyen_ca_nhan", r"ca nhan")]


def _loai_chi(x):
    if x in sl.TEN_LOAI_CHI:
        return x
    t = bo_dau(str(x))
    for k, p in TU_LOAI_CHI:
        if re.search(p, t):
            return k
    return "khac"


def cong_khai(r):
    """Bỏ các trường nội bộ (bắt đầu bằng _) trước khi đưa cho mô hình / ghi vết."""
    if isinstance(r, dict):
        return {k: cong_khai(v) for k, v in r.items() if not str(k).startswith("_")}
    if isinstance(r, list):
        return [cong_khai(x) for x in r]
    return r


# ------------------------------------------------------------------ khách quen
def khach_quen(gd_ho: pd.DataFrame, now: datetime, ky="thang_nay", ngay=None):
    a, b, mo_ta, *_ = nv._ky(ky, now, ngay)
    if b <= a:
        return dict(chua_toi=True, ky=mo_ta)
    nhieu_ngay = ky in nv.TANG_2 or (b - a) > timedelta(days=1)
    f = _f(nhieu_ngay)
    ban = gd_ho[(gd_ho["loai"] == "ban_hang") & (gd_ho["thoi_gian"] >= a) & (gd_ho["thoi_gian"] < b + timedelta(seconds=1))]
    if not len(ban):
        return dict(ky=mo_ta, so_nguoi_chuyen=0)
    nhom = ban.groupby("nguoi_chuyen")["so_tien"].agg(["count", "sum"]).sort_values(["sum", "count"], ascending=False)
    quay_lai = nhom[nhom["count"] >= 2]
    tong = int(ban["so_tien"].sum())
    ty_le = round(quay_lai["sum"].sum() / tong * 100) if tong else 0
    return dict(ky=mo_ta, so_nguoi_chuyen=len(nhom), so_khach_quay_lai=len(quay_lai),
                phan_tram_tien_tu_khach_quay_lai=ty_le,
                khach_chuyen_nhieu_nhat=[dict(ten_da_che=t.replace("*", "•"), so_lan=int(r["count"]), tong_hien_thi=f(int(r["sum"])))
                                         for t, r in nhom.head(5).iterrows()],
                ghi_chu="Tên người chuyển đã che (như trong sao kê). Khách quay lại = chuyển khoản từ 2 lần trở lên trong kỳ; "
                        "khách trả tiền mặt hoặc dùng tài khoản người nhà thì em không thấy.")


# ------------------------------------------------------------------ mùa Tết
def tet_gan_nhat(d: date):
    """(Tết vừa qua, Tết sắp tới) so với ngày d."""
    t_nay = am_sang_duong(1, 1, d.year)
    if t_nay > d:
        return am_sang_duong(1, 1, d.year - 1), t_nay
    return t_nay, am_sang_duong(1, 1, d.year + 1)


def mua_tet(gd_ho: pd.DataFrame, now: datetime, so_ngay_giap_tet=20):
    """Giáp Tết vừa rồi (20 ngày trước mùng 1 của Tết gần nhất đã qua) so với 30 ngày bình thường trước đó; Tết sắp tới."""
    truoc, sau = tet_gan_nhat(now.date())
    a = truoc - timedelta(days=so_ngay_giap_tet)
    a0 = a - timedelta(days=30)
    out = dict(tet_vua_qua=nv.ngay_ngan(truoc), tet_sap_toi=nv.ngay_ngan(sau), con_ngay_toi_tet=(sau - now.date()).days)
    tu = nv.du_lieu_tu(gd_ho)
    if not tu or tu > a0:
        return dict(out, co_du_lieu=False, du_lieu_tu=nv.ngay_ngan(tu) if tu else None,
                    ghi_chu="Tài khoản chưa có dữ liệu mùa Tết vừa rồi nên em chưa so được.")
    ban = gd_ho[gd_ho["loai"] == "ban_hang"]
    ngay = ban.groupby(ban["thoi_gian"].dt.date)["so_tien"].agg(["sum", "count"])

    def doan(x, y):
        ds = [x + timedelta(days=i) for i in range((y - x).days)]
        return ngay.reindex(ds, fill_value=0)
    gt, th = doan(a, truoc), doan(a0, a)
    tb_gt, tb_th = int(gt["sum"].mean()), int(th["sum"].mean())
    cao = gt["sum"].idxmax()
    return dict(out, co_du_lieu=True, giap_tet=f"{nv.ngay_ngan(a)} – {nv.ngay_ngan(truoc - timedelta(days=1))}",
                so_ngay=len(gt), tong_giap_tet_hien_thi=nv.tien_lam_tron(int(gt["sum"].sum())), so_khoan=int(gt["count"].sum()),
                trung_binh_ngay_giap_tet_hien_thi=nv.tien_lam_tron(tb_gt),
                trung_binh_ngay_thuong_truoc_do_hien_thi=nv.tien_lam_tron(tb_th),
                tang_phan_tram=round((tb_gt - tb_th) / tb_th * 100) if tb_th else None,
                ngay_ban_nhieu_nhat=f"{cao.day}/{cao.month}/{cao.year}", ngay_ban_nhieu_nhat_hien_thi=nv.tien_lam_tron(int(gt.loc[cao, "sum"])),
                ghi_chu="Tiền vào tài khoản (không gồm tiền mặt). Ngày thường = 30 ngày ngay trước giai đoạn giáp Tết.")


# ------------------------------------------------------------------ sổ nợ khách
HO_GOI = r"(chị|chi|anh|cô|co|chú|chu|bác|bac|bà|ba|ông|ong|dì|di|thím|thim|cậu|cau|mợ|mo|o|em|con bé|thằng)"
TU_DUNG = {"no", "tra", "con", "da", "moi", "vua", "chua", "thieu", "mua", "lay", "ghi", "gach", "roi", "het", "bao", "nhieu", "ay",
           "do", "nay", "kia", "nha", "nhe", "a", "oi", "voi", "va", "hang", "o", "cua", "giup", "gium", "dum", "em", "tui", "toi"}


# Sổ nợ mẫu nạp MỘT lần cho hộ chưa có sổ (giả lập). Số tiền chọn khác giá bán thường gặp để gợi ý "có phải X trả" ít trùng nhầm;
# trình diễn tình huống người nợ chuyển trả bằng lệnh /trano (bot giả lập một khoản vào đúng số nợ).
SO_NO_MAU = {
    "lan": [("chị Sáu", 135_000, "cà phê kế bên lấy bún 3 phần"), ("anh Bảy", 240_000, "đặt bún mang về"),
            ("cô Út", 85_000, "ăn ghi sổ")],
    "tam": [("cô Năm", 320_000, "gạo, dầu ăn"), ("chú Tư", 1_250_000, "lấy sỉ nước ngọt cho quán"), ("chị Mai", 96_000, "mì gói")],
    "hoa": [("chị Thu", 2_400_000, "tiệm may lấy vải trước"), ("cô Hai", 650_000, "vải áo dài")],
}


def so_no_mau(ma, now: datetime):
    """Sổ nợ mẫu của hộ: nợ ghi TRƯỚC khi dùng Xì Mi nên doanh thu của các lần bán chịu này chưa nằm trong sổ Xì Mi
    (chua_tinh = cả khoản) → khi khách trả, Xì Mi tính doanh thu vào NGÀY BÁN (ngày ghi nợ), không phải ngày trả."""
    ds = []
    for i, (ten, so_tien, ghi_chu) in enumerate(SO_NO_MAU.get(ma, [])):
        luc = now - timedelta(days=3 + 2 * i)
        ds.append(dict(id=f"mau{i}", ten=ten, con_lai=so_tien, ngay_ghi=luc.strftime("%d/%m/%Y"), ghi_chu=ghi_chu, chua_tinh=so_tien,
                       lich_su=[dict(luc=luc.strftime("%d/%m %H:%M"), them=so_tien, ghi_chu=ghi_chu)]))
    return ds


def chuan_ten(ten):
    return re.sub(r"\s+", " ", bo_dau(str(ten or "")).strip())


def doc_ten_nguoi(cau):
    """'chị Ba nợ 200 ngàn' → 'chị Ba'; 'ghi nợ anh tư bán bánh mì 150k' → 'anh Tư'. Không thấy → None."""
    tu = cau.split()
    goi = {"chị", "chi", "anh", "cô", "co", "chú", "chu", "bác", "bac", "bà", "ba", "ông", "ong", "dì", "di", "thím", "thim",
           "cậu", "cau", "mợ", "mo", "o"}
    for i, w in enumerate(tu[:-1]):
        w0 = w.strip(",.?!:").lower()
        if w0 not in goi:
            continue
        ten = tu[i + 1].strip(",.?!:")
        if not ten or chuan_ten(ten) in TU_DUNG or any(c.isdigit() for c in ten):
            continue
        if w0 in ("ba", "co", "di", "mo", "o") and i > 0 and chuan_ten(tu[i - 1]) in ("con", "no", "tra"):
            continue  # "còn ba trăm", "nợ có…": không phải cách gọi người
        return f"{w0} {ten[:1].upper()}{ten[1:].lower()}"
    return None


def tim_no(ds, ten):
    k = chuan_ten(ten)
    for x in ds:
        if x["con_lai"] > 0 and (chuan_ten(x["ten"]) == k or chuan_ten(x["ten"]).split()[-1:] == k.split()[-1:] and len(k.split()) == 1):
            return x
    return None


def ghi_no(ds, ten, so_tien, now: datetime, ghi_chu=None, chua_tinh=0, ngay_ban=None):
    """Thêm (hoặc cộng dồn) một khoản khách nợ. chua_tinh: phần doanh thu CHƯA cộng vào sổ Xì Mi (bán từ năm trước không nhớ
    ngày → 0, vì doanh thu thuộc năm trước; bán năm nay đã ghi doanh thu ngày bán → 0). Trả (bản ghi, đã có từ trước?)."""
    x = tim_no(ds, ten)
    muc = dict(luc=now.strftime("%d/%m %H:%M"), them=int(so_tien), ghi_chu=ghi_chu, **({"ngay_ban": ngay_ban} if ngay_ban else {}))
    if x:
        x["chua_tinh"] = globals()["chua_tinh"](x) + int(chua_tinh)  # đọc trước khi cộng nợ (khoản cũ thiếu trường = còn nợ)
        x["con_lai"] += int(so_tien)
        x["lich_su"].append(muc)
        return x, True
    x = dict(id=uuid.uuid4().hex[:6], ten=ten, con_lai=int(so_tien), ngay_ghi=now.strftime("%d/%m/%Y"), ghi_chu=ghi_chu,
             chua_tinh=int(chua_tinh), lich_su=[muc])
    ds.append(x)
    return x, False


def chua_tinh(x):
    """Phần của khoản nợ x mà doanh thu CHƯA nằm trong sổ Xì Mi. Khoản nợ ghi trước bản 24/12/2026 (chưa có trường chua_tinh):
    lúc đó ghi nợ chưa cộng doanh thu → coi cả số còn nợ là chưa tính."""
    v = x.get("chua_tinh")
    return int(x["con_lai"]) if v is None else int(v)


def tra_no(ds, ten, so_tien=None, now: datetime | None = None):
    """Gạch nợ (so_tien=None: trả hết). Phần của khoản nợ mà doanh thu chưa tính (nợ cũ ghi trước khi dùng Xì Mi) được tính khi
    khách trả – vào NGÀY BÁN (ngay_ban_no_cu), số tiền ghi ở lich_su[-1]["tinh_khi_tra"]. Trả (bản ghi, số đã gạch) hoặc (None, 0)."""
    x = tim_no(ds, ten)
    if not x:
        return None, 0
    gach = x["con_lai"] if not so_tien else min(int(so_tien), x["con_lai"])
    ct_ = chua_tinh(x)
    x["con_lai"] -= gach
    tinh = min(gach, ct_)
    x["chua_tinh"] = ct_ - tinh
    x["lich_su"].append(dict(luc=(now or datetime.now()).strftime("%d/%m %H:%M"), tra=gach, tinh_khi_tra=tinh))
    return x, gach


def ngay_ban_no_cu(x, now: datetime):
    """Ngày bán của phần doanh thu CHƯA tính trong khoản nợ x (nợ cũ ghi trước khi dùng Xì Mi). Nghị định 68/2026/NĐ-CP Điều 5
    khoản 1, khoản 3: doanh thu tính lúc giao hàng / xong dịch vụ, không phân biệt đã thu tiền hay chưa → khoản khách trả hôm nay
    là doanh thu của NGÀY BÁN, có thể của năm trước. Ngày bán Xì Mi biết: ngay_ban sớm nhất trong các lần ghi nợ, không có thì ngày
    khoản nợ được ghi vào sổ (ngay_ghi); không đọc được thì hôm nay."""
    ds = []
    for m in x.get("lich_su") or []:
        if m.get("them") and m.get("ngay_ban"):
            try:
                ds.append(date.fromisoformat(str(m["ngay_ban"])[:10]))
            except ValueError:
                pass
    if ds:
        return min(ds)
    try:
        return datetime.strptime(str(x.get("ngay_ghi") or ""), "%d/%m/%Y").date()
    except ValueError:
        return now.date()


def cau_no_cu(so_tien, ngay: date, now: datetime, g):
    """Câu báo khi khách trả nợ cũ (lúc bán chưa tính doanh thu): tính vào ngày bán, nói rõ nếu là doanh thu năm khác."""
    s = (f"Khoản nợ này ghi từ trước khi {g} dùng em nên lúc bán chưa tính doanh thu: em cộng **{nv.tien(so_tien)}** vào doanh thu "
         f"**ngày bán {ngay:%d/%m/%Y}** (ngày ghi nợ) – doanh thu tính lúc bán, không phải lúc thu tiền (Nghị định 68/2026 Điều 5).")
    if ngay.year != now.year:
        s += f" Bán năm {ngay.year} nên đây là doanh thu năm {ngay.year}, **không** cộng vào doanh thu năm {now.year}."
    return s


def bot_no(ds, ten, so_tien, now: datetime, giam_chua_tinh=0, ly_do="ghi_nham"):
    """Bớt nợ KHÔNG phải vì khách trả tiền: chủ hộ ghi nhầm, hoặc khách trả lại hàng nên bớt vào nợ. giam_chua_tinh: phần bớt nằm
    trong doanh thu chưa tính (không tính nữa). Trả (bản ghi, số đã bớt) hoặc (None, 0)."""
    x = tim_no(ds, ten)
    if not x:
        return None, 0
    ct_ = chua_tinh(x)
    bot = min(int(so_tien), x["con_lai"])
    x["con_lai"] -= bot
    giam = min(int(giam_chua_tinh), bot, ct_)
    x["chua_tinh"] = ct_ - giam
    x["lich_su"].append(dict(luc=now.strftime("%d/%m %H:%M"), bot=bot, ly_do=ly_do))
    return x, bot


def luc_ghi_cuoi(x, now: datetime):
    """Lúc chủ hộ ghi lần nợ GẦN NHẤT của khoản nợ x (lich_su "dd/mm HH:MM", năm suy từ now). Khoản tiền vào TRƯỚC lúc đó không thể
    là tiền trả cho lần nợ đó. Không đọc được → None."""
    for m in reversed(x.get("lich_su") or []):
        if m.get("them"):
            try:
                t = datetime.strptime(f"{m['luc']} {now.year}", "%d/%m %H:%M %Y")
            except (ValueError, KeyError):
                return None
            return t.replace(year=now.year - 1) if t > now + timedelta(days=1) else t
    return None


def khop_ghi_chu_no(noi_dung, ds):
    """Nội dung chuyển khoản có "TRA NO <tên>" (mã QR đòi nợ của Xì Mi điền sẵn) → người nợ trong sổ, không thì None."""
    t = " " + re.sub(r"[^a-z0-9]+", " ", bo_dau(str(noi_dung or "")).lower()) + " "
    if " tra no " not in t:
        return None
    for x in ds:
        if x["con_lai"] > 0 and f" {chuan_ten(x['ten']).lower()} " in t:
            return x
    return None


def xem_no(ds, gd_ho: pd.DataFrame | None = None, now: datetime | None = None):
    con = [x for x in ds if x["con_lai"] > 0]
    out = dict(so_nguoi_con_no=len(con), tong_con_no_hien_thi=nv.tien(sum(x["con_lai"] for x in con)),
               danh_sach=[dict(ten=x["ten"], con_no_hien_thi=nv.tien(x["con_lai"]), tu_ngay=x["ngay_ghi"]) for x in
                          sorted(con, key=lambda x: -x["con_lai"])])
    if gd_ho is not None and now is not None:
        out["co_the_da_tra"] = khop_tra_no(ds, gd_ho, now)
    return out


def so_tien_pho_bien(gd_ho: pd.DataFrame, now: datetime, so_ngay=7, so_lan=3):
    """Các số tiền khách hay chuyển (vd tô bún 120 ngàn): trùng số nợ cũng KHÔNG gợi ý, vì gần như chắc là khách mua hàng."""
    b = gd_ho[(gd_ho["loai"] == "ban_hang") & (gd_ho["thoi_gian"] > now - timedelta(days=so_ngay)) & (gd_ho["thoi_gian"] <= now)]
    vc = b["so_tien"].value_counts()
    return set(int(x) for x in vc[vc >= so_lan].index)


def khop_tra_no(ds, gd_ho: pd.DataFrame, now: datetime, so_gio=24):
    """Khoản tiền vào trong 24 giờ qua đúng bằng số một người còn nợ → gợi ý hỏi chủ hộ có phải người đó trả không
    (tên người chuyển có thể là người nhà nên KHÔNG tự gạch). Bỏ qua số tiền khách hay chuyển."""
    pho_bien = so_tien_pho_bien(gd_ho, now)
    con = {x["con_lai"]: x for x in ds if x["con_lai"] > 0 and x["con_lai"] not in pho_bien}
    if not any(x["con_lai"] > 0 for x in ds):
        return []
    v = gd_ho[(gd_ho["loai"] == "ban_hang") & (gd_ho["thoi_gian"] > now - timedelta(hours=so_gio)) & (gd_ho["thoi_gian"] <= now)]
    out = []
    for r in v.itertuples():
        x = khop_ghi_chu_no(getattr(r, "noi_dung", ""), ds) or con.get(int(r.so_tien))
        if x and all(o["ten"] != x["ten"] for o in out):
            out.append(dict(ten=x["ten"], so_tien_hien_thi=nv.tien(int(r.so_tien)), luc=nv.gio(r.thoi_gian),
                            ngay=f"{r.thoi_gian.day}/{r.thoi_gian.month}", nguoi_chuyen_da_che=str(r.nguoi_chuyen).replace("*", "•"),
                            so_tien=int(r.so_tien), ma_gd=str(getattr(r, "ma_gd", "") or ""),
                            ma_nh=str(getattr(r, "ma_nh", "") or "")))
    return out
