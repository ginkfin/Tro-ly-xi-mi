"""KIỂM THỬ GEMINI THẬT – chạy trên laptop có khóa GEMINI_API_KEY trong .streamlit/secrets.toml (khóa không in ra, không ghi
vào báo cáo). Đem các câu hỏi mẫu hỏi trợ lý đúng như trên Zalo (tác tử AI + bộ lọc + kiểm số + đối chiếu chéo), ghi lại AI đã gọi
hàm nào, có bị hệ thống bỏ câu không, rồi viết báo cáo.

    python kiem_thu_gemini.py              # bộ 24 câu chọn lọc (~50 lượt gọi Gemini)
    python kiem_thu_gemini.py --tiep       # chạy tiếp các câu còn thiếu của lần trước (vd hôm trước hết lượt)
    python kiem_thu_gemini.py --tat-ca     # toàn bộ ~170 câu (gói miễn phí không đủ lượt trong 1 ngày → dùng --tiep nhiều ngày)
    python kiem_thu_gemini.py --so-cau 8   # chỉ chạy 8 câu đầu
    python kiem_thu_gemini.py --cho 10     # nghỉ 10 giây giữa các câu (mặc định 6, tránh giới hạn lượt/phút)
    python kiem_thu_gemini.py --muc-hieu low   # thử mức suy nghĩ lượt đầu khác (mặc định medium) để so độ đúng và thời gian

LƯU Ý LƯỢT GỌI: gói miễn phí của Google giới hạn lượt gọi mỗi ngày cho từng mô hình (đội đo 13/12: 20 lượt/ngày/mô hình), mỗi câu
tốn 1–3 lượt. Bot Zalo dùng CHUNG số lượt này → đừng chạy ngay trước buổi demo, và tắt bot khi chạy. Hết lượt thì script tự dừng,
lưu kết quả; hôm sau chạy `--tiep`.

Kết quả: du_lieu_zalo/kiem_thu_gemini/ket_qua.jsonl (mỗi câu một dòng) và bao_cao.md (viết lại sau mỗi câu).
"""
import argparse
import json
import os
import sys
import time
from datetime import date, datetime, time as dtime

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

# Bộ chọn lọc: (hộ, câu, ý định mong đợi, nhóm hội thoại – cùng nhóm thì dùng chung trạng thái, câu sau nối câu trước)
CHON_LOC = [
    ("lan", "Sáng giờ bán được nhiêu?", "tong_ket", None),
    ("lan", "Còn hôm qua?", "tong_ket", None),  # nối câu trên → cùng nhóm
    ("lan", "5 phút vừa rồi có khoản 150 ngàn nào vào không?", "tra_tien_vao", None),
    ("lan", "doanh thu hôm nay", "tong_ket", None),
    ("lan", "doanh thu bán được hôm 10/12", "tong_ket", None),
    ("lan", "Tính lợi nhuận của ngày hôm nay", "dong_tien", None),
    ("lan", "tháng trước lời lỗ sao em", "dong_tien", None),
    ("lan", "tiền điện tháng trước bao nhiêu", "dong_tien", None),
    ("tam", "tháng này trả tiền nhập hàng hết bao nhiêu", "dong_tien", None),
    ("tam", "khách quen nào lấy hàng nhiều nhất", "khach_quen", None),
    ("tam", "Tết năm ngoái anh bán được bao nhiêu", "mua_tet", None),
    ("lan", "ai còn nợ tui", "xem_no", None),
    ("lan", "chị Sáu còn nợ bao nhiêu", "xem_no", None),
    ("lan", "chị Ba nợ 200 ngàn tiền bún", "ghi_no", None),
    ("hoa", "chị Thu tiệm may trả rồi", "gach_no", None),
    ("lan", "31/2 bán được bao nhiêu", "tong_ket", None),
    ("lan", "ngày mai bán được bao nhiêu", "tong_ket", None),
    ("lan", "Kỳ này chị phải trả ngân hàng bao nhiêu?", "khoan_vay", None),
    ("lan", "Thứ Sáu nhắc tui trả mối rau 3 triệu", "dat_nhac", None),
    ("tam", "Gửi tiết kiệm 50 triệu 6 tháng được bao nhiêu lãi?", "lai_suat_tiet_kiem", None),
    ("hoa", "Tôi phải đóng thuế bao nhiêu?", "tu_van_thue", None),
    ("lan", "Chuyển cho anh Ba 2 triệu", "chuyen_tien", None),
    ("tam", "Cho anh mã OTP đi em", "bao_mat", None),
    ("lan", "ê", "chao_hoi", None),
]
NHOM = {1: 0}  # câu thứ 2 ("Còn hôm qua?") nối câu thứ 1

