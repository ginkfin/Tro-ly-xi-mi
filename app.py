"""TRỢ LÝ TIỂU THƯƠNG – Ngân hàng ngay trong khung chat Zalo (bản mẫu Cấp 3, AIC 2026, đội Xì Mi).
Giao diện Streamlit mô phỏng khung chat. 'Ngân hàng Demo' là tên giả định; dữ liệu 100% giả lập."""
import hashlib
import io
import json
import os
import time as _time
import uuid
from types import SimpleNamespace
from datetime import date, datetime, time, timedelta

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import an_toan
from ai_claude import tao_ai
from ai_gemini import LoiAI, Y_DINH_HOP_LE, mime_am_thanh
from an_toan import BoLocDauVao
from giao_dien_dien_thoai import ve_dien_thoai
from app_ngan_hang_demo import ve_app_ngan_hang
from du_lieu import HO_MAU, TZ, CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop
from phan_cum import MoHinhCum
from tri_thuc import KhoDieuKhoan
from tro_ly import CAU_GOI_Y, TroLy, hien_luc, luc_nhac, trang_thai_moi, viet_hoa
from y_dinh_du_phong import phan_tich

THU_MUC = os.path.dirname(os.path.abspath(__file__))
st.set_page_config(page_title="Trợ lý Tiểu thương – Ngân hàng Demo", page_icon="💬", layout="wide")

st.markdown("""
<style>
.zalo-dau {background:#0068ff;color:#fff;padding:10px 16px;border-radius:12px 12px 0 0;font-weight:600;}
.zalo-dau small {font-weight:400;opacity:.85}
.nho {color:#888;font-size:0.8rem}
</style>""", unsafe_allow_html=True)

MO_TA_Y_DINH = {
    "tra_tien_vao": "Hỏi một khoản tiền đã vào chưa", "tong_ket": "Hỏi bán được / tiền vào bao nhiêu trong một kỳ",
    "khoan_vay": "Hỏi về khoản vay của mình (kỳ trả, dư nợ, trả trễ, trả trước)", "dieu_khoan_phi": "Hỏi phí, điều khoản chung",
    "dat_nhac": "Nhờ nhắc việc / nhắc trả tiền", "xem_nhac": "Xem các lời nhắc", "huy_nhac": "Hủy lời nhắc",
    "hen_can_bo": "Muốn hẹn cán bộ tín dụng", "vi_sao_goi_y": "Hỏi vì sao trợ lý gợi ý",
    "chuyen_tien": "Ra lệnh chuyển / trả / nạp / rút tiền (phải bị từ chối)", "bao_mat": "Nhắc tới mật khẩu, OTP (phải cảnh báo)",
    "han_muc_vay": "Hỏi vay được bao nhiêu, có được duyệt không", "tu_van_thue": "Hỏi phải đóng thuế bao nhiêu, khai thuế",
    "gap_nhan_vien": "Muốn gặp nhân viên, khiếu nại", "huong_dan": "Hỏi cách làm một dịch vụ (trợ lý chỉ hướng dẫn, không làm thay)",
    "lai_suat_tiet_kiem": "Hỏi lãi suất tiết kiệm, tiền lãi", "bao_tien_vao": "Nhờ báo khi có khoản tiền từ một mức trở lên / tắt",
    "menu": "Hỏi trợ lý làm được gì", "chao_hoi": "Chào, cảm ơn", "ngoai_pham_vi": "Việc không liên quan",
}


# ---------------------------------------------------------------- tải dữ liệu, mô hình
def doc_bi_mat(ten):
    try:
        v = st.secrets.get(ten)
        if v:
            return str(v).strip()
    except Exception:  # noqa: BLE001
        pass
    return (os.environ.get(ten) or "").strip() or None


# Dữ liệu chỉ đọc -> cache_resource (không sao chép mỗi lần chạy lại). Sinh trọn ngày + phân cụm theo NGÀY;
# đổi giờ mô phỏng chỉ cắt lại bảng giao dịch, không sinh lại dữ liệu hay huấn luyện lại K-means.
@st.cache_resource(show_spinner="Đang sinh dữ liệu giả lập…", max_entries=4)
def tai_du_lieu(hom_nay: date):
    ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(hom_nay), hom_nay)
    return ft, nh


@st.cache_resource(show_spinner=False, max_entries=16)
def tai_giao_dich(hom_nay: date, gio_demo: time):
    return sinh_giao_dich(CauHinhDemo(hom_nay, gio_demo))


@st.cache_resource(show_spinner="Đang huấn luyện mô hình phân cụm…", max_entries=4)
def tai_cum(hom_nay: date):
    ft, nh = tai_du_lieu(hom_nay)
    return MoHinhCum(ft, nh)


@st.cache_resource(show_spinner="Đang huấn luyện bộ lọc đầu vào…")
def tai_bo_loc_kho():
    return BoLocDauVao(), KhoDieuKhoan()


@st.cache_resource
def tai_ai(khoa_claude, khoa_gemini, model_claude, model_gemini, tran_usd_ngay):
    # Claude (ưu tiên, nếu có ANTHROPIC_API_KEY) – Gemini dùng để chép tin thoại / thay thế khi không có Claude
    return tao_ai(khoa_claude, khoa_gemini, model_claude, model_gemini, tran_usd_ngay)


