"""PHÍA XÌ MI (BÊN THỨ BA): giữ token, gom giao dịch từ các ngân hàng chủ hộ cho phép về MỘT bảng.

Bảng gom ra đúng khuôn bảng cũ của bot (ho, thoi_gian, so_tien, nguoi_chuyen, ngan_hang_gui, loai) cộng 2 cột mới
(ngan_hang_nhan, ma_nh) → các hàm nghiệp vụ cũ (tra tiền vào, tổng kết, thu – chi, sổ nợ…) chạy nguyên trên dữ liệu nhiều
ngân hàng mà không phải sửa.

Việc của lớp này:
1. Kết nối theo LUỒNG CHUYỂN HƯỚNG của Thông tư 64 (Phụ lục 01, mục 3): tạo đường dẫn tới trang ủy quyền của ngân hàng (kèm
   state + code_challenge PKCE) → khách bấm, đăng nhập ngân hàng, bấm Đồng ý → ngân hàng chuyển khách về địa chỉ của Xì Mi kèm
   mã ủy quyền (hòm thư hom_thu_xi_mi.py nhận) → Xì Mi kiểm state, đổi mã + code_verifier lấy cặp vé (access_token 1 giờ +
   refresh_token tới hết sự đồng ý, tối đa 180 ngày), kiểm tên chủ tài khoản trùng chủ hộ → lưu (mã hóa). Xì Mi không cần biết
   số điện thoại khách đăng ký ở ngân hàng: ngân hàng nhận ra khách qua bước đăng nhập.
2. Đọc dữ liệu bằng access_token; sắp quá 1 giờ thì tự làm mới bằng refresh_token. Sự đồng ý bị thu hồi / hết hạn → bỏ ngân
   hàng đó và báo khách, KHÔNG đọc tiếp.
3. Chuẩn hóa 3 định dạng khác nhau của 3 ngân hàng về một khuôn.
4. Phân loại tiền vào: bán hàng / chủ hộ TỰ CHUYỂN giữa các tài khoản của mình / giải ngân / hoàn tiền / tiền cá nhân.
   Tự chuyển không tính là bán hàng (gộp ngây thơ sẽ đếm 2 lần). Nhận ra bằng 3 dấu hiệu: số tài khoản đối ứng là tài khoản
   của chính chủ hộ; có khoản tiền ra cùng số tiền ở tài khoản khác của chủ hộ trong vòng 5 phút; tên người chuyển trùng tên
   chủ tài khoản (khi tài khoản kia chưa kết nối).

5. Tách bạch tiền hàng (thuế 2026: tiền vào tài khoản kinh doanh đã khai được coi là doanh thu, trừ khi chứng minh là giao
   dịch cá nhân). Hai tầng – tầng 1 không cần gì ngoài Open API Thông tư 64:
   - Mặc định mọi khoản vào là tiền hàng (giống cách cơ quan thuế tính) – cột xac_nhan = "mac_dinh".
   - Loại ra khi có lý do: tự chuyển / giải ngân / hoàn tiền ("quy_tac"), hoặc chủ hộ đánh dấu khoản này / người này là tiền
     cá nhân ("chu_ho", loai = "ca_nhan").
   - Tầng 2 – mã QR quầy có ghi chú in sẵn "TIEN HANG" (mọi ngân hàng, miễn phí): khoản có ghi chú đó → tiền hàng theo mã QR
     ("qr_ghi_chu"). Khách có thể sửa ghi chú nhưng gần như không ai sửa; mà có sửa thì khoản đó về lại "mặc định" – vẫn tính
     doanh thu, nên ghi chú không dùng để giấu doanh thu được.
   - Tầng 3 – ngân hàng có tài khoản định danh: khoản vào qua số phụ "tiền hàng" là tiền hàng CHẮC CHẮN ("qr_quay"), dữ liệu
     do ngân hàng ghi, không ai sửa được. Ngân hàng chưa có dịch vụ này: vẫn chạy ở tầng 1 + 2.
   - Ví điện tử: tiền chuyển qua ví mang tên CÔNG TY VÍ (cột la_vi) → không áp "nhớ người" cho khoản đó (mọi người chuyển qua
     ví ra cùng một tên). Chủ hộ RÚT TIỀN VÍ về (nội dung "RUT TIEN TU VI") → không tự cộng, không tự loại: tạm tính là tiền
     hàng ("rut_vi") và hỏi chủ hộ: tiền bán hàng đã báo (loai = "rut_vi", không cộng lần nữa) / chưa báo (tiền hàng) / tiền riêng.

Token chỉ nằm ở phía Xì Mi (ngân hàng chỉ giữ bản băm) và được MÃ HÓA khi lưu (ma_hoa_ve.py). Bản demo lưu chung tệp máy chủ giả
lập cho gọn; ngoài đời là cơ sở dữ liệu riêng, khóa nằm ở dịch vụ quản lý khóa.

Xóa dữ liệu (tối thiểu hóa theo Luật Bảo vệ dữ liệu cá nhân 91/2025):
- khách thu hồi một ngân hàng → ngân hàng hủy token, Xì Mi xóa token và các khoản đã đánh dấu thuộc ngân hàng đó;
- quyền xem hết hạn 180 ngày → giữ các khoản đã đánh dấu thêm 30 ngày chờ gia hạn, quá hạn thì xóa;
- chủ hộ ngừng dùng Xì Mi (hủy liên kết máy Zalo cuối cùng) → thu hồi mọi token và xóa toàn bộ dữ liệu của hộ (xoa_ho).
"""
import hashlib
from functools import lru_cache
import os
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import numpy as np
import pandas as pd

import cau_hinh_thue as ct
import lien_ket as lk
from ma_hoa_ve import BoMaHoaVe, LoiKhoaVe
from du_lieu import TZ, che_ten
from tri_thuc import bo_dau
from dia_chi_demo import url_ngan_hang
from open_api_gia_lap import (GHI_CHU_QR, KHACH_HANG_OAUTH, MA_NH, TAI_KHOAN_NH, LoiApi, ma_thach_thuc, ten_chu_tk,
                              ten_nh)

BEN_THU_BA = "Xì Mi"
CLIENT_ID = "xi-mi"  # mã ngân hàng cấp cho Xì Mi khi ký hợp đồng Open API
REDIRECT_URI = KHACH_HANG_OAUTH[CLIENT_ID]["redirect_uri"]  # địa chỉ Xì Mi đăng ký để ngân hàng chuyển khách về
SCOPE = "AIS"  # Phụ lục 01: truy vấn thông tin tài khoản (danh sách tài khoản, lịch sử giao dịch)
HAN_DUONG_DAN_GIAY = 600  # đường dẫn kết nối dùng 1 lần, trong 10 phút (lựa chọn của Xì Mi; Thông tư 64 không quy định)
# Địa chỉ trang ủy quyền của ngân hàng: dia_chi_demo.url_ngan_hang(). Ngoài đời mỗi ngân hàng một địa chỉ https riêng (bấm trên
# điện thoại thì mở thẳng app ngân hàng). Bản demo: cả 3 ngân hàng là app giả lập trên laptop của đội (cổng 8502, ?nh=a|b|c).
COT_GD = ["ho", "thoi_gian", "so_tien", "nguoi_chuyen", "ngan_hang_gui", "loai", "ngan_hang_nhan", "ma_nh",
          "ma_gd", "xac_nhan", "khoa_nguoi", "noi_dung", "la_vi"]
# rut_vi / nop_tm: khoản rút tiền ví về / nộp tiền mặt vào là tiền chủ hộ ĐÃ BÁO / ĐÃ GHI (không cộng lại) – chỉ gắn cho từng khoản.
# tu_chuyen: chủ hộ xác nhận khoản (hoặc tài khoản người chuyển) trùng họ tên là tài khoản của chính mình.
# thu_no: khách trả nợ mua chịu – doanh thu đã tính lúc bán chịu (nợ cũ chưa tính thì ghi vào ngày bán lúc khách trả) nên khoản tiền vào này
# không cộng lại. Chỉ gắn cho từng khoản, khi chủ hộ xác nhận đúng người nợ trả.
NHAN_HOP_LE = {"ca_nhan", "tien_hang", "rut_vi", "nop_tm", "tu_chuyen", "thu_no"}
NHAN_CHI_CHO_KHOAN = {"rut_vi", "nop_tm", "thu_no"}
GHEP_TU_CHUYEN_GIAY = 300  # tiền ra ở tài khoản này và tiền vào ở tài khoản kia cùng số, cách nhau ≤ 5 phút → tự chuyển
# Trạng thái demo mặc định (đặt lại khi bật bot lần đầu hoặc nhắn /batdau): chị Lan đã nối A + B, còn C để
# người trình diễn kết nối trực tiếp trên sân khấu; anh Tâm, cô Hoa đã nối đủ.
KET_NOI_MAC_DINH = {"lan": ("a", "b"), "tam": ("a", "b"), "hoa": ("a", "c")}
LOI_MAT_KET_NOI = {"da_thu_hoi": "đã bị thu hồi", "het_han": "đã hết hạn", "token_khong_hop_le": "không còn hiệu lực"}


