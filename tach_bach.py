"""TÁCH BẠCH TIỀN HÀNG – khoản nào là doanh thu, khoản nào không (chế độ bên thứ ba, nhiều ngân hàng).

Vì sao: từ 2026 hộ kinh doanh phải báo cơ quan thuế mọi tài khoản nhận tiền bán hàng, và tiền vào các tài khoản đó được dùng
làm dữ liệu xác định doanh thu, trừ khi người nộp thuế chứng minh được là giao dịch cá nhân. Tiền người nhà, tiền tự chuyển,
tiền giải ngân lọt vào tài khoản kinh doanh → dễ bị tính nhầm là doanh thu.

Cách làm (3 tầng, không đoán):
- Tầng 1 – chỉ cần Open API Thông tư 64: MẶC ĐỊNH mọi khoản vào là tiền hàng (như cơ quan thuế). Chỉ loại ra khi có lý do:
  tự chuyển / giải ngân / hoàn tiền (quy tắc), hoặc chủ hộ đánh dấu tiền cá nhân (bot nhớ người đó).
- Tầng 2 – mã QR quầy có ghi chú in sẵn "TIEN HANG" (mọi ngân hàng, miễn phí): khoản có ghi chú đó → tiền hàng theo mã QR.
- Tầng 3 – ngân hàng có tài khoản định danh: khoản vào qua số phụ "tiền hàng" là tiền hàng CHẮC CHẮN (ngân hàng ghi).
- Ví điện tử: tiền khách trả vào VÍ của chủ hộ ngân hàng không thấy → chủ hộ báo ("tiền momo hôm nay 800k"), cộng vào doanh thu
  một lần. Khi chủ hộ rút ví về ngân hàng, bot luôn hỏi (mọi số tiền): đã báo → không cộng lại; chưa báo → tiền hàng; tiền riêng.
Bot chỉ HỎI những khoản chưa rõ (không có dấu hiệu nào, từ NGUONG_CAN_XEM trở lên) – ngưỡng chỉ để chọn khoản cần hỏi,
không dùng để phân loại. Nhờ tầng 2, nhóm chưa rõ nhỏ nên ngưỡng hạ xuống được 200 ngàn mà không làm phiền. Bảng này giúp chủ hộ ghi sổ và giải trình; cơ quan thuế là bên quyết định cuối cùng.
"""
import re
from datetime import datetime, timedelta

import pandas as pd

import cau_hinh_thue as ct
import nghiep_vu as nv
from du_lieu import TZ
from tri_thuc import bo_dau

NGUONG_CAN_XEM = 200_000
TEN_KHONG_PHAI = {"tu_chuyen": "Chủ hộ tự chuyển giữa các tài khoản", "giai_ngan": "Giải ngân khoản vay", "hoan_tien": "Hoàn tiền",
                  "ca_nhan": "Đã đánh dấu là tiền cá nhân", "rut_vi": "Rút tiền ví về (đã tính lúc báo tiền ví)",
                  "nop_tm": "Nộp tiền mặt vào tài khoản (đã tính lúc ghi tiền mặt)",
                  "thu_no": "Khách trả nợ mua chịu (đã tính doanh thu lúc bán chịu)"}
# Tiền sàn TMĐT trả về KHÔNG nằm ở đây: vẫn là doanh thu (tính vào ngưỡng 1 tỷ), chỉ là sàn đã khấu trừ thuế thay → hiện riêng.


def ky_thang(now, truoc=False):
    """(từ, đến, mô tả) của tháng này (tới bây giờ) hoặc tháng trước (cả tháng)."""
    dau = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if not truoc:
        return dau, now, f"tháng {now.month}/{now.year}"
    cuoi = dau - timedelta(seconds=1)
    return cuoi.replace(day=1, hour=0, minute=0, second=0), cuoi, f"tháng {cuoi.month}/{cuoi.year}"


def _trong(gd, tu, den):
    if gd is None or not len(gd) or "xac_nhan" not in gd:
        return pd.DataFrame(columns=list(gd.columns) if gd is not None else [])
    return gd[(gd["thoi_gian"] >= tu) & (gd["thoi_gian"] <= den)]


def _la_rut_vi(noi_dung):
    return pd.Series(noi_dung, dtype=object).fillna("").astype(str).map(lambda x: bo_dau(x).upper()).str.contains(
        ct.DAU_HIEU_RUT_VI, regex=False).to_numpy()


def _la_nop_tm(noi_dung):
    t = pd.Series(noi_dung, dtype=object).fillna("").astype(str).map(lambda x: " " + bo_dau(x).upper() + " ")
    return t.map(lambda x: any(d in x for d in ct.DAU_HIEU_NOP_TIEN_MAT)).to_numpy(dtype=bool)


def _chuan(x):
    return " " + re.sub(r"[^a-z0-9]+", " ", bo_dau(str(x or "")).lower()) + " "