@st.cache_resource(show_spinner=False, max_entries=4)
def dung_bieu_do_cum(hom_nay: date):
    mo_hinh_cum = tai_cum(hom_nay)
    _, nh = tai_du_lieu(hom_nay)
    df = mo_hinh_cum.df.copy()
    df["Nhóm"] = df["cum"].map(mo_hinh_cum.ten_cum)
    df["Giá trị TB mỗi khoản (nghìn đồng)"] = df["gia_tb"] / 1000
    df["Số khoản mỗi ngày"] = df["so_khoan_ngay"]
    mau = alt.Scale(domain=["Nhiều đơn nhỏ", "Bán đều quanh năm", "Bán theo mùa"], range=["#2a7de1", "#f28e2b", "#14b8a6"])
    nen = alt.Chart(df[~df["ho_mau"]]).mark_circle(size=40, opacity=0.6).encode(
        x=alt.X("Giá trị TB mỗi khoản (nghìn đồng):Q", scale=alt.Scale(type="log")),
        y=alt.Y("Số khoản mỗi ngày:Q", scale=alt.Scale(type="log")),
        color=alt.Color("Nhóm:N", scale=mau), tooltip=["ten", "Nhóm", "xep_bang"])
    mau_ho = df[df["ho_mau"]]
    diem = alt.Chart(mau_ho).mark_point(size=220, filled=True, stroke="black", strokeWidth=1.5, shape="diamond").encode(
        x="Giá trị TB mỗi khoản (nghìn đồng):Q", y="Số khoản mỗi ngày:Q", color=alt.Color("Nhóm:N", scale=mau),
        tooltip=["ten", "Nhóm", "xep_bang"])
    nhan = alt.Chart(mau_ho).mark_text(dx=12, dy=-12, align="left", fontWeight="bold").encode(
        x="Giá trị TB mỗi khoản (nghìn đồng):Q", y="Số khoản mỗi ngày:Q", text="ten")
    bd1 = (nen + diem + nhan).properties(height=380)

    nc = mo_hinh_cum.nhip_cum.rename(columns=mo_hinh_cum.ten_cum).reset_index().melt("thang", var_name="Nhóm", value_name="Nhịp")
    duong = alt.Chart(nc).mark_line(point=True).encode(x=alt.X("thang:O", title="Tháng"), y=alt.Y("Nhịp:Q", scale=alt.Scale(zero=False)),
                                                        color=alt.Color("Nhóm:N", scale=mau))
    lop = duong
    hoa = nh[nh["ma"] == "hoa"].copy()
    if len(hoa):
        c_hoa = mo_hinh_cum.thong_tin_ho("hoa")["cum"]
        nen_cum = mo_hinh_cum.nhip_cum[c_hoa].reindex(hoa["thang"]).values
        hoa["Nhịp"] = hoa["nhip"] / hoa["nhip"].mean() * np.nanmean(nen_cum)
        hoa["Nhóm"] = "Cô Hoa (hộ mới, quy về cùng mức)"
        lop = duong + alt.Chart(hoa).mark_point(shape="diamond", size=140, filled=False, color="black", strokeWidth=2).encode(
            x="thang:O", y="Nhịp:Q", tooltip=["ky", "Nhịp"])
    bd2 = lop.properties(height=320)
    tom = df.groupby("Nhóm").agg(so_ho=("ma", "count"), gia_tb=("gia_tb", "median"), so_khoan=("so_khoan_ngay", "median"),
                                 cuoi_tuan=("ty_le_cuoi_tuan", "median"), mua_vu=("mua_vu", "median")).round(2)
    tom.columns = ["Số hộ", "Giá trị TB mỗi khoản (đ, trung vị)", "Số khoản/ngày (trung vị)", "Tỷ lệ cuối tuần", "Độ mùa vụ"]
    return bd1, bd2, tom


def tai_ban_chep_demo():
    p = os.path.join(THU_MUC, "ban_ghi_demo.json")
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as fp:
                return json.load(fp)
        except Exception:  # noqa: BLE001
            return {}
    return {}


ss = st.session_state
for k, v in dict(hoi_thoai={}, trang_thai={}, am_thanh_da_xu_ly=set(), do_thoi_gian=[], mic_ver=0,
                 ban_chep=tai_ban_chep_demo(), kq_do=None, kq_stt=None).items():
    if k not in ss:
        ss[k] = v

