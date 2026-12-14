"""APP NGÂN HÀNG DEMO – app riêng mô phỏng app ngân hàng của "Ngân hàng Demo" (ngân hàng giả định, dữ liệu giả lập).

Chạy:  streamlit run app_ngan_hang.py --server.port 8502      (hoặc bấm đúp chay_app_ngan_hang.bat / chay_demo_zalo.bat)

- Đăng nhập bằng số điện thoại + mật khẩu (mô phỏng; sai 5 lần khóa 10 phút).
- Trang chủ: số dư (mặc định ẩn), tiền vào hôm nay, chức năng nhanh, giao dịch gần đây. Lịch sử, khoản vay, tiết kiệm.
- "Trợ lý trên Zalo": nhập lại mật khẩu → cấp MÃ LIÊN KẾT (chữ + số, 5 phút tính từ lúc bấm, dùng một lần) qua máy chủ ngân
  hàng giả lập (may_chu_gia_lap.py – tệp dùng chung với bot Zalo trên cùng laptop); xem và hủy các máy Zalo đang liên kết.
- Dùng chung dữ liệu 3 hộ mẫu với bot và đọc mốc dàn dựng của bot → giao dịch trong app khớp câu trả lời của bot.
"""
import hashlib
import hmac
import os
import time as _time
from datetime import datetime, timedelta

import streamlit as st

import dong_tien as dtn
import giao_dien_nh as gd
import lien_ket as lk
import so_lieu_ngan_hang as sl
from may_chu_gia_lap import PHIEN_BAN_DIEU_KHOAN, QUYEN_TUY_CHON, MayChu

THU_MUC = os.path.dirname(os.path.abspath(__file__))
# cùng chỗ với bot (kenh_zalo.THU_MUC_DL); bộ kiểm thử trỏ sang thư mục tạm để không đụng liên kết thật
THU_MUC_MAY_CHU = os.environ.get("THU_MUC_MAY_CHU_DEMO") or os.path.join(THU_MUC, "du_lieu_zalo")
# Mật khẩu demo chung cho 3 tài khoản: "Demo@2026" (hiện ở màn đăng nhập). Chỉ lưu dạng băm PBKDF2.
MUOI, BAM_MAT_KHAU = b"ngan-hang-demo-muoi", "3c8ea8c475c502af13a733a9da8451acf5e2c1296c026930a63ee243b6bf43a9"
MAT_KHAU_DEMO_HIEN = "Demo@2026"
TEN_BOT = "Bot Trợ lý Ngân hàng Demo"

st.set_page_config(page_title="Ngân hàng Demo – bản mô phỏng", page_icon="🏦", layout="centered",
                   initial_sidebar_state="collapsed")
ss = st.session_state
_MANH = getattr(st, "fragment", None)

# ------------------------------------------------------------------ giao diện (icon + CSS: giao_dien_nh.py)
NAVY, HO_PHACH = gd.NAVY, gd.HO_PHACH
CSS = gd.CSS


# ------------------------------------------------------------------ dữ liệu
@st.cache_resource
def may_chu():
    return MayChu(THU_MUC_MAY_CHU)


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def _so_lieu(ma, phut_iso, moc_iso):
    now = datetime.fromisoformat(phut_iso)
    moc = datetime.fromisoformat(moc_iso) if moc_iso else None
    return sl.so_lieu(ma, now, moc)


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def _thu_chi_thang(ma, phut_iso, moc_iso):
    now = datetime.fromisoformat(phut_iso)
    moc = datetime.fromisoformat(moc_iso) if moc_iso else None
    return dtn.dong_tien(ma, sl.tien_vao(now, moc), now, "thang_nay")  # giữ _thu/_chi_phi để vẽ thanh tỷ lệ


def thu_chi_thang(ma):
    demo = may_chu().doc_moc()
    now = sl.gio_hien_tai(demo)
    moc = sl.moc_cua_bot(demo, now)
    return _thu_chi_thang(ma, now.replace(second=59, microsecond=0).isoformat(), moc.isoformat() if moc else None)


def so_no(ma):
    """Sổ nợ khách của hộ (chủ hộ ghi/gạch qua Trợ lý Zalo; app chỉ xem). Chưa có thì nạp sổ mẫu như bot."""
    ds = may_chu().doc_so_no(ma, mau=lambda: dtn.so_no_mau(ma, datetime.now()))
    return [x for x in ds if x["con_lai"] > 0]


def so_lieu_hien_tai(ma):
    demo = may_chu().doc_moc()
    now = sl.gio_hien_tai(demo)
    moc = sl.moc_cua_bot(demo, now)
    return _so_lieu(ma, now.replace(second=59, microsecond=0).isoformat(), moc.isoformat() if moc else None), now


def dung_mat_khau(mk):
    bam = hashlib.pbkdf2_hmac("sha256", (mk or "").encode(), MUOI, 120000).hex()
    return hmac.compare_digest(bam, BAM_MAT_KHAU)


def _nhan_ngay(d, hom_nay):
    if d == hom_nay:
        return "Hôm nay"
    if (hom_nay - d).days == 1:
        return "Hôm qua"
    return f"{THU_VN[d.weekday()]}, {d.day}/{d.month}" + ("" if d.year == hom_nay.year else f"/{d.year}")


THU_VN = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]


def _dong_gd(x, theo_ngay):
    t = x["thoi_gian"]
    ten_ic, mau, nen = gd.icon_giao_dich(x)
    lop = "nh-vao" if x["so_tien"] > 0 else "nh-ra"
    phu = f"{t:%H:%M}" + ("" if theo_ngay else f" · {t:%d/%m}") + (f" · {x['ngan_hang']}" if x.get("ngan_hang") else "")
    return (f"<div class='nh-gd'><div class='gd-icon' style='background:{nen}'>{gd.icon(ten_ic, mau, 19)}</div>"
            f"<div class='nh-gd-ten'>{x['mo_ta']}<small>{phu}</small></div>"
            f"<div class='nh-gd-tien {lop}'>{sl.tien(x['so_tien'], dau=True)}</div></div>")


