"""MÃ QR QUẦY IN ĐƯỢC – chuẩn VietQR (EMVCo), ghi chú in sẵn "TIEN HANG".

Vì sao: tầng 2 và tầng 3 của tách bạch tiền hàng dựa vào việc khách QUÉT mã ở quầy (app ngân hàng tự điền ghi chú TIEN HANG,
hoặc tiền đi qua số phụ tiền hàng). Trước đây bot chỉ nói số phụ bằng chữ → chủ hộ không có gì để dán ở quầy. Giờ Xì Mi tạo
ảnh mã QR theo đúng chuẩn mọi app ngân hàng Việt Nam đọc được, cùng một trang in khổ A4.

Chuỗi mã (EMVCo Merchant-Presented, hồ sơ VietQR của NAPAS):
  00 02 "01"                    phiên bản
  01 02 "11"                    mã tĩnh (dán quầy, khách tự nhập số tiền)
  38 ..  00 "A000000727"        định danh VietQR (NAPAS)
         01 ..  00 BIN ngân hàng (6 số)  01 số tài khoản (số phụ tiền hàng nếu ngân hàng có)
         02 "QRIBFTTA"          dịch vụ chuyển nhanh tới tài khoản
  53 03 "704"                   tiền Việt Nam
  58 02 "VN"
  62 ..  08 "TIEN HANG"         nội dung chuyển khoản điền sẵn
  63 04 CRC16-CCITT (0x1021, khởi đầu 0xFFFF) tính trên toàn chuỗi, kể cả "6304"

Ba ngân hàng giả lập dùng BIN giả (999001…) → mã demo KHÔNG chuyển được tiền thật trong app ngân hàng thật (cố ý).
Muốn thử với tài khoản thật của chính mình: python ma_qr.py --bin <BIN ngân hàng> --stk <số tài khoản> --ten "TÊN"
"""
import argparse
import base64
import html
import io
import os
import re
import sys

THU_MUC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THU_MUC)

BIN_GIA_LAP = {"a": "999001", "b": "999002", "c": "999003"}  # BIN giả: không trùng ngân hàng thật nào
GUID_VIETQR = "A000000727"
DICH_VU_CHUYEN_TK = "QRIBFTTA"

try:
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # thiếu thư viện: bot vẫn chạy, chỉ báo số phụ bằng chữ
    qrcode = None


def _truong(ma, gia_tri):
    gia_tri = str(gia_tri)
    if len(gia_tri) > 99:
        raise ValueError(f"trường {ma} dài quá 99 ký tự")
    return f"{ma}{len(gia_tri):02d}{gia_tri}"


def crc16_ccitt(du_lieu: str) -> str:
    crc = 0xFFFF
    for b in du_lieu.encode("utf-8"):
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return f"{crc:04X}"


def chuoi_vietqr(bin_nh: str, so_tk: str, ghi_chu: str = "TIEN HANG", so_tien: int | None = None) -> str:
    if not (str(bin_nh).isdigit() and len(str(bin_nh)) == 6):
        raise ValueError("BIN ngân hàng phải là 6 chữ số")
    if not (str(so_tk).isdigit() and 6 <= len(str(so_tk)) <= 19):
        raise ValueError("số tài khoản phải là 6–19 chữ số")
    ghi_chu = "".join(c for c in ghi_chu.upper() if c.isalnum() or c == " ")[:25]  # app ngân hàng chỉ nhận chữ không dấu
    tk = _truong("00", bin_nh) + _truong("01", so_tk)
    s = (_truong("00", "01") + _truong("01", "11" if so_tien is None else "12")
         + _truong("38", _truong("00", GUID_VIETQR) + _truong("01", tk) + _truong("02", DICH_VU_CHUYEN_TK))
         + _truong("53", "704") + (_truong("54", int(so_tien)) if so_tien else "") + _truong("58", "VN")
         + (_truong("62", _truong("08", ghi_chu)) if ghi_chu else ""))
    s += "6304"
    return s + crc16_ccitt(s)


