"""Địa chỉ mạng của bản demo – MỘT chỗ đặt, bot Zalo, app ngân hàng giả lập và API HTTP cùng đọc.

Có hai địa chỉ:
- Trang ngân hàng (app ngân hàng giả lập, cổng 8502): đường dẫn "kết nối ngân hàng" bot gửi mở trang này.
- Hòm thư của Xì Mi (cổng 8503, chạy chung với bot): ngân hàng chuyển khách về đây kèm mã ủy quyền (redirect_uri). Đây không
  phải website: chỉ nhận mã rồi hiện một dòng "quay lại Zalo".

Mặc định "localhost": chỉ bấm được trên chính laptop chạy demo. Muốn bấm từ điện thoại cùng Wi-Fi: trước khi chạy đặt
XI_MI_DIA_CHI = địa chỉ IPv4 của laptop (xem bằng lệnh ipconfig), ví dụ 192.168.1.23. Bot và app ngân hàng phải cùng một giá
trị (chay_demo_zalo.bat mở cả hai nên chỉ cần đặt ở đó): ngân hàng chỉ chuyển khách về đúng địa chỉ hòm thư đã đăng ký.
"""
import os

CONG_NGAN_HANG = 8502
CONG_HOM_THU = 8503
DUONG_HOM_THU = "/ngan-hang/ve"


def may():
    return (os.environ.get("XI_MI_DIA_CHI") or "localhost").strip()


def cong_hom_thu():
    return int(os.environ.get("XI_MI_CONG_HOM_THU") or CONG_HOM_THU)


def url_ngan_hang():
    return (os.environ.get("XI_MI_URL_NGAN_HANG") or f"http://{may()}:{CONG_NGAN_HANG}").strip().rstrip("/")


def url_hom_thu():
    return (os.environ.get("XI_MI_URL_HOM_THU") or f"http://{may()}:{cong_hom_thu()}{DUONG_HOM_THU}").strip()