def ve_gd(ds, theo_ngay=False, hom_nay=None):
    if not ds:
        st.markdown("<div class='nh-the nh-ghi-chu' style='text-align:center'>Chưa có giao dịch trong kỳ này.</div>",
                    unsafe_allow_html=True)
        return
    hom_nay = hom_nay or ds[0]["thoi_gian"].date()
    if not theo_ngay:
        st.markdown("<div class='nh-the' style='padding:2px 14px'>" + "".join(_dong_gd(x, False) for x in ds) + "</div>",
                    unsafe_allow_html=True)
        return
    html, ngay_cu = [], None
    for x in ds:
        d = x["thoi_gian"].date()
        if d != ngay_cu:
            if html:
                html.append("</div>")
            ngay_cu = d
            html.append(f"<div class='nh-ngay'>{_nhan_ngay(d, hom_nay)}</div><div class='nh-the' style='padding:2px 14px'>")
        html.append(_dong_gd(x, True))
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def di(man):
    if ss.get("nh_man") != man:
        ss.nh_cuon_len = True  # sang màn khác: cuộn về đầu như app thật (không giữ vị trí cuộn của màn trước)
    ss.nh_man = man


# ------------------------------------------------------------------ màn hình
def man_dang_nhap():
    st.markdown("<div class='dn-hero'><div class='logo'>ND</div><h3>Ngân hàng Demo</h3>"
                "<p>Ngân hàng của hộ kinh doanh nhỏ</p></div>", unsafe_allow_html=True)
    with st.form("dang_nhap", border=False):
        sdt_go = st.text_input("Số điện thoại", placeholder="0900 000 001", key="dn_sdt")
        mk = st.text_input("Mật khẩu", type="password", placeholder="Nhập mật khẩu")
        bam = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
    if bam:
        sdt, _ = lk.chuan_sdt(sdt_go)
        sdt = sdt or "".join(c for c in sdt_go if c.isdigit())
        con_khoa = may_chu().dang_khoa_dang_nhap(sdt)
        if con_khoa:
            st.error(f"Tài khoản tạm khóa do nhập sai nhiều lần. Thử lại sau {con_khoa // 60 + 1} phút.")
        elif lk.tim_ho(sdt) and dung_mat_khau(mk):
            may_chu().ghi_dang_nhap(sdt, True)
            ss.nh_dn, ss.nh_man, ss.nh_hien_so_du, ss.nh_buoc_ma = lk.tim_ho(sdt), "trang_chu", False, None
            st.rerun()
        else:
            con = may_chu().ghi_dang_nhap(sdt, False)
            st.error("Số điện thoại hoặc mật khẩu chưa đúng." + (f" Còn {con} lần thử." if con else
                                                                  " Tài khoản tạm khóa 10 phút."))
    st.markdown(f"<div class='nh-muc' style='margin-top:2px'>Tài khoản demo <small>mật khẩu chung "
                f"<code>{MAT_KHAU_DEMO_HIEN}</code></small></div>", unsafe_allow_html=True)
    with st.container(horizontal=True, key="dn_nhanh"):
        for so, ten in (("0900 000 001", "Chị Lan · quán bún"), ("0900 000 002", "Anh Tâm · tạp hóa"),
                        ("0900 000 003", "Cô Hoa · sạp vải")):
            st.button(ten, key=f"dn_{so[-1]}", on_click=lambda so=so: ss.update(dn_sdt=so))
    st.markdown(f"<div class='dn-canh-bao'>{gd.icon('khien', '#8A5A00', 16)}<span>Bản mô phỏng phục vụ cuộc thi AIC 2026 "
                "(đội Xì Mi), không phải app của ngân hàng thật. <b>Đừng nhập mật khẩu thật của bạn.</b></span></div>",
                unsafe_allow_html=True)


def _loi_chao(gio):
    return "Chào buổi sáng" if gio < 11 else "Chào buổi trưa" if gio < 13 else "Chào buổi chiều" if gio < 18 else "Chào buổi tối"