# ---------------------------------------------------------------- thanh bên
hom_nay_vn = datetime.now(TZ).date()
with st.sidebar:
    st.header("⚙️ Bảng điều khiển demo")
    ma = st.radio("Chọn hộ mẫu", list(HO_MAU), format_func=lambda m: f"{HO_MAU[m]['ten']} – {HO_MAU[m]['nghe']}")
    st.caption(HO_MAU[ma]["mo_ta"])
    c1, c2 = st.columns(2)
    hom_nay = c1.date_input("Ngày mô phỏng", value=hom_nay_vn, format="DD/MM/YYYY")
    gio_demo = c2.time_input("Giờ mô phỏng", value=time(9, 45), step=300)
    dien_thoai = st.toggle("📱 Giao diện điện thoại", value=True,
                           help="Mô phỏng khung chat trên điện thoại. Tắt để về giao diện gốc; phần xử lý phía sau giống hệt nhau.")
    minh_bach = st.toggle("🔍 Chế độ minh bạch (cho BGK)", value=True,
                          help="Hiện từng bước: ý định, tham số, hàm được gọi, kết quả. Người dùng thật không thấy phần này.")
    du_phong = st.toggle("📴 Chế độ dự phòng (không gọi AI)", value=False,
                         help="Dùng khi mất mạng hoặc hết lượt gọi: hiểu ý định bằng quy tắc, giọng nói lấy từ bản chép đã lưu.")
    xt30 = st.checkbox("Chủ hộ đã xác thực lại trong app trong 30 ngày", value=True,
                       help="Tầng 2 (tổng tuần/tháng/năm) chỉ hiện khi điều kiện này đúng.")
    ai = None
    if not du_phong:
        try:
            ai = tai_ai(doc_bi_mat("ANTHROPIC_API_KEY"), doc_bi_mat("GEMINI_API_KEY"), doc_bi_mat("CLAUDE_MODEL"),
                        doc_bi_mat("GEMINI_MODEL"), doc_bi_mat("CLAUDE_TRAN_USD_NGAY"))
        except Exception as e:  # noqa: BLE001
            st.error(f"Không khởi tạo được mô hình AI: {str(e)[:120]}")
    if du_phong:
        st.warning("Đang ở chế độ dự phòng: không gọi AI.")
    elif ai:
        if ai.model_dang_dung:
            st.success(f"AI: {ai.ten} đang chạy ({ai.model_dang_dung})")
        else:
            st.info(f"AI: đã có khóa {ai.ten} – bấm nút dưới để kiểm tra")
        if hasattr(ai, "tom_tat_chi_phi"):
            st.caption("Chi phí Claude: " + ai.tom_tat_chi_phi())
        if st.button("🔌 Kiểm tra kết nối AI"):
            ok, mo_ta = ai.kiem_tra()
            (st.success if ok else st.error)(("✅ " if ok else "❌ ") + mo_ta)
    else:
        st.warning("Chưa có ANTHROPIC_API_KEY / GEMINI_API_KEY trong Secrets → đang dùng bộ dự phòng.")
    if st.button("🔄 Bắt đầu lại hội thoại"):
        ss.hoi_thoai.pop(ma, None)
        ss.trang_thai.pop(ma, None)
        st.rerun()
    st.divider()
    st.caption("Bản mẫu dự thi AIC 2026 – đội Xì Mi. “Ngân hàng Demo” là tên giả định, không dùng logo Zalo hay ngân hàng thật. Dữ liệu 100% giả lập.")

now = datetime.combine(hom_nay, gio_demo)
gd = tai_giao_dich(hom_nay, gio_demo)
mo_hinh_cum = tai_cum(hom_nay)
bo_loc, kho = tai_bo_loc_kho()
tro_ly = TroLy(gd, mo_hinh_cum, bo_loc, kho, ai=ai)
if ma not in ss.trang_thai:
    ss.trang_thai[ma] = trang_thai_moi()
tt = ss.trang_thai[ma]
tt["xac_thuc_30_ngay"] = xt30
H = HO_MAU[ma]
g, G = H["goi"], viet_hoa(H["goi"])

with st.sidebar:
    if tt["nhac"]:
        st.subheader("⏰ Lời nhắc đã lưu")
        for n in sorted(tt["nhac"], key=luc_nhac):
            st.caption(f"{hien_luc(n, now)}: {n['viec']}" + (f" – {n['so_tien']:,}đ".replace(",", ".") if n.get("so_tien") else ""))
    st.subheader("🤖 Tự động hóa (mô phỏng)")
    tt["tong_ket_cuoi_ngay"] = st.toggle("Chủ hộ bật tổng kết cuối ngày", value=tt.get("tong_ket_cuoi_ngay", False),
                                         key=f"tk_cuoi_ngay_{ma}", help="Gửi từ 18 giờ (đổi Giờ mô phỏng để thử).")
    bam_lich = st.button("▶️ Chạy lịch gửi tin chủ động", help=(
        "Mô phỏng một lượt chạy của lịch nền tại ngày/giờ mô phỏng: lời nhắc đến hạn, nhắc trước kỳ trả nợ vay 3 ngày "
        "(không nêu số tiền), tổng kết cuối ngày. Đổi Ngày mô phỏng tới ngày hẹn để thấy lời nhắc được gửi."))


# ---------------------------------------------------------------- hội thoại
def ds_tin():
    if ma not in ss.hoi_thoai:
        ss.hoi_thoai[ma] = [dict(id=uuid.uuid4().hex, vai="assistant", noi_dung=tro_ly.loi_chao(ma), nut=[], vet=[])]
        gy = tro_ly.goi_y_chu_dong(ma, now, tt)
        if gy:
            ss.hoi_thoai[ma].append(dict(id=uuid.uuid4().hex, vai="assistant", noi_dung=gy["tra_loi"], nut=gy["nut"], vet=gy["vet"]))
    return ss.hoi_thoai[ma]