def khop_no(noi_dung, so_tien, no, luc=None):
    """Khoản tiền vào có thể là người nợ trả: nội dung "TRA NO <tên>" (mã QR đòi nợ) hoặc đúng bằng số một người còn nợ / một khoản
    trả nợ chủ hộ báo mà chưa thấy tiền về. no: [dict(ten, so_tien, nguon "so_no"|"cho", id, tu: chỉ xét tiền vào từ lúc này,
    chi_ghi_chu: số tiền khách hay chuyển → chỉ nhận theo nội dung)]. Trả mục khớp hoặc None."""
    t = _chuan(noi_dung)
    hop = [x for x in no if luc is None or x.get("tu") is None or luc >= x["tu"]]
    if " tra no " in t:
        for x in hop:
            if _chuan(x["ten"]) in t:
                return x
    return next((x for x in hop if not x.get("chi_ghi_chu") and int(x["so_tien"]) == int(so_tien)), None)


def khoan_can_xem(gd_ho, tu, den, nguong=NGUONG_CAN_XEM, gioi_han=20, no=()):
    """Các khoản cần hỏi chủ hộ, theo thứ tự:
    (1) lớn trước: tiền RÚT TỪ VÍ về và tiền NỘP TIỀN MẶT vào chưa hỏi – mọi số tiền, kể cả của các tháng trước (chủ hộ tự chuyển
        túi, ít khoản; để lâu thì có thể bị đếm 2 lần) – cùng khoản lớn trong [tu, den] đang TẠM tính là tiền hàng (mặc định), không
        qua mã QR quầy, từ `nguong` trở lên;
    (2) cuối cùng: khoản trong [tu, den] chỉ TRÙNG HỌ TÊN chủ hộ (đang coi là tự chuyển) – hỏi để chắc không phải khách trùng tên.
    Mỗi khoản: dict(ma_gd, khoa_nguoi, so_tien, thoi_gian, nguoi, ngan_hang, ngan_hang_gui, noi_dung, la_vi, rut_vi, nop_tm,
    trung_ten, truoc) – truoc: lần rút ví / nộp tiền mặt CÙNG KIỂU trước đó (ISO, "" nếu không có); rut_truoc giữ cho mã cũ."""
    if gd_ho is None or not len(gd_ho) or "xac_nhan" not in gd_ho:
        return []
    v = _trong(gd_ho, tu, den)
    tat = gd_ho[gd_ho["thoi_gian"] <= den]
    md = v[(v["loai"] == "ban_hang") & (v["xac_nhan"] == "mac_dinh") & (v["so_tien"] >= nguong)] if len(v) else v
    tui = tat[(tat["loai"] == "ban_hang") & tat["xac_nhan"].isin(["rut_vi", "nop_tm"])]
    tt = v[(v["loai"] == "tu_chuyen") & (v["xac_nhan"] == "trung_ten")] if len(v) else v
    no = list(no or ())
    kn = v.iloc[0:0]
    if no and len(v):  # có thể là người nợ trả (mọi số tiền, kể cả dưới ngưỡng hỏi): hỏi TRƯỚC để không cộng doanh thu 2 lần
        ung = v[(v["loai"] == "ban_hang") & v["xac_nhan"].isin(["mac_dinh", "qr_ghi_chu", "qr_quay"])]
        kn = ung[[khop_no(r.noi_dung, r.so_tien, no, r.thoi_gian) is not None for r in ung.itertuples()]] if len(ung) else ung
        md = md[~md.index.isin(kn.index)]
    dau = [x for x in (md, tui) if len(x)]
    c = pd.concat(dau).sort_values(["so_tien", "thoi_gian"], ascending=[False, False]) if dau else md.iloc[0:0]
    if len(kn):  # khớp theo nội dung "TRA NO …" trước, rồi theo số tiền; mới trước
        theo_nd = kn["noi_dung"].fillna("").map(lambda x: " tra no " in _chuan(x))
        c = pd.concat([kn[theo_nd].sort_values("thoi_gian", ascending=False), kn[~theo_nd].sort_values("thoi_gian", ascending=False), c])
    if len(tt):
        c = pd.concat([c, tt.sort_values(["so_tien", "thoi_gian"], ascending=[False, False])])
    if not len(c):
        return []
    c = c.head(gioi_han)
    luc = {"rut_vi": sorted(tat.loc[_la_rut_vi(tat["noi_dung"]), "thoi_gian"]) if len(tui) else [],
           "nop_tm": sorted(tat.loc[_la_nop_tm(tat["noi_dung"]), "thoi_gian"]) if len(tui) else []}  # mọi lần, đã hỏi hay chưa
    co_vi = "la_vi" in c

    def truoc(kieu, t):
        ds = [x for x in luc.get(kieu, []) if x < t]
        return ds[-1].isoformat() if ds else ""
    out = []
    for r in c.itertuples():
        kieu = r.xac_nhan if r.xac_nhan in ("rut_vi", "nop_tm") else ""
        tr = truoc(kieu, r.thoi_gian) if kieu else ""
        x = dict(ma_gd=str(r.ma_gd), khoa_nguoi=str(r.khoa_nguoi), so_tien=int(r.so_tien), thoi_gian=r.thoi_gian.isoformat(),
                 nguoi=str(r.nguoi_chuyen), ngan_hang=str(r.ngan_hang_nhan), ngan_hang_gui=str(r.ngan_hang_gui or ""),
                 noi_dung=str(r.noi_dung or ""), la_vi=bool(co_vi and r.la_vi == True),  # noqa: E712 (NaN → False)
                 rut_vi=kieu == "rut_vi", nop_tm=kieu == "nop_tm", trung_ten=r.xac_nhan == "trung_ten",
                 truoc=tr, rut_truoc=tr if kieu == "rut_vi" else "")
        m = khop_no(r.noi_dung, r.so_tien, no, r.thoi_gian) if no and r.Index in kn.index else None
        if m:
            x.update(no_ten=m["ten"], no_nguon=m.get("nguon", "so_no"), no_id=m.get("id"),
                     no_ghi_chu=" tra no " in _chuan(r.noi_dung))
        out.append(x)
    return out


