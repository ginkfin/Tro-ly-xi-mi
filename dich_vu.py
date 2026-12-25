"""Dịch vụ thông tin cho TIỂU THƯƠNG – "Ngân hàng A" (GIẢ LẬP, không phải quy trình của ngân hàng thật).

- Sổ tay hướng dẫn những việc trợ lý KHÔNG làm thay được trong Zalo (chỉ hướng dẫn: làm ở đâu, các bước, giấy tờ, lưu ý an toàn).
  Không có đường link; số tổng đài là số giả lập.
- Lãi suất tiết kiệm (bảng giả lập) và cách tính tiền lãi.
- Phát hiện khoản tiền vào lạ so với nhịp bán của chính hộ (chiêu "chuyển nhầm rồi gọi đòi lại").
- Danh mục việc trợ lý làm được (lệnh "menu"), vì Zalo Bot không có nút bấm và BGK chỉ có mã QR của bot.
"""
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

import nghiep_vu as nv
from tri_thuc import bo_dau

TONG_DAI = "1800 0000"
TONG_DAI_HIEN_THI = "1800 0000 (số giả lập của Ngân hàng A, 24/7)"
GIO_QUAY = "Thứ Hai đến Thứ Bảy, 7 giờ 30 – 17 giờ"
NGUONG_BAO_TIEN_TOI_THIEU = 50_000  # báo từng khoản nhỏ hơn mức này sẽ quá ồn với quán ăn (50 khoản/ngày)
CHI_HUONG_DAN = "Em chỉ hướng dẫn, không làm thay được trong Zalo."