def man_trang_chu(ma):
    s, now = so_lieu_hien_tai(ma)
    tk = s["tai_khoan"]
    ten = tk["ho_ten"].title()
    hien = bool(ss.get("nh_hien_so_du"))
    st.markdown(f"<div class='tc-dau'><div class='tc-anh'>{ten.split()[-1][0]}</div>"
                f"<div class='tc-chao'>{_loi_chao(now.hour)},<b>{ten}</b></div>"
                f"<div class='tc-chuong' title='Thông báo'>{gd.icon('chuong', gd.CHU, 21)}<i></i></div></div>", unsafe_allow_html=True)
    # đường tiền vào 7 ngày gần nhất (kể cả hôm nay)
    theo_ngay = {}
    for x in s["giao_dich"]:
        if x["so_tien"] > 0:
            theo_ngay[x["thoi_gian"].date()] = theo_ngay.get(x["thoi_gian"].date(), 0) + x["so_tien"]
    bay_ngay = [theo_ngay.get(now.date() - timedelta(days=6 - i), 0) for i in range(7)]
    st.button("Ẩn số dư" if hien else "Hiện số dư", key="nut_so_du", help="Ẩn/hiện số dư",
              on_click=lambda: ss.update(nh_hien_so_du=not ss.get("nh_hien_so_du")))
    so_du = sl.tien(s["so_du"]) if hien else "•••••••• đ"
    st.markdown(gd.so_du_dang_hien(hien) + f"<div class='nh-the-tk'><span class='tk-chu'>{tk['ho_ten']}</span>"
                f"<div class='tk-loai'>Tài khoản kinh doanh</div>"
                f"<div class='tk-stk'>{sl.stk_dep(tk['stk'])} {gd.icon('sao_chep', '#FFFFFF', 14)}</div>"
                f"<div class='tk-nhan'>Số dư khả dụng</div><div class='nh-so-du'>{so_du}</div>"
                f"<div class='tk-duoi'><div class='vao-nay'>Tiền vào hôm nay<b>+{sl.tien(s['vao_hom_nay'])}</b>"
                f"{s['so_khoan_hom_nay']} khoản · cập nhật {now:%H:%M}</div>{gd.sparkline(bay_ngay)}</div></div>",
                unsafe_allow_html=True)
    with st.container(horizontal=True, key="nh_luoi"):
        for khoa, nhan, man in (("o_chuyen", "Chuyển tiền", "chuyen_tien"), ("o_nhan", "Nhận tiền", "nhan_tien"),
                                ("o_lich_su", "Lịch sử", "lich_su"), ("o_vay", "Khoản vay", "khoan_vay"),
                                ("o_tiet_kiem", "Tiết kiệm", "tiet_kiem"), ("o_tro_ly", "Trợ lý Zalo", "tro_ly")):
            st.button(nhan, key=khoa, on_click=di, args=(man,))
    so_tb = len(may_chu().thiet_bi(ma))
    st.markdown("<div class='nh-tro-ly tl-banner'><div class='bieu-tuong'>" + gd.icon("tro_ly", "#8A5A00", 26) + "</div>"
                "<div class='noi-dung'><b class='tieu-de'>Trợ lý trên Zalo</b>"
                + ("Hỏi tiền vào, lời lỗ, sổ nợ khách, lịch trả nợ ngay trong Zalo." if so_tb else
                   "Hỏi “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa” ngay trong Zalo. Bấm <b>Trợ lý Zalo</b> để lấy mã liên kết.")
                + (f"<br><span class='tl-trang-thai bat'><i></i>Đang liên kết với {so_tb} máy Zalo</span>" if so_tb else
                   "<br><span class='tl-trang-thai'><i></i>Chưa liên kết</span>") + "</div></div>", unsafe_allow_html=True)
    tc = thu_chi_thang(ma)
    if not tc.get("chua_toi") and not tc.get("ngoai_khoang"):
        thu, chi = tc.get("_thu") or 0, tc.get("_chi_phi") or 0
        pt_chi = 0 if not thu else min(100, round(chi / thu * 100))
        st.markdown(f"<div class='nh-the'><div class='nh-muc' style='margin:0'>Thu chi {tc['ky']} <small>qua tài khoản</small></div>"
                    f"<div class='tc-thanh'><div class='chi' style='width:{pt_chi}%'></div><div class='con' style='width:{100 - pt_chi}%'></div></div>"
                    "<div class='tc-chu-giai'><span><i style='background:#F0A35A'></i>Chi phí</span>"
                    f"<span><i style='background:{gd.XANH_LA}'></i>Còn lại</span></div>"
                    f"<div class='nh-dong'><span>Tiền bán hàng vào</span><b class='nh-vao'>{tc['tien_ban_hang_vao_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Chi phí kinh doanh</span><b>{tc['chi_phi_kinh_doanh_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Còn lại</span><b>{tc['chenh_lech_thu_tru_chi_phi_hien_thi']}</b></div>"
                    "<div class='nh-ghi-chu' style='margin-top:6px'>Không phải lợi nhuận: chưa gồm tiền mặt, hàng tồn. "
                    "Rút tiền mặt, trả gốc vay không tính là chi phí.</div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-muc'>Giao dịch gần đây</div>", unsafe_allow_html=True)
    ve_gd(s["giao_dich"][:6], hom_nay=now.date())
    st.button("Xem tất cả giao dịch", key="nut_xem_het", on_click=di, args=("lich_su",), use_container_width=True)


def man_lich_su(ma):
    s, _ = so_lieu_hien_tai(ma)
    st.markdown("<div class='nh-muc'>Lịch sử giao dịch</div>", unsafe_allow_html=True)
    loc = st.radio("Lọc", ["Tất cả", "Tiền vào", "Tiền ra"], horizontal=True, label_visibility="collapsed", key="nh_loc")
    ky = st.radio("Kỳ", ["Hôm nay", "7 ngày", "30 ngày"], horizontal=True, label_visibility="collapsed", key="nh_ky", index=1)
    ds = s["giao_dich"]
    if loc != "Tất cả":
        ds = [x for x in ds if (x["so_tien"] > 0) == (loc == "Tiền vào")]
    so_ngay = {"Hôm nay": 0, "7 ngày": 6, "30 ngày": 29}[ky]
    if ds:
        d_moi = s["giao_dich"][0]["thoi_gian"].date()
        ds = [x for x in ds if (d_moi - x["thoi_gian"].date()).days <= so_ngay]
    vao = sum(x["so_tien"] for x in ds if x["so_tien"] > 0)
    ra = -sum(x["so_tien"] for x in ds if x["so_tien"] < 0)
    tong = (vao + ra) or 1
    st.markdown(f"<div class='nh-the'><div class='tc-thanh' style='margin-top:2px'><div class='con' style='width:{vao / tong * 100:.0f}%'>"
                f"</div><div class='chi' style='width:{ra / tong * 100:.0f}%'></div></div>"
                f"<div class='nh-dong'><span>{gd.icon('vao', gd.XANH_LA, 15)} Tiền vào</span><b class='nh-vao'>+{sl.tien(vao)}</b></div>"
                f"<div class='nh-dong'><span>{gd.icon('ra', '#B4530C', 15)} Tiền ra</span><b>−{sl.tien(ra)}</b></div>"
                f"<div class='nh-dong'><span>Số giao dịch</span><b>{len(ds)}</b></div></div>", unsafe_allow_html=True)
    if ds:
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Ngày", "Giờ", "Nội dung", "Tiền vào", "Tiền ra"])
        for x in reversed(ds):
            t = x["thoi_gian"]
            w.writerow([f"{t:%d/%m/%Y}", f"{t:%H:%M}", x["mo_ta"], x["so_tien"] if x["so_tien"] > 0 else "",
                        -x["so_tien"] if x["so_tien"] < 0 else ""])
        st.download_button("Tải sao kê (mở bằng Excel)", buf.getvalue().encode("utf-8-sig"), key="nut_sao_ke",
                           file_name=f"sao_ke_ngan_hang_demo_{ma}_{ky.replace(' ', '_')}.csv", mime="text/csv",
                           use_container_width=True)
    ve_gd(ds[:80], theo_ngay=True, hom_nay=s["giao_dich"][0]["thoi_gian"].date() if s["giao_dich"] else None)
    if len(ds) > 80:
        st.markdown(f"<div class='nh-ghi-chu'>Đang hiện 80/{len(ds)} giao dịch mới nhất.</div>", unsafe_allow_html=True)