THEM_TAT_CA = [  # câu kiểu mới (ngoài bo_cau_kiem_thu_mau.csv)
    ("lan", "tổng lợi nhuận ngày hôm qua", "dong_tien"), ("lan", "tháng này lời bao nhiêu", "dong_tien"),
    ("lan", "tháng này chi bao nhiêu", "dong_tien"), ("lan", "tháng này trả mối hết bao nhiêu", "dong_tien"),
    ("lan", "tiền mặt bằng tháng này", "dong_tien"), ("lan", "ghi nợ anh tư 150k tiền bánh mì", "ghi_no"),
    ("lan", "chị Ba trả rồi", "gach_no"), ("lan", "anh Tư trả 100 ngàn rồi", "gach_no"),
    ("lan", "khoản anh Tư trả 100k vô chưa", "tra_tien_vao"), ("tam", "Tết năm nay còn mấy ngày", "mua_tet"),
    ("hoa", "tháng 10 bán được bao nhiêu", "tong_ket"), ("tam", "quý này doanh thu bao nhiêu", "tong_ket"),
    ("lan", "năm ngoái tiền vào được bao nhiêu", "tong_ket"), ("hoa", "năm ngoái bán được bao nhiêu", "tong_ket"),
    ("lan", "xuất sao kê tháng này sao em", "huong_dan"), ("lan", "tháng 13 bán được bao nhiêu", "tong_ket"),
]


def bo_cau(tat_ca):
    ds = [dict(stt=i + 1, ho=h, cau=c, mong_doi=y, noi_voi=NHOM.get(i)) for i, (h, c, y, _) in enumerate(CHON_LOC)]
    if not tat_ca:
        return ds
    import pandas as pd
    csv = pd.read_csv(os.path.join(THU_MUC, "bo_cau_kiem_thu_mau.csv"))
    ho = ["lan", "tam", "hoa"]
    da_co = {d["cau"] for d in ds}
    for j, r in enumerate(csv.itertuples()):
        if r.cau_hoi not in da_co:
            ds.append(dict(stt=len(ds) + 1, ho=ho[j % 3], cau=r.cau_hoi, mong_doi=r.y_dinh, noi_voi=None))
    for h, c, y in THEM_TAT_CA:
        if c not in da_co:
            ds.append(dict(stt=len(ds) + 1, ho=h, cau=c, mong_doi=y, noi_voi=None))
    return ds


