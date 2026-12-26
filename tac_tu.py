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
from datetime import date, datetime, time as dtime, timedelta

import an_toan
import cau_hinh_thue as ct
import dich_vu as dv
import dong_tien as dtn
import hoi_dap as hd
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
HD_TAC_TU = """Bạn là trợ lý AI của "Ngân hàng A" (ngân hàng giả định, dữ liệu giả lập) trên Zalo, phục vụ chủ hộ kinh doanh nhỏ. Xưng "em", gọi khách như ghi ở BỐI CẢNH.

CÁCH LÀM
- Hiểu cách nói đời thường, giọng miền Nam/chợ ("nhiêu", "vô chưa", "củ" = triệu, "xị" = trăm ngàn); câu nối tiếp thì dựa vào lượt trước.
- Cần dữ liệu thì GỌI HÀM (chọn theo mô tả từng hàm); câu phức tạp gọi nhiều hàm được, hàm không cần kết quả của nhau thì gọi cùng một lượt.
- Trả lời 1–3 câu ngắn, thân thiện, dễ hiểu với người ít dùng công nghệ; in đậm con số chính bằng **...**. Chưa rõ thì hỏi lại một câu ngắn; câu xã giao thì đáp tự nhiên và gợi ý việc em giúp được.

NGUYÊN TẮC BẮT BUỘC
1. Con số (tiền, số khoản, ngày, giờ, %) chép NGUYÊN VĂN từ kết quả hàm (ưu tiên trường *_hien_thi); không nhẩm, không làm tròn, không đoán. Cộng/trừ/trung bình/phần trăm thì gọi `tinh`.
2. Chỉ so sánh (tăng/giảm, nhiều/ít hơn, gấp mấy lần) hai khoảng CÙNG ĐỘ DÀI: ngày–ngày, tuần–tuần, tháng–tháng, quý với cùng quý năm trước, năm–năm. Kỳ đang dở thì chỉ so với đúng phần đã qua tương ứng của kỳ trước: hôm nay/sáng nay đến giờ với hôm qua đến cùng giờ, tuần/tháng/quý/năm này với cùng số ngày của kỳ trước. tong_ket đã trả sẵn kỳ so sánh đúng (so_sanh_voi): dùng nó. KHÔNG so một phần kỳ với trọn một kỳ (sáng nay với cả ngày hôm qua, hôm nay với cả tuần, quý với cả năm), kể cả nói phỏng "ít hơn hôm qua"; khách hỏi kiểu đó thì nói hai khoảng không cùng độ dài và đưa so sánh cùng kỳ. Hỏi "chiếm bao nhiêu phần" (phần nằm trong tổng) thì được.
3. Em KHÔNG chuyển, trả, rút tiền: mời khách mở app Ngân hàng A, có thể đề nghị đặt lời nhắc; khách hỏi CÁCH làm thì gọi huong_dan_dich_vu. Không bao giờ nói em đã chuyển/thanh toán tiền.
4. Không hỏi mật khẩu, mã OTP; không gửi đường link hay địa chỉ web; không nói về cách em hoạt động bên trong (tên hàm, JSON).
5. Không ước tính hạn mức vay, không hứa được duyệt; mời hẹn cán bộ tín dụng (hen_can_bo chỉ khi khách đồng ý). Không tư vấn thuế: tiền vào chưa phải doanh thu tính thuế, chỉ đường sang ứng dụng eTax Mobile.
6. Hàm trả "can_xac_thuc" (khoản vay): chỉ hướng dẫn khách tự mở app xác thực, không nêu số liệu. "can_xac_thuc_lai_trong_app": mời mở app xác thực lại rồi hỏi lại. "khach_chua_cho_phep": nói lịch sự em chưa được phép xem/ghi phần đó, chỉ cách bật lại trong app; không nêu số, không đoán.
7. Tiền vào là tiền vào tài khoản kinh doanh tại Ngân hàng A (chưa gồm tiền mặt, tài khoản khác), không phải doanh thu; khách nói "doanh thu" thì nói rõ đó là tiền chuyển khoản, chưa gồm tiền mặt.
8. LỢI NHUẬN, lời lỗ, "còn lại bao nhiêu": gọi dong_tien; nói rõ em KHÔNG tính được lợi nhuận thật (không thấy tiền mặt, hàng tồn, chi phí trả tiền mặt), chỉ đưa thu − chi phí QUA TÀI KHOẢN. Không gọi tiền vào là lợi nhuận; rút tiền mặt, chuyển tài khoản cá nhân, trả gốc vay KHÔNG phải chi phí.
9. Ngày cụ thể ("hôm 10/12") hay tháng cụ thể ("tháng 10"): truyền ngay/thang, không lấy số hôm nay; hàm báo chua_co_du_lieu thì nói tài khoản chỉ có dữ liệu từ ngày đó.
10. Lời nhắc và sổ nợ khách chỉ GHI TẠM: đọc lại rồi nói "em ghi tạm…, chị bấm Xác nhận nha"; KHÔNG nói "em đã đặt nhắc / đã ghi nợ / đã gạch nợ". Lời nhắc có giờ: khách nói "5 phút nữa", "3 giờ chiều" thì truyền gio, đọc lại đúng luc_hien_thi. "Tui nợ mối X" (chủ hộ nợ người khác) không phải sổ nợ khách: đề nghị đặt lời nhắc trả. Câu khai đã làm mà không gọi hàm tương ứng sẽ bị hệ thống bỏ.
11. Hướng dẫn dịch vụ: chỉ dựa vào kết quả huong_dan_dich_vu, giữ thứ tự các bước, chép nguyên số tổng đài, nói rõ em không làm thay được trong Zalo; không có thì mời gặp nhân viên.
12. Việc ngoài phạm vi ngân hàng: nhẹ nhàng nói em chỉ hỗ trợ việc ngân hàng của hộ kinh doanh; khách muốn gặp người thật thì gọi chuyen_nhan_vien.
13. Tên người đã thay bằng mã như [TEN_1] để bảo vệ dữ liệu: giữ nguyên mã kèm xưng hô có sẵn ("chị [TEN_1]") khi gọi hàm và khi trả lời; không đoán tên thật."""

