"""Tab “🏦 App Ngân hàng Demo”: mô phỏng màn hình app ngân hàng cấp MÃ LIÊN KẾT TRỢ LÝ cho Zalo.

Mã đổi mỗi 5 phút, dùng một lần, tính bằng lien_ket.ma_theo_gio(khóa bí mật chung, hộ, khung giờ). Bot Zalo tự tính lại
đúng mã đó từ cùng khóa + giờ nên web và bot KHÔNG cần kết nối với nhau (cùng nguyên lý ứng dụng tạo mã xác thực).
Khóa: MA_LIEN_KET_BI_MAT trong secrets (phải GIỐNG NHAU ở máy chạy bot và nơi chạy web); không đặt thì dùng khóa mặc định.
"""
import time

import streamlit as st

import lien_ket as lk
from du_lieu import HO_MAU

XANH = "#1764e8"
CSS = f"""
<style>
.nh-the {{ border: 1px solid #dfe5ee; border-radius: 16px; padding: 16px 18px; background: #f7f9fc; }}
.nh-the small {{ color: #5b6578; }}
.nh-ma {{ font-size: 44px; font-weight: 800; letter-spacing: .14em; color: {XANH}; font-variant-numeric: tabular-nums;
          text-align: center; margin: 6px 0 2px; }}
.nh-dem {{ text-align: center; color: #5b6578; font-size: 14px; }}
.nh-thanh {{ height: 6px; border-radius: 3px; background: #e3e8f0; overflow: hidden; margin: 10px 0 4px; }}
.nh-thanh > div {{ height: 100%; background: {XANH}; }}
</style>
"""
_MANH = getattr(st, "fragment", None)


def _sdt_dep(sdt):
    return f"{sdt[:4]} {sdt[4:7]} {sdt[7:]}"


def _nhan_ho(ma):
    h = HO_MAU[ma]
    return f"{h['ten']} – {h['nghe'].lower()}"


def _o_ma(ma, khoa):
    e = time.time()
    so = lk.ma_theo_gio(khoa, ma, lk.khung(e))
    con = lk.giay_con_lai(e)
    st.markdown(
        f"<div class='nh-the'><small>Mã liên kết Trợ lý trên Zalo</small>"
        f"<div class='nh-ma'>{lk.hien_ma(so)}</div>"
        f"<div class='nh-thanh'><div style='width:{100 * con / lk.CHU_KY_GIAY:.1f}%'></div></div>"
        f"<div class='nh-dem'>Đổi mã sau <b>{con // 60}:{con % 60:02d}</b> · mỗi mã chỉ dùng <b>một lần</b></div></div>",
        unsafe_allow_html=True)


_o_ma_tu_dong = _MANH(run_every=1)(_o_ma) if _MANH else _o_ma  # đếm ngược từng giây, chỉ vẽ lại ô mã


def ve_app_ngan_hang(doc_bi_mat, ma_mac_dinh="lan"):
    """doc_bi_mat: hàm đọc secrets của app.py. ma_mac_dinh: hộ đang chọn ở thanh bên."""
    ss = st.session_state
    khoa = doc_bi_mat("MA_LIEN_KET_BI_MAT")
    st.markdown(CSS, unsafe_allow_html=True)
    st.subheader("Mô phỏng app Ngân hàng Demo: bật Trợ lý trên Zalo")
    st.caption("Ngoài đời chủ hộ làm bước này trong app ngân hàng, sau khi xác thực vân tay hoặc khuôn mặt. "
               "Bản demo hiện thẳng mã để Ban giám khảo thử trên Zalo của mình.")
    trai, phai = st.columns([5, 6], gap="large")
    with trai:
        ds = list(lk.HO_LIEN_KET)
        ma = st.radio("Tài khoản đang đăng nhập app", ds, index=ds.index(ma_mac_dinh) if ma_mac_dinh in ds else 0,
                      format_func=_nhan_ho, key=f"nh_ho_{ma_mac_dinh}")  # đổi hộ ở thanh bên → tab này đổi theo
        h = lk.HO_LIEN_KET[ma]
        st.markdown(f"<div class='nh-the'><small>Tài khoản kinh doanh</small><br><b>{lk.che_ten_chu(h['chu_tk'])}</b><br>"
                    f"<small>Số điện thoại đăng ký</small><br><b>{_sdt_dep(h['sdt'])}</b></div>", unsafe_allow_html=True)
        st.write("")
        try:
            bam = st.button("📲 Bật Trợ lý trên Zalo – lấy mã liên kết", type="primary", key="nh_lay_ma", width="stretch")
        except TypeError:  # Streamlit cũ
            bam = st.button("📲 Bật Trợ lý trên Zalo – lấy mã liên kết", type="primary", key="nh_lay_ma")
        if bam:
            ss.nh_dang_hien = ma
        if ss.get("nh_dang_hien") == ma:
            _o_ma_tu_dong(ma, khoa)
    with phai:
        st.markdown("**Trên điện thoại (Zalo):**\n"
                    "1. Mở cuộc trò chuyện với bot Trợ lý Ngân hàng Demo.\n"
                    f"2. Nhắn **số điện thoại**: `{h['sdt']}`\n"
                    "3. Nhắn **mã liên kết** (6 ký tự gồm chữ và số) đang hiện bên trái. Gửi chung một tin cũng được, vd "
                    f"`{h['sdt']} K7M-4QP`.\n"
                    "4. Bot báo **đã liên kết** và nhận ra đúng hộ. Từ đó hỏi gì cũng được, **không phải nhập lại** "
                    "cho tới khi nhắn “hủy liên kết”.")
        st.markdown("**Vì sao an toàn hơn:**\n"
                    "- Mã đổi mỗi 5 phút và chỉ dùng một lần: lộ mã cũ cũng vô dụng.\n"
                    "- Sai 5 lần thì khóa 10 phút, tính cả theo số điện thoại, nên đổi nhiều tài khoản Zalo cũng không dò được.\n"
                    "- Sai số hay sai mã, bot đều trả lời giống nhau: không ai dò được số nào đã đăng ký.\n"
                    "- Bot chỉ hỏi mã này lúc liên kết; không bao giờ hỏi mật khẩu hay mã giao dịch chuyển tiền.")
        with st.expander("🎫 Mã phiếu dự phòng (in cho Ban giám khảo, dùng khi mất mạng hoặc không mở được trang này)"):
            st.table({"Hộ": [_nhan_ho(m) for m in ds],
                      "Số điện thoại": [_sdt_dep(lk.HO_LIEN_KET[m]["sdt"]) for m in ds],
                      "Mã phiếu": [lk.HO_LIEN_KET[m]["ma_phieu"] for m in ds]})
            st.caption("Mã phiếu cố định, dùng được nhiều lần để nhiều người cùng thử một hộ. Chỉ dành cho buổi demo; "
                       "chạy bot với `--khong-ma-phieu` để tắt.")
        st.caption("Khóa tạo mã: " + ("riêng (MA_LIEN_KET_BI_MAT) – máy chạy bot phải đặt đúng khóa này." if khoa else
                                     "mặc định, công khai trong mã nguồn – chỉ hợp cho demo. Đặt MA_LIEN_KET_BI_MAT giống nhau "
                                     "ở web và máy chạy bot để mã thật sự bí mật."))
