"""HÒM THƯ CỦA XÌ MI – địa chỉ ngân hàng chuyển khách về sau khi khách bấm Đồng ý / Từ chối (redirect_uri, Thông tư 64 Phụ lục 01
mục 3, bước 2.2). Không phải website: chỉ có MỘT đường /ngan-hang/ve, nhận mã ủy quyền rồi hiện một dòng "quay lại Zalo".

Chạy chung với bot (kenh_zalo.py tự mở khi bật bot ở chế độ bên thứ ba), cổng 8503. Luồng:
  trình duyệt khách mở  http://<máy>:8503/ngan-hang/ve?code=…&state=…   (ngân hàng bảo trình duyệt mở, khách không bấm gì)
  → hòm thư bỏ (code, state) vào hộp chờ trong kho dữ liệu (ket_noi_ngan_hang.nhan_chuyen_ve)
  → trả trang "Xì Mi đã nhận, quay lại Zalo"
  → lịch nền của bot (vài giây một lần) đọc hộp chờ: kiểm state, đổi mã + code_verifier lấy vé, báo khách trên Zalo.
Hòm thư KHÔNG tự đổi mã lấy vé, không đọc dữ liệu ngân hàng, không trả gì ngoài trang ngắn đó.

Chạy riêng để thử: python hom_thu_xi_mi.py   (dùng kho du_lieu_zalo/ như bot)
"""
import html
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from dia_chi_demo import DUONG_HOM_THU, cong_hom_thu
from ket_noi_ngan_hang import REDIRECT_URI, nhan_chuyen_ve

TRANG = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Xì Mi</title>
<style>body{{margin:0;padding:0 16px;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:#F4F6F8;color:#1B2430}}
.k{{max-width:420px;margin:12vh auto;background:#fff;border-radius:16px;padding:28px 24px;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.d{{font-size:13px;color:#0E7C66;font-weight:600;letter-spacing:.02em}} h1{{font-size:21px;margin:8px 0 10px}}
p{{line-height:1.6;margin:0 0 12px;color:#3A4654}} .n{{display:block;text-align:center;background:#0068FF;color:#fff;
text-decoration:none;padding:12px;border-radius:10px;font-weight:600;margin-top:16px}} .g{{font-size:12px;color:#7A8694}}</style>
</head><body><div class="k"><div class="d">XÌ MI · TRỢ LÝ TRÊN ZALO</div><h1>{tieu_de}</h1><p>{noi_dung}</p>{nut}
<p class="g">Đây chỉ là địa chỉ nhận kết quả từ ngân hàng. Xì Mi không có trang web để đăng nhập: không nhập mật khẩu ở đây.</p>
</div></body></html>"""


def trang(tieu_de, noi_dung):
    lk = (os.environ.get("XI_MI_LINK_ZALO") or "").strip()
    nut = f'<a class="n" href="{html.escape(lk)}">Quay lại Zalo</a>' if lk.startswith("https://") else ""
    return TRANG.format(tieu_de=html.escape(tieu_de), noi_dung=noi_dung, nut=nut).encode("utf-8")


def _xu_ly(kho, duong):
    """Đường dẫn trình duyệt mở → (mã HTTP, trang). Hàm thuần, kiểm thử gọi thẳng không cần mở cổng."""
    u = urlsplit(duong)
    if u.path != DUONG_HOM_THU:
        return 404, trang("Không có trang này", "Xì Mi chỉ nhận kết quả ngân hàng gửi về ở địa chỉ đã đăng ký.")
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    if not nhan_chuyen_ve(kho, REDIRECT_URI + "?" + u.query):
        return 400, trang("Đường dẫn không hợp lệ", "Thiếu thông tin ngân hàng gửi về. Mở lại Zalo, nhắn Xì Mi "
                                                   "<b>kết nối ngân hàng</b> để làm lại.")
    cho = ((kho.doc().get("xi_mi") or {}).get("cho") or {})
    if q.get("state") not in cho:
        return 200, trang("Đường dẫn đã dùng hoặc đã hết hạn", "Xì Mi không nhận ra lần kết nối này (đường dẫn chỉ dùng 1 lần, "
                                                              "trong 10 phút). Mở lại Zalo, nhắn <b>kết nối ngân hàng</b> để "
                                                              "lấy đường dẫn mới.")
    if q.get("error"):
        return 200, trang("Bạn đã không đồng ý", "Xì Mi không xem được gì ở ngân hàng này. Mở lại Zalo để tiếp tục.")
    return 200, trang("Xong rồi, quay lại Zalo nha", "Xì Mi đã nhận kết quả từ ngân hàng. Mở lại Zalo: trong vài giây Xì Mi "
                                                    "báo đã kết nối được chưa. Có thể đóng trang này.")


class HomThu:
    """Máy nhận nhỏ chạy trong một luồng phụ. kho: MayChu dùng chung với bot."""

    def __init__(self, kho, cong=None, may="0.0.0.0"):
        self.kho = kho
        kho_ = kho

        class XuLy(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                ma, noi_dung = _xu_ly(kho_, self.path)
                self.send_response(ma)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")  # mã ủy quyền nằm trên địa chỉ: không để lộ qua Referer
                self.end_headers()
                self.wfile.write(noi_dung)

            def log_message(self, *a):  # không in địa chỉ (có mã ủy quyền) ra màn hình
                pass

        self.may_chu = ThreadingHTTPServer((may, cong_hom_thu() if cong is None else cong), XuLy)
        self.cong = self.may_chu.server_address[1]

    def bat(self):
        threading.Thread(target=self.may_chu.serve_forever, daemon=True).start()
        return self

    def tat(self):
        self.may_chu.shutdown()
        self.may_chu.server_close()


if __name__ == "__main__":
    from may_chu_gia_lap import MayChu
    from kenh_zalo import THU_MUC_DL
    h = HomThu(MayChu(os.environ.get("THU_MUC_MAY_CHU_DEMO") or THU_MUC_DL))
    print(f"Hòm thư Xì Mi: cổng {h.cong}, địa chỉ đã đăng ký với ngân hàng: {REDIRECT_URI}. Ctrl+C để dừng.", flush=True)
    try:
        h.may_chu.serve_forever()
    except KeyboardInterrupt:
        h.tat()