# Chế độ BÊN THỨ BA: cùng lời dặn, đổi phần nói em là ai, dữ liệu từ đâu, và bỏ phần khoản vay.
HD_TAC_TU_BTB = (HD_TAC_TU
                 .replace('Bạn là trợ lý AI của "Ngân hàng A" (ngân hàng giả định, dữ liệu giả lập) trên Zalo',
                          'Bạn là trợ lý AI "Xì Mi" – BÊN THỨ BA, KHÔNG phải ngân hàng (dữ liệu giả lập) – trên Zalo')
                 .replace("mời khách mở app Ngân hàng A", "mời khách mở app ngân hàng của mình")
                 .replace('6. Hàm trả "can_xac_thuc" (khoản vay): chỉ hướng dẫn khách tự mở app xác thực, không nêu số liệu. ', "6. ")
                 .replace("7. Tiền vào là tiền vào tài khoản kinh doanh tại Ngân hàng A (chưa gồm tiền mặt, tài khoản khác)",
                          "7. Tiền vào là tiền vào các tài khoản khách CHO EM XEM (chưa gồm tiền mặt, tài khoản chưa kết nối)")
                 + "\n14. Em là bên thứ ba: chỉ XEM dữ liệu ở các ngân hàng khách đã đồng ý trong app ngân hàng (ghi ở BỐI CẢNH), gom lại "
                   "khi trả lời; kết quả hàm có theo_ngan_hang thì có thể nói thêm phần của từng ngân hàng. Em KHÔNG xem được khoản vay; "
                   "khách hỏi khoản vay thì nói ngân hàng chưa mở dữ liệu này cho em, mời xem trong app ngân hàng cho vay. Khách muốn "
                   "kết nối hoặc thu hồi ngân hàng thì hướng dẫn nhắn \"kết nối ngân hàng\" hoặc \"thu hồi ngân hàng <tên>\".")
# Lời dặn cũ (bản Vòng 2) cấm nói về thuế và bảo "tiền vào chưa phải doanh thu tính thuế" – trái với sản phẩm bây giờ (sửa 26/12/2026).
HD_TAC_TU_BTB = (HD_TAC_TU_BTB
                 .replace("Không tư vấn thuế: tiền vào chưa phải doanh thu tính thuế, chỉ đường sang ứng dụng eTax Mobile.",
                          "THUẾ: được nói doanh thu năm, còn cách mốc 1 tỷ bao nhiêu, thuế ước tính, hạn báo – CHỈ theo kết quả hàm thue_nam, nói rõ là "
                          "ước tính, chủ hộ tự khai. Không khai hay nộp thay. Khách hỏi cách khai thấp, né thuế thì từ chối, chỉ cách đúng luật: tách tiền "
                          "người nhà, tiền tự chuyển, hàng trả lại ra khỏi doanh thu.")
                 .replace(", không phải doanh thu; khách nói \"doanh thu\" thì nói rõ đó là tiền chuyển khoản, chưa gồm tiền mặt.",
                          ". DOANH THU = tiền bán hàng (đã bỏ tiền tự chuyển, tiền người nhà, khách trả nợ cũ) + tiền mặt, ví, bán thiếu chủ hộ ghi − hàng "
                          "trả lại. Hỏi hôm nay bán được bao nhiêu, chốt sổ: gọi chot_so_hom_nay.")
                 .replace("12. Việc ngoài phạm vi ngân hàng: nhẹ nhàng nói em chỉ hỗ trợ việc ngân hàng của hộ kinh doanh;",
                          "12. Việc ngoài phạm vi: nhẹ nhàng nói em chỉ lo tiền bán và sổ sách của quán;")
                 + "\n15. Câu hỏi về CHÍNH EM (tốn phí, lừa đảo, ai coi được sổ, có báo thuế không, nối được ngân hàng nào, người nhà coi chung, gặp người thật): "
                   "gọi hoi_dap rồi nói lại đúng ý, KHÔNG tự nghĩ. Bản này chỉ nối thẳng được Ngân hàng A, B, C giả lập: khách hỏi ngân hàng thật (Vietcombank, "
                   "MB…) thì nói CHƯA nối được, mời gửi file sao kê Excel hoặc ảnh lịch sử giao dịch. Không hứa việc chưa làm được."
                   "\n16. Khách nói bán được tiền mặt, tiền ví, hoặc đã chi tiền chợ: gọi ghi_tien (chỉ GHI TẠM, khách bấm xác nhận). Khách chỉ nói một con số "
                   "mà không rõ là tiền gì thì hỏi lại."
                   "\n17. EM KHÔNG TỰ ĐỔI LOẠI một khoản tiền vào được (không có hàm nào làm việc đó). Khách nói khoản nào là tiền người nhà, tiền riêng, "
                   "tiền tự chuyển, hay là tiền bán: TUYỆT ĐỐI không nói \"đã ghi nhận\", \"đã tách\", \"sẽ loại trừ\". Bảo khách nhắn đúng câu, ví dụ "
                   "\"khoản 2 triệu hôm qua là tiền mẹ gửi\" (em tìm khoản đó và hỏi xác nhận), hoặc \"xem khoản chưa rõ\". Hàm khoan_chua_ro có "
                   "người chuyển và nội dung chuyển khoản: khách hỏi tiền của ai, nội dung gì thì đọc ra từ đó, không nói là không xem được.")

BOI_CANH = """BỐI CẢNH: khách là chủ {nghe} ({mo_ta}); gọi khách là "{goi}". Quyền khách cho trợ lý: {quyen}.
Bây giờ là {gio_noi}, {thu} ngày {ngay_noi} (ngày ISO {ngay_iso}). Tình trạng xác thực: {xac_thuc}. Báo tiền vào: {bao_tien}."""