# ------------------------------------------------------------------ sổ tay hướng dẫn
SO_TAY = [
    dict(ma="qr_nhan_tien", ten="Tạo và in mã QR nhận tiền cho sạp", noi_o="làm trong app hoặc tại quầy",
         tu_khoa="ma qr nhan tien in qr bang qr dan o sap quet ma tao qr qr thanh toan khach quet",
         buoc=["1. Mở app Ngân hàng A, chọn “Nhận tiền” rồi “Mã QR của tôi”.",
               "2. Chọn đúng tài khoản kinh doanh (tên hộ kinh doanh).",
               "3. Bấm “Lưu ảnh” để in, hoặc ra quầy xin bảng QR in sẵn."],
         luu_y="Thỉnh thoảng kiểm tra bảng QR ở sạp có bị dán đè mã khác không; khách quét phải thấy đúng tên hộ của mình."),
    dict(ma="loa_bao_tien", ten="Đăng ký loa báo tiền", noi_o="đăng ký trong app hoặc tại quầy",
         tu_khoa="loa bao tien loa thong bao tien ve loa doc tien dang ky loa cai loa",
         buoc=["1. Trong app chọn “Tiện ích” rồi “Loa báo tiền”, hoặc ra quầy đăng ký.",
               "2. Nhận loa tại quầy; nhân viên kết nối loa với tài khoản kinh doanh ngay tại quầy."],
         luu_y="Ngân hàng A không nhắn Zalo hay gọi điện mời cài loa, không cử người tới cài ứng dụng vào điện thoại. "
               "Ai làm vậy là lừa đảo để chiếm điện thoại."),
    dict(ma="kiem_tra_bill", ten="Khi khách đưa bill chuyển khoản", noi_o="kiểm tra ngay trong Zalo hoặc app",
         tu_khoa="bill chuyen khoan bill gia khach dua bill anh chup man hinh chuyen tien thanh cong kiem tra tien vao",
         buoc=["1. Đừng tin ảnh bill: ảnh có thể làm giả chỉ với số tài khoản và số tiền.",
               "2. Hỏi em “có khoản 150 ngàn vào chưa”, hoặc gửi ảnh bill để em đối chiếu với tài khoản.",
               "3. Chưa thấy tiền vào tài khoản thì chưa giao hàng giá trị lớn."],
         luu_y="Em tra theo số tiền và giờ, không theo tên, vì khách có thể chuyển bằng tài khoản người nhà."),
    dict(ma="doi_ten_tai_khoan", ten="Tài khoản kinh doanh đúng tên hộ", noi_o="tại quầy giao dịch",
         tu_khoa="doi ten tai khoan ten ho kinh doanh tai khoan kinh doanh dung ten giay dang ky ho kinh doanh cap nhat ten",
         buoc=["1. Ra quầy, mang giấy chứng nhận đăng ký hộ kinh doanh và căn cước của chủ hộ.",
               "2. Nhân viên cập nhật tài khoản kinh doanh đúng tên hộ theo giấy đăng ký."],
         luu_y="Từ 1/3/2026, tài khoản dùng cho kinh doanh phải đúng tên hộ theo giấy đăng ký. Thủ tục chi tiết theo hướng dẫn tại quầy."),
    dict(ma="chuyen_tien_app", ten="Chuyển tiền trả mối hàng trong app", noi_o="làm trong app Ngân hàng A",
         tu_khoa="chuyen tien tra moi hang chuyen khoan trong app tra tien hang chuyen tien cho moi cach chuyen",
         buoc=["1. Mở app, chọn “Chuyển tiền”, quét mã QR của mối hoặc nhập số tài khoản.",
               "2. Kiểm tra kỹ TÊN người nhận hiện trên màn hình.",
               "3. Nhập số tiền, nội dung, rồi xác thực bằng vân tay hoặc khuôn mặt."],
         luu_y="Chuyển khoản trên app miễn phí (Biểu phí Mục 2). Không ai được yêu cầu chị đọc mã xác thực. "
               "Muốn khỏi quên, chị nhờ em đặt lời nhắc trả mối."),
    dict(ma="thanh_toan_hoa_don", ten="Trả tiền điện, nước, internet", noi_o="làm trong app Ngân hàng A",
         tu_khoa="thanh toan hoa don tien dien tien nuoc internet dong tien dien tra hoa don",
         buoc=["1. Mở app, chọn “Thanh toán hóa đơn”, chọn loại hóa đơn và nhà cung cấp.",
               "2. Nhập mã khách hàng in trên hóa đơn, kiểm tra tên và số tiền.",
               "3. Xác thực bằng vân tay hoặc khuôn mặt."],
         luu_y="Chị có thể nhờ em nhắc ngày đóng tiền điện, nước hằng tháng."),
    dict(ma="nop_tien_mat", ten="Nộp tiền mặt vào tài khoản", noi_o="tại quầy hoặc máy nộp tiền",
         tu_khoa="nop tien mat gui tien mat vao tai khoan nop tien vao tai khoan may nop tien nap tien mat nap tien vo tai khoan",
         buoc=["1. Ra quầy giao dịch (mang căn cước) hoặc tới máy nộp tiền tự động của Ngân hàng A.",
               "2. Đọc số tài khoản kinh doanh, kiểm tra tên tài khoản trước khi nộp.",
               "3. Giữ biên nhận; tiền vào tài khoản em báo được ngay."],
         luu_y=f"Quầy làm việc {GIO_QUAY}."),
    dict(ma="mat_dien_thoai_the", ten="Mất điện thoại hoặc mất thẻ", noi_o="gọi tổng đài ngay",
         tu_khoa="mat dien thoai mat the bi mat cap khoa the khoa app khoa tai khoan dien thoai bi mat mat vi",
         buoc=[f"1. Gọi ngay tổng đài {TONG_DAI} để khóa app và thẻ (hoặc khóa bằng app trên máy khác).",
               "2. Nhờ khóa luôn liên kết Trợ lý trên Zalo.",
               "3. Ra quầy mang căn cước để cấp lại thẻ, đăng nhập lại trên máy mới."],
         luu_y="Làm càng sớm càng tốt. Nhân viên thật không bao giờ hỏi mật khẩu hay mã xác thực của chị."),
    dict(ma="chuyen_nham_bi_lua", ten="Chuyển nhầm, bị lừa, hoặc nhận được tiền chuyển nhầm", noi_o="gọi tổng đài hoặc ra quầy",
         tu_khoa="chuyen nham nham tai khoan bi lua lua dao tra soat chuyen nham tien nguoi la goi doi lai tien nhan nham",
         buoc=[f"1. Gọi tổng đài {TONG_DAI} hoặc ra quầy để yêu cầu tra soát.",
               "2. Giữ bằng chứng: ảnh chụp tin nhắn, số tài khoản, thời gian chuyển.",
               "3. Bị lừa đảo thì trình báo công an nơi gần nhất."],
         luu_y="Nếu NHẬN được tiền lạ rồi có người gọi nói chuyển nhầm, đừng tự chuyển trả theo lời họ; hãy báo ngân hàng xử lý."),
    dict(ma="quen_mat_khau", ten="Quên mật khẩu app, đổi điện thoại, không nhận được mã xác thực", noi_o="làm trong app hoặc tại quầy",
         tu_khoa="quen mat khau doi mat khau lay lai mat khau doi dien thoai dien thoai moi dang nhap lai khong nhan duoc ma xac thuc",
         buoc=["1. Trong app chọn “Quên mật khẩu”, xác thực khuôn mặt với căn cước gắn chip.",
               "2. Đổi điện thoại thì đăng nhập trên máy mới và xác thực lại khuôn mặt.",
               "3. Không làm được thì ra quầy, mang căn cước."],
         luu_y="Đừng nhắn mật khẩu hay mã xác thực cho ai, kể cả cho em."),
    dict(ma="vay_von", ten="Vay vốn kinh doanh", noi_o="qua cán bộ tín dụng",
         tu_khoa="vay von kinh doanh ho so vay giay to vay muon vay von nhap hang can giay to gi thu tuc vay",
         buoc=["1. Chuẩn bị căn cước, giấy chứng nhận đăng ký hộ kinh doanh, sổ ghi chép bán hàng nếu có.",
               "2. Cán bộ tín dụng gặp chị để thẩm định; em hẹn cán bộ gọi chị được."],
         luu_y="Em không ước tính hạn mức hay hứa được duyệt; việc này do cán bộ tín dụng thẩm định."),
    dict(ma="thau_chi", ten="Thấu chi tài khoản kinh doanh", noi_o="qua cán bộ tín dụng",
         tu_khoa="thau chi chi vuot so du han muc thau chi vay tieu dung tai khoan am tien",
         buoc=["1. Thấu chi cho phép chi vượt số dư trong một hạn mức, dùng khi cần vốn hàng gấp.",
               "2. Đăng ký qua cán bộ tín dụng; điều kiện và hạn mức do ngân hàng thẩm định."],
         luu_y="Em hẹn cán bộ tín dụng gọi tư vấn được."),
    dict(ma="gui_tiet_kiem", ten="Gửi tiết kiệm trong app", noi_o="làm trong app Ngân hàng A",
         tu_khoa="gui tiet kiem mo so tiet kiem tiet kiem online gui tien co ky han rut tiet kiem tat toan so",
         buoc=["1. Mở app, chọn “Tiết kiệm” rồi “Mở tiết kiệm trực tuyến”.",
               "2. Chọn kỳ hạn và số tiền, xem tiền lãi dự kiến.",
               "3. Xác thực bằng vân tay hoặc khuôn mặt."],
         luu_y="Hỏi em “lãi suất tiết kiệm 6 tháng” để xem bảng lãi suất. Rút trước hạn chỉ hưởng lãi không kỳ hạn."),
    dict(ma="mo_tai_khoan", ten="Mở tài khoản kinh doanh", noi_o="tại quầy",
         tu_khoa="mo tai khoan mo tai khoan kinh doanh them tai khoan tai khoan moi mo tai khoan cho con",
         buoc=["1. Ra quầy mang căn cước và giấy chứng nhận đăng ký hộ kinh doanh.",
               "2. Nhân viên mở tài khoản đúng tên hộ và cài app cho chị ngay tại quầy."],
         luu_y=f"Quầy làm việc {GIO_QUAY}."),
    dict(ma="lien_he", ten="Giờ làm việc, tổng đài, gặp nhân viên", noi_o="tổng đài hoặc quầy",
         tu_khoa="gio lam viec may gio mo cua so tong dai hotline lien he ngan hang dia chi quay",
         buoc=[f"1. Tổng đài {TONG_DAI_HIEN_THI}.",
               f"2. Quầy giao dịch: {GIO_QUAY}.",
               "3. Muốn gặp người thật ngay trong Zalo thì nhắn “gặp nhân viên”."],
         luu_y="Nhân viên thật không bao giờ hỏi mật khẩu hay mã xác thực."),
    dict(ma="sao_ke", ten="Xem và tải sao kê tài khoản (để đối chiếu, khai thuế)", noi_o="làm trong app Ngân hàng A",
         tu_khoa="sao ke xuat sao ke in sao ke lich su giao dich tai sao ke file excel csv doi chieu sao ke tai khoan",
         buoc=["1. Mở app Ngân hàng A, chọn “Lịch sử”.",
               "2. Chọn kỳ (hôm nay, 7 ngày, 30 ngày) và lọc tiền vào hoặc tiền ra.",
               "3. Bấm “Tải sao kê” để lưu file mở bằng Excel.",
               "4. Cần sao kê có dấu ngân hàng thì ra quầy giao dịch."],
         luu_y="Sao kê chỉ gồm tiền qua tài khoản, chưa gồm tiền mặt. Kê khai thuế thì xem trên eTax Mobile hoặc hỏi cơ quan thuế."),
    dict(ma="huy_lien_ket", ten="Tắt trợ lý, hủy liên kết Zalo", noi_o="làm trong app",
         tu_khoa="huy lien ket tat tro ly ngung dung tro ly bo lien ket rut lai dong y xoa du lieu",
         buoc=["1. Mở app, chọn “Trợ lý trên Zalo” rồi “Hủy liên kết”.",
               f"2. Khẩn cấp (mất máy, bị chiếm Zalo): gọi tổng đài {TONG_DAI} để khóa ngay."],
         luu_y="Hủy liên kết xong em không đọc dữ liệu tài khoản của chị nữa."),
]