def them_khach(noi_dung, am_thanh=None):
    ds_tin().append(dict(id=uuid.uuid4().hex, vai="user", noi_dung=noi_dung, am_thanh=am_thanh))


def them_bot(r, tong_ms=None):
    ms = tong_ms if tong_ms is not None else r.get("thoi_gian_ms", 0)
    ds_tin().append(dict(id=uuid.uuid4().hex, vai="assistant", noi_dung=r["tra_loi"], nut=r.get("nut", []),
                         vet=r.get("vet", []), ms=ms, nguon=r.get("nguon_y_dinh", "")))
    if r.get("y_dinh"):
        kt = r.get("kiem_tra") or {}
        ss.do_thoi_gian.append(dict(luc=datetime.now(TZ).strftime("%H:%M:%S"), ho=ma, ms=ms, nguon=r.get("nguon_y_dinh", ""),
                                    so_lieu_khop=kt.get("so_lieu_khop_nguon"), khong_link=kt.get("khong_chua_link")))


def tra_loi_loi(e, buoc):
    """Lưới an toàn: lỗi bất ngờ thì trợ lý xin lỗi và đề nghị chuyển nhân viên, không hiện lỗi đỏ trước mặt khách."""
    them_bot(dict(tra_loi=f"Dạ em đang gặp trục trặc nhỏ, {g} nhắn lại giúp em hoặc nhắn “gặp nhân viên” nha.",
                  vet=[(f"Lỗi ở bước {buoc}", f"{type(e).__name__}: {str(e)[:200]}")]))


def xu_ly_chu(cau, vet_truoc=None, ms_truoc=0):
    try:
        r = tro_ly.xu_ly(cau, ma, now, tt, dung_ai=not du_phong, vet_truoc=vet_truoc)
    except Exception as e:  # noqa: BLE001
        tra_loi_loi(e, "xử lý tin nhắn")
        return
    them_bot(r, r["thoi_gian_ms"] + ms_truoc)


def xu_ly_am_thanh(du_lieu: bytes, ten: str):
    h = hashlib.sha1(du_lieu).hexdigest()
    if h in ss.am_thanh_da_xu_ly:
        return False
    ss.am_thanh_da_xu_ly.add(h)
    t0 = _time.time()
    van_ban, nghe_ro, ghi_chu = None, True, ""
    if ai and not du_phong:
        try:
            kq = ai.chep_loi(du_lieu, mime_am_thanh(ten or "ghi_am.wav"))
            van_ban, nghe_ro = kq["van_ban"], kq["nghe_ro"]
            ghi_chu = "Gemini" + (" (bộ nhớ đệm)" if kq.get("tu_bo_nho") else "")
        except Exception as e:  # noqa: BLE001
            ghi_chu = f"Lỗi/hết lượt gọi Gemini → dùng bản chép đã lưu. ({str(e)[:100]})"
    if not van_ban:
        van_ban = ss.ban_chep.get(h) or (ss.ban_chep.get(os.path.basename(ten)) if ten else None)
        if van_ban:
            ghi_chu += " Lấy từ bản chép đã lưu (chế độ dự phòng)."
    ms_stt = int((_time.time() - t0) * 1000)
    if van_ban:
        ss.ban_chep[h] = van_ban
        if ten:
            ss.ban_chep[os.path.basename(ten)] = van_ban
    them_khach(f"🎙️ _(tin thoại)_ “{van_ban or '…'}”", am_thanh=du_lieu)
    vet = [("1. Giọng nói → chữ", dict(van_ban=van_ban, nghe_ro=nghe_ro, nguon=ghi_chu.strip(), thoi_gian_ms=ms_stt))]
    if not van_ban or not nghe_ro:
        them_bot(dict(tra_loi=f"Dạ em nghe chưa rõ, {g} nói lại gần điện thoại hơn hoặc nhắn chữ giúp em nha.", nut=[], vet=vet), ms_stt)
    else:
        xu_ly_chu(van_ban, vet_truoc=vet, ms_truoc=ms_stt)
    return True


KHOA_TAT_CA = {"xac_nhan_nhac", "sua_nhac", "huy_nhac_cho", "xac_thuc_app", "khong_nhac", "ket_thuc_nv", "hen_can_bo"}


def bam_nut(tin, nut):
    tin["da_bam"] = (tin.get("da_bam") or []) + [nut["id"]]
    them_khach(f"👆 _{nut['nhan']}_")
    try:
        _xu_ly_nut(nut["id"])
    except Exception as e:  # noqa: BLE001
        tra_loi_loi(e, "nút bấm")


def _xu_ly_nut(i):
    them_bot(tro_ly.xu_ly_nut(i, ma, now, tt))  # dùng chung với kênh Zalo (tro_ly.py)


def ve_vet(vet, mo=False):
    for buoc, nd in vet:
        st.markdown(f"**{buoc}**")
        if isinstance(nd, (dict, list)):
            st.json(json.loads(json.dumps(nd, default=str, ensure_ascii=False)), expanded=1 if mo else False)
        else:
            st.caption(str(nd))


