"""MÃ HÓA VÉ (TOKEN) NGÂN HÀNG KHI LƯU – phía Xì Mi.

Vì sao: vé là thứ cho phép đọc tiền vào tài khoản của khách trong tối đa 180 ngày. Ngân hàng chỉ giữ bản băm, nhưng Xì Mi phải
giữ bản gốc để gọi API → nếu tệp dữ liệu / cơ sở dữ liệu bị lộ thì lộ luôn quyền đọc của mọi khách. Mã hóa khi lưu: kẻ lấy được
tệp dữ liệu mà không có khóa thì vé vô dụng.

Cách làm: Fernet (AES-128-CBC + HMAC-SHA256, thư viện cryptography). Vé lưu dạng "enc:v1:<chuỗi mã hóa>". Khóa lấy theo thứ tự:
1. bí mật XI_MI_KHOA_VE (.streamlit/secrets.toml hoặc biến môi trường) – ngoài đời: dịch vụ quản lý khóa (KMS) của máy chủ;
2. tệp khoa_ve_xi_mi.key cạnh tệp dữ liệu (tự tạo lần đầu, chỉ chủ máy đọc được; đã có trong .gitignore qua du_lieu_zalo/);
3. khóa tạm trong bộ nhớ (kiểm thử, kho không ghi tệp).
Vé cũ lưu chữ thường vẫn đọc được và được mã hóa lại ở lần ghi kế tiếp (chuyen_doi()).
"""
import os
import tomllib

TIEN_TO = "enc:v1:"
TEN_TEP_KHOA = "khoa_ve_xi_mi.key"

try:
    from cryptography.fernet import Fernet, InvalidToken
except ImportError:  # thiếu thư viện: vẫn chạy được nhưng báo rõ là vé không được mã hóa
    Fernet, InvalidToken = None, Exception


class LoiKhoaVe(Exception):
    """Có vé đã mã hóa mà khóa hiện tại không mở được (đổi khóa, mất tệp khóa)."""


def _doc_bi_mat(thu_muc_goc):
    v = (os.environ.get("XI_MI_KHOA_VE") or "").strip()
    if v:
        return v
    p = os.path.join(thu_muc_goc, ".streamlit", "secrets.toml")
    try:
        with open(p, "rb") as f:
            return str(tomllib.load(f).get("XI_MI_KHOA_VE") or "").strip() or None
    except (OSError, tomllib.TOMLDecodeError):
        return None


class BoMaHoaVe:
    def __init__(self, thu_muc_kho=None, thu_muc_goc=None, khoa=None):
        self.nguon_khoa = "khong_ma_hoa"
        self._f = None
        if Fernet is None:
            print("[Xì Mi] CẢNH BÁO: thiếu thư viện cryptography → vé ngân hàng lưu KHÔNG mã hóa. Chạy: pip install cryptography",
                  flush=True)
            return
        k = khoa or _doc_bi_mat(thu_muc_goc or os.path.dirname(os.path.abspath(__file__)))
        if k:
            self.nguon_khoa = "bi_mat"
        elif thu_muc_kho:
            k = self._khoa_tu_tep(os.path.join(thu_muc_kho, TEN_TEP_KHOA))
            self.nguon_khoa = "tep_khoa"
        else:
            k = Fernet.generate_key()
            self.nguon_khoa = "bo_nho"
        self._f = Fernet(k.encode() if isinstance(k, str) else k)

    @staticmethod
    def _khoa_tu_tep(duong):
        try:
            with open(duong, "rb") as f:
                return f.read().strip()
        except FileNotFoundError:
            k = Fernet.generate_key()
            fd = os.open(duong, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # chỉ chủ máy đọc được (Linux/macOS)
            with os.fdopen(fd, "wb") as f:
                f.write(k)
            return k

    @property
    def co_ma_hoa(self):
        return self._f is not None

    def khoa(self, ve: str) -> str:
        if not self._f or not ve or ve.startswith(TIEN_TO):
            return ve
        return TIEN_TO + self._f.encrypt(ve.encode()).decode()

    def mo(self, gia_tri: str) -> str:
        if not gia_tri or not gia_tri.startswith(TIEN_TO):
            return gia_tri  # vé cũ lưu chữ thường (trước khi có mã hóa)
        if not self._f:
            raise LoiKhoaVe("vé đã mã hóa nhưng máy này thiếu thư viện cryptography")
        try:
            return self._f.decrypt(gia_tri[len(TIEN_TO):].encode()).decode()
        except InvalidToken as e:
            raise LoiKhoaVe("khóa hiện tại không mở được vé (đã đổi khóa hoặc mất tệp khóa)") from e
