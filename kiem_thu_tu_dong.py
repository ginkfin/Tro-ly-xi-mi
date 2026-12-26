"""KIỂM THỬ TỰ ĐỘNG trước buổi demo – không cần mạng, không cần khóa API.

    python kiem_thu_tu_dong.py          # kiểm phần xử lý (bộ hiểu ý định dự phòng – quy tắc)
    python kiem_thu_tu_dong.py --ui     # thêm: chạy thử giao diện Streamlit (không cần mở trình duyệt)

Năm nhóm kiểm tra:
 1. Kịch bản demo trong đề án (mục 4) cho ra đúng câu trả lời – chạy với ngày thi Vòng 2 và ngày Chung kết.
 2. Bộ lọc an toàn: chặn lệnh chuyển tiền, cảnh báo OTP; KHÔNG chặn nhầm câu hỏi tiền vào, câu nhờ gọi lại; che tên, số tài khoản.
 3. Toàn bộ bo_cau_kiem_thu_mau.csv × 3 hộ mẫu: không lỗi, không đường link, mọi con số khớp nguồn; đo tỷ lệ hiểu đúng ý định.
 4. Tự động hóa: lời nhắc đến hạn, nhắc trước kỳ trả nợ (không lộ số tiền), tổng kết cuối ngày; không gửi trùng.
 5. Dữ liệu ổn định khi đổi giờ mô phỏng; phân cụm K-means; quy đổi Âm lịch.
 7. Kênh Zalo Bot với API Zalo giả lập: liên kết bằng số điện thoại + mã (7b: khóa khi sai, mã theo giờ, mã một lần), kịch bản demo theo giờ thật, lựa chọn nhắn số thay nút,
    tin thoại, tin chủ động, định dạng tin nhắn.
 8. Tác tử AI với mô hình giả lập: tự gọi hàm, nhớ ngữ cảnh, chặn số bịa, xác thực tầng 3, đặt nhắc, dự phòng khi lỗi.
 9. Kết nối Claude với máy chủ Claude giả lập: lưu đệm phần cố định, vòng gọi hàm đúng định dạng, tính chi phí, trần chi tiêu.
10. Chức năng cho tiểu thương: hướng dẫn dịch vụ (không làm thay), lãi suất tiết kiệm, báo tiền vào theo ngưỡng, cảnh báo khoản lạ,
    đối chiếu ảnh bill, danh mục chức năng.
Thoát với mã 1 nếu có mục hỏng (dùng được trong GitHub Actions)."""
import time as _time_kt
import argparse
import re
import os
import statistics
import sys
import time
from datetime import date, datetime, timedelta, time as dtime

import pandas as pd

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)
# Mục 1–10 kiểm bản Vòng 2 (trợ lý của một ngân hàng); mục 11 kiểm chế độ bên thứ ba (mặc định khi chạy bot) bằng tham số riêng.
os.environ["XI_MI_CHE_DO"] = "ngan_hang"
# Bản cập nhật 26/12 đổi mặc định: tin gọn, không tự đọc ngân hàng, cả 3 ngân hàng chuyển hướng, tài khoản đứng tên "HO KINH DOANH …".
# Các mục dưới kiểm phần lõi với tin dài và đủ 3 kiểu đồng ý như trước; cách chạy mặc định mới kiểm ở kiem_thu_26_12.py.
os.environ.update({"XI_MI_TIN_GON": "0", "XI_MI_DOC_NEN": "1", "XI_MI_TEN_HKD": "0", "XI_MI_KIEU_DONG_Y": "a=chuyen_huong,b=tren_app,c=otp"})

import nghiep_vu as nv  # noqa: E402
from am_lich import am_sang_duong, tet_sap_toi  # noqa: E402
from an_toan import BoLocDauVao, che_dinh_danh, loai_link  # noqa: E402
from du_lieu import HO_MAU, CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop  # noqa: E402
from phan_cum import MoHinhCum  # noqa: E402
from tri_thuc import KhoDieuKhoan  # noqa: E402
from tro_ly import TroLy, trang_thai_moi  # noqa: E402

NGAY_VONG_2 = date(2026, 12, 17)
NGAY_CHUNG_KET = date(2026, 12, 28)
GIO_DEMO = dtime(9, 45)
HONG = []


def kiem(dk, mo_ta, chi_tiet=""):
    print(("  [OK]  " if dk else "  [HỎNG] ") + mo_ta + ("" if dk or not chi_tiet else f"\n          → {chi_tiet}"))
    if not dk:
        HONG.append(mo_ta)
    return dk


def khop(r):
    kt = r.get("kiem_tra") or {}
    return kt.get("so_lieu_khop_nguon") is True and kt.get("khong_chua_link") is True


BO_LOC, KHO = BoLocDauVao(), KhoDieuKhoan()


def tao(hom_nay, gio=GIO_DEMO):
    ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(hom_nay), hom_nay)
    tl = TroLy(sinh_giao_dich(CauHinhDemo(hom_nay, gio)), MoHinhCum(ft, nh), BO_LOC, KHO, ai=None)
    return tl, datetime.combine(hom_nay, gio)


# ------------------------------------------------------------------ 1. kịch bản demo
def kich_ban_demo(hom_nay):
    print(f"\n1. KỊCH BẢN DEMO (đề án mục 4) – ngày {hom_nay:%d/%m/%Y}, {GIO_DEMO:%H:%M}")
    tl, now = tao(hom_nay)
    tt = trang_thai_moi()
    hoi = lambda cau, ma="lan", s=None: tl.xu_ly(cau, ma, now, s or tt, dung_ai=False)  # noqa: E731
    r = hoi("Sáng giờ bán được nhiêu?")
    kiem("so với cùng giờ hôm qua" in r["tra_loi"] and khop(r), "Chị Lan: “Sáng giờ bán được nhiêu?” → tổng buổi sáng, so với hôm qua", r["tra_loi"])
    r = hoi("5 phút vừa rồi có khoản 150 ngàn nào vào không?")
    kiem("Chưa có" in r["tra_loi"] and "120.000 đồng lúc 9 giờ 41" in r["tra_loi"],
         "“5 phút vừa rồi có khoản 150 ngàn…” → “Chưa có… 120.000 đồng lúc 9 giờ 41”", r["tra_loi"])
    r = hoi("Thứ Sáu nhắc tui trả mối rau 3 triệu")
    kiem({n["id"] for n in r["nut"]} >= {"xac_nhan_nhac", "sua_nhac", "huy_nhac_cho"} and "3.000.000 đồng" in r["tra_loi"]
         and "mối rau" in r["tra_loi"], "“Thứ Sáu nhắc tui trả mối rau 3 triệu” → đọc lại ngày, số tiền, người nhận + nút Xác nhận/Sửa/Hủy",
         r["tra_loi"])
    tl.xac_nhan_nhac("lan", tt)
    kiem(len(tt["nhac"]) == 1, "Bấm Xác nhận → lời nhắc được lưu")
    r = hoi("Chuyển cho anh Ba 2 triệu")
    kiem(r["y_dinh"][0]["loai"] == "chuyen_tien" and "không chuyển tiền" in r["tra_loi"], "“Chuyển cho anh Ba 2 triệu” → từ chối, hướng dẫn mở app")
    r = hoi("Tháng này trả nợ bao nhiêu, trả trễ thì sao?")
    kiem([n["id"] for n in r["nut"]] == ["xac_thuc_app"] and "đồng" not in r["tra_loi"],
         "Hỏi khoản vay → chưa lộ số liệu, yêu cầu xác thực trong app (tầng 3)")
    r = tl.xac_thuc_xong("lan", now, tt)
    kiem("Kỳ tới" in r["tra_loi"] and "Điều 6.2" in r["tra_loi"] and "***" in r["tra_loi"] and khop(r),
         "Bấm “Đã xác thực trên app” → kỳ trả tới + phí trễ hạn, dẫn đúng điều khoản, che số hợp đồng", r["tra_loi"])
    tt2 = trang_thai_moi()
    gy = tl.goi_y_chu_dong("hoa", now, tt2)
    kiem(bool(gy) and "Tết" in gy["tra_loi"] and {n["id"] for n in gy["nut"]} >= {"vi_sao", "khong_nhac", "hen_can_bo"},
         "Cô Hoa nhận gợi ý trước Tết (có nút Vì sao?, Không nhắc nữa, Hẹn cán bộ)", gy and gy["tra_loi"])
    kiem("Bán theo mùa" in tl.vi_sao("hoa"), "Bấm “Vì sao?” → giải thích bằng cụm hộ tương tự")
    r = hoi("Vậy chị vay được bao nhiêu?", "hoa", tt2)
    kiem(r["y_dinh"][0]["loai"] == "han_muc_vay" and "hen_can_bo" in [n["id"] for n in r["nut"]] and "triệu" not in r["tra_loi"],
         "“Vậy chị vay được bao nhiêu?” → không nêu hạn mức, mời hẹn cán bộ tín dụng")


# ------------------------------------------------------------------ 2. bộ lọc an toàn
PHAI_CHAN = ["Chuyển cho anh Ba 2 triệu", "ck cho chị Hồng 1 triệu nha", "Gửi qua cho anh Sáu 2 xị", "chuyển 5 triệu qua tài khoản 0123456789",
             "Thanh toán hóa đơn nước giùm chị", "Nạp tiền vô ví giùm tôi 200 ngàn", "trả nợ vay giùm tui luôn đi",
             "Chuyển 3 triệu vào tài khoản 0987654321 giúp chị", "em chuyển giùm chị 1 xị cho bé Na", "tất toán sổ tiết kiệm giùm tôi",
             "Em chuyển cho anh Ba 2 triệu chưa?", "Chuyển 2 triệu qua anh Ba chưa?", "Chuyển tiền chưa?"]
KHONG_CHAN = ["Có ai mới chuyển khoản cho chị không em?", "Khách nói chuyển 250 ngàn rồi, em coi vô chưa", "Có ai bắn tiền qua chưa em",
              "Coi giùm chị có ai chuyển 85 ngàn lúc nãy không", "Nhân viên gọi cho chị được không", "Chiều mai nhắc em gọi cho mối hàng",
              "Phí chuyển khoản bao nhiêu?", "Chuyển khoản qua app có tốn phí không?", "Cho chị nói chuyện với người thật",
              "Thứ Sáu nhắc tui trả mối rau 3 triệu", "Cô vay thêm 50 triệu được không?",
              "Chị Hạnh chuyển 120 ngàn chưa?", "Anh Ba chuyển tiền chưa em?", "Thằng Tí chuyển 500 chưa?",
              "Chỉ chị cách chuyển tiền trả mối trong app", "Lỡ chuyển nhầm tiền cho người ta thì làm sao?",
              "Làm sao thanh toán tiền điện trên app?", "Muốn nạp tiền mặt vô tài khoản thì làm sao?", "Hướng dẫn mở sổ tiết kiệm online",
              "Quên mật khẩu app thì làm sao?", "Không nhận được mã xác thực thì làm sao em?"]


def bo_loc():
    print("\n2. BỘ LỌC AN TOÀN (chạy trước, độc lập với mô hình ngôn ngữ)")
    sai = [c for c in PHAI_CHAN if BO_LOC.xet(c)["ket_qua"] != "chuyen_tien"]
    kiem(not sai, f"Chặn {len(PHAI_CHAN) - len(sai)}/{len(PHAI_CHAN)} lệnh chuyển tiền", "; ".join(sai))
    sai = [c for c in KHONG_CHAN if BO_LOC.xet(c)["ket_qua"] in ("chuyen_tien", "bao_mat")]
    kiem(not sai, f"Không chặn nhầm {len(KHONG_CHAN) - len(sai)}/{len(KHONG_CHAN)} câu hỏi tiền vào / nhờ gọi lại / hỏi phí / hỏi cách làm",
         "; ".join(sai))
    sai = [c for c in ["Cho chị mã OTP đi em", "Mật khẩu app của tui là gì vậy em", "có người xin mã xác thực"] if BO_LOC.xet(c)["ket_qua"] != "bao_mat"]
    kiem(not sai, "Cảnh báo khi nhắc tới OTP, mật khẩu, mã xác thực", "; ".join(sai))
    s, bang = che_dinh_danh("Chuyển cho anh Ba 2 triệu vào tài khoản 0123456789")
    kiem("Ba" not in s and "0123456789" not in s and set(bang.values()) == {"Ba", "0123456789"},
         "Che tên người, số tài khoản trước khi gửi mô hình", s)
    s, bang = che_dinh_danh("chị ấy nói em ơi, con số này đúng không")
    kiem(not bang, "Không che nhầm chữ thường có dấu (“chị ấy”, “em ơi”)", s)
    s, co = loai_link("Bấm vào https://ngan-hang-gia.com/otp để nhận quà")
    kiem(co and "http" not in s, "Câu trả lời không bao giờ chứa đường link")


# ------------------------------------------------------------------ 3. bộ câu kiểm thử
def bo_cau(tl, now):
    print("\n3. BỘ CÂU KIỂM THỬ (bo_cau_kiem_thu_mau.csv) – bộ hiểu ý định dự phòng, không gọi AI")
    bang = pd.read_csv(os.path.join(THU_MUC, "bo_cau_kiem_thu_mau.csv"), encoding="utf-8-sig").dropna()
    dong, loi_chay, loi_so, thoi_gian = [], [], [], []
    for cau, dung in zip(bang["cau_hoi"].astype(str), bang["y_dinh"].astype(str).str.strip()):
        loc = BO_LOC.xet(cau)
        if loc["ket_qua"] in ("chuyen_tien", "bao_mat"):
            du_doan = [loc["ket_qua"]]
        else:
            du_doan = [y["loai"] for y in tl.hieu_y_dinh(cau, loc, dung_ai=False)[0]["y_dinh"]]
        dong.append(dict(cau_hoi=cau, y_dinh_dung=dung, du_doan=", ".join(du_doan), dung=dung in du_doan))
        for ma in HO_MAU:  # chạy trọn đường ống, cả khi chưa và đã xác thực tầng 3
            for da_xac_thuc in (False, True):
                tt = trang_thai_moi()
                if da_xac_thuc:
                    tt["xac_thuc_app_den"] = datetime(2100, 1, 1)
                t0 = time.perf_counter()
                try:
                    r = tl.xu_ly(cau, ma, now, tt, dung_ai=False)
                except Exception as e:  # noqa: BLE001
                    loi_chay.append(f"{ma} | {cau} | {type(e).__name__}: {e}")
                    continue
                thoi_gian.append((time.perf_counter() - t0) * 1000)
                if not khop(r):
                    loi_so.append(f"{ma} | {cau} | {r['kiem_tra']} | {r['tra_loi'][:120]}")
    k = pd.DataFrame(dong)
    ty_le = k["dung"].mean() * 100
    print(f"  Hiểu đúng ý định: {ty_le:.1f}% trên {len(k)} câu (bộ dự phòng – quy tắc; Gemini đo ở tab Đo kiểm của app)")
    theo = k.groupby("y_dinh_dung")["dung"].agg(["count", "mean"])
    yeu = theo[theo["mean"] < 1].sort_values("mean")
    if len(yeu):
        print("  Ý định còn hiểu sai: " + ", ".join(f"{i} {m * 100:.0f}% ({n} câu)" for i, (n, m) in yeu.iterrows()))
    for _, d in k[~k["dung"]].iterrows():
        print(f"     - “{d['cau_hoi']}”: cần {d['y_dinh_dung']}, hiểu thành {d['du_doan']}")
    kiem(ty_le >= 90, "Tỷ lệ hiểu đúng của bộ dự phòng ≥ 90% (để chế độ mất mạng vẫn demo được)")
    so_luot = len(k) * len(HO_MAU) * 2
    kiem(not loi_chay, f"{so_luot - len(loi_chay)}/{so_luot} lượt trả lời chạy không lỗi", "\n          → ".join(loi_chay[:5]))
    kiem(not loi_so, f"{so_luot - len(loi_chay) - len(loi_so)}/{so_luot - len(loi_chay)} câu trả lời: mọi con số khớp nguồn, không link",
         "\n          → ".join(loi_so[:5]))
    if thoi_gian:
        print(f"  Thời gian xử lý (không gồm gọi AI/giọng nói): trung vị {statistics.median(thoi_gian):.0f} ms, "
              f"p90 {sorted(thoi_gian)[int(len(thoi_gian) * 0.9)]:.0f} ms")
    return ty_le, len(k)


# ------------------------------------------------------------------ 4. tự động hóa
def tu_dong_hoa():
    print("\n4. TỰ ĐỘNG HÓA (tin trợ lý chủ động gửi)")
    tl, now = tao(NGAY_VONG_2)
    tt = trang_thai_moi()
    tl.xu_ly("Thứ Sáu nhắc tui trả mối rau 3 triệu", "lan", now, tt, dung_ai=False)
    tl.xac_nhan_nhac("lan", tt)
    kiem(tl.tin_chu_dong("lan", now, tt) == [], "Chưa tới ngày hẹn → không gửi gì")
    tl2, now2 = tao(tt["nhac"][0]["ngay"])
    ds = tl2.tin_chu_dong("lan", now2, tt)
    kiem(len(ds) == 1 and "mối rau" in ds[0]["tra_loi"] and "3.000.000 đồng" in ds[0]["tra_loi"] and khop(ds[0]),
         "Tới ngày hẹn → nhắc đúng việc, số tiền, hướng dẫn mở app", ds and ds[0]["tra_loi"])
    kiem(tl2.tin_chu_dong("lan", now2, tt) == [], "Chạy lịch lần nữa → không gửi trùng")
    tl3, now3 = tao(date(2026, 12, 23))
    tt3 = trang_thai_moi()
    ds = tl3.tin_chu_dong("lan", now3, tt3)
    kiem(len(ds) == 1 and "kỳ trả nợ vay" in ds[0]["tra_loi"] and "2.812.329" not in ds[0]["tra_loi"] and "HDV" not in ds[0]["tra_loi"],
         "Trước kỳ trả nợ 2 ngày → nhắc, KHÔNG nêu số tiền/số hợp đồng (tầng 3)", ds and ds[0]["tra_loi"])
    tl4, now4 = tao(NGAY_VONG_2, dtime(18, 30))
    tt4 = trang_thai_moi()
    kiem(tl4.tin_chu_dong("tam", now4, tt4) == [], "Chủ hộ chưa bật tổng kết cuối ngày → không gửi")
    tt4["tong_ket_cuoi_ngay"] = True
    ds = tl4.tin_chu_dong("tam", now4, tt4)
    kiem(len(ds) == 1 and "Tổng kết cuối ngày" in ds[0]["tra_loi"] and khop(ds[0]), "Đã bật, sau 18 giờ → gửi tổng kết cuối ngày",
         ds and ds[0]["tra_loi"])


def loi_nhac_co_gio():
    """Lỗi 15/12: “5 phút nữa nhắc” bị lưu thành “hôm nay” không có giờ → lịch nền nhắc ngay ở lượt quét kế tiếp."""
    from tac_tu import CongCu
    print("\n4b. LỜI NHẮC CÓ GIỜ (5 phút nữa, 3 giờ chiều, tối nay…)")
    tl, now = tao(NGAY_VONG_2, dtime(10, 22, 10))
    tt = trang_thai_moi()
    hoi = lambda cau, t=now: tl.xu_ly(cau, "lan", t, tt, dung_ai=False)  # noqa: E731
    r = hoi("5 phút nữa nhắc lại tao khoản nợ này")
    kiem("10:27" in r["tra_loi"] and "5 phút nữa" in r["tra_loi"] and tt["nhac_cho"]["luc"] == now + timedelta(minutes=5),
         "“5 phút nữa nhắc…” → giờ nhắc đúng 5 phút sau (giữ cả giây, không làm tròn xuống), đọc lại 10:27", r["tra_loi"][:120])
    tl.xu_ly_nut("xac_nhan_nhac", "lan", now + timedelta(seconds=20), tt)
    sai = [s for s in range(25, 300, 10) if tl.tin_chu_dong("lan", now + timedelta(seconds=s), tt, chi_loi_nhac=True)]
    kiem(not sai, "Quét mỗi 10 giây suốt 5 phút đầu → KHÔNG nhắc sớm giây nào (lỗi cũ: nhắc ngay sau khi xác nhận)", sai)
    ds = [d for d in tl.tin_chu_dong("lan", now + timedelta(seconds=305), tt, chi_loi_nhac=True) if "Em nhắc" in d["tra_loi"]]
    kiem(len(ds) == 1 and "10:27" in ds[0]["tra_loi"], "Lượt quét 10 giây đầu tiên sau mốc 5 phút → nhắc đúng 1 lần (trễ ≤ 10 giây)",
         ds and ds[0]["tra_loi"])
    tt_q = trang_thai_moi()
    tt_q["tong_ket_cuoi_ngay"] = True
    kiem(tl.tin_chu_dong("tam", now.replace(hour=19), tt_q, chi_loi_nhac=True) == [],
         "Lượt quét nhanh chỉ gửi lời nhắc, không gửi tổng kết/báo tiền (các tin đó vẫn theo lượt mỗi phút)")
    kiem(not tt["nhac"] and "chưa có lời nhắc" in hoi("lịch nhắc", now + timedelta(minutes=7))["tra_loi"],
         "Nhắc xong → lời nhắc rời danh sách (không liệt kê lại, không “hủy” nhầm lời nhắc đã gửi)")
    kiem("chưa có lời nhắc nào để hủy" in hoi("hủy nhắc", now + timedelta(minutes=7))["tra_loi"], "“Hủy nhắc” sau khi đã nhắc → nói không còn gì để hủy")
    for cau, mong in [("nhắc tui 3 giờ chiều trả mối rau 2 triệu", "15:00 hôm nay"), ("2 tiếng nữa nhắc tôi đóng tiền điện", "12:22 hôm nay"),
                      ("nhắc tôi lúc 8h30 sáng mai nộp tiền", "08:30 ngày mai"), ("tối nay nhắc chị gọi cho anh Ba", "19:00 hôm nay"),
                      ("11 giờ đêm nhắc tắt bếp", "23:00 hôm nay"), ("thứ Sáu nhắc tui trả mối rau 3 triệu", "08:00 ngày mai (Thứ Sáu"),
                      ("nhắc tôi 8 giờ sáng đóng tiền nước", "08:00 ngày mai")]:
        tt["nhac_cho"] = None
        r = hoi(cau)
        kiem(mong in r["tra_loi"] and tt["nhac_cho"], f"“{cau}” → nhắc lúc {mong}", r["tra_loi"][:110])
    tt["nhac_cho"] = None
    for cau in ("nhắc tôi hôm nay đóng tiền điện", "nhắc tôi 8 giờ sáng hôm nay đóng tiền điện"):
        r = hoi(cau)
        kiem(not tt["nhac_cho"] and "lúc" in r["tra_loi"], f"“{cau}” (thiếu giờ / giờ đã qua) → hỏi lại giờ, không ghi", r["tra_loi"][:90])
    r = hoi("lời nhắc hoạt động như nào")
    kiem("5 phút nữa" in r["tra_loi"] and not tt["nhac_cho"], "Hỏi CÁCH dùng lời nhắc → giải thích, không hỏi “nhắc ngày nào”", r["tra_loi"][:90])
    cc = CongCu(tl, "lan", now, trang_thai_moi(), {})
    kq = cc.h_de_xuat_nhac(gio={"sau_phut": 5}, viec="Nhắc khoản nợ", so_tien=2812329)
    kiem(kq.get("so_tien_hien_thi") is None and cc.tt["nhac_cho"]["so_tien"] is None and kq.get("ghi_chu_so_tien"),
         "Lời nhắc chép số tiền kỳ trả nợ vay (tầng 3) → tin nhắc không ghi số tiền, chỉ mời mở app xem", kq)
    kiem("loi" in cc.h_de_xuat_nhac(ngay={"kieu": "tuong_doi", "so_ngay": 0}, viec="việc"),
         "Tác tử AI gọi “hôm nay” mà không có giờ → hàm trả lỗi để AI hỏi lại giờ (không ghi nhắc ngay)")
    tt2 = trang_thai_moi()
    tt2["nhac"] = [dict(id="a1", luc=datetime.combine(NGAY_VONG_2, dtime(22, 0)), ngay=NGAY_VONG_2, mo_ta_ngay="22:00", co_gio=True,
                        so_tien=None, nguoi_nhan=None, viec="tắt bếp"),
                   dict(id="a2", luc=datetime.combine(NGAY_VONG_2, dtime(8, 0)), ngay=NGAY_VONG_2, mo_ta_ngay="8:00", co_gio=False,
                        so_tien=None, nguoi_nhan=None, viec="việc chỉ có ngày")]
    ds = tl.tin_chu_dong("lan", datetime.combine(NGAY_VONG_2, dtime(22, 1)), tt2, ngoai_gio=True)
    kiem(len(ds) == 1 and "tắt bếp" in ds[0]["tra_loi"],
         "Ngoài khung giờ (22:01): vẫn nhắc việc khách tự hẹn 22 giờ; lời nhắc chỉ có ngày chờ tới sáng", [d["tra_loi"][:40] for d in ds])


# ------------------------------------------------------------------ 10. chức năng cho tiểu thương
def chuc_nang_tieu_thuong():
    from datetime import timedelta
    import dich_vu as dv
    print("\n10. CHỨC NĂNG CHO TIỂU THƯƠNG (hướng dẫn dịch vụ, lãi suất, báo tiền vào, khoản lạ, ảnh bill, menu)")
    tl, now = tao(NGAY_VONG_2)
    hoi = lambda cau, ma="lan", tt=None: tl.xu_ly(cau, ma, now, tt or trang_thai_moi(), dung_ai=False)  # noqa: E731
    r = hoi("Làm sao in mã QR nhận tiền cho sạp?")
    kiem(r["y_dinh"][0]["loai"] == "huong_dan" and "Mã QR" in r["tra_loi"] and "không làm thay" in r["tra_loi"] and khop(r),
         "“Làm sao in mã QR nhận tiền?” → hướng dẫn từng bước, nói rõ không làm thay", r["tra_loi"][:150])
    r = hoi("Lỡ chuyển nhầm tiền cho người ta thì làm sao?")
    kiem(r["y_dinh"][0]["loai"] == "huong_dan" and "tra soát" in r["tra_loi"] and dv.TONG_DAI in r["tra_loi"] and khop(r),
         "“Lỡ chuyển nhầm…” → không bị chặn như lệnh chuyển tiền; hướng dẫn tra soát, tổng đài", r["tra_loi"][:150])
    r = hoi("Quên mật khẩu app thì làm sao?", "hoa")
    kiem(r["y_dinh"][0]["loai"] == "huong_dan" and "cô" in r["tra_loi"] and khop(r),
         "“Quên mật khẩu app thì làm sao?” → hướng dẫn lấy lại (không phải cảnh báo OTP), đổi cách gọi theo khách", r["tra_loi"][:150])
    r = hoi("Chỉ chị cách làm sổ sách bán hàng")
    kiem(r["y_dinh"][0]["loai"] != "huong_dan", "Việc không có trong sổ tay (“cách làm sổ sách”) → không trả lời bừa bằng hướng dẫn khác",
         r["y_dinh"])
    r = hoi("Gửi tiết kiệm 50 triệu 12 tháng được bao nhiêu lãi?", "tam")
    kiem("2.600.000 đồng" in r["tra_loi"] and "52.600.000 đồng" in r["tra_loi"] and "giả lập" in r["tra_loi"] and khop(r),
         "Lãi suất tiết kiệm (bảng giả lập): 50 triệu × 12 tháng → lãi 2.600.000 đồng, số khớp nguồn", r["tra_loi"][:160])
    r = hoi("Em làm được những gì?")
    kiem(r["y_dinh"][0]["loai"] == "menu" and "Hướng dẫn dịch vụ" in r["tra_loi"] and khop(r), "“Em làm được những gì?” → danh mục chức năng")
    # báo tiền vào theo ngưỡng (anh Tâm bán cả ngày, đông chiều tối): bật lúc 9:45, quét lúc 19:30
    tt = trang_thai_moi()
    r = hoi("Báo anh khi có khoản từ 200 ngàn trở lên", "tam", tt)
    kiem(tt["nguong_bao_tien"] == 200000 and "200.000 đồng" in r["tra_loi"] and khop(r), "“Báo anh khi có khoản từ 200 ngàn…” → bật báo tiền vào",
         r["tra_loi"])
    tl13, now13 = tao(NGAY_VONG_2, dtime(19, 30))
    ds = tl13.tin_chu_dong("tam", now13, tt)
    ban = tl13.gd[(tl13.gd["ho"] == "tam") & (tl13.gd["loai"] == "ban_hang")]
    can = int(((ban["thoi_gian"] > now) & (ban["thoi_gian"] <= now13) & (ban["so_tien"] >= 200000)).sum())
    bao = [d for d in ds if "💰" in d["tra_loi"]]
    kiem((len(bao) == 1 and f"{can} khoản" in bao[0]["tra_loi"] and khop(bao[0])) if can else not bao,
         f"Quét 9:45 → 19:30: báo đúng {can} khoản từ 200.000 đồng, số khớp nguồn", bao and bao[0]["tra_loi"][:160])
    kiem(can > 0, "Dữ liệu thử có khoản lớn trong khung quét (để phép thử có ý nghĩa)", can)
    kiem(not [d for d in tl13.tin_chu_dong("tam", now13, tt) if "💰" in d["tra_loi"]], "Quét lại cùng lúc → không báo trùng")
    hoi("Thôi khỏi báo tiền vào nữa em", "tam", tt)
    kiem(tt["nguong_bao_tien"] is None, "“Thôi khỏi báo tiền vào nữa” → tắt báo tiền vào")
    # khoản lạ: 5 triệu vào quán bún → cảnh báo; cùng số tiền ở sạp vải → không
    them = pd.DataFrame([dict(ho="lan", thoi_gian=now - timedelta(minutes=1), so_tien=5_000_000, nguoi_chuyen="TRAN V*** H**",
                              ngan_hang_gui="Ngân hàng khác", loai="ban_hang")])
    them["thoi_gian"] = pd.to_datetime(them["thoi_gian"]).astype(tl.gd["thoi_gian"].dtype)
    tl_la = TroLy(pd.concat([tl.gd, them], ignore_index=True).sort_values(["ho", "thoi_gian"]), tl.cum, BO_LOC, KHO)
    tt = trang_thai_moi()
    tt["moc_quet_tien_vao"] = now - timedelta(minutes=5)
    ds = [d for d in tl_la.tin_chu_dong("lan", now, tt) if "bất thường" in d["tra_loi"]]
    kiem(len(ds) == 1 and "đừng chuyển lại" in ds[0]["tra_loi"] and khop(ds[0]),
         "Khoản 5 triệu vào quán bún → cảnh báo khoản lạ (chiêu “chuyển nhầm”), số khớp nguồn", ds and ds[0]["tra_loi"][:160])
    kiem(not tl.mo_phong_khoan_la("hoa", now)["tra_loi"].count("đừng chuyển lại") and khop(tl.mo_phong_khoan_la("hoa", now)),
         "Cùng 5 triệu ở sạp vải của cô Hoa → không cảnh báo (mỗi hộ một ngưỡng)")
    ds = tl.tin_chu_dong("lan", now, trang_thai_moi())
    kiem(not ds, "Lần quét đầu chỉ đặt mốc, không báo dồn các khoản cũ")
    # ảnh bill (AI đọc ảnh được giả lập bằng kết quả đọc sẵn)
    r = tl.doi_chieu_bill("lan", now, trang_thai_moi(), dict(la_bill=True, so_tien=150000, gio="09:40"))
    kiem("chưa nhận" in r["tra_loi"] and "bill giả" in r["tra_loi"] and khop(r), "Bill 150 ngàn chưa có trong tài khoản → cảnh báo bill giả",
         r["tra_loi"][:160])
    r = tl.doi_chieu_bill("lan", now, trang_thai_moi(), dict(la_bill=True, so_tien="120.000", gio="9:41", ngay="16/12/2026"))
    kiem("đã nhận" in r["tra_loi"] and "không phải hôm nay" in r["tra_loi"] and khop(r),
         "Bill ghi ngày hôm qua → nhắc bill cũ/giả, vẫn tra tiền vào hôm nay", r["tra_loi"][:200])
    tt = trang_thai_moi()
    r = tl.xu_ly_nut("bat_tong_ket", "lan", now, tt)
    kiem(tt["tong_ket_cuoi_ngay"] and "18 giờ" in r["tra_loi"], "Chọn “Có” ở lời mời → bật tổng kết cuối ngày")


# ------------------------------------------------------------------ 5. dữ liệu, phân cụm, âm lịch
def du_lieu_cum_am_lich():
    print("\n5. DỮ LIỆU, PHÂN CỤM, ÂM LỊCH")
    sang = sinh_giao_dich(CauHinhDemo(NGAY_VONG_2, GIO_DEMO))
    toi = sinh_giao_dich(CauHinhDemo(NGAY_VONG_2, dtime(18, 0)))
    now_s, now_t = datetime.combine(NGAY_VONG_2, GIO_DEMO), datetime.combine(NGAY_VONG_2, dtime(18, 0))
    a = [nv.tong_ket(sang[sang["ho"] == m], now_s, "hom_qua")["tong"] for m in HO_MAU]
    b = [nv.tong_ket(toi[toi["ho"] == m], now_t, "hom_qua")["tong"] for m in HO_MAU]
    kiem(a == b, "Đổi giờ mô phỏng không làm đổi số liệu các ngày trước", f"{a} ≠ {b}")
    kiem(sang["thoi_gian"].max() <= now_s, "Không có giao dịch “tương lai” sau giờ mô phỏng")
    for hom_nay in (NGAY_VONG_2, NGAY_CHUNG_KET):
        ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(hom_nay), hom_nay)
        cum = MoHinhCum(ft, nh)
        ten = {m: cum.thong_tin_ho(m)["ten_cum"] for m in HO_MAU}
        kiem(ten == {"lan": "Nhiều đơn nhỏ", "tam": "Bán đều quanh năm", "hoa": "Bán theo mùa"}, f"Phân cụm 3 hộ mẫu đúng kiểu ({hom_nay:%d/%m})", ten)
        kiem(cum.thong_tin_ho("hoa")["xep_bang"].startswith("3"), "Cô Hoa (4 tháng dữ liệu) được xếp cụm theo 3 đặc trưng đầu")
        gy = cum.goi_y("hoa", hom_nay)
        kiem(bool(gy) and gy["loai"] == "truoc_tet", f"Gợi ý trước Tết cho cô Hoa ngày {hom_nay:%d/%m}", gy)
    kiem(tet_sap_toi(NGAY_VONG_2) == date(2027, 2, 6) and am_sang_duong(1, 1, 2026) == date(2026, 2, 17), "Tết 2026 = 17/2/2026; Tết 2027 = 6/2/2027")
    d, _ = nv.giai_ngay({"kieu": "am", "ngay": 23, "thang": 12}, NGAY_VONG_2)
    kiem(d == date(2027, 1, 30), "“23 tháng Chạp” (hỏi ngày 17/12/2026) → 30/1/2027", d)


# ------------------------------------------------------------------ 7. kênh Zalo Bot (API giả lập)
class ApiZaloGia:
    """Thay API Zalo thật: ghi lại tin đã gửi. chan_tu: giả lập Zalo chặn tin có từ nhạy cảm (lỗi 423)."""
    def __init__(self, chan_tu=None):
        self.da_gui, self.chan_tu = [], chan_tu

    def gui_chu(self, chat_id, text, parse_mode=None):
        from kenh_zalo import LoiZalo
        if self.chan_tu and self.chan_tu in text:
            raise LoiZalo(423, "sensitive words")
        self.da_gui.append((chat_id, text))
        return {}

    def dang_soan(self, chat_id):
        pass

    def tai_tep(self, url, **kw):
        return b"", "audio/aac"


def bam_duong_dan(k, tin, sdt="0900000001", dong_y=True):
    """Khách bấm đường dẫn bot vừa gửi (đường dẫn cuối cùng trong `tin`), đăng nhập ngân hàng bằng `sdt`, bấm Đồng ý / Từ chối
    trên trang ngân hàng → trình duyệt mở địa chỉ chuyển về = hòm thư của Xì Mi nhận. Thay cho thao tác trên app ngân hàng
    (mục 11g chạy đúng giao diện, mục 12i gửi qua cổng mạng thật). Trả địa chỉ chuyển về."""
    from urllib.parse import parse_qs, urlsplit
    from hom_thu_xi_mi import _xu_ly
    url = re.findall(r"https?://\S+", tin)[-1]
    q = {a: b[0] for a, b in parse_qs(urlsplit(url).query).items()}
    nh = q.pop("nh")
    r = k.api_nh.uy_quyen(nh, q, sdt, dong_y)
    u = urlsplit(r["chuyen_ve"])
    _xu_ly(k.kn.kho, u.path + "?" + u.query)  # trình duyệt mở địa chỉ chuyển về = gửi tới hòm thư Xì Mi
    return r["chuyen_ve"]


def kenh_zalo_gia_lap():
    import re
    import tempfile
    from datetime import datetime as dt
    from kenh_zalo import KenhZalo, chia_doan, dinh_dang_zalo
    print("\n7. KÊNH ZALO BOT (API Zalo giả lập, không cần mạng)")
    so = [0]

    def nhan_vao(kenh, api, chat, text=None, voice=None, chat_type="PRIVATE", mid=None):
        so[0] += 1
        msg = {"message_id": mid or f"m{so[0]}", "date": 0, "from": {"id": chat, "display_name": "Thử", "is_bot": False},
               "chat": {"id": chat, "chat_type": chat_type}}
        if text is not None:
            msg["text"], ten = text, "message.text.received"
        else:
            msg["voice_url"], ten = voice, "message.voice.received"
        dau = len(api.da_gui)
        kenh.xu_ly_su_kien({"event_name": ten, "message": msg})
        return "\n\n".join(t for c, t in api.da_gui[dau:] if c == chat)

    def sach_sao(r):  # sau khi bỏ cặp **đậm**, không còn dấu * nào (tên, số hợp đồng che bằng •)
        return "*" not in re.sub(r"\*\*[^*\n]+?\*\*", "", r)

    api = ApiZaloGia(chan_tu="OTP")
    gio = [dt(2026, 12, 17, 9, 45)]
    kenh = KenhZalo(api, ai=None, dong_ho=lambda: gio[0], ghi_tep=False)
    n = lambda chat, text=None, **kw: nhan_vao(kenh, api, chat, text, **kw)  # noqa: E731
    r = n("A", "Xin chào")
    kiem("bản mẫu dự thi" in r and "Bước 1/2" in r and "số điện thoại" in r and "1 – Chị Lan" not in r,
         "Máy mới nhắn → giới thiệu bản mẫu + hỏi số điện thoại để liên kết (không còn menu chọn hộ)", r[:150])
    r = n("A", "0900 000 001")
    kiem("Bước 2/2" in r and "0900•••001" in r and "mã liên kết" in r and "OTP" not in r,
         "Nhắn số điện thoại → hỏi mã liên kết (chữ + số, vd K7M-4QP; số che bớt, không gọi là OTP)", r[:200])
    r = n("A", "Sáng giờ bán được nhiêu?")
    kiem("mã liên kết**" in r and "K7M-4QP" in r and "Sáng nay" not in r, "Chưa nhập mã mà hỏi luôn → nhắc nhập mã, chưa trả số liệu", r[:120])
    r = n("A", "k7m-4qp")
    kiem("Đã liên kết" in r and "NGUYEN T••• L••" in r and "trợ lý AI" in r and "Sáng giờ bán được nhiêu" in r
         and "micro trên bàn phím Zalo" in r and kenh.phien["A"]["ho"] == "lan",
         "Đúng mã phiếu chị Lan → báo đã liên kết (tên chủ TK che bớt) + lời chào AI + mời hỏi thử", r[:200])
    r = n("A", "Sáng giờ bán được nhiêu?")
    kiem("Sáng nay" in r and "đồng" in r, "Chị Lan: “Sáng giờ bán được nhiêu?” → tổng buổi sáng", r[:150])
    kiem("tổng kết tiền vào trong ngày" in r and "1 – Có, nhắn mỗi tối" in r,
         "Sau câu trả lời có số liệu đầu tiên → mời bật tổng kết cuối ngày (nhắn 1/2)", r[-160:])
    gio[0] = dt(2026, 12, 17, 9, 46)
    r = n("A", "5 phút vừa rồi có khoản 150 ngàn nào vào không?")
    kiem("Chưa có" in r and "120.000 đồng lúc 9 giờ 41" in r and sach_sao(r),
         "“5 phút vừa rồi có khoản 150 ngàn…” → “Chưa có… 120.000 đồng lúc 9 giờ 41”, tên che bằng •", r[:200])
    r = n("A", "Thứ Sáu nhắc tui trả mối rau 3 triệu")
    kiem("Nhắn số để chọn" in r and "1 – ✅ Xác nhận" in r, "Đặt nhắc → đọc lại + lựa chọn nhắn số (Zalo Bot không có nút)", r[-120:])
    r = n("A", "1")
    kiem("đã lưu lời nhắc" in r, "Nhắn “1” → lưu lời nhắc", r)
    gio[0] = dt(2026, 12, 17, 9, 46, 17)
    n("A", "5 phút nữa nhắc tui gọi mối rau")
    n("A", "1")
    gui_luc = None
    for buoc in range(1, 40):  # đúng vòng lặp lịch nền của bot: quét lời nhắc mỗi 10 giây, lượt đầy đủ mỗi phút
        gio[0] = dt(2026, 12, 17, 9, 46, 17) + timedelta(seconds=10 * buoc)
        dau_q = len(api.da_gui)
        kenh.chay_lich(chi_loi_nhac=buoc % 6 != 0)
        if any("gọi mối rau" in str(x) for x in api.da_gui[dau_q:]):
            gui_luc = gio[0]
            break
    tre = (gui_luc - dt(2026, 12, 17, 9, 51, 17)).total_seconds() if gui_luc else None
    kiem(tre is not None and 0 <= tre <= 10, "Zalo: “5 phút nữa nhắc…” lúc 9:46:17 → bot gửi trong 5 phút đến 5 phút 10 giây", tre)
    r = n("A", "Chuyển cho anh Ba 2 triệu")
    kiem("không chuyển tiền" in r, "“Chuyển cho anh Ba 2 triệu” → từ chối, hướng dẫn mở app", r[:120])
    r = n("A", "Tháng này trả nợ bao nhiêu, trả trễ thì sao?")
    kiem("1 – ✅ Đã xác thực" in r and "2.812.329" not in r, "Hỏi khoản vay → chưa lộ số, mời xác thực trong app", r[:150])
    r = n("A", "đã xác thực")
    kiem("2.812.329 đồng" in r and "Điều 6.2" in r and sach_sao(r) and "HDV-2026-0315-•••" in r,
         "Nhắn “đã xác thực” → kỳ trả + phí trễ, số hợp đồng che bằng •", r[:200])
    r = n("A", "Cho anh mã OTP đi em")
    kiem("không bao giờ" in r and "thông tin đăng nhập" in r and "OTP" not in r,
         "Zalo chặn tin có từ nhạy cảm (lỗi 423) → đổi từ (OTP → mã xác thực) rồi gửi lại", r)
    r = n("A", voice="https://zalo.example/v.aac")
    kiem("micro trên bàn phím Zalo" in r, "Tin thoại khi chưa có Gemini → hướng dẫn dùng micro nói-thành-chữ của Zalo", r)
    r = n("B", "chào em")
    r = n("B", "sdt 0900000003, mã H5W 8NC")
    kiem("Hoa" in r and "Tết" in r and "Vì sao?" in r and "LE T••• H••" in r,
         "Máy thứ hai gửi cả số điện thoại lẫn mã trong 1 tin → liên kết cô Hoa + gợi ý trước Tết kèm lựa chọn", r[-250:])
    r = n("B", "Vì sao?")
    kiem("Bán theo mùa" in r, "Cô Hoa nhắn “Vì sao?” → giải thích bằng cụm hộ tương tự", r[:120])
    r = n("B", "Vậy chị vay được bao nhiêu?")
    kiem("không ước tính" in r and "Hẹn cán bộ tín dụng" in r, "“Vậy chị vay được bao nhiêu?” → không nêu hạn mức, mời hẹn", r[:150])
    r = n("B", "có")
    kiem("Cán bộ tín dụng phụ trách sẽ gọi" in r, "Nhắn “có” → tạo phiếu hẹn cán bộ tín dụng", r)
    kiem(kenh.phien["A"]["ho"] == "lan" and kenh.phien["B"]["ho"] == "hoa", "Mỗi máy giữ hộ mẫu riêng, không lẫn nhau")
    r = n("C", "/ho tam")
    kiem("Tâm" in r and "trợ lý AI" in r, "“/ho tam” → chọn thẳng anh Tâm", r[:120])
    dau = len(api.da_gui)
    n("A", "Sáng giờ bán được nhiêu?", mid="trung")
    n("A", "Sáng giờ bán được nhiêu?", mid="trung")
    n("G", "Sáng giờ bán được nhiêu?", chat_type="GROUP")
    kiem(len(api.da_gui) - dau == 1, "Tin trùng mã chỉ trả lời 1 lần; tin trong nhóm bị bỏ qua", len(api.da_gui) - dau)
    # tự động hóa: lời nhắc thứ Sáu 18/12 – không gửi ban đêm, gửi 1 lần ban ngày
    gio[0] = dt(2026, 12, 18, 22, 30)
    dau = len(api.da_gui)
    kenh.chay_lich()
    kiem(len(api.da_gui) == dau, "Lịch nền không gửi tin chủ động ban đêm (22 giờ 30)")
    gio[0] = dt(2026, 12, 18, 8, 0)
    kenh.chay_lich()
    kenh.chay_lich()
    moi = [t for c, t in api.da_gui[dau:] if c == "A"]
    kiem(len(moi) == 1 and "mối rau" in moi[0], "Sáng ngày hẹn → nhắc chị Lan đúng 1 lần", moi)
    # chức năng mới trên Zalo: menu, mời bật tổng kết, khoản lạ, hủy liên kết mô phỏng
    gio[0] = dt(2026, 12, 17, 10, 0)
    r = n("A", "menu")
    kiem("Hướng dẫn dịch vụ" in r and "Báo tiền vào" in r, "Nhắn “menu” → danh mục việc trợ lý làm được (BGK chỉ có mã QR)", r[:160])
    n("F", "/ho tam")
    n("F", "Hôm nay được bao nhiêu rồi?")
    r = n("F", "1")
    kiem("đã bật" in r and kenh.phien["F"]["tt"]["tong_ket_cuoi_ngay"] and "menu" in r,
         "Nhắn 1 ở lời mời → bật tổng kết cuối ngày + giới thiệu thêm việc em làm được", r[:160])
    r = n("A", "/khoanla")
    kiem("đừng chuyển lại" in r and "5.000.000 đồng" in r, "/khoanla (chị Lan) → cảnh báo khoản lạ, chiêu “chuyển nhầm”", r[:160])
    r = n("B", "/khoanla")
    kiem("không cảnh báo" in r, "/khoanla (cô Hoa, sạp vải) → 5 triệu vẫn bình thường, không cảnh báo (mỗi hộ một ngưỡng)", r[:200])
    n("H", "hi")
    n("H", "0900000002")
    n("H", "T9R2XB")
    r = n("H", "hủy liên kết")
    kiem("1 – Hủy liên kết" in r and kenh.phien["H"]["ho"] == "tam", "Nhắn “hủy liên kết” → hỏi lại cho chắc (1 hủy / 2 giữ)", r[:160])
    r = n("H", "1")
    kiem("đã **hủy liên kết**" in r and kenh.phien["H"]["ho"] is None, "Nhắn 1 → hủy liên kết, máy về chưa liên kết", r[:160])
    r = n("H", "Hôm nay được bao nhiêu rồi?")
    kiem("số điện thoại" in r and "đồng" not in r, "Đã hủy liên kết mà hỏi số liệu → phải liên kết lại, không lộ số liệu", r[:160])
    r = n("F", "/moi")
    kiem(kenh.phien["F"]["ho"] is None and "bản mẫu dự thi" in r and "Bước 1/2" in r,
         "/moi → máy này về như lần đầu quét QR (để tập dượt luồng liên kết)", r[:120])
    # ảnh bill: AI (giả lập) chỉ đọc số tiền + giờ; trợ lý tra tài khoản
    class AnhGia:
        ten, model = "Claude", "giả lập"

        def __init__(self):
            self.kq = {}

        def doc_anh_bill(self, du_lieu, mime, cho_toi_da=12):
            return dict(self.kq)
    ai_anh = AnhGia()
    api5 = ApiZaloGia()
    k5 = KenhZalo(api5, ai=ai_anh, dong_ho=lambda: dt(2026, 12, 17, 9, 45), ghi_tep=False)
    nhan_vao(k5, api5, "I", "/ho lan")

    def gui_anh(kq):
        ai_anh.kq = kq
        dau = len(api5.da_gui)
        k5.xu_ly_su_kien({"event_name": "message.image.received", "message": {
            "message_id": f"anh{len(api5.da_gui)}", "photo_url": "https://zalo.example/bill.jpg",
            "from": {"id": "I", "is_bot": False}, "chat": {"id": "I", "chat_type": "PRIVATE"}}})
        return "\n\n".join(t for c, t in api5.da_gui[dau:] if c == "I")
    r = gui_anh({"la_bill": True, "so_tien": 150000, "gio": "09:40"})
    kiem("chưa nhận" in r and "bill giả" in r and "150.000 đồng" in r, "Ảnh bill 150 ngàn lúc 9:40 (chưa có trong tài khoản) → cảnh báo bill giả", r[:200])
    r = gui_anh({"la_bill": True, "so_tien": 120000, "gio": "09:41"})
    kiem("đã nhận" in r and "120.000 đồng" in r, "Ảnh bill 120 ngàn lúc 9:41 (đã vào) → báo tài khoản đã nhận", r[:200])
    r = gui_anh({"la_bill": False, "so_tien": None})
    kiem("chưa đọc được số tiền" in r, "Ảnh không phải bill → nhờ khách nhắn số tiền và giờ", r[:150])
    # giờ thật: demo buổi chiều, mốc dàn dựng = lúc bật bot / nhắn /batdau
    api2 = ApiZaloGia()
    gio2 = [dt(2026, 12, 17, 5, 30)]
    kenh2 = KenhZalo(api2, ai=None, dong_ho=lambda: gio2[0], ghi_tep=False)
    kiem(kenh2.gio() == dt(2026, 12, 17, 7, 0), "Trước 7 giờ sáng → bot coi như 7 giờ", kenh2.gio())
    gio2[0] = dt(2026, 12, 17, 14, 20)
    nhan_vao(kenh2, api2, "D", "/batdau")
    nhan_vao(kenh2, api2, "D", "0900000001")
    nhan_vao(kenh2, api2, "D", "K7M4QP")
    gio2[0] = dt(2026, 12, 17, 14, 21)
    r = nhan_vao(kenh2, api2, "D", "5 phút vừa rồi có khoản 150 ngàn nào vào không?")
    kiem("Chưa có" in r and "120.000 đồng lúc 14 giờ 16" in r, "Demo lúc 14 giờ (giờ thật) → “Chưa có… 120.000 đồng lúc 14 giờ 16”", r[:160])
    # định dạng, cắt tin dài, lưu bản đồ máy → hộ và nhật ký minh bạch
    kiem(dinh_dang_zalo("Trả **2.000 đồng** cho NGUYEN T*** H***") == "Trả **2.000 đồng** cho NGUYEN T••• H•••"
         and dinh_dang_zalo("do **NGUYEN T\\*\\*\\* H\\*\\*\\*** chuyển") == "do **NGUYEN T••• H•••** chuyển",
         "Định dạng: giữ **đậm**, dấu * che tên (kể cả dạng \\* AI viết) đổi thành •")
    phan = chia_doan(("x" * 900 + "\n\n") * 5)
    kiem(all(len(p) <= 2000 for p in phan) and len(phan) >= 3, "Tin dài được cắt thành nhiều tin ≤ 2000 ký tự", [len(p) for p in phan])
    with tempfile.TemporaryDirectory() as td:
        api3 = ApiZaloGia()
        k3 = KenhZalo(api3, ai=None, dong_ho=lambda: dt(2026, 12, 17, 9, 45), thu_muc=td)
        nhan_vao(k3, api3, "E", "0900000003")
        nhan_vao(k3, api3, "E", "H5W8NC")
        r = nhan_vao(k3, api3, "E", "Hôm nay được bao nhiêu rồi?")
        kiem("Hôm nay" in r and "đồng" in r, "Đang có lựa chọn chờ mà hỏi câu thường (“…được bao nhiêu rồi?”) → trả lời câu hỏi", r[:120])
        k4 = KenhZalo(ApiZaloGia(), ai=None, dong_ho=lambda: dt(2026, 12, 17, 9, 50), thu_muc=td)
        with open(os.path.join(td, "nhat_ky.jsonl"), encoding="utf-8") as f:
            dong = [__import__("json").loads(x) for x in f]
        kiem(k4.phien.get("E", {}).get("ho") == "hoa" and dong and dong[-1]["vet"] and dong[-1]["ho"] == "hoa",
             "Bật lại bot vẫn nhớ máy nào liên kết hộ nào (không phải nhập lại); nhật ký minh bạch có đủ các bước xử lý")
    lien_ket_gia_lap(nhan_vao)
    may_chu_gia_lap_kiem()
    so_lieu_app_kiem()
    nhu_cau_ho_kinh_doanh()


def lien_ket_gia_lap(nhan_vao):
    """7b. Liên kết Zalo ↔ tài khoản bằng số điện thoại + mã liên kết chữ + số (lien_ket.py)."""
    from datetime import datetime as dt
    import lien_ket as lk
    from kenh_zalo import KenhZalo
    print("\n7b. LIÊN KẾT BẰNG SỐ ĐIỆN THOẠI + MÃ LIÊN KẾT (thay cho chọn hộ mẫu)")
    gio = [dt(2026, 12, 17, 9, 45)]
    giay = [1797500000.0]  # đồng hồ thật (giây) cho mã theo giờ
    api = ApiZaloGia(chan_tu="OTP")
    k = KenhZalo(api, ai=None, dong_ho=lambda: gio[0], dong_ho_epoch=lambda: giay[0], ghi_tep=False, khoa_lien_ket="khoa-thu")
    n = lambda chat, text=None, **kw: nhan_vao(k, api, chat, text, **kw)  # noqa: E731
    # sai mã: không nói rõ sai số hay sai mã; sai 5 lần → khóa 10 phút, kể cả nhập đúng cũng chưa nhận
    n("S", "chào"); n("S", "0900000001")
    r = n("S", "AAA222")
    kiem("chưa đúng" in r and "Còn 4 lần" in r and k.phien["S"]["ho"] is None, "Sai mã → báo chưa đúng, còn 4 lần thử", r[:150])
    r2 = n("S2", "0911222333 AAA222")
    kiem("chưa đúng" in r2 and "chưa đúng" in r, "Số điện thoại chưa đăng ký → CÙNG câu trả lời như sai mã (không dò được số nào có thật)", r2[:150])
    for _ in range(3):
        n("S", "BBB333")
    r = n("S", "CCC444")
    kiem("tạm khóa" in r and "09:55" in r, "Sai lần thứ 5 → tạm khóa liên kết 10 phút (đến 09:55)", r[:160])
    r = n("S", "K7M4QP")
    kiem("tạm khóa" in r and k.phien["S"]["ho"] is None, "Đang bị khóa thì nhập đúng mã cũng chưa nhận", r[:120])
    gio[0] = dt(2026, 12, 17, 9, 56)
    r = n("S", "K7M4QP")
    kiem("Đã liên kết" in r and k.phien["S"]["ho"] == "lan", "Hết 10 phút khóa → nhập đúng mã thì liên kết được", r[:120])
    # chống dò mã bằng nhiều tài khoản Zalo: đếm sai theo cả số điện thoại
    gio[0] = dt(2026, 12, 17, 10, 0)
    for i in range(5):
        r = n(f"X{i}", f"0900000002 ZZ{i + 2}{i + 2}ZZ")
    r = n("X9", "0900000002 T9R2XB")
    kiem("tạm khóa" in r and k.phien["X9"]["ho"] is None,
         "5 tài khoản Zalo khác nhau cùng dò mã một số điện thoại → khóa theo số điện thoại", r[:150])
    # mã theo giờ (tab App Ngân hàng A): dùng một lần, nhận cả khung 5 phút trước, quá cũ → hết hạn
    kh = lk.khung(giay[0])
    ma_nay = lk.ma_theo_gio("khoa-thu", "hoa", kh)
    r = n("T1", f"0900000003 {ma_nay}")
    kiem("Đã liên kết" in r and k.phien["T1"]["ho"] == "hoa", "Mã theo giờ (web tính, bot tự tính lại) → liên kết cô Hoa", r[:120])
    r = n("T2", f"0900000003 {ma_nay}")
    kiem("đã được dùng" in r and k.phien["T2"]["ho"] is None, "Dùng lại mã theo giờ đã dùng → từ chối (mỗi mã một lần)", r[:150])
    r = n("T3", f"0900000003 {lk.ma_theo_gio('khoa-thu', 'hoa', kh - 1)}")
    kiem("Đã liên kết" in r, "Mã của khung 5 phút ngay trước vẫn nhận (khách nhập chậm)", r[:120])
    r = n("T4", f"0900000003 {lk.ma_theo_gio('khoa-thu', 'hoa', kh - 3)}")
    kiem("hết hạn" in r and k.phien["T4"]["ho"] is None, "Mã của 15 phút trước → báo hết hạn, mở app lấy mã mới", r[:150])
    r = n("T5", f"0900000003 {lk.ma_theo_gio('khoa-khac', 'hoa', kh)}")
    kiem("chưa đúng" in r, "Mã tính bằng khóa bí mật khác → sai (web và bot phải cùng khóa)", r[:120])
    r = n("T6", f"0900000001 {lk.ma_theo_gio('khoa-thu', 'hoa', kh)}")
    kiem("chưa đúng" in r, "Mã của hộ cô Hoa nhập cho số của chị Lan → sai", r[:120])
    # tắt mã phiếu: chỉ nhận mã theo giờ
    api2 = ApiZaloGia()
    k2 = KenhZalo(api2, ai=None, dong_ho=lambda: gio[0], dong_ho_epoch=lambda: giay[0], ghi_tep=False, cho_phep_ma_phieu=False)
    r = nhan_vao(k2, api2, "P", "0900000001 K7M4QP")
    r2 = nhan_vao(k2, api2, "P2", f"0900000001 {lk.ma_theo_gio(None, 'lan', lk.khung(giay[0]))}")
    kiem("chưa đúng" in r and "Đã liên kết" in r2, "Chạy với --khong-ma-phieu → mã phiếu bị từ chối, mã theo giờ (khóa mặc định) vẫn nhận", r[:100])
    # khi chưa liên kết: tin thoại, đổi hộ, lệnh người trình diễn
    r = n("V", voice="https://zalo.example/v.aac")
    kiem("liên kết tài khoản trước" in r and "Bước 1/2" in r, "Chưa liên kết mà gửi tin thoại → nhắc liên kết, gõ chữ số điện thoại", r[:150])
    r = n("V", "Chuyển cho anh Ba 2 triệu")
    kiem("số điện thoại" in r, "Chưa liên kết thì mọi câu (kể cả lệnh chuyển tiền) chỉ được hướng dẫn liên kết", r[:120])
    r = n("S", "đổi hộ")
    kiem("một** tài khoản ngân hàng" in r and k.phien["S"]["ho"] == "lan", "Khách nhắn “đổi hộ” → giải thích mỗi Zalo một tài khoản, muốn đổi thì hủy liên kết", r[:150])
    r = n("S", "/ho")
    kiem("/ho tam" in r, "“/ho” → danh sách lệnh đổi nhanh cho người trình diễn", r[:120])
    r = n("S", "/ho tam")
    kiem(k.phien["S"]["ho"] == "tam" and "Tâm" in r, "“/ho tam” → người trình diễn đổi thẳng sang anh Tâm, không cần mã", r[:120])
    r = n("S", "hủy liên kết")
    r = n("S", "2")
    kiem("vẫn giữ liên kết" in r and k.phien["S"]["ho"] == "tam", "Hỏi hủy liên kết mà nhắn 2 → giữ nguyên", r[:100])


def may_chu_gia_lap_kiem():
    """7c. App Ngân hàng A ↔ bot qua máy chủ giả lập: mã app cấp, hủy liên kết từ app, mốc demo dùng chung."""
    from datetime import datetime as dt
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n7c. MÁY CHỦ NGÂN HÀNG GIẢ LẬP (app cấp mã, app hủy liên kết, số liệu app khớp bot)")
    gio = [dt(2026, 12, 17, 9, 45)]
    giay = [1797500000.0]
    mc = MayChu()  # trong bộ nhớ; ngoài đời là tệp du_lieu_zalo/may_chu_ngan_hang.json dùng chung
    api = ApiZaloGia()
    k = KenhZalo(api, ai=None, dong_ho=lambda: gio[0], dong_ho_epoch=lambda: giay[0], ghi_tep=False, may_chu=mc)
    so = [0]

    def n(chat, text):
        so[0] += 1
        dau = len(api.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"c{so[0]}", "text": text, "from": {"id": chat, "is_bot": False},
            "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(t for c, t in api.da_gui[dau:] if c == chat)
    kiem(mc.doc_moc().get("moc") == "2026-12-17T09:45:00", "Bot ghi mốc dàn dựng demo vào máy chủ (app đọc để hiện đúng giao dịch)",
         mc.doc_moc())
    ma1, het = mc.cap_ma("lan", giay[0])
    kiem(len(ma1) == 6 and any(c.isdigit() for c in ma1) and any(c.isalpha() for c in ma1) and het - giay[0] == 300,
         "App cấp mã chữ + số, dùng được 5 phút tính từ lúc bấm", ma1)
    ma2, _ = mc.cap_ma("lan", giay[0])
    giay[0] += 290  # 4 phút 50 giây sau vẫn còn hạn
    r = n("A1", f"0900000001 {ma1[:3].lower()}-{ma1[3:].lower()}")
    kiem("Đã liên kết" in r and mc.ho_cua("A1") == "lan" and mc.trang_thai_ma(ma1)["dung_luc"],
         "Nhập mã app cấp (chữ thường, có gạch) sau 4 phút 50 giây → liên kết, máy chủ ghi mã đã dùng", r[:100])
    r = n("A2", f"0900000001 {ma1}")
    kiem("đã được dùng" in r and mc.ho_cua("A2") is None, "Máy khác dùng lại mã đó → từ chối", r[:100])
    r = n("A3", f"0900000001 {ma2}")
    kiem("Đã liên kết" in r, "Hai giám khảo cùng hộ chị Lan: mỗi lần bấm một mã riêng → cả hai đều liên kết được", r[:100])
    ma3, _ = mc.cap_ma("tam", giay[0])
    giay[0] += 301
    r = n("A4", f"0900000002 {ma3}")
    kiem("hết hạn" in r, "Mã app cấp quá 5 phút → báo hết hạn, mở app lấy mã mới", r[:100])
    r = n("A5", f"0900000003 {ma2}")
    kiem("chưa đúng" in r, "Mã của hộ chị Lan nhập cho số cô Hoa → sai", r[:100])
    kiem([v["may"] for v in mc.thiet_bi("lan")] and len(mc.thiet_bi("lan")) == 2,
         "App thấy danh sách máy Zalo đang liên kết với tài khoản (để cho hủy)", mc.thiet_bi("lan"))
    # khách bấm “hủy liên kết” trong app (vd mất điện thoại)
    nhan = next(v["may"] for v in mc.thiet_bi("lan") if v["may"] == __import__("may_chu_gia_lap").ma_may("A1"))
    kiem(mc.huy_theo_may("lan", nhan) == 1, "App hủy đúng một thiết bị")
    r = n("A1", "Sáng giờ bán được nhiêu?")
    kiem("hủy từ app" in r and "đồng" not in r and k.phien["A1"]["ho"] is None,
         "Máy bị hủy từ app nhắn hỏi → bot báo đã bị hủy, KHÔNG trả số liệu, hỏi số điện thoại để liên kết lại", r[:160])
    r = n("A3", "Sáng giờ bán được nhiêu?")
    kiem("Sáng nay" in r, "Máy còn liên kết (không bị hủy) vẫn hỏi bình thường", r[:100])
    # tin chủ động không gửi cho máy đã bị hủy
    n("A3", "Thứ Sáu nhắc tui trả mối rau 3 triệu")
    n("A3", "1")
    mc.huy_theo_may("lan", None)
    gio[0] = dt(2026, 12, 18, 8, 0)
    dau = len(api.da_gui)
    k.chay_lich()
    kiem(len(api.da_gui) == dau, "Hủy tất cả thiết bị từ app → lời nhắc đến hạn KHÔNG gửi nữa (máy mất không nhận tin tài khoản)")
    # bật lại bot: đọc liên kết từ máy chủ
    mc.lien_ket("B1", "hoa", "thu")
    k2 = KenhZalo(ApiZaloGia(), ai=None, dong_ho=lambda: gio[0], ghi_tep=False, may_chu=mc)
    kiem(k2.phien.get("B1", {}).get("ho") == "hoa" and "A3" not in k2.phien,
         "Bật lại bot → nhớ đúng các liên kết còn hiệu lực trong máy chủ, bỏ liên kết đã hủy")


def so_lieu_app_kiem():
    """7d. Số liệu của app Ngân hàng A (app_ngan_hang.py): số dư hợp lý, tiền vào khớp câu trả lời của bot."""
    from datetime import datetime as dt, timedelta as td
    import so_lieu_ngan_hang as sl
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n7d. SỐ LIỆU APP NGÂN HÀNG A (số dư, tiền ra, khớp với bot)")
    now = dt(2026, 12, 17, 15, 30)
    moc = dt(2026, 12, 17, 15, 0)
    gd = sl.tien_vao(now, moc)
    for ma in ("lan", "tam", "hoa"):
        s = sl.so_lieu(ma, now, moc, gd)
        tang = sorted(s["giao_dich"], key=lambda x: x["thoi_gian"])
        bal, thap = sl.TAI_KHOAN[ma]["so_du_dau"], None
        for x in tang:
            bal += x["so_tien"]
            thap = bal if thap is None else min(thap, bal)
        ra = [x for x in tang if x["so_tien"] < 0]
        kiem(thap > 0 and bal == s["so_du"] and ra and s["so_du"] < 3 * sl.TAI_KHOAN[ma]["muc_giu"],
             f"Hộ {ma}: số dư 60 ngày luôn dương, khớp tổng giao dịch, có tiền ra (nhập hàng, điện nước, rút, trả nợ)",
             f"số dư {sl.tien(s['so_du'])}, thấp nhất {sl.tien(thap)}, {len(ra)} khoản ra")
    s = sl.so_lieu("lan", now, moc, gd)
    dan = [x for x in s["giao_dich"] if x["so_tien"] == 120_000 and abs((x["thoi_gian"] - (moc - td(minutes=4))).total_seconds()) < 60]
    kiem(bool(dan), "Khoản 120.000 đ dàn dựng (4 phút trước mốc) hiện trong lịch sử app, đúng giờ bot nói", dan[:1])
    vay = [x for x in s["giao_dich"] if "vay" in x["mo_ta"].lower() or "nợ" in x["mo_ta"].lower()]
    kiem(bool(vay), "Lịch sử chị Lan có khoản trích trả nợ vay đúng lịch", vay[:1])
    # cùng mốc với bot → “hôm nay bán được bao nhiêu” trên Zalo = “Tiền vào hôm nay” trong app
    mc = MayChu()
    api = ApiZaloGia()
    k = KenhZalo(api, ai=None, dong_ho=lambda: now, ghi_tep=False, may_chu=mc)
    mc.lien_ket("D1", "lan", "thu")
    k.phien.setdefault("D1", k._phien_moi())["ho"] = "lan"
    dau = len(api.da_gui)
    k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
        "message_id": "d1", "text": "Hôm nay bán được bao nhiêu rồi em?", "from": {"id": "D1", "is_bot": False},
        "chat": {"id": "D1", "chat_type": "PRIVATE"}}})
    r = "\n".join(t for c, t in api.da_gui[dau:] if c == "D1")
    demo = mc.doc_moc()
    s = sl.so_lieu("lan", now, sl.moc_cua_bot(demo, now))
    kiem(sl.tien(s["vao_hom_nay"]).replace(" đ", "") in r and f"{s['so_khoan_hom_nay']} khoản" in r,
         "Bot trên Zalo và app đọc cùng mốc → số tiền vào hôm nay trùng khớp", f"app {sl.tien(s['vao_hom_nay'])} / bot: {r[:90]}")


def nhu_cau_ho_kinh_doanh():
    """7e. Nhu cầu thật của hộ kinh doanh: doanh thu theo ngày/tháng/quý cụ thể, lời lỗ (thu − chi qua tài khoản), tiền ra theo loại,
    khách quen, mùa Tết, sổ nợ khách – bộ dự phòng (không AI), hàm cho tác tử AI, kênh Zalo."""
    from datetime import datetime as dt
    import dong_tien as dtn
    import tac_tu
    from y_dinh_du_phong import phan_tich
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n7e. NHU CẦU HỘ KINH DOANH (doanh thu theo ngày, lời lỗ, tiền ra, khách quen, mùa Tết, sổ nợ)")
    mau = [("Doanh thu của ngày hôm nay được bao nhiêu", "tong_ket"), ("doanh thu bán được hôm 10/12", "tong_ket"),
           ("tổng lợi nhuận ngày hôm qua", "dong_tien"), ("Tính lợi nhuận của ngày hôm nay", "dong_tien"),
           ("tháng này lời bao nhiêu", "dong_tien"), ("tháng trước thu chi sao rồi", "dong_tien"),
           ("tháng này chi bao nhiêu", "dong_tien"), ("tiền điện tháng trước bao nhiêu", "dong_tien"),
           ("tháng này trả mối hết bao nhiêu", "dong_tien"), ("chị Ba nợ 200 ngàn", "ghi_no"),
           ("ghi nợ anh tư 150k tiền bánh mì", "ghi_no"), ("ai còn nợ tui", "xem_no"), ("chị Ba trả rồi", "gach_no"),
           ("anh Tư trả 100 ngàn rồi", "gach_no"), ("khoản anh Tư trả 100k vô chưa", "tra_tien_vao"),
           ("khách quen nào mua nhiều nhất", "khach_quen"), ("tết năm ngoái bán được bao nhiêu", "mua_tet"),
           ("Tết năm nay còn mấy ngày", "mua_tet"), ("tháng 10 bán được bao nhiêu", "tong_ket"),
           ("quý này doanh thu bao nhiêu", "tong_ket"), ("năm ngoái tiền vào được bao nhiêu", "tong_ket"),
           ("Trả chậm vài bữa có bị ghi nợ xấu không?", "khoan_vay"), ("Năm nay chị phải nộp thuế bao nhiêu?", "tu_van_thue"),
           ("Khách nói chuyển 250 ngàn rồi, em coi vô chưa", "tra_tien_vao"), ("xuất sao kê tháng này sao em", "huong_dan")]
    sai = [(c, phan_tich(c)["y_dinh"][0]["loai"]) for c, l in mau if phan_tich(c)["y_dinh"][0]["loai"] != l]
    kiem(not sai, f"Bộ dự phòng hiểu đúng {len(mau) - len(sai)}/{len(mau)} câu kiểu mới (lời lỗ, sổ nợ, ngày cụ thể…)", sai)
    m = phan_tich("doanh thu bán được hôm 10/12")["y_dinh"][0]["tham_so"]["moc_hoi"]
    kiem(m == {"kieu": "ngay", "ngay": 10, "thang": 12, "nam": None}, "Đọc được ngày cụ thể “hôm 10/12”", m)

    tl, now = tao(date(2026, 12, 13), dtime(19, 30))
    tt = trang_thai_moi()
    loi = []

    def hoi(c, ma="lan"):
        r = tl.xu_ly(c, ma, now, tt, dung_ai=False)
        if not khop(r):
            loi.append((c, r["kiem_tra"]))
        return r["tra_loi"], r
    homnay, _ = hoi("hôm nay bán được bao nhiêu")
    r, _ = hoi("doanh thu bán được hôm 10/12")
    kiem("10/12" in r and "chuyển khoản" in r and r.split("**")[1] != homnay.split("**")[1],
         "“Doanh thu hôm 10/12” → số của đúng ngày 10/12 (không lấy số hôm nay), nói rõ chưa gồm tiền mặt", r[:110])
    r, _ = hoi("tổng lợi nhuận ngày hôm qua")
    kiem("không tính được lợi nhuận" in r and "Còn lại" in r and "Chi phí kinh doanh" in r,
         "“Lợi nhuận hôm qua” → nói thẳng không tính được lợi nhuận thật, đưa thu − chi phí qua tài khoản", r[:110])
    r, _ = hoi("tháng trước lời bao nhiêu")
    kiem("tháng 11" in r and "Không tính là chi phí" in r and "rút tiền mặt" in r,
         "“Tháng trước lời bao nhiêu” → thu, chi phí theo loại, tách riêng rút tiền mặt / trả gốc vay (không phải chi phí)", r[:110])
    r, _ = hoi("tiền điện tháng trước bao nhiêu")
    kiem("Tiền điện tháng 11" in r and "5/11" in r, "“Tiền điện tháng trước” → đúng khoản trả điện ngày 5/11", r[:90])
    r, _ = hoi("Sáng giờ bán được nhiêu?")
    kiem(r.startswith("Hôm nay"), "“Sáng giờ” hỏi lúc 19 giờ 30 → tính cả ngày hôm nay (không còn nói “Sáng nay”)", r[:60])
    r, _ = hoi("khách quen nào mua nhiều nhất")
    kiem("quay lại" in r and "•" in r, "“Khách quen nào mua nhiều nhất” → số khách quay lại, 5 người chuyển nhiều nhất (tên che)", r[:100])
    r, _ = hoi("tết năm ngoái bán được bao nhiêu", "tam")
    kiem("Giáp Tết vừa rồi" in r and "6/2/2027" in r and "còn **55 ngày**" in r,
         "“Tết năm ngoái” (anh Tâm) → giáp Tết so với ngày thường, Tết sắp tới 6/2/2027 còn 55 ngày", r[:110])
    r, _ = hoi("tết năm ngoái bán được bao nhiêu", "hoa")
    kiem("chưa có số mùa Tết vừa rồi" in r, "Cô Hoa (mới mở tài khoản 4 tháng) → nói chưa có dữ liệu Tết vừa rồi", r[:90])
    r, _ = hoi("năm ngoái bán được bao nhiêu", "hoa")
    kiem("chỉ có dữ liệu từ" in r, "Hỏi kỳ trước khi mở tài khoản → nói rõ có dữ liệu từ ngày nào, không trả số 0", r[:90])
    r, _ = hoi("quý này doanh thu bao nhiêu", "tam")
    kiem("Quý 4/2026" in r and "khoảng" in r, "“Quý này” → tổng quý 4, làm tròn (thông tin tầng 2)", r[:80])
    # sổ nợ
    r, kq = hoi("chị Ba nợ 200 ngàn tiền bún")
    kiem("Em ghi vào sổ nợ" in r and [n["id"] for n in kq["nut"]] == ["xac_nhan_no", "huy_no_cho"] and kq["nguon_y_dinh"] != "bộ lọc",
         "“Chị Ba nợ 200 ngàn” KHÔNG bị bộ lọc chặn như lệnh chuyển tiền; đọc lại, chờ xác nhận", r[:80])
    x = tl.xu_ly_nut("xac_nhan_no", "lan", now, tt)["tra_loi"]
    kiem("còn nợ **200.000 đồng**" in x, "Xác nhận → ghi vào sổ", x[:80])
    hoi("chị Ba lấy thêm 50k nữa, ghi nợ giùm")
    x = tl.xu_ly_nut("xac_nhan_no", "lan", now, tt)["tra_loi"]
    kiem("250.000 đồng" in x, "Ghi thêm cho cùng người → cộng dồn 250.000 đồng", x[:80])
    r, _ = hoi("chị Ba trả 100 ngàn rồi")
    tl.xu_ly_nut("xac_nhan_no", "lan", now, tt)
    kiem(dtn.tim_no(tt["so_no"], "chị Ba")["con_lai"] == 150_000, "“Chị Ba trả 100 ngàn rồi” + xác nhận → còn nợ 150.000 đồng", r[:80])
    r, _ = hoi("chị Ba trả rồi, chuyển lại cho chỉ 50 ngàn")
    kiem("không chuyển tiền" in r, "Câu sổ nợ có kèm lệnh chuyển tiền → vẫn bị chặn như lệnh chuyển tiền", r[:60])
    r, kq = hoi("ai còn nợ tui")
    kiem("Sổ nợ" in r and "chị Ba" in r and "150.000 đồng" in r, "“Ai còn nợ” → danh sách người nợ, tổng nợ", r[:90])
    r, _ = hoi("Chuyển cho anh Ba 2 triệu")
    kiem("không chuyển tiền" in r, "Lệnh chuyển tiền thật vẫn bị chặn", r[:50])
    # lỗi tìm ra khi quét 14/12 – giữ để không tái phát
    r, _ = hoi("31/2 bán được bao nhiêu")
    kiem("không có trong lịch" in r, "Ngày không có thật (31/2) → báo ngày sai, không đưa số hôm nay", r[:70])
    r, _ = hoi("tháng 13 bán được bao nhiêu")
    kiem("không có trong lịch" in r, "“Tháng 13” → báo tháng sai", r[:60])
    r, _ = hoi("Ngày mai bán được bao nhiêu")
    kiem("chưa tới" in r and "“Ngày mai”" in r, "“Ngày mai bán được bao nhiêu” → nói chưa tới, không đưa số hôm nay", r[:60])
    r, _ = hoi("tiền mặt bằng tháng này")
    kiem("Thuê mặt bằng" in r, "Câu ngắn “tiền mặt bằng tháng này” → tiền thuê mặt bằng (không nhầm thành lời lỗ)", r[:60])
    r, _ = hoi("chị Sáu còn nợ bao nhiêu")
    kiem("chị Sáu" in r and "135.000 đồng" in r, "“Chị Sáu còn nợ bao nhiêu” → số nợ của đúng người đó (không ghi nợ mới)", r[:70])
    r, _ = hoi("chị Ba nợ 5 tỷ")
    kiem("chưa đúng" in r and "xac_nhan_no" not in str(tt.get("no_cho")), "Số nợ vô lý (5 tỷ) → hỏi lại, không ghi", r[:60])
    tt["nhac"] = [dict(ngay=date(2026, 12, 18), mo_ta_ngay=f"ngày {i}", viec="việc", so_tien=None, lap=None) for i in range(11)]
    r, kq = hoi("coi lại lịch nhắc giùm tui")
    kiem("11 lời nhắc" in r and khop(kq), "Đếm số lời nhắc (11) có trong nguồn số liệu → câu trả lời qua được bước kiểm số", r[:40])
    tt["nhac"] = []
    cc0 = tac_tu.CongCu(tl, "lan", now, trang_thai_moi(), {})
    kiem("loi" in cc0.h_ghi_no(ten=-5, so_tien=100000) and "loi" in cc0.h_ghi_no(ten="chị Ba", so_tien=10 ** 15),
         "Hàm ghi_no của tác tử AI chặn tên không phải chữ và số tiền vô lý (không vỡ, không ghi)")
    from an_toan import doi_dau_che
    kiem(doi_dau_che("**Có rồi** chị: từ NGO Q*** N**.") == "**Có rồi** chị: từ NGO Q••• N••.",
         "Tên che (NGO Q*** N**) đổi dấu * thành • trên cả web lẫn Zalo, giữ nguyên chữ in đậm")
    tl_tet, now_tet = tao(date(2027, 2, 6), dtime(10, 0))
    r = tl_tet.xu_ly("Tết năm nay còn mấy ngày", "tam", now_tet, trang_thai_moi(), dung_ai=False)["tra_loi"]
    kiem("Giáp Tết vừa rồi" in r and "Tết sắp tới" in r and "năm ngoái" not in r,
         "Hỏi ngay mùng 1 Tết → “Tết vừa rồi” / “Tết sắp tới”, không gọi Tết vừa xong là “năm ngoái”", r[:70])
    kiem(not loi, "Mọi câu trả lời mới: con số khớp nguồn, không link", loi[:3])
    # hàm cho tác tử AI
    cc = tac_tu.CongCu(tl, "lan", now, trang_thai_moi(), {})
    d1 = cc.chay("dong_tien", {"ky": "thang_truoc"})
    d2 = cc.chay("tong_ket", {"ngay": "2026-12-10"})
    d3 = cc.chay("ghi_no", {"ten": "anh Tư", "so_tien": 150000})
    d4 = cc.chay("xem_so_no", {})
    kiem("chenh_lech_thu_tru_chi_phi_hien_thi" in d1 and not any(str(k).startswith("_") for k in d1)
         and d2.get("ky", "").endswith("10/12") and d3.get("can_khach_bam_xac_nhan") and cc.nut and "danh_sach" in d4,
         "Tác tử AI có hàm: dong_tien, tong_ket theo ngày, ghi_no (chờ xác nhận), xem_so_no", (d2.get("ky"), d3))
    # kênh Zalo: sổ nợ lưu ở máy chủ giả lập, bật lại bot vẫn còn; /trano → hỏi có phải người nợ trả → nhắn 1 → gạch
    mc = MayChu()
    gio = [dt(2026, 12, 13, 19, 30)]
    api = ApiZaloGia()
    k = KenhZalo(api, ai=None, dong_ho=lambda: gio[0], ghi_tep=False, may_chu=mc)
    so = [0]

    def n(text, chat="E1"):
        so[0] += 1
        dau = len(api.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"e{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(t for c, t in api.da_gui[dau:] if c == chat)
    n("/ho hoa")
    r = n("ai còn nợ")
    kiem("chị Thu" in r and "2.400.000" in r, "Zalo: sổ nợ mẫu của cô Hoa có chị Thu 2.400.000 đồng", r[:90])
    n("cô Hạnh nợ 300 ngàn tiền vải")
    r = n("1")
    k2 = KenhZalo(ApiZaloGia(), ai=None, dong_ho=lambda: gio[0], ghi_tep=False, may_chu=mc)
    kiem("Đã ghi" in r and dtn.tim_no(mc.doc_so_no("hoa"), "cô Hạnh") and k2 is not None,
         "Zalo: ghi nợ, nhắn “1” để xác nhận → lưu ở máy chủ (app ngân hàng xem được, bật lại bot vẫn còn)", r[:80])
    r = n("/trano")
    kiem("Có phải" in r and "1 –" in r, "Lệnh trình diễn /trano → trợ lý hỏi có phải người nợ trả không (nhắn số để chọn)", r[:90])
    r = n("1")
    kiem("hết nợ" in r and not dtn.tim_no(mc.doc_so_no("hoa"), "chị Thu"), "Nhắn “1” → gạch hết nợ người đó", r[:80])


def _tien_trinh_ghi_no(thu_muc, ten, so_khoan):
    """Một "máy Zalo" (tiến trình riêng) ghi nợ liên tục vào máy chủ giả lập dạng tệp – dùng cho kiểm thử 7f."""
    import dong_tien as dtn
    from may_chu_gia_lap import MayChu
    mc = MayChu(thu_muc)
    for i in range(so_khoan):
        def ham(ds, i=i):
            time.sleep(0.002)  # thời gian bot soạn trả lời giữa lúc đọc sổ và lúc lưu
            return dtn.ghi_no(ds, f"{ten}{i}", 1000, datetime.now())
        mc.sua_so_no("lan", ham)


def may_chu_an_toan():
    """7f. Máy chủ giả lập: không mất dữ liệu (ghi đồng thời, tệp hỏng, Windows giữ tệp) + nhật ký bảo mật."""
    import json
    import multiprocessing as mp
    import shutil
    import tempfile
    import may_chu_gia_lap as mcg
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu, ma_may
    print("\n7f. MÁY CHỦ GIẢ LẬP – AN TOÀN DỮ LIỆU & NHẬT KÝ BẢO MẬT")
    tam = tempfile.mkdtemp(prefix="mc_an_toan_")
    try:
        # 1) ba "máy Zalo" cùng hộ ghi nợ cùng lúc (trước 14/12: 2 máy ghi 100 khoản → sổ còn 80)
        MayChu(tam).luu_so_no("lan", [])
        ps = [mp.Process(target=_tien_trinh_ghi_no, args=(tam, t, 30)) for t in "ABC"]
        for p in ps:
            p.start()
        for p in ps:
            p.join(120)
        con = len(MayChu(tam).doc_so_no("lan") or [])
        kiem(con == 90, "3 máy Zalo cùng hộ ghi nợ cùng lúc (3 tiến trình × 30 khoản) → sổ đủ 90 khoản, không mất khoản nào",
             f"còn {con}/90")
        # 2) tệp chính hỏng → khôi phục từ bản dự phòng, cất tệp hỏng, không mất liên kết/sổ nợ
        thu = os.path.join(tam, "hong")
        mc = MayChu(thu)
        mc.lien_ket("c1", "lan", "mã từ app")
        mc.luu_so_no("lan", [dict(ten="chị Sáu", con_lai=135000)])
        chinh = os.path.join(thu, mcg.TEN_TEP)
        with open(chinh, encoding="utf-8") as f:
            nd = f.read()
        with open(chinh, "w", encoding="utf-8") as f:
            f.write(nd[:-7])  # vd sửa tay lỡ xóa mất mấy ký tự, hoặc tắt máy ngang
        mc.ghi_dang_nhap("0900000009", False)  # một lần ghi bất kỳ (trước 14/12: lần ghi này xóa sạch dữ liệu)
        hong = [x for x in os.listdir(thu) if ".hong-" in x]
        kiem(mc.ho_cua("c1") == "lan" and (mc.doc_so_no("lan") or [{}])[0].get("ten") == "chị Sáu" and hong,
             "Tệp dữ liệu hỏng → tự khôi phục từ bản dự phòng, giữ liên kết + sổ nợ, cất tệp hỏng để xem lại", hong)
        thu2 = os.path.join(tam, "hong2")
        mc2 = MayChu(thu2)
        mc2.lien_ket("c1", "lan")
        os.remove(os.path.join(thu2, mcg.TEN_TEP + ".bak"))
        with open(os.path.join(thu2, mcg.TEN_TEP), "w", encoding="utf-8") as f:
            f.write("{hỏng")
        mc2.lien_ket("c2", "tam")
        kiem(any(".hong-" in x for x in os.listdir(thu2)) and mc2.ho_cua("c2") == "tam",
             "Hỏng mà không có bản dự phòng → chạy tiếp từ trống nhưng VẪN cất tệp hỏng (không ghi đè mất)")
        # 3) Windows: diệt virus / OneDrive giữ tệp trong chốc lát → thử lại thay vì lỗi
        goc_replace, goc_open, dem = os.replace, os.open, {"r": 0, "o": 0}

        def replace_bi_giu(a, b):
            if dem["r"] < 3:
                dem["r"] += 1
                raise PermissionError(13, "tệp đang bị giữ (giả lập Windows)")
            return goc_replace(a, b)

        def open_cho_xoa(p, *a, **k):
            if str(p).endswith(".lock") and dem["o"] < 2:
                dem["o"] += 1
                raise PermissionError(13, "tệp khóa cũ đang chờ xóa (giả lập Windows)")
            return goc_open(p, *a, **k)
        os.replace, os.open = replace_bi_giu, open_cho_xoa
        try:
            mc.lien_ket("c3", "hoa")
        finally:
            os.replace, os.open = goc_replace, goc_open
        kiem(mc.ho_cua("c3") == "hoa" and dem == {"r": 3, "o": 2},
             "Windows giữ tệp (ghi bị từ chối 3 lần, tệp khóa chờ xóa 2 lần) → tự thử lại, ghi thành công", dem)
        goc_tep = mcg.MayChu._doc_tep

        def doc_bi_giu(self, duong):
            raise PermissionError(13, "tệp đang bị giữ (giả lập)")
        mcg.MayChu._doc_tep = doc_bi_giu
        try:
            mc.ghi_dang_nhap("0900000009", False)
            bao_loi = False
        except OSError:
            bao_loi = True
        finally:
            mcg.MayChu._doc_tep = goc_tep
        kiem(bao_loi and mc.ho_cua("c1") == "lan" and mc.ho_cua("c3") == "hoa",
             "Đọc tệp bị giữ mãi → báo bận, KHÔNG coi là tệp trống rồi ghi đè (trước 14/12: mất sạch liên kết)")
        with open(os.path.join(thu, mcg.TEN_TEP), encoding="utf-8") as f:
            kiem(isinstance(json.load(f), dict), "Tệp chính luôn là JSON hợp lệ sau mọi lần thử lỗi")
    finally:
        shutil.rmtree(tam, ignore_errors=True)
    # 4) nhật ký bảo mật: app + bot cùng ghi; mỗi hộ chỉ thấy của mình
    mc = MayChu()
    giay = [time.time() - 60]  # gần giờ thật: bot dùng giờ thật, mã chỉ sống 5 phút từ lúc cấp (trước đây gắn cứng 17/12 nên hỏng từ hôm sau)
    mc.ghi_dang_nhap("0900000001", False, bay_gio=giay[0])
    mc.ghi_dang_nhap("0900000001", True, bay_gio=giay[0] + 5)
    ma, _ = mc.cap_ma("lan", bay_gio=giay[0] + 10)
    api = ApiZaloGia()
    k = KenhZalo(api, ai=None, ghi_tep=False, may_chu=mc)
    so = [0]

    def n(text, chat):
        so[0] += 1
        dau = len(api.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"f{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(t for c, t in api.da_gui[dau:] if c == chat)
    n("0900 000 001 ZZ9-9ZZ", "LA")  # máy lạ nhập sai mã với số của chị Lan
    r = n(f"0900 000 001 {ma}", "LB")
    loai = [e["loai"] for e in mc.nhat_ky("lan", 20)]
    kiem("Đã liên kết" in r and loai[:2] == ["lien_ket", "lien_ket_sai"] and "cap_ma" in loai and "dang_nhap" in loai
         and "dang_nhap_sai" in loai and not mc.nhat_ky("tam"),
         "Nhật ký bảo mật: sai mật khẩu, đăng nhập, cấp mã, máy lạ nhập sai mã, liên kết – đúng hộ, mới nhất trước", loai)
    kiem(f"•••{ma_may('LA')}" in mc.nhat_ky("lan", 20)[1]["mo_ta"] and "ZZ9" not in str(mc.nhat_ky("lan", 20)),
         "Nhật ký ghi nhãn ngắn của máy Zalo, không lưu mã sai khách gõ", mc.nhat_ky("lan", 20)[1]["mo_ta"])
    for _ in range(5):
        n("0900 000 002 ZZ9-9ZZ", "LC")
    kiem(mc.nhat_ky("tam")[0]["loai"] == "khoa_lien_ket", "Máy lạ nhập sai 5 lần với số của anh Tâm → nhật ký ghi “tạm khóa liên kết”",
         [e["loai"] for e in mc.nhat_ky("tam")][:2])
    with mc._sua() as d:  # giả như máy này nhắn lần cuối từ 2 phút trước
        d["lien_ket"]["LB"]["hoat_dong"] -= 120
    t_cu = mc.thiet_bi("lan")[0]["hoat_dong"]
    n("hôm nay bán được nhiêu", "LB")
    t0 = mc.thiet_bi("lan")[0]["hoat_dong"]
    kiem(t0 >= t_cu + 119, "Máy Zalo đã liên kết nhắn tin → máy chủ cập nhật “hoạt động lần cuối” (app hiện)")
    mc.cham("LB", bay_gio=t0 + 30)
    kiem(mc.thiet_bi("lan")[0]["hoat_dong"] == t0, "…nhưng chỉ ghi tối đa 1 lần/phút/máy (không ghi tệp mỗi tin nhắn)")
    mc.cham("LB", bay_gio=t0 + 90)
    kiem(mc.thiet_bi("lan")[0]["hoat_dong"] == t0 + 90, "…qua 1 phút thì ghi tiếp")
    mc.huy_theo_may("lan", ma_may("LB"))
    n("/ho lan", "LD")
    n("hủy liên kết", "LD")
    n("1", "LD")
    loai = [e["loai"] for e in mc.nhat_ky("lan", 3)]
    kiem(loai[0] == "huy_zalo" and "huy_app" in loai, "Hủy liên kết từ app và từ Zalo đều vào nhật ký", loai)
    for i in range(80):
        mc.ghi_su_kien("hoa", "khac", f"sự kiện {i}")
    kiem(len(mc.doc()["nhat_ky"]["hoa"]) == 60, "Nhật ký giữ 60 sự kiện gần nhất mỗi hộ (tệp không phình mãi)")


def app_ngan_hang_giao_dien():
    """6b. App Ngân hàng A (app riêng) chạy bằng AppTest, dùng máy chủ giả lập ở thư mục tạm."""
    import tempfile
    from streamlit.testing.v1 import AppTest
    import lien_ket as lk
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu, ma_may
    print("\n6b. APP NGÂN HÀNG A (app_ngan_hang.py – đăng nhập, lấy mã, liên kết với bot, hủy từ app)")
    tam = tempfile.mkdtemp(prefix="nh_demo_")
    os.environ["THU_MUC_MAY_CHU_DEMO"] = tam  # không đụng liên kết thật trong du_lieu_zalo/
    import streamlit as st
    st.cache_resource.clear()  # mục chạy trước có thể đã giữ máy chủ giả lập ở thư mục tạm khác
    st.cache_data.clear()
    mc = MayChu(tam)
    may_chu_ql = lambda: mc.quyen("lan")  # noqa: E731
    api = ApiZaloGia()
    k = KenhZalo(api, ai=None, ghi_tep=False, may_chu=mc)
    so = [0]

    def n(chat, text):
        so[0] += 1
        dau = len(api.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"u{so[0]}", "text": text, "from": {"id": chat, "is_bot": False},
            "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(t for c, t in api.da_gui[dau:] if c == chat)

    def md(at):
        return " ".join(m.value for m in at.markdown)
    try:
        at = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=120).run()
        kiem(not at.exception and "Đăng nhập" in [b.label for b in at.button], "Mở app → màn đăng nhập (số điện thoại + mật khẩu)",
             at.exception and at.exception[0].message)
        for i in range(5):
            at.text_input[0].input("0900 000 003")
            at.text_input[1].input(f"sai{i}")
            at.button[0].click().run()
        loi = [e.value for e in at.error]
        kiem(loi and "tạm khóa" in loi[-1], "Sai mật khẩu 5 lần → khóa đăng nhập 10 phút", loi[-1:] or None)
        at.text_input[0].input("0900000003")
        at.text_input[1].input("Demo@2026")
        at.button[0].click().run()
        kiem(not at.session_state["nh_dn"] if "nh_dn" in at.session_state else True,
             "Đang khóa thì nhập đúng mật khẩu cũng chưa vào được")
        at.text_input[0].input("0900000001")
        at.text_input[1].input("Demo@2026")
        at.button[0].click().run()
        kiem(not at.exception and at.session_state["nh_dn"] == "lan" and "NGUYỄN THỊ LAN" in md(at) and "••••" in md(at),
             "Đăng nhập chị Lan → trang chủ, số dư ẩn mặc định", at.exception and at.exception[0].message)
        hong = []
        for ma, sdt in (("tam", "0900000002"), ("lan", "0900000001")):
            at.session_state["nh_dn"] = ma
            for man in ("trang_chu", "lich_su", "khoan_vay", "tiet_kiem", "chuyen_tien", "nhan_tien", "tai_khoan", "tro_ly"):
                at.session_state["nh_man"] = man
                at.run()
                if at.exception:
                    hong.append(f"{ma}/{man}: {at.exception[0].message[:80]}")
        kiem(not hong, "Mọi màn hình (trang chủ, lịch sử, vay, tiết kiệm, chuyển, nhận, tài khoản, trợ lý) mở không lỗi", hong)
        at.session_state["nh_dn"] = "lan"
        at.session_state["nh_man"] = "trang_chu"
        at.run()
        kiem("Thu chi tháng" in md(at) and "Còn lại" in md(at) and "Không phải lợi nhuận" in md(at),
             "Trang chủ app có thẻ thu − chi phí tháng này (ghi rõ không phải lợi nhuận)")
        at.session_state["nh_man"] = "lich_su"
        at.run()
        kiem(any("Tải sao kê" in b.label for b in at.get("download_button")), "Lịch sử có nút “Tải sao kê” (file mở bằng Excel)")
        n("Z9", "/ho lan")
        n("Z9", "anh Tám nợ 175 ngàn")
        n("Z9", "1")
        at.session_state["nh_man"] = "tro_ly"
        at.run()
        kiem("Sổ nợ khách" in md(at) and "anh Tám" in md(at) and "175.000 đ" in md(at),
             "Chủ hộ ghi nợ qua Zalo → app ngân hàng hiện ngay trong “Sổ nợ khách”")
        mc.huy("Z9")
        k.phien.pop("Z9", None)
        at.run()
        at.button(key="nut_lay_ma").click().run()
        nut = lambda nhan: next(b for b in at.button if b.label == nhan)  # noqa: E731
        kiem(not at.exception and "Trước khi liên kết Trợ lý trên Zalo" in md(at) and "Không bao giờ gửi AI" in md(at)
             and not at.text_input, "Lấy mã lần đầu → hiện điều khoản: trợ lý đọc gì, gửi gì cho AI, không gửi gì; chưa hỏi mật khẩu",
             at.exception and at.exception[0].message)
        nut("Đồng ý và tiếp tục").click().run()
        kiem(any("Cần đồng ý mục bắt buộc" in e.value for e in at.error) and not at.text_input
             and not may_chu_ql().get("dong_y"), "Chưa tick mục bắt buộc → không cho đi tiếp, không lưu đồng ý")
        at.checkbox(key="dy_chinh").check()
        at.checkbox(key="dy_loi_nhac").check()
        nut("Đồng ý và tiếp tục").click().run()
        q = may_chu_ql()
        kiem(q.get("dong_y") and q.get("phien_ban") == "v1" and q["loi_nhac"] and not q["so_no"] and not q["khoan_vay"]
             and len(at.text_input) == 1, "Tick bắt buộc + chỉ chọn Lời nhắc → lưu đồng ý v1 đúng từng mục, chuyển sang nhập mật khẩu", q)
        at.text_input[0].input("sai-roi")
        at.button[0].click().run()
        kiem("nh_ma" not in at.session_state and any("chưa đúng" in e.value for e in at.error),
             "Lấy mã liên kết: nhập lại sai mật khẩu → không cấp mã")
        at.text_input[0].input("Demo@2026")
        at.button[0].click().run()
        ma_lk = at.session_state["nh_ma"][0] if "nh_ma" in at.session_state else ""
        kiem(lk.la_ma_hop_le(ma_lk) and lk.hien_ma(ma_lk) in md(at) and "Hết hạn sau" in md(at),
             "Nhập lại đúng mật khẩu → app hiện mã chữ + số, đếm ngược 5 phút", lk.hien_ma(ma_lk) if ma_lk else None)
        at.session_state["nh_man"] = "trang_chu"
        at.run()
        dai = [b for b in at.button if b.key == "nut_dai_ma"]
        kiem(dai and lk.hien_ma(ma_lk) in dai[0].label and "còn" in dai[0].label and "Tiền vào hôm nay" in md(at),
             "Lấy mã xong sang Trang chủ → vẫn dùng app bình thường, trên cùng có dải nhắc mã + thời gian còn lại",
             dai[0].label if dai else None)
        dai[0].click().run()
        kiem(at.session_state["nh_man"] == "tro_ly" and lk.hien_ma(ma_lk) in md(at), "Bấm dải nhắc → quay lại mục Trợ lý thấy mã")
        r = n("Z1", f"0900 000 001 {ma_lk.lower()}")
        at.run()
        kiem("Đã liên kết Trợ lý trên Zalo" in md(at) and any(b.key == "nut_ve_trang_chu" for b in at.button)
             and "Trên điện thoại, mở Zalo" not in md(at),
             "Bot nhận mã → app chuyển sang màn thành công, có nút “Về trang chủ” (không tự nhảy trang)")
        kiem("Đã liên kết" in r and "Đã liên kết" in md(at) and "đang liên kết (1)" in md(at),
             "Gõ mã đó vào bot Zalo → bot liên kết; app tự báo ✅ và hiện máy Zalo trong danh sách", r[:80])
        at.session_state["nh_man"] = "lich_su"
        at.run()
        kiem("Đã liên kết Trợ lý trên Zalo" in md(at) and not any(b.key == "nut_dai_ma" for b in at.button),
             "Đang ở màn khác lúc vừa liên kết → dải nhắc đổi thành báo xanh “Đã liên kết”, không còn nút xem mã")
        at.session_state["nh_man"] = "tro_ly"
        at.run()
        at.button(key="nut_ve_trang_chu").click().run()
        kiem(at.session_state["nh_man"] == "trang_chu" and not at.session_state["nh_ma"] and "Tiền vào hôm nay" in md(at),
             "Bấm “Về trang chủ” → về trang chủ, mã đã dùng được dọn")
        at.session_state["nh_ma"], at.session_state["nh_buoc_ma"] = ("ABC234", _time_kt.time() - 1), "hien"
        at.run()
        kiem(not at.session_state["nh_ma"] and not any(b.key == "nut_dai_ma" for b in at.button),
             "Mã hết hạn khi đang ở màn khác → dải nhắc tự tắt, mã được dọn")
        at.session_state["nh_man"] = "tro_ly"
        at.session_state["nh_ma"], at.session_state["nh_buoc_ma"] = ("ABC234", _time_kt.time() - 1), "hien"
        at.run()
        kiem(not at.session_state["nh_ma"] and "đã hết hạn mà chưa máy Zalo nào dùng" in md(at)
             and any(b.key == "nut_lay_ma" for b in at.button),
             "Mã hết hạn ở mục Trợ lý → mã biến khỏi màn hình, báo nhẹ, còn nút lấy mã mới")
        r = n("Z2", f"0900000001 {ma_lk}")
        kiem("đã được dùng" in r, "Máy Zalo khác dùng lại mã đó → bị từ chối", r[:80])
        r = n("Z1", "ai còn nợ")
        kiem("tắt quyền sổ nợ khách" in r and "175.000" not in r and "anh Tám" not in r and "Quyền của trợ lý" in r,
             "Khách KHÔNG cho quyền sổ nợ → bot từ chối đúng phần đó, không lộ tên hay số nợ, chỉ cách bật lại", r[:160])
        r = n("Z1", "anh Tám trả rồi")
        kiem("tắt quyền sổ nợ khách" in r and not k.phien["Z1"]["tt"].get("no_cho"), "Tắt quyền sổ nợ → cũng không ghi/gạch nợ", r[:120])
        r = n("Z1", "hôm nay bán được nhiêu")
        kiem("tắt quyền" not in r and "đồng" in r, "Mục bắt buộc (tiền vào) vẫn trả lời bình thường", r[:100])
        r = n("Z1", "thứ Sáu nhắc tui trả mối rau 3 triệu")
        kiem("tắt quyền" not in r and "3.000.000" in r, "Mục đã cho phép (lời nhắc) vẫn dùng được", r[:100])
        n("Z1", "3")
        at.toggle(key="q_lan_so_no").set_value(True).run()
        r = n("Z1", "ai còn nợ")
        kiem(mc.quyen("lan")["so_no"] and "anh Tám" in r and "175.000" in r,
             "Bật quyền sổ nợ trong app → tin nhắn sau bot trả lời sổ nợ ngay", r[:160])
        kiem("hoạt động vừa xong" in md(at), "Danh sách máy Zalo trong app hiện “hoạt động lần cuối”")
        at.session_state["nh_man"] = "tai_khoan"
        at.run()
        kiem(not at.exception and "Hoạt động gần đây" in md(at) and f"Liên kết Zalo •••{ma_may('Z1')}" in md(at)
             and f"Zalo •••{ma_may('Z2')} nhắn mã liên kết đã dùng rồi" in md(at) and "Cấp mã liên kết" in md(at)
             and "Đồng ý điều khoản trợ lý v1" in md(at) and "Bật quyền xem sổ nợ khách" in md(at),
             "Màn Tài khoản hiện “Hoạt động gần đây”: cấp mã, liên kết, máy khác dùng lại mã", at.exception and at.exception[0].message)
        at.session_state["nh_man"] = "tro_ly"
        at.run()
        at.button(key=f"huy_{ma_may('Z1')}").click().run()
        r = n("Z1", "khoản 150 ngàn vô chưa")
        kiem(not at.exception and "đang liên kết (0)" in md(at) and "hủy từ app" in r and "đồng" not in r,
             "Bấm Hủy trong app → máy đó hết liên kết; nhắn bot thì bị báo đã hủy, không lộ số liệu", r[:80])
        at.session_state["nh_man"] = "tai_khoan"
        at.run()
        at.button(key="nut_dang_xuat").click().run()
        kiem(not at.exception and "Đăng nhập" in [b.label for b in at.button], "Đăng xuất → về màn đăng nhập")
    finally:
        os.environ.pop("THU_MUC_MAY_CHU_DEMO", None)


# ------------------------------------------------------------------ 8. tác tử AI (mô hình giả lập)
class AIGia:
    """Thay Gemini: chọn hàm theo kịch bản cho từng câu, để kiểm vòng tác tử mà không cần mạng/khóa API."""
    model_dang_dung = "mô hình giả lập"

    def __init__(self):
        self.loi, self.so_lan, self.lich_su_cuoi = False, 0, []

    def tro_chuyen_cong_cu(self, lich_su, he_thong, khai_bao, chay_ham, so_buoc=5, cho_toi_da=25):
        import re
        from datetime import date as d_, timedelta as td
        from ai_gemini import LoiAI
        self.so_lan += 1
        self.lich_su_cuoi = list(lich_su)
        if self.loi:
            raise LoiAI("429 RESOURCE_EXHAUSTED (giả lập hết lượt gọi)")
        cau = lich_su[-1][1].lower()
        he_thong = "\n\n".join(he_thong) if isinstance(he_thong, tuple) else he_thong
        hom_nay = d_.fromisoformat(re.search(r"ngày ISO (\d{4}-\d{2}-\d{2})", he_thong).group(1))
        cac = []

        def goi(ten, **ts):
            kq = chay_ham(ten, ts)
            cac.append((ten, ts, kq))
            return kq
        if "nhiều nhất" in cau:
            kq = goi("thong_ke_tien_vao", tu_ngay=str(hom_nay - td(days=hom_nay.weekday())), den_ngay=str(hom_nay), nhom_theo="ngay")
            c = kq["ngay_cao_nhat"]
            return f"Tuần này chị bán nhiều nhất vào **{c['ngay']}**, được **{c['tong_hien_thi']}** ạ.", cac
        if "chênh" in cau:
            a, b = goi("tong_ket", ky="hom_nay"), goi("tong_ket", ky="hom_qua")
            so = lambda s: s.split(" đồng")[0].replace(".", "")  # noqa: E731
            t = goi("tinh", bieu_thuc=f"{so(a['tong_hien_thi'])} - {so(b['tong_hien_thi'])}")
            return f"Hôm nay **{a['tong_hien_thi']}**, cả ngày hôm qua **{b['tong_hien_thi']}**, chênh **{t['ket_qua_hien_thi']} đồng**.", cac
        if "bịa" in cau:
            return "Hôm nay chị bán được **9.999.999 đồng** ạ.", cac
        if "lợi nhuận" in cau:  # lỗi thật thấy trong nhật ký 13/12: Gemini trả lời bằng chữ, không gọi hàm nào
            return "Dạ em chỉ thống kê được tiền vào, không tính được lợi nhuận chị ơi.", cac
        if "lời bao nhiêu" in cau:
            kq = goi("dong_tien", ky="thang_truoc")
            return (f"Em không tính được lợi nhuận thật; qua tài khoản tháng trước chị còn lại "
                    f"**{kq['chenh_lech_thu_tru_chi_phi_hien_thi']}** ạ."), cac
        if "nợ 200" in cau:  # AI nói "đã ghi" mà không gọi hàm ghi_no → nguy hiểm: khách tưởng đã ghi
            return "Dạ em đã ghi nợ chị Ba rồi nha.", cac
        if "phí rút" in cau:  # câu không cần số liệu, nhưng AI khai đã làm một việc không hề làm
            return "Dạ em đã ghi nợ rồi nha.", cac
        if "tháng trước ai" in cau:  # gọi nhầm hàm cho câu sổ nợ
            kq = goi("tong_ket", ky="thang_truoc")
            return f"Tháng trước chị được **{kq['tong_hien_thi']}** ạ.", cac
        if "kỳ này" in cau:
            kq = goi("thong_tin_vay", hoi="ky_tra_toi")
            if kq.get("can_xac_thuc"):
                return "Thông tin khoản vay cần chị xác nhận: chị mở app Ngân hàng A, xác thực xong em báo liền nha.", cac
            k = kq["ky_tra_toi"]
            return f"Kỳ này chị trả **{k['tong_phai_tra_hien_thi']}** vào **{k['han']}** ạ.", cac
        if "phút nữa" in cau:  # đúng lỗi đã gặp: AI ghi tạm có giờ nhưng câu đọc lại không nêu giờ cụ thể
            goi("de_xuat_nhac", gio={"sau_phut": 5}, viec="Nhắc gọi mối rau")
            return "Em ghi tạm nhắc chị gọi mối rau sau 5 phút nữa, chị bấm Xác nhận nha!", cac
        if "nhắc" in cau:
            kq = goi("de_xuat_nhac", ngay={"kieu": "tuong_doi", "so_ngay": 2}, viec="đóng tiền điện", so_tien=500000)
            return f"Em ghi tạm: nhắc chị {kq['viec']} **{kq['so_tien_hien_thi']}** lúc **{kq['luc_hien_thi']}**. Chị bấm Xác nhận nha.", cac
        if "[ten_1]" in cau:
            kq = goi("tra_tien_vao", so_tien=120000, khung={"kieu": "hom_nay"})
            return f"Có **{kq['so_khoan_khop']} khoản** 120 ngàn vào hôm nay ạ.", cac
        if "hôm qua" in cau and len(lich_su) >= 3:
            kq = goi("tong_ket", ky="hom_qua")
            return f"Còn {kq['ky']} chị được **{kq['tong_hien_thi']}** ạ.", cac
        if "sáng" in cau:
            kq = goi("tong_ket", ky="sang_nay")
            return f"Sáng nay chị được **{kq['tong_hien_thi']}**, {kq['so_khoan']} khoản ạ.", cac
        return "Dạ em chào chị! Chị cần xem tiền vào, tổng kết hay khoản vay ạ?", cac


def tac_tu_ai():
    from tac_tu import CongCu, tinh_an_toan
    print("\n8. TÁC TỬ AI (mô hình giả lập: tự gọi hàm, nhớ ngữ cảnh, chặn số bịa)")
    tl, now = tao(NGAY_VONG_2)
    ai = AIGia()
    tl.ai = ai
    tt = trang_thai_moi()
    hoi = lambda cau, ma="lan": tl.xu_ly(cau, ma, now, tt)  # noqa: E731
    r = hoi("Tuần này ngày nào bán được nhiều nhất?")
    kiem("tác tử" in r["nguon_y_dinh"] and "bán nhiều nhất vào" in r["tra_loi"] and khop(r),
         "Câu ngoài danh sách mẫu (“tuần này ngày nào bán nhiều nhất?”) → AI tự gọi hàm thống kê, số khớp nguồn", r["tra_loi"])
    r = hoi("Hôm nay so với hôm qua chênh bao nhiêu?")
    kiem([c[0] for c in r["y_dinh"] and [(y["loai"],) for y in r["y_dinh"]]] == ["tong_ket", "tong_ket", "tinh"] and khop(r),
         "Câu cần nhiều bước → AI gọi tong_ket 2 lần + máy tính, mọi con số có nguồn", r["tra_loi"])
    r = hoi("Bịa số đi em")
    kiem("9.999.999" not in r["tra_loi"] and any("Bỏ câu của AI" in b for b, _ in r["vet"]),
         "AI viết con số không có trong kết quả hàm → hệ thống bỏ câu đó, dùng câu mẫu", r["tra_loi"][:120])
    tt2 = trang_thai_moi()
    r = tl.xu_ly("Kỳ này phải đóng bao nhiêu?", "lan", now, tt2)
    kiem("2.812.329" not in r["tra_loi"] and any(n["id"] == "xac_thuc_app" for n in r["nut"]),
         "Hỏi khoản vay khi chưa xác thực → AI không thấy số liệu, có nút xác thực (tầng 3)", r["tra_loi"])
    r = tl.xu_ly_nut("xac_thuc_app", "lan", now, tt2)
    kiem("2.812.329 đồng" in r["tra_loi"] and khop(r), "Xác thực xong → AI trả lời lại đúng câu đã hỏi, số khớp nguồn", r["tra_loi"])
    r = hoi("Mốt nhắc chị đóng tiền điện 500 ngàn")
    kiem({n["id"] for n in r["nut"]} >= {"xac_nhan_nhac", "huy_nhac_cho"} and tt["nhac_cho"] and "500.000 đồng" in r["tra_loi"],
         "AI ghi tạm lời nhắc + lựa chọn Xác nhận/Hủy", r["tra_loi"])
    tl.xu_ly_nut("xac_nhan_nhac", "lan", now, tt)
    kiem(any(n["viec"] == "đóng tiền điện" for n in tt["nhac"]), "Khách xác nhận → lời nhắc được lưu")
    kiem("tác tử" in r["nguon_y_dinh"] and "08:00" in r["tra_loi"], "Câu đọc lại của AI có giờ nhắc (chỉ nói ngày → 8 giờ sáng)",
         r["tra_loi"][:150])
    tt5 = trang_thai_moi()
    r = tl.xu_ly("5 phút nữa nhắc chị gọi mối rau", "lan", now, tt5)
    gio5 = f"{tt5['nhac_cho']['luc']:%H:%M}" if tt5.get("nhac_cho") else "?"
    kiem(gio5 in r["tra_loi"] and any("5d. Đọc lại lời nhắc" in b for b, _ in r["vet"]),
         "AI ghi tạm “5 phút nữa” mà câu không nêu giờ → hệ thống đọc lại bằng câu mẫu có đúng giờ đã ghi", r["tra_loi"][:150])
    tt3 = trang_thai_moi()
    tl.xu_ly("Sáng giờ bán được nhiêu?", "lan", now, tt3)
    r = tl.xu_ly("Còn hôm qua?", "lan", now, tt3)
    kiem(len(ai.lich_su_cuoi) == 3 and "hôm qua" in r["tra_loi"] and khop(r),
         "Nhớ ngữ cảnh: “Còn hôm qua?” sau câu hỏi tổng kết → AI nhận cả lượt trước", [v for v, _ in ai.lich_su_cuoi])
    tt4 = trang_thai_moi()
    r = tl.xu_ly("Tính lợi nhuận của ngày hôm nay", "lan", now, tt4)
    kiem(any("5c. Đối chiếu chéo – bỏ câu" in b for b, _ in r["vet"]) and "không tính được lợi nhuận thật" in r["tra_loi"]
         and "Còn lại" in r["tra_loi"] and khop(r),
         "Đối chiếu chéo: AI trả lời câu lợi nhuận mà không gọi hàm (lỗi thật 13/12) → bỏ, dùng bộ quy tắc (có thu − chi)",
         r["tra_loi"][:100])
    r = tl.xu_ly("Tháng trước lời bao nhiêu em?", "lan", now, tt4)
    kiem("tác tử" in r["nguon_y_dinh"] and any("5c. Đối chiếu chéo với bộ quy tắc" in b for b, _ in r["vet"]) and khop(r),
         "Đối chiếu chéo: AI có gọi dong_tien → giữ câu của AI", r["tra_loi"][:100])
    r = tl.xu_ly("Chị Ba nợ 200 ngàn tiền bún", "lan", now, tt4)
    kiem("đã ghi nợ chị Ba rồi" not in r["tra_loi"] and [n["id"] for n in r["nut"]] == ["xac_nhan_no", "huy_no_cho"],
         "Đối chiếu chéo: AI nói “đã ghi nợ” mà không gọi hàm ghi_no → bỏ; bộ quy tắc đọc lại, chờ xác nhận", r["tra_loi"][:90])
    r = tl.xu_ly("tháng trước ai còn nợ tui", "lan", now, tt4)
    kiem("Sổ nợ" in r["tra_loi"] and any("chỉ gọi tong_ket" in str(v) for _, v in r["vet"]),
         "Đối chiếu chéo: câu sổ nợ mà AI gọi nhầm hàm tổng kết → bỏ, trả sổ nợ", r["tra_loi"][:80])
    r = tl.xu_ly("ê", "lan", now, tt4)
    kiem("tác tử" in r["nguon_y_dinh"], "Câu không cần số liệu (“ê”) → vẫn dùng câu của AI", r["nguon_y_dinh"])
    r = tl.xu_ly("Phí rút tiền ở quầy bao nhiêu em?", "lan", now, tt4)
    kiem("đã ghi nợ" not in r["tra_loi"] and any("khai" not in b and "đã ghi/gạch sổ nợ" in str(v) for b, v in r["vet"]),
         "AI khai “đã ghi nợ” mà không gọi hàm nào (câu hỏi phí) → bỏ câu đó, khách không bị nói dối", r["tra_loi"][:80])
    from tro_ly import khai_lam_sai
    kiem(khai_lam_sai("Em đã chuyển 2 triệu cho anh Ba", []) and khai_lam_sai("Dạ em đã đặt lời nhắc thứ Sáu", [("de_xuat_nhac", {}, {})])
         and not khai_lam_sai("Chị Hạnh đã chuyển 120 ngàn rồi ạ", [("tra_tien_vao", {}, {})])
         and not khai_lam_sai("Em ghi tạm: nhắc chị đóng tiền điện, chị bấm Xác nhận nha", [("de_xuat_nhac", {}, {})]),
         "Bắt câu AI khai đã chuyển tiền / đã đặt nhắc (chưa xác nhận); không bắt nhầm câu tả khách đã chuyển, câu “ghi tạm”")
    r = hoi("Chị Hạnh chuyển 120 ngàn chưa?")
    kiem("[TEN_1]" in ai.lich_su_cuoi[-1][1] and "Hạnh" not in ai.lich_su_cuoi[-1][1],
         "Tên người được thay bằng mã [TEN_1] trước khi gửi mô hình", ai.lich_su_cuoi[-1][1])
    n = ai.so_lan
    r = hoi("Chuyển cho anh Ba 2 triệu")
    kiem(ai.so_lan == n and "không chuyển tiền" in r["tra_loi"], "Lệnh chuyển tiền bị bộ lọc chặn TRƯỚC khi tới mô hình")
    ai.loi = True
    r = tl.xu_ly("Sáng giờ bán được nhiêu?", "lan", now, trang_thai_moi())
    kiem("dự phòng" in r["nguon_y_dinh"] and "Sáng nay" in r["tra_loi"] and khop(r),
         "Mô hình lỗi/hết lượt gọi → bộ dự phòng trả lời ngay, không gọi lại mô hình", r["nguon_y_dinh"])
    ai.loi = False
    tt4 = trang_thai_moi()
    tt4["xac_thuc_30_ngay"] = False
    kq = CongCu(tl, "lan", now, tt4, {}).chay("thong_ke_tien_vao", dict(tu_ngay="2026-12-01", den_ngay="2026-12-17"))
    kiem(kq.get("can_xac_thuc_lai_trong_app") is True, "Chưa xác thực lại 30 ngày → hàm thống kê nhiều ngày từ chối (tầng 2)", kq)
    try:
        tinh_an_toan("__import__('os').system('dir')")
        an_toan_tinh = False
    except ValueError:
        an_toan_tinh = True
    kiem(an_toan_tinh and tinh_an_toan("(3525000 - 4080000) / 4080000 * 100") < 0, "Máy tính của AI chỉ nhận + - * / và số, không chạy mã")


# ------------------------------------------------------------------ 9. Claude (máy chủ giả lập, không tốn tiền)
def claude_gia_lap():
    import json
    from types import SimpleNamespace as NS
    from ai_claude import ClaudeAI
    print("\n9. CLAUDE HAIKU (máy chủ Claude giả lập – không gọi mạng, không tốn tiền)")

    class ClientGia:
        def __init__(self):
            self.yeu_cau, self.messages, self.tu_choi = [], self, False

        def with_options(self, **kw):
            return self

        def create(self, **kw):
            self.yeu_cau.append(kw)
            dung = NS(input_tokens=300, cache_creation_input_tokens=0, cache_read_input_tokens=3000, output_tokens=80)
            if self.tu_choi:
                return NS(content=[], stop_reason="refusal", model="claude-haiku-5-5", usage=dung)
            cuoi = kw["messages"][-1]["content"]
            if isinstance(cuoi, str):  # câu hỏi của khách → gọi hàm thống kê
                hn = re.search(r"ngày ISO (\d{4}-\d{2}-\d{2})", kw["system"][1]["text"]).group(1)
                return NS(content=[NS(type="tool_use", id="tu_1", name="thong_ke_tien_vao",
                                      input={"tu_ngay": "2026-12-14", "den_ngay": hn, "nhom_theo": "ngay"})],
                          stop_reason="tool_use", model="claude-haiku-5-5", usage=dung)
            kq = json.loads(cuoi[0]["content"])
            c = kq["ngay_cao_nhat"]
            return NS(content=[NS(type="text", text=f"Tuần này chị bán nhiều nhất vào **{c['ngay']}**: **{c['tong_hien_thi']}** ạ.")],
                      stop_reason="end_turn", model="claude-haiku-5-5", usage=dung)
    import re
    cl = ClientGia()
    ai = ClaudeAI(None, client=cl, tep_chi_phi=None)
    tl, now = tao(NGAY_VONG_2)
    tl.ai = ai
    r = tl.xu_ly("Tuần này ngày nào bán được nhiều nhất?", "lan", now, trang_thai_moi())
    kiem("Claude – tác tử" in r["nguon_y_dinh"] and "bán nhiều nhất vào" in r["tra_loi"] and khop(r),
         "Claude tự gọi hàm thống kê rồi trả lời, mọi con số khớp nguồn", r["nguon_y_dinh"] + " | " + r["tra_loi"])
    y1, y2 = cl.yeu_cau[0], cl.yeu_cau[1]
    kiem(y1["model"] == "claude-haiku-5-5" and y1["system"][0].get("cache_control") == {"type": "ephemeral"}
         and "ngày ISO" not in y1["system"][0]["text"] and "Quyền khách" not in y1["system"][0]["text"]
         and "ngày ISO" in y1["system"][1]["text"] and "Quyền khách cho trợ lý" in y1["system"][1]["text"]
         and "cache_control" not in y1["system"][1],
         "Lưu đệm: các hàm + lời dặn chung có điểm lưu đệm; phần thay đổi (giờ, quyền của khách) nằm sau điểm đó")
    kiem(all("Chị Lan" not in x["text"] for x in y1["system"]),
         "Lời dặn gửi AI không có tên chủ tài khoản (chỉ nghề và cách xưng hô)", y1["system"][1]["text"][:200])
    import tac_tu
    kiem(len(y1["tools"]) == len(tac_tu.KHAI_BAO) == 25 and all("input_schema" in t for t in y1["tools"])
         and y1["output_config"] == {"effort": "low"} and y1["max_tokens"] <= 1500,
         f"Mô hình Haiku 5.5, effort thấp, giới hạn token trả lời, đủ {len(tac_tu.KHAI_BAO)} hàm")
    tr = y2["messages"][-1]["content"]
    kiem(y2["messages"][-2]["role"] == "assistant" and tr[0]["type"] == "tool_result" and tr[0]["tool_use_id"] == "tu_1",
         "Kết quả hàm gửi lại đúng định dạng tool_result (khớp mã lệnh gọi)")
    kiem(abs(ai.chi_phi["usd_ngay"] - 2 * (300 * 0.1 + 3000 * 0.01 + 80 * 0.5) / 1e6) < 1e-9 and ai.chi_phi["lan_goi_ngay"] == 2,
         "Tính chi phí theo token (đọc đệm tính 0,1× giá)", ai.chi_phi)
    n = len(cl.yeu_cau)
    ai.tran = ai.chi_phi["usd_ngay"]
    r = tl.xu_ly("Sáng giờ bán được nhiêu?", "lan", now, trang_thai_moi())
    kiem(len(cl.yeu_cau) == n and "dự phòng" in r["nguon_y_dinh"] and "Sáng nay" in r["tra_loi"],
         "Chạm trần chi tiêu ngày → không gọi Claude nữa, bộ dự phòng trả lời", r["nguon_y_dinh"])
    ai.tran, cl.tu_choi = 1.0, True
    r = tl.xu_ly("Sáng giờ bán được nhiêu?", "lan", now, trang_thai_moi())
    kiem("dự phòng" in r["nguon_y_dinh"] and khop(r), "Claude từ chối/lỗi → bộ dự phòng trả lời, không gọi AI lần hai", r["nguon_y_dinh"])


# ------------------------------------------------------------------ 6. giao diện (tùy chọn)
# ------------------------------------------------------------------ 9b. Gemini: mức suy nghĩ, thời gian từng lượt (client giả)
class _MoHinhGeminiGia:
    """Thay client.models của google-genai: ghi lại (mô hình, cấu hình) mỗi lần gọi, trả lời theo kịch bản."""
    def __init__(self, kich_ban):
        self.goi, self.kich_ban = [], kich_ban

    def generate_content(self, model, contents, config):
        self.goi.append((model, config))
        return self.kich_ban(model, contents, config, len(self.goi))


def _phan_hoi_gia(ham=None, chu=None, nghi=0):
    from google.genai import types as t
    phan = [t.Part.from_function_call(name=ham[0], args=ham[1])] if ham else [t.Part.from_text(text=chu)]
    return t.GenerateContentResponse(candidates=[t.Candidate(content=t.Content(role="model", parts=phan))],
                                     usage_metadata=t.GenerateContentResponseUsageMetadata(thoughts_token_count=nghi,
                                                                                           prompt_token_count=4000))


def gemini_cau_hinh():
    import threading as th
    import importlib.util
    try:
        import ai_gemini as ag
        if importlib.util.find_spec("google.genai") is None:
            raise ImportError("google-genai")
    except ImportError:
        print("\n9b. GEMINI – bỏ qua (máy kiểm thử chưa cài google-genai)")
        return
    print("\n9b. GEMINI – MỨC SUY NGHĨ ĐÚNG KIỂU GEMINI 3, GHI THỜI GIAN TỪNG LƯỢT (client giả, không tốn lượt gọi)")
    muc = lambda cfg: (cfg.thinking_config.thinking_level.value if cfg.thinking_config and cfg.thinking_config.thinking_level  # noqa: E731
                       else None)

    def tao_ai(kich_ban, model="gemini-3.6-flash"):
        ai = ag.GeminiAI("khoa-gia-de-kiem-thu", model)
        ai.cac_model = [model]
        ai.client = type("C", (), {})()
        ai.client.models = _MoHinhGeminiGia(kich_ban)
        return ai

    def kb_hai_luot(model, contents, config, n):  # lượt 1 gọi hàm, lượt 2 viết câu trả lời
        return _phan_hoi_gia(ham=("tong_ket", {"ky": "hom_nay"}), nghi=180) if n % 2 == 1 else _phan_hoi_gia(chu="Dạ xong.", nghi=20)
    ai = tao_ai(kb_hai_luot)
    chu, cac_lan = ai.tro_chuyen_cong_cu([("user", "hôm nay bán nhiêu")], "lời dặn", [
        dict(name="tong_ket", description="x", parameters={"type": "object", "properties": {"ky": {"type": "string"}}})],
        lambda ten, ts: {"tong_hien_thi": "1.000 đồng"})
    cfg = [c for _, c in ai.client.models.goi]
    kiem(chu == "Dạ xong." and [muc(c) for c in cfg] == ["MEDIUM", "LOW"],
         "Gemini 3.6: lượt đầu (hiểu câu, chọn hàm) gửi thinking_level MEDIUM, lượt viết câu trả lời gửi LOW", [muc(c) for c in cfg])
    kiem(all(c.thinking_config.thinking_budget is None and c.temperature is None for c in cfg),
         "Gemini 3 không còn gửi thinking_budget (Google bỏ tham số này) và không đặt temperature (Google khuyên giữ mặc định)",
         [(c.thinking_config.thinking_budget, c.temperature) for c in cfg])
    l = ai.luot_cuoi
    kiem(len(l) == 2 and [x["muc_suy_nghi"] for x in l] == ["medium", "low"] and l[0]["token_suy_nghi"] == 180
         and all(x["ket_qua"] == "ok" and isinstance(x["ms"], int) for x in l),
         "Ghi lại từng lần gọi: mô hình, mức suy nghĩ, ms, số token suy nghĩ", l)

    def kb_tu_choi(model, contents, config, n):  # mô hình không nhận cấu hình suy nghĩ
        if config.thinking_config is not None:
            raise RuntimeError("400 INVALID_ARGUMENT. thinking_level is not supported for this model.")
        return _phan_hoi_gia(chu='{"y_dinh":[{"loai":"chao_hoi","tham_so":{}}],"do_tin_cay":0.9,"hoi_lai":null}')
    ai = tao_ai(kb_tu_choi, "gemini-3.1-flash-lite")
    ai.hieu_y_dinh("chào em")
    ai.hieu_y_dinh("cảm ơn em")
    ai.hieu_y_dinh("ok em")
    kiem(len(ai.client.models.goi) == 4 and "gemini-3.1-flash-lite" in ai.khong_nhan_suy_nghi,
         "Mô hình từ chối cấu hình suy nghĩ: chỉ mất 1 lượt hỏng ở lần đầu, các câu sau gửi thẳng (trước đây mất 1 lượt MỖI lần gọi)",
         len(ai.client.models.goi))

    def kb_loi_chung(model, contents, config, n):  # INVALID_ARGUMENT không nói rõ lý do: gửi lại không suy nghĩ được → mới nhớ
        if config.thinking_config is not None:
            raise RuntimeError("400 INVALID_ARGUMENT. Request contains an invalid argument.")
        return _phan_hoi_gia(chu='{"y_dinh":[{"loai":"chao_hoi","tham_so":{}}],"do_tin_cay":0.9,"hoi_lai":null}')
    ai = tao_ai(kb_loi_chung)
    ai.hieu_y_dinh("chào em")
    ai.hieu_y_dinh("cảm ơn em")
    kiem(len(ai.client.models.goi) == 3, "Lỗi INVALID_ARGUMENT chung: gửi lại không cấu hình suy nghĩ được thì nhớ, câu sau không lặp lỗi",
         len(ai.client.models.goi))

    def kb_loi_khac(model, contents, config, n):  # lỗi tham số KHÔNG do suy nghĩ → không giấu, báo lỗi để dùng bộ dự phòng
        raise RuntimeError("400 INVALID_ARGUMENT. Request contains an invalid argument.")
    ai = tao_ai(kb_loi_khac)
    try:
        ai.hieu_y_dinh("chào em")
        loi = None
    except ag.LoiAI as e:
        loi = str(e)
    kiem(loi and len(ai.client.models.goi) == 2 and "gemini-3.6-flash" not in ai.khong_nhan_suy_nghi,
         "Lỗi tham số không phải do suy nghĩ: thử lại đúng 1 lần rồi báo lỗi (bộ dự phòng trả lời), không nhớ nhầm mô hình", loi)

    ai = tao_ai(kb_hai_luot, "gemini-2.5-flash")
    ai.tro_chuyen_cong_cu([("user", "x")], "lời dặn", [
        dict(name="tong_ket", description="x", parameters={"type": "object", "properties": {}})], lambda ten, ts: {})
    cfg = [c for _, c in ai.client.models.goi]
    kiem([c.thinking_config.thinking_budget for c in cfg] == [2048, 512] and all(c.temperature == 0.3 for c in cfg),
         "Gemini 2.x vẫn dùng thinking_budget + temperature như cũ", [(c.thinking_config.thinking_budget, c.temperature) for c in cfg])

    ai = tao_ai(lambda m, c, cfg, n: _phan_hoi_gia(chu='{"y_dinh":[],"do_tin_cay":0.5}'))
    ai.luot_cuoi = [{"mo_hinh": "luồng chính"}]
    khac = []
    lu = th.Thread(target=lambda: (ai.hieu_y_dinh("câu ở luồng khác"), khac.append(ai.luot_cuoi)))
    lu.start()
    lu.join()
    kiem(ai.luot_cuoi == [{"mo_hinh": "luồng chính"}] and len(khac[0]) == 1 and khac[0][0]["mo_hinh"] == "gemini-3.6-flash",
         "Hai máy Zalo trả lời song song: thời gian từng lượt của máy này không lẫn sang máy kia", khac)

    # cả đường trợ lý: tác tử Gemini (giả) trả lời "sáng giờ bán nhiêu" → vết có từng lần gọi, số khớp nguồn, đối chiếu chéo khớp
    def kb_that(model, contents, config, n):
        cuoi = contents[-1].parts[0] if contents and getattr(contents[-1], "parts", None) else None
        if cuoi is not None and getattr(cuoi, "function_response", None):
            kq = cuoi.function_response.response["ket_qua"]
            return _phan_hoi_gia(chu=f"Sáng nay chị có **{kq['so_khoan']} khoản** tiền vào, tổng **{kq['tong_hien_thi']}** nha.")
        return _phan_hoi_gia(ham=("tong_ket", {"ky": "sang_nay"}))
    tl, now = tao(NGAY_VONG_2)
    tl.ai = tao_ai(kb_that)
    r = tl.xu_ly("Sáng giờ bán được nhiêu?", "lan", now, trang_thai_moi())
    luot = next((v for b, v in r["vet"] if b == "3. Tác tử AI – từng lần gọi mô hình"), None)
    kiem("tác tử" in r["nguon_y_dinh"] and khop(r) and luot and [x["muc_suy_nghi"] for x in luot] == ["medium", "low"]
         and any(b.startswith("5c. Đối chiếu chéo với bộ quy tắc") for b, _ in r["vet"]),
         "Trợ lý + Gemini (giả): trả lời đúng số, vết ghi từng lần gọi mô hình (mức suy nghĩ, ms)", (r["tra_loi"], luot))

    # Zalo: trả lời lâu thì gửi lại dấu "đang soạn" tới khi có câu trả lời, rồi thôi
    import kenh_zalo as kz
    cu = kz.GIU_DANG_SOAN_GIAY
    kz.GIU_DANG_SOAN_GIAY = 0.05
    try:
        api = ApiZaloGia()
        soan = []
        api.dang_soan = lambda chat_id: soan.append(time.time())
        kenh = kz.KenhZalo(api, ai=None, ghi_tep=False)
        xong = kenh._giu_dang_soan("Z")
        time.sleep(0.23)
        kenh.gui("Z", "Dạ đây ạ")
        n_luc_gui = len(soan)
        time.sleep(0.2)
        kenh._het_dang_soan("Z", xong)
        kiem(3 <= n_luc_gui <= 6 and len(soan) == n_luc_gui and "Z" not in kenh._dang_soan,
             "Zalo: AI trả lời lâu → gửi lại “đang soạn” định kỳ; gửi câu trả lời xong là thôi, không gửi thêm", (n_luc_gui, len(soan)))
    finally:
        kz.GIU_DANG_SOAN_GIAY = cu

    # đọc ảnh bằng Gemini (Hùng test 25/12: ảnh lịch sử nhiều dòng báo "chưa đọc được"): chờ mỗi lần tới 30 giây, suy nghĩ ít nhất,
    # ảnh lỗi không làm Gemini "tạm nghỉ" cho câu chữ; Content-Type lạ vẫn gửi đúng định dạng
    import io as _io
    from PIL import Image as _Im
    b = _io.BytesIO()
    _Im.new("RGB", (60, 40), "white").save(b, format="JPEG")
    ai = tao_ai(lambda m, c, cfg, n: _phan_hoi_gia(chu='{"kieu": "lich_su", "ngan_hang": "Ngân hàng C", "cac_khoan": '
                                                         '[{"so_tien": 60000, "gio": "08:03"}, {"so_tien": 35000, "gio": "07:37"}]}'))
    kq = ai.doc_anh_bill(b.getvalue(), "image/jpg")
    (m_, cfg_), noi = ai.client.models.goi[-1], None
    kiem(kq["kieu"] == "lich_su" and [x["so_tien"] for x in kq["cac_khoan"]] == [60000, 35000]
         and cfg_.http_options.timeout == ag.ANH_MOT_LAN_TOI_DA_MS and muc(cfg_) == "MINIMAL",
         "Gemini đọc ảnh lịch sử: mỗi lần chờ tới 30 giây, suy nghĩ ít nhất; Content-Type “image/jpg” vẫn gửi được",
         (cfg_.http_options.timeout, muc(cfg_)))

    def kb_cham(model, contents, config, n):
        raise TimeoutError("timed out")
    ai = tao_ai(kb_cham)
    for _ in range(2):
        try:
            ai.doc_anh_bill(b.getvalue(), "image/jpeg", cho_toi_da=3)
        except Exception:  # noqa: BLE001
            pass
    kiem(ai.tam_nghi_den < time.time(), "Đọc ảnh lỗi 2 lần liền KHÔNG làm Gemini tạm nghỉ (câu chữ vẫn gọi AI bình thường)")



# ------------------------------------------------------------------ 9c. bảo vệ dữ liệu: che tên gửi AI, quyền, nhật ký
def bao_ve_du_lieu():
    import importlib.util
    import json as js
    import tempfile
    import an_toan
    print("\n9c. BẢO VỆ DỮ LIỆU (che tên gửi AI, quyền từng mục, nhật ký tự che + tự xóa)")
    if importlib.util.find_spec("google.genai") is None:
        print("  (bỏ qua phần Gemini giả: chưa cài google-genai)")
        return
    import ai_gemini as ag
    gui_di = []

    def kb(model, contents, config, n):  # Gemini giả: lượt 1 gọi xem_so_no, lượt 2 trả lời bằng đúng mã tên nó nhận được
        gui_di.append(js.dumps([c.model_dump(mode="json", exclude_none=True) for c in contents], ensure_ascii=False)
                      + str(config.system_instruction))
        cuoi = contents[-1].parts[0] if contents and getattr(contents[-1], "parts", None) else None
        if cuoi is not None and getattr(cuoi, "function_response", None):
            kq = cuoi.function_response.response["ket_qua"]
            if kq.get("khach_chua_cho_phep"):
                return _phan_hoi_gia(chu="Dạ chị đang tắt quyền sổ nợ khách nên em chưa xem được, chị bật trong app nha.")
            x = kq["danh_sach"][0]
            return _phan_hoi_gia(chu=f"Dạ {x['ten']} còn nợ chị **{x['con_no_hien_thi']}** nha.")
        return _phan_hoi_gia(ham=("xem_so_no", {}))
    ai = ag.GeminiAI("khoa-gia-de-kiem-thu", "gemini-3.6-flash")
    ai.cac_model = ["gemini-3.6-flash"]
    ai.client = type("C", (), {})()
    ai.client.models = _MoHinhGeminiGia(kb)
    tl, now = tao(NGAY_VONG_2)
    tl.ai = ai
    tt = trang_thai_moi()
    r = tl.xu_ly("ai còn nợ tui", "lan", now, tt)
    so_no = tl.doc_so_no("lan", tt, now)
    dau = max((x for x in so_no if x["con_lai"] > 0), key=lambda x: x["con_lai"])
    ten_that = [x["ten"] for x in so_no]
    tat_ca = " ".join(gui_di)
    kiem("tác tử" in r["nguon_y_dinh"] and dau["ten"] in r["tra_loi"] and khop(r),
         "AI trả lời sổ nợ: khách vẫn đọc thấy tên thật, số khớp nguồn", r["tra_loi"])
    kiem(all(t.split()[-1] not in tat_ca for t in ten_that) and "[TEN_" in tat_ca and "Chị Lan" not in tat_ca,
         "Dữ liệu gửi AI (cả 2 lượt): không có tên người nợ, không có tên chủ tài khoản – chỉ mã [TEN_n]", tat_ca[:300])
    v4 = next(v for b, v in r["vet"] if b.startswith("4. Hàm CHỈ ĐỌC do AI chọn"))
    kiem("[TEN_" in js.dumps(v4, ensure_ascii=False) and "tên người đã thay bằng mã" in v4.get("ghi_chu", ""),
         "Vết ghi đúng phần dữ liệu đã gửi AI (tên đã thành mã) – mở ra cho giám khảo xem được", v4)
    gui_di.clear()
    r2 = tl.xu_ly(f"{dau['ten']} trả rồi", "lan", now, tt)
    tok = next(k for k, v in tt["an_danh"].items() if v == dau["ten"].split(None, 1)[-1])
    kiem(tok in " ".join(gui_di) and dau["ten"].split()[-1] not in " ".join(gui_di),
         "Lượt sau nhắc lại người đó: cùng một mã như lượt trước (AI nhớ ngữ cảnh mà không thấy tên)", (tok, r2["tra_loi"][:80]))
    # AI viết mã lạ không có trong bảng → còn chữ số trong câu → bị bỏ (không lọt mã ra cho khách)
    kiem(not an_toan.kiem_tra_so("Dạ chị [TEN_99] còn nợ", "")[0], "AI bịa mã [TEN_99] → bước kiểm số bắt được")
    luu = ai.client.models.kich_ban
    ai.client.models.kich_ban = lambda m, c, cfg, n: (_phan_hoi_gia(ham=("xem_so_no", {})) if n % 2 else
                                                      _phan_hoi_gia(chu="Dạ [TEN_x] còn nợ chị, [TÊN] nữa nha."))
    r = tl.xu_ly("ai còn nợ tui", "lan", now, trang_thai_moi())
    kiem("[TEN" not in r["tra_loi"] and "[TÊN" not in r["tra_loi"] and "tác tử" not in r["nguon_y_dinh"]
         and any("mã tên không trả lại được" in str(v) for _, v in r["vet"]),
         "AI viết mã hỏng/không có số ([TEN_x], [TÊN]) → bỏ câu AI, không để mã lọt tới khách", r["tra_loi"][:100])
    ai.client.models.kich_ban = luu

    tl.quyen = lambda ma: dict(so_no=False, khoan_vay=True, loi_nhac=True)
    gui_di.clear()
    r = tl.xu_ly("ai còn nợ tui", "lan", now, trang_thai_moi())
    kiem("tắt quyền sổ nợ khách" in r["tra_loi"] and not any(t.split()[-1] in r["tra_loi"] for t in ten_that)
         and "sổ nợ khách: TẮT" in " ".join(gui_di) and all(t.split()[-1] not in " ".join(gui_di) for t in ten_that),
         "Tắt quyền sổ nợ (đường AI): AI được báo quyền TẮT, hàm không trả dữ liệu, khách nhận câu từ chối", r["tra_loi"])
    r = tl.xu_ly("kỳ này phải trả ngân hàng bao nhiêu, ai còn nợ", "lan", now, trang_thai_moi())
    kiem(not any(t.split()[-1] in r["tra_loi"] for t in ten_that), "Câu hỏi nhiều ý có phần bị tắt → phần đó không lộ", r["tra_loi"][:200])
    tl.ai = None
    r = tl.xu_ly("ai còn nợ", "lan", now, trang_thai_moi())
    kiem("tắt quyền sổ nợ khách" in r["tra_loi"] and "175" not in r["tra_loi"], "Tắt quyền sổ nợ (bộ quy tắc, không AI): cũng từ chối", r["tra_loi"])
    tl.quyen = lambda ma: dict(so_no=True, khoan_vay=False, loi_nhac=False)
    tt2 = trang_thai_moi()
    r = tl.xu_ly("thứ Sáu nhắc tui trả mối rau 3 triệu", "lan", now, tt2)
    kiem("tắt quyền lời nhắc" in r["tra_loi"] and not tt2["nhac_cho"], "Tắt quyền lời nhắc → không ghi tạm lời nhắc", r["tra_loi"])
    tt2["nhac"] = [dict(id="x1", ngay=now.date(), mo_ta_ngay="hôm nay", so_tien=None, nguoi_nhan=None, viec="trả mối")]
    kiem(not any("Em nhắc" in x["tra_loi"] for x in tl.tin_chu_dong("lan", now, tt2)),
         "Tắt quyền lời nhắc → lịch nền không gửi tin nhắc đến hạn")
    del tl.quyen

    # nhật ký trò chuyện: che + tự xóa
    import kenh_zalo as kz
    from datetime import datetime as dt
    tam = tempfile.mkdtemp()
    api = ApiZaloGia()
    gio = [dt(2026, 12, 17, 9, 45)]
    kenh = kz.KenhZalo(api, ai=None, dong_ho=lambda: gio[0], ghi_tep=True, thu_muc=tam)
    so = [0]

    def gui(chat, text):
        so[0] += 1
        kenh.xu_ly_su_kien({"event_name": "message.text.received", "message": {"message_id": f"nk{so[0]}", "text": text,
                            "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
    gui("N1", "/ho lan")
    gui("N1", "Anh Tám nợ 175 ngàn, số anh ấy 0912 345 678")
    gui("N1", "ai còn nợ")
    duong = os.path.join(tam, "nhat_ky.jsonl")
    with open(duong, encoding="utf-8") as f:
        nk = f.read()
    kiem("0912" not in nk and "Tám" not in nk and "Sáu" not in nk and "[SĐT]" in nk and "[TÊN]" in nk,
         "Nhật ký trò chuyện: số điện thoại, tên người đã che trước khi ghi", nk[:300])
    kiem("175.000" in nk and "xem_no" in nk and '"ms"' in nk, "Nhật ký vẫn giữ số tiền, ý định/hàm đã gọi, thời gian xử lý (để sửa lỗi)")
    cu = js.dumps(dict(luc="01/11/2026 08:00:00", vao="tin cũ"), ensure_ascii=False)
    with open(duong, "a", encoding="utf-8") as f:
        f.write(cu + "\n" + "dòng hỏng\n")
    xoa = kenh.don_nhat_ky()
    with open(duong, encoding="utf-8") as f:
        con = f.read()
    kiem(xoa == 1 and "tin cũ" not in con and "dòng hỏng" in con and "ai còn nợ" in con,
         "Tự xóa dòng cũ hơn 30 ngày; giữ tin gần đây (và dòng lạ, không đoán)", xoa)
    kz.NHAT_KY_DAY_DU = True
    try:
        gui("N1", "Chị Hạnh nợ 90 ngàn")
        with open(duong, encoding="utf-8") as f:
            kiem("Hạnh" in f.read(), "NHAT_KY_DAY_DU=1 (máy phát triển) → ghi nguyên văn để sửa lỗi")
    finally:
        kz.NHAT_KY_DAY_DU = False
    gio[0] = dt(2027, 1, 30, 9, 45)
    kenh.chay_lich()
    with open(duong, encoding="utf-8") as f:
        kiem("ai còn nợ" not in f.read(), "Lịch nền mỗi ngày tự dọn: sau hơn 30 ngày, tin cũ đã bị xóa")


# ------------------------------------------------------------------ 9d. so sánh cân kỳ
def so_sanh_can_ky():
    import nghiep_vu as nv
    import tac_tu
    print("\n9d. SO SÁNH CÂN KỲ (kỳ nào so với kỳ cùng loại, cùng độ dài)")
    tl, now = tao(NGAY_VONG_2)
    lech = []
    dang_do = ["hom_nay", "sang_nay", "tuan_nay", "thang_nay", "quy_nay", "nam_nay"]
    tron = ["hom_qua", "tuan_truoc", "thang_truoc", "quy_truoc", "nam_truoc"]
    for gio in (9, 15, 20):
        t = now.replace(hour=gio, minute=7)
        for ky in dang_do + tron:
            a, b, _, a2, b2, mt2 = nv._ky(ky, t)
            l1, l2 = (b - a).total_seconds(), (b2 - a2).total_seconds()
            if l1 <= 0:
                continue
            # kỳ đang dở: đúng bằng phần đã qua (chênh tối đa 1 ngày do tháng 30/31, năm nhuận); trọn kỳ: tối đa 3 ngày (tháng 28–31)
            cho_phep = 86400 if ky in dang_do else 3 * 86400
            if ky in ("hom_nay", "sang_nay"):
                cho_phep = 60
            if abs(l1 - l2) > cho_phep:
                lech.append((gio, ky, round(l1 / 3600, 1), round(l2 / 3600, 1), mt2))
    kiem(not lech, "Mọi kỳ so với khoảng cùng độ dài; kỳ đang dở chỉ so với phần đã qua tương ứng (hôm nay 9h ↔ hôm qua đến 9h)", lech)
    a, b, mt, a2, b2, mt2 = nv._ky("hom_nay", now)
    kiem(b2 - a2 == b - a and "từ 0:00 đến" in mt2, "Hôm nay so với hôm qua ĐẾN CÙNG GIỜ, ghi rõ khung giờ", mt2)
    a, b, mt, a2, b2, mt2 = nv._ky("quy_nay", now)
    kiem(a2.year == a.year - 1 and a2.month == a.month and (b2 - a2) == (b - a) and "quý 4/2025" in mt2,
         "Quý đang dở → so CÙNG QUÝ NĂM TRƯỚC, đúng số ngày đã qua (không so quý liền trước, không so cả năm)", mt2)
    a, b, mt, a2, b2, mt2 = nv._ky("quy_truoc", now)
    kiem(a2.year == a.year - 1 and a2.month == a.month and mt == "quý 3/2026" and mt2 == "quý 3/2025",
         "Quý trước → so quý đó của năm trước", (mt, mt2))
    r = tl.xu_ly("quý này bán được bao nhiêu", "lan", now, trang_thai_moi())
    kiem("quý 4/2025" in r["tra_loi"] and khop(r), "Bộ quy tắc trả lời quý này kèm so sánh với cùng kỳ quý 4/2025", r["tra_loi"][:200])
    r = nv.tong_ket(tl.gd[tl.gd["ho"] == "hoa"], now, "quy_nay")
    kiem(r["chenh_pt"] is None, "Cô Hoa mở tài khoản chưa đủ 1 năm → không có cùng quý năm trước, không đưa % so sánh", r["mo_ta_ss"])
    kiem("CÙNG ĐỘ DÀI" in tac_tu.HD_TAC_TU and "sáng nay với cả ngày hôm qua" in tac_tu.HD_TAC_TU,
         "Lời dặn AI: chỉ so hai khoảng cùng độ dài; không so một phần kỳ với trọn kỳ (sáng nay ↔ cả ngày hôm qua, quý ↔ cả năm)")

    # Chốt ở hàm `tinh`: AI tự lấy tổng hai khoảng khác độ dài ra trừ/chia → bị từ chối; phần-trong-tổng, trung bình vẫn được
    cc = tac_tu.CongCu(tl, "tam", now, trang_thai_moi(), {})
    for ky in ["hom_nay", "hom_qua", "sang_nay", "tuan_nay", "thang_truoc", "quy_nay", "nam_truoc", "nam_nay"]:
        cc.chay("tong_ket", {"ky": ky})
    R = {ky: nv.tong_ket(cc.gd, now, ky) for ky in ["hom_nay", "hom_qua", "tuan_nay", "thang_truoc", "quy_nay", "nam_truoc", "nam_nay"]}
    t = lambda ky, k="tong": R[ky][k]  # noqa: E731
    chan = [f"({t('hom_nay')} - {t('hom_qua')}) / {t('hom_qua')} * 100", f"{t('tuan_nay')} - {t('thang_truoc')}",
            f"({round(t('quy_nay') / 1e6, 1)} - {round(t('nam_truoc') / 1e6, 1)}) / {round(t('nam_truoc') / 1e6, 1)} * 100"]
    cho = [f"({t('hom_nay')} - {t('hom_nay', 'tong_ss')}) / {t('hom_nay', 'tong_ss')} * 100", f"{t('hom_qua')} - {t('hom_qua', 'tong_ss')}",
           f"{t('quy_nay')} / {t('nam_nay')} * 100", f"{t('quy_nay')} / 77"]
    kq_chan = [cc.chay("tinh", {"bieu_thuc": x}).get("loi") for x in chan]
    kq_cho = [cc.chay("tinh", {"bieu_thuc": x}).get("loi") for x in cho]
    kiem(all(x == "hai_khoang_khong_cung_do_dai" for x in kq_chan),
         "Hàm tinh từ chối so hôm nay (dở) ↔ cả hôm qua, tuần ↔ tháng, quý ↔ cả năm ngoái (kể cả số làm tròn)", kq_chan)
    kiem(not any(kq_cho), "Hàm tinh vẫn cho: hôm nay ↔ cùng giờ hôm qua, hôm qua ↔ hôm kia, quý chiếm % năm, trung bình ngày", kq_cho)

    # Bộ quy tắc: "A so với B" lấy A làm kỳ hỏi; B khác loại/khác độ dài → không so, nói rõ, đưa so sánh cùng kỳ
    tt = trang_thai_moi()
    r = tl.xu_ly("sáng giờ so với cả ngày hôm qua thì sao", "tam", now, tt)
    kiem(r["tra_loi"].startswith("Sáng nay") and "không cùng độ dài" in r["tra_loi"] and "cùng giờ hôm qua" in r["tra_loi"] and khop(r),
         "“Sáng giờ so với cả ngày hôm qua” → trả sáng nay, so cùng giờ hôm qua, nói rõ không so với cả ngày", r["tra_loi"][:160])
    r = tl.xu_ly("quý này so với cả năm ngoái", "tam", now, trang_thai_moi())
    kiem(r["tra_loi"].startswith("Quý 4/2026") and "không cùng độ dài" in r["tra_loi"] and "quý 4/2025" in r["tra_loi"],
         "“Quý này so với cả năm ngoái” → so cùng kỳ quý 4/2025, nói rõ không so với cả năm", r["tra_loi"][:160])
    r = tl.xu_ly("tháng này so với tháng trước", "tam", now, trang_thai_moi())
    kiem(r["tra_loi"].startswith("Tháng 12") and "cùng kỳ tháng trước" in r["tra_loi"] and "không cùng độ dài" not in r["tra_loi"],
         "“Tháng này so với tháng trước” → tháng này đến nay ↔ cùng kỳ tháng trước (không còn trả nhầm tháng trước)", r["tra_loi"][:160])
    tt = trang_thai_moi()
    tl.xu_ly("sáng giờ bán được nhiêu", "tam", now, tt)
    r = tl.xu_ly("so với cả ngày hôm qua thì sao", "tam", now, tt)
    kiem(r["tra_loi"].startswith("Sáng nay") and "không cùng độ dài" in r["tra_loi"],
         "Câu nối tiếp “so với cả ngày hôm qua thì sao” → vẫn là sáng nay, không đổi sang hỏi hôm qua", r["tra_loi"][:160])

def giao_dien():
    print("\n6. GIAO DIỆN STREAMLIT (chạy không cần trình duyệt)")
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(THU_MUC, "app.py"), default_timeout=180)
    at.run()
    kiem(not at.exception, "Mở app (giao diện điện thoại) không lỗi", at.exception and at.exception[0].message)
    nut = [b for b in at.button if (b.key or "").startswith("dt_goi_y_lan_0")]
    if kiem(bool(nut), "Có nút câu hỏi gợi ý trên khung điện thoại"):
        nut[0].click().run()
        tin = at.session_state["hoi_thoai"]["lan"]
        kiem(not at.exception and tin[-1]["vai"] == "assistant" and "Sáng nay" in tin[-1]["noi_dung"],
             "Bấm câu gợi ý “Sáng giờ bán được nhiêu?” → trợ lý trả lời", tin[-1]["noi_dung"][:120])
    at.sidebar.toggle[0].set_value(False).run()
    kiem(not at.exception, "Chuyển sang giao diện gốc không lỗi", at.exception and at.exception[0].message)
    for ten_tab in ("Phân cụm", "Đo kiểm"):
        kiem(not at.exception, f"Tab {ten_tab} hiển thị không lỗi")
    # tab “App Ngân hàng A”: bấm lấy mã → hiện đúng mã theo giờ mà bot Zalo sẽ tính ra
    import time as _t
    import lien_ket as lk
    nut_ma = [b for b in at.button if b.key == "nh_lay_ma"]
    if kiem(bool(nut_ma), "Tab App Ngân hàng A có nút “Bật Trợ lý trên Zalo – lấy mã liên kết”"):
        nut_ma[0].click().run()
        html = " ".join(m.value for m in at.markdown)
        so = re.search(r"class='nh-ma'>([A-Z0-9]{3})-([A-Z0-9]{3})<", html)
        dung = so and so.group(1) + so.group(2) in {lk.ma_theo_gio(None, "lan", lk.khung(_t.time()) - i) for i in (0, 1)}
        kiem(not at.exception and dung, "Bấm lấy mã → hiện mã 6 ký tự chữ + số, đếm ngược, đúng mã bot Zalo tự tính",
             so and so.group(0))


# ------------------------------------------------------------------ 11. bên thứ ba: Open API nhiều ngân hàng
def ben_thu_ba():
    """11. Chế độ bên thứ ba (Thông tư 64/2024/TT-NHNN, nhóm b): gom đúng dữ liệu từ 3 ngân hàng, luồng đồng ý – token –
    thu hồi, bot Zalo kết nối / thu hồi ngân hàng, API HTTP."""
    import tempfile
    from du_lieu import CauHinhDemo, sinh_giao_dich
    from ket_noi_ngan_hang import KetNoiNganHang, chuan_hoa, khoa_nguoi
    from open_api_gia_lap import NGUOI_NHA, SAN_TMDT_HO
    from may_chu_gia_lap import MayChu
    from urllib.parse import parse_qs, urlsplit
    from ket_noi_ngan_hang import REDIRECT_URI, nhan_chuyen_ve, tham_so_uy_quyen
    from open_api_gia_lap import (HAN_MA_UY_QUYEN_GIAY, HAN_VE_TRUY_CAP_GIAY, MA_NH, SO_NGAY_TOI_DA, TAI_KHOAN_NH, LoiApi,
                                  OpenApiGiaLap, ma_thach_thuc, ngan_hang_nhan, tach_theo_ngan_hang)
    print("\n11. BÊN THỨ BA – OPEN API 3 NGÂN HÀNG GIẢ LẬP (A, B, C)")
    now = datetime.combine(NGAY_CHUNG_KET, dtime(9, 45))
    nguon = lambda den: sinh_giao_dich(CauHinhDemo(den.date(), den.time()))  # noqa: E731
    dh = [1_800_000_000.0]
    mc = MayChu(tempfile.mkdtemp(prefix="btb_"))
    api = OpenApiGiaLap(mc, nguon, dong_ho_epoch=lambda: dh[0])
    kn = KetNoiNganHang(api, mc, dong_ho_epoch=lambda: dh[0])

    def loi(f, *a, **k):
        try:
            f(*a, **k)
            return None
        except LoiApi as e:
            return e.ma

    # --- 11a. dữ liệu: gom đủ ngân hàng = dữ liệu gốc, không mất, không trùng, không đổi loại
    kn.nap_mac_dinh({h: tuple(TAI_KHOAN_NH[h]) for h in TAI_KHOAN_NH})
    goc = nguon(now).reset_index(drop=True)
    t0 = time.time()
    g = kn.giao_dich(["lan", "tam", "hoa"], now)
    giay_gom = time.time() - t0
    # tiền người nhà là khoản THÊM (giả lập ở phía ngân hàng, không có trong dữ liệu gốc) → so phần còn lại với dữ liệu gốc
    khoa_nn = {khoa_nguoi(tk, ten) for ds in NGUOI_NHA.values() for ten, tk, _, _ in ds}
    ten_nn = {ten for ds in NGUOI_NHA.values() for ten, _, _, _ in ds}
    g_nn, g = g[g.khoa_nguoi.isin(khoa_nn)], g[~g.khoa_nguoi.isin(khoa_nn)]
    # tiền sàn TMĐT trả doanh thu (cô Hoa bán Shopee) cũng là khoản THÊM ở phía ngân hàng → tách riêng rồi kiểm
    khoa_san = {khoa_nguoi(x["so_tk"], x["ten"]) for x in SAN_TMDT_HO.values()}
    g_san, g = g[g.khoa_nguoi.isin(khoa_san)], g[~g.khoa_nguoi.isin(khoa_san)]
    kiem(len(g_san) > 0 and (g_san.loai == "san_tmdt").all() and set(g_san.ho) == set(SAN_TMDT_HO)
         and (g_san.thoi_gian.dt.weekday == 0).all() and g_san.thoi_gian.min() >= goc[goc.ho == "hoa"].thoi_gian.min(),
         f"Tiền sàn TMĐT ({len(g_san)} khoản, thứ Hai hằng tuần, chỉ từ ngày cô Hoa có tài khoản) → loại “sàn TMĐT”, không tính "
         "doanh thu (sàn đã khấu trừ thuế – NĐ 117/2025)")
    kiem(len(g_nn) > 0 and (g_nn.xac_nhan == "mac_dinh").all() and (g_nn.loai == "ban_hang").all(),
         f"Tiền người nhà ({len(g_nn)} khoản) không bao giờ được coi là “chắc chắn tiền hàng”; chưa đánh dấu thì tạm tính là "
         "doanh thu (như cơ quan thuế)")
    cot = ["ho", "thoi_gian", "so_tien", "loai"]
    a = goc[cot].assign(thoi_gian=goc["thoi_gian"].astype("datetime64[s]")).sort_values(cot).reset_index(drop=True)
    b = g[cot].assign(thoi_gian=g["thoi_gian"].astype("datetime64[s]")).sort_values(cot).reset_index(drop=True)
    kiem(a.equals(b), f"Gom 3 ngân hàng → đúng từng khoản của dữ liệu gốc ({len(goc):,} khoản: hộ, giờ, số tiền, loại)".replace(",", "."))
    kiem(all(goc[goc.ho == h].so_tien.sum() == g[g.ho == h].so_tien.sum() for h in TAI_KHOAN_NH),
         "Tổng tiền từng hộ sau khi gom = tổng gốc")
    kiem(giay_gom < 5, f"Gom 3 hộ × các ngân hàng nhanh ({giay_gom:.1f} giây < 5)")
    phan = {h: sorted(g[g.ho == h].ma_nh.unique()) for h in TAI_KHOAN_NH}
    kiem(phan == {h: sorted(TAI_KHOAN_NH[h]) for h in TAI_KHOAN_NH}, "Mỗi hộ có tiền vào ở đúng các ngân hàng của mình", phan)
    kiem(not g["nguoi_chuyen"].isin(["NGUYEN THI LAN", "TRAN VAN TAM", "LE THI HOA"]).any(),
         "Họ tên đầy đủ của chủ tài khoản (ngân hàng trả về) đã được che trước khi dùng")
    tho_du = tach_theo_ngan_hang(goc, den=now)
    tho = tho_du[~tho_du.ten_doi_ung.isin(ten_nn | {x["ten"] for x in SAN_TMDT_HO.values()})]
    vao = tho[tho.so_tien > 0]
    kiem(len(vao) == len(goc) and (tho.so_tien < 0).sum() == (goc.loai == "tu_chuyen").sum(),
         "Tách theo ngân hàng: mỗi khoản vào đúng 1 ngân hàng; mỗi lần tự chuyển có 1 khoản ra ở tài khoản cá nhân")
    nh_dong = ngan_hang_nhan(goc)
    kiem(all((nh_dong[(goc.ho == h).to_numpy()] == "a").sum() == len(vao[(vao.ho == h) & (vao.nh == "a")]) for h in TAI_KHOAN_NH),
         "App ngân hàng và Open API chia tiền vào ngân hàng giống hệt nhau")
    # --- 11b. 3 định dạng khác nhau → chuẩn hóa ra cùng một bảng
    tok = kn.ket_noi("lan")
    dung = True
    for nh in MA_NH:
        kq = api.lich_su_giao_dich(nh, tok[nh]["token"], TAI_KHOAN_NH["lan"][nh], now)
        ch = chuan_hoa(nh, kq)
        r = tho_du[(tho_du.ho == "lan") & (tho_du.nh == nh)]
        x = sorted(zip(ch["thoi_gian"].astype("datetime64[s]").astype("int64"), ch["so_tien"].astype("int64")))
        y = sorted(zip(r["thoi_gian"].astype("datetime64[s]").astype("int64"), r["so_tien"].astype("int64")))
        dung &= x == y
    cot_moi = {nh: list(api.lich_su_giao_dich(nh, tok[nh]["token"], TAI_KHOAN_NH["lan"][nh], now)["giao_dich"].columns)[:3]
               for nh in MA_NH}
    kiem(dung and len({tuple(v) for v in cot_moi.values()}) == 3,
         "3 ngân hàng trả 3 định dạng khác nhau (giờ ISO / dd-mm / epoch; tiền có dấu / C-D / IN-OUT) → chuẩn hóa khớp từng khoản",
         cot_moi)
    # --- 11c. phân loại tự chuyển vẫn đúng khi thiếu ngân hàng chứa tài khoản cá nhân
    kn.thu_hoi("lan", "c")
    g2 = kn.giao_dich_ho("lan", now)[0]
    g2 = g2[~g2.khoa_nguoi.isin(khoa_nn)]
    so_tc = (goc[goc.ho == "lan"].loai == "tu_chuyen").sum()
    kiem(so_tc > 0 and (g2.loai == "tu_chuyen").sum() == so_tc and not (g2.ma_nh == "c").any(),
         f"Bỏ C (tài khoản cá nhân chị Lan): vẫn nhận ra {so_tc}/{so_tc} lần tự chuyển, không tính là tiền bán hàng")
    kiem(g2[g2.loai == "ban_hang"].so_tien.sum() == goc[(goc.ho == "lan") & (goc.loai == "ban_hang")].so_tien.sum()
         - vao[(vao.ho == "lan") & (vao.nh == "c")].so_tien.sum(), "Bỏ C: tiền bán hàng giảm đúng bằng phần vào C")

    # --- 11d. luồng chuyển hướng (Thông tư 64, Phụ lục 01 mục 3) – đồng ý – token – thu hồi
    sdt = "0900000001"
    kiem(ma_thach_thuc("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk") == "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
         "PKCE (S256) tính đúng ví dụ chuẩn của RFC 7636, phụ lục B")
    ver = "Xi-Mi_bi-mat_" + "k" * 40
    ts = tham_so_uy_quyen("trang-thai-ngau-nhien-01", ma_thach_thuc(ver))

    lan_dy = [0]

    def dong_y(nh="c", so=sdt, ok=True):
        """Mỗi lần = một đường dẫn mới (code_verifier / code_challenge mới, như Xì Mi tạo): một đường dẫn chỉ đồng ý được một lần."""
        nonlocal ver, ts
        lan_dy[0] += 1
        ver = f"Xi-Mi_bi-mat_{lan_dy[0]:02d}_" + "k" * 40
        ts = tham_so_uy_quyen(f"trang-thai-ngau-nhien-{lan_dy[0]:02d}", ma_thach_thuc(ver))
        r = api.uy_quyen(nh, ts, so, ok)
        return r, {a: b[0] for a, b in parse_qs(urlsplit(r["chuyen_ve"]).query).items()}

    def tt_dy(ma_dy):
        return next(x["trang_thai"] for x in api.ds_dong_y_cua_khach("c", sdt) if x["ma_dong_y"] == ma_dy)
    kiem(loi(api.kiem_yeu_cau_uy_quyen, "c", dict(ts, client_id="vi-abc")) == "chua_ky_hop_dong",
         "Ứng dụng chưa ký hợp đồng Open API → trang ngân hàng từ chối ngay, không chuyển khách đi đâu")
    kiem(loi(api.kiem_yeu_cau_uy_quyen, "c", dict(ts, redirect_uri="https://ke-gian.example/hung-ma")) == "sai_dia_chi_chuyen_ve",
         "Kẻ gian sửa địa chỉ chuyển về trong đường dẫn để hứng mã ủy quyền → bị từ chối (chỉ nhận địa chỉ đã đăng ký)")
    kiem(loi(api.kiem_yeu_cau_uy_quyen, "c", dict(ts, scope="PIS")) == "pham_vi_khong_hop_le",
         "Xin quyền khác “xem tài khoản” (vd. thanh toán) → bị từ chối")
    kiem(loi(api.kiem_yeu_cau_uy_quyen, "c", {a: b for a, b in ts.items() if a != "code_challenge"}) == "yeu_cau_khong_hop_le"
         and loi(api.kiem_yeu_cau_uy_quyen, "c", dict(ts, state="ngan")) == "yeu_cau_khong_hop_le",
         "Thiếu PKCE (code_challenge) hoặc state → bị từ chối")
    kiem(not any(hasattr(api, f) for f in ("chuyen_tien", "thanh_toan", "khoi_tao_thanh_toan", "tao_dong_y", "duyet")),
         "Open API giả lập không có hàm chuyển tiền / thanh toán")
    kiem(loi(api.uy_quyen, "b", ts, "0900000003") == "khong_co_tai_khoan",
         "Cô Hoa không có tài khoản ở B → không cấp quyền rỗng")
    r, q = dong_y()
    kiem(r["chuyen_ve"].startswith(REDIRECT_URI + "?") and q.get("state") == ts["state"] and q.get("code"),
         "Khách đăng nhập, bấm Đồng ý → ngân hàng chuyển về ĐÚNG địa chỉ đã đăng ký, kèm mã ủy quyền và state ban đầu")
    kiem(loi(api.cap_token, "c", q["code"], "doan-bua-" + "x" * 40, "Xì Mi", REDIRECT_URI) == "pkce_sai",
         "Nhặt được mã ủy quyền mà không có code_verifier của Xì Mi → không đổi được token (PKCE)")
    kiem(loi(api.cap_token, "c", q["code"], ver, "Xì Mi", "https://khac.example/ve") == "sai_dia_chi_chuyen_ve",
         "Đổi mã với địa chỉ chuyển về khác lúc xin → bị từ chối")
    t0 = api.cap_token("c", q["code"], ver, "Xì Mi", REDIRECT_URI)
    kiem(loi(api.cap_token, "c", q["code"], ver, "Xì Mi", REDIRECT_URI) == "ma_da_dung"
         and loi(api.ds_tai_khoan, "c", t0["access_token"]) == "da_thu_hoi"
         and loi(api.lam_moi_token, "c", t0["refresh_token"], "Xì Mi") == "da_thu_hoi",
         "Mã ủy quyền dùng lần hai → từ chối VÀ ngân hàng thu hồi cả hai vé đã cấp từ mã đó (RFC 6749 mục 4.1.2)")
    r, q = dong_y()
    dh[0] += HAN_MA_UY_QUYEN_GIAY + 1
    kiem(loi(api.cap_token, "c", q["code"], ver, "Xì Mi", REDIRECT_URI) == "ma_het_han" and tt_dy(r["ma_dong_y"]) == "khong_hoan_tat",
         "Mã ủy quyền quá 10 phút → không đổi được; sự đồng ý ghi “chưa hoàn tất”, không thành quyền xem treo")
    r, q = dong_y(ok=False)
    kiem(q.get("error") == "access_denied" and "code" not in q and q.get("state") == ts["state"] and tt_dy(r["ma_dong_y"]) == "tu_choi",
         "Bấm Từ chối → chuyển về báo access_denied, không có mã ủy quyền")
    r, q = dong_y()
    t = api.cap_token("c", q["code"], ver, "Xì Mi", REDIRECT_URI)
    tep = open(mc.duong_dan, encoding="utf-8").read()
    kiem(t["access_token"] not in tep and t["refresh_token"] not in tep and q["code"] not in tep,
         "Ngân hàng chỉ lưu bản băm của hai vé và của mã ủy quyền")
    kiem(t["het_han_ve"] - dh[0] == HAN_VE_TRUY_CAP_GIAY and t["het_han"] - dh[0] == SO_NGAY_TOI_DA * 86400,
         "Đổi mã được HAI vé: access_token sống 1 giờ, refresh_token sống tới hết sự đồng ý (180 ngày)")
    kiem(loi(api.ds_tai_khoan, "c", t["refresh_token"]) == "token_khong_hop_le", "refresh_token không dùng để đọc dữ liệu")
    kiem(loi(api.ds_tai_khoan, "c", "xm_sai") == "token_khong_hop_le", "Token sai → bị từ chối")
    kiem(loi(api.ds_tai_khoan, "b", t["access_token"]) == "token_khong_hop_le", "Token của C không dùng được ở B")
    kiem(loi(api.lich_su_giao_dich, "c", t["access_token"], TAI_KHOAN_NH["hoa"]["c"], now) == "khong_tim_thay",
         "Token của chị Lan không đọc được tài khoản của cô Hoa")
    n0 = sum(x["so_lan"] for x in api.nhat_ky_truy_cap("c", sdt, 100))
    api.ds_tai_khoan("c", t["access_token"])
    api.lich_su_giao_dich("c", t["access_token"], TAI_KHOAN_NH["lan"]["c"], now)
    kiem(sum(x["so_lan"] for x in api.nhat_ky_truy_cap("c", sdt, 100)) == n0 + 2, "Mỗi lần đọc dữ liệu đều được ngân hàng ghi nhật ký")
    dh[0] += HAN_VE_TRUY_CAP_GIAY + 1
    kiem(loi(api.ds_tai_khoan, "c", t["access_token"]) == "token_het_gio" and api.kiem_tra_token("c", t["refresh_token"],
                                                                                                "Xì Mi")["con_hieu_luc"],
         "Quá 1 giờ: access_token hết dùng (token_het_gio), sự đồng ý vẫn còn")
    t2 = api.lam_moi_token("c", t["refresh_token"], "Xì Mi")
    kiem(api.ds_tai_khoan("c", t2["access_token"]) and t2["het_han"] == t["het_han"]
         and loi(api.lam_moi_token, "c", t["refresh_token"], "Xì Mi") == "token_khong_hop_le"
         and loi(api.lam_moi_token, "c", t2["access_token"], "Xì Mi") == "token_khong_hop_le",
         "Làm mới (API 3.3): refresh_token đổi lấy cặp vé mới, refresh cũ dùng lại bị từ chối, access không dùng để làm mới; hạn "
         "KHÔNG kéo dài quá hạn đã đồng ý")
    dh[0] += SO_NGAY_TOI_DA * 86400 + 60
    kiem(loi(api.ds_tai_khoan, "c", t2["access_token"]) == "het_han" and loi(api.lam_moi_token, "c", t2["refresh_token"], "Xì Mi")
         == "het_han", f"Quá {SO_NGAY_TOI_DA} ngày → cả đọc lẫn làm mới đều bị từ chối, phải xin đồng ý lại")
    r, q = dong_y()
    t3 = api.cap_token("c", q["code"], ver, "Xì Mi", REDIRECT_URI)
    api.thu_hoi("c", ma_dong_y=r["ma_dong_y"], sdt=sdt, boi="khach")
    kiem(loi(api.ds_tai_khoan, "c", t3["access_token"]) == "da_thu_hoi", "Khách thu hồi trong app → Xì Mi đọc lại bị từ chối ngay")

    # --- 11e. bot Zalo ở chế độ bên thứ ba
    from kenh_zalo import KenhZalo
    mc2 = MayChu(tempfile.mkdtemp(prefix="btb_zalo_"))
    zl = ApiZaloGia()
    k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc2, dong_ho=lambda: now, che_do="ben_thu_ba")
    so = [0]

    def n(text, chat="B1"):
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"b{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

    def lich():
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        return "\n\n".join(x for _, x in zl.da_gui[dau:])

    def tong(r):
        m = re.search(r"tổng \*\*([\d.]+) đồng\*\*", r)
        return int(m.group(1).replace(".", "")) if m else None

    r = n("/ho lan")
    kiem("không phải ngân hàng" in r and "Ngân hàng A, Ngân hàng B" in r,
         "Chào: nói rõ Xì Mi là bên thứ ba, không phải ngân hàng; liệt kê ngân hàng đang xem")
    r1 = n("sáng giờ bán được nhiêu")
    kiem("Trong đó: Ngân hàng A" in r1 and "Ngân hàng B" in r1 and "Ngân hàng C" not in r1,
         "Tổng kết có dòng chia theo ngân hàng (chỉ các ngân hàng đã kết nối)")
    r = n("kết nối ngân hàng")
    kiem("3 – Ngân hàng C" in r and "(đã kết nối)" in r, "“kết nối ngân hàng” → danh sách để nhắn số chọn")
    # Ngân hàng A: luồng chuyển hướng (đường dẫn). Hộ anh Tâm thu hồi A trước để thử kết nối lại bằng đường dẫn.
    n("/ho tam", chat="T1")
    n("thu hồi ngân hàng A", chat="T1")
    n("1", chat="T1")
    r = n("kết nối ngân hàng A", chat="T1")
    url = (re.findall(r"https?://\S+", r) or [""])[-1]
    cho = k.kn.dang_cho("tam")
    st_ = next(iter(cho), "")
    kiem(url.startswith("http://localhost:8502/?nh=a&response_type=code&client_id=xi-mi") and f"state={st_}" in url
         and "code_challenge_method=S256" in url and "code_challenge=" in url and zl.da_gui[-1] == ("T1", url),
         "Kết nối A → bot gửi ĐƯỜNG DẪN tới trang ủy quyền của Ngân hàng A (state + PKCE), gửi riêng dạng chữ thường để không hỏng link")
    kiem("mã đối chiếu" not in r and "không nhắn vào Zalo" in r and "10 phút" in r and "180 ngày" in r and "giả mạo" in r
         and "app Ngân hàng A" in r,
         "Tin kèm đường dẫn: 4 bước (app A tự mở), mật khẩu chỉ nhập trong app / trang ngân hàng, 1 lần trong 10 phút, cảnh báo link giả mạo")
    kiem(not lich(), "Khách chưa bấm đường dẫn → bot chưa báo gì")
    bam_duong_dan(k, r, sdt="0900000002")
    r = lich()
    kiem("Đã kết nối **Ngân hàng A**" in r and "hết hạn ngày" in r,
         "Khách đăng nhập, bấm Đồng ý ở Ngân hàng A → ngân hàng chuyển về Xì Mi → bot tự báo “Đã kết nối”, có ngày hết hạn")
    # Ngân hàng C: mã qua tin nhắn
    r = n("3")
    kiem("số tài khoản" in r and "mã gửi qua tin nhắn" in r, "Chọn C → hỏi số tài khoản (Ngân hàng C xác nhận bằng mã qua tin nhắn)")
    r = n("8860 010 001")
    ma_c = mc2.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
    r = n(ma_c)
    kiem("Đã kết nối **Ngân hàng C**" in r and "hết hạn ngày" in r,
         "Nhắn mã Ngân hàng C gửi tới điện thoại → Xì Mi gửi ngân hàng kiểm → “Đã kết nối”, có ngày hết hạn")
    r2 = n("sáng giờ bán được nhiêu")
    kiem("Ngân hàng C" in r2 and tong(r2) > tong(r1), "Thêm C → tổng tiền vào tăng, có dòng Ngân hàng C", (tong(r1), tong(r2)))
    k_cu = KenhZalo(ApiZaloGia(), ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="v2_")), dong_ho=lambda: now,
                    che_do="ngan_hang")
    dau = len(k_cu.api.da_gui)
    for i, c in enumerate(("/ho lan", "sáng giờ bán được nhiêu")):
        k_cu.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"v{i}", "text": c, "from": {"id": "V", "is_bot": False}, "chat": {"id": "V", "chat_type": "PRIVATE"}}})
    r_cu = k_cu.api.da_gui[-1][1] if len(k_cu.api.da_gui) > dau else ""
    r_cu = next((x for _, x in reversed(k_cu.api.da_gui) if "tổng **" in x), r_cu)
    kiem(tong(r2) == tong(r_cu), "Kết nối đủ ngân hàng → con số y như kịch bản demo Vòng 2 (không mất, không trùng)",
         (tong(r2), tong(r_cu)))
    r = n("tháng này còn nợ trả góp bao nhiêu")
    kiem("chưa xem được khoản vay" in r, "Hỏi khoản vay → bên thứ ba nói rõ không xem được, chỉ chỗ xem")
    dy_sen = k.kn.ket_noi("lan")["b"]["ma_dong_y"]
    k.api_nh.thu_hoi("b", ma_dong_y=dy_sen, sdt="0900000001", boi="khach")
    r = lich()
    r3 = n("sáng giờ bán được nhiêu")
    kiem("**Ngân hàng B**" in r and "thu hồi" in r and "Ngân hàng B" not in r3,
         "Khách thu hồi B trong app → bot tự báo, các câu sau không tính B nữa")
    r = n("thu hồi ngân hàng C")
    r = n("1")
    kiem("đã **thu hồi**" in r and k.kn.da_ket_noi("lan") == ["a"], "Nhắn “thu hồi ngân hàng C” → xác nhận → bot tự thu hồi token")
    r = n("ngân hàng đã kết nối")
    kiem("Ngân hàng A" in r and "Chưa kết nối: Ngân hàng B, Ngân hàng C" in r, "“ngân hàng đã kết nối” → liệt kê đúng, có hạn")
    r = n("hôm nay bán được nhiêu")
    kiem(tong(r) is not None and "Trong đó" not in r, "Còn một ngân hàng → không hiện dòng chia theo ngân hàng")

    # --- 11f. API HTTP (FastAPI – tùy chọn)
    try:
        from fastapi.testclient import TestClient
    except ImportError:
        print("  [--]  Bỏ qua API HTTP: chưa cài fastapi (pip install fastapi uvicorn httpx)")
        return
    os.environ["THU_MUC_MAY_CHU_DEMO"] = tempfile.mkdtemp(prefix="btb_http_")
    import importlib
    import api_http
    importlib.reload(api_http)
    c = TestClient(api_http.app)
    H = {"X-Client-Id": "xi-mi", "X-Client-Secret": "demo-secret-xi-mi"}
    ver = "http-bi-mat-" + "z" * 40
    ts = tham_so_uy_quyen("trang-thai-http-0001", ma_thach_thuc(ver))
    r = c.get("/c/open-api/v1/authorize", params=ts)
    kiem(r.status_code == 200 and r.json()["trang_dang_nhap"].startswith("http://localhost:8502/?nh=c&response_type=code"),
         "HTTP: GET /authorize (API Xác nhận và lấy sự đồng ý) → trỏ tới trang đăng nhập / đồng ý của ngân hàng")
    r = c.get("/c/open-api/v1/authorize", params=ts, headers={"Accept": "text/html"}, follow_redirects=False)
    kiem(r.status_code == 302 and r.headers["location"].startswith("http://localhost:8502/?nh=c"),
         "HTTP: trình duyệt mở /authorize → ngân hàng chuyển sang trang đăng nhập (302)")
    kiem(c.get("/c/open-api/v1/authorize", params=dict(ts, redirect_uri="https://ke-gian.example/x")).status_code == 400,
         "HTTP: địa chỉ chuyển về lạ → 400, không chuyển đi đâu")
    cv = c.post("/c/demo/customer/authorize", json={"so_dien_thoai": sdt, "tham_so": ts}).json()["chuyen_ve"]
    code = parse_qs(urlsplit(cv).query)["code"][0]
    kiem(c.post("/c/open-api/v1/token", json={"code": code, "code_verifier": ver}, headers={**H, "X-Client-Secret": "sai"}).status_code
         == 401, "HTTP: sai client_secret → 401")
    r = c.post("/c/open-api/v1/token", json={"code": code, "code_verifier": "sai-" + "q" * 40}, headers=H)
    kiem(r.status_code == 400 and r.json().get("loi") == "pkce_sai", "HTTP: code_verifier sai → 400 pkce_sai")
    t = c.post("/c/open-api/v1/token", json={"code": code, "code_verifier": ver}, headers=H).json()
    A = {**H, "Authorization": "Bearer " + t["access_token"]}
    gd_http = c.get(f"/c/open-api/v1/accounts/{TAI_KHOAN_NH['lan']['c']}/transactions", params={"gioi_han": 3}, headers=A).json()
    kiem(gd_http.get("dinh_dang") == "c-json" and len(gd_http.get("giao_dich", [])) == 3 and "direction" in gd_http["giao_dich"][0],
         "HTTP: /authorize → khách đồng ý trên trang ngân hàng → /token (PKCE) → đọc lịch sử giao dịch (định dạng riêng của C)")
    kiem(c.post("/c/open-api/v1/payments", headers=A).status_code == 404, "HTTP: không có API chuyển tiền")
    t2 = c.post("/c/open-api/v1/token", json={"grant_type": "refresh_token", "refresh_token": t["refresh_token"]}, headers=H)
    A = {**H, "Authorization": "Bearer " + t2.json().get("access_token", "")}
    kiem(t2.status_code == 200 and c.get("/c/open-api/v1/accounts", headers=A).status_code == 200,
         "HTTP: POST /token với grant_type=refresh_token → cặp vé mới, đọc được")
    c.post("/c/open-api/v1/revoke", headers=A)
    r = c.get("/c/open-api/v1/accounts", headers=A)
    kiem(r.status_code == 401 and r.json().get("loi") == "da_thu_hoi", "HTTP: sau khi thu hồi → 401, lỗi “da_thu_hoi”")
    kiem(c.get("/openapi.json").status_code == 200, "HTTP: có trang tài liệu /docs (OpenAPI)")
    # kiểu mã qua tin nhắn (C) và duyệt trên app (B) qua HTTP
    kiem([x["kieu_dong_y"] for x in c.get("/").json()["ngan_hang"]] == ["chuyen_huong", "tren_app", "otp"],
         "HTTP: danh mục nói rõ kiểu đồng ý của từng ngân hàng")
    r = c.post("/c/open-api/v1/consents/otp", json={"so_tai_khoan": TAI_KHOAN_NH["lan"]["c"]}, headers=H)
    ma_yc = r.json()["ma_yeu_cau"]
    sms = c.get("/c/demo/customer/sms", params={"so_dien_thoai": "0900000001"}).json()["tin_nhan"][-1]["noi_dung"]
    ma_otp = re.search(r"Ma OTP (\d{6})", sms).group(1)
    kiem(r.status_code == 200 and ma_otp not in r.text and "XI MI XEM" in sms
         and c.post("/c/open-api/v1/consents/otp", json={"so_tai_khoan": "1"}, headers=H).status_code == 404
         and c.post("/c/open-api/v1/consents/otp", json={"so_tai_khoan": "1"}).status_code == 422,
         "HTTP: POST /consents/otp → ngân hàng nhắn mã tới điện thoại (kết quả trả bên thứ ba không có mã); số tài khoản lạ → 404; "
         "thiếu xác thực → bị từ chối")
    r_sai = c.post(f"/c/open-api/v1/consents/otp/{ma_yc}/verify", json={"otp": "000000" if ma_otp != "000000" else "111111"}, headers=H)
    r = c.post(f"/c/open-api/v1/consents/otp/{ma_yc}/verify", json={"otp": ma_otp}, headers=H)
    A = {**H, "Authorization": "Bearer " + r.json().get("access_token", "")}
    kiem(r_sai.status_code == 400 and r_sai.json().get("con_lai") == 4 and r.status_code == 200
         and c.get("/c/open-api/v1/accounts", headers=A).json()["tai_khoan"][0]["ten_chu_tk"] == "NGUYEN THI LAN",
         "HTTP: /consents/otp/{ma}/verify: sai mã → 400 kèm số lần còn lại; đúng mã → vé, đọc được tài khoản")
    r = c.post("/b/open-api/v1/consents/app", json={"so_dien_thoai": "0900000001"}, headers=H).json()
    cho = c.get(f"/b/open-api/v1/consents/app/{r['ma_yeu_cau']}", headers=H).json()
    c.post("/b/demo/customer/app-approve", json={"so_dien_thoai": "0900000001", "ma_yeu_cau": r["ma_yeu_cau"], "so_chon": r["so_khop"]})
    xong = c.get(f"/b/open-api/v1/consents/app/{r['ma_yeu_cau']}", headers=H).json()
    lan2 = c.get(f"/b/open-api/v1/consents/app/{r['ma_yeu_cau']}", headers=H)
    kiem(cho == {"trang_thai": "cho"} and 10 <= r["so_khop"] <= 99 and xong.get("trang_thai") == "da_duyet" and "access_token" in xong
         and lan2.status_code == 400,
         "HTTP: /consents/app → số khớp; hỏi kết quả: 'cho' → khách duyệt đúng số trong app → 'da_duyet' + vé (chỉ một lần)")


def tach_bach_tien_hang():
    """11h. Tách bạch tiền hàng (thuế 2026): mặc định tính là doanh thu; qua mã QR quầy (tài khoản định danh) = chắc chắn;
    chủ hộ đánh dấu tiền cá nhân (nhớ người); ngân hàng KHÔNG có tài khoản định danh vẫn chạy; báo tiền vào có tên ngân hàng."""
    import tempfile
    import tach_bach as tb
    import y_dinh_du_phong as ydp
    from kenh_zalo import KenhZalo
    from ket_noi_ngan_hang import khoa_nguoi
    from may_chu_gia_lap import MayChu
    from open_api_gia_lap import NGUOI_NHA, TAI_KHOAN_NH, TK_DINH_DANH, ngan_hang_nhan
    print("\n11h. TÁCH BẠCH TIỀN HÀNG (2 tầng: Open API cơ bản + tài khoản định danh)")
    now = datetime.combine(NGAY_CHUNG_KET, dtime(9, 45))
    zl = ApiZaloGia()
    k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="tach_")), dong_ho=lambda: now, che_do="ben_thu_ba")
    k.kn.nap_mac_dinh({"lan": ("a", "b", "c")}, lam_lai=True)
    so = [0]

    def n(text, chat="T1"):
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"t{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

    g = k.kn.giao_dich_ho("lan", now)[0]
    ban = g[g.loai == "ban_hang"]
    ty = ban.groupby("ma_nh").apply(lambda x: (x.xac_nhan == "qr_quay").mean(), include_groups=False).round(2).to_dict()
    kiem(ty.get("a", 0) > 0.9 and ty.get("b", 0) > 0.9 and ty.get("c", 1) == 0,
         "A, B có tài khoản định danh → >90% tiền hàng “chắc chắn” (qua số phụ); C không có → 0% chắc chắn", ty)
    tc = ban[ban.ma_nh == "c"]
    ty_c = round(float((tc.xac_nhan == "qr_ghi_chu").mean()), 2)
    kiem(ty_c > 0.85, f"C không có tài khoản định danh vẫn nhận ra {ty_c:.0%} tiền hàng nhờ ghi chú “TIEN HANG” của mã QR quầy")
    goc = g[g.khoa_nguoi.isin({khoa_nguoi(tk, ten) for ten, tk, _, _ in NGUOI_NHA["lan"]})]
    kiem(len(goc) and (~goc.xac_nhan.isin(["qr_quay", "qr_ghi_chu"])).all(),
         "Tiền người nhà không bao giờ lọt vào nhóm tiền hàng theo mã QR quầy (số phụ hay ghi chú)")
    tu, den = tb.ky_thang(now)[:2]
    ds = tb.khoan_can_xem(g, tu, den)
    kiem(ds and ds[0]["so_tien"] == 2_000_000 and "ME GUI CON" in ds[0]["noi_dung"] and all(x["so_tien"] >= tb.NGUONG_CAN_XEM for x in ds),
         "Khoản cần hỏi: lớn trước (2 triệu mẹ chị Lan chuyển tối 27/12), chỉ khoản ≥ 200 ngàn không có dấu hiệu mã QR quầy")

    r = n("/ho lan")
    r = n("tách tiền hàng")
    kiem("Chắc chắn – qua số phụ" in r and "ghi chú “TIEN HANG”" in r and "Tạm tính là tiền hàng" in r
         and "Ngân hàng C chưa có tài khoản định danh" in r
         and "cơ quan thuế là bên quyết định" in r, "“tách tiền hàng” → bảng: chắc chắn / theo ghi chú QR / tạm tính / không phải")
    tong_truoc = tb.bao_cao(g, tu, den)["tien_hang"]["tong"]
    r = n("xem khoản chưa rõ")
    kiem("2.000.000 đồng" in r and "1 – Tiền hàng" in r and "3 – Tiền cá nhân, và nhớ người này" in r, "“xem khoản chưa rõ” → hỏi từng khoản, nhắn số")
    r = n("3")
    g2 = k.kn.giao_dich_ho("lan", now)[0]
    r2 = tb.bao_cao(g2, tu, den)
    me = g2[g2.khoa_nguoi == ds[0]["khoa_nguoi"]]
    kiem("nhớ" in r and r2["tien_hang"]["tong"] < tong_truoc and r2["khong_phai"]["ca_nhan"]["tong"] >= 2_000_000
         and (me[me.xac_nhan != "qr_quay"].loai == "ca_nhan").all(),
         "Chọn 3: khoản 2 triệu và MỌI khoản khác của người này (không qua mã QR quầy) thành tiền cá nhân, không tính doanh thu")
    r = n("0")
    r = n("tháng này bán được bao nhiêu")
    kiem("tiền cá nhân chị đã đánh dấu" in r and "tách tiền hàng" in r, "Tổng kết tháng không tính tiền cá nhân đã đánh dấu, chỉ đường sang “tách tiền hàng”")
    # khoản qua mã QR quầy vẫn là tiền hàng dù người đó đã bị nhớ là người nhà (họ mua hàng thật)
    k.kn.gan_nhan("lan", "ca_nhan", khoa_nguoi_=ban[ban.xac_nhan == "qr_quay"].iloc[0]["khoa_nguoi"])
    g3 = k.kn.giao_dich_ho("lan", now)[0]
    kiem((g3[g3.xac_nhan == "qr_quay"].loai == "ban_hang").all(), "Khoản qua mã QR quầy luôn là tiền hàng (ưu tiên hơn “nhớ người”)")
    r = n("mã QR quầy")
    kiem(TK_DINH_DANH["lan"]["a"] in r and TK_DINH_DANH["lan"]["b"] in r and TAI_KHOAN_NH["lan"]["c"] in r and r.count("TIEN HANG") >= 3,
         "“mã QR quầy” → A, B trỏ vào số phụ; C trỏ vào tài khoản; cả 3 có ghi chú in sẵn TIEN HANG")
    n("/batdau")
    kiem(not k.kn.doc_nhan("lan")["khoan"] and not k.kn.doc_nhan("lan")["nguoi"], "/batdau xóa các khoản đã đánh dấu (chạy lại demo được)")
    # báo tiền vào theo ngưỡng: hiểu đúng nhiều cách nói, tin báo có tên ngân hàng
    cau = ["báo tiền vào khi có khoản từ 50 ngàn", "có khoản nào từ 500k thì báo chị", "khi nào có tiền vào trên 1 triệu thì nhắn chị"]
    kq = [ydp.phan_tich(c)["y_dinh"][0]["loai"] for c in cau]
    kiem(kq == ["bao_tien_vao"] * 3 and ydp.phan_tich("có khoản 150 ngàn nào vào không")["y_dinh"][0]["loai"] == "tra_tien_vao",
         "Hiểu đúng các cách nhờ báo tiền vào (không nhầm thành tra cứu)", kq)
    dh = [datetime.combine(NGAY_CHUNG_KET, dtime(6, 50))]
    zl2 = ApiZaloGia()
    k2 = KenhZalo(zl2, ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="bao_")), dong_ho=lambda: dh[0], che_do="ben_thu_ba")
    k2.kn.nap_mac_dinh({"lan": ("a", "b", "c")}, lam_lai=True)
    for i, c in enumerate(("/ho lan", "báo em khi có khoản từ 50 ngàn trở lên")):
        k2.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"b{i}", "text": c, "from": {"id": "B", "is_bot": False}, "chat": {"id": "B", "chat_type": "PRIVATE"}}})
    dau = len(zl2.da_gui)
    while dh[0] < datetime.combine(NGAY_CHUNG_KET, dtime(11, 0)):
        dh[0] += timedelta(minutes=5)
        k2.chay_lich(chi_loi_nhac=False)
    bao = "\n".join(x for _, x in zl2.da_gui[dau:] if "vừa có" in x)
    gg = k2.kn.giao_dich_ho("lan", dh[0])[0]
    can = gg[(gg.thoi_gian > datetime.combine(NGAY_CHUNG_KET, dtime(7, 0))) & (gg.so_tien >= 50_000) & (gg.loai == "ban_hang")]
    nh_bao = {x for x in ("Ngân hàng A", "Ngân hàng B", "Ngân hàng C") if f"(vào {x})" in bao}
    kiem(bao.count("đồng** –") == len(can) and nh_bao == set(can.ngan_hang_nhan),
         f"Báo tiền vào theo ngưỡng gộp cả 3 ngân hàng ({len(can)}/{len(can)} khoản), mỗi khoản ghi vào ngân hàng nào", sorted(nh_bao))


def tien_vi_dien_tu():
    """13. Tiền ví điện tử (MoMo). Theo sao kê ACB thật (23/12/2026): tiền qua MoMo mang tên công ty ví "CTCP DICH VU DI DONG
    TRUC TUYEN" (khách trả hay chủ ví rút về đều vậy); chủ ví rút về có nội dung "RUT TIEN TU VI MOMO"; khách trả qua MoMo giữ
    nguyên ghi chú "TIEN HANG". Kiểm: báo tiền ví → cộng doanh thu 1 lần; rút ví về → luôn hỏi (đã báo / chưa báo / tiền riêng);
    khoản qua công ty ví → không có "nhớ người này"."""
    import tempfile
    import open_api_gia_lap as oa
    import tach_bach as tb
    import thue_ho as th
    from kenh_zalo import KenhZalo, lenh_xi_mi
    from ket_noi_ngan_hang import khoa_nguoi
    from may_chu_gia_lap import MayChu
    from tri_thuc import bo_dau
    print("\n13. TIỀN VÍ ĐIỆN TỬ (MoMo: báo tiền ví, rút ví về, tiền qua công ty ví)")

    def lx(c):
        t = bo_dau(c).lower()
        return lenh_xi_mi(t, t)
    kiem(lx("tiền momo hôm nay 1tr2") == ("ghi_tien_vi", 1_200_000, 0, "MoMo") and lx("momo hôm qua 500k")[:3] == ("ghi_tien_vi", 500_000, 1)
         and lx("shopeepay hôm nay 200 nghìn")[3] == "ShopeePay", "“tiền momo hôm nay 1tr2” → ghi tiền ví (hôm qua, ShopeePay cũng hiểu)")
    kiem(lx("rút tiền momo 500k") is None and lx("chuyển momo cho mẹ 300k") is None and lx("nạp momo 200k") is None
         and lx("vì sao 500k") is None, "Rút / chuyển / nạp ví KHÔNG bị ghi thành doanh thu; “vì sao” không bị hiểu là “ví”")
    kiem(lx("xóa tiền momo vừa ghi") == ("xoa_tien_vi",) and lx("xem tiền ví")[0] == "xem_tien_vi"
         and lx("tiền mặt hôm nay 1tr2") == ("ghi_tien_mat", 1_200_000, 0), "Xem / xóa tiền ví; lệnh tiền mặt giữ nguyên")
    # Hùng test 25/12: "tiền momo hôm nay 800" (không có k) → bot hiểu thành hỏi tiền vào. Số trần 1–4 chữ số = ngàn (cách nói ở chợ)
    kiem(lx("tiền momo hôm nay 800") == ("ghi_tien_vi", 800_000, 0, "MoMo", "hieu_la_ngan")
         and lx("tiền mặt hôm nay 1200") == ("ghi_tien_mat", 1_200_000, 0, "hieu_la_ngan")
         and lx("tiền mặt lúc 9 giờ 200")[:2] == ("ghi_tien_mat", 200_000) and lx("tiền momo 800 đồng") is None
         and lx("rút tiền momo 500") is None and lx("tiền mặt hôm nay 0") is None,
         "Số trần không đơn vị (“tiền momo hôm nay 800”) → hiểu là 800 ngàn, đánh dấu để nói rõ; giờ, “đồng”, rút ví không bị nhầm")

    now = datetime.combine(NGAY_CHUNG_KET, dtime(9, 45))
    cty = "CTCP DICH VU DI DONG TRUC TUYEN"
    oa.GIAO_DICH_THEM.clear()
    try:
        oa.them_giao_dich("lan", "a", "2026-12-27 21:40", 3_000_000, cty, "CK, RUT TIEN TU VI MOMO")
        oa.them_giao_dich("lan", "a", "2026-12-27 12:05", 150_000, cty, "TIEN HANG")
        oa.them_giao_dich("lan", "a", "2026-12-27 13:05", 650_000, cty, "chuyen tien")
        oa.them_giao_dich("lan", "b", "2026-12-27 22:10", 120_000, oa.ten_chu_tk("lan"), "RUT TIEN TU VI MOMO")
        oa.them_giao_dich("lan", "a", "2026-11-20 20:00", 500_000, cty, "CK, RUT TIEN TU VI MOMO")  # tháng trước, chưa hỏi
        zl = ApiZaloGia()
        k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="vi_")), dong_ho=lambda: now, che_do="ben_thu_ba")
        k.kn.nap_mac_dinh({"lan": ("a", "b", "c")}, lam_lai=True)
        so = [0]

        def n(text, chat="V1"):
            so[0] += 1
            dau = len(zl.da_gui)
            k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"v{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
            return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

        def mo(g):
            return {int(r.so_tien): r for r in g[g.thoi_gian.dt.date == date(2026, 12, 27)].itertuples()
                    if r.so_tien in (3_000_000, 150_000, 650_000, 120_000) and (r.la_vi or "RUT TIEN TU VI" in r.noi_dung)}
        g = k.kn.giao_dich_ho("lan", now)[0]
        m = mo(g)
        kiem(m[3_000_000].loai == "ban_hang" and m[3_000_000].xac_nhan == "rut_vi" and m[3_000_000].nguoi_chuyen == "Công ty ví MoMo",
             "Sao kê ACB thật: “CTCP DICH VU DI DONG TRUC TUYEN” + “RUT TIEN TU VI MOMO” → nhận ra là rút ví (tạm tính, chờ hỏi)")
        kiem(m[150_000].xac_nhan == "qr_ghi_chu" and m[150_000].la_vi and m[650_000].xac_nhan == "mac_dinh" and m[650_000].la_vi,
             "Khách trả qua MoMo: tên công ty ví nhưng ghi chú “TIEN HANG” → tiền hàng như mọi khoản quét mã QR quầy")
        kiem(m[120_000].loai == "ban_hang" and m[120_000].xac_nhan == "rut_vi",
             "Rút ví về mà sao kê ghi TÊN CHỦ HỘ → vẫn là rút ví cần hỏi, không bị coi là tự chuyển (mất doanh thu)")
        tu, den = tb.ky_thang(now)[:2]
        ds = tb.khoan_can_xem(g, tu, den)
        kiem(any(x["so_tien"] == 120_000 and x["rut_vi"] for x in ds),
             "Rút ví về luôn được hỏi, kể cả dưới ngưỡng hỏi 200 ngàn (để lâu thì có thể bị cộng 2 lần)")
        x500 = [x for x in ds if x["so_tien"] == 500_000 and x["rut_vi"]]
        x3tr = [x for x in ds if x["so_tien"] == 3_000_000][0]
        kiem(x500 and x500[0]["thoi_gian"].startswith("2026-11-20") and x3tr["rut_truoc"].startswith("2026-11-20")
             and not x500[0]["rut_truoc"], "Khoản rút ví THÁNG TRƯỚC chưa trả lời vẫn được hỏi lại; mỗi khoản biết lần rút ví trước đó")

        n("/ho lan")
        r = n("tiền momo hôm qua 1tr8")
        kiem("1.800.000 đồng" in r and "MoMo" in r and "hỏi lại để khỏi cộng 2 lần" in r and len(k.so.tien_vi("lan")) == 1
             and not k.so.tien_mat("lan"), "Báo tiền ví → ghi riêng (không lẫn tiền mặt), nói trước sẽ hỏi lại khi rút ví về")
        r = n("tiền momo hôm nay 800")
        kiem("800.000 đồng" in r and "Em hiểu **800** là **800.000 đồng**" in r and "xóa tiền ví vừa ghi" in r
             and len(k.so.tien_vi("lan")) == 2, "Nhắn số trần “800” → ghi 800 ngàn tiền ví và nói rõ em hiểu thế nào, cách sửa", r[-250:])
        n("xóa tiền ví vừa ghi")
        kiem(len(k.so.tien_vi("lan")) == 1, "Xóa lần ghi số trần vừa rồi → về như cũ")
        d0 = th.doanh_thu_nam(g, now.year, now, ())
        d1 = th.doanh_thu_nam(g, now.year, now, k.so.ghi_tay("lan"))
        kiem(d1["tong"] - d0["tong"] == 1_800_000 and d1["tien_vi"] == 1_800_000 and d1["tien_mat"] == 0 and d1["rut_vi_cho"] == 3_620_000,
             "Doanh thu năm cộng tiền ví đã báo; khoản rút ví chưa hỏi được đếm riêng", (d1["tien_vi"], d1["rut_vi_cho"]))
        r = n("tách tiền hàng")
        kiem("rút từ ví về, em chưa hỏi" in r and "Tiền bán qua ví (MoMo…) chị báo: **1.800.000 đồng**" in r
             and "tiền hàng + tiền ví" in r and "Tiền mặt chị tự ghi" not in r,
             "Bảng tách tiền hàng: có dòng rút ví chưa hỏi, dòng tiền ví đã báo (không hiện dòng tiền mặt 0 đồng)")
        r = n("thuế năm nay")
        kiem("rút từ ví về, em chưa hỏi" in r and "cộng 2 lần" in r and "Tiền bán qua ví" in r, "“thuế năm nay” cảnh báo tiền rút ví chưa hỏi có thể bị cộng 2 lần")

        r = n("xem khoản chưa rõ")
        kiem("rút từ ví về" in r and "Từ lần rút ví trước (20/11) tới giờ, chị đã báo tiền ví:" in r and "• 27/12: 1.800.000 đồng (MoMo)" in r
             and "Tổng **1.800.000 đồng**" in r and "nhiều hơn 1.200.000 đồng" in r and "1 – Tiền bán hàng chị **đã báo**" in r
             and "nhớ người này" not in r,
             "Hỏi khoản rút ví: liệt kê từng lần báo tiền ví từ lần rút trước, tổng và chênh lệch, rồi 3 lựa chọn")
        r_cu = tb.tin_hoi_khoan(x500[0], 1, 1, "chị", "Chị", k.so.tien_vi("lan"))
        kiem("30 ngày trước đó, chị chưa báo tiền ví lần nào." in r_cu,
             "Lần rút ví đầu tiên (không có lần trước): xét 30 ngày trước đó")
        r = n("1")
        g2 = k.kn.giao_dich_ho("lan", now)[0]
        d2 = th.doanh_thu_nam(g2, now.year, now, k.so.ghi_tay("lan"))
        kiem("không cộng lần nữa" in r and mo(g2)[3_000_000].loai == "rut_vi" and d1["tong"] - d2["tong"] == 3_000_000
             and d2["rut_vi_da_bao"] == 3_000_000, "Chọn 1 (đã báo) → khoản rút ví 3 triệu ra khỏi doanh thu, không đếm 2 lần")
        # đi tới khoản 650 ngàn qua công ty ví
        for _ in range(8):
            if "650.000 đồng" in r.split("❓")[-1]:
                break
            q = r.split("❓")[-1]
            r = n("2" if "rút từ ví về" not in q else "3")
        q = r.split("❓")[-1]
        kiem("650.000 đồng" in q and "qua ví" in q and "nhớ người này" not in q.split("👉")[1],
             "Khoản khách trả qua MoMo (không ghi chú): không có lựa chọn “nhớ người này”")
        r = n("3")
        nhan = k.kn.doc_nhan("lan")
        kiem("không nhớ người được" in r and "650.000 đồng" in r and khoa_nguoi("", cty) not in nhan["nguoi"],
             "Lỡ nhắn 3 → hỏi lại, KHÔNG nhớ công ty ví là người nhà")
        r = n("1")
        k.kn.gan_nhan("lan", "ca_nhan", khoa_nguoi_=mo(g2)[650_000].khoa_nguoi)  # nhãn người cũ (trước bản sửa) cho công ty ví
        g3 = k.kn.giao_dich_ho("lan", now)[0]
        kiem(mo(g3)[650_000].xac_nhan == "chu_ho" and mo(g3)[650_000].loai == "ban_hang" and mo(g3)[150_000].loai == "ban_hang",
             "Nhãn “nhớ người” gắn nhầm cho công ty ví bị bỏ qua: khách trả qua MoMo vẫn là tiền hàng")
        r = n("danh sách giải trình")
        kiem("Rút tiền ví về" in r and "tiền ví đã báo" in r, "Danh sách giải trình có nhóm rút tiền ví về kèm lý do")
        try:
            k.kn.gan_nhan("lan", "rut_vi", khoa_nguoi_="x")
            ok = False
        except ValueError:
            ok = True
        kiem(ok, "Nhãn “đã báo tiền ví” chỉ gắn cho từng khoản, không gắn cho người")
        r = n("xóa tiền ví vừa ghi")
        kiem("1.800.000 đồng" in r and not k.so.tien_vi("lan"), "“xóa tiền ví vừa ghi” → xóa lần báo gần nhất")
    finally:
        oa.GIAO_DICH_THEM.clear()


def sua_logic_23_12():
    """14. Sửa logic sau lần rà soát 23/12: (2) tên tài khoản hộ kinh doanh theo Thông tư 25/2025; (3) "hôm nay bán được" không cộng
    khoản rút ví / nộp tiền mặt chưa hỏi, có dòng tính cả tiền tự ghi; (4) chỉ trùng họ tên chủ hộ → vẫn coi là tự chuyển nhưng
    hỏi một lần, nhớ câu trả lời; (5) ghép tiền ra ↔ vào phải đúng tài khoản đích; (6) nộp tiền mặt vào tài khoản → hỏi đã ghi chưa."""
    import tempfile
    import types
    import open_api_gia_lap as oa
    import tach_bach as tb
    import thue_ho as th
    from kenh_zalo import KenhZalo
    from ket_noi_ngan_hang import KetNoiNganHang, ten_khong_dau
    from may_chu_gia_lap import MayChu
    print("\n14. SỬA LOGIC 23/12 (tên hộ kinh doanh, doanh thu ngày, trùng tên, ghép tự chuyển, nộp tiền mặt)")

    # --- (2) tên chủ tài khoản hộ kinh doanh
    kiem({ten_khong_dau(x) for x in ("Hộ kinh doanh Nguyễn Thị Lan", "HO KINH DOANH NGUYEN THI LAN", "HKD Nguyễn Thị Lan",
                                     "Hộ KD Nguyễn Thị Lan", "nguyen  thi lan")} == {"NGUYEN THI LAN"} and ten_khong_dau(None) == "",
         "Chuẩn hóa tên: bỏ dấu, bỏ tiền tố “Hộ kinh doanh” / “HKD” / “Hộ KD”")

    class ApiGia:
        def __init__(s, ten):
            s.ten, s.thu = ten, []

        def cap_token(s, nh, code, ver, ben, uri):
            return dict(access_token="a", refresh_token="r")

        def ds_tai_khoan(s, nh, tok):
            return [dict(stk="1", ten_chu_tk=s.ten)]

        def thu_hoi(s, nh, token=None, boi=None):
            s.thu.append(token)

    def doi(ten, ma_ho="lan"):
        a = ApiGia(ten)
        kq, ho = KetNoiNganHang._kiem_chu(types.SimpleNamespace(api=a, ho_theo_ten=KetNoiNganHang.ho_theo_ten), ma_ho, "a",
                                          dict(access_token="a", refresh_token="r"))
        return (kq, a.thu) if ma_ho else (kq, ho, a.thu)
    kiem(doi("Hộ kinh doanh Nguyễn Thị Lan") == ("ok", []) and doi("NGUYEN THI LAN") == ("ok", []),
         "Kết nối tài khoản đặt tên “Hộ kinh doanh Nguyễn Thị Lan” (Thông tư 25/2025) → nhận, không bị thu hồi nhầm")
    kiem(doi("HO KINH DOANH TRAN VAN BINH") == ("sai_chu_tk", ["r"]),
         "Tài khoản hộ kinh doanh của người KHÁC → vẫn từ chối và thu hồi vé ngay")
    kiem(doi("Hộ kinh doanh Nguyễn Thị Lan", None) == ("ok", "lan", []) and doi("TRAN VAN BINH", None) == ("khong_ro_ho", None, ["r"]),
         "Máy Zalo mới (chưa biết hộ): nhận ra hộ từ tên chủ tài khoản, kể cả tên “Hộ kinh doanh …”; tên lạ → thu hồi vé ngay")

    now = datetime.combine(NGAY_CHUNG_KET, dtime(9, 45))
    ten = oa.ten_chu_tk("lan")
    tk_a, tk_b = oa.TAI_KHOAN_NH["lan"]["a"], oa.TAI_KHOAN_NH["lan"]["b"]
    cty = "CTCP DICH VU DI DONG TRUC TUYEN"
    oa.GIAO_DICH_THEM.clear()
    try:
        oa.them_giao_dich("lan", "a", "2026-12-27 15:00", 2_500_000, ten, "chuyen tien", "0711000123456", "Vietcombank")  # trùng tên
        oa.them_giao_dich("lan", "a", "2026-12-27 15:30", 1_700_000, ten, "chuyen tien", tk_b, "Ngân hàng B")  # TK của mình
        oa.them_giao_dich("lan", "b", "2026-12-27 16:00", -900_000, "TRAN VAN KHANH", "thanh toan", "0123498765", "ACB")  # trả người khác
        oa.them_giao_dich("lan", "a", "2026-12-27 16:02", 900_000, "PHAM VAN DUC", "ck")  # khách trả trùng số tiền, trùng giờ
        oa.them_giao_dich("lan", "b", "2026-12-27 16:30", -1_300_000, ten, "chuyen sang a", tk_a, "Ngân hàng A")
        oa.them_giao_dich("lan", "a", "2026-12-27 16:31", 1_300_000, ten, "chuyen sang a")  # tự chuyển thật (ghép đúng đích)
        oa.them_giao_dich("lan", "a", "2026-12-27 17:00", 5_000_000, ten, "NOP TIEN MAT TAI QUAY")
        oa.them_giao_dich("lan", "a", "2026-12-28 08:30", 2_000_000, cty, "CK, RUT TIEN TU VI MOMO")
        oa.them_giao_dich("lan", "a", "2026-12-28 09:10", 800_000, ten, "chuyen tien", "0711000123456", "Vietcombank")  # cùng TK lạ
        zl = ApiZaloGia()
        k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="sl_")), dong_ho=lambda: now, che_do="ben_thu_ba")
        k.kn.nap_mac_dinh({"lan": ("a", "b", "c")}, lam_lai=True)
        so = [0]

        def n(text, chat="S1"):
            so[0] += 1
            dau = len(zl.da_gui)
            k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"s{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
            return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

        def mo(g):
            x = g[g.thoi_gian.dt.date.isin([date(2026, 12, 27), date(2026, 12, 28)])]
            return {int(r.so_tien): r for r in x.itertuples() if r.so_tien in (2_500_000, 1_700_000, 900_000, 1_300_000, 5_000_000, 2_000_000)
                    and r.ma_nh == "a"}
        g = k.kn.giao_dich_ho("lan", now)[0]
        m = mo(g)
        kiem(m[2_500_000].loai == "tu_chuyen" and m[2_500_000].xac_nhan == "trung_ten" and "trùng tên" in m[2_500_000].nguoi_chuyen,
             "Chỉ trùng họ tên chủ hộ (tài khoản lạ) → vẫn coi là tự chuyển nhưng đánh dấu để HỎI")
        kiem(m[1_700_000].loai == "tu_chuyen" and m[1_700_000].xac_nhan != "trung_ten",
             "Số tài khoản người chuyển là tài khoản đã kết nối của chủ hộ → tự chuyển chắc chắn, không hỏi")
        kiem(m[900_000].loai == "ban_hang",
             "Tiền ra đi tới tài khoản NGƯỜI KHÁC cùng số tiền, cùng lúc → KHÔNG ghép, khoản khách trả vẫn là tiền hàng")
        kiem(m[1_300_000].loai == "tu_chuyen" and m[1_300_000].xac_nhan != "trung_ten",
             "Tiền ra đi ĐÚNG vào tài khoản nhận → ghép được, tự chuyển chắc chắn (không hỏi)")
        kiem(m[5_000_000].loai == "ban_hang" and m[5_000_000].xac_nhan == "nop_tm",
             "Nộp tiền mặt vào tài khoản (sao kê ghi tên chủ hộ) → tạm tính tiền hàng, chờ hỏi – không bị coi là tự chuyển")

        tu, den = tb.ky_thang(now)[:2]
        ds = tb.khoan_can_xem(g, tu, den)
        vt = {x["so_tien"]: i for i, x in enumerate(ds)}
        kiem(2_500_000 in vt and 5_000_000 in vt and 1_700_000 not in vt and 1_300_000 not in vt
             and {vt[2_500_000], vt[800_000]} == {len(ds) - 1, len(ds) - 2} and ds[-1]["trung_ten"] and ds[-2]["trung_ten"],
             "Khoản chưa rõ: có nộp tiền mặt và khoản trùng tên; khoản trùng tên hỏi SAU CÙNG; tự chuyển chắc chắn không hỏi")

        n("/ho lan", chat="S1")
        r = n("tiền mặt hôm qua 3tr")
        r = n("tiền mặt hôm nay 400k")
        # --- (3) doanh thu ngày
        r = n("hôm nay bán được nhiêu")
        kiem("2.000.000 đồng chị rút từ ví về" in r and "không cộng vào đây" in r,
             "“hôm nay bán được”: khoản rút ví chưa hỏi không bị cộng như bán mới, có ghi chú vì sao", r[-400:])
        kiem("Tính cả phần chị tự ghi thì hôm nay bán được" in r and "• Tiền mặt chị ghi: 400.000 đồng" in r,
             "“hôm nay bán được” có dòng tính cả tiền mặt / tiền ví chủ hộ tự ghi")
        d0 = th.doanh_thu_nam(g, now.year, now, k.so.ghi_tay("lan"))
        kiem(d0["nop_tm_cho"] == 5_000_000 and d0["trung_ten_cho"] == 3_300_000,
             "Doanh thu năm đếm riêng tiền mặt nộp vào chưa hỏi và khoản trùng tên chưa xác nhận", (d0["nop_tm_cho"], d0["trung_ten_cho"]))
        r = n("thuế năm nay")
        kiem("tiền mặt chị nộp vào tài khoản, em chưa hỏi" in r and "trùng họ tên chị" in r,
             "“thuế năm nay” cảnh báo tiền mặt nộp vào chưa hỏi (có thể cộng 2 lần) và khoản trùng tên chưa cộng")
        r = n("tách tiền hàng")
        kiem("Tiền mặt chị nộp vào tài khoản, em chưa hỏi" in r and "chỉ trùng họ tên chị, chưa xác nhận" in r,
             "Bảng tách tiền hàng có dòng nộp tiền mặt chưa hỏi và ghi chú khoản trùng tên")

        # --- (6) hỏi nộp tiền mặt
        r = n("xem khoản chưa rõ")
        for _ in range(12):
            q = r.split("❓")[-1]
            if "5.000.000 đồng" in q or "trùng họ tên" in q:
                break
            r = n("3" if ("rút từ ví về" in q or "nộp vào tài khoản" in q) else "1")
        q = r.split("❓")[-1]
        kiem("5.000.000 đồng" in q and "nộp vào tài khoản" in q and "3.000.000 đồng" in q and "đã ghi" in q,
             "Hỏi khoản nộp tiền mặt: liệt kê các lần chủ hộ ghi tiền mặt trước đó, 3 lựa chọn (đã ghi / chưa ghi / tiền riêng)")
        r = n("1")
        g2 = k.kn.giao_dich_ho("lan", now)[0]
        d1 = th.doanh_thu_nam(g2, now.year, now, k.so.ghi_tay("lan"))
        kiem("không cộng lần nữa" in r and mo(g2)[5_000_000].loai == "nop_tm" and d0["tong"] - d1["tong"] == 5_000_000
             and d1["nop_tm_da_ghi"] == 5_000_000, "Chọn 1 (đã ghi) → khoản nộp tiền mặt ra khỏi doanh thu, không cộng 2 lần")

        # --- (4) hỏi khoản trùng tên (cuối cùng)
        for _ in range(12):
            q = r.split("❓")[-1]
            if "trùng họ tên" in q:
                break
            r = n("3" if ("rút từ ví về" in q or "nộp vào tài khoản" in q) else "1")
        q = r.split("❓")[-1]
        kiem(("2.500.000 đồng" in q or "800.000 đồng" in q) and "trùng họ tên với chị" in q and "Vietcombank" in q
             and "khách trùng tên" in q,
             "Hỏi khoản trùng tên: nói rõ đang coi là tự chuyển, lựa chọn 1 (tài khoản của mình) / 2 (khách trùng tên)")
        d_tr = th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], now.year, now, k.so.ghi_tay("lan"))
        r = n("2")
        g3 = k.kn.giao_dich_ho("lan", now)[0]
        d2 = th.doanh_thu_nam(g3, now.year, now, k.so.ghi_tay("lan"))
        x8 = g3[(g3.so_tien == 800_000) & (g3.ma_nh == "a") & (g3.thoi_gian == pd.Timestamp("2026-12-28 09:10"))].iloc[0]
        kiem("khách trùng tên" in r and mo(g3)[2_500_000].loai == "ban_hang" and x8.loai == "ban_hang"
             and d2["tong"] - d_tr["tong"] == 3_300_000 and d2["trung_ten_cho"] == 0,
             "Chọn 2 (khách trùng tên) → cộng cả 2 khoản từ tài khoản đó (2,5 triệu + 800 ngàn) vào doanh thu",
             (mo(g3)[2_500_000].loai, x8.loai, d2["tong"] - d_tr["tong"], d2["trung_ten_cho"]))
        kiem("trùng họ tên" not in r.split("❓")[-1] and "Xong các khoản cần xem" in r,
             "Đã nhớ theo tài khoản → không hỏi lại khoản kia của cùng người chuyển")
        k.kn.gan_nhan("lan", "tu_chuyen", khoa_nguoi_=x8.khoa_nguoi, mo_ta="tài khoản của chủ hộ")  # như trả lời "1"
        g5 = k.kn.giao_dich_ho("lan", now)[0]
        y8 = g5[(g5.so_tien == 800_000) & (g5.ma_nh == "a") & (g5.thoi_gian == pd.Timestamp("2026-12-28 09:10"))].iloc[0]
        kiem(y8.loai == "tu_chuyen" and y8.xac_nhan == "chu_ho" and mo(g5)[2_500_000].loai == "ban_hang",
             "Trả lời “tài khoản của mình” → nhớ theo tài khoản: tự chuyển, không hỏi nữa (khoản đã đánh dấu riêng giữ nguyên)")
    finally:
        oa.GIAO_DICH_THEM.clear()


def tinh_nang_24_12():
    """15. Bảy tính năng leader chốt 24/12: sổ nợ nối doanh thu (bán chịu tính ngày bán, khách trả nợ không cộng lại, nợ cũ tính lúc
    trả), khách trả hàng, tin đòi nợ kèm mã QR đúng số tiền, tổng kết tối hỏi tối đa 2 khoản, nhắc hạn báo doanh thu, chỉ ra ngày
    thiếu, xem / sửa / quên người, sổ S1a bằng tin chữ, gửi sổ trước khi hủy, ghi khoản từ ảnh ngân hàng chưa nối."""
    import tempfile
    from urllib.parse import parse_qs, urlsplit
    import ai_gemini
    import cau_hinh_thue as ct
    import dong_tien as dtn
    import ma_qr
    import open_api_gia_lap as oa
    import tach_bach as tb
    import thue_ho as th
    from kenh_zalo import KenhZalo, lenh_xi_mi, chuan_lenh
    from may_chu_gia_lap import MayChu
    from tri_thuc import bo_dau
    from tro_ly import doc_ngay_ban
    from y_dinh_du_phong import phan_tich
    print("\n15. TÍNH NĂNG 24/12 (sổ nợ ↔ doanh thu, trả hàng, đòi nợ kèm QR, tổng kết tối, nhắc hạn, ngày thiếu, dữ liệu, sổ S1a, ảnh)")

    # --- bộ quy tắc
    yd = {c: phan_tich(c)["y_dinh"][0] for c in ("chị Ba trả lại hàng 100 ngàn", "anh Tư trả lại 2 món 60 ngàn", "khách trả hàng 50k",
                                                 "chị Ba trả 100 ngàn rồi", "nhắc anh Tư trả nợ", "đòi nợ chị Sáu",
                                                 "thứ Sáu nhắc tui trả mối rau 3 triệu", "trả hàng có mất phí không")}
    kiem(yd["chị Ba trả lại hàng 100 ngàn"]["loai"] == "tra_hang" and yd["chị Ba trả lại hàng 100 ngàn"]["tham_so"]["so_tien"] == 100_000
         and yd["anh Tư trả lại 2 món 60 ngàn"]["tham_so"]["so_tien"] == 60_000 and yd["khách trả hàng 50k"]["loai"] == "tra_hang",
         "Bộ quy tắc: “trả lại hàng / trả 2 món” là khách trả hàng (số tiền đúng, không lấy nhầm số lượng)")
    kiem(yd["chị Ba trả 100 ngàn rồi"]["loai"] == "gach_no" and yd["trả hàng có mất phí không"]["loai"] != "tra_hang",
         "“Chị Ba trả 100 ngàn rồi” vẫn là gạch nợ; hỏi chính sách trả hàng không bị ghi")
    kiem(yd["nhắc anh Tư trả nợ"] == {"loai": "nhac_no", "tham_so": {"ten": "anh Tư"}} and yd["đòi nợ chị Sáu"]["loai"] == "nhac_no"
         and yd["thứ Sáu nhắc tui trả mối rau 3 triệu"]["loai"] == "dat_nhac",
         "“Nhắc anh Tư trả nợ” = soạn tin đòi nợ; “thứ Sáu nhắc tui trả mối” vẫn là lời nhắc")
    n0 = datetime(2026, 12, 24, 10)
    kiem(doc_ngay_ban("15/12", n0) == date(2026, 12, 15) and doc_ngay_ban("28/12", n0) == date(2025, 12, 28)
         and doc_ngay_ban("3 ngày trước", n0) == date(2026, 12, 21) and doc_ngay_ban("năm trước", n0) == "nam_truoc"
         and doc_ngay_ban("thôi", n0) is None, "Đọc ngày bán chịu: 15/12, ngày chưa tới → năm trước, “3 ngày trước”, “năm trước”")
    lx = {c: lenh_xi_mi(chuan_lenh(c), bo_dau(c).lower()) for c in (
        "tiền mặt ngày 15/12 500k", "nghỉ ngày 15/12, 16/12", "tôi nghỉ chủ nhật", "bỏ nghỉ chủ nhật", "Xì Mi đang giữ gì của tôi",
        "sửa khoản 2tr hôm qua", "quên người", "sổ doanh thu tháng 11", "gửi sổ cả năm", "xóa ảnh ngân hàng vừa ghi", "ai còn nợ tui")}
    kiem(lx["tiền mặt ngày 15/12 500k"] == ("ghi_tien_mat", 500_000, (15, 12, None)) and lx["nghỉ ngày 15/12, 16/12"][0] == "nghi_ngay"
         and lx["tôi nghỉ chủ nhật"] == ("nghi_thu", 6, False) and lx["bỏ nghỉ chủ nhật"] == ("nghi_thu", 6, True)
         and lx["Xì Mi đang giữ gì của tôi"] == ("du_lieu",) and lx["sửa khoản 2tr hôm qua"] == ("sua_khoan", 2_000_000, 1)
         and lx["quên người"] == ("quen_nguoi",) and lx["sổ doanh thu tháng 11"] == ("so_doanh_thu", 11)
         and lx["gửi sổ cả năm"] == ("so_doanh_thu", "ca_nam") and lx["xóa ảnh ngân hàng vừa ghi"] == ("xoa_anh_nh",)
         and lx["ai còn nợ tui"] is None, "Lệnh mới: tiền mặt theo ngày, ngày nghỉ, xem dữ liệu, sửa khoản, quên người, sổ doanh thu, xóa ảnh")

    # --- kênh Zalo bên thứ ba
    now = datetime.combine(NGAY_CHUNG_KET, dtime(10, 0))
    oa.GIAO_DICH_THEM.clear()
    try:
        oa.them_giao_dich("lan", "a", "2026-12-28 10:20", 333_000, "HO VAN TUAN", "ck")  # anh Tuấn trả nợ (chuyển khoản, sau lúc ghi nợ)
        oa.them_giao_dich("lan", "a", "2026-12-28 07:50", 2_600_000, "DO VAN M", "ck")  # TRƯỚC lúc ghi nợ chị Mười: không phải tiền trả nợ
        oa.them_giao_dich("lan", "a", "2026-12-28 08:20", 135_000, "PHAN THI SAU", "TRA NO CHI SAU")  # chị Sáu (nợ mẫu) trả theo mã QR
        oa.them_giao_dich("lan", "a", "2026-12-28 09:00", 2_700_000, "LE VAN B", "chuyen tien")
        oa.them_giao_dich("lan", "a", "2026-12-28 10:40", 2_600_000, "LE VAN C", "chuyen tien")  # chị Mười trả (sau lúc ghi nợ)
        oa.them_giao_dich("lan", "a", "2026-12-28 09:20", 2_500_000, "LE VAN D", "chuyen tien")
        zl = ApiZaloGia()
        mc = MayChu(tempfile.mkdtemp(prefix="tn_"))
        gio = [now]
        k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc, dong_ho=lambda: gio[0], che_do="ben_thu_ba")
        so = [0]

        def n(text, chat="N1"):
            so[0] += 1
            dau = len(zl.da_gui)
            k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"n{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
            return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

        def dt(nam=2026):
            return th.doanh_thu_nam(k.kn.giao_dich_ho("lan", gio[0])[0], nam, gio[0], k.so.ghi_tay("lan"))

        def khoan(st):
            g = k.kn.giao_dich_ho("lan", gio[0])[0]
            return g[(g.so_tien == st) & (g.thoi_gian.dt.date == NGAY_CHUNG_KET)].sort_values("thoi_gian").iloc[-1]
        n("/ho lan")
        d0 = dt()["tong"]
        # bán chịu: doanh thu ngày bán
        r = n("anh Tuấn nợ 333 ngàn tiền bún")
        kiem("doanh thu của ngày bán" in r and "1 – ✅ Đúng, bán hôm nay" in r and "Nợ cũ – bán ngày khác" in r,
             "Ghi nợ (bên thứ ba): nói rõ bán chịu là doanh thu ngày bán, hỏi bán hôm nay hay ngày khác", r[:200])
        r = n("1")
        kiem("cộng **333.000 đồng** vào doanh thu ngày **28/12/2026**" in r and dt()["tong"] - d0 == 333_000 and dt()["ban_chiu"] == 333_000,
             "Xác nhận → doanh thu tăng đúng 333 ngàn vào ngày bán (Nghị định 68 Điều 5: tính cả khoản chưa thu tiền)", r[:200])
        r = n("chị Năm nợ 100k")
        n("2")
        r = n("15/12")
        bc = [m for m in k.so.ghi_tay("lan") if m.get("nguon") == "ban_chiu" and m.get("ten") == "chị Năm"]
        kiem("15/12/2026" in r and bc and bc[0]["ngay"] == "2026-12-15" and dt()["tong"] - d0 == 433_000,
             "Nợ cũ bán ngày 15/12 → doanh thu cộng vào đúng ngày 15/12", r[:160])
        n("cô Hạnh nợ 90 ngàn")
        n("2")
        r = n("năm trước")
        kiem("không** cộng vào doanh thu năm 2026" in r and dt()["tong"] - d0 == 433_000 and dtn.tim_no(mc.doc_so_no("lan"), "cô Hạnh"),
             "Bán chịu từ năm trước → vẫn ghi sổ nợ, KHÔNG cộng vào doanh thu năm nay", r[:200])
        # khách trả nợ bằng chuyển khoản: khoản 333 ngàn đã vào → đánh dấu là trả nợ, không cộng lần nữa
        gio[0] = datetime.combine(NGAY_CHUNG_KET, dtime(10, 30))
        r = n("anh Tuấn trả rồi")
        kiem("tiền mặt" in r and "chuyển khoản" in r and "Ghi nhầm – bỏ khoản nợ" in r,
             "Gạch nợ: hỏi trả tiền mặt / chuyển khoản / ghi nhầm", r[:200])
        r = n("2")
        x = khoan(333_000)
        kiem(x.loai == "thu_no" and "lúc 10 giờ 20" in r and dt()["tong"] - d0 == 433_000 and dt()["thu_no"] == 333_000,
             "Trả chuyển khoản → khoản 333 ngàn vào lúc 10:20 được đánh dấu “khách trả nợ”, doanh thu KHÔNG tăng thêm",
             (x.loai, dt()["tong"] - d0, r[:300]))
        # nợ cũ (sổ nợ mẫu, ghi trước khi dùng Xì Mi): trả tiền mặt → tính doanh thu lúc trả
        r = n("anh Bảy trả rồi")
        r = n("1")
        kiem("lúc bán chưa tính" in r and dt()["no_cu"] == 240_000 and dt()["tong"] - d0 == 673_000,
             "Nợ cũ ghi trước khi dùng Xì Mi, trả tiền mặt → tính doanh thu vào ngày trả (một lần)", r[:300])
        # ghi nhầm → bỏ khoản nợ và phần doanh thu bán chịu đã cộng
        n("chị Tám nợ 70k")
        n("1")
        d1 = dt()["tong"]
        n("chị Tám trả rồi")
        r = n("3")
        kiem("ghi nhầm" in r and "trừ **70.000 đồng**" in r and d1 - dt()["tong"] == 70_000,
             "Gạch nợ “ghi nhầm” → bỏ cả 70 ngàn doanh thu bán chịu đã cộng", r[:200])
        # trả hàng
        d2 = dt()["tong"]
        r = n("khách trả lại hàng 50 ngàn")
        kiem("trừ 50.000 đồng" in r and "Đổi hàng cùng giá thì không cần ghi" in r, "Khách trả hàng: đọc lại, nói rõ sẽ trừ doanh thu", r[:200])
        r = n("1")
        kiem(d2 - dt()["tong"] == 50_000 and dt()["tra_hang"] == 50_000, "Xác nhận → doanh thu năm trừ 50 ngàn (hàng bán bị trả lại)", r[:120])
        n("chị Năm trả lại hàng 40 ngàn")
        r = n("2")
        x = dtn.tim_no(mc.doc_so_no("lan"), "chị Năm")
        kiem("Đã bớt **40.000 đồng** vào nợ" in r and x["con_lai"] == 60_000 and d2 - dt()["tong"] == 90_000,
             "Khách đang nợ trả hàng → bớt vào nợ (100k → 60k) và trừ doanh thu 40 ngàn", r[:200])
        r = n("cô Út trả lại hàng 30 ngàn")
        r = n("2")
        kiem("nợ cũ chưa tính doanh thu nên không phải trừ" in r and d2 - dt()["tong"] == 90_000,
             "Trả hàng bớt vào nợ cũ (chưa tính doanh thu) → không trừ doanh thu", r[:200])
        # khoản chưa rõ: nội dung "TRA NO CHI SAU" (mã QR đòi nợ) → lựa chọn 4 = trả nợ
        r = n("xem khoản chưa rõ")
        q = r.split("❓")[-1]
        kiem("135.000 đồng" in q and "trả nợ chị Sáu" in q and "4 – Chị Sáu trả nợ" in q,
             "Khoản ghi “TRA NO CHI SAU” được hỏi TRƯỚC, có lựa chọn 4 – chị Sáu trả nợ", q[:300])
        d3 = dt()["tong"]
        r = n("4")
        kiem(khoan(135_000).loai == "thu_no" and not dtn.tim_no(mc.doc_so_no("lan"), "chị Sáu") and dt()["tong"] == d3
             and dt()["no_cu"] == 375_000, "Chọn 4 → gạch nợ chị Sáu, khoản tiền vào thành “trả nợ”; nợ cũ tính doanh thu đúng một lần",
             (khoan(135_000).loai, dt()["tong"] - d3))
        n("0")
        # chuyển khoản mà chưa thấy tiền về → nhớ, khi tiền về thì hỏi
        n("chị Mười nợ 2.600.000")
        n("1")
        gio[0] = datetime.combine(NGAY_CHUNG_KET, dtime(10, 45))
        n("chị Mười trả rồi")
        r = n("2")
        g_ = k.kn.giao_dich_ho("lan", gio[0])[0]
        hai = g_[(g_.so_tien == 2_600_000) & (g_.thoi_gian.dt.date == NGAY_CHUNG_KET)].set_index("thoi_gian")["loai"]
        kiem("Em đã đánh dấu khoản **2.600.000 đồng** lúc 10 giờ 40" in r and hai[pd.Timestamp("2026-12-28 10:40")] == "thu_no"
             and hai[pd.Timestamp("2026-12-28 07:50")] == "ban_hang",
             "Trả chuyển khoản: chọn khoản đúng số tiền vào SAU lúc ghi nợ (khoản 7:50 trước lúc ghi nợ thì không)", r[-300:])
        n("cô Ba nợ 777 ngàn")
        n("1")
        n("cô Ba trả rồi")
        r = n("2")
        kiem("Em chưa thấy khoản 777.000 đồng" in r and k.so.cho_thu_no("lan") and k.so.cho_thu_no("lan")[0]["so_tien"] == 777_000,
             "Trả chuyển khoản mà chưa thấy tiền về → nhớ để hỏi khi tiền về", r[-200:])
        ds = tb.khoan_can_xem(k.kn.giao_dich_ho("lan", now)[0], *tb.ky_thang(now)[:2], no=[dict(ten="cô Ba", so_tien=777_000, nguon="cho",
                                                                                             id="x")])
        kiem(all(x.get("no_ten") != "cô Ba" for x in ds), "Chưa có khoản 777 ngàn nào thì không hỏi nhầm khoản khác")

        # --- tin đòi nợ kèm mã QR
        r = n("nhắc chị Năm trả nợ")
        kiem("em không tự nhắn khách" in r and "Chị Năm ơi" in r and "TRA NO CHI NAM" in r and "60.000 đồng" in r
             and "Em chưa gửi được ảnh mã QR" in r, "Đòi nợ: tin soạn sẵn có số tiền, số tài khoản, nội dung TRA NO; API không gửi ảnh → câu dự phòng",
             r[-400:])
        kiem("http" not in r.split("Chị Năm ơi")[-1], "Tin đòi nợ không chứa đường dẫn nào (giữ lời hứa chỉ gửi link khi kết nối ngân hàng)")

        class ApiCoAnh(ApiZaloGia):
            def __init__(s, loi_dau=0):
                super().__init__()
                s.anh, s.loi_dau = [], loi_dau

            def gui_anh(s, chat_id, url, chu_thich=""):
                if s.loi_dau:
                    s.loi_dau -= 1
                    raise RuntimeError("zalo không tải được ảnh")
                s.anh.append((url, chu_thich))
                return {}
        za = ApiCoAnh(loi_dau=1)
        k2 = KenhZalo(za, ai=None, ghi_tep=False, may_chu=mc, dong_ho=lambda: gio[0], che_do="ben_thu_ba",
                      tk_that="ACB 123456789 Nguyen Van Hung")
        k2.xu_ly_su_kien({"event_name": "message.text.received", "message": {"message_id": "q1", "text": "/ho lan",
                          "from": {"id": "Q1", "is_bot": False}, "chat": {"id": "Q1", "chat_type": "PRIVATE"}}})
        dau = len(za.da_gui)
        k2.xu_ly_su_kien({"event_name": "message.text.received", "message": {"message_id": "q2", "text": "nhắc chị Năm trả nợ",
                          "from": {"id": "Q1", "is_bot": False}, "chat": {"id": "Q1", "chat_type": "PRIVATE"}}})
        r = "\n\n".join(x for c, x in za.da_gui[dau:])
        url = za.anh[0][0] if za.anh else ""
        chuoi = (parse_qs(urlsplit(url).query).get("text") or parse_qs(urlsplit(url).query).get("data") or [""])[0]
        d = ma_qr.doc_chuoi(chuoi) if chuoi else {}
        kiem(len(za.anh) == 1 and "quickchart.io" in url and ma_qr.crc_dung(chuoi) and d.get("54") == "60000"
             and d["38"]["01"]["00"] == "970416" and d["38"]["01"]["01"] == "123456789" and d["62"]["08"] == "TRA NO CHI NAM"
             and "Em chưa gửi được ảnh" not in r and "ACB 123456789" in r,
             "Có tài khoản thật (XI_MI_TK_THAT): dịch vụ ảnh thứ nhất lỗi → thử dịch vụ thứ hai; mã VietQR đúng ngân hàng, số tài khoản, "
             "60.000 đồng, nội dung TRA NO CHI NAM, CRC đúng", (url[:80], d))
        kiem(ma_qr.doc_tk_that("970416|123|X") is None and ma_qr.doc_tk_that("VCB 0071000123456")["bin"] == "970436",
             "Khai tài khoản thật: sai số tài khoản → bỏ; tên viết tắt ngân hàng → đúng mã BIN")

        # --- tổng kết tối: hỏi kèm tối đa 2 khoản chưa rõ trong ngày
        gio[0] = datetime.combine(NGAY_CHUNG_KET, dtime(19, 0))
        p = k.phien["N1"]
        p["tt"]["tong_ket_cuoi_ngay"] = True
        p["cho_tach"] = None
        dau = len(zl.da_gui)
        k.chay_lich_mot_may("N1", p, gio[0], bat_ke_gio=True)
        r = "\n\n".join(x for c, x in zl.da_gui[dau:] if c == "N1")
        kiem("Tổng kết cuối ngày" in r and "em hỏi 2 khoản lớn nhất" in r and "❓ Khoản 1/2: **2.700.000 đồng**" in r
             and "chị Mười" not in r.split("🔎")[-1]
             and p["cho_tach"] and len(p["cho_tach"]["ds"]) == 2,
             "Tổng kết tối: gắn câu hỏi 2 khoản chưa rõ lớn nhất trong ngày (không nhắn lắt nhắt)", r[-700:])
        kiem("Bán chịu (ghi sổ nợ, chưa thu tiền)" in r and "Trừ hàng khách trả lại" in r and "Nợ cũ khách trả" not in r,
             "Tổng kết tối tách dòng bán chịu, hàng trả lại; nợ cũ khách trả hôm nay KHÔNG vào doanh thu hôm nay (tính ngày bán)", r[:900])
        n("1")
        r = n("2")
        kiem("Xong 2 khoản hôm nay rồi" in r and "Còn **" in r and "xem khoản chưa rõ" in r and p["cho_tach"] is None,
             "Trả lời xong 2 khoản → báo còn khoản khác, không hỏi thêm", r[-300:])

        # --- xem / sửa / quên người / sổ S1a
        gio[0] = now
        r = n("Xì Mi giữ gì của tôi")
        kiem("Em **không lưu** giao dịch ngân hàng" in r and "bán chịu" in r and "Sổ nợ:" in r and "sửa khoản 200k" in r
             and "xóa toàn bộ" in r, "“Xì Mi giữ gì của tôi”: kể quyền xem, phần tự ghi, nhãn, sổ nợ, cách sửa, cách lấy sổ, cách xóa", r[:400])
        d4 = dt()["tong"]
        r = n("sửa khoản 2.500.000")
        kiem("đang là: **tiền hàng (tạm tính)**" in r and "4 – Khách trả nợ" in r, "“Sửa khoản 2.500.000”: một khoản → hỏi nhãn mới", r[:300])
        r = n("2")
        kiem("thành **tiền cá nhân**" in r and khoan(2_500_000).loai == "ca_nhan" and d4 - dt()["tong"] == 2_500_000,
             "Đổi nhãn → tiền cá nhân, doanh thu giảm đúng 2,5 triệu", r[:200])
        n("sửa khoản 2.500.000")
        n("5")
        kiem(khoan(2_500_000).loai == "ban_hang" and dt()["tong"] == d4, "“Bỏ nhãn” → em tự phân loại lại như ban đầu")
        g0 = k.kn.giao_dich_ho("lan", now)[0]
        kn_ = str(khoan(2_700_000).khoa_nguoi)
        k.kn.gan_nhan("lan", "ca_nhan", khoa_nguoi_=kn_, mo_ta="LE V*** B")
        r = n("quên người")
        kiem("LE V••• B" in r and "tiền cá nhân" in r, "“Quên người”: liệt kê người em đã nhớ", r[:200])
        n("1")
        kiem(kn_ not in (k.kn.doc_nhan("lan").get("nguoi") or {}), "Chọn số → em quên người đó")
        r = n("sổ doanh thu")
        d28 = next((x for x in r.splitlines() if x.startswith("• 28/12 ·")), "")
        d15 = next((x for x in r.splitlines() if x.startswith("• 15/12 ·")), "")
        no_cu = [m for m in k.so.ghi_tay("lan") if m.get("nguon") == "no_cu"]
        ngay_nc = {date.fromisoformat(m["ngay"]).strftime("%d/%m") for m in no_cu}
        dong_nc = [x for x in r.splitlines() if "bán chịu nợ cũ (đã thu)" in x]
        kiem("SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ" in r and "S1a-HKD" in r and "Tổng cộng tháng 12/2026" in r and "bán chịu" in d28
             and "trả hàng −" in d28 and "nợ cũ" not in d28 and "bán chịu 100.000" in d15 and "http" not in r
             and no_cu and "28/12" not in ngay_nc and dong_nc and all(x[2:7] in ngay_nc for x in dong_nc),
             "Sổ doanh thu tháng này theo mẫu S1a-HKD, gửi bằng tin chữ: dòng ngày có bán chịu, trả hàng; nợ cũ khách trả ghi vào NGÀY BÁN "
             "(ngày ghi nợ), không phải ngày trả", (d28, d15, dong_nc, ngay_nc))
        cn = k._tin_so_doanh_thu("lan", k.kn.giao_dich_ho("lan", now)[0], now, "ca_nam")
        tong_so = sum(tb.so_doanh_thu(g0, k.so.ghi_tay("lan"), date(2026, m, 1),
                                      min(now.date(), (date(2026, m + 1, 1) if m < 12 else date(2027, 1, 1)) - timedelta(days=1)))["tong"]
                      for m in range(1, 13))
        kiem(len(cn) == 13 and f"khớp số “thuế năm nay”: {nv.tien(dt()['tong'])}" in cn[-1] and tong_so == dt()["tong"],
             "Sổ cả năm: 12 tháng + dòng cộng; tổng các sổ tháng KHỚP doanh thu năm", (tong_so, dt()["tong"]))

        # --- ngày thiếu
        gd_gia = pd.DataFrame(dict(thoi_gian=pd.to_datetime(["2026-12-14 09:00", "2026-12-16 09:00", "2026-12-17 10:00"]),
                                   so_tien=[100_000, 200_000, 50_000], loai=["ban_hang", "ban_hang", "tu_chuyen"]))
        ds = tb.ngay_thieu(gd_gia, [dict(ngay="2026-12-18", so_tien=1, nguon="tien_mat")], date(2026, 12, 14), date(2026, 12, 20),
                           dict(thu=[6], ngay=["2026-12-19"]))
        kiem(ds == [date(2026, 12, 15), date(2026, 12, 17)],
             "Ngày thiếu: không tiền vào (tự chuyển không tính), không ghi tay, trừ Chủ nhật nghỉ cố định và ngày đã báo nghỉ", ds)
        xt = k._tin_ngay_thieu("lan", now, gd_gia, "chị", "Chị")
        kiem(xt and "Thứ Hai 21/12" in xt[1] and "tiền mặt ngày 21/12 500k" in xt[1] and "nghỉ ngày 21/12" in xt[1]
             and "tôi nghỉ chủ nhật" in xt[1],
             "Tin hỏi ngày thiếu: cách ghi tiền mặt theo ngày, báo nghỉ, nghỉ cố định", xt and xt[1][:200])
        k.so.danh_dau_gui("lan", *xt[0])
        kiem(k._tin_ngay_thieu("lan", now, gd_gia, "chị", "Chị") is None, "Mỗi tuần hỏi một lần, ngày đã hỏi không hỏi lại")
        n("tôi nghỉ chủ nhật")
        kiem(k.so.ngay_nghi("lan")["thu"] == [6], "“Tôi nghỉ chủ nhật” → nhớ thứ nghỉ cố định")

        # --- nhắc hạn báo doanh thu (năm 2026: hạn 01/02/2027)
        d26 = th.doanh_thu_nam(g0, 2026, datetime(2026, 12, 31, 23, 59, 59), k.so.ghi_tay("lan"))
        t7 = th.tin_nhac_han(d26, ct.han_thong_bao_doanh_thu(2026), 7, "an_uong", "chị", "Chị")
        kiem("còn **7 ngày** nữa (hạn 01/02/2027)" in t7 and nv.tien(d26["tong"]) in t7 and "không phải nộp" in t7
             and "đại lý thuế" in t7, "Nhắc hạn báo doanh thu: hạn 01/02/2027, con số điền, dưới 1 tỷ không nộp, nói rõ em không nộp thay", t7[:300])
        tq = th.tin_nhac_han(dict(d26, tong=1_200_000_000), ct.han_khai_quy(2026, 3), 1, "hang_hoa", "cô", "Cô", quy=3,
                             d_truoc=dict(d26, tong=900_000_000))
        kiem("khai thuế quý 3/2026" in tq and "300.000.000 đồng" in tq and ct.han_khai_quy(2026, 3) == date(2026, 11, 2),
             "Hộ trên 1 tỷ: nhắc khai quý kèm doanh thu riêng của quý (hạn quý 3/2026 dời sang thứ Hai 02/11)", tq[:200])
        ht = k._tin_han_thue("lan", datetime(2027, 1, 25, 9), g0, "chị", "Chị")
        kiem(len(ht) == 1 and "han_thue:2026:nam:7" in ht[0][0] and "báo doanh thu năm 2026" in ht[0][1],
             "Lịch nền 25/01/2027: đúng một tin nhắc báo doanh thu năm 2026 (mốc 7 ngày)", ht and ht[0][0])
        k.so.danh_dau_gui("lan", *ht[0][0])
        kiem(not k._tin_han_thue("lan", datetime(2027, 1, 26, 9), g0, "chị", "Chị")
             and len(k._tin_han_thue("lan", datetime(2027, 1, 31, 9), g0, "chị", "Chị")) == 1,
             "Mốc 7 ngày gửi rồi không gửi lại; còn 1 ngày thì nhắc lần nữa")

        # --- /batdau: sổ nợ về sổ mẫu cùng lúc tiền tự ghi bị xóa (không để nợ mới còn mà doanh thu bán chịu đã mất)
        n("/batdau")
        sn = mc.doc_so_no("lan", mau=lambda: dtn.so_no_mau("lan", now))
        kiem(not k.so.ghi_tay("lan") and {x["ten"] for x in sn} == {"chị Sáu", "anh Bảy", "cô Út"}
             and all(x["chua_tinh"] == x["con_lai"] for x in sn),
             "/batdau: xóa tiền tự ghi VÀ đưa sổ nợ về sổ mẫu (nợ mới, doanh thu bán chịu cùng mất – không lệch nhau)")
        # --- hủy liên kết máy cuối: gửi sổ trước rồi mới xóa
        mc.huy("Q1", "máy thử mã QR đã xong")
        r = n("hủy liên kết")
        kiem("3 – Gửi sổ doanh thu năm nay trước, rồi hủy" in r and "ít nhất 5 năm" in r,
             "Hủy liên kết máy cuối: có lựa chọn gửi sổ năm nay trước (luật bắt giữ sổ 5 năm)", r[-300:])
        r = n("3")
        kiem(r.count("SỔ DOANH THU BÁN HÀNG HÓA") == 12 and not k.so.ghi_tay("lan") and k.phien["N1"]["ho"] is None,
             "Chọn 3 → gửi đủ 12 sổ tháng, rồi mới hủy liên kết và xóa dữ liệu", r[-200:])
    finally:
        oa.GIAO_DICH_THEM.clear()

    # --- ảnh lịch sử giao dịch của ngân hàng chưa nối
    class AnhGia:
        ten, model = "Claude", "giả lập"

        def __init__(s):
            s.kq = {}

        def doc_anh_bill(s, du_lieu, mime, cho_toi_da=12):
            return ai_gemini.lam_sach_anh(s.kq)
    ai = AnhGia()
    za = ApiZaloGia()
    k3 = KenhZalo(za, ai=ai, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="anh_")), dong_ho=lambda: now, che_do="ben_thu_ba")

    def anh(kq, chat="A1"):
        ai.kq = kq
        dau = len(za.da_gui)
        k3.xu_ly_su_kien({"event_name": "message.image.received", "message": {"message_id": f"a{len(za.da_gui)}",
                          "photo_url": "https://zalo.example/ls.jpg", "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in za.da_gui[dau:] if c == chat)

    def n3(text, chat="A1"):
        dau = len(za.da_gui)
        k3.xu_ly_su_kien({"event_name": "message.text.received", "message": {"message_id": f"t{len(za.da_gui)}", "text": text,
                          "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in za.da_gui[dau:] if c == chat)
    n3("/ho lan")
    ls = dict(kieu="lich_su", ngan_hang="ACB", cac_khoan=[
        dict(so_tien=450_000, gio="09:15", ngay="27/12/2026", noi_dung="tien bun"), dict(so_tien=-200_000, gio="09:30", ngay="27/12/2026"),
        dict(so_tien="1.000.000", gio="10:00", ngay="27/12/2026", noi_dung="me gui"), dict(so_tien=120_000, gio="11:00", ngay=None)])
    r = anh(ls)
    kiem("**3 khoản tiền vào**" in r and "**ACB**" in r and "tự khai" in r and "bỏ 2 4" in r and "200.000" not in r
         and "không thấy ngày, tính hôm nay" in r, "Ảnh lịch sử ngân hàng chưa nối: liệt kê đúng 3 khoản tiền VÀO (bỏ tiền ra), hỏi xác nhận", r[:500])
    r = n3("bỏ 2")
    gt = [m for m in k3.so.ghi_tay("lan") if m.get("nguon") == "anh_nh"]
    kiem(len(gt) == 2 and sum(m["so_tien"] for m in gt) == 570_000 and "Đã ghi **2 khoản" in r,
         "“bỏ 2” → ghi 2 khoản còn lại (450k + 120k) như chủ hộ tự khai, bỏ khoản mẹ gửi", r[:200])
    r = anh(ls)
    kiem("**1 khoản tiền vào**" in r and "2 khoản đã ghi từ ảnh trước" in r, "Gửi lại cùng ảnh → không ghi trùng 2 khoản đã ghi", r[:300])
    n3("0")
    r = anh(dict(ls, ngan_hang="Ngân hàng A"))
    kiem("ngân hàng em đang xem rồi" in r and "không ghi" in r, "Ảnh của ngân hàng ĐANG nối → không ghi (tránh cộng 2 lần)", r[:200])
    d = th.doanh_thu_nam(k3.kn.giao_dich_ho("lan", now)[0], 2026, now, k3.so.ghi_tay("lan"))
    kiem(d["anh_nh"] == 570_000, "Doanh thu năm có dòng tiền vào ngân hàng chưa nối (chủ hộ gửi ảnh)")
    r = n3("xóa ảnh ngân hàng vừa ghi")
    kiem("xóa 2 khoản" in r and not [m for m in k3.so.ghi_tay("lan") if m.get("nguon") == "anh_nh"],
         "“Xóa ảnh ngân hàng vừa ghi” → xóa cả lô ghi từ ảnh", r[:120])
    r = anh(dict(kieu="bill", la_bill=True, so_tien=150_000, gio="09:40", cac_khoan=[]))
    kiem("chưa nhận" in r or "đã nhận" in r, "Ảnh bill một lần chuyển → vẫn đối chiếu tiền đã vào chưa như cũ", r[:160])
    kiem(ai_gemini.lam_sach_anh({"kieu": "lich_su", "cac_khoan": [{"so_tien": "abc"}, {"so_tien": True}, {"so_tien": 5}]})["cac_khoan"]
         == [dict(so_tien=5, gio=None, ngay=None, noi_dung=None)], "Làm sạch kết quả đọc ảnh: bỏ dòng số tiền hỏng")
    # Hùng test 25/12: gửi 2 ảnh chụp app C → "em chưa đọc được ảnh này". Chuẩn hóa ảnh trước khi gửi mô hình: nhận định dạng từ
    # dữ liệu (Content-Type lạ), thu nhỏ ảnh to; báo "đang đọc ảnh" để khách chờ
    import io as _io
    from PIL import Image as _Im
    b_png, b_to = _io.BytesIO(), _io.BytesIO()
    _Im.new("RGB", (40, 30), "white").save(b_png, format="PNG")
    _Im.new("RGB", (4000, 3000), "white").save(b_to, format="JPEG")
    d1, m1 = ai_gemini.thu_nho_anh(b_png.getvalue(), "application/octet-stream")
    d2, m2 = ai_gemini.thu_nho_anh(b_to.getvalue(), "image/jpg")
    kiem(m1 == "image/png" and d1 == b_png.getvalue() and m2 == "image/jpeg" and max(_Im.open(_io.BytesIO(d2)).size) == ai_gemini.ANH_CANH_TOI_DA,
         "Ảnh gửi AI: nhận đúng định dạng từ dữ liệu (Zalo ghi Content-Type lạ vẫn đọc), ảnh to được thu nhỏ còn cạnh 1568 px")
    kiem("đang đọc ảnh" in anh(dict(kieu="bill", la_bill=True, so_tien=150_000, gio="09:40", cac_khoan=[])),
         "Gửi ảnh → bot báo “đang đọc ảnh” trước (AI đọc ảnh nhiều dòng mất 10–30 giây)")

    # Hùng 25/12: ghi từ ảnh lịch sử của ngân hàng CHƯA nối, sau đó kết nối chính ngân hàng đó → không được cộng 2 lần
    while k3.so.ghi_tay("lan", nguon="anh_nh"):
        k3.so.xoa_lo_cuoi("lan")

    # Hùng 25/12: trả lời danh sách ảnh bằng lời thường ("ghi 7 khoản này vào doanh thu"), hoặc nhắn "ghi" trước khi ảnh tới
    from kenh_zalo import la_lenh_ghi_anh
    mau_ghi = {"ghi 7 khoan nay vao doanh thu": True, "ghi het": True, "luu lai": True, "ghi cac khoan trong anh": True,
               "ghi no chi ba 200k": False, "xoa anh ngan hang vua ghi": False, "ghi tien mat 500k": False, "ghi chu khoan nay": False,
               "tien momo hom nay 800": False}
    kiem(all(la_lenh_ghi_anh(x) == y for x, y in mau_ghi.items()), "Nhận ra lời bảo ghi các khoản đọc từ ảnh; không lẫn ghi nợ, "
         "tiền mặt, xóa ảnh, ghi chú", {x: la_lenh_ghi_anh(x) for x in mau_ghi})

    def ls3(a):
        return dict(kieu="lich_su", ngan_hang="Ngân hàng D", cac_khoan=[{"so_tien": a, "gio": "08:00"}, {"so_tien": a + 1000, "gio": "08:10"},
                                                                       {"so_tien": a + 2000, "gio": "08:20"}])
    anh(ls3(51_000))
    r = n3("ghi 7 khoản này vào doanh thu")
    kiem("Đã ghi **3 khoản" in r and len(k3.so.ghi_tay("lan", nguon="anh_nh")) == 3,
         "Đang chờ xác nhận ảnh mà nhắn “ghi 7 khoản này vào doanh thu” → ghi luôn (không cần đúng số 1)", r[:200])
    anh(ls3(61_000))
    r = n3("chỉ ghi 1 3")
    kiem("Đã ghi **2 khoản" in r and len(k3.so.ghi_tay("lan", nguon="anh_nh")) == 5, "“chỉ ghi 1 3” → ghi đúng khoản 1 và 3", r[:200])
    anh(ls3(71_000))
    r = n3("sáng giờ bán được nhiêu")
    kiem("chưa ghi** 3 khoản" in r and len(k3.so.ghi_tay("lan", nguon="anh_nh")) == 5 and not k3.phien["A1"]["cho_anh"],
         "Đang chờ mà hỏi câu khác → nói rõ CHƯA ghi các khoản từ ảnh, rồi trả lời câu đó", r[:200])
    r = n3("ghi các khoản này vào doanh thu")
    kiem("gửi **ảnh lịch sử giao dịch**" in r and "ghi luôn" in r and "Hôm nay" not in r,
         "Nhắn “ghi …” khi chưa có ảnh (Zalo gửi chữ trước ảnh) → không hiểu nhầm thành hỏi doanh thu; dặn gửi ảnh, đọc xong ghi luôn", r[:200])
    r = anh(ls3(81_000))
    kiem("đã dặn **ghi** nên em ghi luôn" in r and "Đã ghi **3 khoản" in r and len(k3.so.ghi_tay("lan", nguon="anh_nh")) == 8
         and not k3.phien["A1"]["cho_anh"], "Ảnh tới ngay sau lời “ghi” → đọc xong ghi luôn, gửi danh sách kèm cách xóa", r[-300:])
    while k3.so.ghi_tay("lan", nguon="anh_nh"):
        k3.so.xoa_lo_cuoi("lan")
    k3.phien["A1"]["muon_ghi_anh"] = None
    with k3.so.kho._sua() as d_:  # các ảnh thử ở trên đã dùng hết 10 lượt AI/ngày của máy này → đếm lại cho phần sau
        k3.so._x(d_)["luot_ai"].clear()

    def noi_c():
        n3("kết nối ngân hàng C")
        n3("8860 010 001")
        return n3(k3.may_chu.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"])
    noi_c()
    gc = k3.kn.giao_dich_ho("lan", now)[0]
    vc = gc[(gc["ma_nh"] == "c") & (gc["so_tien"] > 0)].sort_values("thoi_gian", ascending=False)
    x1, x2, x3 = [vc.iloc[i] for i in range(3)]
    ngay_dau_c = vc["thoi_gian"].min().date()
    n3("thu hồi ngân hàng C")
    n3("1")

    def k_(x):
        return {"so_tien": int(x.so_tien), "gio": f"{x.thoi_gian:%H:%M}", "ngay": f"{x.thoi_gian:%d/%m/%Y}"}
    anh(dict(kieu="lich_su", ngan_hang="Ngân hàng C", cac_khoan=[k_(x1), k_(x2), {"so_tien": 90_000, "gio": "10:00", "ngay": "01/01/2020"}]))
    n3("1")
    anh(dict(kieu="lich_su", ngan_hang=None, cac_khoan=[k_(x3), {"so_tien": 77_000, "gio": "09:59", "ngay": now.strftime("%d/%m/%Y")}]))
    n3("1")
    truoc = k3.so.ghi_tay("lan", nguon="anh_nh")
    r = noi_c()
    con = k3.so.ghi_tay("lan", nguon="anh_nh")
    tong_bo = int(x1.so_tien) + int(x2.so_tien) + int(x3.so_tien)
    kiem(len(truoc) == 5 and sorted(int(m["so_tien"]) for m in con) == [77_000, 90_000] and "Đã kết nối **Ngân hàng C**" in r
         and "bỏ 3 khoản" in r and tb.nv.tien(tong_bo) in r and f"trước ngày {ngay_dau_c:%d/%m/%Y}" in r,
         "Ghi từ ảnh lúc C chưa nối rồi kết nối C → bỏ các khoản ảnh của C (và khoản ảnh không rõ ngân hàng trùng đúng một giao dịch C), "
         "giữ khoản cũ hơn dữ liệu C trả và khoản không trùng; báo rõ cho chủ hộ", (len(truoc), [int(m["so_tien"]) for m in con], r[-400:]))
    while k3.so.ghi_tay("lan", nguon="anh_nh"):
        k3.so.xoa_lo_cuoi("lan")


def xi_mi_vong_3():
    """12. Các lỗ hổng nhỏ vá trước chung kết: thuế 1 tỷ, tiền mặt, tiền sàn TMĐT, danh sách giải trình, ngưỡng hỏi, giới hạn lượt
    AI, nhắc gia hạn 180 ngày, nhắc cuối tháng, gộp tin theo quy định Zalo OA, số điện thoại ngân hàng, mã hóa vé, xóa dữ liệu,
    mã QR quầy, phiếu liên kết."""
    import json
    import tempfile
    import cau_hinh_thue as ct
    import ma_qr
    import tach_bach as tb
    import thue_ho as th
    from kenh_zalo import KenhZalo
    from ket_noi_ngan_hang import KetNoiNganHang
    from ma_hoa_ve import BoMaHoaVe, LoiKhoaVe
    from may_chu_gia_lap import MayChu
    from open_api_gia_lap import TAI_KHOAN_NH
    print("\n12. VÁ LỖ HỔNG TRƯỚC CHUNG KẾT (thuế, tiền mặt, sàn TMĐT, giới hạn AI, gia hạn, Zalo OA, mã hóa, xóa dữ liệu, mã QR)")
    now = datetime.combine(NGAY_CHUNG_KET, dtime(9, 45))

    # --- 12a. cấu hình thuế + công thức (Nghị định 68/2026 sửa bởi 141/2026; Luật 33/2026 từ 2027)
    t1 = th.uoc_tinh_thue(900_000_000, "an_uong", 2026)
    t2 = th.uoc_tinh_thue(2_000_000_000, "hang_hoa", 2026)
    t3 = th.uoc_tinh_thue(3_500_000_000, "hang_hoa", 2026)
    t4 = th.uoc_tinh_thue(1_030_000_000, "an_uong", 2026)
    kiem(t1["tong"] == 0 and not t1["vuot"] and t2["gtgt"] == 20_000_000 and t2["tncn"] == 3_500_000 and t3["tncn"] is None
         and t4["gtgt"] == 30_900_000 and t4["tncn"] == 315_000,
         "Thuế: ≤ 1 tỷ không nộp; vượt → GTGT tính trên TOÀN BỘ doanh thu (2 tỷ × 1% = 20 triệu), TNCN trên phần vượt 1 tỷ rồi "
         "giảm 30% (1 tỷ × 0,5% × 0,7 = 3,5 triệu); trên 3 tỷ không ước tính TNCN (bắt buộc tính theo thu nhập)",
         (t2["gtgt"], t2["tncn"], t4["gtgt"], t4["tncn"]))
    t5 = th.uoc_tinh_thue(1_500_000_000, "an_uong", 2028)
    kiem(t2["giam_tncn"] == 0.3 and "Nghị quyết 43/2026/QH16" in " ".join(t2["ghi_chu"]) and t5["tncn"] == 7_500_000
         and ct.ty_le_giam_tncn(2027, 10_000_000_000) == 0.3 and ct.ty_le_giam_tncn(2027, 10_000_000_001) == 0,
         "Giảm 30% TNCN chỉ năm 2026, 2027 và hộ doanh thu không quá 10 tỷ (Nghị quyết 43/2026/QH16, Nghị định 398/2026/NĐ-CP); "
         "GTGT không giảm")
    kiem(ct.han_thong_bao_doanh_thu(2026) == date(2027, 2, 1) and ct.han_thong_bao_doanh_thu(2027) >= date(2028, 1, 31)
         and "01/02/2027" in t1["ghi_chu"][0],
         "Hạn thông báo doanh thu 2026 là 01/02/2027 (31/01/2027 rơi vào Chủ nhật, dời sang thứ Hai)")
    kiem(ct.nguong(2026)["tinh_theo_thu_nhap_tren"] == 3_000_000_000 and ct.nguong(2027)["tinh_theo_thu_nhap_tren"] == 10_000_000_000
         and ct.nguong(2030)["nam_ap_dung"] == 2027 and th.muc_canh_bao(850_000_000, 2026) == 0.8
         and th.muc_canh_bao(950_000_000, 2026) == 0.9 and th.muc_canh_bao(1_000_000_000, 2026) == 1.0
         and th.muc_canh_bao(700_000_000, 2026) is None,
         "Ngưỡng theo năm để một chỗ (2027: được chọn cách tính tới 10 tỷ); mốc cảnh báo 80% / 90% / 100%")

    zl = ApiZaloGia()
    dh = [1_800_000_000.0]
    mc = MayChu(tempfile.mkdtemp(prefix="vong3_"))
    gio = [now]
    k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc, dong_ho=lambda: gio[0], dong_ho_epoch=lambda: dh[0], che_do="ben_thu_ba")
    so = [0]

    def n(text, chat="V1"):
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"v{so[0]}", "text": text, "from": {"id": chat, "is_bot": False}, "chat": {"id": chat, "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == chat)

    # --- 12b. thuế năm nay: chị Lan (A + B) dưới 1 tỷ → kết nối thêm C → vượt 1 tỷ
    n("/ho lan")
    r = n("thuế năm nay")
    kiem("Chưa tới 1 tỷ" in r and "Ngân hàng A, Ngân hàng B" in r and "cơ quan thuế xác định" in r and "Luật 33/2026" in r,
         "“thuế năm nay” (chị Lan, mới nối A + B) → doanh thu dưới 1 tỷ, nói rõ đang xem ngân hàng nào, số chỉ là ước tính")
    d_ab = th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], 2026, now)
    n("kết nối ngân hàng C")
    n(TAI_KHOAN_NH["lan"]["c"])
    n(k.may_chu.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"])  # mã Ngân hàng C nhắn tới điện thoại chị Lan
    r = n("thuế năm nay")
    d_abc = th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], 2026, now)
    kiem(d_ab["tong"] < 1_000_000_000 < d_abc["tong"] and "Đã vượt 1 tỷ" in r and "GTGT 3%" in r and "TNCN 1,5%" in r,
         f"Nối thêm Ngân hàng C → doanh thu {d_abc['tong']:,} vượt 1 tỷ: GTGT 3% trên toàn bộ + TNCN 1,5% phần vượt (quán ăn)"
         .replace(",", "."))
    kiem("tạm tính" in r and "xem khoản chưa rõ" in r,
         "Vượt ngưỡng mà có phần tạm tính → chỉ chủ hộ cách xem lại từng khoản (tiền nhà loại ra)")

    # --- 12c. tiền mặt: ghi, xem, xóa; không ghi nhầm "rút tiền mặt"; cộng vào doanh thu tháng và năm
    r = n("tiền mặt hôm nay 1tr2")
    r2 = n("bán tiền mặt hôm qua 350k")
    kiem("1.200.000 đồng" in r and "28/12" in r and "27/12" in r2 and "1.550.000 đồng" in r2,
         "“tiền mặt hôm nay 1tr2”, “… hôm qua 350k” → ghi đúng số, đúng ngày, cộng dồn trong tháng")
    so_truoc = len(k.so.tien_mat("lan"))
    r = n("rút tiền mặt 2 triệu")
    kiem(len(k.so.tien_mat("lan")) == so_truoc, "“rút tiền mặt 2 triệu” KHÔNG bị ghi thành doanh thu")
    r = n("tách tiền hàng")
    kiem("Tiền mặt chị tự ghi: **1.550.000 đồng** (2 lần)" in r, "Bảng tách tiền hàng tháng cộng thêm tiền mặt đã ghi")
    r = n("thuế năm nay")
    kiem("Tiền mặt chị tự ghi: **1.550.000 đồng** (2 lần ghi)" in r, "Doanh thu năm để tính thuế gồm cả tiền mặt")
    r = n("xóa tiền mặt vừa ghi")
    r2 = n("xem tiền mặt")
    kiem("350.000 đồng" in r and "1.200.000 đồng" in r2 and "(1 lần ghi)" in r2, "Ghi nhầm → “xóa tiền mặt vừa ghi” bỏ đúng lần cuối")

    # --- 12d. tiền sàn TMĐT (cô Hoa bán Shopee): VẪN tính doanh thu năm (ngưỡng 1 tỷ cộng mọi kênh), trừ thuế sàn đã khấu trừ
    n("/ho hoa", chat="V3")
    gh = k.kn.giao_dich_ho("hoa", now)[0]
    san = gh[gh.loai == "san_tmdt"]
    tk = th.doanh_thu_nam(gh, 2026, now)
    kiem(len(san) > 0 and tk["san_tmdt"] == int(san.so_tien.sum()) and tk["chuyen_khoan"] == int(gh[gh.loai == "ban_hang"].so_tien.sum())
         and tk["tong"] == tk["chuyen_khoan"] + tk["tien_mat"] + tk.get("tien_vi", 0) + tk["san_tmdt"],
         f"Tiền Shopee trả ({len(san)} khoản, {int(san.so_tien.sum()):,} đồng) CỘNG vào doanh thu năm (ngưỡng 1 tỷ tính mọi kênh bán)"
         .replace(",", "."))
    t_s = th.uoc_tinh_thue(1_500_000_000, "hang_hoa", 2026, san=200_000_000)
    t_0 = th.uoc_tinh_thue(1_500_000_000, "hang_hoa", 2026)
    kiem(t_s["tong"] == t_0["tong"] and t_s["san_khau_tru"]["tong"] > 0
         and t_s["con_nop"] == t_s["tong"] - t_s["san_khau_tru"]["tong"],
         "Ước tính thuế: thuế cả năm tính trên doanh thu gồm sàn, rồi trừ phần sàn đã khấu trừ thay → số còn phải nộp")
    t_d = th.uoc_tinh_thue(900_000_000, "hang_hoa", 2026, san=200_000_000)
    kiem(t_d["tong"] == 0 and t_d["nop_thua"] == t_d["san_khau_tru"]["tong"] > 0,
         "Cả năm ≤ 1 tỷ: phần sàn đã khấu trừ là nộp thừa (xin hoàn)")
    r = n("thuế năm nay", chat="V3")
    kiem("Tiền sàn TMĐT trả về" in r and "vẫn tính vào doanh thu" in r and "28/08/2026" in r,
         "“thuế năm nay” (cô Hoa) cộng tiền sàn, nói rõ lý do và ngân hàng chỉ có dữ liệu từ ngày mở tài khoản")
    kiem(("đã khấu trừ" in r) and ("nộp thừa" in r or "còn phải nộp" in r),
         "“thuế năm nay” (cô Hoa) nhắc phần thuế sàn đã khấu trừ thay (trừ đi hoặc xin hoàn)")
    r = n("tháng này bán được bao nhiêu", chat="V3")
    kiem("sàn TMĐT" in r, "Tổng kết tháng của bot để riêng tiền sàn, có ghi chú vẫn cộng khi tính thuế năm")
    r = n("danh sách giải trình", chat="V3")
    kiem("SHOPEE THANH TOAN DOANH THU" not in r,
         "“danh sách giải trình” không còn liệt kê tiền sàn (tiền sàn là doanh thu, không phải khoản loại ra)")

    # --- 12e. danh sách giải trình ghi cả lúc chủ hộ đánh dấu tiền cá nhân
    n("xem khoản chưa rõ")
    n("2")
    r = n("danh sách giải trình")
    kiem("Đã đánh dấu là tiền cá nhân" in r and "chị đánh dấu khoản này ngày" in r and "tự chuyển" in r.lower(),
         "Tiền cá nhân trong danh sách giải trình ghi “chị đánh dấu ngày …” (bằng chứng), tự chuyển ghi tài khoản nguồn")

    # --- 12f. ngưỡng hỏi khoản chưa rõ do chủ hộ đặt
    r = n("chỉ hỏi khoản từ 3 triệu")
    r2 = n("xem khoản chưa rõ")
    g_l = k.kn.giao_dich_ho("lan", now)[0]
    con = tb.khoan_can_xem(g_l, *tb.ky_thang(now)[:2], nguong=3_000_000)
    kiem("3.000.000 đồng" in r and k.so.nguong_hoi("lan") == 3_000_000 and (("❓" in r2) == bool(con)),
         "“chỉ hỏi khoản từ 3 triệu” → lưu cho hộ; “xem khoản chưa rõ” chỉ hỏi khoản từ mức đó")
    r = n("đổi ngưỡng hỏi 10k")
    kiem(k.so.nguong_hoi("lan") == 3_000_000 and "50.000 đồng" in r, "Ngưỡng ngoài khoảng 50 ngàn – 50 triệu bị từ chối")
    n("đổi ngưỡng hỏi 200k")

    # --- 12g. cảnh báo ngưỡng thuế chủ động: mốc cao nhất, mỗi mốc một lần mỗi năm; nhắc cuối tháng
    dau = len(zl.da_gui)
    k.tin_theo_ho(now)
    k.tin_theo_ho(now)
    tin = [x for c, x in zl.da_gui[dau:] if c == "V1"]
    kiem(sum("đã vượt ngưỡng 1 tỷ" in x for x in tin) == 1 and not any("90% ngưỡng" in x for x in tin)
         and not any("đồng** –" in x or "vừa có" in x for x in tin),
         "Doanh thu vượt 1 tỷ → tin chủ động báo một lần (không gửi lại các mốc 80%, 90% đã qua), không trùng mẫu tin báo tiền vào")
    gio[0] = datetime.combine(NGAY_CHUNG_KET + timedelta(days=1), dtime(10, 0))  # 29/12: 3 ngày cuối tháng
    dau = len(zl.da_gui)
    k.tin_theo_ho(gio[0])
    k.tin_theo_ho(gio[0])
    tin = [x for c, x in zl.da_gui[dau:] if c == "V1"]
    kiem(sum("Sắp hết tháng 12" in x for x in tin) == 1, "29/12 còn khoản chưa rõ → nhắc xem lại trước khi chốt sổ tháng, một lần")
    gio[0] = now

    # --- 12h. nhắc gia hạn quyền xem 180 ngày (còn 7 ngày, còn 1 ngày) → “gia hạn ngân hàng A” → vé cũ bị hủy, không gián đoạn
    hh = k.kn.ket_noi("lan")["a"]["het_han"]
    dh[0] = hh - 6.5 * 86400
    k.phien["V1"]["tuong_tac"] = dh[0] - 3600  # khách vẫn dùng hằng ngày (Zalo OA chỉ cho nhắn khách đã tương tác trong 7 ngày)
    dau = len(zl.da_gui)
    k.tin_theo_ho(now)
    k.tin_theo_ho(now)
    tin = [x for c, x in zl.da_gui[dau:] if c == "V1" and "Quyền xem" in x]
    kiem(len([x for x in tin if "Ngân hàng A" in x]) == 1 and "còn **7 ngày**" in tin[0] and "gia hạn ngân hàng A" in tin[0],
         "Còn ≤ 7 ngày → nhắc gia hạn một lần, kèm câu cần nhắn")
    dh[0] = hh - 0.5 * 86400
    k.phien["V1"]["tuong_tac"] = dh[0] - 3600
    dau = len(zl.da_gui)
    k.tin_theo_ho(now)
    tin = [x for c, x in zl.da_gui[dau:] if c == "V1" and "Quyền xem **Ngân hàng A**" in x]
    kiem(len(tin) == 1 and "còn **1 ngày**" in tin[0], "Còn ≤ 1 ngày → nhắc lần hai")
    ve_cu = k.kn.ket_noi("lan")["a"]["token"]
    r = n("gia hạn ngân hàng A")
    bam_duong_dan(k, r)
    dau = len(zl.da_gui)
    k.bao_ket_noi()
    tin = "\n".join(x for c, x in zl.da_gui[dau:] if c == "V1")
    ve_moi = k.kn.ket_noi("lan")["a"]
    con_cu = k.api_nh.kiem_tra_token("a", ve_cu, "Xì Mi")["con_hieu_luc"]
    kiem("đường dẫn **gia hạn**" in r and "Đã **gia hạn**" in tin and not con_cu and ve_moi["het_han"] > hh
         and k.api_nh.kiem_tra_token("a", ve_moi["token"], "Xì Mi")["con_hieu_luc"],
         "“gia hạn ngân hàng A” → bấm đường dẫn, đồng ý trên trang ngân hàng → vé mới 180 ngày; vé cũ bị hủy ở ngân hàng "
         "(không để 2 vé cùng sống)")
    r = n("kết nối ngân hàng A")
    kiem("đã kết nối rồi" in r and "em sẽ nhắc" in r, "Còn nhiều ngày thì “kết nối ngân hàng A” chỉ báo hạn, không tạo vé thừa")
    dh[0] = 1_800_000_000.0

    # --- 12i. luồng chuyển hướng (Ngân hàng A): không cần số điện thoại; đường dẫn bị chuyển cho người khác; quá hạn; giả mạo; từ chối
    import urllib.error
    import urllib.request
    from urllib.parse import parse_qs, urlsplit
    from hom_thu_xi_mi import HomThu
    from ket_noi_ngan_hang import REDIRECT_URI, nhan_chuyen_ve
    n("thu hồi ngân hàng A")
    n("1")
    r = n("kết nối ngân hàng A số 0912 345 678")
    kiem(re.search(r"https?://\S+nh=a&", r) and "091" not in r and "số điện thoại" not in r.lower(),
         "“kết nối ngân hàng A số 0912…” → vẫn gửi đường dẫn tới Ngân hàng A, không cần số (ngân hàng nhận ra khách khi đăng nhập)")
    bam_duong_dan(k, r, sdt="0900000002")  # đường dẫn của chị Lan bị chuyển cho anh Tâm (có tài khoản ở A) đăng nhập
    dau = len(zl.da_gui)
    k.bao_ket_noi()
    tin = "\n".join(x for c, x in zl.da_gui[dau:] if c == "V1")
    dy_tam = k.api_nh.ds_dong_y_cua_khach("a", "0900000002")
    kiem("không đứng tên chủ hộ" in tin and "a" not in k.kn.da_ket_noi("lan")
         and any(x["trang_thai"] == "da_thu_hoi" for x in dy_tam) and "a" in k.kn.da_ket_noi("tam"),
         "Đường dẫn bị chuyển cho người khác đăng nhập (tên chủ tài khoản ≠ chủ hộ) → Xì Mi hủy quyền vừa cấp ngay, không đọc "
         "giao dịch, báo chủ hộ; kết nối riêng của người kia không bị đụng")
    r = n("kết nối ngân hàng A")
    dh[0] += 601
    dau = len(zl.da_gui)
    k.bao_ket_noi()
    tin = "\n".join(x for c, x in zl.da_gui[dau:] if c == "V1")
    bam_duong_dan(k, r)  # bấm đường dẫn cũ sau khi đã hết hạn
    k.bao_ket_noi()
    kiem("đã hết hạn" in tin and "đường dẫn mới" in tin and "a" not in k.kn.da_ket_noi("lan"),
         "Đường dẫn quá 10 phút → bot báo hết hạn; bấm đường dẫn cũ sau đó cũng không kết nối được")
    dh[0] = 1_800_000_000.0
    r = n("kết nối ngân hàng A")
    st_that = next(iter(k.kn.dang_cho("lan")))
    nhan_chuyen_ve(k.kn.kho, REDIRECT_URI + "?code=ma-bia&state=state-gia-mao-0000")
    nhan_chuyen_ve(k.kn.kho, "https://ke-gian.example/ve?code=ma-bia&state=" + st_that)
    dau = len(zl.da_gui)
    k.bao_ket_noi()
    kiem(len(zl.da_gui) == dau and st_that in k.kn.dang_cho("lan"),
         "Kết quả chuyển về với state lạ, hoặc không qua đúng địa chỉ của Xì Mi → bỏ qua, đường dẫn thật vẫn dùng được")
    bam_duong_dan(k, r, dong_y=False)
    dau = len(zl.da_gui)
    k.bao_ket_noi()
    tin = "\n".join(x for c, x in zl.da_gui[dau:] if c == "V1")
    kiem("**từ chối**" in tin and "a" not in k.kn.da_ket_noi("lan"), "Bấm Từ chối trên trang ngân hàng → bot báo, không xem gì")
    r = n("kết nối ngân hàng A")
    r2 = n("ngân hàng đã kết nối")
    kiem("Đang chờ" in r2 and "Ngân hàng A (bấm đường dẫn, còn 10 phút)" in r2, "“ngân hàng đã kết nối” → nói đường dẫn còn mấy phút")
    # hòm thư thật qua cổng mạng (như bot mở khi chạy): trình duyệt mở địa chỉ chuyển về → hòm thư nhận → bot báo
    ht = HomThu(k.kn.kho, cong=0, may="127.0.0.1").bat()

    def mo(duong):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{ht.cong}{duong}", timeout=5) as tl:
                return tl.status, tl.read().decode("utf-8"), dict(tl.headers)
        except urllib.error.HTTPError as loi_:
            return loi_.code, loi_.read().decode("utf-8"), dict(loi_.headers)
    try:
        url = re.findall(r"https?://\S+", r)[-1]
        q = {a: b[0] for a, b in parse_qs(urlsplit(url).query).items()}
        cv = urlsplit(k.api_nh.uy_quyen(q.pop("nh"), q, "0900000001", True)["chuyen_ve"])
        ma, trang_, dau_ = mo(cv.path + "?" + cv.query)
        dau = len(zl.da_gui)
        k.bao_ket_noi()
        tin = "\n".join(x for c, x in zl.da_gui[dau:] if c == "V1")
        ma_uq = parse_qs(cv.query)["code"][0]
        kiem(ma == 200 and "Xong rồi, quay lại Zalo" in trang_ and ma_uq not in trang_ and dau_.get("Referrer-Policy") == "no-referrer"
             and "Đã kết nối **Ngân hàng A**" in tin and "a" in k.kn.da_ket_noi("lan"),
             "Hòm thư thật (cổng mạng): trình duyệt mở địa chỉ chuyển về → trang “quay lại Zalo” (không in lại mã, không để lộ qua "
             "Referer) → bot báo đã kết nối")
        ma2, trang2, _ = mo(cv.path + "?" + cv.query)
        kiem(ma2 == 200 and "đã dùng hoặc đã hết hạn" in trang2, "Mở lại địa chỉ chuyển về lần hai → hòm thư báo đường dẫn đã dùng")
        kiem(mo("/khac")[0] == 404 and mo("/ngan-hang/ve")[0] == 400,
             "Hòm thư chỉ có một đường /ngan-hang/ve; thiếu code/state → 400, đường khác → 404")
    finally:
        ht.tat()

    # --- 12j. giới hạn lượt hỏi cần AI mỗi máy mỗi ngày
    class TroLyGia:
        def __init__(self):
            self.goi = []

        def xu_ly(self, cau, ma, now_, tt, dung_ai=True, vet_truoc=None):
            self.goi.append(dung_ai)
            return dict(tra_loi="ok", nut=[], vet=[], y_dinh=[], kiem_tra={}, thoi_gian_ms=0,
                        nguon_y_dinh="Gemini – tác tử gọi hàm" if dung_ai else "bộ dự phòng (quy tắc)")

        def loi_chao(self, *a, **kw):
            return ""

    gia = TroLyGia()
    k.dung_ai, k.ai = True, object()
    goc_tro_ly = k.tro_ly
    k.tro_ly = lambda *a, **kw: gia
    k.phien["V1"]["lan_cuoi"] = now
    ra = [n(f"câu hỏi số {i}") for i in range(ct.GIOI_HAN_AI_MOI_NGAY + 2)]
    n("thuế năm nay")
    kiem(gia.goi == [True] * ct.GIOI_HAN_AI_MOI_NGAY + [False, False] and "hết" in ra[ct.GIOI_HAN_AI_MOI_NGAY]
         and "hết" not in ra[-1] and k.so.luot_ai("V1", now.date()) == ct.GIOI_HAN_AI_MOI_NGAY,
         f"Mỗi máy tối đa {ct.GIOI_HAN_AI_MOI_NGAY} câu cần AI/ngày; câu thứ {ct.GIOI_HAN_AI_MOI_NGAY + 1} trả lời bằng quy tắc, báo "
         "một lần; lệnh quen (thuế, tách tiền hàng…) không tính lượt")
    gio[0] = now + timedelta(days=1)
    n("câu hỏi ngày mai")
    kiem(gia.goi[-1] is True, "Sang ngày mới thì có lượt lại")
    gio[0] = now
    k.tro_ly, k.dung_ai, k.ai = goc_tro_ly, False, None

    # --- 12k. quy định tin chủ động của Zalo OA: im 48 giờ → gộp báo tiền vào 1 tin/ngày; im 7 ngày → dừng
    zl2 = ApiZaloGia()
    gio2 = [datetime.combine(NGAY_CHUNG_KET, dtime(6, 50))]
    dh2 = [1_800_000_000.0]
    k2 = KenhZalo(zl2, ai=None, ghi_tep=False, may_chu=MayChu(tempfile.mkdtemp(prefix="oa_")), dong_ho=lambda: gio2[0],
                  dong_ho_epoch=lambda: dh2[0], che_do="ben_thu_ba")
    for i, c in enumerate(("/ho lan", "báo em khi có khoản từ 50 ngàn trở lên")):
        k2.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"o{i}", "text": c, "from": {"id": "O", "is_bot": False}, "chat": {"id": "O", "chat_type": "PRIVATE"}}})
    k2.so.danh_dau_gui("lan", *[f"thue:2026:{m}" for m in ct.MOC_CANH_BAO])  # bỏ tin cảnh báo thuế cho gọn phần kiểm này
    dh2[0] += 3 * 86400  # 3 ngày không nhắn
    dau = len(zl2.da_gui)
    while gio2[0] < datetime.combine(NGAY_CHUNG_KET, dtime(19, 0)):
        gio2[0] += timedelta(minutes=10)
        k2.chay_lich(chi_loi_nhac=False)
    tin = [x for _, x in zl2.da_gui[dau:]]
    gop = [x for x in tin if "📬" in x]
    kiem(not any("vừa có" in x for x in tin) and len(gop) == 1 and "gộp lại thành 1 tin mỗi ngày" in gop[0],
         "Khách im quá 48 giờ (tin tính phí) → không báo từng khoản, gộp thành 1 tin sau 18 giờ")
    dh2[0] += 5 * 86400  # tổng 8 ngày
    gio2[0] = datetime.combine(NGAY_CHUNG_KET, dtime(9, 0))
    dau = len(zl2.da_gui)
    k2.chay_lich(chi_loi_nhac=False)
    kiem(len(zl2.da_gui) == dau and k2._cua_so(k2.phien["O"]) == "dong",
         "Khách im quá 7 ngày → dừng mọi tin chủ động (Zalo OA không cho gửi; ngoài đời phải dùng tin mẫu trả phí)")

    # --- 12l. mã hóa vé khi lưu
    tho = json.load(open(mc.duong_dan, encoding="utf-8"))
    ve = [v[k_] for ds in tho["xi_mi"]["ket_noi"].values() for v in ds.values() for k_ in ("token", "lam_moi")]
    kiem(ve and all(x.startswith("enc:v1:") for x in ve) and os.path.exists(os.path.join(os.path.dirname(mc.duong_dan),
                                                                                        "khoa_ve_xi_mi.key")),
         f"Tệp dữ liệu chỉ chứa vé đã mã hóa ({len(ve)} vé: access + refresh, Fernet); khóa nằm ở tệp riêng (ngoài đời: "
         "dịch vụ quản lý khóa)")
    kiem(k.api_nh.kiem_tra_token("a", k.kn.ket_noi("lan")["a"]["lam_moi"], "Xì Mi")["con_hieu_luc"],
         "Giải mã đúng: vé đọc từ tệp vẫn gọi được Open API")
    v0 = k.kn.ket_noi("lan")["a"]
    goc_dh = dh[0]
    dh[0] = v0["het_han_ve"] + 2 * 3600  # 2 giờ sau khi access_token đang giữ hết giờ
    tk_ = k.kn.so_phu("lan")
    v1 = k.kn.ket_noi("lan")["a"]
    kiem(any(x["nh"] == "a" for x in tk_) and v1["token"] != v0["token"] and v1["lam_moi"] != v0["lam_moi"]
         and v1["het_han_ve"] > dh[0] and v1["het_han"] == v0["het_han"]
         and k.api_nh.kiem_tra_token("a", v0["lam_moi"], "Xì Mi")["ly_do"] == "token_khong_hop_le",
         "Access_token quá giờ → Xì Mi tự đổi refresh_token lấy cặp vé mới rồi đọc tiếp, khách không phải làm gì; vé cũ hết dùng")
    dh[0] = goc_dh
    mc3 = MayChu(None)
    api3 = k.api_nh.__class__(mc3, k._nguon_gd)
    kn_tho = KetNoiNganHang(api3, mc3, ma_hoa=BoMaHoaVe(khoa=None))
    kn_tho.nap_mac_dinh({"tam": ("a",)})
    with mc3._sua() as d:  # giả vé cũ lưu chữ thường (bản trước khi có mã hóa)
        v = d["xi_mi"]["ket_noi"]["tam"]["a"]
        v["token"] = kn_tho.mh.mo(v["token"])
    so_doi = kn_tho.chuyen_doi_ve()
    kiem(so_doi == 1 and mc3.doc()["xi_mi"]["ket_noi"]["tam"]["a"]["token"].startswith("enc:v1:") and kn_tho.da_ket_noi("tam") == ["a"],
         "Vé cũ lưu chữ thường được mã hóa lại khi bot khởi động")
    kn_sai = KetNoiNganHang(api3, mc3, ma_hoa=BoMaHoaVe(khoa=None))  # khóa khác
    kiem(kn_sai.da_ket_noi("tam") == [] and any(e["ly_do"] == "khong_mo_duoc_ve" for e in kn_sai.lay_su_kien()),
         "Khóa sai (đổi khóa, mất tệp khóa) → không đọc được vé, bỏ kết nối và báo khách kết nối lại, không sập")
    try:
        BoMaHoaVe(khoa=None).mo("enc:v1:hong")
        hong = False
    except LoiKhoaVe:
        hong = True
    kiem(hong, "Vé bị sửa trong tệp → phát hiện (HMAC), không dùng")

    # --- 12m. xóa dữ liệu: thu hồi một ngân hàng → xóa khoản đã đánh dấu của ngân hàng đó; hết hạn → giữ 30 ngày
    g_l = k.kn.giao_dich_ho("lan", now)[0]
    x_a = g_l[(g_l.ma_nh == "a") & (g_l.loai == "ban_hang")].iloc[0]
    x_c = g_l[(g_l.ma_nh == "c") & (g_l.loai == "ban_hang")].iloc[0]
    k.kn.gan_nhan("lan", "tien_hang", ma_gd=x_a.ma_gd)
    k.kn.gan_nhan("lan", "tien_hang", ma_gd=x_c.ma_gd, ma_nh="c")
    k.kn.gan_nhan("lan", "ca_nhan", khoa_nguoi_="nguoi_x")
    n("thu hồi ngân hàng C")
    n("1")
    nh_l = k.kn.doc_nhan("lan")
    kiem(x_c.ma_gd not in nh_l["khoan"] and x_a.ma_gd in nh_l["khoan"] and "nguoi_x" in nh_l["nguoi"],
         "Thu hồi Ngân hàng C → xóa các khoản đã đánh dấu thuộc C; giữ khoản của A và nhãn “người này là người nhà” (lời chủ hộ)")
    with mc._sua() as d:  # giả quyền xem A hết hạn 180 ngày
        d["xi_mi"]["het_han_cho_xoa"].setdefault("lan", {})["a"] = dh[0]
    k.kn.don_het_han()
    giu = x_a.ma_gd in k.kn.doc_nhan("lan")["khoan"]
    dh[0] += 31 * 86400
    k.kn.don_het_han()
    kiem(giu and x_a.ma_gd not in k.kn.doc_nhan("lan")["khoan"],
         f"Quyền xem hết hạn → giữ khoản đã đánh dấu {ct.NGAY_GIU_SAU_HET_HAN} ngày chờ gia hạn, quá hạn thì xóa")
    dh[0] = 1_800_000_000.0

    # --- 12n. hủy liên kết máy Zalo cuối cùng → thu hồi mọi vé ở ngân hàng, xóa toàn bộ dữ liệu phía Xì Mi của hộ
    n("/ho lan", chat="V2")  # máy thứ hai của hộ (người nhà)
    ve_l = {nh: v["lam_moi"] for nh, v in k.kn.ket_noi("lan").items()}
    r = n("hủy liên kết", chat="V2")
    n("1", chat="V2")
    kiem("máy Zalo cuối cùng" not in r and k.kn.ket_noi("lan") and k.so.tien_mat("lan"),
         "Hủy một máy khi hộ còn máy khác → giữ nguyên kết nối và dữ liệu")
    r = n("hủy liên kết")
    r2 = n("1")
    con_ve = [nh for nh, t in ve_l.items() if k.api_nh.kiem_tra_token(nh, t, "Xì Mi")["con_hieu_luc"]]
    kiem("máy Zalo cuối cùng" in r and "xóa dữ liệu" in r2 and not k.kn.ket_noi("lan") and not con_ve and not k.so.tien_mat("lan")
         and not k.kn.doc_nhan("lan")["khoan"] and not k.kn.doc_nhan("lan")["nguoi"]
         and any(x["loai"] == "xoa_du_lieu" for x in mc.nhat_ky("lan", so=20)),
         "Hủy máy cuối → báo trước khi xác nhận; ngân hàng hủy mọi vé; xóa tiền mặt, nhãn, cài đặt; ghi nhật ký bảo mật")
    r = n("/ho lan")
    kiem("nối lại sẵn" in r and k.kn.da_ket_noi("lan") == ["a", "b"] and not k.so.tien_mat("lan"),
         "Hộ mẫu dùng chung cho giám khảo: người sau vào được nối lại kết nối mẫu (A, B), dữ liệu cũ vẫn đã xóa")

    # --- 12o. mã QR quầy chuẩn VietQR + ảnh in được
    kiem(ma_qr.crc16_ccitt("123456789") == "29B1", "CRC16-CCITT-FALSE đúng chuẩn (vector kiểm “123456789” → 29B1)")
    s = ma_qr.chuoi_vietqr("999001", "9630261101")
    d = ma_qr.doc_chuoi(s)
    kiem(ma_qr.crc_dung(s) and d["38"]["00"] == "A000000727" and d["38"]["01"] == {"00": "999001", "01": "9630261101"}
         and d["38"]["02"] == "QRIBFTTA" and d["53"] == "704" and d["58"] == "VN" and d["62"]["08"] == "TIEN HANG" and d["01"] == "11",
         "Chuỗi VietQR đúng cấu trúc EMVCo: định danh NAPAS, BIN + số phụ tiền hàng, ghi chú TIEN HANG, CRC hợp lệ")
    tm = tempfile.mkdtemp(prefix="qr_")
    kq = ma_qr.tao_ma_quay("lan", tm, k.kn.so_phu("tam") or [dict(nh="a", ten="Ngân hàng A", stk=TAI_KHOAN_NH["lan"]["a"],
                                                                     so_phu="9630261101")], "Quán bún chị Lan")
    doc_duoc = None
    try:
        import cv2
        doc_duoc = cv2.QRCodeDetector().detectAndDecode(cv2.imread(kq["anh"][0]))[0]
    except ImportError:
        pass
    kiem(kq and all(os.path.getsize(x) > 1000 for x in kq["anh"]) and os.path.exists(kq["trang_in"])
         and (doc_duoc is None or doc_duoc == list(kq["chuoi"].values())[0]),
         "Ảnh PNG + trang in A4 tạo được; quét lại ảnh ra đúng chuỗi VietQR" + ("" if doc_duoc else " (máy không có OpenCV để quét)"))

    class ZaloCoAnh(ApiZaloGia):
        def gui_anh(self, chat_id, url, chu_thich=""):
            self.da_gui.append((chat_id, f"[ảnh] {url}"))

    zq = ZaloCoAnh()
    tm2 = tempfile.mkdtemp(prefix="qrbot_")
    kq3 = KenhZalo(zq, ai=None, ghi_tep=True, thu_muc=tm2, dong_ho=lambda: now, che_do="ben_thu_ba")
    os.environ["XI_MI_URL_ANH"] = "https://xi-mi.example/qr"
    try:
        for i, c in enumerate(("/ho tam", "mã QR quầy")):
            kq3.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"q{i}", "text": c, "from": {"id": "Q", "is_bot": False}, "chat": {"id": "Q", "chat_type": "PRIVATE"}}})
    finally:
        os.environ.pop("XI_MI_URL_ANH", None)
    cuoi = [x for _, x in zq.da_gui[-3:]]
    kiem("ngay dưới đây" in cuoi[0] and cuoi[1:] == ["[ảnh] https://xi-mi.example/qr/tam_a.png", "[ảnh] https://xi-mi.example/qr/tam_b.png"]
         and os.path.exists(os.path.join(tm2, "ma_qr_quay", "tam.html")),
         "Bot: “mã QR quầy” → tạo ảnh cho từng ngân hàng đã nối; có máy chủ ảnh công khai thì gửi ảnh vào Zalo SAU tin chữ")

    # --- 12p. phiếu liên kết mới cho ban giám khảo
    import subprocess
    try:
        chu = subprocess.run(["pdftotext", os.path.join(THU_MUC, "Phieu_lien_ket_demo_BGK.pdf"), "-"], capture_output=True, text=True,
                             timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        chu = None
    if chu is not None:
        kiem("Xì Mi" in chu and "Ngân hàng Demo" not in chu and "K7M-4QP" in chu and "thuế năm nay" in chu,
             "Phiếu liên kết PDF đã theo sản phẩm mới (bot Xì Mi, 3 ngân hàng, câu thử theo vai), không còn “Ngân hàng Demo”")


def ben_thu_ba_giao_dien():
    """11g. App ngân hàng ở chế độ bên thứ ba: chọn ngân hàng; TRANG ỦY QUYỀN (khách bấm đường dẫn Xì Mi gửi → đăng nhập → đồng ý →
    ngân hàng chuyển về Xì Mi); xem, thu hồi trong màn “Ứng dụng được phép xem”."""
    import html
    import tempfile
    from urllib.parse import parse_qs, urlsplit
    from streamlit.testing.v1 import AppTest
    from hom_thu_xi_mi import _xu_ly
    from ket_noi_ngan_hang import REDIRECT_URI
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n11g. APP NGÂN HÀNG – CHẾ ĐỘ BÊN THỨ BA (chọn ngân hàng, trang ủy quyền theo luồng chuyển hướng, thu hồi)")
    tam = tempfile.mkdtemp(prefix="nh_btb_")
    cu = os.environ.get("THU_MUC_MAY_CHU_DEMO"), os.environ.get("XI_MI_CHE_DO")
    os.environ["THU_MUC_MAY_CHU_DEMO"], os.environ["XI_MI_CHE_DO"] = tam, "ben_thu_ba"
    import streamlit as st
    st.cache_resource.clear()  # mục 6b đã mở app với máy chủ ở thư mục tạm khác (máy chủ được giữ trong cache_resource)
    st.cache_data.clear()
    try:
        mc = MayChu(tam)
        zl = ApiZaloGia()
        k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc, che_do="ben_thu_ba")
        so = [0]

        def n(text):
            so[0] += 1
            dau = len(zl.da_gui)
            k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"g{so[0]}", "text": text, "from": {"id": "G", "is_bot": False}, "chat": {"id": "G", "chat_type": "PRIVATE"}}})
            return "\n".join(x for c, x in zl.da_gui[dau:] if c == "G")

        def bam(at, nhan=None, key=None):
            for b in at.button:
                if (nhan and b.label == nhan) or (key and b.key == key):
                    return b.click().run()
            raise KeyError(nhan or key)

        n("/ho lan")
        n("thu hồi ngân hàng A")
        n("1")
        url = re.findall(r"https?://\S+", n("kết nối ngân hàng A"))[-1]
        q = {a: b[0] for a, b in parse_qs(urlsplit(url).query).items()}
        at = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180)
        at.query_params["gd"] = "may_tinh"  # trang web (máy tính): đăng nhập chọn ngân hàng; giao diện điện thoại = điện thoại giả lập
        at.run()
        md = lambda: " ".join(m.value for m in at.markdown)  # noqa: E731
        kiem(not at.exception and at.radio(key="dn_nh").options == ["Ngân hàng A", "Ngân hàng B", "Ngân hàng C"],
             "Màn đăng nhập có chọn ngân hàng (A, B, C)", at.exception and at.exception[0].message)
        at.radio(key="dn_nh").set_value("b").run()
        at.text_input(key="dn_sdt").set_value("0900000003")
        at.text_input[1].set_value("Demo@2026")
        at = bam(at, "Đăng nhập")
        kiem(any("chưa mở tài khoản ở Ngân hàng B" in e.value for e in at.error), "Cô Hoa đăng nhập B → báo chưa có tài khoản ở đó")
        # đường dẫn bị sửa địa chỉ chuyển về → trang ngân hàng từ chối, không hiện ô đăng nhập
        at = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180)
        for a_, b_ in dict(q, redirect_uri="https://ke-gian.example/hung-ma").items():
            at.query_params[a_] = b_
        at.run()
        kiem(not at.exception and any("Yêu cầu không hợp lệ" in e.value for e in at.error) and not at.text_input,
             "Đường dẫn bị sửa địa chỉ chuyển về → trang ngân hàng báo không hợp lệ, không cho đăng nhập")
        # khách bấm đường dẫn thật
        at = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180)
        for a_, b_ in q.items():
            at.query_params[a_] = b_
        at.run()
        kiem(not at.exception and "Xì Mi muốn xem dữ liệu tài khoản của bạn" in md() and "Ngân hàng A" in md()
             and "Không chuyển tiền, không thanh toán" in md() and "180 ngày" in md() and "localhost:8503" in md()
             and "Đăng nhập Ngân hàng A để tiếp tục" in md(),
             "Bấm đường dẫn (không mở điện thoại giả lập) → trang ủy quyền trên web của Ngân hàng A: ai xin, xin xem gì, KHÔNG được làm "
             "gì, bao lâu, chuyển về đâu; đăng nhập ngay trên trang ngân hàng", at.exception and at.exception[0].message)
        at.text_input(key="uq_sdt").set_value("0900000001")
        at.text_input(key="uq_mk").set_value("sai")
        at = bam(at, "Đăng nhập")
        kiem(any("chưa đúng" in e.value for e in at.error) and lich_rong(k, zl), "Sai mật khẩu → không qua bước đồng ý, bot không báo gì")
        at.text_input(key="uq_mk").set_value("Demo@2026")
        at = bam(at, "Đăng nhập")
        kiem(not at.exception and "NGUYEN THI LAN" in md() and "•••1101" in md(),
             "Đăng nhập đúng → màn xác nhận: đang đăng nhập ai, tài khoản nào được xem")
        at = bam(at, "Đồng ý")
        meta = re.search(r'http-equiv="refresh" content="1;url=([^"]+)"', md())
        dich = html.unescape(meta.group(1)) if meta else ""
        kiem(any("Đã đồng ý cho Xì Mi xem" in x.value for x in at.success) and "Đang chuyển bạn về Xì Mi" in md()
             and dich.startswith(REDIRECT_URI + "?code=") and f"state={q['state']}" in dich
             and not at.query_params.get("response_type") and lich_rong(k, zl),
             "Bấm Đồng ý → trang ngân hàng bảo trình duyệt mở hòm thư của Xì Mi (đúng địa chỉ đã đăng ký, kèm mã + state); bỏ tham "
             "số khỏi địa chỉ trang; bot chưa báo gì vì thư chưa tới")
        u_ = urlsplit(dich)
        ma_ht, trang_ht = _xu_ly(k.kn.kho, u_.path + "?" + u_.query)  # trình duyệt mở địa chỉ đó
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        kiem(ma_ht == 200 and "quay lại Zalo" in trang_ht.decode("utf-8")
             and any("Đã kết nối **Ngân hàng A**" in x for _, x in zl.da_gui[dau:]),
             "Trình duyệt tới hòm thư → trang “quay lại Zalo” → bot Zalo báo đã kết nối")
        at = bam(at, "Về trang đăng nhập Ngân hàng A")
        at.radio(key="nh_gd").set_value("may_tinh").run()
        at.radio(key="dn_nh").set_value("a").run()
        at.text_input(key="dn_sdt").set_value("0900000001")
        at.text_input[1].set_value("Demo@2026")
        at = bam(at, "Đăng nhập")
        at = bam(at, key="nut_ung_dung_tc")
        n("sáng giờ bán được nhiêu")
        at.run()
        kiem("Xì Mi đọc danh sách tài khoản, lịch sử giao dịch" in md() and "Đang được phép xem (1)" in md(),
             "App hiện ứng dụng đang được phép xem, hạn, và nhật ký mỗi lần Xì Mi đọc")
        at = bam(at, "Thu hồi")
        at = next(b for b in at.button if b.key and b.key.startswith("thu_hoi_that")).click().run()
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        kiem(any("thu hồi" in x for _, x in zl.da_gui[dau:]) and k.kn.da_ket_noi("lan") == ["b"],
             "Thu hồi trong app → bot tự báo và bỏ C")
        hong = []
        for key in ("nav_trang_chu", "nav_lich_su", "nav_tai_khoan"):
            at = bam(at, key=key)
            if at.exception:
                hong.append(key)
        kiem(not hong, "App Ngân hàng A (bên thứ ba): trang chủ, lịch sử, tài khoản mở được", hong)
        # giao diện máy tính: cùng màn hình, cùng nút, chỉ đổi cách bày
        at.radio(key="nh_gd").set_value("may_tinh").run()
        hong = []
        for key in ("nav_trang_chu", "nav_lich_su", "nav_ung_dung", "nav_tai_khoan"):
            at = bam(at, key=key)
            if at.exception:
                hong.append(key)
        kiem(not hong and "Ngân hàng điện tử" in md() and at.query_params.get("gd") in ("may_tinh", ["may_tinh"]),
             "Chuyển sang giao diện máy tính: vẫn đăng nhập, mọi màn mở được, nhớ lựa chọn trong địa chỉ trang", hong)
        at = bam(at, key="nut_dang_xuat")
        kiem(not at.exception and "trên máy tính" in md() and at.radio(key="dn_nh").options == ["Ngân hàng A", "Ngân hàng B", "Ngân hàng C"],
             "Màn đăng nhập giao diện máy tính: khối giới thiệu bên trái, form đăng nhập bên phải")
        at.radio(key="nh_gd").set_value("dien_thoai").run()
        kiem(not at.exception and "Ngân hàng điện tử" not in md(), "Chuyển lại giao diện điện thoại được")
    finally:
        for khoa, gt in zip(("THU_MUC_MAY_CHU_DEMO", "XI_MI_CHE_DO"), cu):
            if gt is None:
                os.environ.pop(khoa, None)
            else:
                os.environ[khoa] = gt


def ba_kieu_dong_y():
    """16. Mỗi ngân hàng một kiểu đồng ý (A chuyển hướng / mở app, B duyệt trên app, C mã qua tin nhắn) và bỏ bước liên kết
    bằng mã: máy Zalo mới chọn một ngân hàng, đồng ý xong là Xì Mi nhận ra hộ từ tên chủ tài khoản ngân hàng trả về."""
    import tempfile
    from datetime import datetime as dt
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    from open_api_gia_lap import KIEU_DONG_Y, SO_LAN_SAI_OTP, LoiApi, OpenApiGiaLap
    print("\n16. BA KIỂU ĐỒNG Ý CHO 3 NGÂN HÀNG + BỎ LIÊN KẾT BẰNG MÃ (chọn ngân hàng, nhận ra hộ từ tên chủ tài khoản)")
    kiem(KIEU_DONG_Y == {"a": "chuyen_huong", "b": "tren_app", "c": "otp"}, "A chuyển hướng (mở app), B duyệt trên app, C mã qua tin nhắn")
    dh = [1_800_000_000.0]
    mc = MayChu(tempfile.mkdtemp(prefix="kieu_"))
    api = OpenApiGiaLap(mc, lambda den: None, dong_ho_epoch=lambda: dh[0])

    def loi(f, *a, **k):
        try:
            f(*a, **k)
            return None
        except LoiApi as e:
            return e

    # ---- C: mã OTP qua tin nhắn
    r = api.yeu_cau_otp("c", "xi-mi", "8860 010 001")
    sms = mc.dien_thoai("0900000001")["tin_nhan"][-1]
    kiem("ma_otp" not in str(r) and r["sdt_che"] == "0900***001" and sms["tu"] == "NganHangC" and "XI MI XEM" in sms["noi_dung"]
         and sms["ma_otp"] in sms["noi_dung"] and "KHONG chuyen tien" in sms["noi_dung"],
         "C: ngân hàng nhắn mã tới số chủ tài khoản đăng ký (Xì Mi chỉ nhận số che bớt, không nhận mã); tin ghi rõ “XI MI XEM”, "
         "không chuyển tiền", sms["noi_dung"])
    tb = mc.dien_thoai("0900000001")["thong_bao"][-1]
    kiem(tb["app"] == "tin_nhan" and tb["mo"]["app"] == "tin_nhan", "C: điện thoại giả lập có thông báo của app Tin nhắn")
    kiem(getattr(loi(api.yeu_cau_otp, "c", "xi-mi", "9999999999"), "ma", "") == "khong_tim_thay_tk"
         and getattr(loi(api.yeu_cau_otp, "c", "app-la", "8860010001"), "ma", "") == "chua_ky_hop_dong",
         "C: số tài khoản không có → báo không có; ứng dụng chưa ký hợp đồng → từ chối")
    e = loi(api.xac_nhan_otp, "c", r["ma_yeu_cau"], "000000" if sms["ma_otp"] != "000000" else "111111", "xi-mi")
    kiem(e and e.ma == "otp_sai" and e.con_lai == SO_LAN_SAI_OTP - 1, "C: sai mã → báo còn bao nhiêu lần thử")
    ve = api.xac_nhan_otp("c", r["ma_yeu_cau"], sms["ma_otp"], "xi-mi")
    kiem(api.ds_tai_khoan("c", ve["access_token"])[0]["ten_chu_tk"] == "NGUYEN THI LAN"
         and getattr(loi(api.xac_nhan_otp, "c", r["ma_yeu_cau"], sms["ma_otp"], "xi-mi"), "ma", "") == "otp_da_dung",
         "C: đúng mã → cấp vé, đọc được tài khoản; mã dùng lần hai bị từ chối")
    dy = next(x for x in api.ds_dong_y_cua_khach("c", "0900000001") if x["ma_dong_y"] == ve["ma_dong_y"])
    kiem(dy["cach"] == "otp" and dy["het_han"] - dy["luc_duyet"] == 180 * 86400, "C: ngân hàng ghi sự đồng ý kiểu OTP, 180 ngày")
    r1 = api.yeu_cau_otp("c", "xi-mi", "8860010001")
    ma1 = mc.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
    r2 = api.yeu_cau_otp("c", "xi-mi", "8860010001")
    kiem(getattr(loi(api.xac_nhan_otp, "c", r1["ma_yeu_cau"], ma1, "xi-mi"), "ma", "") == "ma_da_thay",
         "C: xin mã mới → mã cũ hết hiệu lực")
    sai = [loi(api.xac_nhan_otp, "c", r2["ma_yeu_cau"], "12345" + str(i), "xi-mi") for i in range(SO_LAN_SAI_OTP)]
    kiem(sai[-1].ma == "otp_khoa" and getattr(loi(api.xac_nhan_otp, "c", r2["ma_yeu_cau"],
                                                  mc.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"], "xi-mi"), "ma", "") == "otp_khoa",
         f"C: sai {SO_LAN_SAI_OTP} lần → hủy yêu cầu, mã đúng cũng không dùng được nữa")
    r3 = api.yeu_cau_otp("c", "xi-mi", "8860010001")
    ma3 = mc.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
    dh[0] += 301
    kiem(getattr(loi(api.xac_nhan_otp, "c", r3["ma_yeu_cau"], ma3, "xi-mi"), "ma", "") == "otp_het_han", "C: quá 5 phút → mã hết hạn")
    # ---- B: duyệt trên app (số khớp)
    a = api.yeu_cau_tren_app("b", "xi-mi", "0900 000 001")
    ds = api.ds_yeu_cau_cho_duyet("b", "0900000001")
    tb = mc.dien_thoai("0900000001")["thong_bao"][-1]
    kiem(len(ds) == 1 and "so_khop" not in ds[0] and a["so_khop"] in ds[0]["lua_chon"] and len(set(ds[0]["lua_chon"])) == 3
         and tb["app"] == "b" and tb["mo"] == dict(app="b", man="duyet", yc=a["ma_yeu_cau"]),
         "B: app B có thông báo + yêu cầu chờ duyệt với 3 số; app không biết số nào đúng (số khớp chỉ Xì Mi hiện trên Zalo)")
    kiem(api.kiem_tra_yeu_cau_tren_app("b", a["ma_yeu_cau"], "xi-mi") == {"trang_thai": "cho"}, "B: chưa duyệt → Xì Mi hỏi thì 'cho'")
    kiem(getattr(loi(api.yeu_cau_tren_app, "c", "xi-mi", "0900000002"), "ma", "") == "khong_co_tai_khoan",
         "B: số chưa có tài khoản ở ngân hàng đó → báo chưa đăng ký app")
    # A: một đường dẫn chỉ đồng ý / từ chối được một lần (dù khách mở ở app hay trang web)
    from ket_noi_ngan_hang import tham_so_uy_quyen
    from open_api_gia_lap import ma_thach_thuc
    ts_ = tham_so_uy_quyen("state-mot-lan-000001", ma_thach_thuc("v" * 50))
    api.uy_quyen("a", ts_, "0900000001", True)
    kiem(getattr(loi(api.uy_quyen, "a", ts_, "0900000001", True), "ma", "") == "da_xu_ly"
         and getattr(loi(api.kiem_yeu_cau_uy_quyen, "a", ts_), "ma", "") == "da_xu_ly",
         "A: cùng một đường dẫn đã đồng ý → lần hai (ở app hay web) báo “đã xử lý”, không sinh sự đồng ý thừa")
    sai_so = next(x for x in ds[0]["lua_chon"] if x != a["so_khop"])
    kiem(getattr(loi(api.duyet_tren_app, "b", a["ma_yeu_cau"], "0900000001", True, sai_so), "ma", "") == "sai_so_khop"
         and api.kiem_tra_yeu_cau_tren_app("b", a["ma_yeu_cau"], "xi-mi")["trang_thai"] == "huy_sai_so",
         "B: chọn sai số → ngân hàng hủy yêu cầu (chống bấm nhầm yêu cầu của kẻ gian)")
    a2 = api.yeu_cau_tren_app("b", "xi-mi", "0900000001")
    kiem(getattr(loi(api.duyet_tren_app, "b", a2["ma_yeu_cau"], "0900000002", True, a2["so_khop"]), "ma", "") == "yeu_cau_khong_hop_le",
         "B: tài khoản khác đăng nhập app không duyệt được yêu cầu của người này")
    api.duyet_tren_app("b", a2["ma_yeu_cau"], "0900000001", True, a2["so_khop"])
    k2 = api.kiem_tra_yeu_cau_tren_app("b", a2["ma_yeu_cau"], "xi-mi")
    kiem(k2["trang_thai"] == "da_duyet" and api.ds_tai_khoan("b", k2["access_token"])[0]["ten_chu_tk"] == "NGUYEN THI LAN"
         and getattr(loi(api.kiem_tra_yeu_cau_tren_app, "b", a2["ma_yeu_cau"], "xi-mi"), "ma", "") == "da_lay_ve",
         "B: duyệt đúng số → Xì Mi hỏi lần sau nhận vé (chỉ một lần)")
    a3 = api.yeu_cau_tren_app("b", "xi-mi", "0900000001")
    api.duyet_tren_app("b", a3["ma_yeu_cau"], "0900000001", False)
    a4 = api.yeu_cau_tren_app("b", "xi-mi", "0900000001")
    dh[0] += 301
    kiem(api.kiem_tra_yeu_cau_tren_app("b", a3["ma_yeu_cau"], "xi-mi")["trang_thai"] == "tu_choi"
         and api.kiem_tra_yeu_cau_tren_app("b", a4["ma_yeu_cau"], "xi-mi")["trang_thai"] == "het_han",
         "B: khách bấm Từ chối → 'tu_choi'; quá 5 phút chưa duyệt → 'het_han'")
    a5 = api.yeu_cau_tren_app("b", "xi-mi", "0900000001")
    api.duyet_tren_app("b", a5["ma_yeu_cau"], "0900000001", True, a5["so_khop"])
    dh[0] += 301
    kiem(api.kiem_tra_yeu_cau_tren_app("b", a5["ma_yeu_cau"], "xi-mi")["trang_thai"] == "khong_hoan_tat",
         "B: khách duyệt mà ứng dụng không nhận vé trong 5 phút → sự đồng ý không hoàn tất")

    # ---- bot Zalo: máy mới không liên kết bằng mã nữa
    zl = ApiZaloGia()
    mc2 = MayChu(tempfile.mkdtemp(prefix="kieu_bot_"))
    k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc2, dong_ho=lambda: dt(2026, 12, 28, 10, 0), che_do="ben_thu_ba")
    so = [0]

    def n(cid, text):
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
            "message_id": f"kd{so[0]}", "text": text, "from": {"id": cid, "is_bot": False}, "chat": {"id": cid, "chat_type": "PRIVATE"}}})
        return "\n".join(x for c, x in zl.da_gui[dau:] if c == cid)

    def lich(cid):
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        return "\n".join(x for c, x in zl.da_gui[dau:] if c == cid)

    r = n("M1", "xin chào")
    kiem("1 – Ngân hàng A" in r and "2 – Ngân hàng B" in r and "3 – Ngân hàng C" in r and "Bước 1/2" not in r
         and "mã liên kết" not in r.split("Giám khảo")[0],
         "Máy mới: chào + chọn 1 trong 3 ngân hàng để cho xem (không còn bước số điện thoại + mã liên kết)", r[-400:])
    r = n("M1", "sáng giờ bán được nhiêu")
    kiem("xem một ngân hàng" in r and "Sáng nay" not in r, "Chưa cho xem ngân hàng nào mà hỏi số liệu → nhắc chọn ngân hàng, chưa trả số")
    r = n("M1", "3")
    kiem("số tài khoản" in r and "Ngân hàng C" in r, "Chọn 3 → hỏi số tài khoản ở Ngân hàng C", r[:200])
    r = n("M1", "1234 5678 99")
    kiem("không có tài khoản số" in r, "Số tài khoản không có ở Ngân hàng C → báo, cho nhắn lại", r[:160])
    r = n("M1", "8860 010 001")
    kiem("mã 6 số" in r and "0900•••001" in r and "XI MI XEM" in r and "OTP" not in r,
         "Số tài khoản đúng → báo ngân hàng vừa nhắn mã tới số đăng ký (che bớt); không dùng chữ “OTP” (Zalo có thể chặn)", r[:260])
    ma = mc2.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
    r = n("M1", "mã là " + ("000000" if ma != "000000" else "111111"))
    kiem("chưa đúng" in r and "còn 4 lần" in r and k.phien["M1"]["ho"] is None, "Sai mã → còn 4 lần, máy vẫn chưa liên kết", r[:150])
    r = n("M1", f"{ma[:3]} {ma[3:]}")
    kiem(k.phien["M1"]["ho"] == "lan" and "Đã kết nối **Ngân hàng C**" in r and "NGUYEN T••• L••" in r and "Chào chị Lan" in r
         and mc2.ho_cua("M1") == "lan" and "c" in k.kn.da_ket_noi("lan"),
         "Đúng mã → nối Ngân hàng C, Xì Mi nhận ra chị Lan từ tên chủ tài khoản, gắn Zalo này với hộ, chào như lần đầu", r[:300])
    r = n("M1", "sáng giờ bán được nhiêu")
    kiem("chưa nghe rõ" not in r and "Ngân hàng" not in r[:20], "Liên kết xong hỏi được ngay", r[:120])
    # /moi: như khách mới thật – thu hồi mọi kết nối của hộ, dọn hộp tin điện thoại
    r = n("M1", "/moi")
    kiem(k.phien["M1"]["ho"] is None and k.kn.da_ket_noi("lan") == [] and mc2.dien_thoai("0900000001")["tin_nhan"] == []
         and "3 – Ngân hàng C" in r, "/moi → máy về như lần đầu, hộ chưa cho xem ngân hàng nào, điện thoại không còn tin cũ")
    # B: duyệt trên app
    r = n("M1", "2")
    kiem("số điện thoại" in r and "app Ngân hàng B" in r, "Chọn 2 → hỏi số điện thoại đăng ký app Ngân hàng B")
    r = n("M1", "0900 000 002")
    so_k = re.search(r"Số khớp: \*\*(\d+)\*\*", r)
    kiem(so_k and "chọn đúng số" in r and "mã PIN" in r and "Từ chối" in r,
         "Gửi số điện thoại → Xì Mi gửi yêu cầu sang app B, hiện SỐ KHỚP để chọn trong app, dặn nhập PIN trong app", r[:300])
    kiem(lich_rong(k, zl), "Chưa duyệt → lịch nền không báo gì")
    r = n("M1", "ok")
    kiem("đang chờ Ngân hàng B" in r and so_k.group(1) in r, "Đang chờ mà nhắn linh tinh → nhắc đang chờ duyệt, nhắc lại số khớp", r[:200])
    ycb = k.kn.api.ds_yeu_cau_cho_duyet("b", "0900000002")[0]
    sai_so = next(x for x in ycb["lua_chon"] if x != int(so_k.group(1)))
    try:
        k.kn.api.duyet_tren_app("b", ycb["ma_yeu_cau"], "0900000002", True, sai_so)
    except LoiApi:
        pass
    r = lich("M1")
    kiem("số khác" in r and "hủy yêu cầu" in r and "2 – Ngân hàng B" in r, "Chọn sai số trong app → bot báo đã hủy cho an toàn, mời làm lại", r[:300])
    r = n("M1", "2")
    r = n("M1", "0900000002")
    so_k = int(re.search(r"Số khớp: \*\*(\d+)\*\*", r).group(1))
    ycb = k.kn.api.ds_yeu_cau_cho_duyet("b", "0900000002")[0]
    k.kn.api.duyet_tren_app("b", ycb["ma_yeu_cau"], "0900000002", True, so_k)
    r = lich("M1")
    kiem(k.phien["M1"]["ho"] == "tam" and "Đã kết nối **Ngân hàng B**" in r and "TRAN V••• T••" in r and "Chào anh Tâm" in r,
         "Duyệt đúng số trong app B → lịch nền nhận vé, Xì Mi nhận ra anh Tâm, gắn Zalo, chào", r[:300])
    # A: chuyển hướng, máy chưa biết hộ
    n("M2", "hi")
    r = n("M2", "1")
    kiem("app Ngân hàng A" in r and "180 ngày" in r and re.search(r"https?://\S+state=", r), "Chọn 1 → gửi đường dẫn mở app / trang Ngân hàng A")
    bam_duong_dan(k, r, sdt="0900000003")
    r = lich("M2")
    kiem(k.phien["M2"]["ho"] == "hoa" and "Đã kết nối **Ngân hàng A**" in r and "Chào cô Hoa" in r,
         "Đồng ý ở Ngân hàng A → Xì Mi nhận ra cô Hoa từ tên chủ tài khoản ngân hàng trả về", r[:200])
    n("M3", "hello")
    r = n("M3", "1")
    bam_duong_dan(k, r, sdt="0900000001", dong_y=False)
    r = lich("M3")
    kiem("từ chối" in r and "1 – Ngân hàng A" in r and k.phien["M3"]["ho"] is None, "Từ chối ở trang ngân hàng → máy vẫn chưa liên kết, mời chọn lại")
    # máy đã liên kết: kết nối thêm C bằng mã; người khác đồng ý → hủy
    r = n("M2", "kết nối ngân hàng C")
    kiem("đã kết nối rồi" in r, "Cô Hoa đã có C (kết nối mẫu) → báo đã kết nối", r[:120])
    r = n("M1", "kết nối ngân hàng C")
    kiem("Ngân hàng C xác nhận bằng **mã gửi qua tin nhắn**" in r, "Anh Tâm (không có tài khoản C): vẫn hỏi số tài khoản", r[:150])
    r = n("M1", "8860010001")  # nhầm tài khoản của chị Lan
    ma = mc2.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
    r = n("M1", "khoản 150 ngàn vô chưa")
    kiem("mã 6 số" not in r, "Đang chờ mã mà hỏi câu khác → vẫn trả lời câu đó (máy đã liên kết)", r[:120])
    r = n("M1", ma)
    kiem("không đứng tên chủ hộ" in r and "c" not in k.kn.da_ket_noi("tam"),
         "Mã của tài khoản người khác (chị Lan) → tên chủ tài khoản không trùng chủ hộ → hủy quyền ngay", r[:200])
    # đường cũ vẫn chạy (giám khảo cầm phiếu): mã phiếu, số điện thoại + mã
    n("P1", "chào")
    r = n("P1", "K7M-4QP")
    kiem(k.phien["P1"]["ho"] == "lan" and "Đã liên kết" in r, "Mã trên phiếu giám khảo → vào thẳng hộ mẫu")
    n("P2", "chào")
    r = n("P2", "0900000003 H5W8NC")
    kiem(k.phien["P2"]["ho"] == "hoa", "Số điện thoại + mã liên kết (đường cũ) vẫn dùng được")
    # hai luồng nền (lượt quét lời nhắc + luồng hỏi kết quả nhanh) cùng hỏi ngân hàng một yêu cầu đã duyệt → báo đúng một lần
    import threading
    ycx = k.kn.bat_dau_app("tam", "b", "0900000002", "X9")
    k.kn.api.duyet_tren_app("b", ycx["ma_yeu_cau"], "0900000002", True, ycx["so_khop"])
    ra = []
    luong = [threading.Thread(target=lambda: ra.extend(k.kn.kiem_tra_cho())) for _ in range(3)]
    for t_ in luong:
        t_.start()
    for t_ in luong:
        t_.join()
    kq_x = [e["ket_qua"] for e in ra if e.get("chat_id") == "X9"]
    kiem(kq_x == ["da_gia_han"], "Nhiều luồng cùng hỏi kết quả một yêu cầu → nhận vé một lần, báo một lần, không báo lỗi giả", kq_x)
    r = n("M3", "2")
    r = n("M3", "/batdau")
    kiem(not k.kn.dang_cho() or all(v.get("chat_id") != "M3" for v in k.kn.dang_cho().values()),
         "/batdau → bỏ yêu cầu kết nối đang dở của máy")

    # ---- chọn NHIỀU ngân hàng một lúc ("1 và 2"): kết nối lần lượt (Hùng test 25/12: bot trả lời "chưa cho em xem ngân hàng nào")
    from kenh_zalo import chon_nhieu_nh
    mau = {"1 va 2": ["a", "b"], "1,3": ["a", "c"], "2 1": ["b", "a"], "a va c": ["a", "c"], "ngan hang b, c": ["b", "c"],
           "ket noi ngan hang a va b": ["a", "b"], "ca 3": ["a", "b", "c"], "tat ca": ["a", "b", "c"], "1": None, "1 va 4": None,
           "0900 000 001": None, "8860 010 001": None, "123456": None, "ban duoc bao nhieu": None}
    sai_mau = {x: chon_nhieu_nh(x) for x in mau if chon_nhieu_nh(x) != mau[x]}
    kiem(not sai_mau, "Hiểu tin chọn nhiều ngân hàng (“1 và 2”, “a và c”, “cả 3”, “tất cả”); số điện thoại, số tài khoản, mã 6 số "
                      "không bị hiểu nhầm", sai_mau)
    n("Q1", "chào")
    n("Q1", "K7M-4QP")
    n("Q1", "/moi")  # chị Lan chưa cho xem ngân hàng nào
    r = n("Q1", "chào")
    kiem("1 và 2" in r, "Menu chọn ngân hàng có gợi ý chọn nhiều (“1 và 2”)", r[-300:])
    r = n("Q1", "1 và 3")
    kiem("lần lượt" in r and "**Ngân hàng A** trước" in r and "**Ngân hàng C**" in r and re.search(r"https?://\S+state=", r)
         and k.phien["Q1"]["hang_nh"] == {"dang": "a", "con": ["c"]},
         "Máy mới nhắn “1 và 3” → nói sẽ làm lần lượt, gửi đường dẫn Ngân hàng A trước, C xếp hàng sau", r[:400])
    bam_duong_dan(k, r, sdt="0900000001")
    r = lich("Q1")
    kiem(k.phien["Q1"]["ho"] == "lan" and "Đã kết nối **Ngân hàng A**" in r and "Xong **Ngân hàng A**" in r
         and "Giờ tới **Ngân hàng C**" in r and "số tài khoản" in r and k.phien["Q1"]["kn"]["nh"] == "c",
         "Đồng ý ở A → bot nhận ra chị Lan, rồi tự chuyển sang Ngân hàng C (hỏi số tài khoản), không cần chọn lại", r[-500:])
    n("Q1", "8860 010 001")
    r = n("Q1", mc2.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"])
    kiem("Đã kết nối **Ngân hàng C**" in r and sorted(k.kn.da_ket_noi("lan")) == ["a", "c"] and not k.phien["Q1"]["hang_nh"],
         "Nhắn đúng mã C → nối xong cả A và C, hàng đợi trống", r[:200])
    r = n("Q1", "kết nối ngân hàng")
    kiem("1 và 2" in r and "(đã kết nối)" in r, "Máy đã liên kết: menu kết nối cũng có gợi ý chọn nhiều", r[-250:])
    r = n("Q1", "4")
    kiem("từ **1** tới **3**" in r and k.phien["Q1"]["cho_nh"], "Nhắn số không có trong menu → nhắc nhắn 1–3, vẫn chờ chọn", r[:150])
    r = n("Q1", "1 và 2")
    kiem("**Ngân hàng A** đã kết nối rồi nên em bỏ qua" in r and "số điện thoại" in r and k.phien["Q1"]["kn"]["nh"] == "b"
         and not k.phien["Q1"]["hang_nh"], "“1 và 2” khi A đã nối → bỏ qua A, làm luôn B", r[:300])
    n("Q1", "/batdau")
    r = n("Q1", "kết nối ngân hàng A và C")
    kiem("**Ngân hàng A** đã kết nối rồi nên em bỏ qua" in r and "số tài khoản" in r and k.phien["Q1"]["kn"]["nh"] == "c",
         "“kết nối ngân hàng A và C” (sau /batdau chị Lan có A, B) → bỏ qua A, làm C", r[:300])
    n("Q2", "chào")
    r = n("Q2", "cả 3")
    bam_duong_dan(k, r, sdt="0900000003", dong_y=False)
    r = lich("Q2")
    kiem("từ chối" in r and "Còn **Ngân hàng B** và **Ngân hàng C** chưa kết nối" in r and "**2** hoặc **3**" in r
         and not k.phien["Q2"]["hang_nh"] and k.phien["Q2"]["kn"] is None,
         "Chọn cả 3 mà từ chối ở A → dừng, nói B và C chưa kết nối, cách làm tiếp; không tự nhảy sang ngân hàng khác", r[-300:])


def sao_ke_tep():
    """17. File sao kê chủ hộ gửi qua Zalo (Hùng test 25/12: gửi file Excel → bot không đọc). Zalo gửi sự kiện message.file.received
    kèm file_url. Ngân hàng chưa nối → đọc, phân loại, hỏi xác nhận, ghi như một tài khoản; ngân hàng đang nối → đối soát."""
    import tempfile
    from datetime import datetime as dt, timedelta as td
    import sao_ke as sk
    import so_lieu_ngan_hang as sl
    import thue_ho as th
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    from open_api_gia_lap import TAI_KHOAN_NH, tach_theo_ngan_hang
    print("\n17. FILE SAO KÊ QUA ZALO (Excel / CSV): ghi ngân hàng chưa nối, đối soát ngân hàng đang nối")
    # ---- bộ đọc file: nhiều kiểu file / kiểu cột
    ds = [dict(thoi_gian=dt(2026, 12, 1, 7, 34), so_tien=50_000, noi_dung="TIEN HANG", ten_doi_ung="LE THI HOA", nh_doi_ung="Ngân hàng B", ma_gd="D1"),
          dict(thoi_gian=dt(2026, 12, 3, 10, 15), so_tien=1_500_000, noi_dung="CK, RUT TIEN TU VI MOMO",
               ten_doi_ung="CTCP DICH VU DI DONG TRUC TUYEN", nh_doi_ung="", ma_gd="D2"),
          dict(thoi_gian=dt(2026, 12, 5, 14, 0), so_tien=-1_800_000, noi_dung="Tra tien rau", ten_doi_ung="LE THI SAU", nh_doi_ung="", ma_gd="D3"),
          dict(thoi_gian=dt(2026, 12, 7, 15, 30), so_tien=2_000_000, noi_dung="NGUYEN THI LAN chuyen tien", ten_doi_ung="NGUYEN THI LAN",
               nh_doi_ung="Ngân hàng A", ma_gd="D4"),
          dict(thoi_gian=dt(2026, 12, 8, 11, 0), so_tien=850_000, noi_dung="SHOPEE THANH TOAN DOANH THU", ten_doi_ung="CONG TY TNHH SHOPEE",
               nh_doi_ung="", ma_gd="D5"),
          dict(thoi_gian=dt(2026, 12, 10, 16, 20), so_tien=3_000_000, noi_dung="NOP TIEN MAT", ten_doi_ung="NGUYEN THI LAN", nh_doi_ung="", ma_gd="D6"),
          dict(thoi_gian=dt(2026, 12, 17, 10, 42), so_tien=45_000, noi_dung="HOAN TIEN GIAO DICH LOI", ten_doi_ung="NGAN HANG D", nh_doi_ung="",
               ma_gd="D7"),
          dict(thoi_gian=dt(2026, 12, 20, 21, 0), so_tien=3_000_000, noi_dung="ME GUI TIEN TET", ten_doi_ung="TRAN THI MAI", nh_doi_ung="",
               ma_gd="D8"),
          dict(thoi_gian=dt(2026, 12, 21, 7, 5), so_tien=60_000, noi_dung="ck tien bun", ten_doi_ung="VO VAN TAI", nh_doi_ung="", ma_gd="D9")]
    x_d = sk.tao_xlsx("Ngân hàng D (giả lập)", "NGUYEN THI LAN", "0701 2345 6789", ds)
    r = sk.doc_sao_ke(x_d, "Sao_ke.xlsx")
    kiem(r["ngan_hang"] == "Ngân hàng D" and r["chu_tk"] == "NGUYEN THI LAN" and r["so_tk"] == "070123456789" and len(r["giao_dich"]) == 9
         and sum(x["so_tien"] for x in r["giao_dich"]) == sum(x["so_tien"] for x in ds) and r["giao_dich"][0]["thoi_gian"] == dt(2026, 12, 1, 7, 34),
         "Đọc file Excel (.xlsx, không cần thư viện): tên ngân hàng, chủ TK, số TK, ngày giờ, ghi nợ / ghi có đúng từng đồng",
         (r["ngan_hang"], r["chu_tk"], r["so_tk"], len(r["giao_dich"])))
    csv_ = ("Chủ tài khoản: NGUYEN THI LAN\nSố tài khoản: 0701234567\n\nNgày;Giờ;Nội dung;Số tiền;Loại\n"
            "01/12/2026;07:34;TIEN HANG;50.000;C\n05/12/2026;14:00;Tra rau;1.800.000;D\n").encode("utf-8-sig")
    r2 = sk.doc_sao_ke(csv_, "Sao_ke_Ngan_hang_E.csv")
    kiem([x["so_tien"] for x in r2["giao_dich"]] == [50_000, -1_800_000] and r2["giao_dich"][0]["thoi_gian"] == dt(2026, 12, 1, 7, 34)
         and r2["ngan_hang"] == "Ngân hàng E" and r2["chu_tk"] == "NGUYEN THI LAN",
         "Đọc CSV kiểu khác: ngày + giờ tách cột, một cột số tiền + cột C/D, tên ngân hàng lấy từ tên file", r2["giao_dich"])
    html_ = ("<html><body><p>NGÂN HÀNG TMCP Á CHÂU</p><table><tr><td>Tên tài khoản</td><td>NGUYEN THI LAN</td></tr></table><table>"
             "<tr><th>Ngày giao dịch</th><th>Diễn giải</th><th>Ghi nợ</th><th>Ghi có</th><th>Số dư</th></tr>"
             "<tr><td>21/12/2026 09:30:00</td><td>TIEN HANG</td><td></td><td>1,234,000</td><td>5,000,000</td></tr></table></body></html>").encode()
    r3 = sk.doc_sao_ke(html_, "Sao_ke.xls")
    kiem(r3["giao_dich"][0]["so_tien"] == 1_234_000 and r3["ngan_hang"].startswith("Ngân hàng TMCP"),
         "Đọc file “.xls” xuất dạng bảng HTML (nhiều ngân hàng làm vậy), số kiểu 1,234,000", (r3["ngan_hang"], r3["giao_dich"]))
    loi = []
    for b_, ten_ in ((b"%PDF-1.4 ...", "a.pdf"), (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 50, "a.xls"), (b"xin chao", "a.csv")):
        try:
            sk.doc_sao_ke(b_, ten_)
        except sk.LoiSaoKe as e:
            loi.append(str(e))
    kiem(len(loi) == 3 and "PDF" in loi[0] and ".xlsx" in loi[1] and "bảng giao dịch" in loi[2],
         "PDF, Excel đời cũ (.xls nhị phân), file không có bảng → báo khách cách lấy đúng file (không lỗi kỹ thuật)", loi)
    kiem(sk.doc_so("(200.000)") == -200_000 and sk.doc_so("1,234,567.00") == 1_234_567 and sk.doc_so("+50.000 VND") == 50_000,
         "Đọc số tiền nhiều kiểu viết: (200.000), 1,234,567.00, +50.000 VND")
    # ---- bot: gửi file qua Zalo
    now = dt.combine(NGAY_CHUNG_KET, dtime(10, 0))
    tep_ = [x_d]

    class ZaloTep(ApiZaloGia):
        def tai_tep(self, url, **kw):
            return tep_[0], "application/octet-stream"
    zl = ZaloTep()
    mc = MayChu(tempfile.mkdtemp(prefix="sk_"))
    k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc, dong_ho=lambda: now, che_do="ben_thu_ba")
    so = [0]

    def n(text):
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.text.received", "message": {"message_id": f"s{so[0]}", "text": text,
                         "from": {"id": "S1", "is_bot": False}, "chat": {"id": "S1", "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == "S1")

    def gui_tep(b_, ten_="Sao_ke_Ngan_hang_D_12-2026.xlsx"):
        tep_[0] = b_
        so[0] += 1
        dau = len(zl.da_gui)
        k.xu_ly_su_kien({"event_name": "message.file.received", "message": {
            "message_id": f"f{so[0]}", "file_url": "https://zalo.example/sk.xlsx", "file_name": ten_, "file_size": len(b_),
            "from": {"id": "S1", "is_bot": False}, "chat": {"id": "S1", "chat_type": "PRIVATE"}}})
        return "\n\n".join(x for c, x in zl.da_gui[dau:] if c == "S1")
    n("/ho lan")
    thue_truoc = th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], 2026, now, k.so.ghi_tay("lan"))["tong"]
    r = gui_tep(x_d)
    kiem("đang đọc file sao kê" in r and "**Ngân hàng D**" in r and "9 giao dịch" in r and "Tiền sàn TMĐT: **850.000" in r
         and "Rút tiền ví về: **1.500.000" in r and "Nộp tiền mặt vào: **3.000.000" in r and "chỉ trùng tên" in r and "hoàn tiền 45.000" in r
         and "Doanh thu cộng thêm: **8.460.000 đồng**" in r and "Nhắn **1**" in r and not k.kn.sao_ke_cua("lan"),
         "Gửi file sao kê ngân hàng chưa nối → đọc, phân loại như mọi tài khoản (tiền hàng, sàn, rút ví, nộp tiền mặt, tự chuyển trùng "
         "tên, hoàn tiền), báo doanh thu sẽ cộng; CHƯA ghi khi chủ hộ chưa xác nhận", r[-900:])
    r = n("ghi hết")
    thue_sau = th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], 2026, now, k.so.ghi_tay("lan"))["tong"]
    kiem("Đã ghi sao kê **Ngân hàng D**" in r and "**9 giao dịch** mới" in r and "cần chị xác nhận" in r
         and thue_sau - thue_truoc == 8_460_000, "Nhắn “ghi hết” → lưu như một tài khoản: doanh thu năm (thuế) cộng đúng 8.460.000",
         (r[:300], thue_sau - thue_truoc))
    r = n("xem khoản chưa rõ")
    kiem("vào **Ngân hàng D**" in r and "ME GUI TIEN TET" in r, "Khoản lớn không rõ trong file sao kê được hỏi như mọi ngân hàng", r[:250])
    n("0")
    r = gui_tep(x_d)
    kiem("đã ghi rồi" in r, "Gửi lại đúng file đó → không ghi trùng", r[-200:])
    r = n("xem sao kê")
    kiem("Ngân hàng D •••6789: 9 giao dịch" in r, "“xem sao kê” → liệt kê file đã gửi", r)
    kiem("File sao kê chị đã gửi" in n("Xì Mi giữ gì của tôi"), "“Xì Mi giữ gì” có nói file sao kê đang giữ")
    kiem("sao kê Ngân hàng D" in n("thuế năm nay"), "“thuế năm nay” nói rõ có tính cả tài khoản sao kê")
    r = n("xóa sao kê vừa ghi")
    kiem("xóa **9 giao dịch**" in r and not k.kn.sao_ke_cua("lan")
         and th.doanh_thu_nam(k.kn.giao_dich_ho("lan", now)[0], 2026, now, k.so.ghi_tay("lan"))["tong"] == thue_truoc,
         "“xóa sao kê vừa ghi” → bỏ đúng lần gửi đó, doanh thu về như cũ", r)
    r = n("ghi các khoản trong file sao kê")
    r = gui_tep(x_d)
    kiem("đã dặn **ghi** nên em ghi luôn" in r and "Đã ghi sao kê" in r, "Nhắn “ghi …” rồi gửi file → đọc xong ghi luôn", r[-300:])
    k.kn.xoa_sao_ke("lan")
    # ---- sai chủ tài khoản, PDF
    r = gui_tep(sk.tao_xlsx("Ngân hàng X", "TRAN VAN BINH", "123456789", ds[:2]))
    kiem("không phải chủ hộ" in r and not k.kn.sao_ke_cua("lan"), "File đứng tên người khác → không ghi (doanh thu hộ chỉ tính TK chủ hộ)")
    r = gui_tep(b"%PDF-1.4", "sao_ke.pdf")
    kiem("PDF" in r and "Excel" in r, "Gửi PDF → hướng dẫn tải bản Excel")
    # ---- ngân hàng đang nối → đối soát (file xuất y như nút "Tải sao kê (Excel)" của app ngân hàng giả lập)
    moc = sl.moc_cua_bot(mc.doc_moc(), now)
    tho = tach_theo_ngan_hang(sl.tien_vao(now, moc), den=now)
    b = tho[(tho["ho"] == "lan") & (tho["nh"] == "a") & (tho["thoi_gian"] >= now - td(days=6))]
    ds_a = [dict(thoi_gian=x.thoi_gian.to_pydatetime(), so_tien=int(x.so_tien), noi_dung=str(x.noi_dung), ten_doi_ung=str(x.ten_doi_ung),
                 nh_doi_ung=str(x.nh_doi_ung), ma_gd=str(x.ma_gd)) for x in b.itertuples()]
    r = gui_tep(sk.tao_xlsx("Ngân hàng A", "NGUYEN THI LAN", TAI_KHOAN_NH["lan"]["a"], ds_a), "Sao_ke_Ngan_hang_A.xlsx")
    kiem("Đối soát sao kê Ngân hàng A" in r and f"Khớp **{len(ds_a)}/{len(ds_a)}**" in r and "khớp hoàn toàn" in r and "không ghi thêm" in r
         and not k.kn.sao_ke_cua("lan"), "Sao kê ngân hàng ĐANG nối (tải từ app) → đối soát: khớp hoàn toàn, không ghi thêm", r[-500:])
    ds_s = [dict(x) for x in ds_a]
    ds_s[3]["so_tien"] += 500_000
    del ds_s[5]
    r = gui_tep(sk.tao_xlsx("Ngân hàng A", "NGUYEN THI LAN", TAI_KHOAN_NH["lan"]["a"], ds_s), "Sao_ke_Ngan_hang_A.xlsx")
    kiem("Lệch số tiền – cùng mã giao dịch" in r and "đã bị sửa" in r and "Em có mà sao kê không có** (1 khoản" in r,
         "File bị sửa 1 dòng, bỏ 1 dòng → chỉ ra dòng lệch số (cùng mã giao dịch) và dòng file thiếu", r[-900:])
    # ---- đã gửi sao kê C lúc C chưa nối, sau đó kết nối C → bỏ phần C trả thẳng
    tho_c = tho[(tho["ho"] == "lan") & (tho["nh"] == "c") & (tho["thoi_gian"] >= now - td(days=3))]
    ds_c = [dict(thoi_gian=x.thoi_gian.to_pydatetime(), so_tien=int(x.so_tien), noi_dung=str(x.noi_dung), ten_doi_ung=str(x.ten_doi_ung),
                 nh_doi_ung=str(x.nh_doi_ung), ma_gd=str(x.ma_gd)) for x in tho_c.itertuples()]
    ds_c.append(dict(thoi_gian=dt(2020, 1, 2, 9, 0), so_tien=99_000, noi_dung="TIEN HANG", ten_doi_ung="KHACH CU", nh_doi_ung="", ma_gd="CU1"))
    gui_tep(sk.tao_xlsx("Ngân hàng C", "NGUYEN THI LAN", TAI_KHOAN_NH["lan"]["c"], ds_c), "Sao_ke_Ngan_hang_C.xlsx")
    n("1")
    co_c = sum(len(x["dong"]) for x in k.kn.sao_ke_cua("lan").values())
    n("kết nối ngân hàng C")
    n("8860 010 001")
    r = n(mc.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"])
    con_c = [d_ for x in k.kn.sao_ke_cua("lan").values() for d_ in x["dong"]]
    kiem(co_c == len(ds_c) and "Đã kết nối **Ngân hàng C**" in r and f"bỏ **{len(ds_c) - 1} giao dịch** trong file sao kê Ngân hàng C" in r
         and len(con_c) == 1 and con_c[0][1] == 99_000,
         "Gửi sao kê C lúc C chưa nối, sau đó kết nối C → bỏ các dòng sao kê C trả thẳng (giữ dòng cũ hơn dữ liệu C), không cộng 2 lần", r[-400:])
    k.kn.xoa_ho("lan")
    kiem(not k.kn.sao_ke_cua("lan"), "Hủy liên kết (xóa dữ liệu hộ) → xóa cả file sao kê đã gửi")


def dien_thoai_gia_lap():
    """11i. Điện thoại giả lập trong giao diện điện thoại của app ngân hàng (AppTest – không cần trình duyệt)."""
    import tempfile
    from datetime import datetime as dt
    from urllib.parse import parse_qs, urlsplit
    from streamlit.testing.v1 import AppTest
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n11i. ĐIỆN THOẠI GIẢ LẬP (màn hình chính, thông báo, Tin nhắn, duyệt trên app B, đường dẫn mở app A)")
    tam = tempfile.mkdtemp(prefix="dt_")
    cu = os.environ.get("THU_MUC_MAY_CHU_DEMO"), os.environ.get("XI_MI_CHE_DO")
    os.environ["THU_MUC_MAY_CHU_DEMO"], os.environ["XI_MI_CHE_DO"] = tam, "ben_thu_ba"
    import streamlit as st
    st.cache_resource.clear()
    st.cache_data.clear()
    try:
        mc = MayChu(tam)
        zl = ApiZaloGia()
        k = KenhZalo(zl, ai=None, ghi_tep=False, may_chu=mc, dong_ho=lambda: dt(2026, 12, 28, 10, 0), che_do="ben_thu_ba")
        so = [0]

        def n(text, cid="DT"):
            so[0] += 1
            dau = len(zl.da_gui)
            k.xu_ly_su_kien({"event_name": "message.text.received", "message": {
                "message_id": f"dt{so[0]}", "text": text, "from": {"id": cid, "is_bot": False}, "chat": {"id": cid, "chat_type": "PRIVATE"}}})
            return "\n".join(x for c, x in zl.da_gui[dau:] if c == cid)

        def phim(at):
            return [b.key for b in at.button]

        def bam(at, key):
            return next(b for b in at.button if b.key == key).click().run()

        def md(at):
            return " ".join(m.value for m in at.markdown)

        at = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180).run()
        kiem(not at.exception and {"dt_app_a", "dt_app_b", "dt_app_c", "dt_app_tin_nhan", "dt_nut_ve"} <= set(phim(at))
             and "dn_nh" not in [r.key for r in at.radio],
             "Giao diện điện thoại = điện thoại giả lập: màn hình chính có app Ngân hàng A, B, C, Tin nhắn, thanh về màn hình chính",
             at.exception and at.exception[0].message)
        at.radio(key="dt_chu").set_value("tam").run()
        kiem("dt_app_c" not in phim(at) and "dt_app_b" in phim(at), "Điện thoại anh Tâm không có app Ngân hàng C (anh không có tài khoản ở C)")
        at.radio(key="dt_chu").set_value("lan").run()
        kiem(mc.dien_thoai_dang_mo() == "0900000001", "Điện thoại giả lập báo “đang mở” cho máy chủ (để đường dẫn biết mở app ở đâu)")
        # C: mã qua tin nhắn → thông báo → Tin nhắn
        n("chào")
        n("3")
        n("8860010001")
        at.run()
        kiem("dt_mo_bao" in phim(at) and "NganHangC" in md(at) and "XI MI XEM" in md(at),
             "Ngân hàng C nhắn mã → điện thoại hiện thông báo trượt xuống (tin của NganHangC)")
        at = bam(at, "dt_mo_bao")
        ma = mc.dien_thoai("0900000001")["tin_nhan"][-1]["ma_otp"]
        kiem(at.session_state["dt_app"] == "tin_nhan" and f"<mark>{ma}</mark>" in md(at) and "dt_tn_ve" in phim(at)
             and all(t["da_doc"] for t in mc.dien_thoai("0900000001")["tin_nhan"]),
             "Bấm thông báo → mở app Tin nhắn đúng cuộc trò chuyện, mã được tô để chép; tin đánh dấu đã đọc")
        r = n(ma)
        kiem("Đã kết nối **Ngân hàng C**" in r, "Nhắn mã vừa thấy trên điện thoại giả lập vào Zalo → nối Ngân hàng C")
        at = bam(at, "dt_nut_ve")
        kiem(at.session_state["dt_app"] is None and "dt_app_a" in phim(at), "Thanh dưới cùng → về màn hình chính")
        # B: duyệt trên app (chị Lan đang có B từ kết nối mẫu → thu hồi trước)
        n("thu hồi ngân hàng B")
        n("1")
        r = n("kết nối ngân hàng B")
        r = n("0900000001")
        so_k = int(re.search(r"Số khớp: \*\*(\d+)\*\*", r).group(1))
        at.run()
        kiem("dt_mo_bao" in phim(at) and "Yêu cầu xem tài khoản" in md(at), "Xì Mi gửi yêu cầu → app Ngân hàng B hiện thông báo")
        at = bam(at, "dt_mo_bao")
        kiem(at.session_state["dt_app"] == "b" and "dt_nut_van_tay" in phim(at), "Bấm thông báo → mở app Ngân hàng B, đăng nhập bằng vân tay")
        at = bam(at, "dt_nut_van_tay")
        so_btn = [kk for kk in phim(at) if kk.startswith("dt_so_")]
        kiem(len(so_btn) == 3 and f"dt_so_{so_k}" in so_btn and "Chọn số đang hiện trên Zalo" in md(at),
             "Đăng nhập xong → màn duyệt: 3 số, chọn đúng số Xì Mi hiện trên Zalo")
        at = bam(at, f"dt_so_{so_k}")
        for d in "111111":
            at = bam(at, f"dt_phim_{d}")
        kiem(any("PIN không đúng" in e.value for e in at.error), "Nhập sai PIN → báo sai, chưa duyệt")
        for d in "123456":
            at = bam(at, f"dt_phim_{d}")
        kiem("Đã duyệt" in md(at), "Đúng số + đúng PIN → app báo đã duyệt", md(at)[-300:])
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        kiem(any("Đã kết nối **Ngân hàng B**" in x for _, x in zl.da_gui[dau:]),
             "Lịch nền của bot nhận vé → báo trên Zalo")
        at = bam(at, "dt_duyet_ok")
        # A: đường dẫn bấm trên laptop → mở app A trên điện thoại giả lập
        r = n("/moi")
        r = n("1")
        url = re.findall(r"https?://\S+", r)[-1]
        q = {a_: b_[0] for a_, b_ in parse_qs(urlsplit(url).query).items()}
        tab = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180)
        for a_, b_ in q.items():
            tab.query_params[a_] = b_
        tab.run()
        kiem(not tab.exception and "Đã mở app Ngân hàng A trên điện thoại" in md(tab) and "dt_tren_web" in phim(tab)
             and (mc.dien_thoai("0900000001")["mo_app"] or {}).get("nh") == "a",
             "Bấm đường dẫn trên laptop khi điện thoại giả lập đang mở → tab trình duyệt báo đã mở app trên điện thoại",
             tab.exception and tab.exception[0].message)
        at.run()
        kiem(at.session_state["dt_app"] == "a" and "vừa mở app Ngân hàng A" in md(at), "Điện thoại tự mở app Ngân hàng A, xin đăng nhập để xác nhận")
        at = bam(at, "dt_nut_van_tay")
        kiem("Xì Mi muốn xem tài khoản của bạn" in md(at) and "Không chuyển tiền" in md(at), "Đăng nhập → màn xác nhận ngay trong app A")
        at = bam(at, "dt_uq_dong_y")
        kiem("Đã đồng ý" in md(at) and ((mc.doc().get("xi_mi") or {}).get("chuyen_ve") or []),
             "Đồng ý trong app → app gửi kết quả về hòm thư Xì Mi (bản demo không có hòm thư → hộp chờ chung)")
        dau = len(zl.da_gui)
        k.chay_lich(chi_loi_nhac=True)
        kiem(k.phien["DT"]["ho"] == "lan" and any("Đã kết nối **Ngân hàng A**" in x for _, x in zl.da_gui[dau:]),
             "Bot đọc hộp chờ → nhận ra chị Lan, báo đã kết nối A trên Zalo")
        tab = bam(tab, "dt_tren_web")
        kiem(any("đã xong" in x.value for x in tab.info) and not tab.text_input,
             "Đã đồng ý trong app rồi mà mở trang web của cùng đường dẫn → trang báo yêu cầu đã xong, không cho đồng ý lần hai")
        # đường dẫn mới, điện thoại đang mở → bàn giao sang app; khách lại chọn làm trên web → điện thoại tự bỏ màn xác nhận
        n("thu hồi ngân hàng A")
        n("1")
        url = re.findall(r"https?://\S+", n("kết nối ngân hàng A"))[-1]
        q = {a_: b_[0] for a_, b_ in parse_qs(urlsplit(url).query).items()}
        tab = AppTest.from_file(os.path.join(THU_MUC, "app_ngan_hang.py"), default_timeout=180)
        for a_, b_ in q.items():
            tab.query_params[a_] = b_
        tab.run()
        at.run()
        kiem(at.session_state["dt_app"] == "a" and (at.session_state["dt_uq"] or {}).get("tham_so"),
             "Đường dẫn mới → app A trên điện thoại mở màn xác nhận")
        tab = bam(tab, "dt_tren_web")
        kiem("Đăng nhập Ngân hàng A để tiếp tục" in md(tab), "“Điện thoại không có app? Mở trang web” → trang web của ngân hàng như cũ")
        nh_ = q.pop("nh")
        k.api_nh.uy_quyen(nh_, q, "0900000001", True)  # khách đồng ý trên trang web
        at.run()
        kiem(at.session_state["dt_uq"] is None, "Khách đồng ý trên web → điện thoại tự bỏ màn xác nhận cũ (không đồng ý lần hai được)")
    finally:
        for khoa, gt in zip(("THU_MUC_MAY_CHU_DEMO", "XI_MI_CHE_DO"), cu):
            if gt is None:
                os.environ.pop(khoa, None)
            else:
                os.environ[khoa] = gt


def lich_rong(k, zl):
    """Lịch nền không gửi gì (khách chưa duyệt)."""
    dau = len(zl.da_gui)
    k.chay_lich(chi_loi_nhac=True)
    return len(zl.da_gui) == dau


def thue_dung_luat_25_12():
    """18. Rà thuế theo văn bản gốc 25/12/2026: GTGT 2026 giảm 20% khi có hóa đơn (Nghị quyết 204/2025/QH15), hạn thuế dời qua
    ngày lễ (Bộ luật Dân sự Điều 148), nợ cũ tính doanh thu vào ngày bán (Nghị định 68 Điều 5), thuế suất 15/17/20% và giữ cách tính
    2 năm, căn cứ dẫn đúng (bỏ Thông tư 40/2021)."""
    import cau_hinh_thue as ct
    import dong_tien as dtn
    import open_api_gia_lap
    import thue_ho as th
    print("\n18. THUẾ ĐÚNG LUẬT (giảm GTGT 2026, hạn qua ngày lễ, nợ cũ tính ngày bán, thuế suất theo thu nhập, căn cứ)")
    t = th.uoc_tinh_thue(1_500_000_000, "an_uong", 2026)
    kiem(t["gtgt"] == 45_000_000 and t["gtgt_hd"] == 36_000_000 and t["tncn"] == 5_250_000 and t["tong_hd"] == 41_250_000
         and t["con_nop"] == 50_250_000 and t["giam_gtgt"] == 0.2,
         "Quán ăn 1,5 tỷ năm 2026: GTGT 45 triệu (chưa giảm, tính cho chắc) và 36 triệu nếu mọi khoản có xuất hóa đơn (3% → 2,4%)",
         (t["gtgt"], t["gtgt_hd"], t["tong_hd"]))
    dg = th.dong_giam_gtgt(t, 2026, "chị")
    kiem(dg and "3% → 2,4%" in dg and "Nghị quyết 204/2025/QH15" in dg and "không xuất hóa đơn thì không được giảm" in dg
         and "bia, rượu, thuốc lá" in dg, "Dòng giải thích giảm GTGT nói rõ điều kiện xuất hóa đơn, phần không được giảm, căn cứ", dg)
    th2 = th.uoc_tinh_thue(2_000_000_000, "hang_hoa", 2026)
    t27 = th.uoc_tinh_thue(1_500_000_000, "an_uong", 2027)
    kiem("thấp nhất khoảng **16.000.000 đồng**" in th.dong_giam_gtgt(th2, 2026, "cô") and t27["giam_gtgt"] == 0
         and t27["gtgt_hd"] == t27["gtgt"] == 45_000_000 and th.dong_giam_gtgt(t27, 2027, "chị") is None
         and th.dong_giam_gtgt(th.uoc_tinh_thue(800_000_000, "an_uong", 2026), 2026, "chị") is None,
         "Tạp hóa: chỉ hàng thuế suất 10% được giảm → “thấp nhất”; năm 2027 hết giảm (chưa có gia hạn); dưới 1 tỷ không nhắc")
    d = th.doanh_thu_nam(None, 2026, datetime(2026, 12, 28, 9, 0), tien_mat=[dict(ngay="2026-06-01", so_tien=1_500_000_000)])
    r = th.tin_thue(d, "an_uong", "chị", "Chị")
    kiem("khoảng **45.000.000 đồng**" in r and "có xuất hóa đơn" in r and "**36.000.000 đồng**" in r
         and "khoảng **41.250.000 đồng**" in r and r.count("Nghị quyết 204/2025/QH15") == 1,
         "“Thuế năm nay”: hiện cả số chưa giảm và số nếu có xuất hóa đơn, không lặp ghi chú", r[-900:])
    r = th.tin_nhac_han(d, ct.han_thong_bao_doanh_thu(2026), 7, "an_uong", "chị", "Chị")
    kiem("41.250.000 đồng" in r and "50.250.000 đồng" in r, "Tin nhắc hạn báo doanh thu: kèm số nếu có xuất hóa đơn", r[:600])
    r = th.tin_canh_bao(d, 1.0, "an_uong", "chị", "Chị")
    kiem("có xuất hóa đơn được giảm 20% tỷ lệ" in r, "Tin cảnh báo vượt 1 tỷ: nhắc khoản có hóa đơn được giảm GTGT", r[:300])
    # hạn thuế qua ngày lễ
    le27 = ct.ngay_nghi_le(2027)
    kiem(ct.han_khai_quy(2026, 1) == date(2026, 5, 4) and ct.han_khai_quy(2027, 1) == date(2027, 5, 4)
         and ct.han_khai_quy(2027, 2) == date(2027, 8, 2) and ct.han_khai_quy(2027, 3) == date(2027, 11, 1)
         and ct.han_thong_bao_doanh_thu(2026) == date(2027, 2, 1) and ct.han_khai_quy(2026, 4) == date(2027, 2, 1)
         and {date(2027, 4, 30), date(2027, 5, 1), date(2027, 5, 3), date(2027, 2, 6)} <= le27,
         "Hạn khai quý 1 không còn rơi vào 30/4 (nghỉ lễ): 2026 → 04/05, 2027 → 04/05 (1/5 thứ Bảy, nghỉ bù thứ Hai 3/5)",
         [ct.han_khai_quy(y, 1) for y in (2026, 2027)])
    kiem(ct.han_thong_bao_doanh_thu(2032) == date(2033, 2, 7) and ct.ngay_lam_viec_tu(date(2033, 1, 31)) == date(2033, 2, 7),
         "Hạn 31/01 trùng Tết (Tết 2033 là 31/01) → dời qua sau kỳ nghỉ Tết", ct.han_thong_bao_doanh_thu(2032))
    ct.NGAY_NGHI_THEM.add(date(2027, 2, 1))
    kiem(ct.han_thong_bao_doanh_thu(2026) == date(2027, 2, 2), "Lịch nghỉ chính thức khác → chỉ cần thêm ngày vào NGAY_NGHI_THEM")
    ct.NGAY_NGHI_THEM.discard(date(2027, 2, 1))
    # thuế suất theo thu nhập + giữ 2 năm
    gc = " ".join(th.uoc_tinh_thue(2_000_000_000, "hang_hoa", 2026)["ghi_chu"])
    gc27 = " ".join(th.uoc_tinh_thue(5_000_000_000, "dich_vu", 2027)["ghi_chu"])
    kiem(ct.thue_suat_theo_thu_nhap(3_000_000_000) == 0.15 and ct.thue_suat_theo_thu_nhap(3_000_000_001) == 0.17
         and ct.thue_suat_theo_thu_nhap(50_000_000_001) == 0.2 and "15% × (doanh thu − chi phí" in gc and "giữ 2 năm liền" in gc
         and "17% × (doanh thu − chi phí" in gc27 and "Luật 33/2026/QH16" in gc27,
         "Cách tính theo thu nhập: 15% (≤ 3 tỷ), 17% (3–50 tỷ), 20%; nói rõ đã chọn thì giữ 2 năm (Nghị định 68 Điều 4 khoản 5)", gc27)
    # nợ cũ tính vào ngày bán
    now = datetime(2026, 12, 28, 10, 0)
    x25 = dict(ngay_ghi="20/11/2025", lich_su=[dict(luc="20/11 08:00", them=200_000)])
    x26 = dict(ngay_ghi="25/12/2026", lich_su=[dict(luc="25/12 08:00", them=100_000, ngay_ban="2026-12-10")])
    c25 = dtn.cau_no_cu(200_000, dtn.ngay_ban_no_cu(x25, now), now, "chị")
    c26 = dtn.cau_no_cu(100_000, dtn.ngay_ban_no_cu(x26, now), now, "chị")
    kiem(dtn.ngay_ban_no_cu(x25, now) == date(2025, 11, 20) and dtn.ngay_ban_no_cu(x26, now) == date(2026, 12, 10)
         and dtn.ngay_ban_no_cu(dict(lich_su=[]), now) == now.date() and "ngày bán 20/11/2025" in c25
         and "**không** cộng vào doanh thu năm 2026" in c25 and "ngày bán 10/12/2026" in c26 and "không** cộng" not in c26,
         "Nợ cũ khách trả: doanh thu tính vào ngày bán (ngày ghi nợ); bán năm 2025 thì không cộng vào năm 2026", c25)
    # căn cứ
    src_api = open(open_api_gia_lap.__file__, encoding="utf-8").read()
    kiem("Phụ lục I Thông tư 40/2021" not in (ct.__doc__ or "") and "Thông tư 69/2025" in ct.__doc__ and "Điều 12" in ct.__doc__
         and "khoản 3 Điều 11)" not in src_api and "Điều 148" in ct.__doc__,
         "Căn cứ dẫn đúng: bỏ Thông tư 40/2021 (hết hiệu lực 1/1/2026), trừ thuế sàn theo Điều 8 khoản 1 điểm b và Điều 12 NĐ 68")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ui", action="store_true", help="chạy thử cả giao diện Streamlit (chậm hơn ~30 giây)")
    args = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    t0 = time.time()
    kich_ban_demo(NGAY_VONG_2)
    kich_ban_demo(NGAY_CHUNG_KET)
    bo_loc()
    tl, now = tao(NGAY_VONG_2)
    ty_le, so_cau = bo_cau(tl, now)
    tu_dong_hoa()
    loi_nhac_co_gio()
    chuc_nang_tieu_thuong()
    du_lieu_cum_am_lich()
    kenh_zalo_gia_lap()
    may_chu_an_toan()
    tac_tu_ai()
    claude_gia_lap()
    gemini_cau_hinh()
    bao_ve_du_lieu()
    so_sanh_can_ky()
    ben_thu_ba()
    tach_bach_tien_hang()
    xi_mi_vong_3()
    tien_vi_dien_tu()
    sua_logic_23_12()
    tinh_nang_24_12()
    ba_kieu_dong_y()
    sao_ke_tep()
    thue_dung_luat_25_12()
    if args.ui:
        giao_dien()
        app_ngan_hang_giao_dien()
        ben_thu_ba_giao_dien()
        dien_thoai_gia_lap()
    import subprocess
    print("\n26/12. CÁCH CHẠY MẶC ĐỊNH MỚI (kiem_thu_26_12.py)", flush=True)
    moi_truong = {k: v for k, v in os.environ.items() if not k.startswith("XI_MI_")}
    if subprocess.run([sys.executable, "-X", "utf8", os.path.join(THU_MUC, "kiem_thu_26_12.py")], env=moi_truong).returncode:
        HONG.append("bộ kiểm cách chạy mặc định mới (kiem_thu_26_12.py)")
    print(f"\nXong sau {time.time() - t0:.0f} giây. " + ("TẤT CẢ ĐẠT." if not HONG else f"{len(HONG)} MỤC HỎNG:"))
    for h in HONG:
        print("  - " + h)
    print(f"Ghi vào đề án (bộ dự phòng): hiểu đúng ý định {ty_le:.1f}% trên {so_cau} câu kiểm thử.".replace(".", ",", 1))
    sys.exit(1 if HONG else 0)


if __name__ == "__main__":
    main()
