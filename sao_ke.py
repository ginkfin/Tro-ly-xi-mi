"""ĐỌC FILE SAO KÊ NGÂN HÀNG chủ hộ gửi qua Zalo (Excel .xlsx, .xls dạng HTML, .csv) → danh sách giao dịch theo một khuôn chung.

Vì sao: Xì Mi chỉ đọc được ngân hàng đã nối qua Open API. Ngân hàng chưa nối (hoặc chưa hỗ trợ Open API) thì chủ hộ tải file sao kê
trong app / internet banking rồi gửi vào Zalo; tiền hàng ở đó vẫn là doanh thu. Với ngân hàng ĐANG nối, file sao kê dùng để ĐỐI
SOÁT: so từng dòng với dữ liệu Xì Mi lấy từ ngân hàng.

Không gọi AI (đọc thẳng số trong file, không sai số), không cần thư viện ngoài: .xlsx là tệp zip chứa XML nên đọc bằng zipfile +
xml.etree; nhiều ngân hàng xuất ".xls" thật ra là bảng HTML → html.parser; .csv → csv. File .xls đời cũ (nhị phân) và PDF chưa
đọc được → báo chủ hộ lưu lại thành .xlsx / tải bản Excel.

Mỗi ngân hàng một mẫu file → không viết riêng từng mẫu mà dò DÒNG TIÊU ĐỀ của bảng theo tên cột hay gặp (Ngày giao dịch, Diễn giải /
Nội dung, Ghi có / Tiền vào, Ghi nợ / Tiền ra, Số dư, Tên đối ứng…), và đọc tên ngân hàng, chủ tài khoản, số tài khoản ở phần đầu.
"""
import csv
import io
import re
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from html.parser import HTMLParser

TOI_DA_BYTE = 5 * 1024 * 1024  # file sao kê vài tháng chỉ vài trăm KB; lớn hơn 5 MB thì không phải sao kê của một hộ
DUOI_DOC_DUOC = (".xlsx", ".xlsm", ".xls", ".csv", ".txt", ".htm", ".html")
DONG_DO_TIEU_DE = 60  # dò dòng tiêu đề trong 60 dòng đầu


class LoiSaoKe(Exception):
    """Lỗi đọc file – câu báo cho chủ hộ (tiếng Việt, không lộ chi tiết kỹ thuật)."""


def ten_tep_ascii(s) -> str:
    """"Ngân hàng C" → "Ngan_hang_C" (tên file tải về không dấu, không khoảng trắng)."""
    s = unicodedata.normalize("NFD", str(s or "")).replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^A-Za-z0-9]+", "_", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip("_")


def bo_dau(s) -> str:
    s = unicodedata.normalize("NFD", str(s or "")).replace("đ", "d").replace("Đ", "D")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"\s+", " ", s).strip()


# ------------------------------------------------------------------ đọc tệp → các bảng (lưới ô)
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_NS_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_NGAY_DD_SAN = {14, 15, 16, 17, 18, 19, 20, 21, 22, 45, 46, 47}  # mã định dạng ngày giờ dựng sẵn của Excel


def ngay_excel(x: float) -> datetime:
    return datetime(1899, 12, 30) + timedelta(seconds=round(float(x) * 86400))  # làm tròn tới giây (số thực lệch vài micro giây)