def man_khoan_vay(ma):
    from nghiep_vu import thong_tin_vay
    _, now = so_lieu_hien_tai(ma)
    v = thong_tin_vay(ma, now.date())
    st.markdown("<div class='nh-muc'>Khoản vay</div>", unsafe_allow_html=True)
    if not v.get("co_vay"):
        st.markdown("<div class='nh-the nh-ghi-chu'>Tài khoản này chưa có khoản vay nào.<br>Cần vốn kinh doanh? Hỏi Trợ lý "
                    "trên Zalo “vay được bao nhiêu” để hẹn cán bộ tín dụng gọi tư vấn.</div>", unsafe_allow_html=True)
        return
    k = v.get("ky_toi") or {}
    lai_nam = f"{v['lai_suat'] * 100:.1f}".replace(".", ",")
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Hợp đồng</span><b>{v['so_hd']}</b></div>"
                f"<div class='nh-dong'><span>Dư nợ gốc</span><b>{sl.tien(v['du_no'])}</b></div>"
                f"<div class='nh-dong'><span>Lãi suất</span><b>{lai_nam}%/năm</b></div>"
                f"<div class='nh-dong'><span>Số kỳ còn lại</span><b>{v['so_ky_con']}</b></div></div>", unsafe_allow_html=True)
    if k:
        st.markdown(f"<div class='nh-tro-ly'><b class='tieu-de'>Kỳ trả tới: {k['han']:%d/%m/%Y}</b>"
                    f"<span class='nh-ghi-chu'> (còn {k['con_ngay']} ngày)</span>"
                    f"<div class='nh-dong'><span>Gốc</span><b>{sl.tien(k['goc'])}</b></div>"
                    f"<div class='nh-dong'><span>Lãi</span><b>{sl.tien(k['lai'])}</b></div>"
                    f"<div class='nh-dong'><span>Tổng phải trả</span><b>{sl.tien(k['tong'])}</b></div></div>",
                    unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Tiền trả nợ tự trích từ tài khoản kinh doanh vào ngày đến hạn. Trợ lý trên Zalo "
                "nhắc trước 3 ngày (không nêu số tiền trong tin nhắc).</div>", unsafe_allow_html=True)


def man_tiet_kiem(ma):
    import dich_vu as dv  # nạp lúc cần (có thư viện học máy, nặng)
    st.markdown("<div class='nh-muc'>Gửi tiết kiệm trực tuyến</div>", unsafe_allow_html=True)
    dong = "".join(f"<div class='nh-dong'><span>{t} tháng</span><b>{f'{r * 100:.1f}'.replace('.', ',')}%/năm</b></div>"
                   for t, r in dv.LAI_SUAT_TIET_KIEM.items())
    st.markdown(f"<div class='nh-the'>{dong}</div>", unsafe_allow_html=True)
    so_tien = st.number_input("Số tiền gửi (đồng)", min_value=1_000_000, step=1_000_000, value=10_000_000, key="nh_tk_tien")
    ky = st.selectbox("Kỳ hạn", list(dv.LAI_SUAT_TIET_KIEM), format_func=lambda t: f"{t} tháng", index=4, key="nh_tk_ky")
    lai = so_tien * dv.LAI_SUAT_TIET_KIEM[ky] * ky / 12
    st.markdown(f"<div class='nh-tro-ly'>Tiền lãi cuối kỳ ước tính: <b>{sl.tien(round(lai))}</b><br>"
                "<span class='nh-ghi-chu'>Lãi suất giả lập của Ngân hàng Demo. Bản mô phỏng không mở sổ tiết kiệm thật.</span>"
                "</div>", unsafe_allow_html=True)


def man_chuyen_tien(ma):
    st.markdown("<div class='nh-muc'>Chuyển tiền</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-the nh-ghi-chu'>Bản mô phỏng <b>không có chức năng chuyển tiền</b>. App demo chỉ tập trung "
                "vào xem tài khoản và bật <b>Trợ lý trên Zalo</b>.<br><br>Trợ lý trên Zalo cũng <b>không bao giờ chuyển tiền</b>: "
                "mọi lệnh chuyển tiền phải làm trong app ngân hàng, có xác thực.</div>", unsafe_allow_html=True)


def man_nhan_tien(ma):
    s, _ = so_lieu_hien_tai(ma)
    tk = s["tai_khoan"]
    st.markdown("<div class='nh-muc'>Nhận tiền</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Chủ tài khoản</span><b>{tk['ho_ten']}</b></div>"
                f"<div class='nh-dong'><span>Số tài khoản</span><b>{sl.stk_dep(tk['stk'])}</b></div>"
                f"<div class='nh-dong'><span>Ngân hàng</span><b>Ngân hàng Demo</b></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Khách chuyển vào tài khoản này thì Trợ lý trên Zalo trả lời được ngay “khoản … vô "
                "chưa”. Bản mô phỏng không tạo mã QR thật.</div>", unsafe_allow_html=True)


def _o_ma(ma, han):
    """Ô mã liên kết: đếm ngược tới hết hạn. Bot dùng mã → vẽ lại cả trang (màn thành công); hết hạn → tự dọn mã."""
    con = max(0, int(han - _time.time()))
    tt = may_chu().trang_thai_ma(ma) or {}
    if tt.get("dung_luc"):
        if not ss.get("nh_da_bao_" + ma):
            ss["nh_da_bao_" + ma] = True
            st.rerun()  # vẽ lại cả trang: màn thành công + danh sách máy Zalo cập nhật
        return
    if con <= 0:
        _don_ma_het_han()
        st.rerun()
    st.markdown(f"<div class='nh-the ma-khung'>{gd.vong_dem(con, lk.CHU_KY_GIAY)}<div class='ben'>"
                f"<div class='nh-dem'>Mã liên kết trợ lý</div><div class='nh-ma'>{lk.hien_ma(ma)}</div>"
                f"<div class='nh-dem'>Hết hạn sau <b>{con // 60}:{con % 60:02d}</b> · chỉ dùng <b>một lần</b></div></div></div>",
                unsafe_allow_html=True)