def ngan_hang_cua_ho(ma_ho):
    """Các ngân hàng hộ có tài khoản (bản demo biết sẵn; ngoài đời khách tự chọn ngân hàng muốn nối)."""
    return list(TAI_KHOAN_NH.get(ma_ho, {}))


def chuan_hoa(nh, kq) -> pd.DataFrame:
    """Lịch sử giao dịch theo định dạng riêng của từng ngân hàng → khuôn chung:
    thoi_gian (giờ Việt Nam), so_tien (âm = tiền ra), ten_doi_ung, so_tk_doi_ung, nh_doi_ung, noi_dung, ma_gd,
    cua (số tài khoản định danh tiền đi qua; "" nếu không qua hoặc ngân hàng không có dịch vụ này)."""
    b = kq["giao_dich"]
    dd = kq.get("dinh_dang")
    if not len(b):
        return pd.DataFrame(columns=["thoi_gian", "so_tien", "ten_doi_ung", "so_tk_doi_ung", "nh_doi_ung", "noi_dung", "ma_gd", "cua"])
    if dd == "a-v1":
        out = pd.DataFrame(dict(thoi_gian=pd.to_datetime(b["thoi_gian"], format="%Y-%m-%dT%H:%M:%S"),
                                so_tien=b["so_tien"].astype("int64"), ten_doi_ung=b["ten_doi_ung"], so_tk_doi_ung=b["so_tk_doi_ung"],
                                nh_doi_ung=b["ngan_hang_doi_ung"], noi_dung=b["noi_dung"], ma_gd=b["ma_gd"],
                                cua=b["tk_dinh_danh"].fillna("") if "tk_dinh_danh" in b else ""))
    elif dd == "b-v2":
        st = b["so_tien"].astype("int64")
        out = pd.DataFrame(dict(thoi_gian=pd.to_datetime(b["ngay_gio"], format="%d/%m/%Y %H:%M:%S"),
                                so_tien=np.where(b["loai"] == "D", -st, st).astype("int64"), ten_doi_ung=b["doi_ung_ten"],
                                so_tk_doi_ung=b["doi_ung_so_tk"], nh_doi_ung=b["doi_ung_ngan_hang"], noi_dung=b["dien_giai"],
                                ma_gd=b["id"], cua=b["so_tk_ao"].fillna("") if "so_tk_ao" in b else ""))
    elif dd == "c-json":
        gio = pd.to_datetime(b["ts"].astype("int64"), unit="ms", utc=True).dt.tz_convert(TZ).dt.tz_localize(None)
        st = b["amount"].astype(float).round().astype("int64")
        out = pd.DataFrame(dict(thoi_gian=gio, so_tien=np.where(b["direction"] == "OUT", -st, st).astype("int64"),
                                ten_doi_ung=b["counterparty_name"], so_tk_doi_ung=b["counterparty_account"],
                                nh_doi_ung=b["counterparty_bank"], noi_dung=b["memo"], ma_gd=b["txn"],
                                cua=b["virtual_account"].fillna("") if "virtual_account" in b else ""))
    else:
        raise ValueError(f"định dạng lạ: {dd}")
    return out.reset_index(drop=True)


def _chuoi(x):
    """Cột chữ → danh sách chuỗi (ô trống, NaN → "")."""
    return [v if isinstance(v, str) else "" if v is None or v != v else str(v) for v in np.asarray(x, dtype=object)]


_RE_CTY = re.compile(r"\b(?:CONG TY|CTY|CTCP|TNHH|JSC|LTD|COMPANY|CORP)\b|^\s*$")
_RE_SAN = re.compile("|".join(ct.SAN_TMDT))
_RE_KHONG_SAN = re.compile("|".join(ct.KHONG_PHAI_SAN))


@lru_cache(maxsize=200_000)
def _la_san(ten, noi_dung):
    a, b = bo_dau_hoa(ten), bo_dau_hoa(noi_dung)
    # tên sàn nằm trong NỘI DUNG thì người chuyển phải là công ty (hoặc sao kê không ghi tên): khách ghi "mua vai shopee cho con" không phải sàn
    co = _RE_SAN.search(a) or (_RE_SAN.search(b) and _RE_CTY.search(a))
    return bool(co) and not _RE_KHONG_SAN.search(a + " | " + b)


@lru_cache(maxsize=200_000)
def _dau_hieu(noi_dung):
    """(hoàn tiền, giải ngân, ghi chú mã QR quầy, nộp tiền mặt, rút ví) của một nội dung chuyển khoản."""
    u, t = noi_dung.upper(), f" {bo_dau_hoa(noi_dung)} "
    return ("HOAN TIEN" in u, "GIAI NGAN" in u, GHI_CHU_QR in re.sub(r"\s+", " ", u), any(d in t for d in ct.DAU_HIEU_NOP_TIEN_MAT), ct.DAU_HIEU_RUT_VI in t)


def la_tien_san(ten, noi_dung) -> np.ndarray:
    """Khoản do sàn thương mại điện tử, app giao đồ ăn (có chức năng thanh toán) trả doanh thu: tên người chuyển hoặc nội dung có tên sàn,
    trừ ví điện tử của chính chủ hộ (SHOPEEPAY…). Nhận ra bằng quy tắc, không đoán."""
    return np.array([_la_san(x, y) for x, y in zip(_chuoi(ten), _chuoi(noi_dung))], dtype=bool)


@lru_cache(maxsize=200_000)
def _bo_dau_hoa(s):
    return bo_dau(s).upper()


def bo_dau_hoa(x):
    """Bỏ dấu, chữ hoa. Có nhớ đệm: mỗi câu hỏi phân loại lại cả năm giao dịch (hơn 30.000 dòng, nội dung lặp nhiều), không nhớ thì mất ~1 giây."""
    return _bo_dau_hoa(str(x))


@lru_cache(maxsize=100_000)
def ten_vi(ten_nguoi_chuyen):
    """Tên ví ("MoMo"…) nếu người chuyển là công ty ví điện tử (cau_hinh_thue.CONG_TY_VI), không thì ""."""
    t = bo_dau_hoa(ten_nguoi_chuyen or "")
    return next((vi for cty, vi in ct.CONG_TY_VI.items() if cty in t), "")


@lru_cache(maxsize=100_000)
def ten_khong_dau(ten) -> str:
    """Tên chủ tài khoản để so: bỏ dấu, chữ hoa, bỏ tiền tố "HỘ KINH DOANH" / "HKD" (Thông tư 25/2025/TT-NHNN: từ 01/03/2026 tài
    khoản của hộ mang tên "Hộ kinh doanh Nguyễn Văn A" theo giấy phép), bỏ dấu câu, gộp khoảng trắng."""
    t = re.sub(r"[^A-Z0-9 ]", " ", bo_dau_hoa(ten or ""))
    t = " ".join(t.split())
    for tien_to in ("HO KINH DOANH ", "HO KD ", "HKD "):
        if t.startswith(tien_to):
            t = t[len(tien_to):]
    return t


def la_nop_tien_mat(noi_dung) -> np.ndarray:
    """Khoản chủ hộ nộp tiền mặt vào tài khoản: nội dung có một trong DAU_HIEU_NOP_TIEN_MAT (đã bỏ dấu, chữ hoa)."""
    return np.array([_dau_hieu(x)[3] for x in _chuoi(noi_dung)], dtype=bool)


def la_rut_vi(noi_dung) -> np.ndarray:
    """Khoản chủ ví tự rút tiền ví về tài khoản: nội dung có DAU_HIEU_RUT_VI (đã bỏ dấu, chữ hoa)."""
    return np.array([_dau_hieu(x)[4] for x in _chuoi(noi_dung)], dtype=bool)


@lru_cache(maxsize=200_000)
def khoa_nguoi(so_tk, ten):
    """Khóa ẩn danh của người chuyển (để "nhớ người này"): băm số tài khoản, không có thì băm tên đầy đủ. Không lưu số thật."""
    goc = str(so_tk or "").strip() or ("ten:" + str(ten or "").strip().upper())
    return hashlib.sha256(("xm|" + goc).encode()).hexdigest()[:12]


def _ten_nh_nhan(vao):
    """Tên ngân hàng nhận: ngân hàng Open API (A/B/C) theo mã; dòng từ file sao kê chủ hộ gửi mang sẵn tên (cột ten_nh_nhan)."""
    ten = vao["ma_nh"].map(lambda m: ten_nh(m) if m in MA_NH else m)
    if "ten_nh_nhan" in vao:
        ten = vao["ten_nh_nhan"].where(vao["ten_nh_nhan"].notna() & (vao["ten_nh_nhan"] != ""), ten)
    return ten.to_numpy(dtype=object)


