"""Giao diện App Ngân hàng A: bộ icon nét (tự vẽ, không lấy của ngân hàng thật nào) và CSS.
Màu: xanh đêm (thương hiệu giả định) + hổ phách (điểm nhấn duy nhất: Trợ lý trên Zalo), nền xám xanh nhạt, chữ Be Vietnam Pro.
"""
import re
from urllib.parse import quote

NAVY, NAVY_DAM, HO_PHACH, NEN = "#16213D", "#0F1830", "#E5A23A", "#F1F3F8"
CHU, CHU_PHU, VIEN = "#141B2D", "#69728A", "#E4E8F0"
XANH_LA, DO = "#12805C", "#C2412D"

# icon 24×24, nét 1.8 – vẽ bằng currentColor (đổi màu bằng CSS / tham số)
_NET = {
    "chuyen": '<path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/>',
    "nhan": '<rect x="4" y="4" width="6" height="6" rx="1.2"/><rect x="14" y="4" width="6" height="6" rx="1.2"/>'
            '<rect x="4" y="14" width="6" height="6" rx="1.2"/><path d="M14 14h2.5v2.5H14zM18 14h2M14 19.5h2M18.5 17.5v2.5h1.5"/>',
    "lich_su": '<path d="M6 3.5h12v17l-2.5-1.6-2 1.6-2-1.6-2 1.6-2-1.6L6 20.5z"/><path d="M9 8.5h6M9 12h6M9 15.5h3.5"/>',
    "vay": '<path d="M3.5 10.5 12 4l8.5 6.5"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5.5h4V20"/>',
    "tiet_kiem": '<path d="M12 20.5v-8"/><path d="M12 12.5c0-4.4 3.1-7.5 7.5-7.5 0 4.4-3.1 7.5-7.5 7.5z"/>'
                 '<path d="M12 15c0-3.3-2.2-5.5-5.5-5.5 0 3.3 2.2 5.5 5.5 5.5z"/>',
    "tro_ly": '<path d="M5 4.5h14A1.5 1.5 0 0 1 20.5 6v9a1.5 1.5 0 0 1-1.5 1.5h-7.5L7 20v-3.5H5A1.5 1.5 0 0 1 3.5 15V6A1.5 1.5 0 0 1 5 4.5z"/>'
              '<path d="M8.5 10.5h.01M12 10.5h.01M15.5 10.5h.01" stroke-width="2.6"/>',
    "chuong": '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>',
    "mat": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "mat_tat": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>'
               '<path d="M4 4l16 16"/>',
    "nha": '<path d="M4 11 12 4l8 7"/><path d="M6.5 9.5V20h11V9.5"/>',
    "nguoi": '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20.5c1-3.8 3.9-5.8 7.5-5.8s6.5 2 7.5 5.8"/>',
    "vao": '<path d="M17 7 7 17M7 9.5V17h7.5"/>',
    "ra": '<path d="M7 17 17 7M9.5 7H17v7.5"/>',
    "nhap_hang": '<path d="M3 4.5h2.2l2.1 10.5h10.9l2-7.5H6.2"/><circle cx="9" cy="19" r="1.4"/><circle cx="17" cy="19" r="1.4"/>',
    "dien": '<path d="M13 3 5.5 13.5H11l-1 7.5 7.5-10.5H12z"/>',
    "nuoc": '<path d="M12 3.5s6 6.8 6 10.8a6 6 0 0 1-12 0c0-4 6-10.8 6-10.8z"/>',
    "mat_bang": '<path d="M4.5 9 5.5 4h13l1 5"/><path d="M4.5 9h15v1.5a2.6 2.6 0 0 1-5 1 2.6 2.6 0 0 1-5 0 2.6 2.6 0 0 1-5-1z"/>'
                '<path d="M5.5 12.5V20h13v-7.5"/>',
    "tra_no": '<path d="M3 9.5 12 4l9 5.5"/><path d="M5.5 10.5v7M9.5 10.5v7M14.5 10.5v7M18.5 10.5v7M3.5 20h17"/>',
    "rut_tien_mat": '<rect x="3" y="6.5" width="18" height="11" rx="2"/><circle cx="12" cy="12" r="2.6"/><path d="M6.5 9.5v5M17.5 9.5v5"/>',
    "chuyen_ca_nhan": '<path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/>',
    "sao_chep": '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2"/><path d="M15.5 8.5V5.5a1.5 1.5 0 0 0-1.5-1.5H5.5A1.5 1.5 0 0 0 4 5.5V14a1.5 1.5 0 0 0 1.5 1.5h3"/>',
    "khien": '<path d="M12 3 19.5 6v5.6c0 4.6-3.2 7.7-7.5 9.4-4.3-1.7-7.5-4.8-7.5-9.4V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
    "dang_xuat": '<path d="M14.5 4h4.5v16h-4.5M10 8l-4 4 4 4M6 12h10"/>',
    "tai_ve": '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19.5h14"/>',
    "van_tay": '<path d="M12 11v3.5c0 2-.6 3.8-1.8 5.3"/><path d="M8.5 9.6A4 4 0 0 1 16 11v2.2c0 2.8-.8 5.2-2.3 7"/>'
               '<path d="M5.6 8a7 7 0 0 1 13.3 3v1.5c0 1.6-.2 3.1-.7 4.5"/><path d="M4.2 13.5c.2-.8.3-1.6.3-2.5"/>'
               '<path d="M8 14c0 2-.5 3.7-1.5 5.2"/><path d="M7.3 4.6A8.9 8.9 0 0 1 20.6 9"/>',
}
NHAN_LOAI_CHI = {"nhap_hang": ("#B4530C", "#FDF0E4"), "dien": ("#A16207", "#FEF6D8"), "nuoc": ("#1D63B8", "#E6F0FC"),
                 "mat_bang": ("#6D3FB8", "#F0EAFB"), "tra_no": (NAVY, "#E7EBF4"), "rut_tien_mat": ("#4B5563", "#EEF0F3"),
                 "chuyen_ca_nhan": ("#4B5563", "#EEF0F3"), "vao": (XANH_LA, "#E3F4EC"), "ra": ("#4B5563", "#EEF0F3")}