def _nut_sao_chep(ma_hien):
    st.iframe(f"""<button id="b" style="width:100%;height:38px;border-radius:14px;border:1px solid #D5DAE6;background:#fff;
    color:{NAVY};font:600 14px 'Be Vietnam Pro',system-ui,sans-serif;cursor:pointer">Sao chép mã {ma_hien}</button>
    <script>
    const b=document.getElementById('b'), m={ma_hien!r};
    function xong(){{b.textContent='Đã chép mã – dán vào Zalo nha';b.style.color='#0F5E44';b.style.borderColor='#9FD5BC';
      setTimeout(()=>{{b.textContent='Sao chép mã '+m;b.style.color='{NAVY}';b.style.borderColor='#D5DAE6'}},2500)}}
    function cu(){{const t=document.createElement('textarea');t.value=m;document.body.appendChild(t);t.select();
      try{{document.execCommand('copy');xong()}}catch(e){{}}t.remove()}}
    b.onclick=()=>{{navigator.clipboard&&navigator.clipboard.writeText?navigator.clipboard.writeText(m).then(xong,cu):cu()}};
    </script>""", height=44)


def _don_ma_het_han():
    """Mã hết hạn mà chưa máy Zalo nào dùng: bỏ mã khỏi màn hình (không để mã chết nằm đó), báo nhẹ ở mục Trợ lý."""
    ss.nh_ma, ss.nh_buoc_ma, ss.nh_ma_het = None, None, True


def _ma_dang_cho():
    """Mã đang hiện và còn chờ máy Zalo dùng: (mã, hạn) – không có thì None."""
    m = ss.get("nh_ma")
    return m if m and ss.get("nh_buoc_ma") == "hien" else None


def _dai_ma():
    """Dải nhắc trên cùng khi khách rời mục Trợ lý mà mã còn hạn (giống thanh "đang trong cuộc gọi"): bấm để quay lại xem mã.
    Liên kết xong thì đổi sang dải xanh báo thành công vài giây rồi tự tắt; hết hạn thì tự dọn."""
    m = _ma_dang_cho()
    if not m:
        return
    ma, han = m
    tt = may_chu().trang_thai_ma(ma) or {}
    with st.container(key="nh_dai_ma"):
        if tt.get("dung_luc"):
            if _time.time() - tt["dung_luc"] > 12:
                ss.nh_dai_tat = ma
                st.rerun()
            st.markdown(f"<div class='nh-dai xong'>{gd.icon('khien', '#0F5E44', 16)} Đã liên kết Trợ lý trên Zalo "
                        f"(máy •••{tt.get('may') or ''})</div>", unsafe_allow_html=True)
            return
        con = int(han - _time.time())
        if con <= 0:
            _don_ma_het_han()
            st.rerun()
        if st.button(f"Mã liên kết Zalo  {lk.hien_ma(ma)}  ·  còn {con // 60}:{con % 60:02d}", key="nut_dai_ma",
                     use_container_width=True):
            ss.nh_man, ss.nh_cuon_len = "tro_ly", True
            st.rerun()


_o_ma_tu_dong = _MANH(run_every=1)(_o_ma) if _MANH else _o_ma
_dai_ma_tu_dong = _MANH(run_every=1)(_dai_ma) if _MANH else _dai_ma


MO_TA_QUYEN = {  # mục tùy chọn → (tên hiện, trợ lý được làm gì)
    "so_no": ("Sổ nợ khách", "xem, ghi tạm, gạch nợ khách mua chịu (vẫn phải bấm xác nhận)"),
    "khoan_vay": ("Khoản vay", "xem kỳ trả, dư nợ, phí trả trễ (mỗi lần vẫn phải xác thực trong app)"),
    "loi_nhac": ("Lời nhắc", "đặt, xem, hủy lời nhắc và gửi tin nhắc đến hạn")}
DIEU_KHOAN_HTML = (
    "<div class='nh-the nh-ghi-chu dk'><b>Trước khi liên kết Trợ lý trên Zalo</b><br>"
    "• <b>Trợ lý đọc:</b> tiền vào, tiền ra của tài khoản kinh doanh để trả lời câu bạn hỏi; thêm các mục bạn chọn bên dưới.<br>"
    "• <b>Gửi cho AI</b> (mô hình ngôn ngữ của bên cung cấp ngoài ngân hàng): câu bạn hỏi và số liệu cần để trả lời. "
    "Tên người được thay bằng mã trước khi gửi.<br>"
    "• <b>Không bao giờ gửi AI:</b> họ tên chủ tài khoản, số tài khoản, mật khẩu, mã xác thực. Trợ lý không chuyển tiền.<br>"
    "• <b>Đổi ý lúc nào cũng được:</b> bật/tắt từng mục ở mục <b>Quyền của trợ lý</b>, hoặc <b>Rút lại đồng ý</b> "
    f"(mọi máy Zalo bị hủy liên kết ngay). Điều khoản {PHIEN_BAN_DIEU_KHOAN}.</div>")


def _o_dong_y(ma, sau):
    """Bước đồng ý (Luật Bảo vệ dữ liệu cá nhân: báo trước, xin đồng ý, cho chọn từng mục, cho rút lại)."""
    st.markdown(DIEU_KHOAN_HTML, unsafe_allow_html=True)
    with st.form("dong_y_tro_ly", border=False):
        chinh = st.checkbox("Tôi đồng ý cho trợ lý đọc tiền vào, tiền ra để trả lời tôi (bắt buộc)", key="dy_chinh")
        st.markdown("<div class='nh-ghi-chu'>Chọn thêm nếu muốn (không chọn vẫn dùng được trợ lý):</div>", unsafe_allow_html=True)
        chon = {k: st.checkbox(f"{MO_TA_QUYEN[k][0]}: {MO_TA_QUYEN[k][1]}", key=f"dy_{k}") for k in QUYEN_TUY_CHON}
        c1, c2 = st.columns(2)
        ok = c1.form_submit_button("Đồng ý và tiếp tục", type="primary", use_container_width=True)
        huy = c2.form_submit_button("Để sau", use_container_width=True)
    if huy:
        ss.nh_buoc_ma = None
        st.rerun()
    if ok:
        if not chinh:
            st.error("Cần đồng ý mục bắt buộc thì trợ lý mới trả lời được. Không đồng ý thì bạn vẫn dùng app bình thường.")
            return
        may_chu().dong_y(ma, chon)
        ss.nh_buoc_ma = sau
        st.rerun()