def bao_cao(gd_ho, tu, den, ten_nh_ket_noi=(), ten_nh_khong_dinh_danh=(), nguong=NGUONG_CAN_XEM, tien_mat=()):
    """Số liệu tách bạch trong [tu, den]. nguong: ngưỡng hỏi khoản chưa rõ chủ hộ đặt; tien_mat: các lần chủ hộ tự ghi tiền mặt."""
    v = _trong(gd_ho, tu, den)
    ban = v[v["loai"] == "ban_hang"] if len(v) else v

    def nhom(x):
        return dict(tong=int(x["so_tien"].sum()) if len(x) else 0, so=len(x))

    qr = ban[ban["xac_nhan"] == "qr_quay"] if len(ban) else ban
    gc = ban[ban["xac_nhan"] == "qr_ghi_chu"] if len(ban) else ban
    ch = ban[ban["xac_nhan"] == "chu_ho"] if len(ban) else ban
    md = ban[ban["xac_nhan"] == "mac_dinh"] if len(ban) else ban
    rv = ban[ban["xac_nhan"] == "rut_vi"] if len(ban) else ban
    nt = ban[ban["xac_nhan"] == "nop_tm"] if len(ban) else ban
    tt = v[(v["loai"] == "tu_chuyen") & (v["xac_nhan"] == "trung_ten")] if len(v) else v
    khong = {k: nhom(v[v["loai"] == k]) for k in TEN_KHONG_PHAI} if len(v) else {k: nhom(v) for k in TEN_KHONG_PHAI}
    md_nh = md.groupby("ngan_hang_nhan")["so_tien"].sum().to_dict() if len(md) else {}
    return dict(tong_vao=int(v["so_tien"].sum()) if len(v) else 0, tien_hang=nhom(ban), qr_quay=nhom(qr), qr_ghi_chu=nhom(gc), chu_ho_xac_nhan=nhom(ch),
                mac_dinh=nhom(md), rut_vi_cho=nhom(rv), nop_tm_cho=nhom(nt), trung_ten=nhom(tt), mac_dinh_theo_nh={str(k): int(x) for k, x in md_nh.items()},
                khong_phai=khong, khong_phai_tong=sum(x["tong"] for x in khong.values()),
                can_xem=len(khoan_can_xem(gd_ho, tu, den, nguong=nguong, gioi_han=10_000)), nguong=nguong,
                tien_mat=_tien_mat(tien_mat, tu, den), tien_vi=_tien_mat(tien_mat, tu, den, nguon="vi"),
                ban_chiu=_tien_mat(tien_mat, tu, den, nguon="ban_chiu"), tra_hang=_tien_mat(tien_mat, tu, den, nguon="tra_hang"),
                no_cu=_tien_mat(tien_mat, tu, den, nguon="no_cu"),
                anh_nh=_tien_mat(tien_mat, tu, den, nguon="anh_nh"),
                san=nhom(v[v["loai"] == "san_tmdt"]) if len(v) else dict(tong=0, so=0),
                ngan_hang=list(ten_nh_ket_noi), khong_dinh_danh=[n for n in ten_nh_khong_dinh_danh if n in ten_nh_ket_noi])


def _tien_mat(tien_mat, tu, den, nguon="tien_mat"):
    """Tổng các lần chủ hộ tự ghi của một nguồn (tien_mat | vi | ban_chiu | tra_hang | anh_nh) trong [tu, den]. Mục cũ không có
    nguon = tiền mặt."""
    ds = [m for m in tien_mat if tu.date().isoformat() <= str(m["ngay"]) <= den.date().isoformat()
          and (m.get("nguon") or "tien_mat") == nguon]
    return dict(tong=sum(int(m["so_tien"]) for m in ds), so=len(ds))


