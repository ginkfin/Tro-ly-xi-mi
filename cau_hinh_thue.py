"""CẤU HÌNH THUẾ HỘ KINH DOANH + GIỚI HẠN VẬN HÀNH – mọi con số luật định để MỘT chỗ, vì luật đổi liên tục
(năm 2026 ngưỡng miễn thuế đổi 500 triệu → 1 tỷ; Luật 33/2026/QH16 nâng ngưỡng được chọn cách tính lên 10 tỷ từ 2027).
Sửa ở đây, không sửa trong code nghiệp vụ.

Căn cứ (đã đối chiếu tháng 12/2026; trước khi đưa lên slide nên mở văn bản gốc):
- Nghị định 68/2026/NĐ-CP, sửa bởi Nghị định 141/2026/NĐ-CP (hiệu lực từ 1/1/2026): doanh thu năm từ 1 tỷ trở xuống không
  nộp thuế GTGT, TNCN (vẫn thông báo doanh thu với cơ quan thuế); trên 1 tỷ: GTGT = tỷ lệ % × TOÀN BỘ doanh thu,
  TNCN = tỷ lệ % × (doanh thu − 1 tỷ) hoặc chọn 15% × (doanh thu − chi phí); trên 3 tỷ bắt buộc tính TNCN theo thu nhập.
- Luật 33/2026/QH16 (Quốc hội thông qua 20/11/2026): từ kỳ tính thuế 2027, hộ doanh thu đến 10 tỷ được chọn cách tính.
- Tỷ lệ % theo ngành: Phụ lục I Thông tư 40/2021/TT-BTC (các bài hướng dẫn 2026 vẫn dẫn bảng này).
- Nghị định 117/2025/NĐ-CP: sàn thương mại điện tử có chức năng thanh toán khấu trừ, nộp thuế thay. Doanh thu trên sàn VẪN tính
  vào ngưỡng 1 tỷ (ngưỡng cộng mọi kênh bán – khoản 1 Điều 3, 4 Nghị định 68/2026 đã sửa); phần sàn đã khấu trừ được trừ khi
  tính số phải nộp (khoản 3 Điều 11 Nghị định 68/2026); cả năm từ 1 tỷ trở xuống thì phần đó là nộp thừa, hộ xin hoàn.
- Nghị quyết 43/2026/QH16 (hiệu lực 24/8/2026) + Nghị định 398/2026/NĐ-CP (hiệu lực 29/10/2026): giảm 30% số thuế TNCN phải
  nộp từ kinh doanh, kỳ tính thuế 2026 và 2027, cho hộ / cá nhân kinh doanh có doanh thu năm không quá 10 tỷ, không phân biệt
  phương pháp tính thuế.
"""
import os
from datetime import date, timedelta

TY = 1_000_000_000

# Ngưỡng theo năm tính thuế. mien: từ mức này trở xuống không nộp GTGT, TNCN. tinh_theo_thu_nhap_tren: trên mức này TNCN bắt
# buộc tính theo thu nhập (doanh thu − chi phí) → Xì Mi chưa có chi phí nên không ước tính TNCN.
NGUONG_THEO_NAM = {
    2026: dict(mien=1 * TY, tinh_theo_thu_nhap_tren=3 * TY,
               can_cu="Nghị định 68/2026/NĐ-CP, sửa bởi Nghị định 141/2026/NĐ-CP"),
    2027: dict(mien=1 * TY, tinh_theo_thu_nhap_tren=10 * TY,
               can_cu="Luật 33/2026/QH16 (từ kỳ tính thuế 2027) và Nghị định 68/2026/NĐ-CP đã sửa"),
}


# Giảm thuế TNCN theo năm tính thuế (tỷ lệ giảm trên số thuế TNCN phải nộp) và mức doanh thu tối đa được giảm.
GIAM_TNCN = {2026: 0.30, 2027: 0.30}
GIAM_TNCN_DOANH_THU_TOI_DA = 10 * TY


