"""PHIẾU LIÊN KẾT CHO BAN GIÁM KHẢO – tạo lại Phieu_lien_ket_demo_BGK.pdf từ dữ liệu trong code (không sửa tay tệp PDF).

Phiếu cũ còn ghi "Trợ lý Ngân hàng Demo" (bản Vòng 2). Bản này theo sản phẩm hiện tại: bot Xì Mi là BÊN THỨ BA, đọc tiền vào ở
Ngân hàng A, B, C qua Open API; mỗi vai có sẵn câu thử đúng điểm mạnh của hộ đó.

Chạy:  python tao_phieu_lien_ket.py            → phieu_lien_ket_demo_BGK.html + Phieu_lien_ket_demo_BGK.pdf
       python tao_phieu_lien_ket.py --chi-html → chỉ tạo HTML (mở bằng trình duyệt → In → Lưu thành PDF)
"""
import argparse
import html
import os
import shutil
import subprocess
import sys

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)

from du_lieu import HO_MAU  # noqa: E402
from ket_noi_ngan_hang import KET_NOI_MAC_DINH  # noqa: E402
from lien_ket import HO_LIEN_KET  # noqa: E402
from open_api_gia_lap import TAI_KHOAN_NH, ten_nh  # noqa: E402

TEN_BOT = "Xì Mi"
MAT_KHAU_DEMO = "Demo@2026"
# Câu thử theo vai: mỗi hộ khoe đúng một điểm của sản phẩm
CAU_THU = {
    "lan": ["“thuế năm nay” → doanh thu còn dưới 1 tỷ (em chỉ thấy Ngân hàng A, B)",
            "“kết nối ngân hàng C” → nhận mã qua tin nhắn (bước 4) → hỏi lại “thuế năm nay”: cộng cả C là vượt 1 tỷ",
            "“xem khoản chưa rõ” → khoản 2 triệu mẹ chuyển tối 27/12: nhắn 3 để loại khỏi doanh thu"],
    "tam": ["“tách tiền hàng” → tiền hàng chắc chắn / theo mã QR / tạm tính / không phải tiền hàng",
            "“tiền mặt hôm nay 1tr2” → ngân hàng không thấy tiền mặt, em cộng vào doanh thu",
            "“danh sách giải trình” → từng khoản không tính doanh thu, kèm lý do và mã giao dịch"],
    "hoa": ["“thuế năm nay” → tiền Shopee trả vẫn cộng vào doanh thu (ngưỡng 1 tỷ tính mọi kênh bán), rồi trừ phần thuế sàn đã khấu trừ",
            "“mã QR quầy” → mã in dán quầy, ghi chú TIEN HANG",
            "“sáng giờ bán được nhiêu”, “khoản 150 ngàn vô chưa”"],
}


def _sdt(s):
    return f"{s[:4]} {s[4:7]} {s[7:]}"


def _ma(m):
    return f"{m[:3]}-{m[3:]}"


def the_vai(ma):
    h, lk = HO_MAU[ma], HO_LIEN_KET[ma]
    da_noi = [ten_nh(x) for x in KET_NOI_MAC_DINH[ma]]
    chua = [ten_nh(x) for x in TAI_KHOAN_NH[ma] if x not in KET_NOI_MAC_DINH[ma]]
    buoc = [f"Mở Zalo, nhắn bất kỳ cho bot <b>{TEN_BOT}</b> (quét mã QR của đội).",
            "Bot mời chọn 1 trong 3 ngân hàng để cho xem (khách thật làm vậy). Giám khảo nhắn luôn <b>mã vào thẳng</b> bên phải "
            "(chữ hoa hay thường đều được) để vào đúng vai.",
            f"Bot báo đã liên kết, đang xem tiền vào ở <b>{', '.join(html.escape(x) for x in da_noi)}</b>. Hỏi thử:"
            "<ul>" + "".join(f"<li>{html.escape(c)}</li>" for c in CAU_THU[ma]) + "</ul>"]
    if chua:
        n = chua[0]
        nh_chua = next(x for x in TAI_KHOAN_NH[ma] if x not in KET_NOI_MAC_DINH[ma])
        stk = TAI_KHOAN_NH[ma][nh_chua]
        cach = {"c": f"bot hỏi số tài khoản → nhắn <b>{stk[:4]} {stk[4:7]} {stk[7:]}</b> → {html.escape(n)} nhắn <b>mã 6 số</b> tới "
                     "điện thoại (xem <b>điện thoại giả lập</b> trên laptop của đội, app Tin nhắn) → nhắn mã vào Zalo",
                "b": "bot hỏi số điện thoại → nhắn số bên phải → app Ngân hàng B trên <b>điện thoại giả lập</b> hiện yêu cầu → chọn đúng "
                     "<b>số khớp</b> bot gửi, nhập PIN <b>123456</b>",
                "a": "bot gửi <b>đường dẫn</b> → bấm trên laptop của đội → app Ngân hàng A mở trên <b>điện thoại giả lập</b> → vân tay → "
                     "<b>Đồng ý</b>"}[nh_chua]
        buoc.append(f"Kết nối <b>{html.escape(n)}</b>: nhắn “kết nối {html.escape(n.lower())}” → {cach} → bot báo đã kết nối.")
    return f"""<section class="the">
<div class="trai"><h2>Bạn đóng vai: {html.escape(h['ten'])} – {html.escape(h['nghe'].lower())}</h2>
<ol>{''.join(f'<li>{b}</li>' for b in buoc)}</ol>
<p class="nho">{TEN_BOT} là bên thứ ba: chỉ được <b>xem</b> tiền vào ở ngân hàng chủ hộ cho phép (Thông tư 64, tối đa 180 ngày), không chuyển
tiền, không bao giờ hỏi mật khẩu, mã PIN hay mã chuyển tiền. Thôi cho xem: nhắn “thu hồi ngân hàng …”; gỡ Zalo: nhắn “hủy liên kết”.</p></div>
<div class="phai"><div class="nhan">Số điện thoại</div><div class="so">{_sdt(lk['sdt'])}</div>
<div class="nhan">Mã vào thẳng (giám khảo)</div><div class="ma">{_ma(lk['ma_phieu'])}</div>
<div class="chan">Đội Xì Mi · AIC 2026<br>Ngân hàng A, B, C là giả định,<br>dữ liệu giả lập</div></div>
</section>"""


