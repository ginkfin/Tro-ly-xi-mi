"""TÁC TỬ AI CHỈ ĐỌC (AI agent): mô hình ngôn ngữ tự chọn và gọi các hàm nghiệp vụ, nhớ ngữ cảnh hội thoại,
tự diễn đạt câu trả lời theo cách nói của khách – không còn bó trong danh sách câu hỏi định sẵn.

Vẫn giữ ba nguyên tắc của đề án:
1. AI chỉ đọc dữ liệu: các hàm dưới đây chỉ đọc; không có hàm chuyển tiền. Việc "ghi" duy nhất là ghi tạm lời nhắc
   (khách phải xác nhận) và tạo phiếu hẹn/gọi lại – không phải giao dịch tiền.
2. Lệnh chuyển tiền, câu hỏi mật khẩu/OTP bị bộ lọc chặn TRƯỚC khi tới mô hình (tro_ly.py).
3. Con số lấy từ hàm: mô hình chỉ được chép con số có trong kết quả hàm (trường *_hien_thi); bước kiểm tra tự động dò MỌI
   con số trong câu trả lời, có số không rõ nguồn thì bỏ câu của AI và dùng câu mẫu cố định.
"""
import ast
import operator
import re
import uuid
from datetime import date, datetime, time as dtime, timedelta

import an_toan
import dich_vu as dv
import dong_tien as dtn
import nghiep_vu as nv
from du_lieu import HO_MAU, KHOAN_VAY
from may_chu_gia_lap import QUYEN_TUY_CHON

SO_BUOC_TOI_DA = 4  # số vòng gọi hàm tối đa cho 1 câu hỏi
NHO_TOI_DA = 6  # số lượt (khách + trợ lý) gần nhất mô hình được nhớ (3 cặp hỏi–đáp; ít lượt = ít token)
THU = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ nhật"]
KY_HOP_LE = ["hom_nay", "sang_nay", "chieu_nay", "hom_qua", "hom_kia", "tuan_nay", "tuan_truoc", "thang_nay",
             "thang_truoc", "nam_nay", "quy_nay", "quy_truoc", "nam_truoc"]
KY_DONG_TIEN = ["hom_nay", "hom_qua", "hom_kia", "tuan_nay", "tuan_truoc", "thang_nay", "thang_truoc"]

# Lời dặn CỐ ĐỊNH (giống nhau cho mọi khách, mọi lúc) → được lưu đệm cùng khai báo hàm. Phần thay đổi nằm trong BOI_CANH.
HD_TAC_TU = """Bạn là trợ lý AI của "Ngân hàng Demo" (ngân hàng giả định, dữ liệu giả lập), trò chuyện qua Zalo với chủ hộ kinh doanh nhỏ.
Xưng "em", gọi khách theo cách ghi trong phần BỐI CẢNH.

CÁCH LÀM VIỆC
- Hiểu câu hỏi theo cách nói đời thường, giọng miền Nam/chợ ("nhiêu", "vô chưa", "củ" = triệu, "xị" = trăm ngàn). Câu hỏi nối tiếp thì dựa vào các lượt trước.
- Cần dữ liệu thì GỌI HÀM; có thể gọi nhiều hàm để trả lời câu hỏi phức tạp (so sánh, ngày nào nhiều nhất, trung bình...). Các hàm không cần kết quả của nhau thì gọi cùng một lượt (khách đỡ phải chờ).
- Trả lời ngắn gọn 1–3 câu, thân thiện, dễ hiểu với người ít dùng công nghệ; in đậm con số chính bằng **...**.
- Khách hỏi chưa rõ thì hỏi lại một câu ngắn. Gặp câu xã giao thì đáp tự nhiên và gợi ý điều em giúp được.

NGUYÊN TẮC BẮT BUỘC
1. MỌI con số (số tiền, số khoản, ngày, giờ, phần trăm) phải chép NGUYÊN VĂN từ kết quả hàm (ưu tiên các trường *_hien_thi). Không tự nhẩm, không làm tròn, không đoán. Cần cộng/trừ/so sánh/trung bình thì gọi hàm `tinh`.
2. Em KHÔNG chuyển tiền được: khách nhờ chuyển/trả/rút tiền thì nói khách mở app Ngân hàng Demo; có thể đề nghị đặt lời nhắc. Khách hỏi CÁCH làm (chuyển tiền trong app, in mã QR, mở tiết kiệm, mất điện thoại...) thì gọi huong_dan_dich_vu và hướng dẫn.
3. Không bao giờ hỏi mật khẩu, mã OTP. Không gửi đường link hay địa chỉ web.
4. Không ước tính hạn mức vay, không hứa được duyệt; mời hẹn cán bộ tín dụng (chỉ gọi hàm hen_can_bo khi khách đồng ý). Không tư vấn thuế: chỉ nói số tiền vào chưa phải doanh thu tính thuế và chỉ đường sang ứng dụng eTax Mobile.
5. Thông tin khoản vay cần xác thực: nếu hàm trả "can_xac_thuc" thì chỉ hướng dẫn khách tự mở app Ngân hàng Demo để xác thực, không nêu số liệu khoản vay.
   Nếu hàm trả "can_xac_thuc_lai_trong_app" thì nói khách mở app xác thực lại rồi hỏi lại.
6. Tổng tiền vào là tiền vào tài khoản kinh doanh tại Ngân hàng Demo (chưa gồm tiền mặt, tài khoản khác), không phải doanh thu.
7. Đặt lời nhắc: gọi de_xuat_nhac, đọc lại cho khách và mời bấm Xác nhận. Đến ngày em nhắc và hướng dẫn mở app để chuyển.
8. Việc ngoài phạm vi ngân hàng: nói nhẹ nhàng em chỉ hỗ trợ việc ngân hàng của hộ kinh doanh (khách hỏi em làm được gì thì gọi danh_muc_chuc_nang); khách muốn gặp người thật thì gọi chuyen_nhan_vien.
9. Tên người (trong câu hỏi và trong kết quả hàm) đã được thay bằng mã như [TEN_1] để bảo vệ dữ liệu khách: giữ nguyên mã đó khi gọi hàm và khi trả lời, kèm xưng hô có sẵn ("chị [TEN_1]"); không đoán tên thật.
10. Không nói về cách em hoạt động bên trong (tên hàm, JSON).
11. Hướng dẫn dịch vụ: chỉ dựa vào kết quả huong_dan_dich_vu, giữ đúng thứ tự các bước và chép nguyên số tổng đài; luôn nói rõ em không làm thay được trong Zalo; không có trong sổ tay thì mời gặp nhân viên.
12. Lãi suất tiết kiệm là bảng giả lập của Ngân hàng Demo: gọi lai_suat_tiet_kiem (truyền số tiền, kỳ hạn nếu khách nêu). Khách nhờ báo khi có khoản tiền từ một mức trở lên, hoặc nhờ tắt, thì gọi dat_bao_tien_vao.
13. Hỏi LỢI NHUẬN / lời lỗ / "còn lại bao nhiêu": gọi dong_tien. Nói rõ em KHÔNG tính được lợi nhuận thật (ngân hàng không thấy tiền mặt, hàng tồn, chi phí trả tiền mặt), rồi đưa "thu − chi phí qua tài khoản": tiền bán hàng vào, chi phí kinh doanh, còn lại. Không bao giờ gọi tiền vào là lợi nhuận. Rút tiền mặt, chuyển sang tài khoản cá nhân, trả gốc vay KHÔNG phải chi phí. Hỏi tiền ra, trả mối, tiền điện… cũng gọi dong_tien (truyền loai_chi). Hỏi "doanh thu" thì nói rõ đó là tiền chuyển khoản, chưa gồm tiền mặt.
14. Hỏi một ngày cụ thể (vd "hôm 10/12") hoặc một tháng cụ thể ("tháng 10") thì gọi tong_ket với tham số ngay hoặc thang; không lấy số của hôm nay để trả lời. Hàm báo chua_co_du_lieu thì nói tài khoản chỉ có dữ liệu từ ngày đó.
15. SỔ NỢ KHÁCH (khách mua chịu, nợ chủ hộ): ghi thì gọi ghi_no, gạch khi khách trả thì gọi gach_no — cả hai chỉ ghi tạm, đọc lại và mời khách bấm xác nhận; xem ai còn nợ thì gọi xem_so_no. Đây không phải giao dịch tiền. "Tui nợ mối X" (chủ hộ nợ người khác) không phải sổ nợ khách: đề nghị đặt lời nhắc trả.
16. Khách quen, ai chuyển nhiều nhất: gọi khach_quen. Mùa Tết, giáp Tết vừa rồi, Tết còn mấy ngày: gọi mua_tet.
17. Lời nhắc và sổ nợ chỉ được GHI TẠM, khách bấm Xác nhận mới lưu: nói "em ghi tạm…, chị bấm Xác nhận nha", KHÔNG nói "em đã đặt nhắc", "em đã ghi nợ", "em đã gạch nợ". Không bao giờ nói em đã chuyển/thanh toán tiền. Câu nào khai đã làm một việc mà không gọi hàm tương ứng sẽ bị hệ thống bỏ.
18. Khách tự chọn quyền cho trợ lý trong app (sổ nợ khách, khoản vay, lời nhắc). Hàm trả "khach_chua_cho_phep" thì nói lịch sự em chưa được phép xem/ghi phần đó và chỉ cách bật lại trong app; không nêu số liệu, không đoán."""