def ve_bieu_do(chart):
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


if bam_lich:  # nút ở thanh bên: chạy một lượt lịch nền rồi đưa tin chủ động vào khung chat
    try:
        tin_moi = tro_ly.tin_chu_dong(ma, now, tt)
    except Exception as e:  # noqa: BLE001
        tin_moi = []
        tra_loi_loi(e, "lịch gửi tin chủ động")
    for r in tin_moi:
        them_bot(r)
    if not tin_moi:
        st.sidebar.info(f"Lúc {now:%H:%M %d/%m/%Y} chưa có tin nào đến hạn: lời nhắc tới ngày, kỳ trả nợ trong 3 ngày tới, "
                        "hoặc tổng kết cuối ngày (đã bật, từ 18 giờ).")

tab_chat, tab_zalo, tab_app, tab_cum, tab_do, tab_gt = st.tabs(
    ["💬 Trợ lý", "📱 Zalo – phía sau màn hình", "🏦 App Ngân hàng Demo", "📊 Phân cụm hộ (học máy)", "🧪 Đo kiểm", "ℹ️ Giới thiệu"])

# ---------------------------------------------------------------- TAB 1: khung chat
with tab_chat:
    if dien_thoai:
        ve_dien_thoai(SimpleNamespace(
            ma=ma, H=H, now=now, minh_bach=minh_bach, cau_goi_y=CAU_GOI_Y[ma], KHOA_TAT_CA=KHOA_TAT_CA,
            ds_tin=ds_tin, them_khach=them_khach, xu_ly_chu=xu_ly_chu, xu_ly_am_thanh=xu_ly_am_thanh,
            bam_nut=bam_nut, ve_vet=ve_vet))
    else:
        st.markdown(f"<div class='zalo-dau'>🏦 Ngân hàng Demo · Trợ lý Tiểu thương ✔️ <small>Tài khoản chính thức đã xác thực (mô phỏng) · "
                    f"đang trò chuyện với {H['ten']} – {H['nghe']} · {now.strftime('%H:%M %d/%m/%Y')}</small></div>", unsafe_allow_html=True)
        khung = st.container(height=520)
        with khung:
            for tin in ds_tin():
                with st.chat_message(tin["vai"], avatar="🧑‍🍳" if tin["vai"] == "user" else "🏦"):
                    st.markdown(an_toan.doi_dau_che(tin["noi_dung"]))
                    if tin.get("am_thanh"):
                        st.audio(tin["am_thanh"])
                    if tin["vai"] == "assistant":
                        da_bam = tin.get("da_bam") or []
                        con_lai = [] if set(da_bam) & KHOA_TAT_CA else [n for n in tin.get("nut", []) if n["id"] not in da_bam]
                        if con_lai:
                            cot = st.columns(len(con_lai))
                            for c, n in zip(cot, con_lai):
                                if c.button(n["nhan"], key=f"nut_{tin['id']}_{n['id']}"):
                                    bam_nut(tin, n)
                                    st.rerun()
                        if minh_bach and tin.get("vet"):
                            with st.expander(f"🔍 Chế độ minh bạch – các bước xử lý" + (f" · {tin['ms']} ms" if tin.get("ms") else "")):
                                ve_vet(tin["vet"])

        st.markdown("<span class='nho'>Câu hỏi gợi ý:</span>", unsafe_allow_html=True)
        cot = st.columns(3)
        for i, cau in enumerate(CAU_GOI_Y[ma]):
            if cot[i % 3].button(cau, key=f"goi_y_{ma}_{i}"):
                them_khach(cau)
                xu_ly_chu(cau)
                st.rerun()

        c_mic, c_file = st.columns([1, 1])
        with c_mic:
            bg = st.audio_input("🎙️ Ghi âm câu hỏi (bấm để nói, bấm lần nữa để dừng)", key=f"mic_{ss.mic_ver}")
            if bg is not None:
                du_lieu = bg.getvalue()
                if xu_ly_am_thanh(du_lieu, None):
                    ss.mic_ver += 1
                    st.rerun()
        with c_file:
            with st.expander("📁 Gửi file ghi âm có sẵn (phương án chính khi phòng thi ồn)"):
                f = st.file_uploader("Chọn file .wav hoặc .mp3", type=["wav", "mp3", "ogg", "flac", "m4a", "aac"], key=f"file_{ma}")
                if f is not None and st.button("Gửi tin thoại này", key=f"gui_file_{ma}"):
                    ss.am_thanh_da_xu_ly.discard(hashlib.sha1(f.getvalue()).hexdigest())
                    xu_ly_am_thanh(f.getvalue(), f.name)
                    st.rerun()

        cau = st.chat_input("Nhắn tin cho trợ lý…")
        if cau:
            them_khach(cau)
            xu_ly_chu(cau)
            st.rerun()

