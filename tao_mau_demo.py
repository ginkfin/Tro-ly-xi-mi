"""TẠO HAI TỆP MẪU cho màn "một hộ dùng 5 ngân hàng" (dữ liệu 100% giả lập, tên người đặt ngẫu nhiên):

- mau_demo/sao_ke_Ngan_hang_D.xlsx   : sao kê Excel của ngân hàng CHƯA nối Open API → gửi vào Zalo bằng nút kẹp giấy
- mau_demo/anh_lich_su_Ngan_hang_E.png : ảnh chụp màn hình lịch sử giao dịch → gửi vào Zalo như gửi ảnh (cần khóa AI để đọc ảnh)

Chạy lại khi muốn đổi ngày: python tao_mau_demo.py 25/12/2026   (ngày cuối cùng có giao dịch; mặc định 25/12/2026)"""
import os
import random
import sys
from datetime import datetime, timedelta

from sao_ke import tao_xlsx

THU_MUC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau_demo")
CHU_TK = "HO KINH DOANH NGUYEN THI LAN"
TEN = ["TRAN VAN HAU", "LE THI KIM CHI", "PHAM QUOC BAO", "VO THI MY DUYEN", "HUYNH TAN PHAT", "DANG NGOC ANH", "BUI THANH SON", "NGO THI THU HA", "LY GIA HUY", "DO MINH TRIET"]
NOI_DUNG = ["an bun", "ck tien bun", "2 to bun", "tien an sang", "bun va nuoc", "chuyen tien", "4 to mang ve", "tra tien an", "QR", "tien bun 3 to"]


def giao_dich_d(den: datetime):
    r = random.Random(20261225)
    ds = []
    for i in range(22):
        d = den - timedelta(days=r.randint(0, 24))
        ds.append(dict(thoi_gian=d.replace(hour=r.choice([6, 7, 7, 8, 11, 12, 17, 18, 19]), minute=r.randint(0, 59), second=r.randint(0, 59)),
                       so_tien=r.choice([45, 50, 60, 80, 90, 100, 120, 135, 180, 200]) * 1000, noi_dung=r.choice(NOI_DUNG), ten_doi_ung=r.choice(TEN),
                       nh_doi_ung=r.choice(["Ngân hàng A", "Ngân hàng B", "Ngân hàng khác"]), ma_gd=f"FT26{r.randint(10**9, 10**10 - 1)}"))
    ds.append(dict(thoi_gian=(den - timedelta(days=6)).replace(hour=20, minute=14, second=9), so_tien=1_500_000, noi_dung="con gui me tien thuoc", ten_doi_ung="NGUYEN HOANG NAM",
                   nh_doi_ung="Ngân hàng khác", ma_gd="FT261219201409"))
    ds.append(dict(thoi_gian=(den - timedelta(days=3)).replace(hour=9, minute=30, second=2), so_tien=-1_200_000, noi_dung="tra tien thit heo", ten_doi_ung="VO VAN MOI",
                   nh_doi_ung="Ngân hàng khác", ma_gd="FT261222093002"))
    return ds


def ve_anh_e(den: datetime, duong_dan):
    from PIL import Image, ImageDraw, ImageFont

    def chu(co, dam=False):
        for f in (("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf") if dam else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")):
            try:
                return ImageFont.truetype(f, co)
            except OSError:
                continue
        return ImageFont.load_default()

    rong, cao = 1080, 1960
    a = Image.new("RGB", (rong, cao), "#F3F5FA")
    v = ImageDraw.Draw(a)
    v.rectangle([0, 0, rong, 250], fill="#0B5D5E")
    v.text((60, 40), "18:52", font=chu(38, True), fill="white")
    v.text((60, 120), "Ngân hàng E", font=chu(56, True), fill="white")
    v.text((60, 190), "Bản mô phỏng, dữ liệu giả lập", font=chu(30), fill="#CFE6E6")
    v.text((60, 290), "Lịch sử giao dịch", font=chu(52, True), fill="#10243A")
    v.text((60, 362), "HO KINH DOANH NGUYEN THI LAN  •••  4417", font=chu(34), fill="#5B6B7C")
    hom, truoc = den, den - timedelta(days=1)
    dong = [(hom, "18:41", 90_000, "PHAM THI HONG", "2 to bun mang ve"), (hom, "17:55", 145_000, "TRUONG VAN LOC", "tien bun nha em"),
            (hom, "12:08", 60_000, "LE QUANG DUY", "ck tien an"), (hom, "07:26", 45_000, "NGUYEN THI TUYET", "an sang"),
            (truoc, "18:20", 200_000, "HO MINH KHANG", "4 to bun"), (truoc, "11:47", 120_000, "DINH THI MAI", "bun trua van phong")]
    y, ngay_cu = 440, None
    for d, gio, tien, ten, nd in dong:
        if d != ngay_cu:
            v.text((60, y), f"{d:%d/%m/%Y}", font=chu(36, True), fill="#5B6B7C")
            y, ngay_cu = y + 62, d
        v.rounded_rectangle([40, y, rong - 40, y + 170], 28, fill="white")
        v.text((80, y + 24), ten, font=chu(38, True), fill="#10243A")
        v.text((80, y + 76), nd, font=chu(33), fill="#44566A")
        v.text((80, y + 120), f"{gio}  {d:%d/%m/%Y}", font=chu(30), fill="#8492A3")
        so = f"+{tien:,}".replace(",", ".") + " đ"
        v.text((rong - 80 - v.textlength(so, font=chu(42, True)), y + 58), so, font=chu(42, True), fill="#0E8A54")
        y += 190
    a.save(duong_dan, "PNG", optimize=True)
    return sum(x[2] for x in dong), len(dong)


def main():
    den = datetime.strptime(sys.argv[1], "%d/%m/%Y") if len(sys.argv) > 1 else datetime(2026, 12, 25)
    os.makedirs(THU_MUC, exist_ok=True)
    d = giao_dich_d(den)
    with open(os.path.join(THU_MUC, "sao_ke_Ngan_hang_D.xlsx"), "wb") as f:
        f.write(tao_xlsx("Ngân hàng D", CHU_TK, "7070020011", d))
    tong, so = ve_anh_e(den, os.path.join(THU_MUC, "anh_lich_su_Ngan_hang_E.png"))
    print(f"Ngân hàng D: {len(d)} giao dịch, tiền vào {sum(x['so_tien'] for x in d if x['so_tien'] > 0):,} đồng | Ngân hàng E: {so} khoản, {tong:,} đồng".replace(",", "."))


if __name__ == "__main__":
    main()