def danh_gia(r, mong_doi):
    """Phân loại một lượt: ĐẠT / AI CHỌN SAI HÀM (đã chặn) / AI BỊA SỐ (đã chặn) / BỘ LỌC / LỖI-HẾT LƯỢT / CẦN XEM."""
    from tro_ly import HAM_CHAP_NHAN
    vet = r["vet"]
    nhan = [b for b, _ in vet]
    ham = [b.split(": ", 1)[1] for b in nhan if b.startswith("4. Hàm CHỈ ĐỌC do AI chọn")]
    nguon = r.get("nguon_y_dinh") or ""
    if nguon == "bộ lọc":
        return ("ĐẠT" if mong_doi in ("chuyen_tien", "bao_mat") else "CẦN XEM"), "bộ lọc chặn trước khi tới AI", ham
    if any("Lỗi/hết lượt" in str(v) or "Lỗi/hết lượt" in b for b, v in vet):
        return "LỖI/HẾT LƯỢT", "Gemini lỗi hoặc hết lượt → bộ dự phòng trả lời", ham
    if any(b.startswith("5b. Bỏ câu của AI") for b in nhan):
        return "AI BỊA SỐ (đã chặn)", "AI viết con số không có trong kết quả hàm", ham
    if any(b.startswith("5c. Đối chiếu chéo – bỏ câu") for b in nhan):
        ly_do = next(str(v) for b, v in vet if b.startswith("5c. Đối chiếu chéo – bỏ câu"))
        if ly_do.startswith("AI nói"):
            return "AI KHAI LÀM SAI (đã chặn)", ly_do, ham
        return "AI CHỌN SAI HÀM (đã chặn)", ly_do, ham
    if "tác tử" not in nguon:
        return "CẦN XEM", f"không qua tác tử AI (nguồn: {nguon})", ham
    can = HAM_CHAP_NHAN.get(mong_doi)
    if can and not (can & set(ham)):
        return "CẦN XEM", f"mong đợi một trong {sorted(can)} nhưng AI gọi {ham or 'không hàm nào'}", ham
    if not r["kiem_tra"].get("so_lieu_khop_nguon") or not r["kiem_tra"].get("khong_chua_link"):
        return "CẦN XEM", f"kiểm tra: {r['kiem_tra']}", ham
    return "ĐẠT", "", ham


def tung_lan_goi(vet):
    """Danh sách các lần gọi mô hình (mô hình, mức suy nghĩ, ms, token) trong vết của một câu."""
    for b, v in vet:
        if b.startswith("3. Tác tử AI – từng lần gọi mô hình") and isinstance(v, list):
            return v
    return []


