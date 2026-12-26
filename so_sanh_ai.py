"""SO SÁNH CÁC AI đang có khóa trên cùng một bộ câu: ai đúng hơn, nhanh hơn. Chạy: python so_sanh_ai.py   (thêm --chi viettel để đo một AI)

Bộ câu do đội tự soạn, dữ liệu giả lập; nhãn đúng ghi sẵn trong tệp này. Mỗi AI gọi khoảng 18 lần. Kết quả ghi ra so_sanh_ai.md."""
import argparse
import io
import os
import random
import sys
import time

import doan_loai as dl
import ghi_nhieu as gn
import hoi_dap as hd
from ai_gemini import LoiAI
from ai_viettel import tao_ai_noi_tiep
from kenh_zalo import doc_bi_mat

THU_MUC = os.path.dirname(os.path.abspath(__file__))
NOI_DUNG_CK = {
    "ban_hang": ["2 to bun 1 tra da", "ck tien an sang", "em Hanh tra tien hu tieu", "tt 85k", "lay 3 ly cafe sua", "Tien com van phong", "banh mi 2 o", "co Lan oi con gui 45k",
                 "gui chi tien bun hom nay", "chuyen tien do an trua phong ke toan", "tien 5 hop com", "MUA HANG", "tien trai cay 2kg", "nhom 6 nguoi an trua"],
    "nguoi_nha": ["ME GUI CON", "con gui me tien thuoc", "Ba gui tien cho con hoc", "anh hai cho em", "qua sinh nhat chau Bi", "tien cho thang 12 vo oi", "gui ve que", "mung dam cuoi em Thao",
                  "li xi be Na", "chong gui vo tien nha", "tien hoc phi cua be"],
    "vay_muon": ["tra tien muon hom bua", "cho chi muon 5tr", "gop von quan bun", "em gui lai tien vay thang truoc", "giai ngan khoan vay", "Tuan tra tien anh cho muon"],
    "hui": ["tien hui ky 5", "hot hui", "gop hui thang 12", "dong ho thang nay"], "dat_coc": ["dat coc 30 to bun sang mai", "coc tiec 20 nguoi", "ung truoc tien dat banh", "coc truoc 500k dat com hop"],
    "hoan_tien": ["hoan tien don hang loi", "shop tra lai tien ao", "REFUND 88123", "cua hang gas hoan tien thua"],
    "tra_no": ["em tra no 2 to hom qua", "tra tien an thieu hom thu 6", "chau tra no co", "gui not tien com thieu bua truoc"],
    None: ["NGUYEN THI B chuyen tien", "chuyen khoan", "ck", "IBFT", "MBVCB.12345.abc", "gui chi", "tien", "QR", "hom nay", "ok", "chuyen nhanh NAPAS247", "abc", "thanks"]}
CAU_NOI = [
    ("nay tiền mặt được 2 triệu 3 trả tiền thịt hết 1 triệu 8 chú Bảy còn thiếu 135 ngàn", [("tien_mat", 2300000), ("chi", 1800000), ("ban_thieu", 135000)]),
    ("sáng giờ thu tiền mặt triệu rưỡi à mà bà Sáu ăn 2 tô chưa trả 80 ngàn", [("tien_mat", 1500000), ("ban_thieu", 80000)]),
    ("đưa thằng Tí 200 ngàn mua đá với 50 ngàn tiền xăng", [("chi", 200000), ("chi", 50000)]),
    ("khách quét momo 400 ngàn còn lại tiền mặt 1 triệu 7", [("vi", 400000), ("tien_mat", 1700000)]),
    ("cô Út trả nợ 85 ngàn, trả lương con Thảo 250 ngàn, tiền mặt 3 triệu mốt", [("tra_no", 85000), ("chi", 250000), ("tien_mat", 3100000)]),
    ("bán được 4 triệu mà trả tiền gas hết 450 rồi rau cỏ 300 nữa", [("tien_mat", 4000000), ("chi", 450000), ("chi", 300000)]),
    ("khách trả lại 2 phần cơm 90 ngàn, tiền điện đóng 1 triệu 150", [("tra_hang", 90000), ("chi", 1150000)]),
    ("anh Tư thiếu trăm rưỡi chị Hoa thiếu hai trăm tiền mặt được hai triệu tám", [("ban_thieu", 150000), ("ban_thieu", 200000), ("tien_mat", 2800000)])]
CAU_LA = [("rồi bên em ăn chia sao với chị", "phi"), ("lỡ em đem số của chị đi nói cho người ta thì sao", "ai_xem"), ("coi chừng xài cái này mai mốt mấy ông thuế xuống hỏi", "bao_thue"),
          ("chị già rồi bấm không rành", "goi_lai"), ("ai đứng sau cái này vậy em", "nguoi_that"), ("quán chị hai mẹ con bán thì cả hai coi được không", "nguoi_nha"), ("chào em", None)]