def _cot(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def doc_xlsx(b: bytes):
    """[(tên trang, lưới ô)] – ô ngày (số + định dạng ngày) trả datetime, số trả int/float, chữ trả str."""
    try:
        z = zipfile.ZipFile(io.BytesIO(b))
        ten = set(z.namelist())
        ss = []
        if "xl/sharedStrings.xml" in ten:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(_NS + "si"):
                ss.append("".join(t.text or "" for t in si.iter(_NS + "t")))
        xf_ngay = set()
        if "xl/styles.xml" in ten:
            st = ET.fromstring(z.read("xl/styles.xml"))
            rieng = {}
            nf = st.find(_NS + "numFmts")
            for x in (nf.findall(_NS + "numFmt") if nf is not None else []):
                rieng[int(x.get("numFmtId"))] = x.get("formatCode", "")
            xfs = st.find(_NS + "cellXfs")
            for i, xf in enumerate(xfs.findall(_NS + "xf") if xfs is not None else []):
                ma = int(xf.get("numFmtId", "0"))
                ma_dd = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", rieng.get(ma, "").lower())
                if ma in _NGAY_DD_SAN or (ma_dd and re.search(r"[dmyh]", ma_dd)):
                    xf_ngay.add(i)
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
        trang = []
        for s in wb.find(_NS + "sheets").findall(_NS + "sheet"):
            dich = rels.get(s.get(_NS_R + "id"), "")
            duong = dich.lstrip("/") if dich.startswith("/") else "xl/" + dich
            trang.append((s.get("name"), duong.replace("xl/xl/", "xl/")))
        ket_qua = []
        for ten_trang, duong in trang:
            if duong not in ten:
                continue
            dong = {}
            for r in ET.fromstring(z.read(duong)).iter(_NS + "row"):
                rn = int(r.get("r", len(dong) + 1))
                o, cot_tiep = {}, 0
                for c in r.findall(_NS + "c"):
                    ci = _cot(c.get("r")) if c.get("r") else cot_tiep
                    cot_tiep = ci + 1
                    t, kieu = c.get("t"), int(c.get("s", "0"))
                    v = c.find(_NS + "v")
                    chu = v.text if v is not None else None
                    if t == "s":
                        gt = ss[int(chu)] if chu is not None else ""
                    elif t == "inlineStr":
                        gt = "".join(x.text or "" for x in c.iter(_NS + "t"))
                    elif t in ("str", "e"):
                        gt = chu or ""
                    elif t == "b":
                        gt = bool(int(chu or 0))
                    else:
                        if chu is None:
                            continue
                        so = float(chu)
                        gt = ngay_excel(so) if kieu in xf_ngay else (int(so) if so.is_integer() else so)
                    o[ci] = gt
                if o:
                    dong[rn] = o
            luoi = [[dong[r].get(ci) for ci in range(max(dong[r]) + 1)] for r in sorted(dong)]
            ket_qua.append((ten_trang, luoi))
        return ket_qua
    except (zipfile.BadZipFile, KeyError, ET.ParseError, ValueError, AttributeError) as e:
        raise LoiSaoKe("File Excel này em mở không được (có thể bị hỏng hoặc có mật khẩu). Chị mở file bằng Excel, lưu lại "
                       "rồi gửi em nha.") from e


class _BangHTML(HTMLParser):
    """Gom MỌI dòng bảng (<tr>) và các đoạn chữ ngoài bảng (<p>, <div>, <h1>…) theo đúng thứ tự trong file thành một lưới: phần đầu
    sao kê (tên ngân hàng, chủ tài khoản) hay nằm ngoài bảng giao dịch hoặc ở một bảng riêng."""
    KHOI = {"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "span"}

    def __init__(self):
        super().__init__()
        self.luoi, self._dong, self._o, self._sau_bang, self._ngoai = [], None, None, 0, []

    def _xa_ngoai(self):
        chu = re.sub(r"\s+", " ", "".join(self._ngoai)).strip()
        if chu:
            self.luoi.append([chu])
        self._ngoai = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._xa_ngoai()
            self._sau_bang += 1
        elif tag == "tr" and self._sau_bang:
            self._dong = []
        elif tag in ("td", "th") and self._dong is not None:
            self._o = []
        elif tag == "br" and self._o is not None:
            self._o.append(" ")
        elif tag in self.KHOI and not self._sau_bang:
            self._xa_ngoai()

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._dong is not None and self._o is not None:
            self._dong.append(re.sub(r"\s+", " ", "".join(self._o)).strip())
            self._o = None
        elif tag == "tr" and self._dong is not None:
            if any(self._dong):
                self.luoi.append(self._dong)
            self._dong = None
        elif tag == "table":
            self._sau_bang = max(0, self._sau_bang - 1)
        elif tag in self.KHOI and not self._sau_bang:
            self._xa_ngoai()

    def handle_data(self, data):
        if self._o is not None:
            self._o.append(data)
        elif not self._sau_bang:
            self._ngoai.append(data)

    def close(self):
        super().close()
        self._xa_ngoai()


def _giai_ma(b: bytes) -> str:
    for ma in ("utf-8-sig", "utf-16", "cp1258", "cp1252", "latin-1"):
        try:
            s = b.decode(ma)
            if ma == "utf-16" and "\x00" in s:
                continue
            return s
        except UnicodeDecodeError:
            continue
    return b.decode("utf-8", "replace")


def doc_html(b: bytes):
    p = _BangHTML()
    p.feed(_giai_ma(b))
    p.close()
    return [("HTML", p.luoi)] if p.luoi else []


def doc_csv(b: bytes):
    """Dấu phân cách: dấu nào xuất hiện ≥ 2 lần trên nhiều dòng nhất (phần đầu file sao kê thường là "Chủ tài khoản: …" không có
    dấu phân cách nên csv.Sniffer hay đoán sai)."""
    s = _giai_ma(b)
    dong = s.splitlines()[:300]
    dau = max((";", ",", "\t", "|"), key=lambda d: sum(1 for x in dong if x.count(d) >= 2))
    return [("CSV", [r for r in csv.reader(io.StringIO(s), delimiter=dau) if any(x.strip() for x in r)])]


def doc_luoi(b: bytes, ten_tep=""):
    """Nhận ra loại tệp từ chính dữ liệu (đuôi tên tệp có thể sai) → [(tên trang, lưới ô)]."""
    if not b:
        raise LoiSaoKe("File trống, chị gửi lại giúp em nha.")
    if len(b) > TOI_DA_BYTE:
        raise LoiSaoKe("File lớn quá (trên 5 MB) – sao kê vài tháng chỉ vài trăm KB. Chị chọn kỳ ngắn hơn rồi tải lại nha.")
    dau = b[:8]
    if dau[:4] == b"PK\x03\x04":
        return doc_xlsx(b)
    if dau[:4] == b"%PDF":
        raise LoiSaoKe("File PDF em chưa đọc được. Trong app / internet banking chị chọn **tải sao kê dạng Excel (.xlsx)** rồi gửi em nha.")
    if dau == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        if "EncryptedPackage".encode("utf-16-le") in b:
            raise LoiSaoKe("File này có mật khẩu nên em không mở được. Chị mở bằng Excel, nhập mật khẩu, vào **Tệp → Thông tin → Bảo vệ "
                           "sổ làm việc → Mã hóa bằng mật khẩu**, xóa trống rồi lưu và gửi lại. Chị **đừng nhắn mật khẩu** cho em nha.")
        raise LoiSaoKe("Đây là file Excel đời cũ (.xls). Chị mở bằng Excel → **Lưu thành** → chọn **Excel Workbook (.xlsx)** rồi gửi lại "
                       "em nha.")
    dau_chu = _giai_ma(b[:4000]).lower()
    if "<table" in dau_chu or "<html" in dau_chu or "<?xml" in dau_chu and "<table" in _giai_ma(b).lower():
        return doc_html(b)
    if ten_tep and not ten_tep.lower().endswith((".csv", ".txt")) and "\x00" in dau_chu:
        raise LoiSaoKe("Em không nhận ra loại file này. Em đọc được file sao kê **Excel (.xlsx)** hoặc **CSV**.")
    return doc_csv(b)


# ------------------------------------------------------------------ dò dòng tiêu đề, cột
# (vai trò, từ khóa đã bỏ dấu). Từ khóa trong _CHI_KHOP_DUNG chỉ khớp khi cả ô đúng bằng nó (ô "Có", "Nợ", "Ngày").
_TU_KHOA = [
    ("ngay", ["ngay giao dich", "ngay gd", "thoi gian giao dich", "ngay gio giao dich", "ngay thuc hien", "ngay hach toan",
              "ngay ghi so", "thoi gian", "ngay gio", "transaction date", "posting date", "ngay", "date"]),
    ("ngay_hl", ["ngay hieu luc", "value date", "ngay gia tri"]),
    ("gio", ["gio giao dich", "gio", "time"]),
    ("co", ["so tien ghi co", "so tien co", "ghi co", "phat sinh co", "so tien vao", "tien vao", "credit amount", "credit", "co"]),
    ("no", ["so tien ghi no", "so tien no", "ghi no", "phat sinh no", "so tien ra", "tien ra", "debit amount", "debit", "no"]),
    ("so_tien", ["so tien giao dich", "so tien", "amount", "gia tri giao dich"]),
    ("loai", ["loai giao dich", "no/co", "ghi no/co", "ghi no/ghi co", "c/d", "d/c", "dr/cr", "loai", "type"]),
    ("noi_dung", ["noi dung giao dich", "noi dung chuyen khoan", "noi dung", "dien giai", "mo ta giao dich", "mo ta", "chi tiet giao dich",
                  "chi tiet", "description", "details", "narrative", "remark", "remarks"]),
    ("ten", ["ten doi ung", "ten tai khoan doi ung", "ten tk doi ung", "ten nguoi chuyen", "ten nguoi gui", "nguoi chuyen",
             "ten nguoi thu huong", "ben chuyen", "doi tac", "doi ung", "counterparty name", "counterparty"]),
    ("nh", ["ngan hang doi ung", "nh doi ung", "ngan hang chuyen", "ngan hang thu huong", "ngan hang"]),
    ("stk", ["so tai khoan doi ung", "so tk doi ung", "tai khoan doi ung", "tk doi ung", "stk doi ung", "counterparty account"]),
    ("ma_gd", ["so tham chieu", "ma tham chieu", "ma giao dich", "ma gd", "so giao dich", "so but toan", "so chung tu", "so ct",
               "reference number", "reference", "ref no", "ref", "transaction id", "trace number"]),
    ("so_du", ["so du cuoi", "so du", "balance"]),
]
_CHI_KHOP_DUNG = {"co", "no", "ngay", "gio", "ref", "date", "time", "type", "loai", "credit", "debit", "balance", "amount"}


def _vai_tro(o) -> tuple:
    """(vai trò, độ dài từ khóa khớp) của một ô tiêu đề; (None, 0) nếu không phải tên cột quen."""
    if not isinstance(o, str):
        return None, 0
    c = bo_dau(o)
    goc = re.sub(r"\s*\(.*?\)\s*", " ", c).strip(" :.*")  # "ghi co (tien vao)" → "ghi co"
    if not goc or len(goc) > 45:
        return None, 0
    tot = (None, 0)
    for vai, ds in _TU_KHOA:
        for k in ds:
            if k in _CHI_KHOP_DUNG:
                khop = goc == k or c.strip(" :.*") == k
            else:
                khop = re.search(rf"(^|[^a-z]){re.escape(k)}([^a-z]|$)", goc) is not None
            if khop and len(k) > tot[1]:
                tot = (vai, len(k))
    return tot


def tim_tieu_de(luoi):
    """(chỉ số dòng tiêu đề, {vai trò: cột}) hoặc None. Cần có cột ngày và cột tiền (ghi có / số tiền)."""
    tot = None
    for i, dong in enumerate(luoi[:DONG_DO_TIEU_DE]):
        cot = {}
        for j, o in enumerate(dong):
            vai, _ = _vai_tro(o)
            if vai and vai not in cot:
                cot[vai] = j
        if "ngay" not in cot and "ngay_hl" in cot:
            cot["ngay"] = cot["ngay_hl"]
        if "ngay" in cot and ("co" in cot or "so_tien" in cot):
            diem = len(cot)
            if tot is None or diem > tot[2]:
                tot = (i, cot, diem)
    return (tot[0], tot[1]) if tot else None


# ------------------------------------------------------------------ đọc giá trị
def doc_so(x):
    """Số tiền (đồng, int, có dấu) từ ô: số, "1.234.567", "1,234,567.00", "+50.000", "(200.000)", "50.000 VND". Trống → None."""
    if x is None or isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return int(round(x))
    s = str(x).strip()
    if not s or s in ("-", "–"):
        return None
    am = s.startswith("-") or s.startswith("(") or s.endswith("-")
    s = re.sub(r"[^\d.,]", "", s)
    if not s or not re.search(r"\d", s):
        return None
    m = re.search(r"[.,](\d+)$", s)
    if m and len(m.group(1)) != 3:  # phần thập phân (1–2 chữ số, hoặc số lẻ khác 3) → bỏ phần lẻ
        nguyen = re.sub(r"[.,]", "", s[:m.start()])
        so = int(nguyen or 0) + (1 if m.group(1)[:1] >= "5" and len(m.group(1)) <= 2 else 0)
    else:
        so = int(re.sub(r"[.,]", "", s))
    return -so if am else so


_MAU_NGAY = ["%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d-%m-%Y",
             "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%d/%m/%y %H:%M", "%d/%m/%y", "%d.%m.%Y %H:%M:%S",
             "%d.%m.%Y"]


def doc_ngay(x):
    if isinstance(x, datetime):
        return x
    if isinstance(x, (int, float)) and not isinstance(x, bool) and 20000 < x < 80000:
        return ngay_excel(x)
    if not isinstance(x, str):
        return None
    s = re.sub(r"\s+", " ", x.strip())
    s = re.sub(r"\s*(SA|CH|AM|PM)$", lambda m: " " + m.group(1), s)
    for mau in _MAU_NGAY:
        try:
            return datetime.strptime(s[:len(datetime(2026, 12, 31, 23, 59, 59).strftime(mau)) + 2].strip(), mau)
        except ValueError:
            continue
    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})(?:\D+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", s)
    if m:
        y = int(m.group(3))
        y = y + 2000 if y < 100 else y
        try:
            return datetime(y, int(m.group(2)), int(m.group(1)), int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0))
        except ValueError:
            return None
    return None


