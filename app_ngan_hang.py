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
from datetime import datetime

import streamlit as st

import dong_tien as dtn
import lien_ket as lk
import so_lieu_ngan_hang as sl
from may_chu_gia_lap import MayChu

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

# ------------------------------------------------------------------ giao diện
NAVY, HO_PHACH, NEN = "#16213D", "#E5A23A", "#EDF1F6"
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"], [data-testid="stStatusWidget"],
[data-testid="stSidebar"], [data-testid="collapsedControl"] {{ display: none !important; }}
[data-stale="true"], .stale-element {{ opacity: 1 !important; transition: none !important; }}
[data-testid="stMainBlockContainer"], .block-container {{ padding: 1.2rem 1rem 1.5rem !important; max-width: 760px; }}
.st-key-nh_khung, .st-key-nh_khung *:not([data-testid="stIconMaterial"]):not([class*="material"]) {{
  font-family: "Be Vietnam Pro", system-ui, -apple-system, "Segoe UI", sans-serif; }}
.st-key-nh_khung [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}

/* khung điện thoại */
.st-key-nh_khung {{ max-width: 400px; margin: 0 auto; gap: 0 !important; background: {NEN};
  border: 11px solid #121726; border-radius: 46px; overflow: hidden; box-shadow: 0 22px 48px rgba(16, 24, 40, .22); }}
.st-key-nh_khung .element-container {{ margin: 0; }}
.nh-trang-thai {{ background: {NAVY}; color: #fff; display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; font-weight: 600; padding: 8px 22px 6px; }}
.nh-tai {{ width: 86px; height: 20px; background: #121726; border-radius: 12px; }}
.nh-dau {{ background: {NAVY}; color: #fff; padding: 6px 16px 12px; display: flex; align-items: center; gap: 10px; }}
.nh-logo {{ width: 34px; height: 34px; border-radius: 10px; background: {HO_PHACH}; color: {NAVY}; display: grid;
  place-items: center; font-weight: 800; font-size: 14px; letter-spacing: -.02em; }}
.nh-ten-nh {{ font-weight: 700; font-size: 15.5px; flex: 1; }}
.nh-mo-phong {{ font-size: 10.5px; font-weight: 600; border: 1px solid rgba(255,255,255,.35); border-radius: 999px; padding: 2px 8px; }}

/* vùng nội dung cuộn trong máy */
.st-key-nh_than {{ height: clamp(380px, calc(100vh - 230px), 590px) !important; overflow-y: auto !important;
  overscroll-behavior: contain; padding: 14px 14px 18px !important; gap: 10px !important; flex: 0 0 auto !important; }}
.nh-chao {{ font-size: 13px; color: #687389; margin: 2px 2px 0; }}
.nh-chao b {{ display: block; font-size: 17px; color: #1B2333; }}
.nh-the {{ background: #fff; border-radius: 16px; padding: 14px 15px; box-shadow: 0 1px 2px rgba(16,24,40,.06); }}
.nh-the-tk {{ background: {NAVY}; color: #fff; border-radius: 18px; padding: 15px 16px 13px; }}
.nh-the-tk small {{ color: rgba(255,255,255,.72); font-size: 12px; }}
.nh-so-du {{ font-size: 26px; font-weight: 800; letter-spacing: .01em; margin: 2px 0 8px; font-variant-numeric: tabular-nums; }}
.nh-vao-nay {{ font-size: 12.5px; color: rgba(255,255,255,.85); border-top: 1px solid rgba(255,255,255,.15); padding-top: 8px; }}
.nh-vao-nay b {{ color: #8EE3B5; }}
.nh-muc {{ font-size: 14.5px; font-weight: 700; color: #1B2333; margin: 4px 2px 0; }}
.nh-gd {{ display: flex; justify-content: space-between; gap: 10px; padding: 9px 0; border-bottom: 1px solid #EEF1F5; }}
.nh-gd:last-child {{ border-bottom: 0; }}
.nh-gd-ten {{ font-size: 13.2px; color: #1B2333; line-height: 1.35; }}
.nh-gd-ten small {{ display: block; color: #8A93A6; font-size: 11.5px; }}
.nh-gd-tien {{ font-size: 13.5px; font-weight: 700; white-space: nowrap; font-variant-numeric: tabular-nums; }}
.nh-vao {{ color: #17875A; }} .nh-ra {{ color: #1B2333; }}
.nh-ngay {{ font-size: 12px; font-weight: 700; color: #687389; margin: 8px 2px 2px; }}
.nh-ghi-chu {{ font-size: 12px; color: #687389; line-height: 1.5; }}
.nh-dong {{ display: flex; justify-content: space-between; font-size: 13.5px; padding: 6px 0; border-bottom: 1px solid #EEF1F5; }}
.nh-dong:last-child {{ border-bottom: 0; }} .nh-dong span:first-child {{ color: #687389; }} .nh-dong b {{ text-align: right; }}

/* Trợ lý trên Zalo – điểm nhấn của app */
.nh-tro-ly {{ background: #FFF6E6; border: 1px solid #F3D9A6; border-radius: 16px; padding: 13px 15px; }}
.nh-tro-ly b.tieu-de {{ font-size: 15px; color: {NAVY}; }}
.nh-ma {{ font-size: 38px; font-weight: 800; letter-spacing: .12em; text-align: center; color: {NAVY};
  font-variant-numeric: tabular-nums; margin: 6px 0 4px; }}
.nh-thanh {{ height: 6px; border-radius: 3px; background: #E6E9F0; overflow: hidden; margin: 6px 0; }}
.nh-thanh > div {{ height: 100%; background: {HO_PHACH}; }}
.nh-dem {{ text-align: center; font-size: 13px; color: #687389; }}
.nh-ok {{ background: #E8F6EF; color: #17663F; border-radius: 12px; padding: 10px 12px; font-size: 13px; margin-top: 8px; }}
.nh-co, .nh-khong {{ font-size: 13px; line-height: 1.6; }}
.nh-co span {{ color: #17875A; font-weight: 700; }} .nh-khong span {{ color: #C0392B; font-weight: 700; }}

/* nút */
.st-key-nh_khung .stButton button {{ border-radius: 12px; font-weight: 600; }}
.st-key-nh_khung .stButton button[kind="primary"], .st-key-nh_khung [data-testid="stBaseButton-primary"],
.st-key-nh_khung [data-testid="stBaseButton-primaryFormSubmit"] {{ background: {NAVY}; border-color: {NAVY}; color: #fff; }}
.st-key-nh_luoi {{ flex-wrap: wrap !important; gap: 8px !important; }}
.st-key-nh_luoi > div {{ flex: 1 1 30% !important; min-width: 30% !important; }}
.st-key-nh_luoi .stButton button {{ width: 100%; height: 62px; background: #fff; border: 1px solid #E3E7EE; font-size: 12.5px;
  line-height: 1.25; padding: 4px; color: #1B2333; }}
.st-key-nh_luoi .st-key-o_tro_ly button {{ background: #FFF6E6; border-color: #F3D9A6; color: {NAVY}; }}
.st-key-nh_nav {{ background: #fff; border-top: 1px solid #E3E7EE; padding: 6px 6px 10px; gap: 4px !important; flex-wrap: nowrap !important; }}
.st-key-nh_nav > div {{ flex: 1 1 0 !important; min-width: 0 !important; }}
.st-key-nh_nav .stButton button {{ width: 100%; border: 0; background: transparent; font-size: 11px; color: #8A93A6;
  padding: 4px 0; min-height: 48px; line-height: 1.15; }}
.st-key-nh_nav .stButton button p {{ white-space: nowrap; font-size: 11px; margin: 0; }}
.st-key-nh_khung [data-testid="stTextInput"] input {{ font-size: 15px; }}
.nh-chu-thich {{ max-width: 400px; margin: 10px auto 0; text-align: center; color: #6b7487; font-size: 12px; line-height: 1.45; }}

/* mở bằng điện thoại thật: bỏ viền máy, tràn màn hình */
@media (max-width: 640px) {{
  [data-testid="stMainBlockContainer"], .block-container {{ padding: 0 !important; }}
  .st-key-nh_khung {{ max-width: none; border: 0; border-radius: 0; box-shadow: none; }}
  .nh-trang-thai {{ display: none; }}
  .nh-dau {{ padding-top: 12px; }}
  .st-key-nh_than {{ height: calc(100dvh - 140px) !important; }}
  .nh-chu-thich {{ display: none; }}
  .st-key-nh_khung [data-testid="stTextInput"] input {{ font-size: 16px; }}
}}
</style>
"""


def _nut_nav_dang_chon(man):
    """Tô màu nút điều hướng đang chọn."""
    return (f"<style>.st-key-nav_{man} button {{ color: {NAVY} !important; font-weight: 800 !important; "
            f"box-shadow: inset 0 3px 0 {HO_PHACH} !important; }}</style>")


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
    return dtn.cong_khai(dtn.dong_tien(ma, sl.tien_vao(now, moc), now, "thang_nay"))


def thu_chi_thang(ma):
    demo = may_chu().doc_moc()
    now = sl.gio_hien_tai(demo)
    moc = sl.moc_cua_bot(demo, now)
    return _thu_chi_thang(ma, now.replace(second=59, microsecond=0).isoformat(), moc.isoformat() if moc else None)


def so_no(ma):
    """Sổ nợ khách của hộ (chủ hộ ghi/gạch qua Trợ lý Zalo; app chỉ xem). Chưa có thì nạp sổ mẫu như bot."""
    ds = may_chu().doc_so_no(ma)
    if ds is None:
        ds = dtn.so_no_mau(ma, datetime.now())
        may_chu().luu_so_no(ma, ds)
    return [x for x in ds if x["con_lai"] > 0]


def so_lieu_hien_tai(ma):
    demo = may_chu().doc_moc()
    now = sl.gio_hien_tai(demo)
    moc = sl.moc_cua_bot(demo, now)
    return _so_lieu(ma, now.replace(second=59, microsecond=0).isoformat(), moc.isoformat() if moc else None), now


def dung_mat_khau(mk):
    bam = hashlib.pbkdf2_hmac("sha256", (mk or "").encode(), MUOI, 120000).hex()
    return hmac.compare_digest(bam, BAM_MAT_KHAU)


def ve_gd(ds, theo_ngay=False):
    if not ds:
        st.markdown("<div class='nh-ghi-chu'>Chưa có giao dịch.</div>", unsafe_allow_html=True)
        return
    html, ngay_cu = [], None
    for x in ds:
        t = x["thoi_gian"]
        if theo_ngay and t.date() != ngay_cu:
            if html:
                html.append("</div>")
            ngay_cu = t.date()
            html.append(f"<div class='nh-ngay'>{t:%d/%m/%Y}</div><div class='nh-the' style='padding:4px 14px'>")
        lop = "nh-vao" if x["so_tien"] > 0 else "nh-ra"
        phu = f"{t:%H:%M}" + ("" if theo_ngay else f" · {t:%d/%m}") + (f" · {x['ngan_hang']}" if x.get("ngan_hang") else "")
        html.append(f"<div class='nh-gd'><div class='nh-gd-ten'>{x['mo_ta']}<small>{phu}</small></div>"
                    f"<div class='nh-gd-tien {lop}'>{sl.tien(x['so_tien'], dau=True)}</div></div>")
    if theo_ngay:
        html.append("</div>")
        st.markdown("".join(html), unsafe_allow_html=True)
    else:
        st.markdown("<div class='nh-the' style='padding:4px 14px'>" + "".join(html) + "</div>", unsafe_allow_html=True)


def di(man):
    ss.nh_man = man


# ------------------------------------------------------------------ màn hình
def man_dang_nhap():
    st.markdown("<div class='nh-chao'>Chào mừng đến<b>Ngân hàng Demo</b></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-ghi-chu'>Bản mô phỏng phục vụ cuộc thi AIC 2026 (đội Xì Mi), không phải app của ngân hàng "
                "thật. <b>Đừng nhập mật khẩu thật của bạn.</b></div>", unsafe_allow_html=True)
    with st.form("dang_nhap", border=False):
        sdt_go = st.text_input("Số điện thoại", placeholder="0900 000 001")
        mk = st.text_input("Mật khẩu", type="password")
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
    st.markdown("<div class='nh-the nh-ghi-chu'><b>Tài khoản demo</b><br>"
                "0900 000 001 – chị Lan, quán bún<br>0900 000 002 – anh Tâm, tạp hóa<br>0900 000 003 – cô Hoa, sạp vải<br>"
                f"Mật khẩu chung: <code>{MAT_KHAU_DEMO_HIEN}</code></div>", unsafe_allow_html=True)


def man_trang_chu(ma):
    s, now = so_lieu_hien_tai(ma)
    tk = s["tai_khoan"]
    st.markdown(f"<div class='nh-chao'>Xin chào,<b>{tk['ho_ten']}</b></div>", unsafe_allow_html=True)
    so_du = sl.tien(s["so_du"]) if ss.get("nh_hien_so_du") else "•••••••• đ"
    st.markdown(f"<div class='nh-the-tk'><small>Tài khoản kinh doanh · {sl.stk_dep(tk['stk'])}</small>"
                f"<div><small>Số dư khả dụng</small></div><div class='nh-so-du'>{so_du}</div>"
                f"<div class='nh-vao-nay'>Tiền vào hôm nay: <b>+{sl.tien(s['vao_hom_nay'])}</b> · {s['so_khoan_hom_nay']} khoản"
                f" · cập nhật {now:%H:%M}</div></div>", unsafe_allow_html=True)
    st.button("🙈 Ẩn số dư" if ss.get("nh_hien_so_du") else "👁 Hiện số dư", key="nut_so_du",
              on_click=lambda: ss.update(nh_hien_so_du=not ss.get("nh_hien_so_du")))
    with st.container(horizontal=True, key="nh_luoi"):
        for khoa, nhan, man in (("o_chuyen", "💸 Chuyển tiền", "chuyen_tien"), ("o_nhan", "📥 Nhận tiền", "nhan_tien"),
                                ("o_lich_su", "🧾 Lịch sử", "lich_su"), ("o_vay", "🏠 Khoản vay", "khoan_vay"),
                                ("o_tiet_kiem", "🐷 Tiết kiệm", "tiet_kiem"), ("o_tro_ly", "💬 Trợ lý Zalo", "tro_ly")):
            st.button(nhan, key=khoa, on_click=di, args=(man,))
    so_tb = len(may_chu().thiet_bi(ma))
    st.markdown("<div class='nh-tro-ly'><b class='tieu-de'>💬 Trợ lý trên Zalo</b><br><span class='nh-ghi-chu'>"
                + (f"Đang liên kết với <b>{so_tb} máy Zalo</b>. Hỏi tiền vào, tổng kết bán hàng, lịch trả nợ ngay trong Zalo."
                   if so_tb else "Hỏi “sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa” ngay trong Zalo. "
                                 "Bấm <b>Trợ lý Zalo</b> để lấy mã liên kết.") + "</span></div>", unsafe_allow_html=True)
    tc = thu_chi_thang(ma)
    if not tc.get("chua_toi") and not tc.get("ngoai_khoang"):
        st.markdown(f"<div class='nh-the'><div class='nh-muc' style='margin:0 0 4px'>Thu chi {tc['ky']} (qua tài khoản)</div>"
                    f"<div class='nh-dong'><span>Tiền bán hàng vào</span><b class='nh-vao'>{tc['tien_ban_hang_vao_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Chi phí kinh doanh</span><b>{tc['chi_phi_kinh_doanh_hien_thi']}</b></div>"
                    f"<div class='nh-dong'><span>Còn lại</span><b>{tc['chenh_lech_thu_tru_chi_phi_hien_thi']}</b></div>"
                    "<div class='nh-ghi-chu' style='margin-top:6px'>Không phải lợi nhuận: chưa gồm tiền mặt, hàng tồn. "
                    "Rút tiền mặt, trả gốc vay không tính là chi phí.</div></div>", unsafe_allow_html=True)
    st.markdown("<div class='nh-muc'>Giao dịch gần đây</div>", unsafe_allow_html=True)
    ve_gd(s["giao_dich"][:6])
    st.button("Xem tất cả giao dịch", key="nut_xem_het", on_click=di, args=("lich_su",))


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
    st.markdown(f"<div class='nh-the'><div class='nh-dong'><span>Tiền vào</span><b class='nh-vao'>+{sl.tien(vao)}</b></div>"
                f"<div class='nh-dong'><span>Tiền ra</span><b>−{sl.tien(ra)}</b></div>"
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
        st.download_button("⬇️ Tải sao kê (mở bằng Excel)", buf.getvalue().encode("utf-8-sig"), key="nut_sao_ke",
                           file_name=f"sao_ke_ngan_hang_demo_{ma}_{ky.replace(' ', '_')}.csv", mime="text/csv",
                           use_container_width=True)
    ve_gd(ds[:80], theo_ngay=True)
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
    """Ô mã liên kết: đếm ngược tới hết hạn; khi bot dùng mã thì báo đã liên kết."""
    con = max(0, int(han - _time.time()))
    tt = may_chu().trang_thai_ma(ma) or {}
    if tt.get("dung_luc"):
        st.markdown(f"<div class='nh-the'><div class='nh-ma' style='opacity:.35'>{lk.hien_ma(ma)}</div>"
                    f"<div class='nh-ok'>✅ Đã liên kết: một máy Zalo (•••{tt.get('may') or ''}) vừa dùng mã này. "
                    "Mã không dùng được nữa.</div></div>", unsafe_allow_html=True)
        if not ss.get("nh_da_bao_" + ma):
            ss["nh_da_bao_" + ma] = True
            st.rerun()  # vẽ lại cả trang để danh sách thiết bị cập nhật
        return
    if con <= 0:
        st.markdown(f"<div class='nh-the'><div class='nh-ma' style='opacity:.35'>{lk.hien_ma(ma)}</div>"
                    "<div class='nh-dem'>Mã đã hết hạn. Bấm “Lấy mã mới”.</div></div>", unsafe_allow_html=True)
        return
    st.markdown(f"<div class='nh-the'><div class='nh-dem'>Mã liên kết trợ lý</div><div class='nh-ma'>{lk.hien_ma(ma)}</div>"
                f"<div class='nh-thanh'><div style='width:{100 * con / lk.CHU_KY_GIAY:.1f}%'></div></div>"
                f"<div class='nh-dem'>Hết hạn sau <b>{con // 60}:{con % 60:02d}</b> · chỉ dùng <b>một lần</b></div></div>",
                unsafe_allow_html=True)


_o_ma_tu_dong = _MANH(run_every=1)(_o_ma) if _MANH else _o_ma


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
    if buoc is None:
        st.button("Lấy mã liên kết Zalo", key="nut_lay_ma", type="primary", use_container_width=True,
                  on_click=lambda: ss.update(nh_buoc_ma="mk"))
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
                may_chu().ghi_dang_nhap(sdt, True)
                ma_moi, han = may_chu().cap_ma(ma)
                ss.nh_ma, ss.nh_buoc_ma = (ma_moi, han), "hien"
                st.rerun()
            con = may_chu().ghi_dang_nhap(sdt, False)
            if con:
                st.error(f"Mật khẩu chưa đúng. Còn {con} lần thử.")
            else:
                ss.nh_dn = None
                st.rerun()
    else:
        ma_lk, han = ss.nh_ma
        _o_ma_tu_dong(ma_lk, han)
        st.markdown(f"<div class='nh-the nh-ghi-chu'><b>Trên điện thoại, mở Zalo:</b><br>1. Nhắn cho <b>{TEN_BOT}</b> "
                    f"(quét mã QR của đội).<br>2. Nhắn số điện thoại <b>{sdt[:4]} {sdt[4:7]} {sdt[7:]}</b>.<br>"
                    f"3. Nhắn mã liên kết ở trên (gửi chung một tin cũng được).<br>4. Trợ lý báo đã liên kết là xong, "
                    "lần sau không cần nhập lại.</div>", unsafe_allow_html=True)
        st.button("Lấy mã mới", key="nut_ma_moi", use_container_width=True, on_click=lambda: ss.update(nh_buoc_ma="mk"))
    no = so_no(ma)
    st.markdown(f"<div class='nh-muc'>📒 Sổ nợ khách ({len(no)} người)</div>", unsafe_allow_html=True)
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
        c1.markdown(f"<div class='nh-gd-ten'>Zalo •••{v['may']}<small>liên kết {datetime.fromtimestamp(v['luc']):%H:%M %d/%m} · "
                    f"{v.get('cach') or ''}</small></div>", unsafe_allow_html=True)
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
    if st.button("Đăng xuất", key="nut_dang_xuat", use_container_width=True):
        for k in ("nh_dn", "nh_man", "nh_ma", "nh_buoc_ma", "nh_hien_so_du"):
            ss.pop(k, None)
        st.rerun()
    st.markdown("<div class='nh-ghi-chu'>Ngân hàng Demo là ngân hàng giả định; mọi số liệu là giả lập. App thật dùng sinh trắc "
                "học hoặc Smart OTP; bản demo dùng mật khẩu vì chạy trên máy tính.</div>", unsafe_allow_html=True)


MAN = {"trang_chu": man_trang_chu, "lich_su": man_lich_su, "khoan_vay": man_khoan_vay, "tiet_kiem": man_tiet_kiem,
       "chuyen_tien": man_chuyen_tien, "nhan_tien": man_nhan_tien, "tro_ly": man_tro_ly, "tai_khoan": man_tai_khoan}
NAV = (("trang_chu", "🏠  \nTrang chủ"), ("lich_su", "🧾  \nLịch sử"), ("tro_ly", "💬  \nTrợ lý"), ("tai_khoan", "👤  \nTài khoản"))

# ------------------------------------------------------------------ dựng trang
st.markdown(CSS, unsafe_allow_html=True)
ma_dn = ss.get("nh_dn")
man = ss.get("nh_man", "trang_chu")
with st.container(key="nh_khung"):
    st.markdown(f"<div class='nh-trang-thai'><span>{datetime.now(sl.TZ):%H:%M}</span><span class='nh-tai'></span>"
                "<span>4G ▮▮▮</span></div><div class='nh-dau'><div class='nh-logo'>ND</div>"
                "<div class='nh-ten-nh'>Ngân hàng Demo</div><span class='nh-mo-phong'>Bản mô phỏng</span></div>",
                unsafe_allow_html=True)
    with st.container(key="nh_than", border=False):
        if not ma_dn:
            man_dang_nhap()
        else:
            MAN.get(man, man_trang_chu)(ma_dn)
    if ma_dn:
        st.markdown(_nut_nav_dang_chon(man if man in dict(NAV) else "trang_chu"), unsafe_allow_html=True)
        with st.container(horizontal=True, key="nh_nav"):
            for k, nhan in NAV:
                st.button(nhan, key=f"nav_{k}", on_click=di, args=(k,))
st.markdown("<div class='nh-chu-thich'>Bản mô phỏng app ngân hàng – Ngân hàng Demo là tên giả định, dữ liệu 100% giả lập.<br>"
            "Đội Xì Mi · AIC 2026</div>", unsafe_allow_html=True)
