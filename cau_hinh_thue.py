"""CẤU HÌNH THUẾ HỘ KINH DOANH + GIỚI HẠN VẬN HÀNH – mọi con số luật định để MỘT chỗ, vì luật đổi liên tục
(năm 2026 ngưỡng miễn thuế đổi 500 triệu → 1 tỷ; Luật 33/2026/QH16 nâng ngưỡng được chọn cách tính lên 10 tỷ từ 2027).
Sửa ở đây, không sửa trong code nghiệp vụ.

Căn cứ (đã đối chiếu văn bản gốc ngày 25/12/2026):
- Nghị định 68/2026/NĐ-CP, sửa bởi Nghị định 141/2026/NĐ-CP (thay "500 triệu đồng" bằng "01 tỷ đồng", hiệu lực từ 1/1/2026):
  · Điều 3: doanh thu năm từ 1 tỷ trở xuống không chịu GTGT; trên 1 tỷ: GTGT = tỷ lệ % × doanh thu (TOÀN BỘ, không trừ 1 tỷ).
  · Điều 4: từ 1 tỷ trở xuống không nộp TNCN; trên 1 tỷ đến 3 tỷ: TNCN = thuế suất × (doanh thu − 1 tỷ) (khoản 3: "mức trừ 01 tỷ
    đồng") hoặc chọn theo thu nhập; trên 3 tỷ: bắt buộc theo thu nhập (khoản 5). Chọn cách theo thu nhập thì giữ 2 năm liền
    (khoản 5 điểm đ).
  · Điều 5: doanh thu tính lúc bán (giao hàng, xong dịch vụ), không phân biệt đã thu tiền chưa; trừ hàng bán bị trả lại.
  · Điều 8: từ 1 tỷ trở xuống thông báo doanh thu chậm nhất 31/01 năm sau; trên 1 tỷ khai theo quý, hạn ngày cuối tháng đầu quý
    sau (khoản 3); doanh thu năm GỒM cả doanh thu sàn TMĐT đã khấu trừ, nộp thay (khoản 1 điểm b).
  · Điều 11: sàn TMĐT có chức năng thanh toán khấu trừ, nộp thay theo Nghị định 117/2025/NĐ-CP (tỷ lệ: Điều 5 khoản 2 NĐ 117).
  · Điều 12: cả năm từ 1 tỷ trở xuống mà sàn đã khấu trừ → nộp thừa, bù trừ / hoàn (khoản 1); số đã khấu trừ, đã nộp lớn hơn số
    phải nộp → bù trừ / hoàn (khoản 3).
- Tỷ lệ %: GTGT theo Luật Thuế GTGT 48/2024/QH15 (NĐ 68 Điều 3 khoản 2), danh mục ngành tại Phụ lục 1 Thông tư 69/2025/TT-BTC;
  thuế suất TNCN theo khoản 3 Điều 7 Luật Thuế TNCN 109/2025/QH15 (cách theo thu nhập: 15% doanh thu đến 3 tỷ, 17% trên 3 tỷ đến
  50 tỷ, 20% trên 50 tỷ – khoản 2 Điều 7). (Thông tư 40/2021/TT-BTC đã hết hiệu lực từ 1/1/2026 – không dẫn nữa.)
- Luật 33/2026/QH16 (thông qua 20/11/2026): từ kỳ tính thuế 2027, hộ doanh thu trên 1 tỷ đến 10 tỷ được chọn cách tính.
- Nghị quyết 43/2026/QH16 + Nghị định 398/2026/NĐ-CP Điều 2: giảm 30% số thuế TNCN phải nộp từ kinh doanh, kỳ tính thuế 2026 và
  2027, hộ doanh thu năm không quá 10 tỷ, không phân biệt phương pháp tính thuế.
- Nghị quyết 204/2025/QH15 + Nghị định 174/2025/NĐ-CP (1/7/2025 – 31/12/2026): hộ tính GTGT theo tỷ lệ % được giảm 20% mức tỷ lệ
  khi XUẤT HÓA ĐƠN cho hàng hóa, dịch vụ thuộc diện giảm (hàng chịu thuế suất 10%, trừ viễn thông, tài chính, bất động sản, kim
  loại, khai khoáng, hàng chịu thuế tiêu thụ đặc biệt như bia, rượu, thuốc lá). Tới 25/12/2026 chưa có văn bản gia hạn sang 2027.
- Hạn rơi vào thứ Bảy, Chủ nhật, ngày nghỉ lễ → dời sang ngày làm việc tiếp theo (Bộ luật Dân sự 2015 Điều 148 khoản 5).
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


# Giảm tỷ lệ % tính GTGT theo năm (Nghị quyết 204/2025/QH15, Nghị định 174/2025/NĐ-CP) – chỉ khi xuất hóa đơn cho hàng hóa,
# dịch vụ thuộc diện giảm. Hết 31/12/2026; có gia hạn thì thêm năm vào đây.
GIAM_GTGT = {2026: 0.20}
GIAM_GTGT_CAN_CU = "Nghị quyết 204/2025/QH15, Nghị định 174/2025/NĐ-CP"


def ty_le_giam_gtgt(nam):
    return GIAM_GTGT.get(nam, 0.0)


# ---------------- ngày nghỉ lễ (để dời hạn thuế) ----------------
# Bộ luật Lao động 2019 Điều 112: Tết Dương lịch 1/1; Tết Âm lịch 5 ngày; Giỗ Tổ 10/3 âm lịch; 30/4; 1/5; Quốc khánh 2/9 + 1 ngày liền
# kề; trùng ngày nghỉ hằng tuần thì nghỉ bù ngày làm việc kế tiếp. Lịch nghỉ Tết và ngày liền kề 2/9 do Thủ tướng chốt từng năm: ở
# đây ước 5 ngày Tết từ 30 (29) tháng Chạp đến mùng 4, ngày liền kề 2/9 là 1/9. Năm nào lịch chính thức khác thì thêm vào
# NGAY_NGHI_THEM (ngày nghỉ thêm / hoán đổi) – không phải sửa code.
NGAY_NGHI_THEM = set()  # ví dụ {date(2027, 2, 10)}


def ngay_nghi_le(nam):
    """Tập các ngày nghỉ lễ, Tết (kể cả nghỉ bù) trong năm dương lịch `nam`."""
    from am_lich import am_sang_duong
    le = {date(nam, 1, 1), date(nam, 4, 30), date(nam, 5, 1), date(nam, 9, 1), date(nam, 9, 2)}
    tet = am_sang_duong(1, 1, nam)
    le |= {tet + timedelta(days=i) for i in range(-1, 4)}
    le.add(am_sang_duong(10, 3, nam))
    bu = set()
    for d in sorted(le):
        if d.weekday() >= 5:
            b = d + timedelta(days=1)
            while b.weekday() >= 5 or b in le or b in bu:
                b += timedelta(days=1)
            bu.add(b)
    return le | bu | {d for d in NGAY_NGHI_THEM if d.year == nam}


def ngay_lam_viec_tu(d):
    """Ngày làm việc đầu tiên từ ngày `d` trở đi (bỏ thứ Bảy, Chủ nhật, ngày nghỉ lễ)."""
    while d.weekday() >= 5 or d in ngay_nghi_le(d.year):
        d += timedelta(days=1)
    return d


def han_thong_bao_doanh_thu(nam):
    """Hạn thông báo doanh thu năm `nam` (hộ từ 1 tỷ trở xuống) và khai thuế quý 4: 31/01 năm sau (Nghị định 68 Điều 8); rơi vào
    ngày nghỉ thì dời sang ngày làm việc tiếp theo (năm 2026: 31/01/2027 là Chủ nhật → 01/02/2027)."""
    return ngay_lam_viec_tu(date(nam + 1, 1, 31))


def han_khai_quy(nam, quy):
    """Hạn khai thuế quý (hộ doanh thu năm trên 1 tỷ): ngày cuối tháng đầu của quý sau (Nghị định 68 Điều 8 khoản 3 điểm a); rơi
    vào ngày nghỉ thì dời sang ngày làm việc tiếp theo – quý 1 là 30/4, năm nào cũng nghỉ lễ nên luôn dời qua sau 1/5. Quý 4
    trùng hạn thông báo doanh thu năm (31/01 năm sau)."""
    if quy == 4:
        return han_thong_bao_doanh_thu(nam)
    thang = 3 * quy + 1
    d = (date(nam, thang + 1, 1) if thang < 12 else date(nam + 1, 1, 1)) - timedelta(days=1)
    return ngay_lam_viec_tu(d)


def thue_suat_theo_thu_nhap(doanh_thu):
    """Thuế suất TNCN khi tính theo thu nhập (doanh thu − chi phí): khoản 2 Điều 7 Luật Thuế TNCN 109/2025/QH15."""
    return 0.15 if doanh_thu <= 3 * TY else 0.17 if doanh_thu <= 50 * TY else 0.20


NGAY_NHAC_HAN_THUE = (7, 1)  # nhắc hạn báo doanh thu / khai quý khi còn 7 ngày và 1 ngày (mỗi mốc một lần)
SO_KHOAN_HOI_MOI_TOI = 2  # tin tổng kết tối hỏi kèm tối đa bấy nhiêu khoản chưa rõ trong ngày (lớn nhất trước), còn lại để sau


def nguong(nam):
    """Ngưỡng áp dụng cho năm `nam` (năm chưa có trong bảng → lấy năm gần nhất phía trước)."""
    ds = sorted(NGUONG_THEO_NAM)
    chon = max([n for n in ds if n <= nam] or [ds[0]])
    return dict(NGUONG_THEO_NAM[chon], nam_ap_dung=chon)


# Tỷ lệ % tính thuế trên doanh thu theo nhóm ngành (GTGT: Luật Thuế GTGT 48/2024/QH15; TNCN: khoản 3 Điều 7 Luật Thuế TNCN
# 109/2025/QH15). giam_gtgt: phần doanh thu được giảm 20% tỷ lệ GTGT năm 2026 khi xuất hóa đơn – "phan_lon" (dịch vụ ăn uống: được
# giảm, trừ phần bán bia, rượu, thuốc lá) hoặc "mot_phan" (chỉ hàng hóa, dịch vụ chịu thuế suất 10% không thuộc nhóm loại trừ).
TY_LE_NGANH = {
    "hang_hoa": dict(ten="phân phối, cung cấp hàng hóa", gtgt=0.01, tncn=0.005, giam_gtgt="mot_phan",
                     mo_ta_giam="hàng chịu thuế suất GTGT 10%"),
    "an_uong": dict(ten="sản xuất, vận tải, dịch vụ có gắn với hàng hóa (gồm dịch vụ ăn uống)", gtgt=0.03, tncn=0.015,
                    giam_gtgt="phan_lon", mo_ta_giam="dịch vụ ăn uống (trừ phần bán bia, rượu, thuốc lá)"),
    "dich_vu": dict(ten="dịch vụ, xây dựng không bao thầu nguyên vật liệu", gtgt=0.05, tncn=0.02, giam_gtgt="mot_phan",
                    mo_ta_giam="dịch vụ chịu thuế suất GTGT 10% (trừ viễn thông, tài chính, bất động sản…)"),
    "khac": dict(ten="hoạt động kinh doanh khác", gtgt=0.02, tncn=0.01, giam_gtgt="mot_phan",
                 mo_ta_giam="hàng hóa, dịch vụ chịu thuế suất GTGT 10%"),
}
# Ngành của các hộ mẫu (ngoài đời: chủ hộ khai khi đăng ký, Xì Mi hỏi một lần).
NGANH_HO = {"lan": "an_uong", "tam": "hang_hoa", "hoa": "hang_hoa"}
MOC_CANH_BAO = (0.8, 0.9, 1.0)  # báo khi doanh thu năm tới 80%, 90%, 100% ngưỡng miễn thuế (mỗi mốc một lần mỗi năm)

# Sàn thương mại điện tử có chức năng thanh toán (khấu trừ, nộp thuế thay). Nhận ra theo TÊN người chuyển hoặc NỘI DUNG
# (đã bỏ dấu, chữ hoa) để tách riêng: vẫn là doanh thu, nhưng thuế đã bị sàn khấu trừ. Ví ShopeePay KHÔNG phải sàn → loại trừ.
SAN_TMDT = ("SHOPEE", "LAZADA", "TIKTOK", "TIKI", "GRAB", "FOODY", "BEFOOD", "BE GROUP")  # app giao đồ ăn: GrabFood, ShopeeFood (Foody), beFood –
# cũng là nền tảng có chức năng thanh toán; tên người chuyển của Grab, be CHƯA kiểm bằng sao kê thật
KHONG_PHAI_SAN = ("SHOPEEPAY", "SHOPEE PAY", "VI SHOPEE", "GRABPAY", "GRAB PAY", "VI GRAB", "MOCA")  # ví (khách trả qua ví) KHÔNG phải sàn trả doanh thu:
# coi nhầm là sàn thì bot sẽ báo "sàn đã khấu trừ thuế thay" trong khi chưa ai khấu trừ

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

# ---------------- bản cập nhật 26/12/2026 (đổi bằng biến môi trường; bộ kiểm thử cũ tắt đi để kiểm bản tin dài) ----------------
def _bat(ten, mac_dinh):
    v = os.environ.get(ten)
    return mac_dinh if v in (None, "") else v == "1"


TIN_GON = _bat("XI_MI_TIN_GON", True)  # tin ngắn, chốt sổ, hỏi đáp trước khi nối ngân hàng… (them_26_12.py)
# Thông tư 64/2024, Phụ lục 01 mục 3: API xem thông tin "chỉ áp dụng với các truy vấn mà khách hàng chủ động thực hiện"; Điều 11 khoản 9: ngân
# hàng giới hạn truy vấn tự động. Mặc định bot KHÔNG tự đọc ngân hàng: tối chỉ nhắc "chốt sổ chưa", chủ hộ nhắn thì mới đọc.
DOC_NEN = _bat("XI_MI_DOC_NEN", False)
TEN_HKD = _bat("XI_MI_TEN_HKD", True)  # tài khoản mẫu đứng tên "HO KINH DOANH …" (Thông tư 25/2025, từ 1/3/2026)
GIA_THANG = int(os.environ.get("XI_MI_GIA_THANG") or 39_000)  # giá dự kiến, chưa kiểm với tiểu thương
LIEN_HE = os.environ.get("XI_MI_LIEN_HE") or "đội Xì Mi, sinh viên Trường Đại học Ngân hàng TP.HCM,"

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