def ty_le_giam_tncn(nam, doanh_thu):
    """0.3 nếu năm `nam` có chính sách giảm và doanh thu năm không quá 10 tỷ, không thì 0."""
    return GIAM_TNCN.get(nam, 0.0) if doanh_thu <= GIAM_TNCN_DOANH_THU_TOI_DA else 0.0


def han_thong_bao_doanh_thu(nam):
    """Hạn thông báo doanh thu năm `nam` (hộ từ 1 tỷ trở xuống) và khai thuế quý 4: 31/01 năm sau; rơi vào thứ Bảy, Chủ nhật thì
    dời sang ngày làm việc kế tiếp (năm 2026: 31/01/2027 là Chủ nhật → 01/02/2027). Chưa tính ngày nghỉ lễ."""
    d = date(nam + 1, 1, 31)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def han_khai_quy(nam, quy):
    """Hạn khai thuế quý (hộ doanh thu năm trên 1 tỷ, khai theo quý): ngày cuối tháng đầu của quý sau; thứ Bảy, Chủ nhật dời sang
    ngày làm việc kế tiếp. Quý 4 trùng hạn thông báo doanh thu năm (31/01 năm sau). Chưa tính ngày nghỉ lễ."""
    if quy == 4:
        return han_thong_bao_doanh_thu(nam)
    thang = 3 * quy + 1
    d = (date(nam, thang + 1, 1) if thang < 12 else date(nam + 1, 1, 1)) - timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


NGAY_NHAC_HAN_THUE = (7, 1)  # nhắc hạn báo doanh thu / khai quý khi còn 7 ngày và 1 ngày (mỗi mốc một lần)
SO_KHOAN_HOI_MOI_TOI = 2  # tin tổng kết tối hỏi kèm tối đa bấy nhiêu khoản chưa rõ trong ngày (lớn nhất trước), còn lại để sau


def nguong(nam):
    """Ngưỡng áp dụng cho năm `nam` (năm chưa có trong bảng → lấy năm gần nhất phía trước)."""
    ds = sorted(NGUONG_THEO_NAM)
    chon = max([n for n in ds if n <= nam] or [ds[0]])
    return dict(NGUONG_THEO_NAM[chon], nam_ap_dung=chon)


# Tỷ lệ % tính thuế trên doanh thu theo nhóm ngành (GTGT, TNCN).
TY_LE_NGANH = {
    "hang_hoa": dict(ten="phân phối, cung cấp hàng hóa", gtgt=0.01, tncn=0.005),
    "an_uong": dict(ten="sản xuất, vận tải, dịch vụ có gắn với hàng hóa (gồm dịch vụ ăn uống)", gtgt=0.03, tncn=0.015),
    "dich_vu": dict(ten="dịch vụ, xây dựng không bao thầu nguyên vật liệu", gtgt=0.05, tncn=0.02),
    "khac": dict(ten="hoạt động kinh doanh khác", gtgt=0.02, tncn=0.01),
}
# Ngành của các hộ mẫu (ngoài đời: chủ hộ khai khi đăng ký, Xì Mi hỏi một lần).
NGANH_HO = {"lan": "an_uong", "tam": "hang_hoa", "hoa": "hang_hoa"}
MOC_CANH_BAO = (0.8, 0.9, 1.0)  # báo khi doanh thu năm tới 80%, 90%, 100% ngưỡng miễn thuế (mỗi mốc một lần mỗi năm)

# Sàn thương mại điện tử có chức năng thanh toán (khấu trừ, nộp thuế thay). Nhận ra theo TÊN người chuyển hoặc NỘI DUNG
# (đã bỏ dấu, chữ hoa) để tách riêng: vẫn là doanh thu, nhưng thuế đã bị sàn khấu trừ. Ví ShopeePay KHÔNG phải sàn → loại trừ.
SAN_TMDT = ("SHOPEE", "LAZADA", "TIKTOK", "TIKI")
KHONG_PHAI_SAN = ("SHOPEEPAY", "SHOPEE PAY", "VI SHOPEE")