def doc_gio(x):
    if isinstance(x, datetime):
        return x.time()
    if isinstance(x, float) and 0 <= x < 1:
        return (datetime(2000, 1, 1) + timedelta(days=x)).time()
    m = re.search(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", str(x or ""))
    if m and int(m.group(1)) < 24:
        return datetime(2000, 1, 1, int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)).time()
    return None


def _chu(x):
    if x is None:
        return ""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return re.sub(r"\s+", " ", str(x)).strip()


# ------------------------------------------------------------------ phần đầu file: ngân hàng, chủ tài khoản, số tài khoản
_NHAN_CHU_TK = ["chu tai khoan", "ten chu tai khoan", "ten tai khoan", "ten khach hang", "khach hang", "account name",
                "customer name", "chu tk", "ho ten"]
_NHAN_SO_TK = ["so tai khoan", "tai khoan so", "so tk", "account number", "account no", "tai khoan"]
_NHAN_NH = ["ngan hang", "bank"]


def ten_ngan_hang_dep(s) -> str:
    """"NGÂN HÀNG D (GIẢ LẬP)" → "Ngân hàng D"; "Ngân hàng TMCP Á Châu" giữ nguyên; tên khác giữ nguyên (bỏ ngoặc)."""
    s = re.sub(r"\s*\(.*?\)\s*", " ", str(s or "")).strip(" -–:")
    s = re.sub(r"\s+", " ", s)
    if bo_dau(s).startswith("ngan hang "):
        con = s.split(" ", 2)[2] if len(s.split(" ", 2)) == 3 else ""
        return ("Ngân hàng " + con).strip()
    return s