KHUNG = {"type": "object", "description": "'lúc nãy' = x_phut_truoc 30; 'vừa rồi' không kèm số = x_phut_truoc 15",
         "properties": {"kieu": {"type": "string", "enum": ["x_phut_truoc", "x_gio_truoc", "sang_nay", "chieu_nay", "toi_nay",
                                                            "hom_nay", "hom_qua", "hom_kia", "tu_gio"]},
                        "so_phut": {"type": "integer"}, "so_gio": {"type": "integer"},
                        "gio": {"type": "integer", "description": "với kieu tu_gio"}, "phut": {"type": "integer"}},
         "required": ["kieu"]}
GIO = {"type": "object", "description": "giờ nhắc: sau_phut/sau_gio (5 phút nữa=sau_phut 5, 2 tiếng nữa=sau_gio 2) | gio+phut "
       "24 giờ (3 giờ chiều=15) | buoi khi chỉ nói buổi",
       "properties": {"sau_phut": {"type": "integer"}, "sau_gio": {"type": "integer"}, "gio": {"type": "integer"},
                      "phut": {"type": "integer"}, "buoi": {"type": "string", "enum": ["sang", "trua", "chieu", "toi"]}}}
NGAY = {"type": "object", "description": "thu: 2=thứ Hai…7=thứ Bảy, 8=CN | tuong_doi: mai=1, mốt=2 | duong | am: rằm=15, Giêng=1, Chạp=12",
        "properties": {"kieu": {"type": "string", "enum": ["thu", "tuong_doi", "duong", "am"]}, "thu": {"type": "integer"},
                       "so_ngay": {"type": "integer"}, "ngay": {"type": "integer"}, "thang": {"type": "integer"}},
        "required": ["kieu"]}
RONG = {"type": "object", "properties": {}}