def _doi_quyen(ma, muc):
    may_chu().doi_quyen(ma, muc, bool(ss.get(f"q_{ma}_{muc}")))


def _o_quyen(ma, q):
    """Mục Quyền của trợ lý: bật/tắt từng mục, có hiệu lực ở tin nhắn sau; rút lại đồng ý."""
    st.markdown("<div class='nh-muc'>Quyền của trợ lý <small>đổi lúc nào cũng được</small></div>", unsafe_allow_html=True)
    if not q.get("dong_y"):
        st.markdown("<div class='nh-ghi-chu'>Bạn chưa chọn quyền cho trợ lý. Máy Zalo liên kết bằng mã phiếu của bản demo "
                    "đang dùng quyền mặc định (đủ các mục).</div>", unsafe_allow_html=True)
        st.button("Xem điều khoản và chọn quyền", key="nut_chon_quyen", use_container_width=True,
                  on_click=lambda: ss.update(nh_buoc_ma="dong_y_chi"))
        return
    st.markdown("<div class='nh-the' style='padding:6px 14px'><div class='nh-gd'><div class='nh-gd-ten'>Tiền vào, tiền ra"
                "<small>bắt buộc – việc chính của trợ lý</small></div><div class='nh-gd-tien'>Bật</div></div></div>",
                unsafe_allow_html=True)
    for k in QUYEN_TUY_CHON:
        ss.setdefault(f"q_{ma}_{k}", bool(q.get(k)))
        st.toggle(f"{MO_TA_QUYEN[k][0]} – {MO_TA_QUYEN[k][1]}", key=f"q_{ma}_{k}", on_change=_doi_quyen, args=(ma, k))
    luc = q.get("luc")
    st.markdown(f"<div class='nh-ghi-chu'>Đã đồng ý điều khoản {q.get('phien_ban') or ''}"
                + (f" lúc {datetime.fromtimestamp(luc):%H:%M %d/%m/%Y}" if luc else "")
                + ". Trợ lý gửi AI câu bạn hỏi và số liệu cần để trả lời; tên người được thay bằng mã; không gửi họ tên chủ "
                "tài khoản, số tài khoản, mật khẩu, mã xác thực.</div>", unsafe_allow_html=True)
    if not ss.get("nh_xac_nhan_rut"):
        st.button("Rút lại đồng ý", key="nut_rut_dong_y", use_container_width=True, on_click=lambda: ss.update(nh_xac_nhan_rut=True))
        return
    st.warning("Rút lại đồng ý: mọi máy Zalo của tài khoản bị hủy liên kết ngay; muốn dùng lại phải đồng ý và lấy mã mới.")
    c1, c2 = st.columns(2)
    if c1.button("Rút lại", key="nut_rut_that", type="primary", use_container_width=True):
        may_chu().rut_dong_y(ma)
        for k in QUYEN_TUY_CHON:
            ss.pop(f"q_{ma}_{k}", None)
        ss.nh_xac_nhan_rut, ss.nh_buoc_ma = False, None
        st.rerun()
    if c2.button("Không", key="nut_khong_rut", use_container_width=True):
        ss.nh_xac_nhan_rut = False
        st.rerun()