def gon(cd):
    """Nội dung một chủ đề để trả cho mô hình / ghi vết (không có đường link)."""
    return dict(chu_de=cd["ten"], lam_o_dau=cd["noi_o"], cac_buoc=list(cd["buoc"]), luu_y=cd["luu_y"])


def trinh_bay(cd, g):
    """Câu trả lời mẫu (bộ quy tắc) cho một chủ đề; đổi cách gọi "chị" theo khách."""
    G = g[:1].upper() + g[1:]
    s = f"📖 **{cd['ten']}** ({cd['noi_o']}):\n" + "\n".join(cd["buoc"]) + f"\n\n⚠️ {cd['luu_y']}"
    s = s.replace("Chị ", G + " ").replace("chị", g)
    return s + f"\n\n_{CHI_HUONG_DAN} Cần người hỗ trợ, {g} nhắn “gặp nhân viên” hoặc gọi tổng đài {TONG_DAI}._"


class SoTayHuongDan:
    """Tìm chủ đề hướng dẫn bằng TF-IDF (từ + n-gram ký tự, chịu lỗi chính tả), giống kho điều khoản."""

    def __init__(self):
        self.docs = [bo_dau(c["ten"] + " " + c["tu_khoa"] + " " + c["tu_khoa"] + " " + " ".join(c["buoc"])) for c in SO_TAY]
        self.vw = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True).fit(self.docs)
        self.vc = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(self.docs)
        self.Mw, self.Mc = self.vw.transform(self.docs), self.vc.transform(self.docs)

    def tim(self, cau_hoi: str, k=2, nguong=0.12):
        q = bo_dau(str(cau_hoi))
        sc = 0.6 * cosine_similarity(self.vw.transform([q]), self.Mw)[0] + 0.4 * cosine_similarity(self.vc.transform([q]), self.Mc)[0]
        idx = sc.argsort()[::-1][:k]
        return [dict(SO_TAY[i], diem=float(sc[i])) for i in idx if sc[i] >= nguong]