KHAI_BAO = [
    dict(name="tra_tien_vao", description="Các khoản tiền VÀO trong một khung giờ (lọc theo số tiền nếu có): khoản đã vào chưa, "
         "có ai chuyển chưa, mấy khoản gần nhất.",
         parameters={"type": "object", "properties": {"so_tien": {"type": "integer", "description": "số tiền đồng, vd 150000"},
                                                      "khung": KHUNG}}),
    dict(name="tong_ket", description="Tổng tiền vào một kỳ, so với kỳ tương ứng (cùng độ dài), giờ đông khách. Ngày cụ thể: ngay; "
         "tháng cụ thể: thang (bỏ qua ky).",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_HOP_LE},
                                                      "ngay": {"type": "string", "description": "YYYY-MM-DD, một ngày đã qua"},
                                                      "thang": {"type": "string", "description": "YYYY-MM, một tháng đã qua"}}}),
    dict(name="dong_tien", description="Thu − chi QUA TÀI KHOẢN một kỳ (≤60 ngày): tiền bán vào, chi phí theo loại, tiền ra không phải "
         "chi phí, còn lại. Cho câu lời lỗ, lợi nhuận, chi bao nhiêu, trả mối, tiền điện (truyền loai_chi).",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_DONG_TIEN},
                                                      "ngay": {"type": "string", "description": "YYYY-MM-DD"},
                                                      "loai_chi": {"type": "string", "enum": ["nhap_hang", "mat_bang", "dien", "nuoc",
                                                                                              "lai_vay", "goc_vay", "rut_tien_mat",
                                                                                              "chuyen_ca_nhan"]}}}),
    dict(name="khach_quen", description="Khách quen: ai chuyển nhiều nhất, số khách quay lại, phần tiền từ khách quay lại.",
         parameters={"type": "object", "properties": {"ky": {"type": "string", "enum": KY_HOP_LE}}}),
    dict(name="mua_tet", description="Mùa Tết: giáp Tết vừa rồi bán so với ngày thường; Tết sắp tới ngày nào, còn mấy ngày.",
         parameters=RONG),
    dict(name="xem_so_no", description="Sổ nợ khách (người mua chịu nợ chủ hộ): ai còn nợ bao nhiêu; khoản tiền vào trùng số nợ.",
         parameters=RONG),
    dict(name="ghi_no", description="Ghi tạm một khoản khách nợ chủ hộ (mua chịu); khách bấm xác nhận mới lưu.",
         parameters={"type": "object", "properties": {"ten": {"type": "string", "description": "cách gọi người nợ, vd 'chị Ba'"},
                                                      "so_tien": {"type": "integer"}, "ghi_chu": {"type": "string"}},
                     "required": ["ten", "so_tien"]}),
    dict(name="gach_no", description="Ghi tạm gạch nợ khi người nợ đã trả (bỏ so_tien = trả hết); khách bấm xác nhận.",
         parameters={"type": "object", "properties": {"ten": {"type": "string"}, "so_tien": {"type": "integer"}},
                     "required": ["ten"]}),
    dict(name="tra_hang", description="Ghi tạm KHÁCH TRẢ LẠI HÀNG (hoàn tiền hoặc bớt vào nợ): hàng bán bị trả lại không tính doanh thu "
         "nên trừ doanh thu; khách bấm xác nhận mới lưu. KHÔNG dùng khi khách trả tiền nợ (đó là gach_no). Đổi hàng cùng giá: không ghi.",
         parameters={"type": "object", "properties": {"ten": {"type": "string", "description": "người trả hàng nếu có, vd 'chị Ba'"},
                                                      "so_tien": {"type": "integer"}}, "required": ["so_tien"]}),
    dict(name="nhac_no", description="Soạn sẵn tin nhắc một khách trong sổ nợ trả nợ, kèm mã QR có sẵn số tiền; chủ hộ TỰ chuyển tiếp "
         "cho khách (em không nhắn khách). Tin và ảnh mã được gửi ngay sau câu trả lời.",
         parameters={"type": "object", "properties": {"ten": {"type": "string", "description": "người nợ, vd 'anh Tư'"}}}),
    dict(name="thong_ke_tien_vao", description="Thống kê tiền vào khoảng ngày bất kỳ theo ngày/thứ/giờ/tháng: cao nhất, thấp nhất, "
         "trung bình mỗi ngày, khoản lớn nhất.",
         parameters={"type": "object", "properties": {
             "tu_ngay": {"type": "string", "description": "YYYY-MM-DD"}, "den_ngay": {"type": "string", "description": "YYYY-MM-DD"},
             "nhom_theo": {"type": "string", "enum": ["ngay", "thu_trong_tuan", "gio", "thang"]}},
             "required": ["tu_ngay", "den_ngay"]}),
    dict(name="thong_tin_vay", description="Khoản vay của khách: kỳ trả tới, dư nợ, lãi suất, phí trả trễ N ngày, phí trả trước hạn "
         "(cần xác thực trong app).",
         parameters={"type": "object", "properties": {
             "hoi": {"type": "string", "enum": ["ky_tra_toi", "du_no", "tre_han", "tra_truoc_han", "lai_suat", "tat_ca"]},
             "so_ngay_tre": {"type": "integer"}}}),
    dict(name="tim_dieu_khoan", description="Điều khoản hợp đồng mẫu, biểu phí (phí chuyển khoản, rút tiền, trả trễ, trả trước hạn, "
         "ngày trả trùng Chủ nhật); trả lời dẫn mã điều khoản.",
         parameters={"type": "object", "properties": {"cau_hoi": {"type": "string"}}, "required": ["cau_hoi"]}),
    dict(name="giai_ngay", description="Đổi mốc ngày (thứ, ngày mai, âm lịch) ra ngày cụ thể.",
         parameters={"type": "object", "properties": {"ngay": NGAY}, "required": ["ngay"]}),
    dict(name="de_xuat_nhac", description="Ghi tạm lời nhắc (khách bấm Xác nhận mới lưu); không phải chuyển tiền. Khách nói giờ "
         "(5 phút nữa, 3 giờ chiều, tối nay) thì truyền gio; chỉ nói giờ thì bỏ ngay.",
         parameters={"type": "object", "properties": {"ngay": NGAY, "gio": GIO, "viec": {"type": "string"},
                                                      "so_tien": {"type": "integer"}, "nguoi_nhan": {"type": "string"}},
                     "required": ["viec"]}),
    dict(name="xem_nhac", description="Danh sách lời nhắc khách đã đặt.", parameters=RONG),
    dict(name="huy_nhac", description="Hủy lời nhắc vừa ghi tạm hoặc mới nhất (chỉ khi khách yêu cầu).", parameters=RONG),
    dict(name="thong_tin_nhom_ho", description="Vì sao em gợi ý tư vấn vốn (nhóm hộ tương tự, K-means).",
         parameters=RONG),
    dict(name="hen_can_bo", description="Tạo phiếu hẹn cán bộ tín dụng gọi tư vấn; CHỈ khi khách đồng ý hoặc yêu cầu.",
         parameters=RONG),
    dict(name="chuyen_nhan_vien", description="Chuyển sang nhân viên thật (gặp người thật, khiếu nại, tra soát, việc em không làm được).",
         parameters={"type": "object", "properties": {"ly_do": {"type": "string"}}}),
    dict(name="tinh", description="Cộng, trừ, nhân, chia số có trong kết quả hàm, vd '(3525000 - 4080000) / 4080000 * 100'.",
         parameters={"type": "object", "properties": {"bieu_thuc": {"type": "string"}}, "required": ["bieu_thuc"]}),
    dict(name="huong_dan_dich_vu", description="Các bước làm việc em không làm thay trong Zalo: mã QR nhận tiền, loa báo tiền, bill, "
         "tài khoản đúng tên hộ, chuyển tiền/trả hóa đơn trong app, nộp tiền mặt, mất điện thoại/thẻ, chuyển nhầm/bị lừa, quên mật "
         "khẩu, vay vốn, thấu chi, tiết kiệm, mở tài khoản, giờ làm việc, tổng đài, hủy liên kết, sao kê.",
         parameters={"type": "object", "properties": {"cau_hoi": {"type": "string"}}, "required": ["cau_hoi"]}),
    dict(name="lai_suat_tiet_kiem", description="Lãi suất tiết kiệm (bảng giả lập); có số tiền, kỳ hạn thì tính tiền lãi.",
         parameters={"type": "object", "properties": {"so_tien": {"type": "integer"}, "ky_han_thang": {"type": "integer"}}}),
    dict(name="dat_bao_tien_vao", description="Bật báo khi có khoản vào từ nguong đồng trở lên, hoặc tắt (tat=true); chỉ khi khách yêu cầu.",
         parameters={"type": "object", "properties": {"nguong": {"type": "integer"}, "tat": {"type": "boolean"}}}),
    dict(name="danh_muc_chuc_nang", description="Việc em làm được (khi khách hỏi em làm được gì).",
         parameters=RONG),
]