def man_tro_ly(ma):
    tk = sl.TAI_KHOAN[ma]
    sdt = lk.HO_LIEN_KET[ma]["sdt"]
    st.markdown("<div class='nh-muc'>Trợ lý trên Zalo</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-tro-ly'><b class='tieu-de'>Hỏi ngân hàng ngay trong Zalo</b>"
                "<div class='nh-co'><span>✓</span> Tiền vào chưa, hôm nay bán được bao nhiêu<br><span>✓</span> Nhắc lịch trả mối, "
                "lịch trả nợ<br><span>✓</span> Khoản vay (sau khi xác thực trong app), hướng dẫn dịch vụ</div>"
                "<div class='nh-khong'><span>✗</span> Không chuyển tiền<br><span>✗</span> Không xem số dư<br>"
                "<span>✗</span> Không bao giờ hỏi mật khẩu hay mã giao dịch</div></div>", unsafe_allow_html=True)
    buoc = ss.get("nh_buoc_ma")
    q = may_chu().quyen(ma)
    da_dong_y = q.get("dong_y") and q.get("phien_ban") == PHIEN_BAN_DIEU_KHOAN
    if buoc is None:
        if ss.pop("nh_ma_het", None):
            st.markdown("<div class='nh-ghi-chu nh-het'>Mã lúc nãy đã hết hạn mà chưa máy Zalo nào dùng nên em đã xóa khỏi màn hình. "
                        "Cần liên kết thì lấy mã mới nha.</div>", unsafe_allow_html=True)
        st.button("Lấy mã liên kết Zalo", key="nut_lay_ma", type="primary", use_container_width=True,
                  on_click=lambda: ss.update(nh_buoc_ma="mk" if da_dong_y else "dong_y"))
    elif buoc in ("dong_y", "dong_y_chi"):
        _o_dong_y(ma, "mk" if buoc == "dong_y" else None)
    elif buoc == "mk":
        with st.form("xac_nhan_mk", border=False):
            mk = st.text_input("Nhập lại mật khẩu để lấy mã", type="password")
            c1, c2 = st.columns(2)
            ok = c1.form_submit_button("Xác nhận", type="primary", use_container_width=True)
            huy = c2.form_submit_button("Hủy", use_container_width=True)
        if huy:
            ss.nh_buoc_ma = None
            st.rerun()
        if ok:
            if dung_mat_khau(mk):
                may_chu().ghi_dang_nhap(sdt, True, viec="lay_ma")
                ma_moi, han = may_chu().cap_ma(ma)
                ss.nh_ma, ss.nh_buoc_ma = (ma_moi, han), "hien"
                st.rerun()
            con = may_chu().ghi_dang_nhap(sdt, False, viec="lay_ma")
            if con:
                st.error(f"Mật khẩu chưa đúng. Còn {con} lần thử.")
            else:
                ss.nh_dn = None
                st.rerun()
    elif (may_chu().trang_thai_ma(ss.nh_ma[0]) or {}).get("dung_luc"):  # liên kết xong: màn thành công, khách tự chọn đi đâu tiếp
        tt = may_chu().trang_thai_ma(ss.nh_ma[0])
        st.markdown(f"<div class='nh-the nh-xong'><div class='vong'>{gd.icon('khien', '#0F5E44', 30)}</div>"
                    f"<b>Đã liên kết Trợ lý trên Zalo</b><div class='nh-dem'>Máy Zalo •••{tt.get('may') or ''} liên kết lúc "
                    f"{datetime.fromtimestamp(tt['dung_luc']):%H:%M}. Từ giờ "
                    "hỏi trợ lý ngay trong Zalo, không cần nhập lại mã. Mã vừa rồi không dùng được nữa.</div></div>",
                    unsafe_allow_html=True)
        st.button("Về trang chủ", key="nut_ve_trang_chu", type="primary", use_container_width=True,
                  on_click=lambda: ss.update(nh_man="trang_chu", nh_buoc_ma=None, nh_ma=None, nh_cuon_len=True))
        st.button("Liên kết thêm máy Zalo khác", key="nut_ma_moi", use_container_width=True,
                  on_click=lambda: ss.update(nh_buoc_ma="mk"))
    else:
        ma_lk, han = ss.nh_ma
        _o_ma_tu_dong(ma_lk, han)
        _nut_sao_chep(lk.hien_ma(ma_lk))
        st.markdown(f"<div class='nh-the nh-ghi-chu'><b>Trên điện thoại, mở Zalo:</b><br>1. Nhắn cho <b>{TEN_BOT}</b> "
                    f"(quét mã QR của đội).<br>2. Nhắn số điện thoại <b>{sdt[:4]} {sdt[4:7]} {sdt[7:]}</b>.<br>"
                    f"3. Nhắn mã liên kết ở trên (gửi chung một tin cũng được).<br>4. Trợ lý báo đã liên kết là xong, "
                    "lần sau không cần nhập lại.</div>", unsafe_allow_html=True)
        st.button("Lấy mã mới", key="nut_ma_moi", use_container_width=True, on_click=lambda: ss.update(nh_buoc_ma="mk"))
    if buoc not in ("dong_y", "dong_y_chi"):
        _o_quyen(ma, q)
    no = so_no(ma)
    st.markdown(f"<div class='nh-muc'>Sổ nợ khách ({len(no)} người) <small>ghi qua Trợ lý Zalo</small></div>", unsafe_allow_html=True)
    if no:
        st.markdown("<div class='nh-the' style='padding:4px 14px'>" + "".join(
            f"<div class='nh-gd'><div class='nh-gd-ten'>{x['ten']}<small>ghi từ {x['ngay_ghi']}"
            + (f" · {x['ghi_chu']}" if x.get("ghi_chu") else "") + f"</small></div><div class='nh-gd-tien'>{sl.tien(x['con_lai'])}</div></div>"
            for x in sorted(no, key=lambda y: -y["con_lai"])) + "</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Ghi và gạch nợ bằng cách nhắn Trợ lý trên Zalo (“chị Ba nợ 200 ngàn”, “chị Ba trả rồi”). "
                "Có khoản tiền vào đúng bằng số nợ, trợ lý hỏi có phải người đó trả không.</div>", unsafe_allow_html=True)
    ds = may_chu().thiet_bi(ma)
    st.markdown(f"<div class='nh-muc'>Máy Zalo đang liên kết ({len(ds)})</div>", unsafe_allow_html=True)
    if not ds:
        st.markdown("<div class='nh-ghi-chu'>Chưa có máy nào. Lấy mã ở trên để liên kết.</div>", unsafe_allow_html=True)
    for v in ds:
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.markdown(f"<div class='nh-gd-ten'>Zalo •••{v['may']}<small>hoạt động {luc_truoc(v.get('hoat_dong') or v['luc'])} · "
                    f"liên kết {datetime.fromtimestamp(v['luc']):%H:%M %d/%m}"
                    + (f" · {v['cach']}" if v.get('cach') else "") + "</small></div>", unsafe_allow_html=True)
        if c2.button("Hủy", key=f"huy_{v['may']}"):
            may_chu().huy_theo_may(ma, v["may"])
            st.rerun()
    if len(ds) > 1:
        if st.button("Hủy liên kết tất cả máy", key="huy_tat_ca", use_container_width=True):
            may_chu().huy_theo_may(ma, None)
            st.rerun()
    st.markdown("<div class='nh-ghi-chu'>Mất điện thoại hoặc bị chiếm Zalo: bấm <b>Hủy</b> ở đây, trợ lý ngừng trả lời máy đó "
                f"ngay. Hoặc gọi tổng đài 1800 0000 (số giả lập). Chủ tài khoản: {tk['ho_ten']}.</div>", unsafe_allow_html=True)