@lru_cache(maxsize=1)
def so_tay():
    return SoTayHuongDan()


# ------------------------------------------------------------------ lãi suất tiết kiệm (GIẢ LẬP)
NGAY_AP_DUNG_LAI_SUAT = "1/12/2026"
LAI_SUAT_KHONG_KY_HAN = 0.001
LAI_SUAT_TIET_KIEM = {1: 0.030, 3: 0.034, 6: 0.046, 9: 0.047, 12: 0.052, 24: 0.054}  # %/năm, gửi trực tuyến, lãi cuối kỳ


def lai_suat(so_tien=None, ky_han_thang=None):
    """Bảng lãi suất giả lập; có số tiền và kỳ hạn thì tính tiền lãi cuối kỳ (lãi đơn, theo tháng)."""
    bang = [dict(ky_han=f"{t} tháng", lai_suat_hien_thi=f"{nv.pt(r)}%/năm") for t, r in LAI_SUAT_TIET_KIEM.items()]
    out = dict(bang_lai_suat=bang, khong_ky_han_hien_thi=f"{nv.pt(LAI_SUAT_KHONG_KY_HAN)}%/năm",
               ap_dung_tu=NGAY_AP_DUNG_LAI_SUAT,
               ghi_chu="Bảng giả lập của Ngân hàng A, gửi trực tuyến trong app, lãi trả cuối kỳ. Rút trước hạn chỉ hưởng lãi "
                       "không kỳ hạn. Em chỉ cung cấp thông tin, không mở sổ thay được.")
    if ky_han_thang is not None:
        t = int(ky_han_thang)
        if t not in LAI_SUAT_TIET_KIEM:
            out["loi_ky_han"] = "Chỉ có các kỳ hạn: " + ", ".join(f"{x} tháng" for x in LAI_SUAT_TIET_KIEM)
        else:
            out["ky_han_hoi"] = dict(ky_han=f"{t} tháng", lai_suat_hien_thi=f"{nv.pt(LAI_SUAT_TIET_KIEM[t])}%/năm")
            if so_tien:
                lai = round(int(so_tien) * LAI_SUAT_TIET_KIEM[t] * t / 12)
                out["tinh_lai"] = dict(so_tien_gui_hien_thi=nv.tien(so_tien), tien_lai_cuoi_ky_hien_thi=nv.tien(lai),
                                       tong_nhan_cuoi_ky_hien_thi=nv.tien(int(so_tien) + lai))
    return out