def trang():
    return f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Phiếu liên kết demo – {TEN_BOT}</title>
<style>
@page {{ size: A4; margin: 9mm 10mm; }}
body {{ font-family: Arial, "Segoe UI", sans-serif; color: #1d2433; margin: 0; }}
.the {{ display: flex; gap: 5mm; border: 1px dashed #9aa3b5; border-radius: 3mm; padding: 4mm 5mm; margin-bottom: 4mm;
        break-inside: avoid; page-break-inside: avoid; }}
.trai {{ flex: 1; }}
h2 {{ font-size: 13pt; margin: 0 0 1.5mm; }}
ol {{ margin: 0 0 1.5mm; padding-left: 5mm; font-size: 8.6pt; line-height: 1.32; }}
ol li {{ margin-bottom: 0.6mm; }}
ul {{ margin: 0.5mm 0 0; padding-left: 4mm; }}
.nho {{ font-size: 7.4pt; color: #4a5468; margin: 0; line-height: 1.3; }}
.phai {{ width: 52mm; background: #fff6e0; border-radius: 2.5mm; padding: 3mm; text-align: center;
         display: flex; flex-direction: column; justify-content: center; }}
.nhan {{ font-size: 7.5pt; color: #4a5468; margin-top: 1.5mm; }}
.so {{ font-size: 15pt; font-weight: 700; letter-spacing: 0.3mm; }}
.ma {{ font-size: 21pt; font-weight: 700; letter-spacing: 1mm; color: #14213d; }}
.chan {{ font-size: 7pt; color: #4a5468; margin-top: 2.5mm; line-height: 1.3; }}
</style></head><body>
{''.join(the_vai(m) for m in ("lan", "tam", "hoa"))}
</body></html>"""


def tim_chrome():
    for p in (shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chrome"), shutil.which("msedge"),
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"):
        if p and os.path.exists(p):
            return p
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tạo phiếu liên kết demo cho ban giám khảo")
    ap.add_argument("--chi-html", action="store_true")
    a = ap.parse_args(argv)
    duong_html = os.path.join(THU_MUC, "phieu_lien_ket_demo_BGK.html")
    with open(duong_html, "w", encoding="utf-8") as f:
        f.write(trang())
    print(f"HTML: {duong_html}")
    if a.chi_html:
        return 0
    chrome = tim_chrome()
    if not chrome:
        print("Không thấy Chrome/Edge → mở tệp HTML bằng trình duyệt, bấm In → Lưu thành PDF (khổ A4, lề mặc định).")
        return 0
    duong_pdf = os.path.join(THU_MUC, "Phieu_lien_ket_demo_BGK.pdf")
    lenh = [chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={duong_pdf}",
            "file:///" + duong_html.replace("\\", "/").lstrip("/")]
    if sys.platform.startswith("linux"):
        lenh.insert(1, "--no-sandbox")
    subprocess.run(lenh, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    print(f"PDF: {duong_pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