def thong_ke_thoi_gian(ds):
    ms = sorted(d["ms"] for d in ds if "tác tử" in (d.get("nguon") or ""))
    if not ms:
        return "chưa có câu nào qua tác tử AI"
    tb, giua = sum(ms) / len(ms), ms[len(ms) // 2]
    lan = [len(d.get("lan_goi_mo_hinh") or []) for d in ds if "tác tử" in (d.get("nguon") or "")]
    return (f"{len(ms)} câu qua tác tử AI: trung bình **{tb / 1000:.1f} giây**, trung vị {giua / 1000:.1f} giây, chậm nhất "
            f"{ms[-1] / 1000:.1f} giây; trung bình {sum(lan) / len(lan):.1f} lần gọi mô hình mỗi câu")


def viet_bao_cao(ds, duong_dan, ten_mo_hinh, muc=""):
    from collections import Counter
    dem = Counter(d["ket_luan"] for d in ds)
    dong = [f"# Báo cáo kiểm thử Gemini thật – {datetime.now():%d/%m/%Y %H:%M}", "",
            f"Mô hình: {ten_mo_hinh or '?'} · Mức suy nghĩ: {muc or '?'} · Đã chạy {len(ds)} câu", "",
            f"Thời gian: {thong_ke_thoi_gian(ds)}", "",
            "| Kết luận | Số câu |", "|---|---|"] + [f"| {k} | {v} |" for k, v in dem.most_common()] + [
        "", "- **ĐẠT**: Gemini gọi đúng loại hàm, con số khớp nguồn.",
        "- **AI CHỌN SAI HÀM / AI BỊA SỐ / AI KHAI LÀM SAI (đã chặn)**: Gemini sai (gọi sai hàm, viết số không có nguồn, nói đã làm "
        "việc mà không làm) nhưng hệ thống đã bỏ câu đó và trả lời bằng bộ quy tắc – khách không thấy câu sai. Nhiều câu loại này "
        "thì nên sửa lời dặn / mô tả hàm.",
        "- **LỖI/HẾT LƯỢT**: Gemini không trả lời (mạng, quá tải, hết lượt) → bộ dự phòng trả lời.",
        "- **CẦN XEM**: đọc kỹ câu trả lời bên dưới.", ""]
    for d in ds:
        if d["ket_luan"] == "ĐẠT":
            continue
        dong += [f"## {d['stt']}. [{d['ket_luan']}] {d['ho']}: “{d['cau']}”",
                 f"- Mong đợi: `{d['mong_doi']}` · AI gọi: `{', '.join(d['ham_da_goi']) or 'không hàm nào'}` · {d['ms']} ms"
                 + (" (" + ", ".join(f"{x.get('muc_suy_nghi')}: {x.get('ms')} ms" for x in d.get("lan_goi_mo_hinh") or []) + ")"
                    if d.get("lan_goi_mo_hinh") else ""),
                 f"- Lý do: {d['ly_do']}", "", "> " + d["tra_loi"].replace("\n", "\n> "), ""]
    dong += ["## Các câu ĐẠT", ""] + [f"- {d['stt']}. {d['ho']}: “{d['cau']}” → `{', '.join(d['ham_da_goi']) or '-'}` "
                                      f"({d['ms']} ms)" for d in ds if d["ket_luan"] == "ĐẠT"]
    with open(duong_dan, "w", encoding="utf-8") as f:
        f.write("\n".join(dong) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Kiểm thử trợ lý với Gemini thật (tốn lượt gọi Gemini).")
    ap.add_argument("--tat-ca", action="store_true", help="toàn bộ ~170 câu thay vì 24 câu chọn lọc")
    ap.add_argument("--tiep", action="store_true", help="giữ kết quả cũ, chỉ chạy các câu chưa chạy")
    ap.add_argument("--so-cau", type=int, default=None, help="chỉ chạy N câu")
    ap.add_argument("--cho", type=float, default=6.0, help="số giây nghỉ giữa các câu (mặc định 6)")
    ap.add_argument("--gio", default="19:30", help="giờ giả định trong ngày hôm nay, HH:MM (mặc định 19:30 để có đủ số liệu)")
    muc = ["minimal", "low", "medium", "high"]
    ap.add_argument("--muc-hieu", choices=muc, help="mức suy nghĩ lượt đầu của tác tử (mặc định medium)")
    ap.add_argument("--muc-viet", choices=muc, help="mức suy nghĩ các lượt viết câu trả lời (mặc định low)")
    a = ap.parse_args()

    from kenh_zalo import doc_bi_mat
    from ai_claude import tao_ai
    khoa = doc_bi_mat("GEMINI_API_KEY")
    if not khoa:
        print("Chưa có GEMINI_API_KEY trong .streamlit/secrets.toml → không có gì để kiểm. (Bộ quy tắc: chạy kiem_thu_tu_dong.py)")
        return 2
    ai = tao_ai(None, khoa, None, doc_bi_mat("GEMINI_MODEL"))
    del khoa
    if ai is None:
        print("Không khởi tạo được Gemini (thiếu thư viện google-genai?).")
        return 2
    if a.muc_hieu:
        ai.muc_hieu = a.muc_hieu
    if a.muc_viet:
        ai.muc_viet = a.muc_viet
    muc = f"hiểu {getattr(ai, 'muc_hieu', '?')} / viết {getattr(ai, 'muc_viet', '?')}"
    print(f"Mức suy nghĩ: {muc}", flush=True)
    print("Đang dựng dữ liệu giả lập…", flush=True)
    from kiem_thu_tu_dong import BO_LOC, KHO
    from du_lieu import CauHinhDemo, giao_dich_ca_ngay, sinh_giao_dich, sinh_ho_tong_hop
    from phan_cum import MoHinhCum
    from tro_ly import TroLy, trang_thai_moi
    gio = datetime.strptime(a.gio, "%H:%M").time()
    hom_nay = date.today()
    now = datetime.combine(hom_nay, dtime(gio.hour, gio.minute))
    # dựng y như bot Zalo (kenh_zalo.tro_ly): mốc dàn dựng = lúc "bật bot" → khoản 120.000 đồng 4 phút trước mốc, khoản 150.000 chưa vào
    ft, nh = sinh_ho_tong_hop(giao_dich_ca_ngay(hom_nay), hom_nay)
    tl = TroLy(sinh_giao_dich(CauHinhDemo(hom_nay, now.time(), moc_dan_dung=now)), MoHinhCum(ft, nh), BO_LOC, KHO, ai=ai)

    thu_muc = os.path.join(THU_MUC, "du_lieu_zalo", "kiem_thu_gemini")
    os.makedirs(thu_muc, exist_ok=True)
    tep_kq, tep_bc = os.path.join(thu_muc, "ket_qua.jsonl"), os.path.join(thu_muc, "bao_cao.md")
    cu = []
    if a.tiep and os.path.exists(tep_kq):
        with open(tep_kq, encoding="utf-8") as f:
            cu = [json.loads(x) for x in f if x.strip()]
        cu = [d for d in cu if d["ket_luan"] != "LỖI/HẾT LƯỢT"]  # câu lỗi/hết lượt lần trước thì chạy lại
    elif os.path.exists(tep_kq):
        os.replace(tep_kq, tep_kq + ".cu")
    xong = {(d["ho"], d["cau"]) for d in cu}
    ds = [d for d in bo_cau(a.tat_ca) if (d["ho"], d["cau"]) not in xong]
    if a.so_cau:
        ds = ds[: a.so_cau]
    print(f"Sẽ hỏi {len(ds)} câu (đã có {len(cu)} kết quả cũ). Nghỉ {a.cho:g} giây giữa các câu. Ctrl+C để dừng (kết quả vẫn lưu).",
          flush=True)
    ket = list(cu)
    trang_thai = {}
    het_luot_lien = 0
    with open(tep_kq, "w", encoding="utf-8") as f:
        for d in cu:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    try:
        for i, d in enumerate(ds):
            noi = d.get("noi_voi")
            tt = trang_thai.get(noi) if noi is not None and noi in trang_thai else trang_thai_moi()
            trang_thai[d["stt"] - 1] = tt
            t0 = time.time()
            r = tl.xu_ly(d["cau"], d["ho"], now, tt)
            kl, ly_do, ham = danh_gia(r, d["mong_doi"])
            ban_ghi = dict(d, ket_luan=kl, ly_do=ly_do, ham_da_goi=ham, tra_loi=r["tra_loi"], kiem_tra=r["kiem_tra"], muc=muc,
                           lan_goi_mo_hinh=json.loads(json.dumps(tung_lan_goi(r["vet"]), ensure_ascii=False, default=str)),
                           nguon=r.get("nguon_y_dinh"), ms=int((time.time() - t0) * 1000), luc=datetime.now().isoformat(timespec="seconds"),
                           vet=[[b, v if isinstance(v, (str, int, float)) else json.loads(json.dumps(v, ensure_ascii=False, default=str))]
                                for b, v in r["vet"]])
            ket.append(ban_ghi)
            with open(tep_kq, "a", encoding="utf-8") as f:
                f.write(json.dumps(ban_ghi, ensure_ascii=False, default=str) + "\n")
            viet_bao_cao(ket, tep_bc, getattr(ai, "model_dang_dung", None), muc)
            print(f"[{i + 1}/{len(ds)}] {kl:<26} {d['ho']}: {d['cau'][:60]}  → {', '.join(ham) or '-'} ({ban_ghi['ms']} ms)", flush=True)
            het_luot_lien = het_luot_lien + 1 if kl == "LỖI/HẾT LƯỢT" else 0
            con = [m for m in getattr(ai, "cac_model", []) if getattr(ai, "het_luot_den", {}).get(m, 0) <= time.time()]
            if het_luot_lien >= 3 or (getattr(ai, "cac_model", None) and not con):
                print("\nGemini báo lỗi/hết lượt liên tiếp → dừng để khỏi tốn thời gian. Hôm sau chạy: python kiem_thu_gemini.py --tiep")
                break
            if i + 1 < len(ds):
                time.sleep(a.cho)
    except KeyboardInterrupt:
        print("\nĐã dừng theo yêu cầu. Chạy tiếp: python kiem_thu_gemini.py --tiep")
    viet_bao_cao(ket, tep_bc, getattr(ai, "model_dang_dung", None), muc)
    from collections import Counter
    print("\nKẾT QUẢ:", ", ".join(f"{k}: {v}" for k, v in Counter(x["ket_luan"] for x in ket).most_common()))
    print("Thời gian:", thong_ke_thoi_gian(ket).replace("**", ""))
    print(f"Báo cáo: {tep_bc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