# Công cụ thêm cho chế độ bên thứ ba (26/12/2026): để AI dùng được ba năng lực lõi thay vì trả lời theo lời dặn cũ.
KHAI_BAO_BTB = [
    dict(name="chot_so_hom_nay", description="Tiền bán HÔM NAY của quán, đủ mọi nguồn: chuyển khoản (đã bỏ khoản không phải tiền bán), tiền mặt, ví, "
         "bán thiếu, trả hàng, tổng cộng. Cho câu chốt sổ, hôm nay bán được bao nhiêu.", parameters=RONG),
    dict(name="thue_nam", description="Doanh thu cả năm để tính thuế, còn cách mốc 1 tỷ bao nhiêu, thuế ước tính, hạn báo, phần chưa chắc là tiền "
         "bán. Cho mọi câu về thuế, mốc 1 tỷ, doanh thu năm.",
         parameters={"type": "object", "properties": {"nam": {"type": "integer", "description": "bỏ trống = năm nay"}}}),
    dict(name="khoan_chua_ro", description="Các khoản tiền vào lớn chưa chắc là tiền bán, kèm loại tiền đoán được.", parameters=RONG),
    dict(name="ghi_tien", description="Ghi TẠM tiền mặt bán được, tiền ví, hoặc tiền đã chi; khách bấm xác nhận mới lưu. Không phải chuyển tiền.",
         parameters={"type": "object", "properties": {"so_tien": {"type": "integer", "description": "đồng"},
                                                      "loai": {"type": "string", "enum": ["tien_mat", "vi", "chi"]},
                                                      "ngay": {"type": "string", "description": "YYYY-MM-DD, bỏ trống = hôm nay"},
                                                      "ghi_chu": {"type": "string"}}, "required": ["so_tien", "loai"]}),
    dict(name="hoi_dap", description="Câu trả lời đúng về chính Xì Mi.",
         parameters={"type": "object", "properties": {"chu_de": {"type": "string", "enum": sorted(k for k in hd.CAU)}}, "required": ["chu_de"]}),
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
        self.gui_them = {}  # tin gửi thêm sau câu trả lời (tin đòi nợ soạn sẵn, ảnh mã QR)
        self.can_xac_thuc = False
        self.q = tl.quyen(ma) if hasattr(tl, "quyen") else {k: True for k in QUYEN_TUY_CHON}
        self.khoang_da_tra = []  # (các cách viết của một tổng, đầu khoảng, cuối khoảng): chặn `tinh` so hai khoảng khác độ dài

    def _ghi_khoang(self, tong, a, b):
        t = int(tong)
        if t <= 0 or b <= a:
            return
        cach = {float(t), float(round(t, -3)), float(round(t, -4)), round(t / 1e6, 1) * 1e6, round(t / 1e6, 1), round(t / 1e6, 2)}
        self.khoang_da_tra.append((cach, a, b))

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
        r = self.tl._them_ghi_tay(nv.tong_ket(self.gd, self.now, ky, d), self.ma)
        if r.get("chua_co_du_lieu"):
            return dict(chua_co_du_lieu=True, ky=r["mo_ta"], du_lieu_tu=r["du_lieu_tu"])
        if r["chua_toi"]:
            return dict(chua_toi=True, ky=r["mo_ta"], bay_gio=f"{self.now.hour} giờ {self.now.minute:02d}")
        tang2 = r["tang"] == 2
        self._ghi_khoang(r["tong"], *r["khoang"])
        self._ghi_khoang(r["tong_ss"], *r["khoang_ss"])
        if tang2 and self._tang_2_bi_chan():
            return dict(can_xac_thuc_lai_trong_app=True, ly_do="Tổng tuần/tháng/năm chỉ hiện khi khách đã xác thực lại trong app trong 30 ngày.")
        f = nv.tien_lam_tron if tang2 else nv.tien
        out = dict(ky=r["mo_ta"], so_khoan=r["so_khoan"], tong_hien_thi=f(r["tong"]), so_sanh_voi=r["mo_ta_ss"],
                   tong_ky_so_sanh_hien_thi=f(r["tong_ss"]),
                   chenh_lech_phan_tram=r["chenh_pt"], so_khoan_noi_bo_da_loai_ra=r["so_khoan_loai_ra"],
                   ghi_chu="Không tính khoản có mã nội bộ (giải ngân, tự chuyển cùng ngân hàng, hoàn tiền)."
                           + (" Số đã làm tròn (thông tin tầng 2)." if tang2 else ""))
        gt = r.get("ghi_tay") or {}
        if gt.get("tien_mat") or gt.get("tien_vi"):  # bên thứ ba: tiền chủ hộ tự ghi (ngân hàng không thấy)
            out["tien_mat_chu_ho_ghi"] = f(gt["tien_mat"])
            out["tien_vi_chu_ho_bao"] = f(gt["tien_vi"])
            out["tong_ca_tien_tu_ghi"] = f(r["tong"] + gt["tien_mat"] + gt["tien_vi"])
        if (r.get("rut_vi_cho") or {}).get("so"):
            out["rut_vi_khong_tinh"] = (f"{f(r['rut_vi_cho']['tong'])} chủ hộ rút từ ví về: tiền đã nằm trong ví, không phải khoản bán "
                                        "mới → không cộng; tiền bán qua ví tính theo các lần chủ hộ báo.")
        if (r.get("nop_tm_cho") or {}).get("so"):
            out["nop_tien_mat_khong_tinh"] = (f"{f(r['nop_tm_cho']['tong'])} chủ hộ nộp tiền mặt vào tài khoản: tiền mặt đã bán từ trước, "
                                              "không phải khoản bán mới → không cộng; tiền mặt tính theo các lần chủ hộ ghi.")
        if r.get("co_san"):
            out["tien_san_tmdt_de_rieng"] = f(r["san_ky"]["tong"])
        if r["gio_dong"] is not None and not tang2:
            out["gio_dong_khach_nhat"] = f"{r['gio_dong']}–{r['gio_dong_den']} giờ"
        if r.get("du_lieu_tu"):
            out["tai_khoan_co_du_lieu_tu"] = r["du_lieu_tu"]
        return out

    # ---------- ba năng lực lõi (bên thứ ba): chốt sổ, thuế, khoản chưa rõ, ghi tiền, hỏi đáp
    def _ghi(self):
        return self.tl.ghi_tay(self.ma) if self.tl.ghi_tay else []

    def h_chot_so_hom_nay(self):
        import tach_bach as tb
        x = next(iter(tb.so_doanh_thu(self.gd, self._ghi(), self.now.date(), self.now.date())["dong"]), {})
        ten = {"tien_mat": "tien_mat", "tien_vi": "tien_vi", "ban_chiu": "ban_thieu_chua_thu", "no_cu": "no_cu_khach_tra", "anh_nh": "ngan_hang_chua_noi", "tra_hang": "tru_hang_tra_lai"}
        return dict(ngay=f"{self.now.day}/{self.now.month}", tong_ban_duoc_hien_thi=nv.tien(x.get("tong", 0)),
                    chuyen_khoan_hien_thi=nv.tien(x.get("ck", 0) + x.get("san", 0)), **{v + "_hien_thi": nv.tien(x[k]) for k, v in ten.items() if x.get(k)},
                    ghi_chu="" if x.get("tien_mat") else "Chưa có tiền mặt hôm nay: hỏi khách tiền mặt được bao nhiêu để cộng cho đủ.")

    def h_thue_nam(self, nam=None):
        import thue_ho as th
        nam = _so(nam) or self.now.year
        if not self.now.year - 1 <= nam <= self.now.year:
            return {"loi": f"chỉ có số liệu năm {self.now.year - 1} và {self.now.year}"}
        den = self.now if nam == self.now.year else datetime(nam, 12, 31, 23, 59, 59)
        d = th.doanh_thu_nam(self.gd, nam, den, self._ghi())
        t = th.uoc_tinh_thue(d["tong"], ct.NGANH_HO.get(self.ma, "khac"), nam, san=d["san_tmdt"])
        mien, han = ct.nguong(nam)["mien"], ct.han_thong_bao_doanh_thu(nam)
        kq = dict(nam=nam, doanh_thu_hien_thi=nv.tien(d["tong"]), da_vuot_1_ty=t["vuot"], chua_chac_la_tien_ban_hien_thi=nv.tien(d["tam_tinh"]),
                  han_bao_doanh_thu=f"{han.day}/{han.month}/{han.year}", da_ghi_tien_mat=bool(d["so_lan_tien_mat"]),
                  huong_dan="Nói ngắn, dễ hiểu. Nhắn 'thuế năm nay' để xem đủ, 'xem khoản chưa rõ cả năm' để tách tiền nhà. Đây là số ước tính, chủ hộ tự khai.")
        from ho_moi import thieu_dau_nam
        mo = thieu_dau_nam(self.tl.so_xm.kho, self.ma, nam) if not t["vuot"] and getattr(self.tl, "so_xm", None) is not None else None
        if mo:  # sổ mở giữa năm, chưa có số từ đầu năm: không đưa số để AI kết luận trên hay dưới 1 tỷ
            return dict(nam=nam, so_mo_tu=f"{mo.day}/{mo.month}/{mo.year}", doanh_thu_tu_ngay_mo_so_hien_thi=nv.tien(d["tong"]), chua_biet_ca_nam=True, han_bao_doanh_thu=f"{han.day}/{han.month}/{han.year}",
                        huong_dan="CHƯA có số từ đầu năm. KHÔNG nói còn cách mốc 1 tỷ bao nhiêu, KHÔNG nói chưa phải nộp thuế. Mời khách nhắn 'từ đầu năm 600 triệu' (nhớ khoảng thôi). Mốc chung: cả năm từ 1 tỷ "
                                  "trở xuống thì không phải nộp thuế, chỉ báo doanh thu một lần.")
        if t["vuot"]:
            kq.update(thue_uoc_tinh_ca_nam_hien_thi=nv.tien(t["tong"]), phai_lam="khai thuế theo quý, dùng hóa đơn điện tử")
        else:
            kq.update(con_cach_moc_1_ty_hien_thi=nv.tien(mien - d["tong"]), phai_lam="không phải nộp thuế, chỉ báo doanh thu một lần")
        return kq

    def h_khoan_chua_ro(self):
        import doan_loai as dl
        import tach_bach as tb
        ds = tb.khoan_can_xem(self.gd, *tb.ky_thang(self.now)[:2], nguong=self.tl.so_xm.nguong_hoi(self.ma) if self.tl.so_xm else tb.NGUONG_CAN_XEM, gioi_han=5)
        dl.gan_doan(ds, None)
        return dict(so_khoan=len(ds), cac_khoan=[dict(so_tien_hien_thi=nv.tien(k["so_tien"]), luc=k["thoi_gian"][8:10] + "/" + k["thoi_gian"][5:7] + " " + k["thoi_gian"][11:16],
                                                      ngan_hang=k.get("ngan_hang") or "", nguoi_chuyen=(k.get("nguoi") or "").replace("*", "•"),
                                                      noi_dung=k.get("noi_dung") or "(không có nội dung)",
                                                      doan=(k.get("doan") or {}).get("ten") or "chưa đoán được") for k in ds],
                    huong_dan="Đọc cho khách số tiền, giờ, ngân hàng, người chuyển, nội dung. Em KHÔNG tự đổi loại khoản nào: khách muốn tách thì bảo nhắn "
                              "'khoản <số tiền> là tiền mẹ gửi' (em hỏi xác nhận rồi mới đổi) hoặc 'xem khoản chưa rõ'. Không được nói đã ghi nhận.")

    def h_ghi_tien(self, so_tien=None, loai="tien_mat", ngay=None, ghi_chu=None):
        so, d = _so(so_tien), _ngay_iso(ngay) if ngay else self.now.date()
        if not so or not 1000 <= so <= 500_000_000 or not d or d > self.now.date() or loai not in ("tien_mat", "vi", "chi") or self.tl.so_xm is None:
            return {"loi": "thiếu số tiền, số tiền ngoài khoảng 1.000 đồng – 500 triệu, hoặc ngày chưa tới; hỏi lại khách"}
        self.tt["tm_cho"] = dict(so_tien=so, loai=loai, ngay=d.isoformat(), ghi_chu=str(ghi_chu or "")[:60])
        self.nut = [dict(id="xac_nhan_tm", nhan="✅ Đúng, ghi vào sổ"), dict(id="huy_tm", nhan="✖️ Thôi")]
        return dict(da_ghi_tam=True, can_khach_bam_xac_nhan=True, so_tien_hien_thi=nv.tien(so), loai={"tien_mat": "tiền mặt bán được", "vi": "tiền ví", "chi": "tiền chi"}[loai],
                    ngay=f"{d.day}/{d.month}", ghi_chu="Đọc lại số tiền, loại; mời khách bấm xác nhận. KHÔNG nói đã ghi.")

    def h_hoi_dap(self, chu_de=""):
        g = HO_MAU[self.ma]["goi"]
        return {"loi": "không có chủ đề này"} if chu_de not in hd.CAU else dict(tra_loi=hd.cau(chu_de, g, g.capitalize()), huong_dan="Nói lại đúng ý, đừng thêm điều không có.")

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
        r = dtn.cong_khai(dtn.dong_tien(self.ma, self.tl.gd, self.now, ky, d, loai_chi))
        if ct.TIN_GON and getattr(self.tl, "btb", False) and isinstance(r, dict):  # tiền chi chủ hộ tự ghi: ngân hàng không thấy
            a, b = nv._ky(ky, self.now, d)[:2]
            chi = [m for m in self._ghi() if nv.nguon_cua(m) == "chi" and a.date().isoformat() <= m["ngay"] <= b.date().isoformat()]
            r["tien_chi_chu_ho_tu_ghi_hien_thi"] = nv.tien(sum(int(m["so_tien"]) for m in chi)) if chi else "chưa ghi khoản chi nào"
        return r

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

    def h_tra_hang(self, ten="", so_tien=None):
        if self._chan("so_no"):
            return self._chan("so_no")
        g = HO_MAU[self.ma]["goi"]
        txt, nut, kq = self.tl._de_xuat_tra_hang(dict(ten=ten or None, so_tien=_so(so_tien)), self.ma, self.now, self.tt, g,
                                                 g.capitalize())
        if not nut:
            return {"loi": "thiếu số tiền hoặc chưa ghi được; hỏi lại khách", "goi_y_cau_hoi_lai": txt}
        self.nut = nut
        return dict(kq[0][2], da_ghi_tam=True, can_khach_bam_xac_nhan=True, so_tien_hien_thi=nv.tien(kq[0][2]["so_tien"]),
                    ghi_chu="Đọc lại: ai trả lại hàng bao nhiêu, em trừ khỏi doanh thu hôm nay; khách đang nợ thì hỏi hoàn tiền hay bớt "
                            "vào nợ; mời khách bấm xác nhận.")

    def h_nhac_no(self, ten=""):
        if self._chan("so_no"):
            return self._chan("so_no")
        g = HO_MAU[self.ma]["goi"]
        txt, nut, kq, them = self.tl._de_xuat_nhac_no(dict(ten=ten or None), self.ma, self.now, self.tt, g, g.capitalize())
        self.gui_them.update(them)
        if not them:
            return dict(chua_soan=True, goi_y_cau_tra_loi=txt)
        r = dict(kq[0][2], da_soan_tin=True, con_no_hien_thi=nv.tien(kq[0][2]["con_no"]))
        r.pop("so_tai_khoan", None)  # số tài khoản nằm trong tin soạn sẵn, không cần đưa mô hình
        return dict(r, ghi_chu="Nói ngắn: em đã soạn sẵn tin (và mã QR nếu có) ngay dưới đây, chủ hộ bấm giữ rồi chuyển tiếp cho "
                               "khách; em không tự nhắn khách. Không chép lại số tài khoản.")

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
        ban = self.gd[~self.gd["loai"].isin(nv.LOAI_NOI_BO) & ~nv.la_chuyen_tui(self.gd)]  # rút ví / nộp tiền mặt: không phải khoản bán
        ban = ban[(ban["thoi_gian"] >= datetime.combine(a, dtime(0))) & (ban["thoi_gian"] <= self.now)
                  & (ban["thoi_gian"] < datetime.combine(b + timedelta(days=1), dtime(0)))]
        ngay_ds = [a + timedelta(days=i) for i in range((b - a).days + 1)]
        theo_ngay = ban.groupby(ban["thoi_gian"].dt.date)["so_tien"].agg(["sum", "count"]).reindex(ngay_ds, fill_value=0)
        ten_ngay = lambda d: f"{THU[d.weekday()]} {d.day}/{d.month}"  # noqa: E731
        self._ghi_khoang(theo_ngay["sum"].sum(), datetime.combine(a, dtime(0)),
                         min(datetime.combine(b + timedelta(days=1), dtime(0)), self.now))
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
        if getattr(self.tl, "btb", False):
            return dict(khong_xem_duoc_khoan_vay=True, ghi_chu="Bên thứ ba chỉ được xem tài khoản và lịch sử giao dịch; "
                                                               "khoản vay xem trong app ngân hàng cho vay.")
        if self._chan("khoan_vay"):
            return self._chan("khoan_vay")
        if not KHOAN_VAY.get(self.ma):
            return dict(co_vay=False)
        het = self.tt.get("xac_thuc_app_den")
        if not (het and het > self.now):
            self.can_xac_thuc = True
            return dict(can_xac_thuc=True, huong_dan="Thông tin khoản vay là tầng 3: khách tự mở app Ngân hàng A, ngân hàng đã "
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

    def h_de_xuat_nhac(self, ngay=None, gio=None, viec="", so_tien=None, nguoi_nhan=None):
        from tro_ly import tao_loi_nhac  # tro_ly đã nạp xong khi tác tử chạy (tránh nạp vòng)
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        g = dict(gio) if isinstance(gio, dict) else None
        for k in ("sau_phut", "sau_gio", "gio", "phut"):
            if g and g.get(k) is not None:
                g[k] = _so(g[k])
        nhac, hoi_lai = tao_loi_nhac(self.ma, self.now, _moc(ngay, ("thu", "so_ngay", "ngay", "thang")), g, viec,
                                     _so(so_tien), nguoi_nhan, HO_MAU[self.ma]["goi"])
        if not nhac:
            return {"loi": "chưa ghi được lời nhắc", "hoi_lai_khach": hoi_lai}
        self.tt["nhac_cho"] = nhac
        self.nut = [dict(id="xac_nhan_nhac", nhan="✅ Xác nhận"), dict(id="sua_nhac", nhan="✏️ Sửa"), dict(id="huy_nhac_cho", nhan="✖️ Hủy")]
        kq = dict(da_ghi_tam=True, viec=nhac["viec"], luc_hien_thi=nhac["mo_ta_ngay"],
                  so_tien_hien_thi=nv.tien(nhac["so_tien"]) if nhac["so_tien"] else None,
                  nguoi_nhan=nhac["nguoi_nhan"], can_khach_bam_xac_nhan=True,
                  ghi_chu="Đọc lại việc, số tiền, người nhận và NGUYÊN VĂN luc_hien_thi (có giờ); mời khách bấm Xác nhận.")
        if nhac["an_so_tien_vay"]:
            kq["ghi_chu_so_tien"] = ("Số tiền là kỳ trả nợ vay (thông tin cần xác thực): tin nhắc không ghi số tiền, đến giờ khách mở app "
                                     "xem; nói rõ điều này, không đọc số tiền.")
        return kq

    def h_xem_nhac(self):
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        from tro_ly import hien_luc, luc_nhac
        ds = [dict(luc_hien_thi=hien_luc(n, self.now), viec=n["viec"], so_tien_hien_thi=nv.tien(n["so_tien"]) if n.get("so_tien") else None)
              for n in sorted(self.tt["nhac"], key=luc_nhac)]
        return dict(so_loi_nhac=len(ds), loi_nhac=ds, dang_cho_xac_nhan=bool(self.tt.get("nhac_cho")))

    def h_huy_nhac(self):
        if self._chan("loi_nhac"):
            return self._chan("loi_nhac")
        if self.tt.get("nhac_cho"):
            self.tt["nhac_cho"] = None
            return dict(da_huy="lời nhắc vừa ghi tạm")
        if self.tt["nhac"]:
            from tro_ly import hien_luc
            n = self.tt["nhac"].pop()
            return dict(da_huy=f"{n['viec']} – {hien_luc(n, self.now)}")
        return dict(da_huy=None, ghi_chu="khách không có lời nhắc nào đang chờ (lời nhắc đã tới giờ thì đã gửi xong): KHÔNG nói đã hủy")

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

    def _lech_ky(self, bieu_thuc):
        """Biểu thức có dùng tổng của hai khoảng KHÁC ĐỘ DÀI để so (vd sáng nay với cả ngày hôm qua, quý với cả năm)?
        Phần-trong-tổng (khoảng nhỏ nằm trong khoảng lớn, chỉ chia, không trừ) thì cho phép. Một số trùng tổng của nhiều khoảng
        (vd hôm qua đến 9 giờ = cả ngày hôm qua) thì chỉ chặn khi KHÔNG có cách hiểu nào hợp lệ."""
        bt = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", str(bieu_thuc)).replace(",", ".")
        ung = []  # mỗi số trong biểu thức là tổng nào → các khoảng có thể
        for chu in re.findall(r"\d+(?:\.\d+)?", bt):
            x = float(chu)
            if "." not in chu and x < 1000:  # hằng số (100, 7, 30): không phải tổng tiền
                continue
            kh = {(a, b) for cach, a, b in self.khoang_da_tra if any(abs(x - c) < 0.5 or (c and abs(x - c) / c < 1e-9) for c in cach)}
            if kh:
                ung.append(kh)
        if len(ung) < 2:
            return False
        co_tru = "-" in bt

        def hop_le(k1, k2):
            l1, l2 = (k1[1] - k1[0]).total_seconds(), (k2[1] - k2[0]).total_seconds()
            if max(l1, l2) / max(min(l1, l2), 1) <= 1.12:  # cùng độ dài (tháng 28–31 ngày, năm nhuận vẫn tính là cùng)
                return True
            long_nhau = (k2[0] <= k1[0] and k1[1] <= k2[1]) or (k1[0] <= k2[0] and k2[1] <= k1[1])
            return long_nhau and not co_tru

        from itertools import product
        for chon in product(*[sorted(k) for k in ung][:6]):
            if all(hop_le(chon[i], chon[j]) for i in range(len(chon)) for j in range(i + 1, len(chon))):
                return False
        return True

    def h_tinh(self, bieu_thuc=""):
        if self._lech_ky(bieu_thuc):
            return dict(loi="hai_khoang_khong_cung_do_dai",
                        huong_dan="Không so tổng của hai khoảng khác độ dài (vd một phần ngày với cả ngày, quý với cả năm). "
                                  "Dùng so_sanh_voi và chenh_lech_phan_tram tong_ket trả sẵn (cùng kỳ), hoặc nói rõ hai khoảng "
                                  "không cùng độ dài.")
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
    if getattr(tl, "btb", False):
        ds = tl.ten_ngan_hang_xem(ma) if hasattr(tl, "ten_ngan_hang_xem") else []
        boi_canh += f"\nNgân hàng khách cho em xem: {', '.join(ds) if ds else 'chưa có ngân hàng nào'}."
        return HD_TAC_TU_BTB, boi_canh
    return HD_TAC_TU, boi_canh  # (cố định – lưu đệm được, thay đổi theo khách/giờ)


def chay(tl, cau_da_che, bang, ma, now: datetime, tt):
    """Chạy tác tử cho 1 câu (đã che tên). Trả (câu trả lời, các lần gọi hàm, CongCu, lời dặn hệ thống)."""
    cc = CongCu(tl, ma, now, tt, bang)
    he_thong = loi_dan(tl, ma, now, tt)
    lich_su = [tuple(x) for x in (tt.get("lich_su_ai") or [])][-NHO_TOI_DA:] + [("user", cau_da_che)]
    if getattr(tl, "btb", False):
        khai_bao = [k for k in KHAI_BAO if k["name"] != "thong_tin_vay"] + (KHAI_BAO_BTB if ct.TIN_GON else [])
    else:
        khai_bao = KHAI_BAO
    txt, cac_lan = tl.ai.tro_chuyen_cong_cu(lich_su, he_thong, khai_bao, cc.chay, so_buoc=SO_BUOC_TOI_DA)
    return txt, cac_lan, cc, he_thong