def icon(ten, mau="currentColor", co=20, net=1.8):
    return (f'<svg width="{co}" height="{co}" viewBox="0 0 24 24" fill="none" stroke="{mau}" stroke-width="{net}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_NET[ten]}</svg>')


def _uri(ten, mau):
    svg = icon(ten, mau, 24).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    return "url(\"data:image/svg+xml," + quote(svg) + "\")"


def icon_giao_dich(x):
    """(tên icon, màu nét, màu nền) cho một dòng giao dịch."""
    if x["so_tien"] > 0:
        return ("vao",) + NHAN_LOAI_CHI["vao"]
    k = x.get("loai_chi") or "ra"
    k = k if k in _NET else "ra"
    return (k,) + NHAN_LOAI_CHI.get(k, NHAN_LOAI_CHI["ra"])


def sparkline(gia_tri, rong=112, cao=40):
    """Đường tiền vào 7 ngày (SVG nhỏ trong thẻ số dư)."""
    if not gia_tri or max(gia_tri) <= 0:
        return ""
    m = max(gia_tri)
    n = len(gia_tri)
    diem = [(round(i * rong / (n - 1), 1), round(cao - 4 - (v / m) * (cao - 10), 1)) for i, v in enumerate(gia_tri)]
    duong = " ".join(f"{a},{b}" for a, b in diem)
    vung = f"0,{cao} " + duong + f" {rong},{cao}"
    x, y = diem[-1]
    return (f'<svg class="tk-spark" width="{rong}" height="{cao}" viewBox="0 0 {rong} {cao}" aria-label="Tiền vào 7 ngày">'
            f'<defs><linearGradient id="sg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{HO_PHACH}" stop-opacity=".35"/>'
            f'<stop offset="1" stop-color="{HO_PHACH}" stop-opacity="0"/></linearGradient></defs>'
            f'<polygon points="{vung}" fill="url(#sg)"/><polyline points="{duong}" fill="none" stroke="{HO_PHACH}" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/><circle cx="{x}" cy="{y}" r="3" fill="{HO_PHACH}"/></svg>')


def vong_dem(con, tong, co=72):
    """Vòng đếm ngược quanh thời gian còn lại của mã liên kết."""
    r = co / 2 - 5
    chu_vi = 2 * 3.14159 * r
    lech = chu_vi * (1 - max(0, min(1, con / tong)))
    return (f'<svg width="{co}" height="{co}" viewBox="0 0 {co} {co}" class="vong-dem"><circle cx="{co / 2}" cy="{co / 2}" r="{r}" '
            f'fill="none" stroke="{VIEN}" stroke-width="5"/><circle cx="{co / 2}" cy="{co / 2}" r="{r}" fill="none" stroke="{HO_PHACH}" '
            f'stroke-width="5" stroke-linecap="round" stroke-dasharray="{chu_vi:.1f}" stroke-dashoffset="{lech:.1f}" '
            f'transform="rotate(-90 {co / 2} {co / 2})"/><text x="50%" y="53%" text-anchor="middle" dominant-baseline="middle" '
            f'font-size="15" font-weight="700" fill="{CHU}">{con // 60}:{con % 60:02d}</text></svg>')


_O_NHANH = [("o_chuyen", "chuyen", "#1D4ED8", "#E8EEFC"), ("o_nhan", "nhan", "#0F766E", "#E3F3F1"),
            ("o_lich_su", "lich_su", "#6D3FB8", "#F0EAFB"), ("o_vay", "vay", "#B4530C", "#FDF0E4"),
            ("o_tiet_kiem", "tiet_kiem", XANH_LA, "#E3F4EC"), ("o_tro_ly", "tro_ly", "#8A5A00", "#FCEBC8"),
            ("o_ung_dung", "khien", NAVY, "#E7EBF4")]
_NAV = [("trang_chu", "nha"), ("lich_su", "lich_su"), ("tro_ly", "tro_ly"), ("ung_dung", "khien"), ("tai_khoan", "nguoi")]