# Ví điện tử. Tiền chuyển QUA VÍ vào tài khoản ngân hàng mang TÊN CÔNG TY VÍ, không phải tên người bấm chuyển (khách, người
# nhà hay chính chủ hộ đều ra cùng một tên) → với khoản này Xì Mi không "nhớ người" được. Chỉ ghi tên đã kiểm bằng sao kê thật:
# MoMo – sao kê ACB 23/12/2026: "CTCP DICH VU DI DONG TRUC TUYEN". Ví khác (ShopeePay, ZaloPay…): thêm khi đã kiểm.
CONG_TY_VI = {"DICH VU DI DONG TRUC TUYEN": "MoMo"}
# Chủ ví tự rút tiền ví về tài khoản ngân hàng: nội dung có cụm này (sao kê ACB: "CK, RUT TIEN TU VI MOMO"). Đây là tiền đã nằm
# sẵn trong ví (chuyển túi này sang túi kia), không phải khách mới trả → Xì Mi không tự cộng, hỏi chủ hộ.
DAU_HIEU_RUT_VI = "RUT TIEN TU VI"
# Chủ hộ NỘP TIỀN MẶT vào tài khoản (tại quầy, máy nộp tiền): cùng kiểu với rút ví – tiền mặt đã bán từ trước, chủ hộ có thể đã
# ghi ("tiền mặt hôm nay …") → Xì Mi không tự cộng, hỏi chủ hộ. CHƯA kiểm bằng sao kê thật: các cụm dưới là cách ghi thường gặp,
# kiểm sao kê thật rồi thêm / bớt.
DAU_HIEU_NOP_TIEN_MAT = ("NOP TIEN MAT", "NOP TM", "NOPTM", "GUI TIEN MAT", "NOP TIEN TAI QUAY", "CASH DEPOSIT")

# ---------------- giới hạn vận hành (chi phí AI, tin chủ động) ----------------
# Mỗi máy Zalo tối đa bấy nhiêu câu hỏi CẦN AI mỗi ngày (lệnh quen xử lý bằng quy tắc không tính). Hết lượt → trả lời bằng
# chế độ cơ bản tới 0 giờ. Đổi bằng biến môi trường XI_MI_GIOI_HAN_AI (0 = không giới hạn, chỉ nên dùng khi tập dượt).
GIOI_HAN_AI_MOI_NGAY = int(os.environ.get("XI_MI_GIOI_HAN_AI") or 10)
NGAY_NHAC_HET_HAN = (7, 1)  # nhắc gia hạn quyền xem ngân hàng khi còn 7 ngày và 1 ngày
SO_NGAY_NHAC_CUOI_THANG = 3  # 3 ngày cuối tháng: nhắc các khoản chưa rõ nguồn (một lần mỗi tháng)
NGUONG_HOI_TOI_THIEU, NGUONG_HOI_TOI_DA = 50_000, 50_000_000  # chủ hộ tự đặt ngưỡng hỏi khoản chưa rõ trong khoảng này
# Quy định tin nhắn của Zalo OA (kênh triển khai thật): tin tư vấn miễn phí trong 48 giờ kể từ lần khách nhắn cuối; qua API
# chỉ gửi được trong 7 ngày. Quá 48 giờ: gộp báo tiền vào thành 1 tin/ngày; quá 7 ngày: dừng tin chủ động (cần tin mẫu trả phí).
GIO_MIEN_PHI_OA, NGAY_TOI_DA_OA = 48, 7
GIO_GUI_TIN_GOP = 18  # tin gộp tiền vào gửi từ 18 giờ
NGAY_GIU_SAU_HET_HAN = 30  # quyền xem hết hạn (không phải bị thu hồi): giữ các khoản đã đánh dấu 30 ngày chờ gia hạn rồi xóa