def tin_bao_cao(r, mo_ta, den, g, G):
    """Tin Zalo cho chủ hộ."""
    s = [f"📒 **Tách bạch tiền hàng – {mo_ta}** (tới {nv.gio(den)} {den:%d/%m})",
         f"Tiền vào {len(r['ngan_hang'])} ngân hàng em đang xem: **{nv.tien(r['tong_vao'])}**", "",
         f"✅ **Tiền hàng: {nv.tien(r['tien_hang']['tong'])}** (để ghi sổ doanh thu)"]
    if r["qr_quay"]["so"]:
        s.append(f"• Chắc chắn – qua số phụ tiền hàng (ngân hàng ghi): **{nv.tien(r['qr_quay']['tong'])}** ({nv.so(r['qr_quay']['so'])} khoản)")
    if r["qr_ghi_chu"]["so"]:
        s.append(f"• Theo mã QR quầy – ghi chú “TIEN HANG”: **{nv.tien(r['qr_ghi_chu']['tong'])}** ({nv.so(r['qr_ghi_chu']['so'])} khoản)")
    if r["chu_ho_xac_nhan"]["so"]:
        s.append(f"• {G} đã xác nhận là tiền hàng: {nv.tien(r['chu_ho_xac_nhan']['tong'])} ({r['chu_ho_xac_nhan']['so']} khoản)")
    if r["mac_dinh"]["so"]:
        s.append(f"• Tạm tính là tiền hàng: **{nv.tien(r['mac_dinh']['tong'])}** ({nv.so(r['mac_dinh']['so'])} khoản) – không có dấu hiệu "
                 "của mã QR quầy (khách tự gõ số tài khoản, người nhà chuyển…); mặc định tính là doanh thu như cơ quan thuế.")
    rv = r.get("rut_vi_cho") or dict(tong=0, so=0)
    if rv["so"]:
        s.append(f"• Tiền {g} rút từ ví về, em chưa hỏi: **{nv.tien(rv['tong'])}** ({nv.so(rv['so'])} khoản) – tạm tính là tiền hàng; "
                 f"nếu là tiền ví {g} đã báo thì đang bị cộng 2 lần.")
    nt = r.get("nop_tm_cho") or dict(tong=0, so=0)
    if nt["so"]:
        s.append(f"• Tiền mặt {g} nộp vào tài khoản, em chưa hỏi: **{nv.tien(nt['tong'])}** ({nv.so(nt['so'])} khoản) – tạm tính là tiền "
                 f"hàng; nếu là tiền mặt {g} đã ghi thì đang bị cộng 2 lần.")
    if r["khong_dinh_danh"]:
        s.append(f"  _{', '.join(r['khong_dinh_danh'])} chưa có tài khoản định danh: em nhận tiền hàng ở đó nhờ ghi chú của mã QR quầy._")
    tm = r.get("tien_mat") or dict(tong=0, so=0)
    vi = r.get("tien_vi") or dict(tong=0, so=0)
    sn = r.get("san") or dict(tong=0, so=0)
    them = []  # các phần doanh thu ngoài tiền hàng qua ngân hàng
    if sn["so"]:
        them.append(("tiền sàn", f"🛒 Tiền sàn TMĐT trả về: **{nv.tien(sn['tong'])}** ({nv.so(sn['so'])} lần) – vẫn là doanh thu, sàn đã "
                                 f"khấu trừ thuế thay (khi tính thuế em trừ phần đó ra)", sn["tong"]))
    if tm["so"]:
        them.append(("tiền mặt", f"💵 Tiền mặt {g} tự ghi: **{nv.tien(tm['tong'])}** ({tm['so']} lần)", tm["tong"]))
    if vi["so"]:
        them.append(("tiền ví", f"📱 Tiền bán qua ví (MoMo…) {g} báo: **{nv.tien(vi['tong'])}** ({vi['so']} lần)", vi["tong"]))
    bc = r.get("ban_chiu") or dict(tong=0, so=0)
    if bc["so"]:
        them.append(("bán chịu", f"📒 Bán chịu {g} ghi sổ nợ: **{nv.tien(bc['tong'])}** ({bc['so']} lần) – tính ngày bán, dù khách chưa "
                                 "trả", bc["tong"]))
    nc = r.get("no_cu") or dict(tong=0, so=0)
    if nc["so"]:
        them.append(("nợ cũ", f"📒 Nợ cũ khách trả (ghi trước khi dùng Xì Mi, tính vào ngày bán): **{nv.tien(nc['tong'])}** ({nc['so']} lần)",
                     nc["tong"]))
    an = r.get("anh_nh") or dict(tong=0, so=0)
    if an["so"]:
        them.append(("ngân hàng chưa nối", f"🖼️ Tiền vào ngân hàng chưa nối ({g} gửi ảnh, tự xác nhận): **{nv.tien(an['tong'])}** "
                                           f"({an['so']} khoản)", an["tong"]))
    th_ = r.get("tra_hang") or dict(tong=0, so=0)
    if th_["so"]:
        them.append(("− trả hàng", f"↩️ Hàng khách trả lại: **−{nv.tien(th_['tong'])}** ({th_['so']} lần)", -th_["tong"]))
    if them:
        cong = " ".join(("− " + x[0][2:]) if x[0].startswith("− ") else ("+ " + x[0]) for x in them)
        s += [""] + [x[1] for x in them] + [
            f"→ doanh thu {mo_ta} (tiền hàng {cong}): "
            f"**{nv.tien(r['tien_hang']['tong'] + sum(x[2] for x in them))}**"]
    if not tm["so"]:
        s += ["", f"💵 Ngân hàng không thấy tiền mặt. Bán thu tiền mặt thì {g} nhắn, ví dụ **tiền mặt hôm nay 1tr2**, em cộng vào doanh thu."]
    if not vi["so"]:
        s.append(f"📱 Khách trả vào **ví** của {g} (loa MoMo…) thì em cũng không thấy: {g} nhắn, ví dụ **tiền momo hôm nay 800k**.")
    s += ["", f"➖ **Không phải tiền hàng: {nv.tien(r['khong_phai_tong'])}**"]
    co = False
    for k, ten in TEN_KHONG_PHAI.items():
        x = r["khong_phai"][k]
        if x["so"]:
            co = True
            s.append(f"• {ten.replace('Chủ hộ', G)}: {nv.tien(x['tong'])} ({nv.so(x['so'])} khoản)")
            tt = r.get("trung_ten") or dict(tong=0, so=0)
            if k == "tu_chuyen" and tt["so"]:
                s.append(f"  _trong đó {nv.tien(tt['tong'])} ({tt['so']} khoản) chỉ trùng họ tên {g}, chưa xác nhận – nhắn **xem khoản "
                         f"chưa rõ** để em hỏi._")
    if not co:
        s.append("• Chưa có khoản nào.")
    if r["can_xem"]:
        s += ["", f"👉 Có **{r['can_xem']} khoản** từ {nv.tien(r.get('nguong', NGUONG_CAN_XEM))} trở lên chưa rõ nguồn (không có dấu hiệu "
                  f"mã QR quầy). Nhắn **xem khoản chưa rõ** để em hỏi {g} từng khoản."]
    if r["khong_phai_tong"]:
        s += ["", "Nhắn **danh sách giải trình** để xem từng khoản không tính doanh thu kèm lý do."]
    s += ["", f"_Bảng này giúp {g} ghi sổ và giải trình; cơ quan thuế là bên quyết định cuối cùng._"]
    return "\n".join(s)