def _gia_tri_ben(dong, j):
    """Giá trị của nhãn ở ô j: phần sau dấu ":" trong cùng ô, không thì ô có chữ kế bên phải."""
    o = _chu(dong[j])
    if ":" in o and o.split(":", 1)[1].strip():
        return o.split(":", 1)[1].strip()
    for x in dong[j + 1:]:
        if _chu(x):
            return _chu(x)
    return ""


def doc_dau_file(luoi, den_dong, ten_tep=""):
    chu_tk = so_tk = nh = ""
    for dong in luoi[:max(den_dong, 1)]:
        for j, o in enumerate(dong):
            c = bo_dau(o) if isinstance(o, str) else ""
            if not c:
                continue
            nhan = c.split(":", 1)[0].strip(" .*")
            if not chu_tk and any(nhan == k or nhan.startswith(k + " ") for k in _NHAN_CHU_TK):
                chu_tk = _gia_tri_ben(dong, j)
            elif not so_tk and any(nhan == k or nhan.startswith(k + " ") for k in _NHAN_SO_TK):
                v = re.sub(r"[^\d]", "", _gia_tri_ben(dong, j))
                if 6 <= len(v) <= 20:
                    so_tk = v
            elif not nh and ":" in c and nhan in _NHAN_NH:
                nh = ten_ngan_hang_dep(_gia_tri_ben(dong, j))
            elif not nh and ":" not in c and (c.startswith("ngan hang ") or re.search(r"\bbank\b", c)) and len(c) < 80:
                nh = ten_ngan_hang_dep(_chu(o))
    if not nh and ten_tep:
        t = bo_dau(ten_tep).replace("_", " ").replace("-", " ")
        m = re.search(r"ngan ?hang ([a-z0-9]{1,12})\b", t)
        if m:
            nh = "Ngân hàng " + m.group(1).upper()
        else:
            from ma_qr import BIN_NGAN_HANG
            ma = next((k for k in BIN_NGAN_HANG if re.search(rf"(^|[^a-z]){k.lower()}([^a-z]|$)", t)), None)
            nh = ma or ""
    return dict(ngan_hang=nh, chu_tk=re.sub(r"\s+", " ", chu_tk).strip(), so_tk=so_tk)


