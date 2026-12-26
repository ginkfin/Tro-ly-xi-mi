"""APP NGÂN HÀNG A – app riêng mô phỏng app ngân hàng của "Ngân hàng A" (ngân hàng giả định, dữ liệu giả lập).

Chạy:  streamlit run app_ngan_hang.py --server.port 8502      (hoặc bấm đúp chay_app_ngan_hang.bat / chay_demo_zalo.bat)

- Đăng nhập bằng số điện thoại + mật khẩu (mô phỏng; sai 5 lần khóa 10 phút).
- Trang chủ: số dư (mặc định ẩn), tiền vào hôm nay, chức năng nhanh, giao dịch gần đây. Lịch sử, khoản vay, tiết kiệm.
- "Trợ lý trên Zalo": nhập lại mật khẩu → cấp MÃ LIÊN KẾT (chữ + số, 5 phút tính từ lúc bấm, dùng một lần) qua máy chủ ngân
  hàng giả lập (may_chu_gia_lap.py – tệp dùng chung với bot Zalo trên cùng laptop); xem và hủy các máy Zalo đang liên kết.
- Dùng chung dữ liệu 3 hộ mẫu với bot và đọc mốc dàn dựng của bot → giao dịch trong app khớp câu trả lời của bot.
- Chế độ bên thứ ba: TRANG ỦY QUYỀN của ngân hàng (luồng chuyển hướng, Thông tư 64 Phụ lục 01 mục 3). Khách bấm đường dẫn Xì
  Mi gửi trên Zalo → trang này mở với ?nh=…&response_type=code&client_id=…&state=…&code_challenge=… → khách đăng nhập ngân
  hàng, xem Xì Mi xin gì, bấm Đồng ý / Từ chối → ngân hàng chuyển trình duyệt của khách về hòm thư đã đăng ký của Xì Mi
  (hom_thu_xi_mi.py, chạy chung với bot) kèm mã ủy quyền.
- ĐIỆN THOẠI GIẢ LẬP (giao diện điện thoại, chế độ bên thứ ba – giao_dien_dt.py): màn hình chính có app Ngân hàng A/B/C và
  Tin nhắn; thông báo trượt từ trên xuống kèm tiếng "ting" khi ngân hàng nhắn mã (C) hay app ngân hàng có yêu cầu chờ duyệt (B);
  bấm đường dẫn kết nối của Ngân hàng A trên laptop → app Ngân hàng A tự mở trên điện thoại giả lập (như đường dẫn mở app).
- Hai giao diện, chọn bằng nút trên đầu trang (nhớ trong địa chỉ trang: ?gd=may_tinh): ĐIỆN THOẠI (khung điện thoại, mặc
  định – trên điện thoại thật thì tràn màn hình) và MÁY TÍNH (kiểu ngân hàng điện tử trên web: app rộng, thanh chức năng
  nằm ngang, trang chủ hai cột). Hai giao diện dùng chung màn hình, dữ liệu và nút bấm.
"""
import hashlib
import hmac
import html
import os
import time as _time
import urllib.request
from datetime import datetime, timedelta

import streamlit as st

import dong_tien as dtn
import giao_dien_dt as gdt
import giao_dien_nh as gd
import lien_ket as lk
import so_lieu_ngan_hang as sl
import sao_ke as sk
from may_chu_gia_lap import PHIEN_BAN_DIEU_KHOAN, QUYEN_TUY_CHON, MayChu
from open_api_gia_lap import ten_tren_tk  # noqa: E402
from open_api_gia_lap import (KIEU_DONG_Y, NGAN_HANG_GL, NH_CHINH, PHAM_VI_HO_TRO, TAI_KHOAN_NH, TEN_KIEU_DONG_Y, TK_DINH_DANH,
                              LoiApi, OpenApiGiaLap, ngan_hang_nhan, tach_theo_ngan_hang, ten_nh)

THU_MUC = os.path.dirname(os.path.abspath(__file__))
# cùng chỗ với bot (kenh_zalo.THU_MUC_DL); bộ kiểm thử trỏ sang thư mục tạm để không đụng liên kết thật
THU_MUC_MAY_CHU = os.environ.get("THU_MUC_MAY_CHU_DEMO") or os.path.join(THU_MUC, "du_lieu_zalo")
# Mật khẩu demo chung cho 3 tài khoản: "Demo@2026" (hiện ở màn đăng nhập). Chỉ lưu dạng băm PBKDF2.
MUOI, BAM_MAT_KHAU = b"ngan-hang-demo-muoi", "3c8ea8c475c502af13a733a9da8451acf5e2c1296c026930a63ee243b6bf43a9"
MAT_KHAU_DEMO_HIEN = "Demo@2026"
TEN_BOT = "Bot Trợ lý Ngân hàng A"
# Chế độ bên thứ ba (mặc định, như bot): một app đóng vai app của 3 ngân hàng giả lập (chọn ngân hàng khi đăng nhập), có màn
# "Ứng dụng được phép xem" để khách duyệt / thu hồi quyền xem của Xì Mi. XI_MI_CHE_DO=ngan_hang → app Vòng 2 nguyên bản.
BTB = (os.environ.get("XI_MI_CHE_DO") or "ben_thu_ba") == "ben_thu_ba"
LOGO_NH = {"a": ("NA", "linear-gradient(145deg, #F2B95A, #D98E04)"), "b": ("NB", "linear-gradient(145deg, #F28DB2, #B0306A)"),
           "c": ("NC", "linear-gradient(145deg, #8BCB6A, #2F7D32)")}