def ma_sao_ke(ten_nh_sk, so_tk):
    """Mã lưu một tài khoản sao kê: "sk_" + tên ngân hàng bỏ dấu + 4 số cuối tài khoản (không phải mã A/B/C của Open API)."""
    ten = re.sub(r"[^a-z0-9]+", "_", bo_dau_hoa(ten_nh_sk).lower()).strip("_")[:24] or "nh"
    return f"sk_{ten}_{(re.sub(r'[^0-9]', '', str(so_tk or '')) or 'x')[-4:]}"


def phan_loai(ma_ho, bang: pd.DataFrame, tk_cua_minh: set, ten_cua_minh: set, nhan=None) -> pd.DataFrame:
    """bang: giao dịch đã chuẩn hóa của MỌI tài khoản đã kết nối của một hộ (có cột stk, ma_nh). Trả bảng tiền vào theo khuôn bot.
    nhan: dict(khoan={ma_gd: 'ca_nhan'|'tien_hang'|'rut_vi'|'nop_tm'|'tu_chuyen'}, nguoi={khoa_nguoi: 'ca_nhan'|'tien_hang'|
    'tu_chuyen'}) – chủ hộ đã đánh dấu.
    Thứ tự ưu tiên: chủ hộ đánh dấu KHOẢN > rút tiền ví về / nộp tiền mặt (hỏi chủ hộ) > qua số phụ (tài khoản định danh) > ghi chú
    "TIEN HANG" của mã QR quầy > chủ hộ đánh dấu NGƯỜI (trừ khoản qua công ty ví) > quy tắc > mặc định là tiền hàng.
    Tự chuyển: chắc chắn khi số tài khoản người chuyển là tài khoản đã kết nối của chủ hộ, hoặc ghép được với khoản tiền ra cùng số
    tiền, trong 5 phút, đi ĐÚNG vào tài khoản nhận. Chỉ trùng HỌ TÊN (tài khoản chưa kết nối) → vẫn coi là tự chuyển (khả năng cao
    nhất) nhưng đánh dấu "trung_ten" để HỎI chủ hộ một lần (có thể là khách trùng tên) và nhớ câu trả lời theo tài khoản đó."""
    if not len(bang):
        return pd.DataFrame(columns=COT_GD)
    vao = bang[bang["so_tien"] > 0].copy()
    ra = bang[bang["so_tien"] < 0]
    nd = _chuoi(vao["noi_dung"])
    ten_doi = _chuoi(vao["ten_doi_ung"])
    dh = np.array([_dau_hieu(x) for x in nd], dtype=bool).reshape(-1, 5)
    loai = np.full(len(vao), "ban_hang", dtype=object)
    tk_minh = vao["so_tk_doi_ung"].isin(tk_cua_minh).to_numpy()
    ten_so = {ten_khong_dau(x) for x in ten_cua_minh}
    ten_minh = np.array([ten_khong_dau(x) in ten_so for x in ten_doi], dtype=bool)
    ghep_ok = np.zeros(len(vao), dtype=bool)
    if len(ra):  # ghép tiền ra ↔ tiền vào: cùng số tiền, khác tài khoản, cách nhau ≤ 5 phút, tiền ra đi ĐÚNG vào tài khoản nhận
        v = vao.reset_index()[["index", "thoi_gian", "so_tien", "stk"]]
        r = ra.assign(so_tien=-ra["so_tien"])[["thoi_gian", "so_tien", "stk", "so_tk_doi_ung"]]
        ghep = v.merge(r, on="so_tien", suffixes=("", "_ra"))
        dich = ghep["so_tk_doi_ung"].fillna("").astype(str)
        ghep = ghep[(ghep["stk"] != ghep["stk_ra"])
                    & ((ghep["thoi_gian"] - ghep["thoi_gian_ra"]).abs() <= pd.Timedelta(seconds=GHEP_TU_CHUYEN_GIAY))
                    & ((dich == ghep["stk"].astype(str)) | (dich == ""))]  # ngân hàng không ghi tài khoản đích → không kiểm được
        ghep_ok = vao.index.isin(ghep["index"])
    chi_ten = ten_minh & ~tk_minh & ~ghep_ok  # chỉ trùng họ tên: có thể là khách trùng tên → hỏi chủ hộ
    loai[tk_minh | ghep_ok | ten_minh] = "tu_chuyen"
    loai[dh[:, 0]] = "hoan_tien"
    loai[dh[:, 1]] = "giai_ngan"
    loai[la_tien_san(ten_doi, nd)] = "san_tmdt"  # vẫn là doanh thu; tách riêng vì sàn đã khấu trừ thuế thay
    vi = np.array([ten_vi(x) for x in ten_doi], dtype=object)
    la_vi = vi != ""  # tiền chuyển qua ví: tên người chuyển là công ty ví, không phải người bấm chuyển
    rut = dh[:, 4]
    nop = dh[:, 3] & ~rut
    # rút ví về / nộp tiền mặt mà sao kê ghi tên chủ hộ: vẫn phải hỏi (có thể đã báo / chưa báo), không coi là tự chuyển
    loai[(rut | nop) & (loai == "tu_chuyen") & ~tk_minh] = "ban_hang"
    # ---- tách bạch tiền hàng
    nhan = nhan or {}
    nk, nn = nhan.get("khoan") or {}, nhan.get("nguoi") or {}
    cua = vao["cua"].fillna("").astype(str).to_numpy(dtype=object) if "cua" in vao else np.full(len(vao), "", dtype=object)
    ma_gd = vao["ma_gd"].astype(str).to_numpy(dtype=object) if "ma_gd" in vao else np.full(len(vao), "", dtype=object)
    kn_ = np.array([khoa_nguoi(a, b) if str(a or "").strip() or str(b or "").strip() else khoa_nguoi("", f"khong ten {m}")
                    for a, b, m in zip(vao["so_tk_doi_ung"], vao["ten_doi_ung"], ma_gd)], dtype=object)  # không tên, không số TK: mỗi khoản
    # một khóa riêng, để "nhớ người này" không gắn nhãn cho mọi khoản không tên
    xac = np.where(loai == "ban_hang", "mac_dinh", "quy_tac").astype(object)
    co_ghi_chu = dh[:, 2]
    ban = loai == "ban_hang"
    for i in np.flatnonzero(ban):
        tag = nk.get(ma_gd[i])
        if tag is None and rut[i]:
            xac[i] = "rut_vi"  # tạm tính là tiền hàng cho tới khi chủ hộ trả lời (đã báo / chưa báo / tiền riêng)
            continue
        if tag is None and nop[i]:
            xac[i] = "nop_tm"  # nộp tiền mặt: tạm tính là tiền hàng cho tới khi chủ hộ trả lời (đã ghi / chưa ghi / tiền riêng)
            continue
        if tag is None and cua[i]:
            xac[i] = "qr_quay"
            continue
        if tag is None and co_ghi_chu[i]:
            xac[i] = "qr_ghi_chu"
            continue
        if tag is None and not la_vi[i]:  # qua ví: "người" là công ty ví → không áp nhãn nhớ người
            tag = nn.get(kn_[i])
        if tag == "ca_nhan":
            loai[i], xac[i] = "ca_nhan", "chu_ho"
        elif tag in ("rut_vi", "nop_tm", "tu_chuyen", "thu_no"):
            loai[i], xac[i] = tag, "chu_ho"
        elif tag == "tien_hang":
            xac[i] = "chu_ho"
    for i in np.flatnonzero((loai == "tu_chuyen") & chi_ten):  # chỉ trùng họ tên: chủ hộ đã trả lời chưa?
        tag = nk.get(ma_gd[i]) or nn.get(kn_[i])
        if tag == "tien_hang":  # khách trùng tên
            loai[i], xac[i] = "ban_hang", "chu_ho"
        elif tag == "ca_nhan":
            loai[i], xac[i] = "ca_nhan", "chu_ho"
        else:
            xac[i] = "chu_ho" if tag == "tu_chuyen" else "trung_ten"
    nguoi = vao["ten_doi_ung"].fillna("").astype(str).to_numpy(dtype=object)
    tc = loai == "tu_chuyen"  # tên đầy đủ của chính chủ hộ → che trước khi hiện hoặc gửi AI
    tt = tc & (xac == "trung_ten")
    nguoi[tc & ~tt] = [(che_ten(x) if "*" not in x else x) + " (TK cá nhân)" for x in nguoi[tc & ~tt]]
    nguoi[tt] = [(che_ten(x) if "*" not in x else x) + " (trùng tên chủ hộ)" for x in nguoi[tt]]
    lo = ~tc & np.array(["*" not in x for x in nguoi])  # tên đầy đủ khác (người nhà…) cũng che trước khi hiện / gửi AI
    nguoi[lo] = [che_ten(x) for x in nguoi[lo]]
    nguoi[la_vi] = ["Công ty ví " + x for x in vi[la_vi]]  # tên công ty, không phải tên người: không cần che
    out = pd.DataFrame(dict(ho=ma_ho, thoi_gian=vao["thoi_gian"].to_numpy(), so_tien=vao["so_tien"].astype("int64").to_numpy(),
                            nguoi_chuyen=nguoi, ngan_hang_gui=vao["nh_doi_ung"].to_numpy(dtype=object), loai=loai,
                            ngan_hang_nhan=_ten_nh_nhan(vao), ma_nh=vao["ma_nh"].to_numpy(dtype=object),
                            ma_gd=ma_gd, xac_nhan=xac, khoa_nguoi=kn_, noi_dung=vao["noi_dung"].fillna("").astype(str).to_numpy(dtype=object),
                            la_vi=la_vi))
    return out


