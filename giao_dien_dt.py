"""ĐIỆN THOẠI GIẢ LẬP trong App Ngân hàng (giao diện điện thoại, chế độ bên thứ ba): màn hình chính có các app, thông báo trượt từ
trên xuống kèm tiếng "ting", app Tin nhắn (SMS mã xác nhận của ngân hàng), thanh về màn hình chính. File này chỉ có CSS và các
mẩu HTML; phần chạy (Streamlit) nằm trong app_ngan_hang.py.

Vì sao có: bản demo chạy trên MỘT laptop. Ngoài đời, ngân hàng nhắn SMS tới điện thoại khách, đẩy thông báo tới app ngân hàng,
và bấm đường dẫn của ngân hàng thì app ngân hàng tự mở. Điện thoại giả lập diễn lại đúng các việc đó để giám khảo thấy cả 3 kiểu
đồng ý (A mở app bằng đường dẫn, B duyệt trên app, C mã qua tin nhắn) như ngoài đời.
"""
import html
import re
from datetime import datetime

import giao_dien_nh as gd

# App trên màn hình chính: mã → (tên, chữ / biểu tượng, nền). Ngân hàng A/B/C dùng chữ viết tắt như logo trong app.
APP_NGAN_HANG = {"a": ("Ngân hàng A", "NA", "linear-gradient(145deg, #F2B95A, #D98E04)"),
                 "b": ("Ngân hàng B", "NB", "linear-gradient(145deg, #F28DB2, #B0306A)"),
                 "c": ("Ngân hàng C", "NC", "linear-gradient(145deg, #8BCB6A, #2F7D32)")}
APP_TIN_NHAN = ("Tin nhắn", "💬", "linear-gradient(180deg, #65F07D, #1FBF45)")
# App trang trí (bấm vào chỉ báo đây là bản mô phỏng): giống màn hình chính của một điện thoại thật
APP_TRANG_TRI = {"lich": ("Lịch", "📅", "linear-gradient(180deg, #FFFFFF, #F1F1F4)"),
                 "anh": ("Ảnh", "🌼", "linear-gradient(180deg, #FFFFFF, #F1F1F4)"),
                 "may_anh": ("Máy ảnh", "📷", "linear-gradient(180deg, #D7D9DE, #A9ADB6)"),
                 "dong_ho": ("Đồng hồ", "⏰", "linear-gradient(180deg, #2B2B2E, #0B0B0C)"),
                 "thoi_tiet": ("Thời tiết", "⛅", "linear-gradient(180deg, #4FA6F7, #1E6FD9)"),
                 "ghi_chu": ("Ghi chú", "📝", "linear-gradient(180deg, #FFE27A, #F7C948)"),
                 "cai_dat": ("Cài đặt", "⚙️", "linear-gradient(180deg, #A7ADB8, #7B818D)"),
                 "dien_thoai": ("Điện thoại", "📞", "linear-gradient(180deg, #65F07D, #1FBF45)"),
                 "trinh_duyet": ("Trình duyệt", "🧭", "linear-gradient(180deg, #FFFFFF, #E9EEF7)")}
LUOI = ["a", "b", "c", "lich", "anh", "may_anh", "dong_ho", "thoi_tiet", "ghi_chu", "cai_dat"]
DOCK = ["dien_thoai", "tin_nhan", "trinh_duyet", "may_anh_dock"]
THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
NEN_MAN_HINH = ("radial-gradient(420px 320px at 15% 10%, rgba(255,186,120,.85), transparent 60%),"
                "radial-gradient(380px 360px at 95% 30%, rgba(120,140,255,.85), transparent 62%),"
                "radial-gradient(420px 420px at 40% 105%, rgba(70,200,190,.9), transparent 60%),"
                "linear-gradient(160deg, #2A2F6B 0%, #3B2D6E 45%, #13405A 100%)")
CHIEU_CAO_THAN = "clamp(380px, calc(100vh - 300px), 596px)"  # = vùng nội dung của app ngân hàng (giao_dien_nh.CSS)


def thong_tin_app(ma):
    if ma in APP_NGAN_HANG:
        return APP_NGAN_HANG[ma]
    if ma == "tin_nhan":
        return APP_TIN_NHAN
    return APP_TRANG_TRI.get(ma.replace("_dock", ""), ("", "", "#999"))