st.set_page_config(page_title="Ngân hàng A – bản mô phỏng", page_icon="🏦", layout="centered",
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


def _gd_cua_nh(now, moc):
    """Tiền vào (mọi hộ) tới `now`. Bên thứ ba: chỉ phần vào tài khoản ở Ngân hàng A (phần còn lại ở B, C)."""
    g = sl.tien_vao(now, moc)
    return g[ngan_hang_nhan(g) == NH_CHINH].reset_index(drop=True) if BTB else g


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def _so_lieu(ma, phut_iso, moc_iso):
    now = datetime.fromisoformat(phut_iso)
    moc = datetime.fromisoformat(moc_iso) if moc_iso else None
    return sl.so_lieu(ma, now, moc, gd=_gd_cua_nh(now, moc) if BTB else None)


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def _thu_chi_thang(ma, phut_iso, moc_iso):
    now = datetime.fromisoformat(phut_iso)
    moc = datetime.fromisoformat(moc_iso) if moc_iso else None
    return dtn.dong_tien(ma, _gd_cua_nh(now, moc), now, "thang_nay")  # giữ _thu/_chi_phi để vẽ thanh tỷ lệ


def _nguon_open_api(den):
    """Dữ liệu "trong các ngân hàng" tới thời điểm den – cùng nguồn, cùng mốc dàn dựng với bot."""
    return sl.tien_vao(den, sl.moc_cua_bot(may_chu().doc_moc(), den))


@st.cache_resource
def api_nh():
    return OpenApiGiaLap(may_chu(), _nguon_open_api)


@st.cache_data(ttl=60, max_entries=12, show_spinner=False)
def _tho_nh(ma, nh, phut_iso, moc_iso):
    now = datetime.fromisoformat(phut_iso)
    moc = datetime.fromisoformat(moc_iso) if moc_iso else None
    tho = tach_theo_ngan_hang(sl.tien_vao(now, moc), den=now)
    return tho[(tho["ho"] == ma) & (tho["nh"] == nh)].sort_values("thoi_gian", ascending=False).reset_index(drop=True)


def tho_hien_tai(ma, nh):
    """Giao dịch của tài khoản hộ `ma` tại ngân hàng phụ `nh` (B, C), mới nhất trước."""
    demo = may_chu().doc_moc()
    now = sl.gio_hien_tai(demo)
    moc = sl.moc_cua_bot(demo, now)
    return _tho_nh(ma, nh, now.replace(second=59, microsecond=0).isoformat(), moc.isoformat() if moc else None), now


def nh_dang_dung():
    return ss.get("nh_nh") or NH_CHINH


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
def man_dang_nhap(nh_co_dinh=None):
    nh = nh_co_dinh or NH_CHINH
    if BTB and not nh_co_dinh:
        nh = st.radio("Đăng nhập vào app của", list(NGAN_HANG_GL), format_func=ten_nh, key="dn_nh", horizontal=True) or NH_CHINH
    st.markdown(f"<div class='dn-hero'><div class='logo' style='background:{LOGO_NH[nh][1]}'>{LOGO_NH[nh][0]}</div>"
                f"<h3>{ten_nh(nh)}</h3><p>" + ("Ngân hàng của hộ kinh doanh nhỏ" if nh == NH_CHINH else
                                               "Ngân hàng giả lập thứ " + ("hai" if nh == "b" else "ba"))
                + "</p></div>", unsafe_allow_html=True)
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
            if nh not in TAI_KHOAN_NH.get(lk.tim_ho(sdt), {}):
                st.error(f"Số điện thoại này chưa mở tài khoản ở {ten_nh(nh)}. Chọn ngân hàng khác ở trên nha.")
                return
            ss.nh_dn, ss.nh_man, ss.nh_hien_so_du, ss.nh_buoc_ma, ss.nh_nh = lk.tim_ho(sdt), "trang_chu", False, None, nh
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


def may_tinh():
    """Đang dùng giao diện máy tính (kiểu ngân hàng điện tử trên web)."""
    return ss.get("nh_gd") == "may_tinh"


def hai_cot():
    """Giao diện máy tính: (cột trái, cột phải). Điện thoại: một cột (cùng một chỗ chứa cho cả hai)."""
    if may_tinh():
        return st.columns([1.05, 1], gap="large")
    c = st.container()
    return c, c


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
    trai, phai = hai_cot()
    trai.button("Ẩn số dư" if hien else "Hiện số dư", key="nut_so_du", help="Ẩn/hiện số dư",
                on_click=lambda: ss.update(nh_hien_so_du=not ss.get("nh_hien_so_du")))
    so_du = sl.tien(s["so_du"]) if hien else "•••••••• đ"
    trai.markdown(gd.so_du_dang_hien(hien) + f"<div class='nh-the-tk'><span class='tk-chu'>{tk['ho_ten']}</span>"
                f"<div class='tk-loai'>Tài khoản kinh doanh</div>"
                f"<div class='tk-stk'>{sl.stk_dep(tk['stk'])} {gd.icon('sao_chep', '#FFFFFF', 14)}</div>"
                f"<div class='tk-nhan'>Số dư khả dụng</div><div class='nh-so-du'>{so_du}</div>"
                f"<div class='tk-duoi'><div class='vao-nay'>Tiền vào hôm nay<b>+{sl.tien(s['vao_hom_nay'])}</b>"
                f"{s['so_khoan_hom_nay']} khoản · cập nhật {now:%H:%M}</div>{gd.sparkline(bay_ngay)}</div></div>",
                unsafe_allow_html=True)
    with trai.container(horizontal=True, key="nh_luoi"):
        for khoa, nhan, man in (("o_chuyen", "Chuyển tiền", "chuyen_tien"), ("o_nhan", "Nhận tiền", "nhan_tien"),
                                ("o_lich_su", "Lịch sử", "lich_su"), ("o_vay", "Khoản vay", "khoan_vay"),
                                ("o_tiet_kiem", "Tiết kiệm", "tiet_kiem"),
                                ("o_ung_dung", "Ứng dụng xem", "ung_dung") if BTB else ("o_tro_ly", "Trợ lý Zalo", "tro_ly")):
            st.button(nhan, key=khoa, on_click=di, args=(man,))
    so_tb = len(may_chu().thiet_bi(ma))
    if not BTB:  # bên thứ ba: Xì Mi không phải trợ lý của ngân hàng → app ngân hàng không quảng cáo, không cấp mã liên kết
        trai.markdown("<div class='nh-tro-ly tl-banner'><div class='bieu-tuong'>" + gd.icon("tro_ly", "#8A5A00", 26) + "</div>"
                      "<div class='noi-dung'><b class='tieu-de'>Trợ lý trên Zalo</b>"
                      + ("Hỏi tiền vào, lời lỗ, sổ nợ khách, lịch trả nợ ngay trong Zalo." if so_tb else
                         "Hỏi “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa” ngay trong Zalo. Bấm <b>Trợ lý Zalo</b> để lấy mã liên kết.")
                      + (f"<br><span class='tl-trang-thai bat'><i></i>Đang liên kết với {so_tb} máy Zalo</span>" if so_tb else
                         "<br><span class='tl-trang-thai'><i></i>Chưa liên kết</span>") + "</div></div>", unsafe_allow_html=True)
    if BTB:
        with trai:
            _the_ung_dung(ma, NH_CHINH)
    tc = thu_chi_thang(ma)
    if not tc.get("chua_toi") and not tc.get("ngoai_khoang"):
        thu, chi = tc.get("_thu") or 0, tc.get("_chi_phi") or 0
        pt_chi = 0 if not thu else min(100, round(chi / thu * 100))
        phai.markdown(f"<div class='nh-the'><div class='nh-muc' style='margin:0'>Thu chi {tc['ky']} <small>qua tài khoản</small></div>"
                    f"<div class='tc-thanh'><div class='chi' style='width:{pt_chi}%'></div><div class='con' style='width:{100 - pt_chi}%'></div></div>"
                    "<div class='tc-chu-giai'><span><i style='background:#F0A35A'></i>Chi phí</span>"
                    f"<span><i style='background:{gd.XANH_LA}'></i>Còn lại</span></div>"
                    f"<div class='nh-dong'><span>Tiền bán hàng vào</span><b class='nh-vao'>{tc['tien_ban_hang_vao_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Chi phí kinh doanh</span><b>{tc['chi_phi_kinh_doanh_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Còn lại</span><b>{tc['chenh_lech_thu_tru_chi_phi_hien_thi']}</b></div>"
                    "<div class='nh-ghi-chu' style='margin-top:6px'>Không phải lợi nhuận: chưa gồm tiền mặt, hàng tồn. "
                    "Rút tiền mặt, trả gốc vay không tính là chi phí.</div></div>", unsafe_allow_html=True)
    with phai:
        st.markdown("<div class='nh-muc'>Giao dịch gần đây</div>", unsafe_allow_html=True)
        ve_gd(s["giao_dich"][:8 if may_tinh() else 6], hom_nay=now.date())
        st.button("Xem tất cả giao dịch", key="nut_xem_het", on_click=di, args=("lich_su",), use_container_width=True)


def nut_tai_sao_ke(ma, nh, so_ngay, key):
    """Nút "Tải sao kê (Excel)" như app ngân hàng thật: file .xlsx của tài khoản hộ `ma` ở ngân hàng `nh` trong `so_ngay` + 1 ngày gần
    nhất. Gửi file này vào Zalo: ngân hàng đang nối với Xì Mi → Xì Mi đối soát; chưa nối → Xì Mi đọc và ghi doanh thu."""
    b, now = tho_hien_tai(ma, nh)
    b = b[(now.date() - b["thoi_gian"].dt.date).map(lambda d: d.days) <= so_ngay] if len(b) else b
    if not len(b):
        return
    ds = [dict(thoi_gian=r.thoi_gian.to_pydatetime(), so_tien=int(r.so_tien), noi_dung=str(r.noi_dung or ""),
               ten_doi_ung=str(r.ten_doi_ung or ""), nh_doi_ung=str(r.nh_doi_ung or ""), ma_gd=str(r.ma_gd)) for r in b.itertuples()]
    tu = datetime.combine((now - timedelta(days=so_ngay)).date(), datetime.min.time())
    st.download_button("📥 Tải sao kê (Excel)", sk.tao_xlsx(ten_nh(nh), ten_tren_tk(ma), TAI_KHOAN_NH[ma][nh], ds, tu, now),
                       file_name=f"Sao_ke_{sk.ten_tep_ascii(ten_nh(nh))}_{now:%d-%m-%Y}.xlsx", key=key, use_container_width=True,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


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
    if BTB:
        nut_tai_sao_ke(ma, NH_CHINH, so_ngay, "nut_sao_ke_xlsx")
    elif ds:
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
    st.markdown("<div class='nh-ghi-chu'>Tiền trả nợ tự trích từ tài khoản kinh doanh vào ngày đến hạn. " + (
                "Ngân hàng A nhắc trước 3 ngày qua tin nhắn." if BTB else
                "Trợ lý trên Zalo nhắc trước 3 ngày (không nêu số tiền trong tin nhắc).") + "</div>", unsafe_allow_html=True)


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
                "<span class='nh-ghi-chu'>Lãi suất giả lập của Ngân hàng A. Bản mô phỏng không mở sổ tiết kiệm thật.</span>"
                "</div>", unsafe_allow_html=True)


def man_chuyen_tien(ma):
    st.markdown("<div class='nh-muc'>Chuyển tiền</div>", unsafe_allow_html=True)
    if BTB:
        st.markdown("<div class='nh-the nh-ghi-chu'>Bản mô phỏng <b>không có chức năng chuyển tiền</b>. App demo chỉ tập trung "
                    "vào xem tài khoản và quản lý <b>ứng dụng được phép xem</b>.<br><br>Ứng dụng bên thứ ba như Xì Mi chỉ được "
                    "<b>xem</b>, không chuyển tiền được: mọi lệnh chuyển tiền phải làm trong app ngân hàng, có xác thực.</div>",
                    unsafe_allow_html=True)
        return
    st.markdown("<div class='nh-the nh-ghi-chu'>Bản mô phỏng <b>không có chức năng chuyển tiền</b>. App demo chỉ tập trung "
                "vào xem tài khoản và bật <b>Trợ lý trên Zalo</b>.<br><br>Trợ lý trên Zalo cũng <b>không bao giờ chuyển tiền</b>: "
                "mọi lệnh chuyển tiền phải làm trong app ngân hàng, có xác thực.</div>", unsafe_allow_html=True)


def man_nhan_tien(ma):
    s, _ = so_lieu_hien_tai(ma)
    tk = s["tai_khoan"]
    st.markdown("<div class='nh-muc'>Nhận tiền</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Chủ tài khoản</span><b>{tk['ho_ten']}</b></div>"
                f"<div class='nh-dong'><span>Số tài khoản</span><b>{sl.stk_dep(tk['stk'])}</b></div>"
                f"<div class='nh-dong'><span>Ngân hàng</span><b>Ngân hàng A</b></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Khách chuyển vào tài khoản này thì " + ("Xì Mi (nếu bạn cho xem) " if BTB else
                "Trợ lý trên Zalo ") + "trả lời được ngay “khoản … vô chưa”. Bản mô phỏng không tạo mã QR thật.</div>",
                unsafe_allow_html=True)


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


# ------------------------------------------------------------------ bên thứ ba (Thông tư 64/2024/TT-NHNN)
def _sdt_ho(ma):
    return lk.HO_LIEN_KET[ma]["sdt"]


def _ds_dong_y(ma, nh):
    try:
        return api_nh().ds_dong_y_cua_khach(nh, _sdt_ho(ma))
    except LoiApi:
        return []


def _ngay(epoch):
    return f"{datetime.fromtimestamp(epoch):%d/%m/%Y}"


def _the_ung_dung(ma, nh):
    """Thẻ ở trang chủ: số ứng dụng đang được phép xem (bấm vào để xem, thu hồi)."""
    dang = [x for x in _ds_dong_y(ma, nh) if x["trang_thai"] == "da_duyet"]
    st.button(f"Ứng dụng được phép xem ({len(dang)})", key="nut_ung_dung_tc", use_container_width=True,
              on_click=di, args=("ung_dung",))


def _gop_nhat_ky(nk):
    """Mỗi câu trả lời Xì Mi đọc vài lần liền (danh sách tài khoản, lịch sử từng tài khoản) → gộp các lần trong cùng một phút
    thành một dòng cho dễ đọc; vẫn ghi đủ số lần."""
    out = []
    for x in nk:  # mới nhất trước
        phut = int(x["luc"] // 60)
        if out and out[-1]["phut"] == phut and out[-1]["ben_thu_ba"] == x["ben_thu_ba"]:
            if x["viec"] not in out[-1]["viec"]:
                out[-1]["viec"].append(x["viec"])
            out[-1]["so_lan"] += x.get("so_lan", 1)
        else:
            out.append(dict(phut=phut, luc=x["luc"], ben_thu_ba=x["ben_thu_ba"], viec=[x["viec"]], so_lan=x.get("so_lan", 1)))
    return out


def man_ung_dung(ma):
    nh = nh_dang_dung()
    sdt = _sdt_ho(ma)
    st.markdown("<div class='nh-muc'>Ứng dụng được phép xem</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-ghi-chu'>Ứng dụng của bên thứ ba bạn cho phép xem dữ liệu tài khoản tại {ten_nh(nh)} qua "
                "<b>Open API</b> (Thông tư 64/2024/TT-NHNN). Họ <b>chỉ xem</b>: không chuyển tiền, không thanh toán được. "
                "Bạn thu hồi lúc nào cũng được.<br>Muốn cho một ứng dụng xem: bắt đầu từ chính ứng dụng đó (ví dụ nhắn Xì Mi "
                "“kết nối ngân hàng”) – " + {
                    "chuyen_huong": "ứng dụng gửi đường dẫn mở app / trang của ngân hàng, bạn đăng nhập và bấm Đồng ý ở đó.",
                    "tren_app": f"ứng dụng gửi yêu cầu tới app {ten_nh(nh)}, bạn chọn đúng số khớp ứng dụng đưa và nhập PIN để duyệt.",
                    "otp": f"{ten_nh(nh)} nhắn mã tới số điện thoại bạn đăng ký; chỉ đưa mã cho ứng dụng nếu tin nhắn ghi đúng ứng dụng "
                           "và ghi là XEM."}[KIEU_DONG_Y.get(nh, "chuyen_huong")] + "</div>", unsafe_allow_html=True)
    ds = _ds_dong_y(ma, nh)
    bay_gio = _time.time()
    bao = ss.pop("nh_bao", None)
    if bao:
        st.success(bao)
    dang = [x for x in ds if x["trang_thai"] == "da_duyet"]
    st.markdown(f"<div class='nh-muc'>Đang được phép xem ({len(dang)})</div>", unsafe_allow_html=True)
    if not dang:
        st.markdown("<div class='nh-ghi-chu'>Chưa có ứng dụng nào.</div>", unsafe_allow_html=True)
    for x in dang:
        con_ngay = max(0, int((x["het_han"] - bay_gio) // 86400))
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.markdown(f"<div class='nh-gd-ten nh-sk'>{x['ben_thu_ba']}<small>Xem {', '.join(PHAM_VI_HO_TRO[p] for p in x['pham_vi'])}"
                    f"</small><small>Đồng ý {_ngay(x['luc_duyet'])} · {TEN_KIEU_DONG_Y.get(x.get('cach') or 'chuyen_huong', '')}</small>"
                    f"<small>Hết hạn {_ngay(x['het_han'])} (còn {con_ngay} ngày)</small></div>",
                    unsafe_allow_html=True)
        if ss.get("nh_xn_thu_hoi") == x["ma_dong_y"]:
            c2.empty()
            st.warning(f"Thu hồi quyền xem của {x['ben_thu_ba']}? Ngân hàng hủy token ngay, {x['ben_thu_ba']} không đọc được nữa.")
            k1, k2 = st.columns(2)
            if k1.button("Thu hồi", key=f"thu_hoi_that_{x['ma_dong_y']}", type="primary", use_container_width=True):
                api_nh().thu_hoi(nh, ma_dong_y=x["ma_dong_y"], sdt=sdt, boi="khach")
                ss.nh_xn_thu_hoi, ss.nh_bao = None, f"Đã thu hồi quyền xem của {x['ben_thu_ba']}."
                st.rerun()
            if k2.button("Không", key=f"khong_thu_hoi_{x['ma_dong_y']}", use_container_width=True):
                ss.nh_xn_thu_hoi = None
                st.rerun()
        elif c2.button("Thu hồi", key=f"thu_hoi_{x['ma_dong_y']}"):
            ss.nh_xn_thu_hoi = x["ma_dong_y"]
            st.rerun()
    nk = _gop_nhat_ky(api_nh().nhat_ky_truy_cap(nh, sdt, 60))[:8]
    TEN_VIEC = {"ds_tai_khoan": "danh sách tài khoản", "chi_tiet_tai_khoan": "chi tiết tài khoản",
                "lich_su_giao_dich": "lịch sử giao dịch"}
    st.markdown("<div class='nh-muc'>Nhật ký truy cập <small>ngân hàng tự ghi</small></div>",
                unsafe_allow_html=True)
    if nk:
        thu_tu = list(TEN_VIEC)

        def dong(x):
            viec = ", ".join(TEN_VIEC.get(v, v) for v in sorted(x["viec"], key=lambda v: thu_tu.index(v) if v in thu_tu else 9))
            lan = f" · {x['so_lan']} lần" if x["so_lan"] > 1 else ""
            return (f"<div class='nh-gd'><div class='nh-gd-ten'>{x['ben_thu_ba']} đọc {viec}"
                    f"<small>{luc_truoc(x['luc'])}{lan}</small></div></div>")
        st.markdown("<div class='nh-the' style='padding:2px 14px'>" + "".join(dong(x) for x in nk) + "</div>",
                    unsafe_allow_html=True)
    else:
        st.markdown("<div class='nh-ghi-chu'>Chưa có lần truy cập nào.</div>", unsafe_allow_html=True)
    cu = [x for x in ds if x["trang_thai"] in ("tu_choi", "da_thu_hoi", "het_han", "khong_hoan_tat")][:5]
    if cu:
        TEN_TT = {"tu_choi": "đã từ chối", "da_thu_hoi": "đã thu hồi", "het_han": "hết hạn",
                  "khong_hoan_tat": "chưa hoàn tất (ứng dụng không nhận quyền kịp)"}
        st.markdown("<div class='nh-muc'>Đã kết thúc</div>", unsafe_allow_html=True)
        st.markdown("<div class='nh-ghi-chu'>" + "<br>".join(f"{x['ben_thu_ba']} · {TEN_TT[x['trang_thai']]} · tạo {_ngay(x['luc_tao'])}"
                                                            for x in cu) + "</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Chỉ bên thứ ba <b>đã ký hợp đồng Open API</b> với ngân hàng mới gửi được yêu cầu. Ngân hàng "
                "không đưa mật khẩu cho ai: bên thứ ba chỉ nhận một <b>token</b> có hạn, đúng phạm vi bạn đồng ý.</div>",
                unsafe_allow_html=True)


# ------------------------------------------------------------------ trang ủy quyền (luồng chuyển hướng, Phụ lục 01 mục 3)
TS_UY_QUYEN = ("response_type", "client_id", "redirect_uri", "scope", "state", "code_challenge", "code_challenge_method")


def _nhan_yeu_cau_uy_quyen():
    """Địa chỉ trang có tham số ủy quyền (khách bấm đường dẫn của bên thứ ba) → giữ yêu cầu trong phiên để đi qua các bước."""
    if not BTB or not (st.query_params.get("response_type") or st.query_params.get("client_id")):
        return
    ts = {k: st.query_params.get(k) for k in TS_UY_QUYEN}
    nh = st.query_params.get("nh")
    if (ss.get("uq") or {}).get("tham_so") != ts:  # đường dẫn mới → bắt đầu lại từ bước đăng nhập
        ss.uq = dict(nh=nh if nh in NGAN_HANG_GL else NH_CHINH, tham_so=ts, buoc="dang_nhap", ho=None, ket_qua=None)


def _xong_uy_quyen(ket_qua):
    """Ngân hàng xong phần của mình: giữ kết quả để hiện trang "đang chuyển bạn về", bỏ tham số ủy quyền khỏi địa chỉ trang
    (làm mới trang không chạy lại yêu cầu). Trang đó bảo trình duyệt mở địa chỉ chuyển về (hòm thư Xì Mi) sau 1 giây."""
    ss.uq["ket_qua"] = ket_qua
    st.query_params.from_dict({"gd": ss.nh_gd})


def _che_ma(url):
    """Hiện địa chỉ chuyển về nhưng che mã ủy quyền, state (chỉ để giám khảo thấy cơ chế)."""
    goc, _, q = url.partition("?")
    phan = []
    for cap in q.split("&"):
        k, _, v = cap.partition("=")
        phan.append(f"{k}={v[:4]}…" if k in ("code", "state") else cap)
    return goc + "?" + "&".join(phan)


def man_uy_quyen():
    uq = ss.uq
    nh = uq["nh"]
    kq = uq.get("ket_qua")
    if kq:
        ok = kq["loai"] == "dong_y"
        if ok:
            st.success(f"Đã đồng ý cho {kq['ben_thu_ba']} xem đến {_ngay(kq['het_han'])}.")
        else:
            st.info(f"Đã {'hủy' if kq['loai'] == 'huy' else 'từ chối'}. {kq['ben_thu_ba']} không xem được gì ở {ten_nh(nh)}.")
        # chuyển trình duyệt về hòm thư của bên thứ ba (địa chỉ đã đăng ký) – thẻ meta refresh, 1 giây để kịp đọc dòng trên
        st.markdown(f'<meta http-equiv="refresh" content="1;url={html.escape(kq["chuyen_ve"], quote=True)}">',
                    unsafe_allow_html=True)
        st.markdown(f"<div class='nh-the'><div class='nh-muc' style='margin:0'>Đang chuyển bạn về {kq['ben_thu_ba']}…</div>"
                    f"<div class='nh-ghi-chu'>{ten_nh(nh)} gửi kết quả tới địa chỉ {kq['ben_thu_ba']} đã đăng ký trong hợp đồng. "
                    f"Sau đó mở lại Zalo, {kq['ben_thu_ba']} báo bạn trong vài giây.</div>"
                    f"<div class='nh-ghi-chu'>Địa chỉ chuyển về: <code style='word-break:break-all'>{_che_ma(kq['chuyen_ve'])}"
                    "</code></div></div>", unsafe_allow_html=True)
        st.link_button(f"Trang chưa tự chuyển? Bấm để về {kq['ben_thu_ba']}", kq["chuyen_ve"], use_container_width=True)
        if st.button(f"Về trang đăng nhập {ten_nh(nh)}", key="uq_dong", use_container_width=True):
            del ss["uq"]
            st.rerun()
        return
    try:
        yc = api_nh().kiem_yeu_cau_uy_quyen(nh, uq["tham_so"])
    except LoiApi as e:
        if e.ma == "da_xu_ly":
            st.info(f"Yêu cầu này đã xong: bạn đã đồng ý hoặc từ chối (trong app {ten_nh(nh)} hoặc ở trang này). Đóng trang này, mở "
                    "Zalo xem Xì Mi báo.")
        else:
            st.error(f"Yêu cầu không hợp lệ: {e.thong_diep}. {ten_nh(nh)} không chuyển bạn đi đâu cả. Đóng trang này; nếu ai đó "
                     "gửi bạn đường dẫn này, đừng đăng nhập.")
        if st.button("Về trang đăng nhập", key="uq_ve_dn", use_container_width=True):
            del ss["uq"]
            st.query_params.from_dict({"gd": ss.nh_gd})
            st.rerun()
        return
    btb = yc["ben_thu_ba"]
    trai, phai = hai_cot()
    with trai:
        st.markdown(f"<div class='nh-tro-ly tl-banner'><div class='bieu-tuong'>{gd.icon('khien', '#8A5A00', 26)}</div>"
                    f"<div class='noi-dung'><b class='tieu-de'>{btb} muốn xem dữ liệu tài khoản của bạn</b>{btb} là bên thứ ba "
                    f"<b>đã ký hợp đồng Open API</b> với {ten_nh(nh)}. Bạn đang ở trang của {ten_nh(nh)}: mật khẩu nhập ở đây "
                    f"{btb} không thấy được.</div></div>", unsafe_allow_html=True)
        pv = "<br>".join(f"<span>✓</span> {PHAM_VI_HO_TRO[p][0].upper() + PHAM_VI_HO_TRO[p][1:]}" for p in yc["pham_vi"])
        st.markdown(f"<div class='nh-the' style='margin-top:10px'><div class='nh-muc' style='margin:0'>{btb} xin quyền</div>"
                    f"<div class='nh-co' style='margin-top:6px'>{pv}<br><span>✓</span> Trong {yc['so_ngay']} ngày (đến khoảng "
                    f"{_ngay(_time.time() + yc['so_ngay'] * 86400)}), thu hồi lúc nào cũng được</div>"
                    "<div class='nh-khong'><span>✗</span> Không chuyển tiền, không thanh toán<br><span>✗</span> Không đổi thông tin "
                    "tài khoản<br><span>✗</span> Không thấy mật khẩu của bạn</div>"
                    f"<div class='nh-ghi-chu' style='margin-top:6px'>Xong, {ten_nh(nh)} chuyển bạn về <b>{btb}</b> (địa chỉ đã "
                    f"đăng ký trong hợp đồng: <code>{yc['redirect_uri'].split('/')[2]}</code>).</div></div>",
                    unsafe_allow_html=True)
    with phai:
        if uq["buoc"] == "dang_nhap":
            st.markdown(f"<div class='nh-muc'>Đăng nhập {ten_nh(nh)} để tiếp tục</div>", unsafe_allow_html=True)
            with st.form("uq_dang_nhap", border=False):
                sdt_go = st.text_input("Số điện thoại", placeholder="0900 000 001", key="uq_sdt")
                mk = st.text_input("Mật khẩu", type="password", placeholder="Nhập mật khẩu", key="uq_mk")
                bam = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
            if bam:
                sdt = lk.chuan_sdt(sdt_go)[0] or "".join(c for c in sdt_go if c.isdigit())
                con_khoa = may_chu().dang_khoa_dang_nhap(sdt)
                if con_khoa:
                    st.error(f"Tài khoản tạm khóa do nhập sai nhiều lần. Thử lại sau {con_khoa // 60 + 1} phút.")
                elif lk.tim_ho(sdt) and dung_mat_khau(mk):
                    may_chu().ghi_dang_nhap(sdt, True, viec="dang_nhap_uy_quyen")
                    if nh not in TAI_KHOAN_NH.get(lk.tim_ho(sdt), {}):
                        st.error(f"Số điện thoại này chưa mở tài khoản ở {ten_nh(nh)}.")
                    else:
                        uq.update(buoc="dong_y", ho=lk.tim_ho(sdt))
                        st.rerun()
                else:
                    con = may_chu().ghi_dang_nhap(sdt, False, viec="dang_nhap_uy_quyen")
                    st.error("Số điện thoại hoặc mật khẩu chưa đúng." + (f" Còn {con} lần thử." if con else
                                                                          " Tài khoản tạm khóa 10 phút."))
            st.markdown(f"<div class='nh-ghi-chu'>Tài khoản demo: mật khẩu chung <code>{MAT_KHAU_DEMO_HIEN}</code></div>",
                        unsafe_allow_html=True)
            with st.container(horizontal=True, key="uq_nhanh"):
                for so, ten in (("0900 000 001", "Chị Lan"), ("0900 000 002", "Anh Tâm"), ("0900 000 003", "Cô Hoa")):
                    st.button(ten, key=f"uq_{so[-1]}", on_click=lambda so=so: ss.update(uq_sdt=so))
            if st.button(f"Hủy, không cho {btb} xem", key="uq_huy", use_container_width=True):
                _xong_uy_quyen(dict(api_nh().huy_uy_quyen(nh, uq["tham_so"]), loai="huy", ben_thu_ba=btb))
                st.rerun()
        else:
            ma = uq["ho"]
            stk = TAI_KHOAN_NH[ma][nh]
            st.markdown(f"<div class='nh-muc'>Xác nhận cho {btb} xem</div>"
                        f"<div class='nh-the'><div class='nh-dong'><span>Bạn đang đăng nhập</span><b>{lk.HO_LIEN_KET[ma]['chu_tk']}"
                        f"</b></div><div class='nh-dong'><span>Tài khoản được xem</span><b>•••{stk[-4:]}</b></div></div>",
                        unsafe_allow_html=True)
            with st.form("uq_dong_y", border=False):
                c1, c2 = st.columns(2)
                ok = c1.form_submit_button("Đồng ý", type="primary", use_container_width=True)
                tu_choi = c2.form_submit_button("Từ chối", use_container_width=True)
            if ok or tu_choi:
                try:
                    r = api_nh().uy_quyen(nh, uq["tham_so"], lk.HO_LIEN_KET[ma]["sdt"], dong_y=bool(ok))
                    _xong_uy_quyen(dict(r, loai="dong_y" if ok else "tu_choi", ben_thu_ba=btb))
                except LoiApi as e:
                    st.error(f"Không ghi được sự đồng ý: {e.thong_diep}.")
                    return
                st.rerun()
            if st.button("Không phải tôi – đăng nhập tài khoản khác", key="uq_doi_tk", use_container_width=True):
                uq.update(buoc="dang_nhap", ho=None)
                st.rerun()


def man_trang_chu_phu(ma):
    """Trang chủ app ngân hàng phụ (B, C): tài khoản thanh toán của chủ hộ tại ngân hàng đó."""
    nh = nh_dang_dung()
    b, now = tho_hien_tai(ma, nh)
    ten = lk.HO_LIEN_KET[ma]["chu_tk"].title()
    st.markdown(f"<div class='tc-dau'><div class='tc-anh'>{ten.split()[-1][0]}</div>"
                f"<div class='tc-chao'>{_loi_chao(now.hour)},<b>{ten}</b></div></div>", unsafe_allow_html=True)
    hom_nay = b[b["thoi_gian"].dt.date == now.date()]
    vao = hom_nay[hom_nay["so_tien"] > 0]
    theo_ngay = b[b["so_tien"] > 0].groupby(b["thoi_gian"].dt.date)["so_tien"].sum()
    bay_ngay = [int(theo_ngay.get(now.date() - timedelta(days=6 - i), 0)) for i in range(7)]
    trai, phai = hai_cot()
    trai.markdown(f"<div class='nh-the-tk' style='background:{LOGO_NH[nh][1]}'><span class='tk-chu'>{ten_tren_tk(ma)}</span>"
                f"<div class='tk-loai'>Tài khoản thanh toán</div><div class='tk-stk'>{sl.stk_dep(TAI_KHOAN_NH[ma][nh])}</div>"
                f"<div class='tk-duoi'><div class='vao-nay'>Tiền vào hôm nay<b>+{sl.tien(int(vao['so_tien'].sum()))}</b>"
                f"{len(vao)} khoản · cập nhật {now:%H:%M}</div>{gd.sparkline(bay_ngay)}</div></div>", unsafe_allow_html=True)
    with trai:
        _the_ung_dung(ma, nh)
    with phai:
        st.markdown("<div class='nh-muc'>Giao dịch gần đây</div>", unsafe_allow_html=True)
        ve_gd(_dong_phu(b.head(8 if may_tinh() else 6)), hom_nay=now.date())
        st.button("Xem tất cả giao dịch", key="nut_xem_het", on_click=di, args=("lich_su",), use_container_width=True)
    st.markdown(f"<div class='nh-ghi-chu'>Bản demo: app {ten_nh(nh)} chỉ có tài khoản, lịch sử và mục <b>Ứng dụng được phép xem</b> "
                "để mô phỏng một hộ dùng nhiều ngân hàng.</div>", unsafe_allow_html=True)


def _dong_phu(b):
    return [dict(thoi_gian=r.thoi_gian.to_pydatetime(), so_tien=int(r.so_tien),
                 mo_ta=(f"Nhận từ {r.ten_doi_ung}" if r.so_tien > 0 else f"Chuyển đến {r.ten_doi_ung}") +
                 (" (TK kinh doanh)" if "TK KINH DOANH" in str(r.noi_dung) else ""),
                 ngan_hang=r.nh_doi_ung or None, loai="tien_vao" if r.so_tien > 0 else "tien_ra") for r in b.itertuples()]


def man_lich_su_phu(ma):
    nh = nh_dang_dung()
    b, now = tho_hien_tai(ma, nh)
    st.markdown("<div class='nh-muc'>Lịch sử giao dịch</div>", unsafe_allow_html=True)
    ky = st.radio("Kỳ", ["Hôm nay", "7 ngày", "30 ngày"], horizontal=True, label_visibility="collapsed", key="nh_ky_phu", index=1)
    so_ngay = {"Hôm nay": 0, "7 ngày": 6, "30 ngày": 29}[ky]
    b = b[(now.date() - b["thoi_gian"].dt.date).map(lambda d: d.days) <= so_ngay] if len(b) else b
    ve_gd(_dong_phu(b.head(300)), theo_ngay=True, hom_nay=now.date())
    nut_tai_sao_ke(ma, nh, so_ngay, "nut_sao_ke_phu")


def man_tai_khoan_phu(ma):
    nh = nh_dang_dung()
    sdt = _sdt_ho(ma)
    st.markdown("<div class='nh-muc'>Tài khoản</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Họ tên</span><b>{lk.HO_LIEN_KET[ma]['chu_tk']}</b></div>"
                f"<div class='nh-dong'><span>Số điện thoại</span><b>{sdt[:4]} {sdt[4:7]} {sdt[7:]}</b></div>"
                f"<div class='nh-dong'><span>Số tài khoản</span><b>{sl.stk_dep(TAI_KHOAN_NH[ma][nh])}</b></div>"
                f"<div class='nh-dong'><span>Ngân hàng</span><b>{ten_nh(nh)}</b></div></div>", unsafe_allow_html=True)
    _the_so_phu(ma, nh)
    _nut_dang_xuat()


def _the_so_phu(ma, nh):
    """Tài khoản định danh "tiền hàng" (mã QR quầy) – ngân hàng nào có dịch vụ thì hiện số phụ."""
    so = TK_DINH_DANH.get(ma, {}).get(nh)
    if so:
        st.markdown(f"<div class='nh-muc'>Tài khoản định danh tiền hàng</div><div class='nh-the'><div class='nh-dong'><span>Số phụ "
                    f"(mã QR quầy)</span><b>{sl.stk_dep(so)}</b></div><div class='nh-ghi-chu'>Tiền vào số phụ vẫn về tài khoản chính "
                    "nhưng được ghi là đi qua mã QR quầy, giúp tách tiền hàng với tiền cá nhân khi ghi sổ, kê khai.</div></div>",
                    unsafe_allow_html=True)
    else:
        st.markdown(f"<div class='nh-ghi-chu'>{ten_nh(nh)} chưa có dịch vụ tài khoản định danh. Mã QR quầy do Xì Mi tạo vẫn "
                    "có ghi chú in sẵn “TIEN HANG”.</div>", unsafe_allow_html=True)


def _nut_dang_xuat():
    if st.button("Đăng xuất", key="nut_dang_xuat", use_container_width=True):
        for k in ("nh_dn", "nh_man", "nh_ma", "nh_buoc_ma", "nh_hien_so_du", "nh_xac_nhan_rut", "nh_ma_het", "nh_dai_tat", "nh_nh",
                  "nh_xn_thu_hoi"):
            ss.pop(k, None)
        st.rerun()


def man_tai_khoan(ma):
    s, _ = so_lieu_hien_tai(ma)
    tk, h = s["tai_khoan"], s["ho"]
    sdt = lk.HO_LIEN_KET[ma]["sdt"]
    st.markdown("<div class='nh-muc'>Tài khoản</div>", unsafe_allow_html=True)
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Họ tên</span><b>{tk['ho_ten']}</b></div>"
                f"<div class='nh-dong'><span>Số điện thoại</span><b>{sdt[:4]} {sdt[4:7]} {sdt[7:]}</b></div>"
                f"<div class='nh-dong'><span>Số tài khoản</span><b>{sl.stk_dep(tk['stk'])}</b></div>"
                f"<div class='nh-dong'><span>Hộ kinh doanh</span><b>{h['nghe']}</b></div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-muc'>Hoạt động gần đây <small>" + ("đăng nhập, ứng dụng xem" if BTB else
                "đăng nhập, liên kết Zalo") + "</small></div>", unsafe_allow_html=True)
    nk = may_chu().nhat_ky(ma, 30)
    if BTB:  # bên thứ ba: ngân hàng không biết Zalo nào gắn với Xì Mi → không hiện việc liên kết / mã của trợ lý Vòng 2
        nk = [e for e in nk if e["loai"] not in SU_KIEN_TRO_LY_ZALO]
    nk = nk[:8]
    if nk:
        st.markdown("<div class='nh-the' style='padding:2px 14px'>" + "".join(
            f"<div class='nh-gd'><div class='gd-icon' style='background:{ICON_SU_KIEN.get(e['loai'], ICON_SU_KIEN['khac'])[2]}'>"
            f"{gd.icon(*ICON_SU_KIEN.get(e['loai'], ICON_SU_KIEN['khac'])[:2], 18)}</div>"
            f"<div class='nh-gd-ten nh-sk'>{e['mo_ta']}<small>{luc_truoc(e['luc'])}</small></div></div>" for e in nk)
            + "</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='nh-ghi-chu'>Chưa có hoạt động nào.</div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>" + ("Thấy hoạt động lạ (ứng dụng lạ được xem, đăng nhập không phải bạn): vào <b>Ứng dụng</b> "
                "thu hồi quyền xem, hoặc gọi tổng đài 1800 0000 (số giả lập).</div>" if BTB else
                "Thấy hoạt động lạ (máy Zalo lạ, nhập sai mã mà không phải bạn): vào <b>Trợ lý</b> hủy liên kết máy đó, hoặc gọi "
                "tổng đài 1800 0000 (số giả lập).</div>"), unsafe_allow_html=True)
    if BTB:
        _the_so_phu(ma, NH_CHINH)
        st.button("Ứng dụng được phép xem", key="nut_ung_dung_tk", use_container_width=True, on_click=di, args=("ung_dung",))
    _nut_dang_xuat()
    st.markdown("<div class='nh-ghi-chu'>Ngân hàng A là ngân hàng giả định; mọi số liệu là giả lập. App thật dùng sinh trắc "
                "học hoặc Smart OTP; bản demo dùng mật khẩu vì chạy trên máy tính.</div>", unsafe_allow_html=True)


SU_KIEN_TRO_LY_ZALO = {"lien_ket", "huy_zalo", "huy_app", "lien_ket_sai", "khoa_lien_ket", "cap_ma", "xoa_du_lieu", "dong_y",
                       "doi_quyen", "rut_dong_y"}
ICON_SU_KIEN = {  # loại sự kiện → (icon, màu nét, màu nền)
    "dang_nhap": ("nguoi", gd.NAVY, "#E7EBF4"), "cap_ma": ("tro_ly", "#8A5A00", "#FCEBC8"),
    "lien_ket": ("khien", gd.XANH_LA, "#E3F4EC"), "dang_nhap_sai": ("khien", "#B4530C", "#FDF0E4"),
    "lien_ket_sai": ("khien", "#B4530C", "#FDF0E4"), "khoa_dang_nhap": ("khien", gd.DO, "#FBE7E3"),
    "khoa_lien_ket": ("khien", gd.DO, "#FBE7E3"), "huy_app": ("dang_xuat", "#4B5563", "#EEF0F3"),
    "huy_zalo": ("dang_xuat", "#4B5563", "#EEF0F3"), "dong_y": ("khien", gd.NAVY, "#E7EBF4"),
    "doi_quyen": ("khien", gd.NAVY, "#E7EBF4"), "rut_dong_y": ("dang_xuat", "#4B5563", "#EEF0F3"),
    "dong_y_ben_thu_ba": ("khien", gd.XANH_LA, "#E3F4EC"), "tu_choi_ben_thu_ba": ("dang_xuat", "#4B5563", "#EEF0F3"),
    "thu_hoi_ben_thu_ba": ("dang_xuat", "#4B5563", "#EEF0F3"), "otp_ben_thu_ba": ("tro_ly", gd.NAVY, "#E7EBF4"),
    "yeu_cau_ben_thu_ba": ("chuong", gd.NAVY, "#E7EBF4"), "khoa_otp": ("khien", gd.DO, "#FBE7E3"),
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
if BTB:  # bên thứ ba: app Ngân hàng A không có trợ lý Zalo của ngân hàng; thay bằng "Ứng dụng được phép xem"
    MAN["ung_dung"] = man_ung_dung
    NAV = (("trang_chu", "Trang chủ"), ("lich_su", "Lịch sử"), ("ung_dung", "Ứng dụng"), ("tai_khoan", "Tài khoản"))
MAN_PHU = {"trang_chu": man_trang_chu_phu, "lich_su": man_lich_su_phu, "ung_dung": man_ung_dung, "tai_khoan": man_tai_khoan_phu}
NAV_PHU = (("trang_chu", "Trang chủ"), ("lich_su", "Lịch sử"), ("ung_dung", "Ứng dụng"), ("tai_khoan", "Tài khoản"))

def ve_nav(ma_dn, man, phu):
    nav = NAV_PHU if phu else NAV
    st.markdown(gd.nav_dang_chon(man if man in dict(nav) else "trang_chu"), unsafe_allow_html=True)
    with st.container(horizontal=True, key="nh_nav"):
        for k, nhan in nav:
            st.button(nhan, key=f"nav_{k}", on_click=di, args=(k,))


def gioi_thieu_web(nh):
    """Giao diện máy tính, màn đăng nhập: khối giới thiệu bên trái (như trang ngân hàng điện tử)."""
    st.markdown(f"<div class='dn-web'><div class='nhan'>Ngân hàng điện tử · bản mô phỏng</div>"
                f"<h2>{ten_nh(nh)} trên máy tính</h2>"
                "<p>Xem tài khoản, lịch sử giao dịch và quản lý các ứng dụng bạn cho phép xem dữ liệu – cùng tài khoản với app trên "
                "điện thoại.</p><ul><li><span>Tiền vào hôm nay, lịch sử giao dịch theo ngày</span></li>"
                + ("<li><span><b>Ứng dụng được phép xem</b>: xem, thu hồi quyền xem của bên thứ ba (Open API, Thông tư 64)"
                   "</span></li>" if BTB else "<li><span>Lấy mã liên kết Trợ lý trên Zalo</span></li>")
                + "<li><span>Không chuyển tiền thật – dữ liệu 100% giả lập</span></li></ul>"
                "<div class='chu-nho'>Đội Xì Mi · AIC 2026. Ngân hàng A, B, C là tên giả định.</div></div>", unsafe_allow_html=True)


# ------------------------------------------------------------------ ĐIỆN THOẠI GIẢ LẬP (giao diện điện thoại, chế độ bên thứ ba)
PIN_DEMO = "123456"  # mã PIN Smart OTP của bản demo (app thật: PIN riêng hoặc vân tay / khuôn mặt)
CHU_DT = ("lan", "tam", "hoa")
TEN_CHU_DT = {"lan": "Chị Lan", "tam": "Anh Tâm", "hoa": "Cô Hoa"}
TG_THONG_BAO = 7.0  # thông báo trượt xuống hiện 7 giây rồi tự thu lên


def sdt_chu():
    return lk.HO_LIEN_KET[ss.dt_chu]["sdt"]


def _khoi_tao_dt():
    if ss.get("dt_chu") not in CHU_DT:
        ss.dt_chu = "lan"
    for k, v in (("dt_app", None), ("dt_dn", {}), ("dt_man", {}), ("dt_bo_qua", set()), ("dt_pin", ""), ("dt_so_chon", None)):
        if k not in ss:
            ss[k] = v
    if "dt_da_hien" not in ss:  # thông báo có từ trước khi mở trang thì không bật lại
        try:
            x = may_chu().dien_thoai(sdt_chu())
        except OSError:
            x = dict(thong_bao=[])
        ss.dt_da_hien = {t["ma"] for t in x["thong_bao"]}


def _doi_chu_dt():
    """Đổi điện thoại (của chị Lan / anh Tâm / cô Hoa): như cầm máy khác – các app chưa đăng nhập, về màn hình chính."""
    for k in ("dt_app", "dt_dn", "dt_man", "dt_da_hien", "dt_bao", "dt_uq", "dt_tn_mo", "dt_duyet_xong", "dt_dn_khac", "nh_dn",
              "nh_man", "dt_pin", "dt_so_chon"):
        ss.pop(k, None)


def _chuyen_app(app, man=None):
    """Mở một app trên điện thoại giả lập (app=None: về màn hình chính). App ngân hàng nhớ đăng nhập, màn đang mở của riêng nó."""
    cu = ss.get("dt_app")
    if cu in gdt.APP_NGAN_HANG:
        ss.dt_man[cu], ss.dt_dn[cu] = ss.get("nh_man", "trang_chu"), ss.get("nh_dn")
    ss.dt_app = app
    ss.dt_dn_khac = False
    if app in gdt.APP_NGAN_HANG:
        ss.nh_nh, ss.nh_dn = app, ss.dt_dn.get(app)
        ss.nh_man = man or ss.dt_man.get(app, "trang_chu")
        ss.nh_hien_so_du, ss.nh_xn_thu_hoi, ss.nh_cuon_len = False, None, True
    if app != "tin_nhan":
        ss.dt_tn_mo = None


def _app_trang_tri(app):
    ss.dt_toast = f"Bản mô phỏng: điện thoại này chỉ mở được app ngân hàng và Tin nhắn ({gdt.thong_tin_app(app)[0]} chỉ để trang trí)."


def _mo_thong_bao(tb):
    """Bấm vào thông báo: mở đúng chỗ (tin nhắn của người gửi / app ngân hàng ở màn duyệt yêu cầu)."""
    mo = tb.get("mo") or dict(app=tb["app"])
    ss.dt_bao = None
    if mo.get("app") == "tin_nhan":
        _chuyen_app("tin_nhan")
        ss.dt_tn_mo = mo.get("tu")
    elif mo.get("app") in gdt.APP_NGAN_HANG:
        _chuyen_app(mo["app"])
        ss.dt_bo_qua.discard(mo.get("yc"))


def _theo_doi_dt():
    """Vài giây một lần: báo "điện thoại đang mở" cho máy chủ, xem có thông báo mới (SMS, yêu cầu duyệt) hay yêu cầu mở app
    (đường dẫn của ngân hàng vừa bấm trên laptop) → vẽ lại cả điện thoại."""
    sdt = sdt_chu()
    try:
        may_chu().nhip_dien_thoai(sdt, bat_buoc=ss.get("dt_nhip_sdt") != sdt)
        ss.dt_nhip_sdt = sdt
        x = may_chu().dien_thoai(sdt)
    except OSError:
        return
    ve_lai = False
    moi = [t for t in x["thong_bao"] if t["ma"] not in ss.dt_da_hien]
    if moi:
        ss.dt_da_hien |= {t["ma"] for t in moi}
        ss.dt_bao, ss.dt_keu, ve_lai = dict(moi[-1], hien_luc=_time.time()), True, True
    uq = ss.get("dt_uq")
    if uq and not uq.get("ket_qua"):  # khách đã đồng ý / từ chối yêu cầu này trên trang web → bỏ màn xác nhận trên app
        try:
            api_nh().kiem_yeu_cau_uy_quyen(uq["nh"], uq["tham_so"])
        except LoiApi as e:
            if e.ma == "da_xu_ly":
                ss.dt_uq, ss.dt_toast, ve_lai = None, "Yêu cầu của Xì Mi đã được xử lý trên trang web – không cần làm gì thêm.", True
    mo = x.get("mo_app")
    if mo and mo.get("ma") != ss.get("dt_mo_app_da") and _time.time() - (mo.get("luc") or 0) < 120:
        ss.dt_mo_app_da = mo["ma"]
        may_chu().nhan_mo_app(sdt, mo["ma"])
        ss.dt_uq = dict(nh=mo["nh"], tham_so=mo["tham_so"], ket_qua=None)
        _chuyen_app(mo["nh"])
        ve_lai = True
    if ve_lai:
        st.rerun()


_theo_doi_dt_tu_dong = _MANH(run_every=1.5)(_theo_doi_dt) if _MANH else _theo_doi_dt


def _bao_ve_xi_mi(url):
    """Khách đồng ý trong app ngân hàng (mở bằng đường dẫn) → app mở địa chỉ chuyển về của Xì Mi kèm mã ủy quyền, như app ngân
    hàng mở đường dẫn của ứng dụng gọi nó. Bản demo: app gửi thẳng tới hòm thư Xì Mi trên laptop (cổng 8503). Hòm thư chưa bật
    (bot chưa chạy, kiểm thử) → bỏ thư vào hộp chờ dùng chung, bot bật lên sẽ đọc."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=4) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001 – hòm thư không mở: dùng hộp chờ chung
        from ket_noi_ngan_hang import nhan_chuyen_ve
        return nhan_chuyen_ve(may_chu(), url)


def _dang_nhap_dt(app, ma):
    may_chu().ghi_dang_nhap(lk.HO_LIEN_KET[ma]["sdt"], True)
    ss.nh_dn, ss.nh_nh, ss.dt_dn[app] = ma, app, ma
    ss.nh_man, ss.nh_hien_so_du, ss.nh_buoc_ma, ss.dt_dn_khac = "trang_chu", False, None, False


def man_dang_nhap_dt(app, ly_do=None):
    """Đăng nhập app ngân hàng trên điện thoại của chủ máy: chào đúng tên, vân tay hoặc mật khẩu (như app thật nhớ tài khoản)."""
    chu = ss.dt_chu
    ten, chu_tat, nen = gdt.APP_NGAN_HANG[app]
    if ly_do:
        st.markdown(f"<div class='dt-ly-do'>{ly_do}</div>", unsafe_allow_html=True)
    if app not in TAI_KHOAN_NH.get(chu, {}) or ss.get("dt_dn_khac"):
        man_dang_nhap(nh_co_dinh=app)
        return
    sdt = lk.HO_LIEN_KET[chu]["sdt"]
    st.markdown(f"<div class='dt-dn'><div class='logo' style='background:{nen}'>{chu_tat}</div><div class='chao'>Xin chào</div>"
                f"<b>{lk.HO_LIEN_KET[chu]['chu_tk'].title()}</b><small>{sdt[:4]} ••• {sdt[-3:]}</small></div>",
                unsafe_allow_html=True)
    with st.container(key="dt_van_tay"):
        st.button("Đăng nhập bằng vân tay", key="dt_nut_van_tay", on_click=_dang_nhap_dt, args=(app, chu))
    st.markdown("<div class='dt-goi-y-vt'>Chạm để đăng nhập bằng vân tay</div>", unsafe_allow_html=True)
    with st.form(f"dt_dn_mk_{app}", border=False):
        mk = st.text_input("Mật khẩu", type="password", placeholder="Hoặc nhập mật khẩu", key=f"dt_mk_{app}")
        bam = st.form_submit_button("Đăng nhập", type="primary", use_container_width=True)
    if bam:
        con_khoa = may_chu().dang_khoa_dang_nhap(sdt)
        if con_khoa:
            st.error(f"Tài khoản tạm khóa do nhập sai nhiều lần. Thử lại sau {con_khoa // 60 + 1} phút.")
        elif dung_mat_khau(mk):
            _dang_nhap_dt(app, chu)
            st.rerun()
        else:
            con = may_chu().ghi_dang_nhap(sdt, False)
            st.error("Mật khẩu chưa đúng." + (f" Còn {con} lần thử." if con else " Tài khoản tạm khóa 10 phút."))
    st.markdown(f"<div class='nh-ghi-chu' style='text-align:center'>Mật khẩu demo <code>{MAT_KHAU_DEMO_HIEN}</code> · vân tay "
                "là giả lập</div>", unsafe_allow_html=True)
    with st.container(key="dt_dn_khac"):
        st.button("Đăng nhập tài khoản khác", key="dt_nut_dn_khac", on_click=lambda: ss.update(dt_dn_khac=True))


def _icon_xong(mau="#12805C"):
    return (f'<svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="{mau}" stroke-width="2.4" stroke-linecap="round" '
            'stroke-linejoin="round"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>')


def man_uy_quyen_app(app, ma_dn, uq):
    """Đường dẫn kết nối của bên thứ ba mở APP ngân hàng (app-to-app): đăng nhập (vân tay) rồi xác nhận ngay trong app. Đồng ý →
    app gửi kết quả về địa chỉ đã đăng ký của Xì Mi; khách quay lại Zalo xem Xì Mi báo."""
    ten = ten_nh(app)
    kq = uq.get("ket_qua")
    if kq:
        ok = kq["loai"] == "dong_y"
        st.markdown(f"<div class='dt-xong'><div class='vong' style='background:{'#E3F4EC' if ok else '#EEF0F3'}'>"
                    f"{_icon_xong() if ok else gd.icon('dang_xuat', '#4B5563', 32)}</div>"
                    f"<b>{'Đã đồng ý' if ok else 'Đã từ chối'}</b><p>"
                    + (f"{kq['ben_thu_ba']} được <b>xem</b> tài khoản •••{TAI_KHOAN_NH[ma_dn][app][-4:]} đến {_ngay(kq['het_han'])}. "
                       "Bạn thu hồi lúc nào cũng được ở mục <b>Ứng dụng được phép xem</b>." if ok else
                       f"{kq['ben_thu_ba']} không xem được gì ở {ten}.")
                    + f"</p><div class='dt-dang-ve xong'><i></i>Đã gửi kết quả về {kq['ben_thu_ba']} – mở Zalo để xem</div></div>",
                    unsafe_allow_html=True)
        if st.button(f"Về trang chủ {ten}", key="dt_uq_xong", type="primary", use_container_width=True):
            ss.dt_uq, ss.nh_man = None, "trang_chu"
            st.rerun()
        if st.button("Về màn hình chính", key="dt_uq_ve", use_container_width=True):
            ss.dt_uq = None
            _chuyen_app(None)
            st.rerun()
        return
    try:
        yc = api_nh().kiem_yeu_cau_uy_quyen(app, uq["tham_so"])
    except LoiApi as e:
        if e.ma == "da_xu_ly":
            st.info("Yêu cầu này đã xong (bạn đã đồng ý hoặc từ chối ở nơi khác). Không cần làm gì thêm.")
        else:
            st.error(f"Yêu cầu không hợp lệ: {e.thong_diep}. {ten} không gửi gì cho ai. Nếu ai đó gửi bạn đường dẫn này, đừng đăng "
                     "nhập.")
        if st.button("Đóng", key="dt_uq_dong", use_container_width=True):
            ss.dt_uq = None
            st.rerun()
        return
    btb = yc["ben_thu_ba"]
    if not ma_dn:
        man_dang_nhap_dt(app, ly_do=f"<b>{btb}</b> vừa mở app {ten} để xin <b>xem</b> tài khoản của bạn. Đăng nhập để xem yêu cầu "
                                    "và xác nhận.")
        return
    if app not in TAI_KHOAN_NH.get(ma_dn, {}):
        st.error(f"Tài khoản đang đăng nhập không có tài khoản ở {ten}.")
        return
    stk = TAI_KHOAN_NH[ma_dn][app]
    st.markdown(f"<div class='nh-tro-ly tl-banner'><div class='bieu-tuong'>{gd.icon('khien', '#8A5A00', 26)}</div>"
                f"<div class='noi-dung'><b class='tieu-de'>{btb} muốn xem tài khoản của bạn</b>{btb} là bên thứ ba <b>đã ký hợp "
                f"đồng Open API</b> với {ten}. Bạn đang ở app {ten}: {btb} không thấy mật khẩu, vân tay của bạn.</div></div>",
                unsafe_allow_html=True)
    pv = "<br>".join(f"<span>✓</span> {PHAM_VI_HO_TRO[p][0].upper() + PHAM_VI_HO_TRO[p][1:]}" for p in yc["pham_vi"])
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Tài khoản cho xem</span><b>Tài khoản kinh doanh •••{stk[-4:]}</b></div>"
                f"<div class='nh-dong'><span>Chủ tài khoản</span><b>{ten_tren_tk(ma_dn)}</b></div>"
                f"<div class='nh-dong'><span>Thời hạn</span><b>{yc['so_ngay']} ngày (đến {_ngay(_time.time() + yc['so_ngay'] * 86400)})"
                f"</b></div><div class='nh-co' style='margin-top:8px'>{pv}<br><span>✓</span> Thu hồi lúc nào cũng được</div>"
                "<div class='nh-khong'><span>✗</span> Không chuyển tiền, không thanh toán<br><span>✗</span> Không đổi thông tin "
                "tài khoản</div></div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    ok = c1.button("Đồng ý", key="dt_uq_dong_y", type="primary", use_container_width=True)
    tu_choi = c2.button("Từ chối", key="dt_uq_tu_choi", use_container_width=True)
    if ok or tu_choi:
        try:
            r = api_nh().uy_quyen(app, uq["tham_so"], lk.HO_LIEN_KET[ma_dn]["sdt"], dong_y=bool(ok))
        except LoiApi as e:
            st.error(f"Không ghi được sự đồng ý: {e.thong_diep}.")
            return
        uq["ket_qua"] = dict(r, loai="dong_y" if ok else "tu_choi", ben_thu_ba=btb, da_bao=_bao_ve_xi_mi(r["chuyen_ve"]))
        st.rerun()
    st.markdown(f"<div class='nh-ghi-chu'>Xong, {ten} gửi kết quả về địa chỉ {btb} đã đăng ký trong hợp đồng "
                f"(<code>{yc['redirect_uri'].split('/')[2]}</code>).</div>", unsafe_allow_html=True)


def _go_pin(so):
    if len(ss.get("dt_pin", "")) < 6:
        ss.dt_pin = ss.get("dt_pin", "") + so


def man_duyet_yeu_cau(app, ma_dn, yc):
    """Ngân hàng B – yêu cầu chờ duyệt (luồng tách rời): chọn đúng SỐ KHỚP đang hiện trên Zalo của Xì Mi, rồi nhập PIN."""
    sdt = lk.HO_LIEN_KET[ma_dn]["sdt"]
    con = max(0, int(yc["han"] - _time.time()))
    st.markdown(f"<div class='dt-yc-dau'>" + ("" if ss.get("dt_so_chon") is not None else
                                              f"<div class='khien'>{gd.icon('khien', gd.NAVY, 28)}</div>") + "<b>Yêu cầu xem tài khoản</b>"
                f"<span>từ ứng dụng <b style='display:inline;font-size:12.5px'>{yc['ben_thu_ba']}</b></span><br>"
                f"<span class='dt-dem'>Hết hạn sau {con // 60}:{con % 60:02d}</span></div>", unsafe_allow_html=True)
    pv = "<br>".join(f"<span>✓</span> {PHAM_VI_HO_TRO[p][0].upper() + PHAM_VI_HO_TRO[p][1:]}" for p in yc["pham_vi"])
    if ss.get("dt_so_chon") is None:
        st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Tài khoản</span><b>•••{yc['stk'][-4:]} · "
                    f"{lk.HO_LIEN_KET[ma_dn]['chu_tk']}</b></div><div class='nh-dong'><span>Thời hạn</span><b>{yc['so_ngay']} ngày</b>"
                    f"</div><div class='nh-co' style='margin-top:6px'>{pv}</div><div class='nh-khong'><span>✗</span> Không chuyển "
                    "tiền, không thanh toán</div></div>", unsafe_allow_html=True)
    else:  # đã chọn số: thu gọn để bàn phím PIN vừa màn hình
        st.markdown(f"<div class='nh-ghi-chu' style='text-align:center'>Xem tài khoản •••{yc['stk'][-4:]} trong {yc['so_ngay']} "
                    "ngày · <b>không chuyển tiền</b></div>", unsafe_allow_html=True)
    st.markdown(f"<div class='dt-hoi-so'>Chọn số đang hiện trên Zalo của {yc['ben_thu_ba']}<small>Không thấy số nào giống → bấm "
                "Từ chối</small></div>", unsafe_allow_html=True)
    chon = ss.get("dt_so_chon")
    if chon is not None:
        st.markdown(f"<style>.st-key-dt_so_khop .st-key-dt_so_{chon} .stButton button {{ background: {gd.NAVY} !important; "
                    f"border-color: {gd.NAVY} !important; }} .st-key-dt_so_khop .st-key-dt_so_{chon} .stButton button p "
                    "{ color: #fff !important; }</style>", unsafe_allow_html=True)
    with st.container(key="dt_so_khop"):
        for so in yc["lua_chon"]:
            st.button(str(so), key=f"dt_so_{so}", on_click=lambda so=so: ss.update(dt_so_chon=so, dt_pin=""))
    if chon is not None:
        pin = ss.get("dt_pin", "")
        st.markdown("<div class='dt-hoi-so' style='margin-top:4px'>Nhập mã PIN Smart OTP</div><div class='dt-pin'>"
                    + "".join(f"<i class='{'co' if i < len(pin) else ''}'></i>" for i in range(6)) + "</div>", unsafe_allow_html=True)
        if len(pin) == 6:
            ss.dt_pin = ""
            if pin != PIN_DEMO:
                st.error("Mã PIN không đúng. Nhập lại nha.")
            else:
                try:
                    api_nh().duyet_tren_app(app, yc["ma_yeu_cau"], sdt, True, chon)
                    ss.dt_duyet_xong = dict(loai="da_duyet", ben_thu_ba=yc["ben_thu_ba"])
                except LoiApi as e:
                    ss.dt_duyet_xong = dict(loai="sai_so" if e.ma == "sai_so_khop" else "loi", ben_thu_ba=yc["ben_thu_ba"],
                                            loi=e.thong_diep)
                ss.dt_so_chon = None
                st.rerun()
        with st.container(key="dt_phim"):
            for so in "123456789":
                st.button(so, key=f"dt_phim_{so}", on_click=_go_pin, args=(so,))
            st.button("0", key="dt_phim_0", on_click=_go_pin, args=("0",))
            st.button("Xóa", key="dt_phim_xoa", on_click=lambda: ss.update(dt_pin=ss.get("dt_pin", "")[:-1]))
        st.markdown(f"<div class='nh-ghi-chu' style='text-align:center'>PIN demo <code>{PIN_DEMO}</code> · app thật có thể dùng "
                    "vân tay</div>", unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("Từ chối", key="dt_yc_tu_choi", use_container_width=True):
        try:
            api_nh().duyet_tren_app(app, yc["ma_yeu_cau"], sdt, False)
        except LoiApi:
            pass
        ss.dt_duyet_xong, ss.dt_so_chon = dict(loai="tu_choi", ben_thu_ba=yc["ben_thu_ba"]), None
        st.rerun()
    if c2.button("Để sau", key="dt_yc_de_sau", use_container_width=True):
        ss.dt_bo_qua.add(yc["ma_yeu_cau"])
        ss.dt_so_chon = None
        st.rerun()


def man_duyet_xong(app):
    x = ss.dt_duyet_xong
    ok = x["loai"] == "da_duyet"
    tieu, noi = {"da_duyet": ("Đã duyệt", f"{x['ben_thu_ba']} được <b>xem</b> tài khoản trong 180 ngày. Quay lại Zalo, "
                                          f"{x['ben_thu_ba']} báo trong vài giây."),
                 "tu_choi": ("Đã từ chối", f"{x['ben_thu_ba']} không xem được gì ở {ten_nh(app)}."),
                 "sai_so": ("Đã hủy yêu cầu", "Số bạn chọn <b>không khớp</b> số ứng dụng hiện, nên ngân hàng hủy yêu cầu cho an toàn. "
                                              "Nếu bạn đang tự kết nối, làm lại và chọn đúng số trên Zalo."),
                 }.get(x["loai"], ("Chưa duyệt được", x.get("loi", "")))
    st.markdown(f"<div class='dt-xong'><div class='vong' style='background:{'#E3F4EC' if ok else '#FDF0E4'}'>"
                f"{_icon_xong() if ok else gd.icon('khien', '#B4530C', 32)}</div><b>{tieu}</b><p>{noi}</p>"
                + ("<div class='dt-dang-ve xong'><i></i>Đã báo kết quả cho ứng dụng</div>" if ok else "") + "</div>",
                unsafe_allow_html=True)
    if st.button("Xong", key="dt_duyet_ok", type="primary", use_container_width=True):
        ss.dt_duyet_xong, ss.nh_man = None, "trang_chu"
        st.rerun()


def ve_man_hinh_chinh(sdt):
    x = may_chu().dien_thoai(sdt)
    dem = {"tin_nhan": sum(1 for t in x["tin_nhan"] if not t["da_doc"])}
    for nh in TAI_KHOAN_NH.get(ss.dt_chu, {}):
        try:
            dem[nh] = len([y for y in api_nh().ds_yeu_cau_cho_duyet(nh, sdt) if y["ma_yeu_cau"] not in ss.dt_bo_qua])
        except LoiApi:
            dem[nh] = 0
    st.markdown(gdt.css_man_hinh("chinh") + "<style>" + " ".join(
        gdt.css_bieu_tuong(m, dem.get(m.replace("_dock", ""), 0)) for m in gdt.LUOI + gdt.DOCK) + gdt.css_lich(datetime.now(sl.TZ))
        + "</style>", unsafe_allow_html=True)
    with st.container(key="dt_nen"):
        st.markdown(gdt.dong_ho(datetime.now(sl.TZ)), unsafe_allow_html=True)
        with st.container(key="dt_luoi"):
            for m in gdt.LUOI:
                if m in gdt.APP_NGAN_HANG and m not in TAI_KHOAN_NH.get(ss.dt_chu, {}):
                    continue  # máy không cài app của ngân hàng chủ máy không dùng
                st.button(gdt.thong_tin_app(m)[0], key=f"dt_app_{m}",
                          on_click=_chuyen_app if m in gdt.APP_NGAN_HANG else _app_trang_tri, args=(m,))
        with st.container(key="dt_dock"):
            for m in gdt.DOCK:
                st.button(gdt.thong_tin_app(m)[0], key=f"dt_app_{m}",
                          on_click=_chuyen_app if m == "tin_nhan" else _app_trang_tri, args=(m,))


def ve_tin_nhan(sdt):
    st.markdown(gdt.css_man_hinh("sang"), unsafe_allow_html=True)
    tin = may_chu().dien_thoai(sdt)["tin_nhan"]
    tu = ss.get("dt_tn_mo")
    bay_gio = _time.time()
    if tu:
        ds = [t for t in tin if t["tu"] == tu]
        if any(not t["da_doc"] for t in ds):
            may_chu().doc_tin_nhan(sdt, tu)
        with st.container(key="dt_tn_lai"):
            st.button("‹ Tin nhắn", key="dt_tn_ve", on_click=lambda: ss.update(dt_tn_mo=None))
        st.markdown(f"<div class='dt-tn-dau mo'><div class='dt-dai-dien'>{html.escape(tu[:1])}</div><b>{html.escape(tu)} ›</b></div>",
                    unsafe_allow_html=True)
        with st.container(key="dt_tn_luong"):
            for t in ds[-12:]:
                st.markdown(gdt.bong_tin(t), unsafe_allow_html=True)
            cuoi = next((t for t in reversed(ds) if t.get("ma_otp")), None)
            if cuoi and bay_gio - cuoi["luc"] < 600:
                st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
                _nut_sao_chep(cuoi["ma_otp"])
                st.markdown("<div class='dt-chu-thich-otp'>Chép mã rồi dán vào Zalo cho Xì Mi – chỉ khi tin ghi đúng “XI MI XEM”.</div>",
                            unsafe_allow_html=True)
        st.markdown("<div class='dt-o-nhap'><span>Tin nhắn văn bản</span><i></i></div>", unsafe_allow_html=True)
        return
    st.markdown("<div class='dt-tn-dau'><div class='sua'>Sửa</div><h4>Tin nhắn</h4></div>", unsafe_allow_html=True)
    nhom = {}
    for t in tin:
        nhom.setdefault(t["tu"], []).append(t)
    with st.container(key="dt_tn_than"):
        if not nhom:
            st.markdown("<div class='nh-ghi-chu' style='text-align:center;margin-top:40px'>Chưa có tin nhắn.</div>",
                        unsafe_allow_html=True)
        for i, (ten, ds) in enumerate(sorted(nhom.items(), key=lambda kv: -kv[1][-1]["luc"])):
            with st.container(key=f"dt_cham_tn_{i}"):
                st.markdown(gdt.dong_cuoc_tro_chuyen(ten, ds[-1], any(not t["da_doc"] for t in ds), bay_gio), unsafe_allow_html=True)
                st.button(f"Mở tin nhắn {ten}", key=f"dt_tn_{i}", on_click=lambda ten=ten: ss.update(dt_tn_mo=ten))


def ve_app_ngan_hang_dt(app):
    ma_dn = ss.get("nh_dn") if ss.get("nh_nh") == app else ss.dt_dn.get(app)
    ss.nh_nh, ss.nh_dn, ss.dt_dn[app] = app, ma_dn, ma_dn
    man = ss.get("nh_man", "trang_chu")
    st.markdown(f"<div class='nh-dau'><div class='nh-logo' style='background:{LOGO_NH[app][1]}'>{LOGO_NH[app][0]}</div>"
                f"<div class='nh-ten-nh'>{ten_nh(app)}</div><span class='nh-mo-phong'>Bản mô phỏng</span></div>", unsafe_allow_html=True)
    uq = ss.dt_uq if (ss.get("dt_uq") or {}).get("nh") == app else None
    yc = []
    if ma_dn and not uq and not ss.get("dt_duyet_xong"):
        try:
            yc = [y for y in api_nh().ds_yeu_cau_cho_duyet(app, lk.HO_LIEN_KET[ma_dn]["sdt"]) if y["ma_yeu_cau"] not in ss.dt_bo_qua]
        except LoiApi:
            yc = []
    dac_biet = bool(uq or yc or ss.get("dt_duyet_xong"))
    with st.container(key="nh_than", border=False):
        try:
            if uq:
                man_uy_quyen_app(app, ma_dn, uq)
            elif not ma_dn:
                man_dang_nhap_dt(app)
            elif ss.get("dt_duyet_xong"):
                man_duyet_xong(app)
            elif yc:
                man_duyet_yeu_cau(app, ma_dn, yc[0])
            elif app == NH_CHINH:
                MAN.get(man, man_trang_chu)(ma_dn)
            else:
                MAN_PHU.get(man, man_trang_chu_phu)(ma_dn)
        except OSError:
            st.warning("Máy chủ ngân hàng đang bận, thử lại sau vài giây nha.")
            st.button("Thử lại", key="nut_thu_lai")
    if ss.get("nh_dn") and not dac_biet:
        ve_nav(ss.nh_dn, man, app != NH_CHINH)
    else:
        st.markdown("<div class='dt-dem-cho'></div>", unsafe_allow_html=True)


def _ve_thong_bao():
    tb = ss.get("dt_bao")
    if not tb:
        return
    da = _time.time() - tb["hien_luc"]
    if da > TG_THONG_BAO:
        ss.dt_bao = None
        return
    with st.container(key="dt_cham_bao"):
        st.markdown(f"<style>.st-key-dt_cham_bao {{ animation: dt-truot {TG_THONG_BAO}s cubic-bezier(.2,.85,.25,1) both; "
                    f"animation-delay: -{da:.2f}s; }}</style>" + gdt.the_thong_bao(tb, _time.time()), unsafe_allow_html=True)
        st.button("Mở thông báo", key="dt_mo_bao", on_click=_mo_thong_bao, args=(tb,))
    if ss.pop("dt_keu", False):
        with st.container(key="dt_ting"):
            st.iframe(gdt.tieng_ting() + f"<!--{tb['ma']}-->", height=1)


def ve_dien_thoai():
    """Giao diện điện thoại (bên thứ ba) = một điện thoại giả lập: màn hình chính, app ngân hàng, Tin nhắn, thông báo."""
    _khoi_tao_dt()
    sdt = sdt_chu()
    if ss.get("dt_toast"):
        st.toast(ss.pop("dt_toast"))
    st.markdown(gdt.CSS_DT, unsafe_allow_html=True)
    app = ss.dt_app
    with st.container(key="nh_khung"):
        st.markdown(f"<div class='nh-trang-thai'><span>{datetime.now(sl.TZ):%H:%M}</span><span class='nh-tai'></span>"
                    f"{gd.THANH_TRANG_THAI}</div>", unsafe_allow_html=True)
        if app is None:
            ve_man_hinh_chinh(sdt)
        elif app == "tin_nhan":
            ve_tin_nhan(sdt)
        else:
            ve_app_ngan_hang_dt(app)
        with st.container(key="dt_ve"):
            st.button("Về màn hình chính", key="dt_nut_ve", on_click=_chuyen_app, args=(None,))
        _ve_thong_bao()
    _theo_doi_dt_tu_dong()
    with st.container(key="dt_chon_chu"):
        st.radio("Điện thoại giả lập của", CHU_DT, format_func=TEN_CHU_DT.get, key="dt_chu", horizontal=True,
                 on_change=_doi_chu_dt)


def man_ban_giao(sdt_dt):
    """Tab trình duyệt trên laptop khi khách bấm đường dẫn kết nối của Ngân hàng A: điện thoại (giả lập) có app Ngân hàng A nên
    đường dẫn mở thẳng app trên điện thoại – như ngoài đời bấm đường dẫn ngân hàng trên điện thoại có cài app."""
    uq = ss.uq
    nh = uq["nh"]
    try:
        api_nh().kiem_yeu_cau_uy_quyen(nh, uq["tham_so"])
    except LoiApi:
        return False  # đường dẫn sai / đã xử lý → trang web của ngân hàng báo như cũ
    if not uq.get("ban_giao"):
        may_chu().mo_app_tren_dien_thoai(sdt_dt, dict(nh=nh, tham_so=uq["tham_so"]))
        uq["ban_giao"] = True
    st.markdown(gdt.CSS_DT, unsafe_allow_html=True)
    st.markdown(f"<div class='dt-ban-giao'><div class='logo' style='background:{LOGO_NH[nh][1]}'>{LOGO_NH[nh][0]}</div>"
                f"<h3>Đã mở app {ten_nh(nh)} trên điện thoại</h3><p>Điện thoại có cài app {ten_nh(nh)} nên đường dẫn mở "
                f"<b>thẳng app</b>, như ngoài đời. Bản demo: xem <b>điện thoại giả lập</b> ở tab App ngân hàng – app {ten_nh(nh)} "
                "đã mở sẵn yêu cầu của Xì Mi. Có thể đóng tab này.</p><div class='dt-dang-ve xong'><i></i>Đã chuyển sang điện thoại"
                "</div></div>",
                unsafe_allow_html=True)
    with st.container(key="dt_ban_giao_nut"):
        if st.button(f"Điện thoại không có app? Mở trang web {ten_nh(nh)}", key="dt_tren_web", use_container_width=True):
            uq["tren_web"] = True
            st.rerun()
    return True


GIAO_DIEN = {"dien_thoai": "📱 Điện thoại", "may_tinh": "💻 Máy tính"}
if "nh_gd" not in ss:  # mở lại trang vẫn giữ giao diện đã chọn (ghi trong địa chỉ trang ?gd=may_tinh)
    ss.nh_gd = "may_tinh" if st.query_params.get("gd") == "may_tinh" else "dien_thoai"
st.markdown(CSS + gd.CSS_CHON, unsafe_allow_html=True)
with st.container(key="nh_chon_gd"):
    st.radio("Giao diện", list(GIAO_DIEN), format_func=GIAO_DIEN.get, key="nh_gd", horizontal=True,
             label_visibility="collapsed")
MT = may_tinh()
if (st.query_params.get("gd") or "dien_thoai") != ss.nh_gd:
    st.query_params["gd"] = ss.nh_gd
if MT:
    st.markdown(gd.CSS_MAY_TINH, unsafe_allow_html=True)
_nhan_yeu_cau_uy_quyen()
UQ = bool(ss.get("uq"))  # đang ở trang ủy quyền (khách bấm đường dẫn của bên thứ ba)
ma_dn = None if UQ else ss.get("nh_dn")
man = ss.get("nh_man", "trang_chu")
nh_dn = ss.uq["nh"] if UQ else nh_dang_dung() if ma_dn else (ss.get("dn_nh") or NH_CHINH)
phu = BTB and ma_dn and nh_dn != NH_CHINH  # đang ở app ngân hàng phụ (B, C)
# Bên thứ ba: đường dẫn kết nối bấm trên laptop mà điện thoại giả lập đang mở → mở app trên điện thoại (không đăng nhập ở web)
BAN_GIAO = False
if UQ and BTB and not ss.uq.get("tren_web"):
    _sdt_dt = may_chu().dien_thoai_dang_mo()
    BAN_GIAO = bool(_sdt_dt) and man_ban_giao(_sdt_dt)
DT = BTB and not MT and not UQ  # giao diện điện thoại = điện thoại giả lập
if BAN_GIAO:
    pass
elif DT:
    ve_dien_thoai()
else:
    with st.container(key="nh_khung"):
        st.markdown(f"<div class='nh-trang-thai'><span>{datetime.now(sl.TZ):%H:%M}</span><span class='nh-tai'></span>"
                    f"{gd.THANH_TRANG_THAI}</div><div class='nh-dau'><div class='nh-logo' style='background:{LOGO_NH[nh_dn][1]}'>"
                    f"{LOGO_NH[nh_dn][0]}</div><div class='nh-ten-nh'>{ten_nh(nh_dn)}</div>"
                    + ("<span class='nh-ib'>Ngân hàng điện tử</span>" if MT else "")
                    + "<span class='nh-mo-phong'>Bản mô phỏng</span></div>", unsafe_allow_html=True)
        if ma_dn and MT:  # máy tính: thanh chức năng nằm ngang ngay dưới đầu trang
            ve_nav(ma_dn, man, phu)
        with st.container(key="nh_than", border=False):
            try:
                if UQ:
                    man_uy_quyen()
                elif not ma_dn and MT:
                    c_trai, c_phai = st.columns([1, 1], gap="large")
                    with c_trai:
                        gioi_thieu_web(ss.get("dn_nh") or NH_CHINH)
                    with c_phai:
                        man_dang_nhap()
                elif not ma_dn:
                    man_dang_nhap()
                elif phu:
                    MAN_PHU.get(man, man_trang_chu_phu)(ma_dn)
                else:
                    if man != "tro_ly" and _ma_dang_cho() and ss.get("nh_dai_tat") != _ma_dang_cho()[0]:
                        _dai_ma_tu_dong()
                    MAN.get(man, man_trang_chu)(ma_dn)
            except OSError:  # máy chủ giả lập bận quá lâu (tệp bị giữ) → báo nhẹ nhàng, không hiện lỗi đỏ giữa buổi demo
                st.warning("Máy chủ ngân hàng đang bận, thử lại sau vài giây nha.")
                st.button("Thử lại", key="nut_thu_lai")
        if ma_dn and not MT:  # điện thoại: thanh điều hướng dưới đáy
            ve_nav(ma_dn, man, phu)
if ss.pop("nh_cuon_len", None):
    with st.container(key="nh_cuon"):
        ss.nh_lan_cuon = ss.get("nh_lan_cuon", 0) + 1  # nội dung khác mỗi lần → trình duyệt nạp lại iframe, script chạy lại
        st.iframe(f"<script>/*{ss.nh_lan_cuon}*/const t=parent.document.querySelector('.st-key-nh_than');if(t)t.scrollTop=0;"
                  "const m=parent.document.querySelector('[data-testid=\"stMain\"]');if(m)m.scrollTop=0;parent.window.scrollTo(0,0);"
                  "</script>", height=1)
st.markdown("<div class='nh-chu-thich'>Bản mô phỏng app ngân hàng – " + ("Ngân hàng A, B, C là tên giả định" if BTB else
            "Ngân hàng A là tên giả định") + ", dữ liệu 100% giả lập.<br>"
            "Đội Xì Mi · AIC 2026</div>", unsafe_allow_html=True)