# ------------------------------------------------------------------ khoản tiền vào lạ
def xet_khoan_la(lich_su_so_tien, so_tien):
    """Khoản tiền vào có lạ so với nhịp bán của CHÍNH hộ không (chiêu "chuyển nhầm rồi gọi đòi lại").
    Lạ khi lớn hơn cả: 10 lần khoản điển hình (trung vị), 3 lần mức cao (phân vị 99) và 2 triệu đồng.
    Mỗi hộ một ngưỡng: 5 triệu là lạ với quán bún nhưng bình thường với sạp vải."""
    s = np.asarray(list(lich_su_so_tien), dtype=float)
    if len(s) < 30:
        return dict(bat_thuong=False, ly_do="chưa đủ lịch sử để so")
    trung_vi, p99 = float(np.median(s)), float(np.quantile(s, 0.99))
    nguong = max(10 * trung_vi, 3 * p99, 2_000_000)
    return dict(bat_thuong=bool(so_tien > nguong), trung_vi=int(round(trung_vi, -3)), nguong=int(round(nguong, -3)),
                gap_lan=int(round(so_tien / max(trung_vi, 1))))


# ------------------------------------------------------------------ danh mục việc trợ lý làm được
DANH_MUC = [
    ("💰", "Tiền vào", "“có khoản 150 ngàn vô chưa”, “sáng giờ bán được nhiêu”; gửi ảnh bill để em đối chiếu"),
    ("📊", "Tổng kết", "theo ngày, tuần, tháng, quý; một ngày cụ thể (“hôm 10/12”); so với hôm qua"),
    ("🧮", "Thu chi, lời lỗ", "“tháng này lời bao nhiêu”, “tháng này trả mối hết bao nhiêu”, “tiền điện tháng trước” (tính qua tài khoản)"),
    ("📒", "Sổ nợ khách", "“chị Ba nợ 200 ngàn”, “ai còn nợ”, “chị Ba trả rồi”; có khoản vào đúng số nợ em hỏi giúp"),
    ("👥", "Khách quen, mùa Tết", "“khách nào chuyển nhiều nhất”, “Tết năm ngoái bán được bao nhiêu”"),
    ("🔔", "Báo tiền vào", "“báo em khi có khoản từ 500 ngàn trở lên”; tổng kết mỗi tối"),
    ("⏰", "Nhắc lịch", "“thứ Sáu nhắc trả mối rau 3 triệu”, kể cả ngày âm lịch"),
    ("🏦", "Khoản vay, phí, lãi suất tiết kiệm", "khoản vay cần xác thực trong app"),
    ("📖", "Hướng dẫn dịch vụ", "in mã QR nhận tiền, loa báo tiền, chuyển tiền trong app, mất điện thoại, chuyển nhầm, vay vốn"),
    ("👤", "Gặp người thật", "nhắn “gặp nhân viên”, hoặc hẹn cán bộ tín dụng"),
]


def danh_muc(g, ben_thu_ba=False):
    dong = "\n".join(f"{bt} **{ten}**: {vd}" for bt, ten, vd in DANH_MUC)
    return (f"Em giúp được {g} những việc sau, cứ nhắn tự nhiên hoặc nói:\n{dong}\n\n"
            + ("_Em không chuyển tiền, không hỏi mật khẩu hay mã xác thực; chỉ gửi đường dẫn tới trang ngân hàng khi "
               f"{g} nhắn “kết nối ngân hàng”._" if ben_thu_ba else
               "_Em không chuyển tiền, không hỏi mật khẩu hay mã xác thực, không gửi link._"))