def doc_chuoi(s: str) -> dict:
    """Tách chuỗi EMV thành {mã: giá trị} (lồng nhau cho 38, 62) – dùng để kiểm thử và để chủ hộ kiểm lại mã."""
    def tach(x):
        out, i = {}, 0
        while i < len(x):
            ma, dai = x[i:i + 2], int(x[i + 2:i + 4])
            out[ma] = x[i + 4:i + 4 + dai]
            i += 4 + dai
        return out
    d = tach(s)
    for k in ("38", "62"):
        if k in d:
            d[k] = tach(d[k])
            if k == "38" and "01" in d[k]:
                d[k]["01"] = tach(d[k]["01"])
    return d


def crc_dung(s: str) -> bool:
    return len(s) > 8 and s[-8:-4] == "6304" and crc16_ccitt(s[:-4]) == s[-4:]


# ------------------------------------------------------------------ ảnh QR gửi qua Zalo (mã đòi nợ)
# Zalo Bot chỉ gửi ảnh bằng ĐƯỜNG DẪN CÔNG KHAI (máy chủ Zalo tự tải ảnh về), bot chạy trên laptop thì Zalo không với tới ảnh trên
# máy. Nên Xì Mi tự tạo CHUỖI VietQR (có số tiền, nội dung), rồi nhờ dịch vụ tạo ảnh QR công khai vẽ chuỗi đó thành ảnh PNG; Zalo
# tải ảnh từ dịch vụ đó. Đã thử 24/12/2026: hai dịch vụ dưới đây trả PNG ngay, nhận mọi chuỗi (kể cả BIN giả của bản demo). Ảnh
# VietQR có logo (img.vietqr.io) KHÔNG dùng: nay trả SVG (Zalo khó hiện) và báo lỗi với BIN giả. Dịch vụ thấy được nội dung mã
# (số tài khoản, số tiền, nội dung) – đúng những gì người trả nợ vẫn thấy khi quét, không có tên khách hay dữ liệu khác.
DICH_VU_ANH_QR = ("https://api.qrserver.com/v1/create-qr-code/?size=600x600&margin=16&format=png&data={}",
                  "https://quickchart.io/qr?size=600&margin=2&format=png&text={}")


def url_anh_qr(chuoi: str) -> list[str]:
    """Các đường dẫn ảnh PNG của mã QR (thử lần lượt: dịch vụ đầu lỗi thì dùng dịch vụ sau)."""
    from urllib.parse import quote
    return [m.format(quote(chuoi, safe="")) for m in DICH_VU_ANH_QR]


def png_ma_qr(chuoi, dong_tren, dong_duoi):
    """Ảnh PNG (bytes) của mã QR tạo ngay trên máy, gửi thẳng qua Zalo (sendPhoto nhận tệp ≤ 10 MB) – không nhờ dịch vụ ngoài nào thấy số tài
    khoản. Máy thiếu thư viện qrcode → None."""
    if qrcode is None:
        return None
    b = io.BytesIO()
    anh_ma_qr(chuoi, dong_tren, dong_duoi).save(b, format="PNG")
    return b.getvalue()


# Mã BIN (NAPAS) của một số ngân hàng hay dùng – để chủ hộ khai tài khoản thật bằng tên viết tắt. Không có trong bảng thì ghi BIN.
BIN_NGAN_HANG = {"ACB": "970416", "VCB": "970436", "VIETCOMBANK": "970436", "VIETINBANK": "970415", "CTG": "970415",
                 "BIDV": "970418", "TCB": "970407", "TECHCOMBANK": "970407", "MB": "970422", "MBBANK": "970422",
                 "VPB": "970432", "VPBANK": "970432", "TPB": "970423", "TPBANK": "970423", "VIB": "970441", "SHB": "970443",
                 "SEABANK": "970440", "AGRIBANK": "970405", "SACOMBANK": "970403", "STB": "970403", "HDBANK": "970437",
                 "NAMABANK": "970428", "NAB": "970428"}