BOI_CANH = """BỐI CẢNH: khách là chủ {nghe} ({mo_ta}); gọi khách là "{goi}". Quyền khách cho trợ lý: {quyen}.
Bây giờ là {gio_noi}, {thu} ngày {ngay_noi} (ngày ISO {ngay_iso}). Tình trạng xác thực: {xac_thuc}. Báo tiền vào: {bao_tien}."""

KHUNG = {"type": "object", "description": "Khung thời gian. 'lúc nãy' = x_phut_truoc 30; 'vừa rồi' không kèm số = x_phut_truoc 15.",
         "properties": {"kieu": {"type": "string", "enum": ["x_phut_truoc", "x_gio_truoc", "sang_nay", "chieu_nay", "toi_nay",
                                                            "hom_nay", "hom_qua", "hom_kia", "tu_gio"]},
                        "so_phut": {"type": "integer"}, "so_gio": {"type": "integer"},
                        "gio": {"type": "integer", "description": "với kieu tu_gio"}, "phut": {"type": "integer"}},
         "required": ["kieu"]}
NGAY = {"type": "object", "description": "Mốc ngày: thu (2=thứ Hai … 7=thứ Bảy, 8=Chủ nhật) | tuong_doi (mai=1, mốt=2) | "
                                         "duong (ngày/tháng dương lịch) | am (âm lịch: mùng 1, rằm=15, tháng Giêng=1, tháng Chạp=12)",
        "properties": {"kieu": {"type": "string", "enum": ["thu", "tuong_doi", "duong", "am"]}, "thu": {"type": "integer"},
                       "so_ngay": {"type": "integer"}, "ngay": {"type": "integer"}, "thang": {"type": "integer"}},
        "required": ["kieu"]}
RONG = {"type": "object", "properties": {}}