def _css_icon_nut():
    dong = []
    for khoa, ten, mau, nen in _O_NHANH:
        dong.append(f".st-key-{khoa} button::before {{ background: {nen} {_uri(ten, mau)} center / 22px no-repeat; }}")
    for khoa, ten in _NAV:
        dong.append(f".st-key-nav_{khoa} button::before {{ background: {_uri(ten, CHU_PHU)} center / 22px no-repeat; }}")
        dong.append(f".st-key-nav_{khoa}.dang-chon button::before, .nav-chon-{khoa} .st-key-nav_{khoa} button::before "
                    f"{{ background-image: {_uri(ten, NAVY)}; }}")
    dong.append(f".st-key-nut_so_du button::before {{ background: {_uri('mat', '#FFFFFF')} center / 20px no-repeat; }}")
    dong.append(f".st-key-nut_so_du.dang-hien button::before, .so-du-hien .st-key-nut_so_du button::before "
                f"{{ background-image: {_uri('mat_tat', '#FFFFFF')}; }}")
    dong.append(f".st-key-nut_sao_ke button::before {{ background: {_uri('tai_ve', NAVY)} center / 18px no-repeat; }}")
    dong.append(f".st-key-nut_dang_xuat button::before {{ background: {_uri('dang_xuat', DO)} center / 18px no-repeat; }}")
    return "\n".join(dong)


def nav_dang_chon(man):
    """CSS tô mục điều hướng đang chọn (Streamlit không cho gắn class động → sinh CSS theo màn)."""
    ten = dict(_NAV).get(man, "nha")
    return (f"<style>.st-key-nav_{man} button {{ color: {NAVY} !important; font-weight: 700 !important; }}"
            f".st-key-nav_{man} button::before {{ background-image: {_uri(ten, NAVY)} !important; }}"
            f".st-key-nav_{man} button::after {{ content: ''; position: absolute; top: -6px; left: 32%; right: 32%; height: 3px; "
            f"border-radius: 0 0 3px 3px; background: {HO_PHACH}; }}</style>")


