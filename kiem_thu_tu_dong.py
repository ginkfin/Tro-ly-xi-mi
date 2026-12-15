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
    # mã theo giờ (tab App Ngân hàng Demo): dùng một lần, nhận cả khung 5 phút trước, quá cũ → hết hạn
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
    """7c. App Ngân hàng Demo ↔ bot qua máy chủ giả lập: mã app cấp, hủy liên kết từ app, mốc demo dùng chung."""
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
    """7d. Số liệu của app Ngân hàng Demo (app_ngan_hang.py): số dư hợp lý, tiền vào khớp câu trả lời của bot."""
    from datetime import datetime as dt, timedelta as td
    import so_lieu_ngan_hang as sl
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu
    print("\n7d. SỐ LIỆU APP NGÂN HÀNG DEMO (số dư, tiền ra, khớp với bot)")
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
    giay = [1797500000.0]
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
    """6b. App Ngân hàng Demo (app riêng) chạy bằng AppTest, dùng máy chủ giả lập ở thư mục tạm."""
    import tempfile
    from streamlit.testing.v1 import AppTest
    import lien_ket as lk
    from kenh_zalo import KenhZalo
    from may_chu_gia_lap import MayChu, ma_may
    print("\n6b. APP NGÂN HÀNG DEMO (app_ngan_hang.py – đăng nhập, lấy mã, liên kết với bot, hủy từ app)")
    tam = tempfile.mkdtemp(prefix="nh_demo_")
    os.environ["THU_MUC_MAY_CHU_DEMO"] = tam  # không đụng liên kết thật trong du_lieu_zalo/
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
                return "Thông tin khoản vay cần chị xác nhận: chị mở app Ngân hàng Demo, xác thực xong em báo liền nha.", cac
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
    kiem(len(y1["tools"]) == len(tac_tu.KHAI_BAO) == 23 and all("input_schema" in t for t in y1["tools"])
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
    # tab “App Ngân hàng Demo”: bấm lấy mã → hiện đúng mã theo giờ mà bot Zalo sẽ tính ra
    import time as _t
    import lien_ket as lk
    nut_ma = [b for b in at.button if b.key == "nh_lay_ma"]
    if kiem(bool(nut_ma), "Tab App Ngân hàng Demo có nút “Bật Trợ lý trên Zalo – lấy mã liên kết”"):
        nut_ma[0].click().run()
        html = " ".join(m.value for m in at.markdown)
        so = re.search(r"class='nh-ma'>([A-Z0-9]{3})-([A-Z0-9]{3})<", html)
        dung = so and so.group(1) + so.group(2) in {lk.ma_theo_gio(None, "lan", lk.khung(_t.time()) - i) for i in (0, 1)}
        kiem(not at.exception and dung, "Bấm lấy mã → hiện mã 6 ký tự chữ + số, đếm ngược, đúng mã bot Zalo tự tính",
             so and so.group(0))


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
    if args.ui:
        giao_dien()
        app_ngan_hang_giao_dien()
    print(f"\nXong sau {time.time() - t0:.0f} giây. " + ("TẤT CẢ ĐẠT." if not HONG else f"{len(HONG)} MỤC HỎNG:"))
    for h in HONG:
        print("  - " + h)
    print(f"Ghi vào đề án (bộ dự phòng): hiểu đúng ý định {ty_le:.1f}% trên {so_cau} câu kiểm thử.".replace(".", ",", 1))
    sys.exit(1 if HONG else 0)


if __name__ == "__main__":
    main()