# ------------------------------------------------------------------ đọc cả file
def doc_sao_ke(b: bytes, ten_tep=""):
    """→ dict(ngan_hang, chu_tk, so_tk, tu, den (datetime), giao_dich=[dict(thoi_gian, so_tien (âm = tiền ra), noi_dung, ten_doi_ung,
    nh_doi_ung, so_tk_doi_ung, ma_gd, so_du)], so_dong_bo_qua, trang). Lỗi → LoiSaoKe (câu báo khách)."""
    tot = None
    for ten_trang, luoi in doc_luoi(b, ten_tep):
        td = tim_tieu_de(luoi)
        if not td:
            continue
        i, cot = td
        ds, bo = [], 0
        for dong in luoi[i + 1:]:
            def lay(vai):
                j = cot.get(vai)
                return dong[j] if j is not None and j < len(dong) else None
            t = doc_ngay(lay("ngay"))
            if t is None:
                if any(_chu(x) for x in dong):
                    bo += 1
                continue
            if t.hour == 0 and t.minute == 0 and t.second == 0 and "gio" in cot:
                g = doc_gio(lay("gio"))
                if g:
                    t = datetime.combine(t.date(), g)
            co, no = doc_so(lay("co")), doc_so(lay("no"))
            if co is None and no is None and "so_tien" in cot:
                st = doc_so(lay("so_tien"))
                lo = bo_dau(lay("loai")) if "loai" in cot else ""
                if st is not None and lo:
                    if lo in ("d", "dr", "no", "ghi no", "debit", "-") or lo.startswith(("no", "ghi no", "debit", "chi")):
                        st = -abs(st)
                    elif lo in ("c", "cr", "co", "ghi co", "credit", "+") or lo.startswith(("co", "ghi co", "credit", "thu")):
                        st = abs(st)
                so_tien = st or 0
            else:
                so_tien = abs(co or 0) - abs(no or 0)
            if not so_tien:
                bo += 1
                continue
            ds.append(dict(thoi_gian=t, so_tien=int(so_tien), noi_dung=_chu(lay("noi_dung")), ten_doi_ung=_chu(lay("ten")),
                           nh_doi_ung=_chu(lay("nh")), so_tk_doi_ung=re.sub(r"\s", "", _chu(lay("stk"))), ma_gd=_chu(lay("ma_gd")),
                           so_du=doc_so(lay("so_du"))))
        if ds and (tot is None or len(ds) > len(tot["giao_dich"])):
            tot = dict(doc_dau_file(luoi, i, ten_tep), giao_dich=ds, so_dong_bo_qua=bo, trang=ten_trang)
    if not tot:
        raise LoiSaoKe("Em không tìm thấy bảng giao dịch trong file (cần có cột **ngày** và cột **số tiền / ghi có**). Chị kiểm lại "
                       "đúng file sao kê chưa, hoặc tải bản Excel trong app ngân hàng nha.")
    tot["giao_dich"].sort(key=lambda x: x["thoi_gian"])
    tot["tu"], tot["den"] = tot["giao_dich"][0]["thoi_gian"], tot["giao_dich"][-1]["thoi_gian"]
    return tot