def doc_tk_that(s):
    """'ACB 123456789 NGUYEN VAN HUNG' hoặc '970416|123456789|NGUYEN VAN HUNG' → dict(bin, stk, ten, ten_nh). Sai → None.
    Chỉ đọc từ secrets.toml / biến môi trường (XI_MI_TK_THAT) – không lưu vào tệp nào khác, không đưa lên GitHub."""
    from tri_thuc import bo_dau
    phan = [x for x in re.split(r"[|;,\s]+", str(s or "").strip()) if x]
    if len(phan) < 2:
        return None
    ma = bo_dau(phan[0]).upper().replace(" ", "")
    bin_nh = ma if ma.isdigit() and len(ma) == 6 else BIN_NGAN_HANG.get(ma)
    stk = re.sub(r"\D", "", phan[1])
    if not bin_nh or not 6 <= len(stk) <= 19:
        return None
    ten = bo_dau(" ".join(phan[2:])).upper().strip()
    ten_nh = next((k for k, v in BIN_NGAN_HANG.items() if v == bin_nh and len(k) <= 5), None) or ma
    return dict(bin=bin_nh, stk=stk, ten=ten, ten_nh=ten_nh if not ma.isdigit() else (ten_nh or f"ngân hàng {bin_nh}"))


# ------------------------------------------------------------------ ảnh in được
_PHONG = [os.path.join(THU_MUC, "fonts", "DejaVuSans.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
          r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
          "/Library/Fonts/Arial.ttf"]
_PHONG_DAM = [os.path.join(THU_MUC, "fonts", "DejaVuSans-Bold.ttf"), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]


def _phong(co, dam=False):
    """Phông có dấu tiếng Việt; không có thì (None) → in chữ không dấu bằng phông mặc định."""
    for p in (_PHONG_DAM if dam else _PHONG):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, co), True
            except OSError:
                continue
    return ImageFont.load_default(), False