def do(ai, nghi):
    """Trả dict(kết quả từng phần) của một AI."""
    kq, cau = {}, [(c, k) for k, v in NOI_DUNG_CK.items() for c in v]
    random.Random(7).shuffle(cau)
    dl._bo_nho.clear()
    t = time.time()
    doan = dl.doan_ai([c for c, _ in cau], ai, 40.0)
    kq["doan"] = (sum(a == b for a, (_, b) in zip(doan, cau)), len(cau), time.time() - t)
    dung, tg = 0, []
    for c, mong in CAU_NOI:
        time.sleep(nghi)
        t = time.time()
        r = gn.tach_bang_ai(c, ai, 20.0)
        tg.append(time.time() - t)
        dung += bool(r) and sorted((x["loai"], x["so_tien"]) for x in r) == sorted(mong)
    kq["tach"] = (dung, len(CAU_NOI), sum(tg) / len(tg))
    dung, tg = 0, []
    for c, mong in CAU_LA:
        time.sleep(nghi)
        t = time.time()
        dung += hd.chon_bang_ai(c, ai, 15.0) == mong
        tg.append(time.time() - t)
    kq["la"] = (dung, len(CAU_LA), sum(tg) / len(tg))
    anh = os.path.join(THU_MUC, "mau_demo", "anh_lich_su_Ngan_hang_E.png")
    if os.path.exists(anh):
        t = time.time()
        try:
            with open(anh, "rb") as f:
                r = ai.doc_anh_bill(f.read(), "image/png", cho_toi_da=40)
            so = sorted(int(x.get("so_tien") or 0) for x in (r.get("giao_dich") or r.get("cac_khoan") or []))
            kq["anh"] = (sum(a == b for a, b in zip(so, [45000, 60000, 90000, 120000, 145000, 200000])), 6, time.time() - t)
        except LoiAI as e:
            kq["anh"] = (0, 6, time.time() - t)
            print(f"  đọc ảnh lỗi: {e}")
    return kq


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--chi", help="claude | viettel | gemini")
    ap.add_argument("--nghi", type=float, default=2.0, help="giây nghỉ giữa hai lần gọi (gói miễn phí giới hạn số lần mỗi phút)")
    a = ap.parse_args()
    khoa = dict(claude=doc_bi_mat("ANTHROPIC_API_KEY"), viettel=doc_bi_mat("VIETTEL_API_KEY"), gemini=doc_bi_mat("GEMINI_API_KEY"), tran_usd_ngay=doc_bi_mat("CLAUDE_TRAN_USD_NGAY"))
    dong = ["| AI | Đoán loại tiền (60 câu) | Tách câu nói (8 câu) | Câu hỏi lạ (7 câu) | Đọc ảnh (6 khoản) | Giây mỗi câu nói |", "|---|---|---|---|---|---|"]
    cau = [(c, k) for k, v in NOI_DUNG_CK.items() for c in v]
    dong.append(f"| Chỉ quy tắc, không AI | {sum(dl.doan_quy_tac(c) == k for c, k in cau)}/60 | "
                f"{sum(bool(r := gn.tach_bang_quy_tac(c)) and [(x['loai'], x['so_tien']) for x in r] == m for c, m in CAU_NOI)}/8 | "
                f"{sum(hd.tim(__import__('kenh_zalo').chuan_lenh(c), c) == m for c, m in CAU_LA)}/7 | không đọc được | 0 |")
    for ten in ("claude", "viettel", "gemini"):
        if a.chi and ten != a.chi or not khoa.get(ten):
            continue
        ai = tao_ai_noi_tiep({ten: khoa[ten], "tran_usd_ngay": khoa.get("tran_usd_ngay")})
        duoc, mo_ta = ai.kiem_tra() if ai else (False, "không tạo được")
        print(f"{ten}: {mo_ta}", flush=True)
        if not duoc:
            continue
        k = do(ai, a.nghi)
        ten_mh = getattr(ai, "model_dang_dung", None) or getattr(ai, "model", None) or ten
        o = lambda x: f"{k[x][0]}/{k[x][1]}" if x in k else "chưa đo"  # noqa: E731
        dong.append(f"| {ten} ({ten_mh}) | {o('doan')} | {o('tach')} | {o('la')} | {o('anh')} | {k['tach'][2]:.1f} |".replace(".", ",") if False else
                    f"| {ten} ({ten_mh}) | {o('doan')} | {o('tach')} | {o('la')} | {o('anh')} | {k['tach'][2]:.1f} |")
        print(dong[-1], flush=True)
    noi = "# So sánh AI\n\nBộ câu do đội tự soạn, dữ liệu giả lập, đo lúc " + time.strftime("%H:%M ngày %d/%m/%Y") + ".\n\n" + "\n".join(dong) + "\n"
    with io.open(os.path.join(THU_MUC, "so_sanh_ai.md"), "w", encoding="utf-8") as f:
        f.write(noi)
    print("\n" + noi)


if __name__ == "__main__":
    main()