def css_lich(bay_gio: datetime):
    """Biểu tượng Lịch hiện đúng thứ, ngày hôm nay (như điện thoại thật)."""
    return (f".st-key-dt_app_lich button::before {{ content: '{bay_gio.day}' !important; font-size: 30px !important; "
            "font-weight: 300 !important; color: #111 !important; padding-top: 13px; box-sizing: border-box; }"
            f" .st-key-dt_app_lich button::after {{ content: '{THU[bay_gio.weekday()].upper()}'; position: absolute; top: 8px; "
            "left: 0; right: 0; text-align: center; font: 700 8.5px/1 system-ui, sans-serif; color: #FF3B30; letter-spacing: .02em; }")


def css_bieu_tuong(ma_app, dem=0):
    """CSS cho nút biểu tượng app (Streamlit không cho HTML trong nút → vẽ biểu tượng bằng ::before, số thông báo bằng ::after)."""
    ten, chu, nen = thong_tin_app(ma_app)
    la_chu = ma_app in APP_NGAN_HANG
    s = (f".st-key-dt_app_{ma_app} button::before {{ content: '{chu}'; background: {nen}; "
         + ("font-size: 17px; font-weight: 800; letter-spacing: -.03em; color: #fff; text-shadow: 0 1px 1px rgba(0,0,0,.15);"
            if la_chu else "font-size: 30px;") + " }")
    if dem:
        s += (f" .st-key-dt_app_{ma_app} button::after {{ content: '{min(dem, 99)}'; position: absolute; top: -6px; "
              "left: calc(50% + 18px); min-width: 21px; height: 21px; border-radius: 11px; background: #FF3B30; color: #fff; "
              "font: 700 12.5px/21px system-ui, sans-serif; text-align: center; padding: 0 6px; box-sizing: border-box; "
              "box-shadow: 0 0 0 1.5px rgba(255,255,255,.0); }")
    return s


def dong_ho(bay_gio: datetime):
    return (f"<div class='dt-gio'><span>{THU[bay_gio.weekday()]}, {bay_gio.day} tháng {bay_gio.month}</span>"
            f"<b>{bay_gio:%H:%M}</b></div>")


def _luc_ngan(epoch, bay_gio):
    giay = bay_gio - epoch
    if giay < 60:
        return "bây giờ"
    if giay < 3600:
        return f"{int(giay // 60)} phút trước"
    t = datetime.fromtimestamp(epoch)
    return f"{t:%H:%M}"


def to_otp(noi_dung, ma_otp):
    """Tô đậm mã trong tin nhắn (điện thoại thật gạch chân mã để bấm sao chép)."""
    s = html.escape(noi_dung)
    return s.replace(ma_otp, f"<mark>{ma_otp}</mark>", 1) if ma_otp else s


def the_thong_bao(tb, bay_gio_epoch):
    """Thông báo trượt xuống (giống thông báo của iPhone/Android): biểu tượng app, tên app, lúc, tiêu đề, nội dung 2 dòng."""
    ten, chu, nen = thong_tin_app(tb["app"])
    la_chu = tb["app"] in APP_NGAN_HANG
    noi = to_otp(tb["noi_dung"], tb.get("ma_otp"))
    return (f"<div class='dt-tb'><div class='ic' style='background:{nen};{'' if la_chu else 'font-size:21px;'}'>{chu}</div>"
            f"<div class='ben'><div class='dau'><span>{html.escape(ten.upper())}</span><span>{_luc_ngan(tb['luc'], bay_gio_epoch)}"
            f"</span></div><b>{html.escape(tb['tieu_de'])}</b><p>{noi}</p></div></div>")


def dong_cuoc_tro_chuyen(tu, tin_cuoi, chua_doc, bay_gio_epoch):
    noi = html.escape(re.sub(r"\s+", " ", tin_cuoi["noi_dung"]))
    return (f"<div class='dt-luong'><div class='dt-dai-dien'>{html.escape(tu[:1].upper())}</div><div class='ben'>"
            f"<div class='dau'><b>{html.escape(tu)}</b><span>{_luc_ngan(tin_cuoi['luc'], bay_gio_epoch)} ›</span></div>"
            f"<p>{noi}</p></div>{'<i class=chua-doc></i>' if chua_doc else ''}</div>")


def bong_tin(t):
    luc = datetime.fromtimestamp(t["luc"])
    return (f"<div class='dt-luc'>Tin nhắn văn bản · {luc:%H:%M}</div><div class='dt-bong'>{to_otp(t['noi_dung'], t.get('ma_otp'))}"
            "</div>")