def ngay_thieu(gd_ho, ghi_tay, tu, den, nghi=None):
    """Các ngày trong [tu, den] (date) KHÔNG có khoản tiền vào nào ở các ngân hàng đang xem (kể cả tiền sàn) và chủ hộ không ghi gì
    (tiền mặt, tiền ví, bán chịu…), trừ thứ nghỉ cố định và ngày nghỉ chủ hộ đã báo. Ngày như vậy có thể là nghỉ bán hoặc QUÊN
    ghi tiền mặt → hỏi chủ hộ (sổ doanh thu phải ghi đủ). nghi: dict(thu=[0..6], ngay=['YYYY-MM-DD'])."""
    nghi = nghi or {}
    co = set()
    if gd_ho is not None and len(gd_ho):
        v = gd_ho[gd_ho["loai"].isin(["ban_hang", "san_tmdt", "thu_no", "rut_vi", "nop_tm"])]
        co = set(v["thoi_gian"].dt.date)
    co |= {datetime.fromisoformat(str(m["ngay"])).date() for m in (ghi_tay or ()) if nv.nguon_cua(m) != "chi"}
    thu_nghi, ngay_nghi = set(nghi.get("thu") or ()), set(nghi.get("ngay") or ())
    out, d = [], tu
    while d <= den:
        if d not in co and d.weekday() not in thu_nghi and d.isoformat() not in ngay_nghi:
            out.append(d)
        d += timedelta(days=1)
    return out


def so_doanh_thu(gd_ho, ghi_tay, tu, den):
    """Sổ doanh thu theo ngày trong [tu, den] (date) – CÙNG cách tính với doanh thu năm (thue_ho.doanh_thu_nam): tiền hàng qua ngân
    hàng (gồm phần tạm tính) + tiền sàn trả về + phần chủ hộ tự ghi (tiền mặt, ví, bán chịu, ngân hàng chưa nối, trừ trả hàng).
    Trả dict(dong=[dict(ngay, ck, san, tien_mat, tien_vi, ban_chiu, anh_nh, tra_hang, tong)], tong, tam_tinh)."""
    ngay = {}
    tam = 0
    if gd_ho is not None and len(gd_ho):
        v = gd_ho[(gd_ho["thoi_gian"].dt.date >= tu) & (gd_ho["thoi_gian"].dt.date <= den)]
        for r in v[v["loai"].isin(["ban_hang", "san_tmdt"])].itertuples():
            d = ngay.setdefault(r.thoi_gian.date(), dict(ck=0, san=0))
            d["ck" if r.loai == "ban_hang" else "san"] += int(r.so_tien)
            if r.loai == "ban_hang" and r.xac_nhan in ("mac_dinh", "rut_vi", "nop_tm"):
                tam += int(r.so_tien)
    for m in ghi_tay or ():
        d0 = datetime.fromisoformat(str(m["ngay"])).date()
        if tu <= d0 <= den and nv.nguon_cua(m) != "chi":
            d = ngay.setdefault(d0, dict(ck=0, san=0))
            ng = nv.nguon_cua(m)
            k = {"vi": "tien_vi"}.get(ng, ng)
            d[k] = d.get(k, 0) + int(m["so_tien"])
    dong = []
    for d0 in sorted(ngay):
        x = ngay[d0]
        tong = x["ck"] + x["san"] + sum(x.get(k, 0) for k in ("tien_mat", "tien_vi", "ban_chiu", "no_cu", "anh_nh")) - x.get("tra_hang", 0)
        if any(x.get(k) for k in ("ck", "san", "tien_mat", "tien_vi", "ban_chiu", "no_cu", "anh_nh", "tra_hang")):
            dong.append(dict(x, ngay=d0, tong=tong))
    return dict(dong=dong, tong=sum(x["tong"] for x in dong), tam_tinh=tam)