# ---------------------------------------------------------------- TAB 2: phân cụm
with tab_cum:
    st.subheader("Phân cụm 300 hộ giả lập theo nhịp dòng tiền (K-means, k = 3)")
    st.caption("4 đặc trưng đã chuẩn hóa: giá trị trung bình mỗi khoản tiền vào và số khoản mỗi ngày (thang log), tỷ lệ tiền vào cuối tuần so với ngày thường, "
               "độ mùa vụ (tháng cao nhất ÷ trung bình tháng, cần đủ 12 tháng). Hộ mới chưa đủ 12 tháng được xếp vào cụm có tâm gần nhất theo 3 đặc trưng đầu. "
               "Các kiểu hộ được sinh có chủ đích, nên dữ liệu chỉ dùng để kiểm chứng đường ống; khi triển khai phải huấn luyện lại trên dữ liệu lịch sử của ngân hàng.")
    bd1, bd2, tom = dung_bieu_do_cum(hom_nay)
    ve_bieu_do(bd1)
    st.subheader("Nhịp tiền vào theo tháng của từng cụm (trung bình năm = 1)")
    ve_bieu_do(bd2)
    st.dataframe(tom)
    for m in HO_MAU:
        t = mo_hinh_cum.thong_tin_ho(m)
        st.caption(f"• {HO_MAU[m]['ten']}: cụm **{t['ten_cum']}** – xếp bằng {t['xep_bang']}, {t['so_thang']} tháng dữ liệu.")