# ------------------------------------------------------------------ app ngân hàng giả lập: xuất file sao kê .xlsx (không cần thư viện)
def _x(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def _ten_cot(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def tao_xlsx(ngan_hang, chu_tk, so_tk, giao_dich, tu=None, den=None, so_du_dau=None) -> bytes:
    """File sao kê Excel giống ngân hàng thật xuất: phần đầu (ngân hàng, chủ TK, số TK, kỳ) + bảng STT · Ngày giao dịch · Số tham chiếu
    · Diễn giải · Tên đối ứng · Ngân hàng đối ứng · Ghi nợ · Ghi có. giao_dich: [dict(thoi_gian, so_tien (âm = tiền ra), noi_dung,
    ten_doi_ung, nh_doi_ung, ma_gd)]. Viết thẳng XML (định dạng Office Open XML) để app chạy không cần openpyxl."""
    ds = sorted(giao_dich, key=lambda x: x["thoi_gian"])
    tu = tu or (ds[0]["thoi_gian"] if ds else datetime.now())
    den = den or (ds[-1]["thoi_gian"] if ds else datetime.now())
    dong = [[(ngan_hang.upper(), 1)], [("SAO KÊ TÀI KHOẢN THANH TOÁN", 1)], [],
            [("Chủ tài khoản:", 1), (chu_tk, 0)], [("Số tài khoản:", 1), (so_tk, 0)], [("Loại tiền:", 1), ("VND", 0)],
            [("Kỳ sao kê:", 1), (f"Từ {tu:%d/%m/%Y} đến {den:%d/%m/%Y}", 0)]]
    if so_du_dau is not None:
        dong.append([("Số dư đầu kỳ:", 1), (int(so_du_dau), 3)])
    dong.append([])
    dong.append([(x, 2) for x in ("STT", "Ngày giao dịch", "Số tham chiếu", "Diễn giải", "Tên đối ứng", "Ngân hàng đối ứng",
                                  "Ghi nợ (tiền ra)", "Ghi có (tiền vào)")])
    for i, x in enumerate(ds, 1):
        st = int(x["so_tien"])
        dong.append([(i, 0), (x["thoi_gian"], 4), (str(x.get("ma_gd") or ""), 0), (str(x.get("noi_dung") or ""), 0),
                     (str(x.get("ten_doi_ung") or ""), 0), (str(x.get("nh_doi_ung") or ""), 0), (-st if st < 0 else None, 3),
                     (st if st > 0 else None, 3)])
    dong.append([])
    vao, ra = sum(x["so_tien"] for x in ds if x["so_tien"] > 0), -sum(x["so_tien"] for x in ds if x["so_tien"] < 0)
    dong.append([(None, 0), (None, 0), (None, 0), ("Cộng phát sinh trong kỳ", 1), (None, 0), (None, 0), (ra, 3), (vao, 3)])
    xml_dong = []
    for r, ds_o in enumerate(dong, 1):
        o = []
        for c, (v, kieu) in enumerate(ds_o):
            if v is None:
                continue
            ref = f"{_ten_cot(c)}{r}"
            s_attr = f' s="{kieu}"' if kieu else ""
            if isinstance(v, datetime):
                so = (v - datetime(1899, 12, 30)).total_seconds() / 86400
                o.append(f'<c r="{ref}"{s_attr}><v>{so:.10f}</v></c>')
            elif isinstance(v, (int, float)) and not isinstance(v, bool):
                o.append(f'<c r="{ref}"{s_attr}><v>{v}</v></c>')
            else:
                o.append(f'<c r="{ref}"{s_attr} t="inlineStr"><is><t xml:space="preserve">{_x(v)}</t></is></c>')
        xml_dong.append(f'<row r="{r}">{"".join(o)}</row>')
    rong = [6, 18, 18, 44, 30, 20, 17, 17]
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<cols>' + "".join(f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>' for i, w in enumerate(rong)) + '</cols>'
             f'<sheetData>{"".join(xml_dong)}</sheetData></worksheet>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0"/><numFmt numFmtId="165" formatCode="dd/mm/yyyy hh:mm"/></numFmts>'
              '<fonts count="2"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><name val="Arial"/></font></fonts>'
              '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
              '<fill><patternFill patternType="solid"><fgColor rgb="FFDDE5F0"/></patternFill></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="5"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
              '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
              '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
              '<xf numFmtId="165" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>'
              '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    tep = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sao ke" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": sheet,
        "xl/styles.xml": styles,
    }
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in tep.items():
            z.writestr(k, v)
    return buf.getvalue()