def tin_so_doanh_thu(so, ten_ho, ky, g):
    """Tin chữ của sổ S1a-HKD: Ngày tháng · Diễn giải · Số tiền, dòng tổng cộng; phần chủ hộ tự điền khi in."""
    s = [f"📒 **SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ** – mẫu S1a-HKD (Thông tư 152/2025/TT-BTC)",
         f"Hộ kinh doanh: {ten_ho} · Kỳ: {ky} · Đơn vị tính: đồng", "Ngày tháng · Diễn giải · Số tiền"]
    ten = (("ck", "CK"), ("san", "sàn TMĐT"), ("tien_mat", "tiền mặt"), ("tien_vi", "ví"), ("ban_chiu", "bán chịu"),
           ("no_cu", "bán chịu nợ cũ (đã thu)"), ("anh_nh", "NH chưa nối"))
    for x in so["dong"]:
        phan = [f"{t} {nv.so(x[k])}" for k, t in ten if x.get(k)] + ([f"trả hàng −{nv.so(x['tra_hang'])}"] if x.get("tra_hang") else [])
        s.append(f"• {x['ngay']:%d/%m} · Bán hàng ({'; '.join(phan)}) · **{nv.so(x['tong'])}**")
    if not so["dong"]:
        s.append("• (chưa có khoản nào)")
    s.append(f"**Tổng cộng {ky}: {nv.so(so['tong'])}**")
    if so.get("tam_tinh"):
        s.append(f"_Trong đó {nv.tien(so['tam_tinh'])} tạm tính (khoản chưa rõ nguồn) – nhắn **xem khoản chưa rõ** để em hỏi._")
    s.append(f"_Địa chỉ, mã số thuế, chữ ký người đại diện: {g} tự điền khi in hoặc chép sổ. Hộ giữ sổ ít nhất 5 năm._")
    return "\n".join(s)


NGAY_XEM_TIEN_VI_DA_BAO = 30  # hỏi khoản rút ví lần đầu (chưa có lần rút trước): liệt kê tiền ví đã báo trong 30 ngày trước đó
SO_DONG_TIEN_VI = 8  # liệt kê tối đa bấy nhiêu lần báo gần nhất, còn lại gộp một dòng


def _liet_ke_ghi_tay(k, t, ds_ghi, kieu, g):
    """Phần liệt kê trong câu hỏi rút ví / nộp tiền mặt: các lần chủ hộ đã báo (tiền ví) / đã ghi (tiền mặt) tính từ lần chuyển túi
    cùng kiểu trước đó (tiền báo trước lần đó đã được chuyển rồi); lần đầu thì 30 ngày trước. Kèm tổng và chênh lệch."""
    ten = {"rut_vi": ("rút ví", "báo tiền ví", "đã báo", "Khoản rút này", f"có thể {g} còn để lại trong ví"),
           "nop_tm": ("nộp tiền mặt", "ghi tiền mặt", "đã ghi", "Khoản nộp này", f"có thể {g} còn giữ lại tiền mặt")}[kieu]
    if k.get("truoc"):
        tu = datetime.fromisoformat(k["truoc"]).date()
        ds = [m for m in ds_ghi if tu.isoformat() < str(m["ngay"]) <= t.date().isoformat()]
        ky = f"Từ lần {ten[0]} trước ({tu:%d/%m}) tới giờ"
    else:
        tu = (t - timedelta(days=NGAY_XEM_TIEN_VI_DA_BAO)).date()
        ds = [m for m in ds_ghi if tu.isoformat() <= str(m["ngay"]) <= t.date().isoformat()]
        ky = "30 ngày trước đó"
    if not ds:
        return f"{ky}, {g} chưa {ten[1]} lần nào."
    ds = sorted(ds, key=lambda m: str(m["ngay"]))
    tong = sum(int(m["so_tien"]) for m in ds)
    hien, an = ds[-SO_DONG_TIEN_VI:], ds[:-SO_DONG_TIEN_VI]
    dong = ([f"• … và {len(an)} lần trước đó, {nv.tien(sum(int(m['so_tien']) for m in an))}"] if an else []) + [
        f"• {str(m['ngay'])[8:10]}/{str(m['ngay'])[5:7]}: {nv.tien(int(m['so_tien']))}" + (f" ({m['vi']})" if m.get("vi") else "")
        for m in hien]
    chenh = k["so_tien"] - tong
    cl = (f"Khớp đúng số {g} {ten[2]}." if chenh == 0 else
          f"{ten[3]} **nhiều hơn {nv.tien(chenh)}** so với số {g} {ten[2]} – phần dư có thể là tiền bán hàng chưa "
          f"{ten[2].split()[-1]} hoặc tiền riêng." if chenh > 0 else
          f"{ten[3]} **ít hơn {nv.tien(-chenh)}** so với số {g} {ten[2]} ({ten[4]}).")
    return f"{ky}, {g} {ten[2]} {ten[1].split(' ', 1)[1]}:\n" + "\n".join(dong) + f"\n→ Tổng **{nv.tien(tong)}**. {cl}"