def tham_so_uy_quyen(state, code_challenge):
    """Tham số đường dẫn ủy quyền theo Phụ lục 01 mục 3.1 (thứ tự cố định cho dễ đọc)."""
    return dict(response_type="code", client_id=CLIENT_ID, redirect_uri=REDIRECT_URI, scope=SCOPE, state=state,
                code_challenge=code_challenge, code_challenge_method="S256")


def duong_dan_uy_quyen(nh, state, code_challenge, goc=None):
    """Đường dẫn Xì Mi gửi khách: mở trang ủy quyền của ngân hàng `nh` (bản demo: app ngân hàng giả lập, ?nh= chọn ngân hàng)."""
    return f"{(goc or url_ngan_hang())}/?" + urlencode(dict(nh=nh, **tham_so_uy_quyen(state, code_challenge)))


def nhan_chuyen_ve(kho, dia_chi):
    """Bỏ một lá thư ngân hàng gửi về vào hộp chờ. Hòm thư của Xì Mi (hom_thu_xi_mi.py, chạy chung với bot) gọi hàm này khi
    trình duyệt của khách mở REDIRECT_URI?code=…&state=… (hoặc ?error=access_denied&state=…). Lịch nền của bot đọc hộp chờ vài
    giây một lần (KetNoiNganHang.kiem_tra_cho). Trả True nếu nhận (đúng địa chỉ, có state và code hoặc error)."""
    u = urlsplit(dia_chi or "")
    if f"{u.scheme}://{u.netloc}{u.path}" != REDIRECT_URI:
        return False
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    if not q.get("state") or not (q.get("code") or q.get("error")):
        return False
    with kho._sua() as d:
        hop = KetNoiNganHang._xm(d)["chuyen_ve"]
        hop.append(dict(state=q["state"][:200], code=(q.get("code") or "")[:200], loi=(q.get("error") or "")[:60],
                        luc=time.time()))
        del hop[:-50]
    return True