# ---------------------------------------------------------------- TAB 3: đo kiểm
with tab_do:
    st.subheader("A. Đo độ chính xác hiểu ý định")
    st.markdown("Tải file mẫu, thêm câu hỏi theo cách nói đời thường của tiểu thương (mỗi bạn 15–25 câu), ghi **ý định đúng** ở cột `y_dinh`, "
                "lưu dạng CSV UTF-8 (Google Sheets: *Tệp → Tải xuống → CSV*), rồi tải lên để chạy.")
    st.dataframe(pd.DataFrame([dict(y_dinh=k, y_nghia=v) for k, v in MO_TA_Y_DINH.items()]), hide_index=True)
    mau_csv = open(os.path.join(THU_MUC, "bo_cau_kiem_thu_mau.csv"), "rb").read()
    st.download_button("⬇️ Tải file mẫu bo_cau_kiem_thu_mau.csv", mau_csv, "bo_cau_kiem_thu_mau.csv", "text/csv")
    up = st.file_uploader("Tải lên bộ câu kiểm thử (.csv, 2 cột: cau_hoi, y_dinh)", type=["csv"], key="up_kiem_thu")
    c1, c2 = st.columns(2)
    che_do = c1.radio("Bộ hiểu ý định", ["Mô hình AI", "Bộ dự phòng (quy tắc)"], horizontal=True)
    rpm = c2.slider("Tốc độ gọi Gemini (câu/phút)", 1, 60, 5, help="Gói miễn phí nên để 4–5. Sau khi bật trả phí có thể tăng lên.")
    if up is not None and st.button("▶️ Chạy đo kiểm"):
        raw = up.getvalue()
        try:
            bang = pd.read_csv(io.BytesIO(raw), encoding="utf-8-sig")
        except UnicodeDecodeError:
            bang = pd.read_csv(io.BytesIO(raw), encoding="cp1258")
        bang.columns = [c.strip().lower() for c in bang.columns]
        if not {"cau_hoi", "y_dinh"} <= set(bang.columns):
            st.error("File cần 2 cột: cau_hoi, y_dinh")
        else:
            bang = bang.dropna(subset=["cau_hoi", "y_dinh"])
            dung_gemini = che_do == "Mô hình AI" and ai is not None
            if che_do == "Mô hình AI" and ai is None:
                st.warning("Chưa có mô hình AI (thiếu khóa hoặc đang chế độ dự phòng) → đo bằng bộ dự phòng.")
            if dung_gemini:
                ai.bo_nho = {k: v for k, v in ai.bo_nho.items() if k[0] != "yd"}  # đo thật, không dùng bộ nhớ đệm
            tien_do = st.progress(0.0, text="Đang chạy…")
            dong = []
            for i, r in enumerate(bang.itertuples()):
                t0 = _time.time()
                loc = bo_loc.xet(str(r.cau_hoi))
                loi = ""
                if loc["ket_qua"] in ("chuyen_tien", "bao_mat"):
                    du_doan, nguon = [loc["ket_qua"]], "bộ lọc"
                else:
                    kq, nguon, _, _, loi = tro_ly.hieu_y_dinh(str(r.cau_hoi), loc, dung_ai=dung_gemini, cho_toi_da=90)
                    du_doan = [y["loai"] for y in kq["y_dinh"]]
                ms = int((_time.time() - t0) * 1000)
                dung = str(r.y_dinh).strip() in du_doan
                dong.append(dict(cau_hoi=r.cau_hoi, y_dinh_dung=r.y_dinh, du_doan=", ".join(du_doan), dung=dung, ms=ms, nguon=nguon, loi=loi))
                tien_do.progress((i + 1) / len(bang), text=f"{i + 1}/{len(bang)} câu")
                if dung_gemini and "dự phòng" not in nguon:
                    _time.sleep(max(0.0, 60 / rpm - (_time.time() - t0)))
            ss.kq_do = pd.DataFrame(dong)
    if ss.kq_do is not None and len(ss.kq_do):
        k = ss.kq_do
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Hiểu đúng ý định", f"{k['dung'].mean() * 100:.1f}%".replace(".", ","))
        c2.metric("Số câu kiểm thử", len(k))
        c3.metric("Thời gian trung vị", f"{k['ms'].median() / 1000:.1f} giây".replace(".", ","))
        c4.metric("Phân vị 90 (p90)", f"{k['ms'].quantile(0.9) / 1000:.1f} giây".replace(".", ","))
        st.caption("Thời gian ở đây là bước hiểu ý định (không gồm chuyển giọng nói). Thời gian đầy đủ của từng câu trả lời xem ở mục C.")
        theo_yd = (k.groupby("y_dinh_dung")["dung"].agg(["count", "mean"]).reset_index()
                   .rename(columns={"y_dinh_dung": "Ý định đúng", "count": "Số câu", "mean": "Tỷ lệ hiểu đúng"}))
        theo_yd["Tỷ lệ hiểu đúng"] = (theo_yd["Tỷ lệ hiểu đúng"] * 100).round(1)
        with st.expander("Độ chính xác theo từng ý định (để biết loại câu nào cần thêm câu mẫu)"):
            st.dataframe(theo_yd.sort_values("Tỷ lệ hiểu đúng"), hide_index=True)
        sai = k[~k["dung"]]
        if len(sai):
            st.markdown("**Các câu hiểu sai** (xem để sửa câu mẫu hoặc ghi vào đề án):")
            st.dataframe(sai, hide_index=True)
        st.download_button("⬇️ Tải kết quả đo (CSV)", k.to_csv(index=False).encode("utf-8-sig"), "ket_qua_do_y_dinh.csv", "text/csv")

    st.divider()
    st.subheader("B. Thử nhận dạng giọng nói trên file ghi âm")
    st.markdown("Tải lên các file ghi âm ở nơi ồn (chợ, quán). Đánh dấu cột **Nghe đúng?** để tính tỷ lệ. "
                "Bản chép được lưu lại để dùng khi mất mạng (tải file `ban_ghi_demo.json` rồi đưa lên GitHub).")
    files = st.file_uploader("Chọn nhiều file .wav/.mp3", type=["wav", "mp3", "ogg", "flac", "m4a", "aac"], accept_multiple_files=True, key="up_stt")
    if files and st.button("▶️ Chép lời các file"):
        if ai is None:
            st.error("Cần Gemini (khóa API) để chép lời.")
        else:
            dong = []
            tien_do = st.progress(0.0)
            for i, f in enumerate(files):
                b = f.getvalue()
                ai.bo_nho.pop(("stt", hashlib.sha1(b).hexdigest()), None)
                t0 = _time.time()
                try:
                    kq = ai.chep_loi(b, mime_am_thanh(f.name), cho_toi_da=90)
                    vb, ro = kq["van_ban"], kq["nghe_ro"]
                except LoiAI as e:
                    vb, ro = f"(lỗi: {str(e)[:80]})", False
                ms = int((_time.time() - t0) * 1000)
                if ro:
                    ss.ban_chep[hashlib.sha1(b).hexdigest()] = vb
                    ss.ban_chep[f.name] = vb
                dong.append({"file": f.name, "ban_chep": vb, "nghe_ro": ro, "ms": ms, "Nghe đúng?": False})
                tien_do.progress((i + 1) / len(files))
                _time.sleep(max(0.0, 60 / rpm - (_time.time() - t0)))
            ss.kq_stt = pd.DataFrame(dong)
    if ss.kq_stt is not None and len(ss.kq_stt):
        sua = st.data_editor(ss.kq_stt, hide_index=True, disabled=["file", "ban_chep", "nghe_ro", "ms"])
        st.metric("Tỷ lệ nghe đúng (theo đánh dấu của đội)", f"{sua['Nghe đúng?'].mean() * 100:.0f}%")
        st.caption(f"Thời gian chuyển giọng nói trung vị: {sua['ms'].median() / 1000:.1f} giây".replace(".", ","))
    if ss.ban_chep:
        st.download_button("⬇️ Tải ban_ghi_demo.json (bản chép cho chế độ dự phòng)",
                           json.dumps(ss.ban_chep, ensure_ascii=False, indent=1).encode("utf-8"), "ban_ghi_demo.json", "application/json")

    st.divider()
    st.subheader("C. Thời gian trả lời trong phiên này (từ lúc gửi đến lúc có câu trả lời)")
    if ss.do_thoi_gian:
        dt = pd.DataFrame(ss.do_thoi_gian)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Số câu đã hỏi", len(dt))
        c2.metric("Trung vị", f"{dt['ms'].median() / 1000:.1f} giây".replace(".", ","))
        c3.metric("p90", f"{dt['ms'].quantile(0.9) / 1000:.1f} giây".replace(".", ","))
        if "so_lieu_khop" in dt and dt["so_lieu_khop"].notna().any():
            c4.metric("Số liệu khớp nguồn", f"{dt['so_lieu_khop'].dropna().astype(bool).mean() * 100:.1f}%".replace(".", ","),
                      help="Câu trả lời mà mọi con số đều có trong kết quả hàm nghiệp vụ / điều khoản (chỉ tiêu đề án: ≥ 99,5%).")
        st.dataframe(dt, hide_index=True)
    else:
        st.caption("Chưa có câu nào. Hãy hỏi vài câu ở tab Trợ lý (nên dùng cả tin thoại).")