KHAI_BAO = [
    dict(name="tra_tien_vao", description="Tra các khoản tiền VÀO tài khoản kinh doanh trong một khung giờ (lọc theo số tiền nếu có): "
         "một khoản đã vào chưa, có ai chuyển chưa, mấy khoản gần nhất, khoản gần nhất là bao nhiêu.",
         parameters={"type": "object", "properties": {"so_tien": {"type": "integer", "description": "số tiền đồng, vd 150000"},
                                                      "khung": KHUNG}}),
    dict(name="tong_ket", description="Tổng tiền vào trong một kỳ, so với kỳ trước, giờ đông khách. Một ngày cụ thể: truyền ngay; "
         "một tháng cụ thể: truyền thang (khi đó bỏ qua ky).",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_HOP_LE},
                                                      "ngay": {"type": "string", "description": "YYYY-MM-DD, một ngày đã qua"},
                                                      "thang": {"type": "string", "description": "YYYY-MM, một tháng đã qua"}}}),
    dict(name="dong_tien", description="Thu − chi QUA TÀI KHOẢN trong một kỳ (tối đa 60 ngày gần nhất): tiền bán hàng vào, chi phí kinh "
         "doanh theo loại (nhập hàng/trả mối, mặt bằng, điện, nước, lãi vay), tiền ra không phải chi phí (rút tiền mặt, chuyển tài "
         "khoản cá nhân, trả gốc vay), còn lại. Dùng khi khách hỏi lời lỗ, lợi nhuận, chi bao nhiêu, trả mối bao nhiêu, tiền điện.",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_DONG_TIEN},
                                                      "ngay": {"type": "string", "description": "YYYY-MM-DD"},
                                                      "loai_chi": {"type": "string", "enum": ["nhap_hang", "mat_bang", "dien", "nuoc",
                                                                                              "lai_vay", "goc_vay", "rut_tien_mat",
                                                                                              "chuyen_ca_nhan"]}}}),
    dict(name="khach_quen", description="Khách chuyển khoản nhiều nhất trong kỳ, số khách quay lại, phần tiền từ khách quay lại.",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_HOP_LE}}}),
    dict(name="mua_tet", description="Giáp Tết vừa rồi (20 ngày trước mùng 1 của Tết gần nhất đã qua) tiền vào bao nhiêu so với ngày "
         "thường; Tết sắp tới ngày nào, còn mấy ngày. Dùng để chuẩn bị hàng, vốn cho Tết.", parameters=RONG),
    dict(name="xem_so_no", description="Sổ nợ khách: ai còn nợ chủ hộ bao nhiêu; gợi ý khoản tiền vào trùng số nợ (có thể là người đó trả).",
         parameters=RONG),
    dict(name="ghi_no", description="Ghi tạm một khoản khách nợ chủ hộ (mua chịu). Khách phải bấm xác nhận mới lưu.",
         parameters={"type": "object", "properties": {"ten": {"type": "string", "description": "cách gọi người nợ, vd 'chị Ba'"},
                                                      "so_tien": {"type": "integer"}, "ghi_chu": {"type": "string"}},
                     "required": ["ten", "so_tien"]}),
    dict(name="gach_no", description="Ghi tạm việc gạch nợ khi người nợ đã trả (bỏ so_tien = trả hết). Khách phải bấm xác nhận.",
         parameters={"type": "object", "properties": {"ten": {"type": "string"}, "so_tien": {"type": "integer"}},
                     "required": ["ten"]}),
    dict(name="thong_ke_tien_vao", description="Thống kê tiền vào trong khoảng ngày bất kỳ: theo từng ngày, thứ trong tuần, giờ "
         "hoặc tháng; ngày cao nhất/thấp nhất, trung bình mỗi ngày, khoản lớn nhất.",
         parameters={"type": "object", "properties": {
             "tu_ngay": {"type": "string", "description": "YYYY-MM-DD"}, "den_ngay": {"type": "string", "description": "YYYY-MM-DD"},
             "nhom_theo": {"type": "string", "enum": ["ngay", "thu_trong_tuan", "gio", "thang"]}},
             "required": ["tu_ngay", "den_ngay"]}),
    dict(name="thong_tin_vay", description="Khoản vay của chính khách: kỳ trả tới (ngày, gốc, lãi), dư nợ, lãi suất, phí khi trả trễ "
         "N ngày, phí trả trước hạn. Cần khách đã xác thực trong app.",
         parameters={"type": "object", "properties": {
             "hoi": {"type": "string", "enum": ["ky_tra_toi", "du_no", "tre_han", "tra_truoc_han", "lai_suat", "tat_ca"]},
             "so_ngay_tre": {"type": "integer"}}}),
    dict(name="tim_dieu_khoan", description="Tìm điều khoản trong hợp đồng mẫu và biểu phí công khai (phí chuyển khoản, rút tiền, "
         "trả trễ, trả trước hạn, ngày trả trùng Chủ nhật...). Trả lời phải dẫn mã điều khoản.",
         parameters={"type": "object", "properties": {"cau_hoi": {"type": "string"}}, "required": ["cau_hoi"]}),
    dict(name="giai_ngay", description="Quy đổi mốc ngày (thứ, ngày mai, dương lịch, âm lịch) ra ngày cụ thể.",
         parameters={"type": "object", "properties": {"ngay": NGAY}, "required": ["ngay"]}),
    dict(name="de_xuat_nhac", description="Ghi tạm một lời nhắc (khách phải bấm Xác nhận mới lưu). Không phải chuyển tiền.",
         parameters={"type": "object", "properties": {"ngay": NGAY, "viec": {"type": "string"},
                                                      "so_tien": {"type": "integer"}, "nguoi_nhan": {"type": "string"}},
                     "required": ["ngay", "viec"]}),
    dict(name="xem_nhac", description="Danh sách lời nhắc khách đã đặt.", parameters=RONG),
    dict(name="huy_nhac", description="Hủy lời nhắc vừa ghi tạm, hoặc lời nhắc mới nhất (chỉ khi khách yêu cầu hủy).", parameters=RONG),
    dict(name="thong_tin_nhom_ho", description="Giải thích nhóm hộ tương tự (học máy K-means) và vì sao em gợi ý tư vấn vốn.",
         parameters=RONG),
    dict(name="hen_can_bo", description="Tạo phiếu hẹn cán bộ tín dụng gọi tư vấn. CHỈ gọi khi khách đồng ý hoặc tự yêu cầu.",
         parameters=RONG),
    dict(name="chuyen_nhan_vien", description="Chuyển khách sang nhân viên thật (muốn gặp người thật, khiếu nại, tra soát, "
         "việc em không làm được). Ngoài giờ làm việc thì tạo phiếu hẹn gọi lại.",
         parameters={"type": "object", "properties": {"ly_do": {"type": "string"}}}),
    dict(name="tinh", description="Máy tính cộng, trừ, nhân, chia cho các con số đã có trong kết quả hàm (chênh lệch, trung bình, "
         "phần trăm). Ví dụ bieu_thuc: '3525000 - 4080000' hoặc '(3525000 - 4080000) / 4080000 * 100'.",
         parameters={"type": "object", "properties": {"bieu_thuc": {"type": "string"}}, "required": ["bieu_thuc"]}),
    dict(name="huong_dan_dich_vu", description="Sổ tay hướng dẫn những việc em KHÔNG làm thay được trong Zalo: in mã QR nhận tiền, "
         "loa báo tiền, khi khách đưa bill, tài khoản đúng tên hộ, chuyển tiền và trả hóa đơn trong app, nộp tiền mặt, mất điện thoại "
         "hoặc thẻ, chuyển nhầm hoặc bị lừa, quên mật khẩu hoặc đổi điện thoại, vay vốn, thấu chi, gửi tiết kiệm, mở tài khoản, "
         "giờ làm việc và tổng đài, hủy liên kết trợ lý. Trả về các bước để hướng dẫn khách.",
         parameters={"type": "object", "properties": {"cau_hoi": {"type": "string"}}, "required": ["cau_hoi"]}),
    dict(name="lai_suat_tiet_kiem", description="Bảng lãi suất tiết kiệm gửi trong app (giả lập); có số tiền và kỳ hạn thì tính "
         "tiền lãi cuối kỳ.",
         parameters={"type": "object", "properties": {"so_tien": {"type": "integer"}, "ky_han_thang": {"type": "integer"}}}),
    dict(name="dat_bao_tien_vao", description="Bật báo ngay khi có khoản tiền vào từ một mức trở lên (nguong, đồng), hoặc tắt "
         "(tat=true). Đây là cài đặt tin nhắn, không phải giao dịch. Chỉ gọi khi khách yêu cầu.",
         parameters={"type": "object", "properties": {"nguong": {"type": "integer"}, "tat": {"type": "boolean"}}}),
    dict(name="danh_muc_chuc_nang", description="Danh sách việc em làm được (khi khách hỏi em làm được gì, có chức năng gì).",
         parameters=RONG),
]