def anh_ma_qr(chuoi: str, dong_tren: list[str], dong_duoi: list[str]) -> "Image.Image":
    """Ảnh PNG khổ đứng: tiêu đề, mã QR, các dòng thông tin. Nền trắng, chữ đen (in máy in thường, in đen trắng vẫn quét được)."""
    from tri_thuc import bo_dau
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    q.add_data(chuoi)
    q.make(fit=True)
    ma = q.make_image(fill_color="black", back_color="white").convert("RGB")
    rong = max(ma.width, 900)
    f_to, co_dau = _phong(40, dam=True)
    f_nho, _ = _phong(28)
    sua = (lambda x: x) if co_dau else (lambda x: bo_dau(x).upper())
    nhap = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    for co in range(40, 22, -2):  # tiêu đề dài (tên ngân hàng dài) → thu nhỏ chữ cho vừa, chừa lề 40 px mỗi bên
        if not co_dau or nhap.textlength(sua(dong_tren[0]), font=f_to) <= rong - 80:
            break
        f_to, _ = _phong(co, dam=True)
    cao_dong_to, cao_dong = 56, 42
    cao = 40 + cao_dong_to * len(dong_tren) + ma.height + cao_dong * len(dong_duoi) + 40
    anh = Image.new("RGB", (rong, cao), "white")
    v = ImageDraw.Draw(anh)
    y = 40
    for i, d in enumerate(dong_tren):
        f = f_to if i == 0 else f_nho
        w = v.textlength(sua(d), font=f)
        v.text(((rong - w) / 2, y), sua(d), fill="black", font=f)
        y += cao_dong_to
    anh.paste(ma, ((rong - ma.width) // 2, y))
    y += ma.height
    for d in dong_duoi:
        w = v.textlength(sua(d), font=f_nho)
        v.text(((rong - w) / 2, y), sua(d), fill="black", font=f_nho)
        y += cao_dong
    return anh


def tao_ma_quay(ma_ho, thu_muc_ra, ds_tai_khoan, ten_quay, ghi_chu="TIEN HANG"):
    """ds_tai_khoan: [dict(nh, ten (tên ngân hàng), stk, so_phu)] – như KetNoiNganHang.so_phu(). Ghi <thu_muc_ra>/<ho>_<nh>.png và
    <ho>.html (trang in A4). Trả dict(anh=[đường dẫn png], trang_in=đường dẫn html, chuoi={nh: chuỗi VietQR}) hoặc None nếu
    máy thiếu thư viện qrcode."""
    if qrcode is None:
        return None
    os.makedirs(thu_muc_ra, exist_ok=True)
    anh, chuoi, khoi = [], {}, []
    for x in ds_tai_khoan:
        bin_nh = BIN_GIA_LAP.get(x["nh"])
        if not bin_nh:
            continue
        so = x.get("so_phu") or x["stk"]
        s = chuoi_vietqr(bin_nh, so, ghi_chu)
        chuoi[x["nh"]] = s
        tren = [f"QUÉT ĐỂ TRẢ TIỀN – {x['ten']}", ten_quay]
        duoi = ([f"Số phụ tiền hàng: {so}", f"(tiền về tài khoản {x['stk']})"] if x.get("so_phu")
                else [f"Số tài khoản: {so}"]) + [f"Nội dung tự điền: {ghi_chu}", "Bản demo – BIN giả, không chuyển tiền thật"]
        img = anh_ma_qr(s, tren, duoi)
        duong = os.path.join(thu_muc_ra, f"{ma_ho}_{x['nh']}.png")
        img.save(duong)
        anh.append(duong)
        b = io.BytesIO()
        img.save(b, format="PNG")
        khoi.append(f'<div class="the"><img alt="Mã QR {html.escape(x["ten"])}" src="data:image/png;base64,'
                    f'{base64.b64encode(b.getvalue()).decode()}"></div>')
    trang = os.path.join(thu_muc_ra, f"{ma_ho}.html")
    with open(trang, "w", encoding="utf-8") as f:
        f.write(f"""<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8"><title>Mã QR quầy – {html.escape(ten_quay)}</title>
<style>@page{{size:A4;margin:12mm}}body{{font-family:Arial,sans-serif;margin:0}}h1{{font-size:16pt;margin:0 0 6mm}}
.the{{break-inside:avoid;page-break-inside:avoid;text-align:center;margin:0 0 8mm}}.the img{{width:120mm;border:1px dashed #999}}
p{{font-size:10pt;color:#333}}</style></head><body><h1>Mã QR quầy – {html.escape(ten_quay)}</h1>
<p>In và dán ở quầy. Khách quét bằng app ngân hàng bất kỳ: app tự điền nội dung “{ghi_chu}” → Xì Mi biết đó là tiền hàng.
Người nhà chuyển tiền thì dùng số tài khoản, không quét mã này.</p>{''.join(khoi)}</body></html>""")
    return dict(anh=anh, trang_in=trang, chuoi=chuoi)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Tạo mã QR quầy VietQR có ghi chú TIEN HANG")
    ap.add_argument("--ho", choices=["lan", "tam", "hoa"], help="hộ mẫu (dùng 3 ngân hàng giả lập)")
    ap.add_argument("--bin", help="BIN 6 số của ngân hàng THẬT (thử với tài khoản của chính mình)")
    ap.add_argument("--stk", help="số tài khoản thật")
    ap.add_argument("--ten", default="", help="tên hiện trên ảnh")
    ap.add_argument("--ghi-chu", default="TIEN HANG")
    ap.add_argument("--ra", default=os.path.join(THU_MUC, "du_lieu_zalo", "ma_qr_quay"))
    a = ap.parse_args(argv)
    if qrcode is None:
        print("Thiếu thư viện: pip install qrcode pillow")
        return 1
    if a.bin and a.stk:
        s = chuoi_vietqr(a.bin, a.stk, a.ghi_chu)
        os.makedirs(a.ra, exist_ok=True)
        duong = os.path.join(a.ra, f"that_{a.stk[-4:]}.png")
        anh_ma_qr(s, ["QUÉT ĐỂ TRẢ TIỀN", a.ten or ""], [f"Số tài khoản: {a.stk}", f"Nội dung tự điền: {a.ghi_chu}"]).save(duong)
        print(f"Chuỗi VietQR: {s}\nẢnh: {duong}")
        return 0
    if a.ho:
        from du_lieu import HO_MAU
        from open_api_gia_lap import TAI_KHOAN_NH, TK_DINH_DANH, ten_nh
        ds = [dict(nh=nh, ten=ten_nh(nh), stk=stk, so_phu=TK_DINH_DANH[a.ho].get(nh)) for nh, stk in TAI_KHOAN_NH[a.ho].items()]
        h = HO_MAU[a.ho]
        kq = tao_ma_quay(a.ho, a.ra, ds, f"{h['nghe']} {h['goi']} {h['ten'].split()[-1]}")
        print("\n".join(kq["anh"] + [kq["trang_in"]]))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