def so_du_dang_hien(hien):
    return (f"<style>.st-key-nut_so_du button::before {{ background-image: {_uri('mat_tat' if hien else 'mat', '#FFFFFF')} "
            f"!important; }}</style>")


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700;800&display=swap');
#MainMenu, header[data-testid="stHeader"], footer, [data-testid="stToolbar"], [data-testid="stStatusWidget"],
[data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none !important; }
/* dòng "Press Enter to submit form" Streamlit chèn vào ô nhập trong form: đè lên chữ gợi ý ở ô hẹp, app ngân hàng thật không có */
[data-testid="InputInstructions"] { display: none !important; }
[data-stale="true"], .stale-element { opacity: 1 !important; transition: none !important; }
.stApp { background: radial-gradient(1200px 600px at 50% -10%, #E3E8F3 0%, #F4F6FA 60%) !important; }
[data-testid="stMainBlockContainer"], .block-container { padding: 1.1rem 1rem 1.2rem !important; max-width: 760px; }
.st-key-nh_khung, .st-key-nh_khung *:not([data-testid="stIconMaterial"]):not([class*="material"]) {
  font-family: "Be Vietnam Pro", system-ui, -apple-system, "Segoe UI", sans-serif; }
.st-key-nh_khung [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
.st-key-nh_khung [data-testid="stMarkdownContainer"] p { margin: 0; }
.st-key-nh_khung .element-container { margin: 0; }

/* ---------- khung điện thoại */
.st-key-nh_khung { max-width: 400px; margin: 0 auto; gap: 0 !important; background: NEN;
  border: 11px solid #0D1220; border-radius: 48px; overflow: hidden;
  box-shadow: 0 30px 60px -12px rgba(15, 24, 48, .38), 0 0 0 1.5px #2A3247 inset; }
.nh-trang-thai { background: NAVY_DAM; color: #fff; display: flex; justify-content: space-between; align-items: center;
  font-size: 12.5px; font-weight: 600; padding: 9px 24px 5px; letter-spacing: .01em; }
.nh-trang-thai .phai { display: flex; gap: 5px; align-items: center; }
.nh-tai { width: 92px; height: 22px; background: #05080F; border-radius: 14px; }
.nh-dau { background: NAVY_DAM; color: #fff; padding: 6px 16px 12px; display: flex; align-items: center; gap: 10px; }
.nh-logo { width: 32px; height: 32px; border-radius: 9px; background: linear-gradient(145deg, #F2B95A, HO_PHACH);
  color: NAVY_DAM; display: grid; place-items: center; font-weight: 800; font-size: 13px; letter-spacing: -.03em;
  box-shadow: 0 2px 6px rgba(229,162,58,.35); }
.nh-ten-nh { font-weight: 700; font-size: 15px; flex: 1; }
.nh-mo-phong { font-size: 10.5px; font-weight: 600; color: rgba(255,255,255,.82); border: 1px solid rgba(255,255,255,.28);
  border-radius: 999px; padding: 2px 8px; }

/* ---------- vùng nội dung cuộn */
.st-key-nh_than { height: clamp(380px, calc(100vh - 300px), 596px) !important; overflow-y: auto !important;
  overscroll-behavior: contain; padding: 14px 14px 20px !important; gap: 12px !important; flex: 0 0 auto !important;
  scrollbar-width: none; }
.st-key-nh_than::-webkit-scrollbar { display: none; }

/* ---------- chữ, thẻ chung */
.nh-chao { font-size: 13px; color: CHU_PHU; margin: 2px 2px 0; }
.nh-chao b { display: block; font-size: 17px; color: CHU; }
.nh-the { background: #fff; border-radius: 18px; padding: 14px 15px; box-shadow: 0 1px 2px rgba(20,27,45,.05), 0 6px 16px -10px rgba(20,27,45,.18); }
.nh-muc { font-size: 15px; font-weight: 700; color: CHU; margin: 6px 2px 0; display: flex; justify-content: space-between; align-items: baseline; }
.nh-muc small { font-size: 12px; font-weight: 500; color: CHU_PHU; margin-left: 10px; text-align: right; }
.nh-ghi-chu { font-size: 12px; color: CHU_PHU; line-height: 1.5; }
.nh-dong { display: flex; justify-content: space-between; gap: 12px; font-size: 13.5px; padding: 7px 0; border-bottom: 1px solid #EEF1F6; }
.nh-dong:last-child { border-bottom: 0; } .nh-dong span:first-child { color: CHU_PHU; } .nh-dong b { text-align: right; color: CHU; }
.nh-vao { color: XANH_LA !important; } .nh-ra { color: CHU; }

/* ---------- đầu trang chủ */
.tc-dau { display: flex; align-items: center; gap: 11px; padding: 0 2px; }
.tc-anh { width: 42px; height: 42px; border-radius: 50%; background: linear-gradient(145deg, #2B3B66, NAVY); color: #fff;
  display: grid; place-items: center; font-weight: 700; font-size: 16px; flex: none; box-shadow: 0 0 0 2px #fff, 0 0 0 3.5px #D9DFEA; }
.tc-chao { flex: 1; font-size: 12.5px; color: CHU_PHU; line-height: 1.3; }
.tc-chao b { display: block; font-size: 16px; color: CHU; }
.tc-chuong { position: relative; width: 40px; height: 40px; border-radius: 12px; background: #fff; display: grid; place-items: center;
  color: CHU; box-shadow: 0 1px 2px rgba(20,27,45,.06); }
.tc-chuong i { position: absolute; top: 8px; right: 9px; width: 8px; height: 8px; border-radius: 50%; background: DO; box-shadow: 0 0 0 2px #fff; }

/* ---------- thẻ tài khoản */
.nh-the-tk { position: relative; color: #fff; border-radius: 22px; padding: 16px 17px 14px; overflow: hidden;
  background: radial-gradient(240px 160px at 110% -20%, rgba(229,162,58,.32), transparent 60%),
              radial-gradient(200px 140px at -10% 120%, rgba(90,120,210,.35), transparent 60%),
              linear-gradient(140deg, #22325E 0%, NAVY 52%, NAVY_DAM 100%);
  box-shadow: 0 14px 28px -14px rgba(15,24,48,.65); }
.tk-loai { font-size: 12px; color: rgba(255,255,255,.72); display: flex; align-items: center; gap: 6px; }
.tk-stk { font-size: 13.5px; font-weight: 600; letter-spacing: .06em; margin-top: 2px; display: flex; align-items: center; gap: 6px;
  font-variant-numeric: tabular-nums; }
.tk-stk svg { opacity: .7; }
.tk-nhan { font-size: 12px; color: rgba(255,255,255,.72); margin-top: 12px; }
.nh-so-du { font-size: 27px; font-weight: 800; letter-spacing: .01em; margin: 1px 0 10px; font-variant-numeric: tabular-nums; }
.tk-duoi { display: flex; justify-content: space-between; align-items: flex-end; gap: 10px;
  border-top: 1px solid rgba(255,255,255,.14); padding-top: 10px; }
.tk-duoi .vao-nay { font-size: 11.5px; color: rgba(255,255,255,.72); line-height: 1.35; }
.tk-duoi .vao-nay b { display: block; font-size: 15px; color: #8BE0B6; font-variant-numeric: tabular-nums; }
.tk-spark { flex: none; }
.tk-chu { position: absolute; right: 17px; top: 16px; font-size: 10.5px; letter-spacing: .08em; color: rgba(255,255,255,.62); }
.st-key-nut_so_du { height: 0 !important; width: 100% !important; position: relative; z-index: 5; overflow: visible;
  margin-bottom: -12px; }
.st-key-nut_so_du button { position: absolute !important; top: 76px; right: 14px; width: 38px; min-height: 38px !important; height: 38px;
  border-radius: 12px !important; border: 0 !important; background: rgba(255,255,255,.12) !important; color: transparent !important;
  font-size: 0 !important; padding: 0 !important; }
.st-key-nut_so_du button::before { content: ""; width: 38px; height: 38px; display: block; }
.st-key-nut_so_du button:hover { background: rgba(255,255,255,.2) !important; }

/* ---------- lưới chức năng nhanh */
.st-key-nh_luoi { flex-wrap: wrap !important; gap: 6px 4px !important; background: #fff; border-radius: 18px; padding: 12px 6px 8px;
  box-shadow: 0 1px 2px rgba(20,27,45,.05), 0 6px 16px -10px rgba(20,27,45,.18); }
.st-key-nh_luoi > div { flex: 1 1 30% !important; min-width: 30% !important; }
.st-key-nh_luoi .stButton button { width: 100%; height: auto; min-height: 72px; background: transparent; border: 0; padding: 2px;
  display: flex; flex-direction: column; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; color: CHU; line-height: 1.2; }
.st-key-nh_luoi .stButton button::before { content: ""; width: 46px; height: 46px; border-radius: 15px; flex: none; }
.st-key-nh_luoi .stButton button:hover { background: #F5F7FB; }
.st-key-nh_luoi .stButton button p { font-size: 12px; font-weight: 600; }

/* ---------- Trợ lý trên Zalo – điểm nhấn */
.nh-tro-ly { position: relative; background: linear-gradient(120deg, #FFF4DC 0%, #FDE6B5 100%); border-radius: 18px; padding: 14px 15px;
  overflow: hidden; color: #3A2A07; }
.nh-tro-ly b.tieu-de { font-size: 15px; color: #3A2A07; }
.nh-tro-ly .nh-ghi-chu { color: #6A5320; }
.tl-banner { display: flex; gap: 12px; align-items: center; }
.tl-banner .bieu-tuong { width: 48px; height: 48px; flex: none; border-radius: 16px; background: #fff; display: grid; place-items: center;
  color: #8A5A00; box-shadow: 0 4px 10px -4px rgba(138,90,0,.45); }
.tl-banner .noi-dung { flex: 1; font-size: 12.5px; line-height: 1.45; color: #6A5320; }
.tl-banner .noi-dung b.tieu-de { display: block; font-size: 14.5px; margin-bottom: 1px; }
.tl-trang-thai { display: inline-flex; align-items: center; gap: 5px; margin-top: 6px; font-size: 11.5px; font-weight: 600;
  background: rgba(255,255,255,.7); border-radius: 999px; padding: 2px 9px; color: #6A4A00; }
.tl-trang-thai i { width: 7px; height: 7px; border-radius: 50%; background: #9AA3B5; }
.tl-trang-thai.bat i { background: XANH_LA; box-shadow: 0 0 0 3px rgba(18,128,92,.18); }

/* ---------- thu chi */
.tc-thanh { height: 10px; border-radius: 6px; background: #E9EDF4; overflow: hidden; display: flex; margin: 10px 0 4px; }
.tc-thanh .chi { background: #F0A35A; } .tc-thanh .con { background: XANH_LA; }
.tc-chu-giai { display: flex; gap: 14px; font-size: 11.5px; color: CHU_PHU; margin-bottom: 4px; }
.tc-chu-giai i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 5px; vertical-align: 0; }

/* ---------- giao dịch */
.nh-gd { display: flex; align-items: center; gap: 11px; padding: 10px 0; border-bottom: 1px solid #EEF1F6; }
.nh-gd:last-child { border-bottom: 0; }
.gd-icon { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; flex: none; }
.nh-gd-ten { flex: 1; min-width: 0; font-size: 13.2px; font-weight: 500; color: CHU; line-height: 1.35;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.nh-gd-ten small { display: block; color: #8A93A6; font-size: 11.5px; font-weight: 400; }
.nh-gd-tien { font-size: 13.5px; font-weight: 700; white-space: nowrap; font-variant-numeric: tabular-nums; }
.nh-sk { white-space: normal; }
.nh-ngay { font-size: 12px; font-weight: 700; color: CHU_PHU; margin: 10px 4px 4px; text-transform: none; }

/* ---------- mã liên kết */
.ma-khung { display: flex; align-items: center; gap: 14px; }
.ma-khung .ben { flex: 1; min-width: 0; }
.nh-ma { font-size: 32px; font-weight: 800; letter-spacing: .1em; color: NAVY; font-variant-numeric: tabular-nums; line-height: 1.1;
  margin: 2px 0 4px; }
.nh-dem { font-size: 12.5px; color: CHU_PHU; }
.nh-ok { background: #E3F4EC; color: #0F5E44; border-radius: 12px; padding: 10px 12px; font-size: 13px; margin-top: 8px; }
/* dải nhắc mã đang chờ: dính trên cùng khi khách sang màn khác; bấm để quay lại xem mã */
.st-key-nh_than > div:has(.st-key-nh_dai_ma) { position: sticky; top: 0; z-index: 20; }
.st-key-nh_dai_ma { margin: -2px 0 8px; }
.st-key-nh_cuon { height: 0 !important; overflow: hidden; margin: 0 !important; }
.st-key-nh_dai_ma .stButton button { min-height: 38px !important; border-radius: 999px !important; background: #FCEBC8 !important;
  border: 1px solid #F2CF86 !important; color: #6B4500 !important; font-size: 13px !important; font-variant-numeric: tabular-nums;
  box-shadow: 0 6px 14px -10px rgba(107,69,0,.9); }
.st-key-nh_dai_ma .stButton button::before { content: ""; width: 8px; height: 8px; border-radius: 50%; background: #D98A00;
  margin-right: 8px; flex: none; animation: nh-nhap 1.4s ease-in-out infinite; }
@keyframes nh-nhap { 50% { opacity: .25; } }
@media (prefers-reduced-motion: reduce) { .st-key-nh_dai_ma .stButton button::before { animation: none; } }
.nh-dai.xong { background: #E3F4EC; color: #0F5E44; border: 1px solid #9FD5BC; border-radius: 999px; padding: 8px 14px;
  font-size: 13px; font-weight: 600; text-align: center; }
.nh-dai svg { vertical-align: -3px; }
/* liên kết xong */
.nh-xong { text-align: center; padding: 18px 16px !important; }
.nh-xong .vong { width: 56px; height: 56px; border-radius: 50%; background: #E3F4EC; margin: 0 auto 10px;
  display: flex; align-items: center; justify-content: center; }
.nh-xong b { font-size: 16px; color: NAVY; display: block; margin-bottom: 4px; }
.nh-het { background: #FFF7E6; border-radius: 12px; padding: 9px 12px; margin-bottom: 8px; color: #6B4500; }
.nh-co, .nh-khong { font-size: 13px; line-height: 1.65; }
.nh-co span { color: XANH_LA; font-weight: 700; } .nh-khong span { color: DO; font-weight: 700; }

/* ---------- nút */
.st-key-nh_khung .stButton button, .st-key-nh_khung .stDownloadButton button { border-radius: 14px; font-weight: 600; }
.st-key-nh_khung [data-testid="stBaseButton-primary"], .st-key-nh_khung [data-testid="stBaseButton-primaryFormSubmit"] {
  background: NAVY; border-color: NAVY; color: #fff; min-height: 46px; box-shadow: 0 8px 18px -10px rgba(22,33,61,.8); }
.st-key-nh_khung [data-testid="stBaseButton-primary"]:hover, .st-key-nh_khung [data-testid="stBaseButton-primaryFormSubmit"]:hover {
  background: #22325E; border-color: #22325E; }
.st-key-nh_khung [data-testid="stBaseButton-secondary"] { border-color: VIEN; color: CHU; background: #fff; }
.st-key-nh_khung [data-testid="stTextInput"] input, .st-key-nh_khung [data-testid="stNumberInput"] input { font-size: 15px; }
.st-key-nh_khung [data-baseweb="input"], .st-key-nh_khung [data-baseweb="select"] > div { border-radius: 12px !important;
  background: #fff !important; border-color: VIEN !important; }
.st-key-nh_khung [data-baseweb="input"] input { background: #fff !important; }

/* ---------- bộ lọc dạng viên thuốc (radio) */
.st-key-nh_loc [role="radiogroup"], .st-key-nh_ky [role="radiogroup"] { gap: 6px !important; flex-wrap: nowrap; }
.st-key-nh_khung [data-testid="stRadioOption"] { background: #fff; border: 1px solid VIEN; border-radius: 999px;
  padding: 6px 14px !important; margin: 0 !important; cursor: pointer; }
.st-key-nh_khung [data-testid="stRadioOption"] > div > div:first-child { display: none !important; }
.st-key-nh_khung [data-testid="stRadioOption"] p { font-size: 12.5px; font-weight: 600; color: CHU_PHU; }
.st-key-nh_khung [data-testid="stRadioOption"][data-selected="true"] { background: NAVY; border-color: NAVY; }
.st-key-nh_khung [data-testid="stRadioOption"][data-selected="true"] p { color: #fff; }
.st-key-nh_khung [data-testid="stRadioOption"]:has(input:focus-visible) { outline: 2px solid HO_PHACH; outline-offset: 2px; }

/* ---------- thanh điều hướng dưới */
.st-key-nh_nav { background: rgba(255,255,255,.96); border-top: 1px solid VIEN; padding: 6px 6px 12px; gap: 2px !important;
  flex-wrap: nowrap !important; backdrop-filter: blur(8px); }
.st-key-nh_nav > div { flex: 1 1 0 !important; min-width: 0 !important; }
.st-key-nh_nav .stButton button { position: relative; width: 100%; border: 0; background: transparent; font-size: 11px; color: CHU_PHU;
  padding: 3px 0 0; min-height: 50px; line-height: 1.15; display: flex; flex-direction: column; align-items: center; gap: 3px; }
.st-key-nh_nav .stButton button::before { content: ""; width: 24px; height: 24px; flex: none; }
.st-key-nh_nav .stButton button p { white-space: nowrap; font-size: 11px; margin: 0; }
.st-key-nh_nav .stButton button:hover { background: transparent; color: NAVY; }

.st-key-nut_sao_ke button { display: flex; gap: 8px; }
.st-key-nut_sao_ke button::before { content: ""; width: 18px; height: 18px; flex: none; }
.nh-ok svg { vertical-align: -3px; }
.st-key-nut_dang_xuat button { color: DO !important; border-color: #F2D3CD !important; display: flex; gap: 8px; }
.st-key-nut_dang_xuat button::before { content: ""; width: 18px; height: 18px; flex: none; }

/* ---------- đăng nhập */
.dn-hero { text-align: center; padding: 18px 8px 6px; }
.dn-hero .logo { width: 64px; height: 64px; margin: 0 auto 12px; border-radius: 20px; background: linear-gradient(145deg, #F2B95A, HO_PHACH);
  color: NAVY_DAM; display: grid; place-items: center; font-weight: 800; font-size: 24px; letter-spacing: -.04em;
  box-shadow: 0 12px 24px -10px rgba(229,162,58,.7); }
.dn-hero h3 { margin: 0; font-size: 21px; font-weight: 800; color: CHU; }
.dn-hero p { margin: 4px 0 0; font-size: 13px; color: CHU_PHU; }
.dn-canh-bao { display: flex; gap: 8px; align-items: flex-start; background: #FFF6E6; border-radius: 12px; padding: 9px 11px;
  font-size: 12px; color: #6A5320; line-height: 1.45; }
.dn-canh-bao svg { flex: none; margin-top: 1px; }
.st-key-dn_nhanh { gap: 6px !important; flex-wrap: wrap !important; }
.st-key-dn_nhanh .stButton button { border-radius: 999px !important; min-height: 34px !important; padding: 4px 12px !important;
  font-size: 12.5px !important; background: #fff !important; border: 1px solid VIEN !important; }
.st-key-dn_nhanh .stButton button p { font-size: 12.5px; }
.nh-chu-thich { max-width: 400px; margin: 12px auto 0; text-align: center; color: #6b7487; font-size: 12px; line-height: 1.45; }

/* ---------- điện thoại thật: bỏ viền máy, tràn màn hình */
@media (max-width: 640px) {
  [data-testid="stMainBlockContainer"], .block-container { padding: 0 !important; }
  .st-key-nh_khung { max-width: none; border: 0; border-radius: 0; box-shadow: none; }
  .nh-trang-thai { display: none; }
  .nh-dau { padding-top: 12px; }
  .st-key-nh_than { height: calc(100dvh - 140px) !important; }
  .st-key-nh_khung [data-testid="stTextInput"] input { font-size: 16px; }
  .nh-chu-thich { display: none; }
}
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
"""
# Nút chọn giao diện (ngoài khung app)
CSS_CHON = """
<style>
.st-key-nh_chon_gd { max-width: 1180px; margin: 0 auto 10px; align-items: center; }
.st-key-nh_chon_gd [data-testid="stRadio"] > div { justify-content: center; }
.st-key-nh_chon_gd [role="radiogroup"] { gap: 4px !important; background: #fff; border: 1px solid VIEN; border-radius: 999px; padding: 3px;
  box-shadow: 0 1px 2px rgba(20,27,45,.06); }
.st-key-nh_chon_gd [data-testid="stRadioOption"] { margin: 0 !important; padding: 5px 14px; border-radius: 999px; }
.st-key-nh_chon_gd [data-testid="stRadioOption"] > div > div:first-child { display: none !important; }
.st-key-nh_chon_gd [data-testid="stRadioOption"] p { font-size: 13px; font-weight: 600; color: CHU_PHU;
  font-family: "Be Vietnam Pro", system-ui, sans-serif; }
.st-key-nh_chon_gd [data-testid="stRadioOption"][data-selected="true"] { background: NAVY; }
.st-key-nh_chon_gd [data-testid="stRadioOption"][data-selected="true"] p { color: #fff; }
@media (max-width: 640px) { .st-key-nh_chon_gd { margin: 6px auto 4px; } }
</style>
"""

# Giao diện MÁY TÍNH (kiểu ngân hàng điện tử trên web): bỏ khung điện thoại, app rộng, thanh chức năng nằm ngang ngay dưới
# đầu trang, trang chủ chia hai cột. Chỉ đổi phần hiển thị; dữ liệu, màn hình, nút bấm dùng chung với giao diện điện thoại.
CSS_MAY_TINH = """
<style>
[data-testid="stMainBlockContainer"], .block-container { max-width: 1240px !important; padding: 1.1rem 2rem 1.6rem !important; }
.st-key-nh_khung { max-width: 1180px; border: 1px solid VIEN; border-radius: 18px;
  box-shadow: 0 24px 48px -24px rgba(15, 24, 48, .28); }
.nh-trang-thai { display: none; }
.nh-dau { padding: 14px 28px; }
.nh-logo { width: 36px; height: 36px; border-radius: 10px; font-size: 14px; }
.nh-ten-nh { font-size: 17px; flex: none; }
.nh-ib { flex: 1; font-size: 13px; color: rgba(255,255,255,.7); padding-left: 12px; margin-left: 4px;
  border-left: 1px solid rgba(255,255,255,.25); }
.st-key-nh_than { height: auto !important; overflow: visible !important; padding: 24px 32px 32px !important; gap: 16px !important; }
/* thanh chức năng nằm ngang dưới đầu trang */
.st-key-nh_nav { background: #fff; border-top: 0; border-bottom: 1px solid VIEN; padding: 0 20px; gap: 4px !important;
  justify-content: flex-start; backdrop-filter: none; }
.st-key-nh_nav > div { flex: 0 0 auto !important; }
.st-key-nh_nav .stButton button { flex-direction: row; min-height: 52px; padding: 0 16px; gap: 8px; font-size: 14px; }
.st-key-nh_nav .stButton button p { font-size: 14px; }
.st-key-nh_nav .stButton button::before { width: 20px; height: 20px; }
.st-key-nh_nav .stButton button::after { top: auto !important; bottom: 0 !important; left: 12px !important; right: 12px !important;
  border-radius: 3px 3px 0 0 !important; }
/* nút ẩn/hiện số dư bám đúng thẻ tài khoản trong cột trái */
.st-key-nut_so_du button { right: 18px; }
/* đăng nhập: khối giới thiệu bên trái */
.dn-web { background: linear-gradient(150deg, NAVY 0%, #2B3B66 100%); color: #fff; border-radius: 20px; padding: 36px 34px;
  min-height: 460px; display: flex; flex-direction: column; justify-content: center; gap: 14px; }
.dn-web .nhan { font-size: 12px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: HO_PHACH; }
.dn-web h2 { margin: 0; font-size: 30px; line-height: 1.2; font-weight: 800; color: #fff; }
.dn-web p { margin: 0; font-size: 14.5px; line-height: 1.55; color: rgba(255,255,255,.82); }
.dn-web ul { margin: 4px 0 0; padding: 0; list-style: none; display: grid; gap: 10px; }
.dn-web li { font-size: 14px; color: rgba(255,255,255,.9); display: flex; gap: 10px; align-items: flex-start; }
.dn-web li::before { content: ""; flex: none; width: 8px; height: 8px; border-radius: 50%; background: HO_PHACH; margin-top: 6px; }
.dn-web .chu-nho { font-size: 12px; color: rgba(255,255,255,.6); }
.nh-chu-thich { max-width: 1180px; }
@media (max-width: 900px) {
  [data-testid="stMainBlockContainer"], .block-container { padding: .6rem .8rem 1rem !important; }
  .st-key-nh_than { padding: 18px 16px 24px !important; }
  .dn-web { min-height: 0; padding: 24px; }
}
@media (max-width: 640px) {
  .st-key-nh_khung { border: 0; border-radius: 0; }
  .nh-dau { padding: 12px 16px; }
  .nh-ib { display: none; }
  .st-key-nh_nav { padding: 0 6px; overflow-x: auto; flex-wrap: nowrap !important; }
  .st-key-nh_nav .stButton button { padding: 0 10px; }
  .dn-web h2 { font-size: 22px; }
}
</style>
"""

for _k, _v in (("NAVY_DAM", NAVY_DAM), ("NAVY", NAVY), ("HO_PHACH", HO_PHACH), ("NEN", NEN), ("CHU_PHU", CHU_PHU), ("CHU", CHU),
               ("VIEN", VIEN), ("XANH_LA", XANH_LA), ("DO", DO)):
    CSS = re.sub(r"\b" + _k + r"\b", _v, CSS)  # chỉ thay đúng tên màu đứng riêng
    CSS_MAY_TINH = re.sub(r"\b" + _k + r"\b", _v, CSS_MAY_TINH)
    CSS_CHON = re.sub(r"\b" + _k + r"\b", _v, CSS_CHON)
CSS = CSS.replace("</style>", _css_icon_nut() + "\n</style>")

THANH_TRANG_THAI = (  # sóng, wifi, pin – vẽ tay
    '<span class="phai"><svg width="17" height="11" viewBox="0 0 17 11" fill="#fff"><rect x="0" y="7" width="3" height="4" rx="1"/>'
    '<rect x="4.5" y="5" width="3" height="6" rx="1"/><rect x="9" y="2.5" width="3" height="8.5" rx="1"/>'
    '<rect x="13.5" y="0" width="3" height="11" rx="1"/></svg>'
    '<svg width="15" height="11" viewBox="0 0 15 11" fill="none" stroke="#fff" stroke-width="1.6" stroke-linecap="round">'
    '<path d="M1 3.8a9.5 9.5 0 0 1 13 0M3.4 6.3a6 6 0 0 1 8.2 0M5.8 8.7a2.6 2.6 0 0 1 3.4 0"/></svg>'
    '<svg width="25" height="12" viewBox="0 0 25 12"><rect x=".7" y=".7" width="20.6" height="10.6" rx="3" fill="none" stroke="#fff" '
    'stroke-opacity=".5" stroke-width="1.2"/><rect x="2.3" y="2.3" width="14.5" height="7.4" rx="1.6" fill="#fff"/>'
    '<rect x="22.3" y="3.8" width="1.8" height="4.4" rx=".9" fill="#fff" fill-opacity=".5"/></svg></span>')