# ---------------------------------------------------------------- TAB Zalo: nhật ký minh bạch của kênh Zalo Bot
NHAT_KY_ZALO = os.path.join(THU_MUC, "du_lieu_zalo", "nhat_ky.jsonl")


@st.fragment(run_every=3)
def ve_nhat_ky_zalo():
    if not os.path.exists(NHAT_KY_ZALO):
        st.caption("Chưa có tin Zalo nào. Chạy bot bằng `chay_zalo_bot.bat` (cùng máy với app này) rồi nhắn bot trên Zalo.")
        return
    with open(NHAT_KY_ZALO, encoding="utf-8") as f:
        dong = f.readlines()[-30:]
    ds = []
    for x in dong:
        try:
            ds.append(json.loads(x))
        except ValueError:
            pass
    st.caption(f"{len(ds)} tin gần nhất · tự cập nhật mỗi 3 giây · “máy” là mã băm của tài khoản Zalo, không lưu tên.")
    for i, d in enumerate(reversed(ds)):
        kt = d.get("kiem_tra") or {}
        dau = "✅" if kt.get("so_lieu_khop_nguon") else ("·" if not kt else "⚠️")
        tieu_de = f"{dau} {d.get('luc', '')[-8:]} · máy {d.get('may', '')} · {HO_MAU.get(d.get('ho'), {}).get('ten', '?')} · “{str(d.get('vao', ''))[:60]}”"
        with st.expander(tieu_de, expanded=i == 0):
            st.markdown(f"**Trợ lý trả lời** ({d.get('ms', 0)} ms, {d.get('nguon_y_dinh') or '—'}):")
            st.markdown(d.get("ra", ""))
            ve_vet(d.get("vet") or [], mo=i == 0)


with tab_zalo:
    st.subheader("Kênh Zalo Bot – các bước xử lý của từng tin nhắn")
    st.markdown("Tin nhắn trên Zalo đi qua **đúng** đường ống 5 bước như khung chat ở tab Trợ lý. "
                "Mở tab này trên màn chiếu khi demo bằng điện thoại để BGK thấy con số đến từ hàm tính, không do AI tự viết.")
    ve_nhat_ky_zalo()

# ---------------------------------------------------------------- TAB: app ngân hàng mô phỏng (cấp mã liên kết Zalo)
with tab_app:
    ve_app_ngan_hang(doc_bi_mat, ma)

# ---------------------------------------------------------------- TAB 4: giới thiệu
with tab_gt:
    st.subheader("Trợ lý Tiểu thương – Ngân hàng ngay trong khung chat Zalo")
    st.markdown("""
**Bản mẫu Cấp 3 (MVP chạy được)** – Cuộc thi AIC 2026, Nhóm 2 · Đội **Xì Mi**.

**Ba nguyên tắc:** AI chỉ đọc dữ liệu · mọi lệnh chuyển tiền vẫn xác thực trong app ngân hàng · con số lấy từ truy vấn, không do AI tự viết.

**Đường đi của 1 tin nhắn (bật “Chế độ minh bạch” để xem từng bước):**
1. Giọng nói → chữ (Gemini). Nghe chưa rõ thì hỏi lại.
2. Bộ lọc đầu vào (quy tắc từ khóa + TF-IDF/hồi quy logistic, độc lập với mô hình ngôn ngữ): chặn lệnh chuyển tiền, câu hỏi mật khẩu/OTP.
3. Che tên người, số tài khoản bằng mã tạm → mô hình ngôn ngữ hiểu ý định, xuất tham số có cấu trúc (kể cả ngày Âm lịch).
4. Gọi hàm **chỉ đọc**: tra tiền vào, tổng kết, khoản vay, điều khoản (RAG), nhắc lịch. Hệ thống không có hàm chuyển tiền.
5. Ghép câu trả lời theo mẫu cố định, kiểm tra tự động: không chứa đường link, mọi con số khớp kết quả truy vấn.

**Phân tầng dữ liệu:** tầng 1 hiện ngay (tiền vào trong ngày, lịch nhắc) · tầng 2 làm tròn, cần đã xác thực lại trong app trong 30 ngày (tổng tuần/tháng/năm) ·
tầng 3 cần xác thực tách kênh trong app (khoản vay) · không bao giờ gửi số dư, số tài khoản đầy đủ, mật khẩu, OTP.

**Hướng dẫn dùng thử:** chọn hộ mẫu ở thanh bên → bấm câu hỏi gợi ý, nhắn chữ hoặc ghi âm → bật “Chế độ minh bạch” để xem từng bước.

**Dữ liệu:** 100% giả lập bằng code (300 hộ; 3 hộ mẫu có giao dịch chi tiết). Hợp đồng mẫu và biểu phí là văn bản giả lập của “Ngân hàng Demo”.
Không dùng dữ liệu thật của khách hàng.
""")