def tin_hoi_khoan(k, i, n, g, G, tien_vi=(), tien_mat=()):
    """Câu hỏi một khoản chưa rõ. 5 kiểu: rút tiền ví về (đã báo / chưa báo / tiền riêng); nộp tiền mặt vào (đã ghi / chưa ghi /
    tiền riêng); trùng họ tên chủ hộ (tài khoản của mình / khách trùng tên); tiền qua công ty ví (không có lựa chọn "nhớ người
    này" – mọi người chuyển qua ví ra cùng một tên); khoản thường. tien_vi, tien_mat: các lần chủ hộ báo tiền ví / ghi tiền mặt."""
    t = datetime.fromisoformat(k["thoi_gian"])
    nd = f" – nội dung: “{k['noi_dung']}”" if k["noi_dung"] else ""
    dau = (f"❓ Khoản {i}/{n}: **{nv.tien(k['so_tien'])}** lúc {nv.gio(t)} ngày {t:%d/%m}, vào **{k['ngan_hang']}**, "
           f"từ {k['nguoi'].replace('*', '•')}{nd}.")
    if k.get("rut_vi"):
        return (f"{dau} Đây là tiền {g} **rút từ ví về**, không phải khách mới trả.\n{_liet_ke_ghi_tay(k, t, tien_vi, 'rut_vi', g)}\n\n"
                f"👉 Nhắn số:\n1 – Tiền bán hàng {g} **đã báo** với em rồi (em không cộng nữa)\n"
                f"2 – Tiền bán hàng {g} **chưa báo** (em cộng vào doanh thu)\n3 – Tiền riêng của {g} (em không cộng)\n0 – Để sau")
    if k.get("nop_tm"):
        return (f"{dau} Đây là tiền mặt {g} **nộp vào tài khoản**, không phải khách mới trả.\n"
                f"{_liet_ke_ghi_tay(k, t, tien_mat, 'nop_tm', g)}\n\n"
                f"👉 Nhắn số:\n1 – Tiền mặt bán hàng {g} **đã ghi** với em rồi (em không cộng nữa)\n"
                f"2 – Tiền mặt bán hàng {g} **chưa ghi** (em cộng vào doanh thu)\n3 – Tiền riêng của {g} (em không cộng)\n0 – Để sau")
    if k.get("trung_ten"):
        gui = f" (chuyển từ {k['ngan_hang_gui']})" if k.get("ngan_hang_gui") else ""
        return (f"{dau} Người chuyển **trùng họ tên với {g}**{gui}, nên em đang coi là {g} tự chuyển từ tài khoản khác của {g} "
                f"(không tính doanh thu). Em hỏi một lần cho chắc, vì cũng có thể là khách trùng tên.\n\n"
                f"👉 Nhắn số:\n1 – Đúng, tài khoản đó của {g} (em nhớ, lần sau không hỏi)\n"
                f"2 – Không, đây là khách trùng tên (em tính tiền hàng, và nhớ tài khoản này)\n0 – Để sau")
    no_ = ""
    if k.get("no_ten"):
        ly = (f"nội dung ghi **trả nợ {k['no_ten']}**" if k.get("no_ghi_chu") else
              f"số tiền đúng bằng khoản **{k['no_ten']}** " + ("đang nợ trong sổ" if k.get("no_nguon") != "cho" else "trả nợ mà em chưa thấy về"))
        no_ = (f"\n📒 Có thể là {k['no_ten']} trả nợ: {ly}. Trả nợ thì em **không cộng doanh thu lần nữa** (đã tính lúc bán chịu).",
               f"\n4 – {k['no_ten'][:1].upper()}{k['no_ten'][1:]} trả nợ (em gạch sổ nợ)")
    doan = k.get("doan")
    goi_y = "" if not doan else (f"\n🤖 Em đoán: **{doan['ten']}**. Đúng thì {g} nhắn **đúng**."
                                 + (" Tiền cọc thì giao hàng xong mới tính là tiền bán." if doan["loai"] == "dat_coc" else ""))
    if ct.TIN_GON and not no_ and not k.get("la_vi"):
        return (f"{dau}" + (goi_y or " Em chưa chắc có phải tiền bán không.") + f"\n\n1 – Tiền bán hàng\n2 – Không phải tiền bán (chỉ khoản này)\n"
                f"3 – Không phải tiền bán, nhớ luôn người này\n0 – Để sau")
    if k.get("la_vi"):
        return (f"{dau} Khoản này không có dấu hiệu của mã QR quầy. Tiền chuyển **qua ví** nên ngân hàng chỉ ghi tên công ty ví, "
                f"em không biết ai bấm chuyển – nên không có lựa chọn “nhớ người này”.{no_[0] if no_ else ''}\n\n"
                f"👉 Nhắn số:\n1 – Tiền hàng\n2 – Tiền cá nhân (chỉ khoản này){no_[1] if no_ else ''}\n0 – Để sau")
    return (f"{dau} " + ("Khoản này không có dấu hiệu của mã QR quầy." if not no_ else "") + (no_[0].lstrip("\n") if no_ else "")
            + f"\n\n👉 Nhắn số:\n1 – Tiền hàng\n2 – Tiền cá nhân (chỉ khoản này)\n3 – Tiền cá nhân, và nhớ người này (lần sau em tự tách)"
            + (no_[1] if no_ else "") + "\n0 – Để sau")


# ------------------------------------------------------------------ danh sách giải trình
MOI_NHOM_TOI_DA = 6  # Zalo: mỗi nhóm hiện tối đa bấy nhiêu khoản gần nhất, còn lại gộp thành một dòng