class KetNoiNganHang:
    """Kết nối của Xì Mi tới các ngân hàng. kho: MayChu (lưu token, yêu cầu đang chờ); api: OpenApiGiaLap."""

    def __init__(self, api, kho, dong_ho_epoch=None, ma_hoa=None):
        self.api = api
        self.kho = kho
        self.dong_ho_epoch = dong_ho_epoch or time.time
        self._su_kien = []  # (ma_ho, nh, ly_do) các kết nối vừa mất (bị thu hồi trong app, hết hạn) → kênh Zalo báo khách
        self._khoa_cho = threading.Lock()  # hai luồng nền cùng hỏi ngân hàng một yêu cầu → không nhận vé hai lần, không báo lỗi giả
        self.mh = ma_hoa or BoMaHoaVe(os.path.dirname(kho.duong_dan) if getattr(kho, "duong_dan", None) else None)

    # ---------- kho phía Xì Mi
    @staticmethod
    def _xm(d):
        x = d.setdefault("xi_mi", {})
        x.setdefault("ket_noi", {})
        x.setdefault("cho", {})
        x.setdefault("nhan", {})
        x.setdefault("het_han_cho_xoa", {})
        x.setdefault("chuyen_ve", [])
        x.setdefault("sao_ke", {})  # {ma_ho: {ma_sk: dict(ten, so_tk, chu_tk, ten_tep, luc, dong=[[giờ iso, số tiền, tên, nh, stk, nội dung, mã gd]])}}
        return x

    # ---------- nhãn chủ hộ đánh dấu (tách bạch tiền hàng)
    def doc_nhan(self, ma_ho, day_du=False):
        """{khoan: {ma_gd: nhãn}, nguoi: {khoa_nguoi: nhãn}}; day_du=True: giữ cả lúc đánh dấu, mô tả (cho danh sách giải trình)."""
        n = (((self.kho.doc().get("xi_mi") or {}).get("nhan") or {}).get(ma_ho) or {})
        if day_du:
            return dict(khoan=dict(n.get("khoan") or {}), nguoi=dict(n.get("nguoi") or {}))
        return dict(khoan={k: v["nhan"] for k, v in (n.get("khoan") or {}).items()},
                    nguoi={k: v["nhan"] for k, v in (n.get("nguoi") or {}).items()})

    def gan_nhan(self, ma_ho, nhan, ma_gd=None, khoa_nguoi_=None, mo_ta="", ma_nh=None):
        """Chủ hộ đánh dấu một khoản (ma_gd) hoặc cả một người chuyển (khoa_nguoi_) là 'ca_nhan' / 'tien_hang'. Ghi kèm lúc
        đánh dấu – dùng làm bằng chứng khi ghi sổ / giải trình."""
        if nhan not in NHAN_HOP_LE or not (ma_gd or khoa_nguoi_) or (nhan in NHAN_CHI_CHO_KHOAN and khoa_nguoi_):
            raise ValueError("nhãn không hợp lệ")
        with self.kho._sua() as d:
            n = self._xm(d)["nhan"].setdefault(ma_ho, {"khoan": {}, "nguoi": {}})
            ghi = dict(nhan=nhan, luc=self.dong_ho_epoch(), boi="chu_ho", mo_ta=mo_ta[:120])
            if ma_gd:
                n.setdefault("khoan", {})[str(ma_gd)] = dict(ghi, **({"ma_nh": ma_nh} if ma_nh else {}))
            if khoa_nguoi_:
                n.setdefault("nguoi", {})[str(khoa_nguoi_)] = ghi

    def bo_nhan(self, ma_ho, ma_gd=None, khoa_nguoi_=None):
        """Chủ hộ bỏ một nhãn đã gắn (khoản hoặc người – "quên người này"). Trả True nếu có nhãn để bỏ."""
        with self.kho._sua() as d:
            n = self._xm(d)["nhan"].setdefault(ma_ho, {"khoan": {}, "nguoi": {}})
            co = False
            if ma_gd is not None:
                co = n.setdefault("khoan", {}).pop(str(ma_gd), None) is not None or co
            if khoa_nguoi_ is not None:
                co = n.setdefault("nguoi", {}).pop(str(khoa_nguoi_), None) is not None or co
            return co

    def ket_noi(self, ma_ho):
        """{mã ngân hàng: dict(token, lam_moi, het_han_ve, het_han, ma_dong_y, luc, cach)} các kết nối Xì Mi đang giữ cho hộ
        (token = access_token, lam_moi = refresh_token, đã giải mã; het_han_ve = hạn access_token, het_han = hạn sự đồng ý).
        Vé không mở được (đổi khóa, mất tệp khóa) → coi như mất kết nối: xóa, báo khách kết nối lại."""
        tho = dict(((self.kho.doc().get("xi_mi") or {}).get("ket_noi") or {}).get(ma_ho) or {})
        out, hong = {}, []
        for nh, kn in tho.items():
            try:
                out[nh] = dict(kn, token=self.mh.mo(kn.get("token")),
                               lam_moi=self.mh.mo(kn["lam_moi"]) if kn.get("lam_moi") else None)
            except LoiKhoaVe:
                hong.append(nh)
        for nh in hong:
            self._bo(ma_ho, nh)
            self._su_kien.append((ma_ho, nh, "khong_mo_duoc_ve"))
        return out

    def chuyen_doi_ve(self):
        """Vé cũ lưu chữ thường (trước khi có mã hóa) → mã hóa lại. Trả số vé đã chuyển."""
        if not self.mh.co_ma_hoa:
            return 0
        so = 0
        with self.kho._sua() as d:
            for ds in self._xm(d)["ket_noi"].values():
                for kn in ds.values():
                    for k in ("token", "lam_moi"):
                        t = kn.get(k)
                        if t and not str(t).startswith("enc:"):
                            kn[k] = self.mh.khoa(t)
                            so += 1
        return so

    def da_ket_noi(self, ma_ho):
        e = self.dong_ho_epoch()
        kn = self.ket_noi(ma_ho)
        return [nh for nh in MA_NH if nh in kn and (kn[nh].get("het_han") or 0) > e]

    def mo_ta_ket_noi(self, ma_ho):
        """Danh sách để kể cho khách: [dict(nh, ten, het_han, con_ngay)] các ngân hàng đang kết nối."""
        e = self.dong_ho_epoch()
        kn = self.ket_noi(ma_ho)
        out = []
        for nh in self.da_ket_noi(ma_ho):
            hh = kn[nh]["het_han"]
            out.append(dict(nh=nh, ten=ten_nh(nh), het_han=hh, con_ngay=max(0, int((hh - e) // 86400))))
        return out

    def dang_cho(self, ma_ho=None):
        cho = ((self.kho.doc().get("xi_mi") or {}).get("cho") or {})
        return {k: v for k, v in cho.items() if ma_ho is None or v["ho"] == ma_ho}

    def _luu(self, ma_ho, nh, tok, ma_dong_y, cach, luc=None):
        with self.kho._sua() as d:
            x = self._xm(d)
            x["ket_noi"].setdefault(ma_ho, {})[nh] = dict(
                token=self.mh.khoa(tok["access_token"]),
                lam_moi=self.mh.khoa(tok["refresh_token"]) if tok.get("refresh_token") else None,
                het_han_ve=tok.get("het_han_ve"), het_han=tok["het_han"], ma_dong_y=ma_dong_y,
                luc=self.dong_ho_epoch() if luc is None else luc, cach=cach)
            (x["het_han_cho_xoa"].get(ma_ho) or {}).pop(nh, None)  # gia hạn kịp trong 30 ngày → giữ các khoản đã đánh dấu

    @staticmethod
    def _ve_ben(kn):
        """Vé dùng để thu hồi / hỏi trạng thái: refresh_token (sống tới hết sự đồng ý), không có thì access_token."""
        return kn.get("lam_moi") or kn["token"]

    def _ve(self, ma_ho, nh, kn, buoc_lam_moi=False):
        """access_token dùng được ngay: còn dưới 60 giây (hoặc ngân hàng vừa báo quá giờ) thì đổi refresh_token lấy cặp vé mới,
        lưu lại (mã hóa) và cập nhật `kn` tại chỗ. Lỗi của ngân hàng (thu hồi, hết hạn) ném lên cho nơi gọi xử lý."""
        het = kn.get("het_han_ve")
        if kn.get("lam_moi") and (buoc_lam_moi or (het and het - self.dong_ho_epoch() < 60)):
            tok = self.api.lam_moi_token(nh, kn["lam_moi"], BEN_THU_BA)
            self._luu(ma_ho, nh, tok, kn.get("ma_dong_y"), kn.get("cach"), luc=kn.get("luc"))
            kn.update(token=tok["access_token"], lam_moi=tok["refresh_token"], het_han_ve=tok["het_han_ve"])
        return kn["token"]

    # Ngân hàng đang nghẽn. nghen: người trình diễn giả lập bằng lệnh /nghen b. thieu: {hộ: [ngân hàng không đọc được ở lần đọc gần nhất]}.
    nghen, thieu = frozenset(), {}

    def dat_nghen(self, nh):
        """Bật / tắt giả lập một ngân hàng nghẽn. Trả True nếu đang nghẽn sau lệnh này."""
        self.nghen = self.nghen ^ {nh}
        return nh in self.nghen

    def _goi(self, ma_ho, nh, kn, ham):
        """Gọi một API đọc dữ liệu bằng access_token; ngân hàng báo vé quá giờ thì làm mới một lần rồi gọi lại."""
        if nh in self.nghen:
            raise LoiApi("ngan_hang_ban", f"{ten_nh(nh)} đang nghẽn (giả lập)", 503)
        try:
            return ham(self._ve(ma_ho, nh, kn))
        except LoiApi as e:
            if e.ma != "token_het_gio" or not kn.get("lam_moi"):
                raise
            return ham(self._ve(ma_ho, nh, kn, buoc_lam_moi=True))

    def _bo(self, ma_ho, nh):
        with self.kho._sua() as d:
            (self._xm(d)["ket_noi"].get(ma_ho) or {}).pop(nh, None)

    # ---------- kết nối (luồng chuyển hướng)
    def _bo_cho_cu(self, cho, ma_ho, nh, chat_id):
        """Yêu cầu mới thay yêu cầu cũ cùng ngân hàng (cùng hộ; máy chưa biết hộ thì cùng máy Zalo)."""
        for k in [k for k, v in cho.items() if v["nh"] == nh and (v["ho"] == ma_ho if ma_ho else v.get("chat_id") == chat_id)]:
            del cho[k]

    def bat_dau(self, ma_ho, nh, chat_id=None):
        """Kiểu chuyển hướng (Ngân hàng A): tạo đường dẫn kết nối ngân hàng `nh`: state (chuỗi ngẫu nhiên, nối kết quả ngân hàng
        trả về với đúng lần kết nối, chống giả mạo) + code_verifier (giữ kín ở Xì Mi, mã hóa khi lưu; chỉ đưa ngân hàng bản băm
        code_challenge). Đường dẫn cũ cùng ngân hàng chưa dùng → hết hiệu lực. ma_ho=None: máy Zalo chưa biết là hộ nào (lần đầu
        dùng Xì Mi) – Xì Mi nhận ra hộ từ tên chủ tài khoản ngân hàng trả về. Trả dict(url, han, state)."""
        e = self.dong_ho_epoch()
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        with self.kho._sua() as d:
            cho = self._xm(d)["cho"]
            self._bo_cho_cu(cho, ma_ho, nh, chat_id)
            cho[state] = dict(loai="chuyen_huong", ho=ma_ho, nh=nh, chat_id=chat_id, luc=e, han=e + HAN_DUONG_DAN_GIAY,
                              verifier=self.mh.khoa(verifier))
        return dict(url=duong_dan_uy_quyen(nh, state, ma_thach_thuc(verifier)), han=e + HAN_DUONG_DAN_GIAY, state=state)

    def bat_dau_otp(self, ma_ho, nh, so_tk, chat_id=None):
        """Kiểu OTP (Ngân hàng C): gửi ngân hàng số tài khoản khách nhắn → ngân hàng nhắn mã tới số điện thoại khách đăng ký ở
        ngân hàng. Trả dict(ma_yeu_cau, sdt_che, han). Không có tài khoản → LoiApi('khong_tim_thay_tk')."""
        kq = self.api.yeu_cau_otp(nh, CLIENT_ID, so_tk)
        with self.kho._sua() as d:
            cho = self._xm(d)["cho"]
            self._bo_cho_cu(cho, ma_ho, nh, chat_id)
            cho[kq["ma_yeu_cau"]] = dict(loai="otp", ho=ma_ho, nh=nh, chat_id=chat_id, luc=self.dong_ho_epoch(), han=kq["han"])
        return kq

    def cho_otp(self, chat_id):
        """Yêu cầu OTP đang chờ khách nhắn mã của máy Zalo này (mới nhất), không có → None."""
        ds = [(v["luc"], k, v) for k, v in self.dang_cho().items() if v.get("loai") == "otp" and v.get("chat_id") == chat_id]
        return dict(max(ds, key=lambda x: x[0])[2], ma_yeu_cau=max(ds, key=lambda x: x[0])[1]) if ds else None

    def xac_nhan_otp(self, chat_id, otp):
        """Khách nhắn mã OTP trên Zalo → gửi ngân hàng kiểm. Trả None (không có yêu cầu OTP nào đang chờ) hoặc sự kiện như
        kiem_tra_cho, ket_qua thêm: 'sai_otp' (kèm con_lai) | 'otp_khoa' | 'otp_het_han'."""
        v = self.cho_otp(chat_id)
        if not v:
            return None
        ev = dict(ho=v["ho"], nh=v["nh"], chat_id=chat_id, het_han=None, loai="otp")
        try:
            tok = self.api.xac_nhan_otp(v["nh"], v["ma_yeu_cau"], otp, CLIENT_ID)
        except LoiApi as e:
            if e.ma == "otp_sai":
                return dict(ev, ket_qua="sai_otp", con_lai=getattr(e, "con_lai", 0))
            self._bo_cho(v["ma_yeu_cau"])
            return dict(ev, ket_qua="otp_khoa" if e.ma == "otp_khoa" else "otp_het_han")
        self._bo_cho(v["ma_yeu_cau"])
        return self._hoan_tat(v, tok, "otp")

    def bat_dau_app(self, ma_ho, nh, sdt, chat_id=None):
        """Kiểu duyệt trên app (Ngân hàng B): gửi ngân hàng số điện thoại khách nhắn → app ngân hàng trên điện thoại khách hiện
        yêu cầu. Trả dict(ma_yeu_cau, so_khop, han, sdt_che): Xì Mi hiện SỐ KHỚP cho khách chọn trong app. Lịch nền hỏi kết
        quả (kiem_tra_cho). Số chưa đăng ký app ngân hàng → LoiApi('khong_co_tai_khoan')."""
        kq = self.api.yeu_cau_tren_app(nh, CLIENT_ID, sdt)
        with self.kho._sua() as d:
            cho = self._xm(d)["cho"]
            self._bo_cho_cu(cho, ma_ho, nh, chat_id)
            cho[kq["ma_yeu_cau"]] = dict(loai="tren_app", ho=ma_ho, nh=nh, chat_id=chat_id, luc=self.dong_ho_epoch(), han=kq["han"])
        return kq

    def _bo_cho(self, khoa):
        with self.kho._sua() as d:
            return self._xm(d)["cho"].pop(khoa, None)

    def huy_cho(self, chat_id=None, ma_ho=None):
        """Bỏ mọi yêu cầu kết nối đang chờ của máy Zalo / của hộ (khách chọn lại ngân hàng, lệnh tập dượt /moi)."""
        with self.kho._sua() as d:
            cho = self._xm(d)["cho"]
            for k in [k for k, v in cho.items() if (chat_id and v.get("chat_id") == chat_id) or (ma_ho and v["ho"] == ma_ho)]:
                del cho[k]

    @staticmethod
    def ho_theo_ten(ten):
        """Hộ (trong danh sách khách của Xì Mi) có tên chủ tài khoản trùng tên ngân hàng trả về, không có → None."""
        return next((ma for ma, h in list(lk.HO_LIEN_KET.items()) if ten == {ten_khong_dau(h["chu_tk"])}), None)

    def _kiem_chu(self, ma_ho, nh, tok):
        """Vừa có vé: đọc tên chủ tài khoản ngân hàng trả về. Máy Zalo đã biết hộ → tên phải trùng tên chủ hộ (không trùng, ví dụ
        đường dẫn bị chuyển cho người khác đăng nhập → thu hồi vé ngay, không đọc gì thêm). Máy chưa biết hộ (lần đầu dùng) → hộ
        là người đứng tên tài khoản vừa đồng ý. So sau khi bỏ dấu và bỏ tiền tố "Hộ kinh doanh" (tài khoản hộ kinh doanh đặt tên
        theo giấy phép, Thông tư 25/2025/TT-NHNN). Trả (kết quả 'ok' | 'sai_chu_tk' | 'khong_ro_ho', mã hộ)."""
        try:
            ten = {ten_khong_dau(tk.get("ten_chu_tk")) for tk in self.api.ds_tai_khoan(nh, tok["access_token"])}
        except LoiApi:
            ten = set()
        if ma_ho:
            kq, ho = ("ok" if ten and ten == {ten_khong_dau(lk.HO_LIEN_KET[ma_ho]["chu_tk"])} else "sai_chu_tk"), ma_ho
        else:
            ho = self.ho_theo_ten(ten) if ten else None
            kq = "ok" if ho else "khong_ro_ho"
        if kq != "ok":
            try:
                self.api.thu_hoi(nh, token=tok["refresh_token"], boi="ben_thu_ba")
            except LoiApi:
                pass
        return kq, ho

    def _doi_ma(self, ma_ho, nh, code, verifier):
        """Kiểu chuyển hướng: đổi mã ủy quyền lấy vé (PKCE). Trả token; lỗi của ngân hàng ném lên."""
        return self.api.cap_token(nh, code, verifier, BEN_THU_BA, REDIRECT_URI)

    def _hoan_tat(self, v, tok, cach):
        """Có vé của một lần kết nối (bất kể kiểu nào): kiểm chủ tài khoản, lưu vé (mã hóa), hủy vé cũ cùng ngân hàng nếu là gia
        hạn. Trả sự kiện dict(ho, nh, chat_id, ket_qua, het_han, loai, moi): moi=True khi máy Zalo vừa được nhận ra là của hộ."""
        ev = dict(ho=v["ho"], nh=v["nh"], chat_id=v.get("chat_id"), het_han=None, loai=v.get("loai") or "chuyen_huong",
                  moi=not v["ho"])
        kq, ho = self._kiem_chu(v["ho"], v["nh"], tok)
        if kq != "ok":
            return dict(ev, ket_qua=kq)
        ev["ho"] = ho
        cu = self.ket_noi(ho).get(v["nh"])  # gia hạn / kết nối lại: đang có vé cũ cùng ngân hàng
        self._luu(ho, v["nh"], tok, tok["ma_dong_y"], cach)
        if cu:  # có vé mới rồi mới hủy vé cũ ở ngân hàng: không để hai vé cùng sống, cũng không có lúc mất kết nối
            try:
                self.api.thu_hoi(v["nh"], token=self._ve_ben(cu), boi="ben_thu_ba")
            except LoiApi:
                pass
        return dict(ev, ket_qua="da_gia_han" if cu and not ev["moi"] else "da_ket_noi", het_han=tok["het_han"])

    def kiem_tra_cho(self):
        """Lịch nền của bot gọi mỗi vài giây: xử lý các lần ngân hàng chuyển khách về (hộp chờ của trang nhận chuyển hướng), hỏi
        ngân hàng các yêu cầu duyệt trên app đang chờ, bỏ đường dẫn / mã OTP quá hạn. Trả danh sách dict(ho, nh, chat_id,
        ket_qua, het_han, loai, moi) với ket_qua: 'da_ket_noi' | 'da_gia_han' | 'tu_choi' | 'het_han_duyet' (quá hạn chưa xong) |
        'sai_chu_tk' | 'khong_ro_ho' | 'sai_so_khop' (khách chọn sai số trong app) | 'loi'; loai: kiểu đồng ý; moi=True khi máy
        Zalo chưa biết hộ (lần đầu) – ho là hộ vừa nhận ra từ tên chủ tài khoản."""
        with self._khoa_cho:
            return self._kiem_tra_cho()

    def _kiem_tra_cho(self):
        with self.kho._sua() as d:
            x = self._xm(d)
            hop, x["chuyen_ve"] = list(x["chuyen_ve"]), []
        out, e = [], self.dong_ho_epoch()
        for cv in hop:
            v = self._bo_cho(cv["state"])  # state lạ (giả mạo, đã dùng, đường dẫn đã thay) → bỏ qua
            if not v or v.get("loai", "chuyen_huong") != "chuyen_huong":
                continue
            ev = dict(ho=v["ho"], nh=v["nh"], chat_id=v.get("chat_id"), het_han=None, loai="chuyen_huong", moi=not v["ho"])
            if cv.get("loi"):
                out.append(dict(ev, ket_qua="tu_choi"))
                continue
            if e > v["han"]:
                out.append(dict(ev, ket_qua="het_han_duyet"))
                continue
            try:
                tok = self._doi_ma(v["ho"], v["nh"], cv["code"], self.mh.mo(v["verifier"]))
            except (LoiApi, LoiKhoaVe):
                out.append(dict(ev, ket_qua="loi"))
                continue
            out.append(self._hoan_tat(v, tok, "khach_dong_y"))
        for khoa, v in list(self.dang_cho().items()):
            loai = v.get("loai") or "chuyen_huong"
            ev = dict(ho=v["ho"], nh=v["nh"], chat_id=v.get("chat_id"), het_han=None, loai=loai, moi=not v["ho"])
            if loai == "tren_app":  # duyệt trên app: hỏi ngân hàng khách đã duyệt chưa
                try:
                    kq = self.api.kiem_tra_yeu_cau_tren_app(v["nh"], khoa, CLIENT_ID)
                except LoiApi:
                    kq = dict(trang_thai="loi")
                if kq["trang_thai"] == "cho":
                    continue
                self._bo_cho(khoa)
                if kq["trang_thai"] == "da_duyet":
                    out.append(self._hoan_tat(v, kq, "tren_app"))
                elif kq["trang_thai"] != "thay_the":
                    out.append(dict(ev, ket_qua={"tu_choi": "tu_choi", "het_han": "het_han_duyet",
                                                 "huy_sai_so": "sai_so_khop"}.get(kq["trang_thai"], "loi")))
            elif e > v["han"] + (60 if loai == "otp" else 0):  # đường dẫn / mã OTP quá hạn mà khách chưa xong
                self._bo_cho(khoa)
                out.append(dict(ev, ket_qua="het_han_duyet"))
        return out

    def thu_hoi(self, ma_ho, nh, xoa_nhan=True):
        """Xì Mi tự thu hồi theo yêu cầu của khách (nhắn trên Zalo). Ngân hàng hủy token; Xì Mi xóa token của mình và các khoản
        đã đánh dấu thuộc ngân hàng đó (dữ liệu của ngân hàng khách không còn cho xem thì Xì Mi không giữ)."""
        kn = self.ket_noi(ma_ho).get(nh)
        if not kn:
            return False
        try:
            self.api.thu_hoi(nh, token=self._ve_ben(kn), boi="ben_thu_ba")
        except LoiApi:
            pass  # đã bị thu hồi từ trước: vẫn xóa phía mình
        self._bo(ma_ho, nh)
        if xoa_nhan:
            self.xoa_nhan_ngan_hang(ma_ho, nh)
        return True

    @staticmethod
    def _thuoc_nh(ma_gd, ghi, nh):
        if ghi.get("ma_nh"):
            return ghi["ma_nh"] == nh
        tien_to = nh.upper()[:2]  # mã giao dịch của ngân hàng bắt đầu bằng mã ngân hàng rồi tới chữ số
        return ma_gd.startswith(tien_to) and ma_gd[len(tien_to):len(tien_to) + 1].isdigit()

    def xoa_nhan_ngan_hang(self, ma_ho, nh):
        """Xóa các KHOẢN đã đánh dấu thuộc ngân hàng `nh`. Nhãn theo NGƯỜI chuyển (chủ hộ nói "người này là người nhà") giữ lại:
        đó là lời chủ hộ, không phải dữ liệu của ngân hàng. Trả số khoản đã xóa."""
        with self.kho._sua() as d:
            x = self._xm(d)
            k = ((x["nhan"].get(ma_ho) or {}).get("khoan") or {})
            bo = [m for m, ghi in k.items() if self._thuoc_nh(m, ghi, nh)]
            for m in bo:
                del k[m]
            (x["het_han_cho_xoa"].get(ma_ho) or {}).pop(nh, None)
            return len(bo)

    def don_het_han(self):
        """Quyền xem đã hết hạn quá NGAY_GIU_SAU_HET_HAN ngày mà chưa gia hạn → xóa các khoản đã đánh dấu của ngân hàng đó."""
        e = self.dong_ho_epoch()
        cho = ((self.kho.doc().get("xi_mi") or {}).get("het_han_cho_xoa") or {})
        xoa = [(h, nh) for h, ds in cho.items() for nh, luc in ds.items() if e - luc >= ct.NGAY_GIU_SAU_HET_HAN * 86400]
        for h, nh in xoa:
            self.xoa_nhan_ngan_hang(h, nh)
        return xoa

    def xoa_ho(self, ma_ho):
        """Chủ hộ ngừng dùng Xì Mi: thu hồi MỌI token ở ngân hàng, hủy yêu cầu đang chờ, xóa toàn bộ token, nhãn của hộ."""
        for nh in list(self.ket_noi(ma_ho)):
            self.thu_hoi(ma_ho, nh, xoa_nhan=False)
        with self.kho._sua() as d:
            x = self._xm(d)
            x["ket_noi"].pop(ma_ho, None)
            x["nhan"].pop(ma_ho, None)
            x["het_han_cho_xoa"].pop(ma_ho, None)
            x["sao_ke"].pop(ma_ho, None)  # file sao kê chủ hộ đã gửi
            for k in [k for k, v in x["cho"].items() if v["ho"] == ma_ho]:
                del x["cho"][k]

    def sap_het_han(self, so_ngay=7):
        """Kết nối còn hạn nhưng còn ≤ so_ngay ngày: [dict(ho, nh, het_han, con_giay, ma_dong_y)]."""
        e = self.dong_ho_epoch()
        tho = ((self.kho.doc().get("xi_mi") or {}).get("ket_noi") or {})
        return [dict(ho=h, nh=nh, het_han=kn["het_han"], con_giay=kn["het_han"] - e, ma_dong_y=kn.get("ma_dong_y"))
                for h, ds in tho.items() for nh, kn in ds.items() if 0 < kn.get("het_han", 0) - e <= so_ngay * 86400]

    def kiem_tra_thu_hoi(self):
        """Hỏi ngân hàng token còn hiệu lực không (khách có thể thu hồi trong app bất cứ lúc nào). Trả sự kiện mất kết nối."""
        out = []
        tat_ca = ((self.kho.doc().get("xi_mi") or {}).get("ket_noi") or {})
        for ma_ho in list(tat_ca):
            for nh, kn in self.ket_noi(ma_ho).items():
                try:
                    kq = self.api.kiem_tra_token(nh, self._ve_ben(kn), BEN_THU_BA)
                except LoiApi as e:
                    kq = dict(con_hieu_luc=False, ly_do=e.ma)
                if not kq["con_hieu_luc"]:
                    self._bo(ma_ho, nh)
                    if kq.get("ly_do") == "het_han":  # hết hạn (không phải khách thu hồi): giữ nhãn 30 ngày chờ gia hạn
                        with self.kho._sua() as d:
                            self._xm(d)["het_han_cho_xoa"].setdefault(ma_ho, {})[nh] = self.dong_ho_epoch()
                    else:  # khách thu hồi trong app ngân hàng → xóa luôn các khoản đã đánh dấu thuộc ngân hàng đó
                        self.xoa_nhan_ngan_hang(ma_ho, nh)
                    out.append(dict(ho=ma_ho, nh=nh, ly_do=kq.get("ly_do")))
        self.don_het_han()
        return out + self.lay_su_kien()

    def lay_su_kien(self):
        out = [dict(ho=h, nh=n, ly_do=l) for h, n, l in self._su_kien]
        self._su_kien = []
        return out

    def so_phu(self, ma_ho):
        """Tài khoản định danh "tiền hàng" ở từng ngân hàng đã kết nối (ngân hàng trả trong danh sách tài khoản):
        [dict(nh, ten, stk, so_phu)] – so_phu None nếu ngân hàng chưa có dịch vụ này."""
        out, kn = [], self.ket_noi(ma_ho)
        for nh in self.da_ket_noi(ma_ho):
            try:
                for tk in self._goi(ma_ho, nh, kn[nh], lambda t, nh=nh: self.api.ds_tai_khoan(nh, t)):
                    out.append(dict(nh=nh, ten=ten_nh(nh), stk=tk["stk"], so_phu=(tk.get("tk_dinh_danh") or [None])[0]))
            except LoiApi:
                continue
        return out

    # ---------- đọc + gom dữ liệu
    def giao_dich_ho(self, ma_ho, den):
        """Gom lịch sử giao dịch mọi ngân hàng hộ đã cho phép, tới thời điểm `den`. Trả (bảng tiền vào theo khuôn bot, báo cáo
        {ngân hàng: 'ok' | lý do lỗi})."""
        bao_cao, phan = {}, []
        tk_cua_minh, ten_cua_minh = set(), {ten_chu_tk(ma_ho)}  # tên ĐẦY ĐỦ (tên đã che dễ trùng tên khách)
        kn = self.ket_noi(ma_ho)
        for nh in self.da_ket_noi(ma_ho):
            try:
                ds = self._goi(ma_ho, nh, kn[nh], lambda t, nh=nh: self.api.ds_tai_khoan(nh, t))
                for tk in ds:
                    tk_cua_minh.add(tk["stk"])
                    ten_cua_minh.add(tk["ten_chu_tk"])
                    b = chuan_hoa(nh, self._goi(ma_ho, nh, kn[nh],
                                                lambda t, nh=nh, stk=tk["stk"]: self.api.lich_su_giao_dich(nh, t, stk, den)))
                    phan.append(b.assign(stk=tk["stk"], ma_nh=nh))
                bao_cao[nh] = "ok"
            except LoiApi as e:
                bao_cao[nh] = e.ma
                if e.ma in LOI_MAT_KET_NOI:
                    self._bo(ma_ho, nh)
                    self._su_kien.append((ma_ho, nh, e.ma))
            except (OSError, TimeoutError, ValueError) as e:  # mất mạng, quá giờ, dữ liệu trả về hỏng: coi như chưa đọc được, không làm sập câu trả lời
                bao_cao[nh] = "loi_ket_noi"
                print(f"Chưa đọc được {ten_nh(nh)}: {type(e).__name__}: {str(e)[:120]}", flush=True)
        self.thieu = {**self.thieu, ma_ho: [nh for nh, v in bao_cao.items() if v != "ok"]}
        for ma_sk, tk in self.sao_ke_cua(ma_ho).items():  # tài khoản chủ hộ gửi FILE SAO KÊ (ngân hàng chưa nối)
            b_sk = self.bang_sao_ke(ma_ho, ma_sk, tk, den)
            if len(b_sk):
                phan.append(b_sk)
                if tk.get("so_tk"):
                    tk_cua_minh.add(tk["so_tk"])
                bao_cao[ma_sk] = "sao_ke"
        if not phan:  # bảng rỗng nhưng đúng kiểu cột: các hàm lọc theo ngày, theo số tiền vẫn chạy
            return pd.DataFrame({c: pd.Series(dtype="int64" if c == "so_tien" else "datetime64[ns]" if c == "thoi_gian" else object) for c in COT_GD}), bao_cao
        bang = pd.concat(phan, ignore_index=True)
        return phan_loai(ma_ho, bang, tk_cua_minh, ten_cua_minh, self.doc_nhan(ma_ho)), bao_cao

    # ---------- file sao kê chủ hộ gửi (ngân hàng chưa nối): lưu như một "tài khoản" thêm, phân loại như mọi giao dịch
    def sao_ke_cua(self, ma_ho):
        return dict(((self.kho.doc().get("xi_mi") or {}).get("sao_ke") or {}).get(ma_ho) or {})

    @staticmethod
    def bang_sao_ke(ma_ho, ma_sk, tk, den=None) -> pd.DataFrame:
        """Các dòng sao kê đã lưu → khuôn chuan_hoa (+ stk, ma_nh, ten_nh_nhan) để phan_loai như giao dịch Open API."""
        dong = [d for d in tk.get("dong") or [] if den is None or d[0] <= den.isoformat(timespec="seconds")]
        if not dong:
            return pd.DataFrame()
        b = pd.DataFrame(dong, columns=["thoi_gian", "so_tien", "ten_doi_ung", "nh_doi_ung", "so_tk_doi_ung", "noi_dung", "ma_gd"])
        b["thoi_gian"] = pd.to_datetime(b["thoi_gian"])
        b["so_tien"] = b["so_tien"].astype("int64")
        return b.assign(cua="", stk=tk.get("so_tk") or ma_sk, ma_nh=ma_sk, ten_nh_nhan=tk.get("ten") or "Ngân hàng khác")

    @staticmethod
    def dong_luu(ma_sk, x, i):
        """Một giao dịch đọc từ file (sao_ke.doc_sao_ke) → dòng lưu. Mã giao dịch: số tham chiếu của ngân hàng nếu có, không thì
        dựng từ giờ + số tiền + thứ tự (để gửi lại cùng file không bị ghi trùng)."""
        t = x["thoi_gian"]
        ma = str(x.get("ma_gd") or "").strip() or f"{t:%Y%m%d%H%M%S}-{x['so_tien']}-{i}"
        return [t.isoformat(timespec="seconds"), int(x["so_tien"]), str(x.get("ten_doi_ung") or ""), str(x.get("nh_doi_ung") or ""),
                str(x.get("so_tk_doi_ung") or ""), str(x.get("noi_dung") or "")[:160], f"sk:{ma_sk}:{ma}"[:90]]

    def phan_loai_sao_ke(self, ma_ho, sk):
        """Xem trước (chưa lưu): phân loại các khoản tiền VÀO của file sao kê đúng như khi đã lưu → bảng khuôn bot."""
        ma_sk = ma_sao_ke(sk["ngan_hang"], sk["so_tk"])
        tk = dict(ten=sk["ngan_hang"] or "Ngân hàng khác", so_tk=sk["so_tk"],
                  dong=[self.dong_luu(ma_sk, x, i) for i, x in enumerate(sk["giao_dich"])])
        b = self.bang_sao_ke(ma_ho, ma_sk, tk)
        if not len(b):
            return pd.DataFrame(columns=COT_GD)
        ten = {ten_chu_tk(ma_ho)} | ({sk["chu_tk"]} if sk.get("chu_tk") else set())
        return phan_loai(ma_ho, b, {sk["so_tk"]} - {""}, ten, self.doc_nhan(ma_ho))

    def luu_sao_ke(self, ma_ho, sk, ten_tep=""):
        """Lưu (gộp) các giao dịch của một file sao kê. Dòng đã có (cùng mã) thì bỏ qua. Trả (mã sao kê, số dòng mới, số dòng trùng)."""
        ma_sk = ma_sao_ke(sk["ngan_hang"], sk["so_tk"])
        moi = [self.dong_luu(ma_sk, x, i) for i, x in enumerate(sk["giao_dich"])]
        with self.kho._sua() as d:
            tk = self._xm(d)["sao_ke"].setdefault(ma_ho, {}).setdefault(ma_sk, dict(ten=sk["ngan_hang"] or "Ngân hàng khác",
                                                                                   so_tk=sk["so_tk"], chu_tk=sk.get("chu_tk") or "", dong=[]))
            co = {r[6] for r in tk["dong"]}
            them = [r for r in moi if r[6] not in co]
            tk["dong"] = sorted(tk["dong"] + them, key=lambda r: r[0])
            tk.update(luc=self.dong_ho_epoch(), ten_tep=str(ten_tep)[:80], lo_cuoi=[r[6] for r in them])
        return ma_sk, len(them), len(moi) - len(them)

    def xoa_sao_ke(self, ma_ho, ma_sk=None, chi_lo_cuoi=False):
        """Xóa sao kê đã lưu: một tài khoản (ma_sk), hoặc tất cả; chi_lo_cuoi: chỉ các dòng của lần gửi gần nhất. Trả số dòng đã xóa."""
        bo = 0
        with self.kho._sua() as d:
            ds = self._xm(d)["sao_ke"].get(ma_ho) or {}
            for k in [k for k in ds if ma_sk is None or k == ma_sk]:
                if chi_lo_cuoi:
                    lo = set(ds[k].get("lo_cuoi") or [])
                    con = [r for r in ds[k]["dong"] if r[6] not in lo]
                    bo += len(ds[k]["dong"]) - len(con)
                    ds[k]["dong"], ds[k]["lo_cuoi"] = con, []
                    if not con:
                        del ds[k]
                else:
                    bo += len(ds[k]["dong"])
                    del ds[k]
        return bo

    def cat_sao_ke_tu(self, ma_ho, ma_sk, tu_ngay):
        """Ngân hàng của sao kê vừa nối qua Open API: bỏ các dòng sao kê từ ngày ngân hàng có dữ liệu trở đi (giữ phần cũ hơn).
        Trả số dòng đã bỏ."""
        with self.kho._sua() as d:
            tk = (self._xm(d)["sao_ke"].get(ma_ho) or {}).get(ma_sk)
            if not tk:
                return 0
            con = [r for r in tk["dong"] if r[0][:10] < tu_ngay]
            bo = len(tk["dong"]) - len(con)
            tk["dong"] = con
            if not con:
                del self._xm(d)["sao_ke"][ma_ho][ma_sk]
        return bo

    def giao_dich(self, cac_ho, den):
        """Bảng tiền vào gộp của nhiều hộ (đúng khuôn sinh_giao_dich cũ + ngan_hang_nhan, ma_nh)."""
        phan = [self.giao_dich_ho(h, den)[0] for h in cac_ho]
        phan = [p for p in phan if len(p)]
        if not phan:
            return pd.DataFrame({c: pd.Series(dtype="int64" if c == "so_tien" else ("datetime64[ns]" if c == "thoi_gian" else object))
                                 for c in COT_GD})
        g = pd.concat(phan, ignore_index=True)
        g["thoi_gian"] = pd.to_datetime(g["thoi_gian"])
        return g.sort_values(["ho", "thoi_gian"], kind="stable").reset_index(drop=True)

    # ---------- trạng thái demo
    def nap_mac_dinh(self, mac_dinh=None, lam_lai=False):
        """Đặt kết nối mẫu cho buổi demo (như thể khách đã duyệt trong app từ trước). lam_lai=True: thu hồi hết rồi đặt lại
        (lệnh /batdau). Không lam_lai: chỉ đặt cho hộ chưa có kết nối nào."""
        mac_dinh = KET_NOI_MAC_DINH if mac_dinh is None else mac_dinh
        self.chuyen_doi_ve()  # vé cũ lưu chữ thường từ bản trước → mã hóa lại
        with self.kho._sua() as d:  # dọn kết nối mang mã ngân hàng cũ (bản trước dùng demo/sen/lua) → đặt lại theo A/B/C
            for ds in self._xm(d)["ket_noi"].values():
                for k in [k for k in ds if k not in MA_NH]:
                    del ds[k]
        for ma_ho, ds_nh in mac_dinh.items():
            hien = self.ket_noi(ma_ho)
            if hien and not lam_lai:
                continue
            for nh in list(hien):
                self.thu_hoi(ma_ho, nh)
            with self.kho._sua() as d:
                cho = self._xm(d)["cho"]
                for k in [k for k, v in cho.items() if v["ho"] == ma_ho]:
                    del cho[k]
                if lam_lai:  # chạy lại kịch bản demo: xóa cả các khoản chủ hộ đã đánh dấu, file sao kê đã gửi
                    self._xm(d)["nhan"].pop(ma_ho, None)
                    self._xm(d)["sao_ke"].pop(ma_ho, None)
            for nh in ds_nh:
                tok = self.ket_noi_san(ma_ho, nh)
                self._luu(ma_ho, nh, tok, tok["ma_dong_y"], "mau_demo")

    def ket_noi_san(self, ma_ho, nh, sdt=None):
        """Chạy trọn luồng chuyển hướng KHÔNG qua giao diện, như thể khách (số `sdt`, mặc định số của hộ) đã đăng nhập ngân hàng
        và bấm Đồng ý: dùng để đặt kết nối mẫu cho buổi demo và trong kiểm thử. Trả token (chưa lưu)."""
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        kq = self.api.uy_quyen(nh, tham_so_uy_quyen(state, ma_thach_thuc(verifier)), sdt or lk.HO_LIEN_KET[ma_ho]["sdt"], True)
        q = {k: v[0] for k, v in parse_qs(urlsplit(kq["chuyen_ve"]).query).items()}
        assert q["state"] == state
        return self.api.cap_token(nh, q["code"], verifier, BEN_THU_BA, REDIRECT_URI)