def tieng_ting():
    """Tiếng thông báo (2 nốt) phát bằng WebAudio ở trang chính – khung iframe cùng nguồn nên gọi được cửa sổ cha, nơi đã có thao
    tác của người dùng (trình duyệt cho phép phát tiếng). Kèm rung nhẹ khung điện thoại."""
    return ("<script>try{const W=parent;const C=W.AudioContext||W.webkitAudioContext;const c=new C();const t=c.currentTime;"
            "[[1318.5,0],[1760,0.12]].forEach(([f,d])=>{const o=c.createOscillator(),g=c.createGain();o.type='sine';"
            "o.frequency.value=f;g.gain.setValueAtTime(0.0001,t+d);g.gain.exponentialRampToValueAtTime(0.22,t+d+0.02);"
            "g.gain.exponentialRampToValueAtTime(0.0001,t+d+0.32);o.connect(g);g.connect(c.destination);o.start(t+d);"
            "o.stop(t+d+0.35);});setTimeout(()=>c.close(),900);}catch(e){}"
            "try{const k=parent.document.querySelector('.st-key-nh_khung');if(k){k.classList.remove('dt-rung');void k.offsetWidth;"
            "k.classList.add('dt-rung');}}catch(e){}</script>")


CSS_DT = """
<style>
/* ===== điện thoại giả lập: khung chung ===== */
.st-key-nh_khung { position: relative; }
.st-key-nh_khung.dt-rung { animation: dt-rung .42s ease-in-out 1; }
@keyframes dt-rung { 20% { transform: translateX(-2px) rotate(-.4deg); } 40% { transform: translateX(2px) rotate(.4deg); }
  60% { transform: translateX(-1.5px); } 80% { transform: translateX(1.5px); } }
.st-key-dt_nen { height: calc(CAO + 120px) !important; padding: 6px 16px 12px !important; gap: 14px !important; overflow: hidden;
  flex: 0 0 auto !important; }
.dt-gio { text-align: center; color: #fff; margin: 8px 0 4px; text-shadow: 0 1px 8px rgba(0,0,0,.18); }
.dt-gio span { display: block; font-size: 14.5px; font-weight: 600; opacity: .92; }
.dt-gio b { display: block; font-size: 66px; font-weight: 300; letter-spacing: -.02em; line-height: 1.02; }
.st-key-dt_luoi, .st-key-dt_dock { display: grid !important; grid-template-columns: repeat(4, 1fr); gap: 14px 4px !important; }
.st-key-dt_luoi [data-testid="stElementContainer"], .st-key-dt_dock [data-testid="stElementContainer"] { width: 100% !important; }
.st-key-dt_nen > div:has(.st-key-dt_dock) { margin-top: auto; }
.st-key-dt_dock { background: rgba(255,255,255,.24); -webkit-backdrop-filter: blur(18px); backdrop-filter: blur(18px);
  border-radius: 30px; padding: 11px 8px !important; }
.st-key-dt_luoi .stButton button, .st-key-dt_dock .stButton button { position: relative; width: 100%; min-height: 0 !important;
  padding: 0 !important; background: transparent !important; border: 0 !important; box-shadow: none !important; display: flex;
  flex-direction: column; align-items: center; gap: 5px; color: #fff !important; }
.st-key-dt_luoi .stButton button::before, .st-key-dt_dock .stButton button::before { width: 58px; height: 58px; border-radius: 15px;
  display: grid; place-items: center; line-height: 1; flex: none; box-shadow: 0 6px 14px -8px rgba(0,0,0,.55); }
.st-key-dt_luoi .stButton button:active::before, .st-key-dt_dock .stButton button:active::before { filter: brightness(.82); }
.st-key-dt_luoi .stButton button p { font-size: 11.5px !important; font-weight: 500 !important; color: #fff !important;
  text-shadow: 0 1px 3px rgba(0,0,0,.4); white-space: nowrap; }
.st-key-dt_dock .stButton button p { display: none; }
.st-key-dt_luoi .stButton button:focus-visible::before, .st-key-dt_dock .stButton button:focus-visible::before {
  outline: 2px solid #fff; outline-offset: 2px; }
.st-key-dt_luoi [data-testid="stTooltipHoverTarget"], .st-key-dt_dock [data-testid="stTooltipHoverTarget"] { width: 100%; }

/* thanh về màn hình chính (home indicator) */
.st-key-dt_ve { display: flex; justify-content: center; align-items: center; padding: 7px 0 8px !important; flex: 0 0 auto !important; }
.st-key-dt_ve [data-testid="stElementContainer"] { width: auto !important; }
.st-key-dt_ve .stButton button { width: 134px !important; min-height: 5px !important; height: 5px !important; padding: 0 !important;
  border-radius: 3px !important; border: 0 !important; background: #141B2D !important; color: transparent !important;
  font-size: 0 !important; box-shadow: none !important; }
.st-key-dt_ve .stButton button p { display: none; }
.st-key-dt_ve .stButton button:hover { background: #3B4560 !important; }

/* vùng bấm phủ lên một khối HTML (thông báo, dòng tin nhắn): nút trong suốt nằm trên cùng */
[class*="st-key-dt_cham_"] { position: relative; gap: 0 !important; }
[class*="st-key-dt_cham_"] [data-testid="stElementContainer"]:has(.stButton) { position: absolute !important; inset: 0; z-index: 4;
  margin: 0 !important; width: 100% !important; }
[class*="st-key-dt_cham_"] .stButton, [class*="st-key-dt_cham_"] .stButton button { width: 100% !important; height: 100% !important;
  min-height: 0 !important; opacity: 0 !important; cursor: pointer; }

/* ===== thông báo trượt xuống ===== */
.st-key-dt_cham_bao { position: absolute !important; top: 36px; left: 9px; right: 9px; width: auto !important; z-index: 80; }
.st-key-dt_cham_bao.dt-chay { animation: dt-truot var(--dt-tg, 7s) cubic-bezier(.2,.85,.25,1) both; animation-delay: var(--dt-tre, 0s); }
@keyframes dt-truot { 0% { transform: translateY(-150%); opacity: .4; } 7% { transform: translateY(0); opacity: 1; }
  86% { transform: translateY(0); opacity: 1; } 100% { transform: translateY(-150%); opacity: 0; visibility: hidden; } }
.dt-tb { display: flex; gap: 10px; align-items: flex-start; background: rgba(248,248,251,.985); -webkit-backdrop-filter: blur(22px);
  backdrop-filter: blur(22px); border-radius: 22px; padding: 11px 13px 12px; box-shadow: 0 16px 34px -10px rgba(0,0,0,.45);
  color: #111827; }
.dt-tb .ic { width: 38px; height: 38px; border-radius: 10px; flex: none; display: grid; place-items: center; color: #fff;
  font-weight: 800; font-size: 13px; letter-spacing: -.03em; }
.dt-tb .ben { flex: 1; min-width: 0; }
.dt-tb .dau { display: flex; justify-content: space-between; font-size: 11.5px; color: #6B7280; letter-spacing: .02em; }
.dt-tb b { display: block; font-size: 13.8px; color: #111827; margin-top: 1px; }
.dt-tb p { margin: 1px 0 0 !important; font-size: 13px; line-height: 1.38; color: #1F2937; display: -webkit-box; -webkit-line-clamp: 3;
  -webkit-box-orient: vertical; overflow: hidden; }
.dt-tb mark, .dt-bong mark { background: transparent; color: #0B57D0; font-weight: 700; text-decoration: underline;
  text-underline-offset: 2px; }
.st-key-dt_ting { height: 0 !important; overflow: hidden; margin: 0 !important; }

/* ===== app Tin nhắn ===== */
.dt-tn-dau { background: #F6F6F8; padding: 4px 16px 10px; border-bottom: 1px solid #E3E5EA; }
.dt-tn-dau h4 { margin: 0; font-size: 28px; font-weight: 800; color: #111; letter-spacing: -.01em; }
.dt-tn-dau .sua { font-size: 15px; color: #0A7AFF; }
.dt-tn-dau.mo { display: flex; flex-direction: column; align-items: center; gap: 3px; padding-top: 2px; }
.dt-tn-dau.mo .dt-dai-dien { width: 46px; height: 46px; font-size: 19px; }
.dt-tn-dau.mo b { font-size: 12.5px; font-weight: 600; color: #111; }
.st-key-dt_tn_luong { height: calc(CAO - 44px) !important; overflow-y: auto !important; background: #fff; padding: 4px 14px 14px !important;
  gap: 0 !important; flex: 0 0 auto !important; scrollbar-width: none; }
.st-key-dt_tn_luong::-webkit-scrollbar { display: none; }
.st-key-dt_tn_than { height: calc(CAO + 26px) !important; overflow-y: auto !important; background: #fff; padding: 6px 14px 16px !important;
  gap: 0 !important; flex: 0 0 auto !important; scrollbar-width: none; }
.st-key-dt_tn_than::-webkit-scrollbar { display: none; }
.dt-luong { display: flex; gap: 11px; align-items: center; padding: 11px 4px 11px 0; border-bottom: 1px solid #EEF0F4; position: relative; }
.dt-dai-dien { width: 44px; height: 44px; border-radius: 50%; flex: none; display: grid; place-items: center; color: #fff;
  font-weight: 700; font-size: 17px; background: linear-gradient(180deg, #A3A9B6, #7D8494); }
.dt-luong .ben { flex: 1; min-width: 0; }
.dt-luong .dau { display: flex; justify-content: space-between; gap: 8px; }
.dt-luong .dau b { font-size: 15px; color: #111; }
.dt-luong .dau span { font-size: 13px; color: #8A8F99; white-space: nowrap; }
.dt-luong p { margin: 1px 0 0 !important; font-size: 13.5px; color: #6B7280; line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 2;
  -webkit-box-orient: vertical; overflow: hidden; }
.dt-luong i.chua-doc { position: absolute; left: -11px; top: 50%; width: 9px; height: 9px; margin-top: -5px; border-radius: 50%;
  background: #0A7AFF; }
.dt-luc { text-align: center; font-size: 11.5px; color: #8A8F99; margin: 12px 0 5px; }
.dt-bong { max-width: 84%; background: #E9E9EB; color: #111; border-radius: 19px 19px 19px 6px; padding: 9px 13px; font-size: 14.2px;
  line-height: 1.45; word-wrap: break-word; }
.dt-o-nhap { display: flex; align-items: center; gap: 8px; padding: 8px 12px 4px; background: #fff; border-top: 1px solid #EEF0F4; }
.dt-o-nhap span { flex: 1; border: 1px solid #D9DCE3; border-radius: 18px; padding: 7px 13px; font-size: 13.5px; color: #A0A5AF; }
.dt-o-nhap i { width: 30px; height: 30px; border-radius: 50%; background: #E5E7EB; flex: none; }
.dt-chu-thich-otp { font-size: 11.5px; color: #8A8F99; margin: 6px 2px 0; }
.st-key-dt_tn_lai { background: #F6F6F8; padding: 2px 8px 0 !important; }
.st-key-dt_tn_lai .stButton button { min-height: 34px !important; border: 0 !important; background: transparent !important;
  color: #0A7AFF !important; padding: 0 4px !important; font-weight: 500 !important; justify-content: flex-start; }

/* ===== đăng nhập app ngân hàng trên điện thoại ===== */
.dt-dn { text-align: center; margin: 14px 0 6px; }
.dt-dn .logo { width: 64px; height: 64px; border-radius: 18px; margin: 0 auto 10px; display: grid; place-items: center; color: #fff;
  font-weight: 800; font-size: 22px; letter-spacing: -.03em; box-shadow: 0 10px 22px -12px rgba(0,0,0,.55); }
.dt-dn .chao { font-size: 13px; color: #69728A; }
.dt-dn b { display: block; font-size: 18px; color: #141B2D; margin-top: 2px; }
.dt-dn small { display: block; font-size: 12.5px; color: #69728A; margin-top: 2px; }
.dt-ly-do { background: #FFF6E6; border-radius: 12px; padding: 9px 11px; font-size: 12.5px; color: #6A5320; line-height: 1.45; }
.st-key-dt_van_tay { display: flex; justify-content: center; align-items: center; }
.st-key-dt_van_tay [data-testid="stElementContainer"], .st-key-dt_van_tay .stButton { width: auto !important; display: flex;
  justify-content: center; }
.st-key-dt_van_tay .stButton button { width: 74px !important; height: 74px; min-height: 74px !important; border-radius: 50% !important;
  background: #fff !important; border: 1.5px solid #E4E8F0 !important; color: transparent !important; font-size: 0 !important;
  box-shadow: 0 8px 18px -12px rgba(22,33,61,.55); }
.st-key-dt_van_tay .stButton button p { display: none; }
.st-key-dt_van_tay .stButton button::before { content: ""; display: block; flex: none; width: 38px; height: 38px; margin: auto;
  background-repeat: no-repeat; background-position: center; background-size: 38px 38px; background-image: VAN_TAY_URI; }
.st-key-dt_uq_tu_choi button, .st-key-dt_yc_tu_choi button, .st-key-dt_yc_de_sau button, .st-key-dt_uq_ve button {
  min-height: 46px !important; }
.dt-goi-y-vt { text-align: center; font-size: 12.5px; color: #69728A; margin-top: -4px; }
.st-key-dt_dn_khac .stButton button { border: 0 !important; background: transparent !important; color: #16213D !important;
  min-height: 32px !important; font-size: 13px !important; text-decoration: underline; }

/* ===== duyệt yêu cầu trên app (Ngân hàng B) ===== */
.dt-yc-dau { text-align: center; margin: 4px 0 2px; }
.dt-yc-dau .khien { width: 54px; height: 54px; border-radius: 50%; margin: 0 auto 8px; display: grid; place-items: center;
  background: #E7EBF4; }
.dt-yc-dau b { display: block; font-size: 17px; color: #141B2D; }
.dt-yc-dau span { font-size: 12.5px; color: #69728A; }
.dt-dem { display: inline-block; background: #FFF1E6; color: #9A4A0B; border-radius: 999px; padding: 2px 10px; font-size: 12px;
  font-weight: 600; font-variant-numeric: tabular-nums; }
.dt-hoi-so { text-align: center; font-size: 13.5px; font-weight: 700; color: #141B2D; margin: 2px 0 -2px; }
.dt-hoi-so small { display: block; font-weight: 400; color: #69728A; font-size: 12px; }
.st-key-dt_so_khop { display: flex !important; flex-direction: row !important; justify-content: center; gap: 16px !important; }
.st-key-dt_so_khop [data-testid="stElementContainer"] { width: auto !important; }
.st-key-dt_so_khop .stButton button { width: 74px !important; height: 74px; min-height: 74px !important; border-radius: 50% !important;
  font-size: 0 !important; background: #fff !important; border: 2px solid #DDE2EC !important; color: #141B2D !important; }
.st-key-dt_so_khop .stButton button p { font-size: 27px !important; font-weight: 800 !important; font-variant-numeric: tabular-nums; }
.dt-pin { display: flex; justify-content: center; gap: 14px; margin: 4px 0 2px; }
.dt-pin i { width: 13px; height: 13px; border-radius: 50%; border: 1.6px solid #16213D; }
.dt-pin i.co { background: #16213D; }
.st-key-dt_phim { display: grid !important; grid-template-columns: repeat(3, 1fr); gap: 10px 18px !important; padding: 0 22px !important; }
.st-key-dt_phim [data-testid="stElementContainer"] { width: 100% !important; }
.st-key-dt_phim .stButton button { width: 100% !important; height: 54px; min-height: 54px !important; border-radius: 27px !important;
  background: #E9ECF3 !important; border: 0 !important; color: #141B2D !important; box-shadow: none !important; }
.st-key-dt_phim .stButton button p { font-size: 23px !important; font-weight: 500 !important; }
.st-key-dt_phim .stButton button:active { background: #CDD3E0 !important; }
.st-key-dt_phim_0 { grid-column: 2; }
.st-key-dt_phim_xoa .stButton button { background: transparent !important; }
.st-key-dt_phim_xoa .stButton button p { font-size: 15px !important; }
.dt-xong { text-align: center; padding: 22px 8px 6px; }
.dt-xong .vong { width: 72px; height: 72px; border-radius: 50%; margin: 0 auto 12px; display: grid; place-items: center;
  background: #E3F4EC; animation: dt-no .5s cubic-bezier(.2,1.4,.4,1) both; }
@keyframes dt-no { 0% { transform: scale(.3); opacity: 0; } 100% { transform: scale(1); opacity: 1; } }
.dt-xong > b { display: block; font-size: 18px; color: #141B2D; margin-bottom: 4px; }
.dt-xong p b { color: #141B2D; }
.dt-xong p { font-size: 13px; color: #69728A; line-height: 1.5; margin: 0 !important; }
.dt-dang-ve { display: flex; align-items: center; justify-content: center; gap: 8px; font-size: 12.5px; color: #12805C; margin-top: 8px; }
.dt-dang-ve i { width: 14px; height: 14px; border-radius: 50%; border: 2px solid #9FD5BC; border-top-color: #12805C;
  animation: dt-xoay .8s linear infinite; }
.dt-dang-ve.xong i { animation: none; border: 0; width: auto; height: auto; font-style: normal; }
.dt-dang-ve.xong i::before { content: "✓"; font-weight: 800; }
.dt-dem-cho { height: 70px; flex: 0 0 auto; }
@keyframes dt-xoay { to { transform: rotate(360deg); } }

/* ===== tab trình duyệt khi đường dẫn mở app trên điện thoại giả lập ===== */
.dt-ban-giao { max-width: 460px; margin: 9vh auto 14px; background: #fff; border-radius: 20px; padding: 26px 24px;
  box-shadow: 0 20px 40px -18px rgba(15,24,48,.35); text-align: center; font-family: "Be Vietnam Pro", system-ui, sans-serif; }
.dt-ban-giao .logo { width: 60px; height: 60px; border-radius: 17px; margin: 0 auto 12px; display: grid; place-items: center;
  color: #fff; font-weight: 800; font-size: 20px; }
.dt-ban-giao h3 { margin: 0 0 6px; padding: 0; font: 700 20px/1.3 "Be Vietnam Pro", system-ui, sans-serif; color: #141B2D; }
.dt-ban-giao p { margin: 0 0 10px; font-size: 13.5px; color: #4B556B; line-height: 1.55; }
.dt-ban-giao .dt-dang-ve { color: #16213D; }
.dt-ban-giao .dt-dang-ve i { border-color: #C9D1E3; border-top-color: #16213D; }
.st-key-dt_ban_giao_nut { max-width: 460px; margin: 0 auto; }

/* chọn chủ điện thoại (ngoài khung) */
.st-key-dt_chon_chu { max-width: 400px; margin: 10px auto 0; align-items: center; }
.st-key-dt_chon_chu [data-testid="stRadio"] > div { justify-content: center; }
.st-key-dt_chon_chu [role="radiogroup"] { gap: 4px !important; background: #fff; border: 1px solid #E4E8F0; border-radius: 999px; padding: 3px; }
.st-key-dt_chon_chu [data-testid="stRadioOption"] { margin: 0 !important; padding: 4px 12px; border-radius: 999px; }
.st-key-dt_chon_chu [data-testid="stRadioOption"] > div > div:first-child { display: none !important; }
.st-key-dt_chon_chu [data-testid="stRadioOption"] p { font-size: 12.5px; font-weight: 600; color: #69728A; }
.st-key-dt_chon_chu [data-testid="stRadioOption"][data-selected="true"] { background: #16213D; }
.st-key-dt_chon_chu [data-testid="stRadioOption"][data-selected="true"] p { color: #fff; }
.st-key-dt_chon_chu [data-testid="stWidgetLabel"] p { font-size: 12px; color: #69728A; text-align: center; }

@media (max-width: 640px) {
  .st-key-dt_nen { height: calc(100dvh - 30px) !important; }
  .st-key-dt_tn_than { height: calc(100dvh - 150px) !important; }
  .st-key-dt_tn_luong { height: calc(100dvh - 240px) !important; }
  .st-key-dt_chon_chu { display: none; }
}
@media (prefers-reduced-motion: reduce) { .st-key-dt_cham_bao.dt-chay { animation-duration: .01s; } .dt-xong .vong { animation: none; } }
</style>
"""
CSS_DT = CSS_DT.replace("CAO", CHIEU_CAO_THAN).replace("VAN_TAY_URI", gd._uri("van_tay", gd.NAVY))


def css_man_hinh(loai):
    """CSS riêng theo màn đang mở: màn hình chính (nền ảnh, thanh trạng thái trong suốt), Tin nhắn (nền sáng, chữ tối)."""
    if loai == "chinh":
        return (f"<style>.st-key-nh_khung {{ background: {NEN_MAN_HINH} !important; }}"
                ".st-key-nh_khung .nh-trang-thai { background: transparent !important; }"
                ".st-key-dt_ve .stButton button { background: rgba(255,255,255,.92) !important; }</style>")
    if loai == "sang":
        return ("<style>.st-key-nh_khung { background: #fff !important; }"
                ".st-key-nh_khung .nh-trang-thai { background: #F6F6F8 !important; color: #111 !important; }"
                ".st-key-nh_khung .nh-trang-thai svg { filter: invert(1); }</style>")
    return ""