def giai_trinh(gd_ho, tu, den, nhan_day_du=None):
    """Các khoản KHÔNG tính doanh thu trong [tu, den], theo nhóm, kèm lý do / bằng chứng để chủ hộ giải trình với cơ quan thuế.
    nhan_day_du: {"khoan": {ma_gd: dict(nhan, luc, mo_ta)}, "nguoi": {khoa_nguoi: ...}} – lúc chủ hộ đánh dấu."""
    v = _trong(gd_ho, tu, den)
    nk = (nhan_day_du or {}).get("khoan") or {}
    nn = (nhan_day_du or {}).get("nguoi") or {}
    out = {}
    for loai in TEN_KHONG_PHAI:
        x = v[v["loai"] == loai].sort_values("thoi_gian", ascending=False) if len(v) else v
        ds = []
        for r in x.itertuples():
            nd = str(r.noi_dung or "")
            if loai == "tu_chuyen" and r.xac_nhan == "trung_ten":
                ly_do = f"người chuyển trùng họ tên chủ hộ ({r.ngan_hang_gui}) – CHƯA xác nhận là tài khoản của chủ hộ"
            elif loai == "tu_chuyen":
                ly_do = f"chuyển từ tài khoản đứng tên chủ hộ ({r.ngan_hang_gui})"
            elif loai == "ca_nhan":
                ghi = nk.get(str(r.ma_gd)) or nn.get(str(r.khoa_nguoi)) or {}
                luc = datetime.fromtimestamp(ghi["luc"], TZ).strftime("%d/%m/%Y") if ghi.get("luc") else "?"
                ly_do = ("chủ hộ đánh dấu khoản này" if str(r.ma_gd) in nk else "chủ hộ đánh dấu người này") + f" ngày {luc}"
            elif loai == "thu_no":
                ghi = nk.get(str(r.ma_gd)) or {}
                luc = datetime.fromtimestamp(ghi["luc"], TZ).strftime("%d/%m/%Y") if ghi.get("luc") else "?"
                ly_do = (f"chủ hộ xác nhận ngày {luc}: {ghi.get('mo_ta') or 'khách'} trả nợ mua chịu – doanh thu đã tính lúc bán chịu "
                         "(sổ nợ)")
            elif loai in ("rut_vi", "nop_tm"):
                ghi = nk.get(str(r.ma_gd)) or {}
                luc = datetime.fromtimestamp(ghi["luc"], TZ).strftime("%d/%m/%Y") if ghi.get("luc") else "?"
                ly_do = (f"nội dung “{nd}”; chủ hộ xác nhận ngày {luc} là "
                         + ("tiền ví đã báo" if loai == "rut_vi" else "tiền mặt đã ghi") + " (đã tính vào doanh thu lúc báo / ghi)")
            else:
                ly_do = f"nội dung chuyển khoản “{nd}”" if nd else "theo quy tắc"
            ds.append(dict(thoi_gian=r.thoi_gian, so_tien=int(r.so_tien), nguoi=str(r.nguoi_chuyen), ngan_hang=str(r.ngan_hang_nhan),
                           ma_gd=str(r.ma_gd), ly_do=ly_do))
        out[loai] = dict(tong=sum(d["so_tien"] for d in ds), so=len(ds), ds=ds)
    return out


def tin_giai_trinh(gt, mo_ta, den, g, G):
    tong = sum(x["tong"] for x in gt.values())
    so = sum(x["so"] for x in gt.values())
    if not so:
        return (f"Dạ {mo_ta} chưa có khoản nào bị loại khỏi doanh thu {g} ạ – mọi tiền vào đang được tính là tiền hàng. "
                f"Nhắn **xem khoản chưa rõ** nếu có khoản người nhà chuyển.")
    s = [f"📂 **Danh sách giải trình – {mo_ta}** (tới {nv.gio(den)} {den:%d/%m})",
         f"Có **{so} khoản, {nv.tien(tong)}** em không tính vào doanh thu. Mỗi khoản kèm mã giao dịch của ngân hàng để {g} đối chiếu "
         f"sao kê khi cơ quan thuế hỏi."]
    for loai, ten in TEN_KHONG_PHAI.items():
        x = gt[loai]
        if not x["so"]:
            continue
        s += ["", f"**{ten.replace('Chủ hộ', G)}: {nv.tien(x['tong'])}** ({nv.so(x['so'])} khoản)"]
        for d in x["ds"][:MOI_NHOM_TOI_DA]:
            ly = d["ly_do"].replace("chủ hộ", g)
            s.append(f"• {d['thoi_gian']:%d/%m %H:%M} · {nv.tien(d['so_tien'])} · {d['ngan_hang']} · mã {d['ma_gd']} – {ly}")
        if x["so"] > MOI_NHOM_TOI_DA:
            con = x["ds"][MOI_NHOM_TOI_DA:]
            s.append(f"• … và {len(con)} khoản nữa, {nv.tien(sum(d['so_tien'] for d in con))}")
    s += ["", "_Tiền cá nhân: nên giữ thêm tin nhắn hoặc giấy tờ của người chuyển. Tiền sàn TMĐT trả về không nằm trong danh sách này "
              "vì vẫn là doanh thu (giữ chứng từ khấu trừ thuế sàn gửi). Cơ quan thuế là bên quyết định cuối cùng._"]
    return "\n".join(s)