def man_tai_khoan(ma):
    s, _ = so_lieu_hien_tai(ma)
    tk, h = s["tai_khoan"], s["ho"]
    sdt = lk.HO_LIEN_KET[ma]["sdt"]
    st.markdown("<div class='nh-muc'>Tài khoản</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Họ tên</span><b>{tk['ho_ten']}</b></div>"
                f"<div class='nh-dong'><span>Số điện thoại</span><b>{sdt[:4]} {sdt[4:7]} {sdt[7:]}</b></div>"
                f"<div class='nh-dong'><span>Số tài khoản</span><b>{sl.stk_dep(tk['stk'])}</b></div>"
                f"<div class='nh-dong'><span>Hộ kinh doanh</span><b>{h['nghe']}</b></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-muc'>Hoạt động gần đây <small>đăng nhập, liên kết Zalo</small></div>", unsafe_allow_html=True)
    nk = may_chu().nhat_ky(ma, 8)
    if nk:
        st.markdown("<div class='nh-the' style='padding:2px 14px'>" + "".join(
            f"<div class='nh-gd'><div class='gd-icon' style='background:{ICON_SU_KIEN.get(e['loai'], ICON_SU_KIEN['khac'])[2]}'>"
            f"{gd.icon(*ICON_SU_KIEN.get(e['loai'], ICON_SU_KIEN['khac'])[:2], 18)}</div>"
            f"<div class='nh-gd-ten nh-sk'>{e['mo_ta']}<small>{luc_truoc(e['luc'])}</small></div></div>" for e in nk)
            + "</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='nh-ghi-chu'>Chưa có hoạt động nào.</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Thấy hoạt động lạ (máy Zalo lạ, nhập sai mã mà không phải bạn): vào <b>Trợ lý</b> "
                "hủy liên kết máy đó, hoặc gọi tổng đài 1800 0000 (số giả lập).</div>", unsafe_allow_html=True)
    if st.button("Đăng xuất", key="nut_dang_xuat", use_container_width=True):
        for k in ("nh_dn", "nh_man", "nh_ma", "nh_buoc_ma", "nh_hien_so_du", "nh_xac_nhan_rut", "nh_ma_het", "nh_dai_tat"):
            ss.pop(k, None)
        st.rerun()
    st.markdown("<div class='nh-ghi-chu'>Ngân hàng Demo là ngân hàng giả định; mọi số liệu là giả lập. App thật dùng sinh trắc "
                "học hoặc Smart OTP; bản demo dùng mật khẩu vì chạy trên máy tính.</div>", unsafe_allow_html=True)


ICON_SU_KIEN = {  # loại sự kiện → (icon, màu nét, màu nền)
    "dang_nhap": ("nguoi", gd.NAVY, "#E7EBF4"), "cap_ma": ("tro_ly", "#8A5A00", "#FCEBC8"),
    "lien_ket": ("khien", gd.XANH_LA, "#E3F4EC"), "dang_nhap_sai": ("khien", "#B4530C", "#FDF0E4"),
    "lien_ket_sai": ("khien", "#B4530C", "#FDF0E4"), "khoa_dang_nhap": ("khien", gd.DO, "#FBE7E3"),
    "khoa_lien_ket": ("khien", gd.DO, "#FBE7E3"), "huy_app": ("dang_xuat", "#4B5563", "#EEF0F3"),
    "huy_zalo": ("dang_xuat", "#4B5563", "#EEF0F3"), "dong_y": ("khien", gd.NAVY, "#E7EBF4"),
    "doi_quyen": ("khien", gd.NAVY, "#E7EBF4"), "rut_dong_y": ("dang_xuat", "#4B5563", "#EEF0F3"),
    "khac": ("khien", "#4B5563", "#EEF0F3")}


def luc_truoc(epoch):
    """Giờ của sự kiện kiểu app ngân hàng: vừa xong / 5 phút trước / 14:05 / 14:05 12/12."""
    t, bay_gio = datetime.fromtimestamp(epoch), datetime.now()
    giay = (bay_gio - t).total_seconds()
    if giay < 60:
        return "vừa xong"
    if giay < 3600:
        return f"{int(giay // 60)} phút trước"
    return f"{t:%H:%M}" + ("" if t.date() == bay_gio.date() else f" {t:%d/%m}")


MAN = {"trang_chu": man_trang_chu, "lich_su": man_lich_su, "khoan_vay": man_khoan_vay, "tiet_kiem": man_tiet_kiem,
       "chuyen_tien": man_chuyen_tien, "nhan_tien": man_nhan_tien, "tro_ly": man_tro_ly, "tai_khoan": man_tai_khoan}
NAV = (("trang_chu", "Trang chủ"), ("lich_su", "Lịch sử"), ("tro_ly", "Trợ lý"), ("tai_khoan", "Tài khoản"))

# ------------------------------------------------------------------ dựng trang
st.markdown(CSS, unsafe_allow_html=True)
ma_dn = ss.get("nh_dn")
man = ss.get("nh_man", "trang_chu")
with st.container(key="nh_khung"):
    st.markdown(f"<div class='nh-trang-thai'><span>{datetime.now(sl.TZ):%H:%M}</span><span class='nh-tai'></span>"
                f"{gd.THANH_TRANG_THAI}</div><div class='nh-dau'><div class='nh-logo'>ND</div>"
                "<div class='nh-ten-nh'>Ngân hàng Demo</div><span class='nh-mo-phong'>Bản mô phỏng</span></div>",
                unsafe_allow_html=True)
    with st.container(key="nh_than", border=False):
        try:
            if not ma_dn:
                man_dang_nhap()
            else:
                if man != "tro_ly" and _ma_dang_cho() and ss.get("nh_dai_tat") != _ma_dang_cho()[0]:
                    _dai_ma_tu_dong()
                MAN.get(man, man_trang_chu)(ma_dn)
        except OSError:  # máy chủ giả lập bận quá lâu (tệp bị giữ) → báo nhẹ nhàng, không hiện lỗi đỏ giữa buổi demo
            st.warning("Máy chủ ngân hàng đang bận, thử lại sau vài giây nha.")
            st.button("Thử lại", key="nut_thu_lai")
    if ma_dn:
        st.markdown(gd.nav_dang_chon(man if man in dict(NAV) else "trang_chu"), unsafe_allow_html=True)
        with st.container(horizontal=True, key="nh_nav"):
            for k, nhan in NAV:
                st.button(nhan, key=f"nav_{k}", on_click=di, args=(k,))
if ss.pop("nh_cuon_len", None):
    with st.container(key="nh_cuon"):
        ss.nh_lan_cuon = ss.get("nh_lan_cuon", 0) + 1  # nội dung khác mỗi lần → trình duyệt nạp lại iframe, script chạy lại
        st.iframe(f"<script>/*{ss.nh_lan_cuon}*/const t=parent.document.querySelector('.st-key-nh_than');if(t)t.scrollTop=0;"
                  "</script>", height=1)
st.markdown("<div class='nh-chu-thich'>Bản mô phỏng app ngân hàng – Ngân hàng Demo là tên giả định, dữ liệu 100% giả lập.<br>"
            "Đội Xì Mi · AIC 2026</div>", unsafe_allow_html=True)