# ------------------------------------------------------------------ đối soát với dữ liệu Xì Mi (ngân hàng đang nối)
def doi_soat(sk_vao, xm_vao, lech_phut=3):
    """So các khoản tiền VÀO trong sao kê với các khoản Xì Mi lấy từ ngân hàng (cùng tài khoản, cùng khoảng ngày).
    sk_vao, xm_vao: [dict(thoi_gian, so_tien, ma_gd?, noi_dung?)]. Khớp: cùng mã giao dịch; không thì cùng số tiền, lệch giờ
    ≤ lech_phut phút (gần nhất trước). Cùng mã mà khác số tiền → "lech" (file bị sửa). Trả dict(khop, lech, chi_sao_ke, chi_xi_mi,
    tong_sk, tong_xm)."""
    con_xm = list(xm_vao)
    theo_ma = {}
    for i, x in enumerate(con_xm):
        if x.get("ma_gd"):
            theo_ma.setdefault(str(x["ma_gd"]), []).append(i)
    dung = set()
    khop, chi_sk, lech = [], [], []
    for s in sorted(sk_vao, key=lambda x: x["thoi_gian"]):
        j = None
        for k in theo_ma.get(str(s.get("ma_gd") or ""), []):
            if k not in dung and con_xm[k]["so_tien"] == s["so_tien"]:
                j = k
                break
        if j is None and s.get("ma_gd"):  # cùng mã giao dịch của ngân hàng mà khác số tiền → dòng trong file đã bị sửa
            k = next((k for k in theo_ma.get(str(s["ma_gd"]), []) if k not in dung), None)
            if k is not None:
                dung.add(k)
                lech.append((s, con_xm[k]))
                continue
        if j is None:
            ung = [(abs((x["thoi_gian"] - s["thoi_gian"]).total_seconds()), k) for k, x in enumerate(con_xm)
                   if k not in dung and x["so_tien"] == s["so_tien"]
                   and abs((x["thoi_gian"] - s["thoi_gian"]).total_seconds()) <= lech_phut * 60]
            j = min(ung)[1] if ung else None
        if j is None:
            chi_sk.append(s)
        else:
            dung.add(j)
            khop.append((s, con_xm[j]))
    chi_xm = [x for k, x in enumerate(con_xm) if k not in dung]
    return dict(khop=khop, lech=lech, chi_sao_ke=chi_sk, chi_xi_mi=chi_xm, tong_sk=sum(x["so_tien"] for x in sk_vao),
                tong_xm=sum(x["so_tien"] for x in xm_vao))