def _so(x):
    """Ép số nguyên ('150000', 150000.0, '150k', '3 triệu'); không được thì None."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return int(x)
    if isinstance(x, str):
        from y_dinh_du_phong import doc_so_tien
        from tri_thuc import bo_dau
        t = bo_dau(x).strip().replace(".", "")
        return int(t) if t.isdigit() else doc_so_tien(t)
    return None


def _moc(d, cac_so):
    if not isinstance(d, dict) or not isinstance(d.get("kieu"), str):
        return None
    d = dict(d)
    for k in cac_so:
        if d.get(k) is not None:
            d[k] = _so(d[k])
    return d


def _ngay_iso(s):
    s = str(s or "").strip()
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def _thang_iso(s):
    """'2026-10' / '10/2026' / '2026-10-01' → ngày đầu tháng; hỏng → None."""
    s = str(s or "").strip()
    for f in ("%Y-%m", "%m/%Y", "%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).date().replace(day=1)
        except ValueError:
            pass
    return None


def _ngay_khong_hop_le(gia_tri, loai="ngày"):
    return {"loi": f"{loai} '{str(gia_tri)[:20]}' không có trong lịch hoặc sai dạng (ngày: YYYY-MM-DD, tháng: YYYY-MM)",
            "huong_dan": "Nếu khách nói một ngày không có thật (vd 31/2) thì báo khách xem lại ngày; KHÔNG trả số của hôm nay."}


def hien_thi_so(v):
    """Số cho người đọc: 1.234.000 | 12,5 | -14."""
    if abs(v - round(v)) < 1e-9:
        return nv.so(round(v)) if v >= 0 else "-" + nv.so(-round(v))
    s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


_PHEP = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def tinh_an_toan(bieu_thuc):
    """Chỉ + - * / ( ) và số; không chạy mã."""
    bt = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", str(bieu_thuc))  # 3.525.000 -> 3525000
    bt = bt.replace(",", ".").replace("×", "*").replace("÷", "/")
    if len(bt) > 200:
        raise ValueError("biểu thức quá dài")

    def chay(n):
        if isinstance(n, ast.Expression):
            return chay(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _PHEP:
            return _PHEP[type(n.op)](chay(n.left), chay(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -chay(n.operand)
        raise ValueError("chỉ được + - * / và số")
    return chay(ast.parse(bt, mode="eval"))


class CongCu:
    """Thực thi các hàm mô hình gọi, trên dữ liệu của đúng một hộ, tại thời điểm `now`."""

    def __init__(self, tl, ma, now: datetime, tt: dict, bang: dict):
        self.tl, self.ma, self.now, self.tt, self.bang = tl, ma, now, tt, bang
        self.gd = tl.gd[tl.gd["ho"] == ma]
        self.nut = []
        self.can_xac_thuc = False
        self.q = tl.quyen(ma) if hasattr(tl, "quyen") else {k: True for k in QUYEN_TUY_CHON}

    def chay(self, ten, ts):
        """Chạy hàm mô hình chọn. Kết quả trả về ĐÃ CHE TÊN người (mã [TEN_n] của phiên) – đây là đúng phần dữ liệu gửi mô hình."""
        ts = an_toan.tra_lai_dinh_danh(dict(ts or {}), self.bang)
        f = getattr(self, "h_" + str(ten), None)
        if f is None:
            return {"loi": f"không có hàm {ten}"}
        try:
            kq = f(**ts)
        except TypeError:
            return {"loi": "sai tham số"}
        except Exception as e:  # noqa: BLE001 – báo lỗi cho mô hình, không làm hỏng cuộc trò chuyện
            return {"loi": f"{type(e).__name__}: {str(e)[:80]}"}
        return an_toan.an_ten_ket_qua(kq, self.bang)

    def _chan(self, muc):
        """Khách đã tắt quyền `muc` trong app → kết quả báo không được phép (không có số liệu nào)."""
        if self.q.get(muc, True):
            return None
        return dict(khach_chua_cho_phep=True, muc=QUYEN_TUY_CHON[muc],
                    huong_dan="Khách đã tắt quyền này trong app (Trợ lý trên Zalo → Quyền của trợ lý). Nói lịch sự em chưa được phép "
                              "xem/ghi phần này, chỉ cách bật lại; không nêu số liệu, không đoán.")

    # ---------- tiền vào
    def h_tra_tien_vao(self, so_tien=None, khung=None):
        so_tien = _so(so_tien)
        khung = _moc(khung, ("so_phut", "so_gio", "gio", "phut"))
        r = nv.tra_tien_vao(self.gd, self.now, so_tien, khung)
        return dict(khung=r["mo_ta"], so_tien_hoi=nv.tien(so_tien) if so_tien else None, so_khoan_khop=r["so_khop"],
                    tong_cac_khoan_khop_hien_thi=nv.tien(r["tong_khop"]),
                    cac_khoan_gan_nhat=[dict(luc=k["gio"], so_tien_hien_thi=nv.tien(k["so_tien"]), nguoi_chuyen_da_che=k["nguoi"])
                                        for k in r["cac_khoan"]],
                    khoan_gan_nhat_trong_tai_khoan=None if not r["gan_nhat"] else dict(
                        luc=r["gan_nhat"]["gio"], so_tien_hien_thi=nv.tien(r["gan_nhat"]["so_tien"])),
                    ghi_chu="Tra theo số tiền và giờ, không theo tên (khách có thể chuyển bằng tài khoản người nhà). "
                            "Nếu khách đưa bill mà chưa thấy tiền thì nhắc cẩn thận bill giả.")

    def _tang_2_bi_chan(self):
        return not self.tt.get("xac_thuc_30_ngay", True)

    def h_tong_ket(self, ky="hom_nay", ngay=None, thang=None):
        ky = ky if ky in KY_HOP_LE else "hom_nay"
        d = None
        if ngay not in (None, ""):  # có truyền ngày mà ngày hỏng (2026-02-31) → báo, KHÔNG lặng lẽ trả số hôm nay
            d = _ngay_iso(ngay)
            if not d:
                return _ngay_khong_hop_le(ngay)
            if d > self.now.date():
                return dict(chua_toi=True, ky=f"ngày {d.day}/{d.month}/{d.year}", ghi_chu="Ngày này chưa tới, chưa có tiền vào.")
            ky = "ngay"
        elif thang not in (None, ""):
            d = _thang_iso(thang)
            if not d:
                return _ngay_khong_hop_le(thang, "tháng")
            if d > self.now.date():
                return dict(chua_toi=True, ky=f"tháng {d.month}/{d.year}", ghi_chu="Tháng này chưa tới.")
            ky = "thang_cu_the"
        r = nv.tong_ket(self.gd, self.now, ky, d)
        if r.get("chua_co_du_lieu"):
            return dict(chua_co_du_lieu=True, ky=r["mo_ta"], du_lieu_tu=r["du_lieu_tu"])
        if r["chua_toi"]:
            return dict(chua_toi=True, ky=r["mo_ta"], bay_gio=f"{self.now.hour} giờ {self.now.minute:02d}")
        tang2 = r["tang"] == 2
        if tang2 and self._tang_2_bi_chan():
            return dict(can_xac_thuc_lai_trong_app=True, ly_do="Tổng tuần/tháng/năm chỉ hiện khi khách đã xác thực lại trong app trong 30 ngày.")
        f = nv.tien_lam_tron if tang2 else nv.tien
        out = dict(ky=r["mo_ta"], so_khoan=r["so_khoan"], tong_hien_thi=f(r["tong"]), so_sanh_voi=r["mo_ta_ss"],
                   tong_ky_so_sanh_hien_thi=f(r["tong_ss"]),
                   chenh_lech_phan_tram=r["chenh_pt"], so_khoan_noi_bo_da_loai_ra=r["so_khoan_loai_ra"],
                   ghi_chu="Không tính khoản có mã nội bộ (giải ngân, tự chuyển cùng ngân hàng, hoàn tiền)."
                           + (" Số đã làm tròn (thông tin tầng 2)." if tang2 else ""))
        if r["gio_dong"] is not None and not tang2:
            out["gio_dong_khach_nhat"] = f"{r['gio_dong']}–{r['gio_dong_den']} giờ"
        if r.get("du_lieu_tu"):
            out["tai_khoan_co_du_lieu_tu"] = r["du_lieu_tu"]
        return out

    # ---------- dòng tiền, khách quen, mùa Tết, sổ nợ
    def h_dong_tien(self, ky="thang_nay", ngay=None, loai_chi=None):
        ky = ky if ky in KY_DONG_TIEN else "thang_nay"
        d = None
        if ngay not in (None, ""):
            d = _ngay_iso(ngay)
            if not d:
                return _ngay_khong_hop_le(ngay)
            if d > self.now.date():
                return dict(chua_toi=True, ky=f"ngày {d.day}/{d.month}/{d.year}", ghi_chu="Ngày này chưa tới.")
            ky = "ngay"
        if ky in nv.TANG_2 and self._tang_2_bi_chan():
            return dict(can_xac_thuc_lai_trong_app=True, ly_do="Thu chi theo tuần/tháng chỉ hiện khi khách đã xác thực lại trong app trong 30 ngày.")
        return dtn.cong_khai(dtn.dong_tien(self.ma, self.tl.gd, self.now, ky, d, loai_chi))

    def h_khach_quen(self, ky="thang_nay"):
        ky = ky if ky in KY_HOP_LE else "thang_nay"
        if ky in nv.TANG_2 and self._tang_2_bi_chan():
            return dict(can_xac_thuc_lai_trong_app=True, ly_do="Số liệu theo tuần/tháng chỉ hiện khi khách đã xác thực lại trong app.")
        return dtn.khach_quen(self.gd, self.now, ky)

    def h_mua_tet(self):
        return dtn.mua_tet(self.gd, self.now)

    def h_xem_so_no(self):
        if self._chan("so_no"):
            return self._chan("so_no")
        return dtn.xem_no(self.tl.doc_so_no(self.ma, self.tt, self.now), self.gd, self.now)

    def h_ghi_no(self, ten="", so_tien=None, ghi_chu=None):
        if self._chan("so_no"):
            return self._chan("so_no")
        txt, nut, kq = self.tl._de_xuat_so_no("ghi_no", dict(ten=ten, so_tien=_so(so_tien), ghi_chu=ghi_chu), self.ma, self.now,
                                               self.tt, HO_MAU[self.ma]["goi"], HO_MAU[self.ma]["goi"].capitalize())
        if not nut:
            return {"loi": "thiếu tên hoặc số tiền không hợp lệ (phải từ 1.000 đến 1 tỷ đồng); hỏi lại khách", "goi_y_cau_hoi_lai": txt}
        self.nut = nut
        return dict(kq[0][2], da_ghi_tam=True, can_khach_bam_xac_nhan=True,
                    ghi_chu="Đọc lại tên, số tiền (và số nợ sau khi ghi nếu có); mời khách bấm xác nhận. Không phải giao dịch tiền.")

    def h_gach_no(self, ten="", so_tien=None):
        if self._chan("so_no"):
            return self._chan("so_no")
        txt, nut, kq = self.tl._de_xuat_so_no("gach_no", dict(ten=ten, so_tien=_so(so_tien)), self.ma, self.now,
                                               self.tt, HO_MAU[self.ma]["goi"], HO_MAU[self.ma]["goi"].capitalize())
        if not nut:
            con = [x["ten"] for x in self.tl.doc_so_no(self.ma, self.tt, self.now) if x["con_lai"] > 0]
            return dict(khong_tim_thay=ten, so_no_dang_co=con)
        self.nut = nut
        return dict(kq[0][2], da_ghi_tam=True, can_khach_bam_xac_nhan=True,
                    ghi_chu="Đọc lại: gạch bao nhiêu, còn nợ bao nhiêu; mời khách bấm xác nhận.")

    def h_thong_ke_tien_vao(self, tu_ngay, den_ngay, nhom_theo="ngay"):
        a, b = _ngay_iso(tu_ngay), _ngay_iso(den_ngay)
        if not a or not b:
            return {"loi": "ngày phải dạng YYYY-MM-DD"}
        a, b = min(a, b), max(a, b)
        b = min(b, self.now.date())
        a = max(a, b - timedelta(days=400), date(2025, 1, 1))
        if b < a:
            return {"loi": "khoảng ngày chưa có dữ liệu"}
        mot_ngay = a == b
        if not mot_ngay and self._tang_2_bi_chan():
            return dict(can_xac_thuc_lai_trong_app=True, ly_do="Số liệu nhiều ngày chỉ hiện khi khách đã xác thực lại trong app trong 30 ngày.")
        f = nv.tien if mot_ngay else nv.tien_lam_tron
        ban = self.gd[~self.gd["loai"].isin(nv.LOAI_NOI_BO)]
        ban = ban[(ban["thoi_gian"] >= datetime.combine(a, dtime(0))) & (ban["thoi_gian"] <= self.now)
                  & (ban["thoi_gian"] < datetime.combine(b + timedelta(days=1), dtime(0)))]
        ngay_ds = [a + timedelta(days=i) for i in range((b - a).days + 1)]
        theo_ngay = ban.groupby(ban["thoi_gian"].dt.date)["so_tien"].agg(["sum", "count"]).reindex(ngay_ds, fill_value=0)
        ten_ngay = lambda d: f"{THU[d.weekday()]} {d.day}/{d.month}"  # noqa: E731
        out = dict(tu=nv.ngay(a), den=nv.ngay(b), so_ngay=len(ngay_ds), so_khoan=int(theo_ngay["count"].sum()),
                   tong_hien_thi=f(int(theo_ngay["sum"].sum())),
                   trung_binh_moi_ngay_hien_thi=f(int(theo_ngay["sum"].mean())),
                   ghi_chu="Tiền vào tài khoản kinh doanh tại ngân hàng này, không phải doanh thu."
                           + ("" if mot_ngay else " Số đã làm tròn (thông tin tầng 2)."))
        if not mot_ngay:
            cao, thap = theo_ngay["sum"].idxmax(), theo_ngay["sum"].idxmin()
            out["ngay_cao_nhat"] = dict(ngay=ten_ngay(cao), tong_hien_thi=f(int(theo_ngay.loc[cao, "sum"])))
            out["ngay_thap_nhat"] = dict(ngay=ten_ngay(thap), tong_hien_thi=f(int(theo_ngay.loc[thap, "sum"])))
        if len(ban):
            lon = ban.loc[ban["so_tien"].idxmax()]
            out["khoan_lon_nhat"] = dict(luc=f"{ten_ngay(lon['thoi_gian'].date())} lúc {nv.gio(lon['thoi_gian'])}",
                                         so_tien_hien_thi=nv.tien(lon["so_tien"]))
        if nhom_theo == "thu_trong_tuan":
            tb = theo_ngay["sum"].groupby([d.weekday() for d in theo_ngay.index]).mean()
            out["trung_binh_theo_thu"] = [dict(thu=THU[i], trung_binh_hien_thi=f(int(v))) for i, v in tb.items()]
        elif nhom_theo == "gio":
            g = ban.groupby(ban["thoi_gian"].dt.hour)["so_tien"].agg(["sum", "count"])
            out["theo_gio"] = [dict(gio=f"{h}–{h + 1} giờ", so_khoan=int(r["count"]), tong_hien_thi=f(int(r["sum"])))
                               for h, r in g.iterrows()]
        elif nhom_theo == "thang":
            m = theo_ngay["sum"].groupby([(d.year, d.month) for d in theo_ngay.index]).sum()
            out["theo_thang"] = [dict(thang=f"{mm}/{yy}", tong_hien_thi=f(int(v))) for (yy, mm), v in m.items()]
        elif len(ngay_ds) <= 31:
            out["theo_ngay"] = [dict(ngay=ten_ngay(d), so_khoan=int(r["count"]), tong_hien_thi=f(int(r["sum"])))
                                for d, r in theo_ngay.iterrows()]
        return out

    # ---------- khoản vay (tầng 3)
    def h_thong_tin_vay(self, hoi="ky_tra_toi", so_ngay_tre=None):
        if self._chan("khoan_vay"):
            return self._chan("khoan_vay")
        if not KHOAN_VAY.get(self.ma):
            return dict(co_vay=False)
        het = self.tt.get("xac_thuc_app_den")
        if not (het and het > self.now):
            self.can_xac_thuc = True
            return dict(can_xac_thuc=True, huong_dan="Thông tin khoản vay là tầng 3: khách tự mở app Ngân hàng Demo, ngân hàng đã "
                        "gửi sẵn một thông báo chờ xác nhận; xác thực vân tay/khuôn mặt xong em trả lời. Không gửi link hay nút.")
        n = _so(so_ngay_tre)
        r = nv.thong_tin_vay(self.ma, self.now.date(), "tre_han", n)
        r2 = nv.thong_tin_vay(self.ma, self.now.date(), "tra_truoc_han")
        out = dict(so_hop_dong_da_che=r["so_hd"], du_no_goc_hien_thi=nv.tien(r["du_no"]), so_ky_con_lai=r["so_ky_con"],
                   lai_suat_hien_thi=f"{nv.pt(r['lai_suat'])}%/năm", dieu_khoan_lai_suat="Điều 4.1")
        k = r.get("ky_toi")
        if k:
            out["ky_tra_toi"] = dict(han=nv.ngay(k["han"]), con_ngay=k["con_ngay"], goc_hien_thi=nv.tien(k["goc"]),
                                     lai_hien_thi=nv.tien(k["lai"]), tong_phai_tra_hien_thi=nv.tien(k["tong"]),
                                     ghi_chu="Theo lịch trả nợ – Điều 4.1" + ("; ngày trả rơi vào Chủ nhật nên dời sang ngày làm việc kế tiếp, "
                                                                            "không tính lãi chậm trả – Điều 4.3" if k["doi_ngay"] else ""))
        t = r.get("tre")
        if t and (hoi in ("tre_han", "tat_ca") or n):
            out["neu_tra_tre"] = dict(so_ngay_tre=t["so_ngay"], la_vi_du_mac_dinh=t["mac_dinh"],
                                      lai_cham_tra_tren_goc_hien_thi=nv.tien(t["phat_goc"]),
                                      lai_cham_tra_tren_tien_lai_hien_thi=nv.tien(t["phat_lai"]),
                                      tong_tien_phat_hien_thi=nv.tien(t["tong_phat"]),
                                      anh_huong_nhom_no=t["anh_huong_cic"],
                                      dieu_khoan="Điều 6.2: lãi chậm trả trên gốc quá hạn = 150% lãi suất; Điều 6.3: trên tiền lãi chậm trả "
                                                 "10%/năm; Điều 6.4: trễ từ 10 ngày có thể bị chuyển nhóm nợ; Điều 7.2: đề nghị điều chỉnh "
                                                 "kỳ hạn trước ngày đến hạn (em có thể hẹn cán bộ tín dụng).")
        tr = r2.get("tra_truoc")
        if tr and hoi in ("tra_truoc_han", "tat_ca"):
            out["tra_truoc_han"] = dict(dang_o_thang_thu=tr["thang_thu"],
                                        phi_hien_thi="miễn phí" if tr["ty_le"] == 0 else f"{nv.pt(tr['ty_le'])}% số tiền trả trước",
                                        dieu_khoan="Biểu phí Mục 1, Hợp đồng Điều 5.1")
        return out

    # ---------- điều khoản, ngày, nhắc lịch
    def h_tim_dieu_khoan(self, cau_hoi=""):
        ds = self.tl.kho.tim(str(cau_hoi), k=3)
        return dict(dieu_khoan=[dict(ma=d["ma"], nguon=d["nguon"], tieu_de=d["tieu_de"], noi_dung=d["noi_dung"]) for d in ds]
                    or None, ghi_chu="Chỉ trả lời theo điều khoản tìm được, dẫn mã điều khoản; không có thì đề nghị chuyển nhân viên.")

    def h_giai_ngay(self, ngay=None):
        d, mo_ta = nv.giai_ngay(_moc(ngay, ("thu", "so_ngay", "ngay", "thang")), self.now.date())
        return {"loi": "chưa rõ ngày, hỏi lại khách"} if not d else dict(ngay=nv.ngay(d), mo_ta=mo_ta)

    def h_de_xuat_nhac(self, ngay=None, viec="", so_tien=None, nguoi_nhan=None):
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        d, mo_ta = nv.giai_ngay(_moc(ngay, ("thu", "so_ngay", "ngay", "thang")), self.now.date())
        if not d:
            return {"loi": "chưa rõ ngày nhắc, hỏi lại khách"}
        so_tien = _so(so_tien)
        nhac = dict(id=uuid.uuid4().hex[:8], ngay=d, mo_ta_ngay=mo_ta, so_tien=so_tien,
                    nguoi_nhan=str(nguoi_nhan) if nguoi_nhan else None, viec=str(viec or "việc đã hẹn"))
        self.tt["nhac_cho"] = nhac
        self.nut = [dict(id="xac_nhan_nhac", nhan="✅ Xác nhận"), dict(id="sua_nhac", nhan="✏️ Sửa"), dict(id="huy_nhac_cho", nhan="✖️ Hủy")]
        return dict(da_ghi_tam=True, viec=nhac["viec"], ngay=mo_ta, so_tien_hien_thi=nv.tien(so_tien) if so_tien else None,
                    nguoi_nhan=nhac["nguoi_nhan"], can_khach_bam_xac_nhan=True,
                    ghi_chu="Đọc lại việc, số tiền, người nhận, ngày; mời khách bấm Xác nhận. Đến ngày em nhắc và hướng dẫn mở app để chuyển.")

    def h_xem_nhac(self):
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        ds = [dict(ngay=n["mo_ta_ngay"], viec=n["viec"], so_tien_hien_thi=nv.tien(n["so_tien"]) if n.get("so_tien") else None)
              for n in sorted(self.tt["nhac"], key=lambda x: x["ngay"])]
        return dict(so_loi_nhac=len(ds), loi_nhac=ds, dang_cho_xac_nhan=bool(self.tt.get("nhac_cho")))

    def h_huy_nhac(self):
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        if self.tt.get("nhac_cho"):
            self.tt["nhac_cho"] = None
            return dict(da_huy="lời nhắc vừa ghi tạm")
        if self.tt["nhac"]:
            n = self.tt["nhac"].pop()
            return dict(da_huy=f"{n['viec']} – {n['mo_ta_ngay']}")
        return dict(da_huy=None, ghi_chu="khách chưa có lời nhắc nào")

    # ---------- gợi ý, hẹn, chuyển người
    def h_thong_tin_nhom_ho(self):
        txt, _ = self.tl._vi_sao(self.ma)
        return dict(giai_thich=txt, ghi_chu="Gợi ý chỉ để tham khảo, không dùng để chấm điểm tín dụng hay từ chối dịch vụ.")

    def h_hen_can_bo(self):
        return dict(da_tao_phieu=True, noi_dung=self.tl.hen_can_bo(self.ma, self.now, self.tt))

    def h_chuyen_nhan_vien(self, ly_do=""):
        txt, nut = self.tl.chuyen_nhan_vien(self.ma, self.now, self.tt, ngoai_pham_vi=False)
        self.nut += nut
        return dict(ket_qua=txt)

    # ---------- dịch vụ cho tiểu thương
    def h_huong_dan_dich_vu(self, cau_hoi=""):
        ds = dv.so_tay().tim(str(cau_hoi), k=2, nguong=0.15)
        if not ds:
            return dict(khong_co_trong_so_tay=True, tong_dai=dv.TONG_DAI_HIEN_THI,
                        ghi_chu="Không có hướng dẫn cho việc này: mời khách nhắn 'gặp nhân viên' hoặc gọi tổng đài.")
        return dict(chu_de=[dv.gon(d) for d in ds], tong_dai=dv.TONG_DAI_HIEN_THI, gio_lam_viec_tai_quay=dv.GIO_QUAY,
                    ghi_chu="Chỉ dùng chủ đề đúng với câu hỏi. " + dv.CHI_HUONG_DAN + " Không gửi link.")

    def h_lai_suat_tiet_kiem(self, so_tien=None, ky_han_thang=None):
        return dv.lai_suat(_so(so_tien), _so(ky_han_thang))

    def h_dat_bao_tien_vao(self, nguong=None, tat=False):
        r = self.tl.dat_bao_tien_vao(self.now, self.tt, _so(nguong), tat in (True, 1, "true", "True", "1"))
        return dict(r, ghi_chu="Báo trong khung 7–21 giờ; khách nhắn 'tắt báo tiền vào' để tắt. Mức thấp nhất "
                               + nv.tien(dv.NGUONG_BAO_TIEN_TOI_THIEU) + ".")

    def h_danh_muc_chuc_nang(self):
        return dict(cac_viec=[f"{ten}: {vd}" for _, ten, vd in dv.DANH_MUC],
                    ghi_chu="Em không chuyển tiền, không hỏi mật khẩu hay mã xác thực, không gửi link.")

    def h_tinh(self, bieu_thuc=""):
        v = tinh_an_toan(bieu_thuc)
        return dict(bieu_thuc=str(bieu_thuc), ket_qua_hien_thi=hien_thi_so(v),
                    ket_qua_lam_tron_hien_thi=hien_thi_so(round(v)) if abs(v) < 1000 else hien_thi_so(round(v, -3)))


def loi_dan(tl, ma, now: datetime, tt):
    h = HO_MAU[ma]
    het = tt.get("xac_thuc_app_den")
    xt = []
    xt.append("đã xác thực lại trong app trong 30 ngày (được xem tổng tuần/tháng/năm)" if tt.get("xac_thuc_30_ngay", True)
              else "CHƯA xác thực lại trong 30 ngày (không xem được tổng tuần/tháng/năm)")
    xt.append(f"đã xác thực khoản vay trong app, còn hiệu lực tới {het:%H:%M}" if het and het > now
              else "chưa xác thực khoản vay trong app")
    nguong = tt.get("nguong_bao_tien")
    q = tl.quyen(ma) if hasattr(tl, "quyen") else {}
    quyen = "; ".join(f"{ten}: {'bật' if q.get(k, True) else 'TẮT'}" for k, ten in QUYEN_TUY_CHON.items())
    boi_canh = BOI_CANH.format(quyen=quyen, nghe=h["nghe"].lower(), mo_ta=h["mo_ta"].lower(), goi=h["goi"],
                               gio_noi=f"{now.hour} giờ {now.minute:02d}", thu=THU[now.weekday()],
                               ngay_noi=f"{now.day}/{now.month}/{now.year}", ngay_iso=now.date().isoformat(), xac_thuc="; ".join(xt),
                               bao_tien=f"đang bật, báo khoản từ {nv.tien(nguong)}" if nguong else "đang tắt")
    return HD_TAC_TU, boi_canh  # (cố định – lưu đệm được, thay đổi theo khách/giờ)


def chay(tl, cau_da_che, bang, ma, now: datetime, tt):
    """Chạy tác tử cho 1 câu (đã che tên). Trả (câu trả lời, các lần gọi hàm, CongCu, lời dặn hệ thống)."""
    cc = CongCu(tl, ma, now, tt, bang)
    he_thong = loi_dan(tl, ma, now, tt)
    lich_su = [tuple(x) for x in (tt.get("lich_su_ai") or [])][-NHO_TOI_DA:] + [("user", cau_da_che)]
    txt, cac_lan = tl.ai.tro_chuyen_cong_cu(lich_su, he_thong, KHAI_BAO, cc.chay, so_buoc=SO_BUOC_TOI_DA)
    return txt, cac_lan, cc, he_thong
