"""OPEN API GIẢ LẬP QUA HTTP – 3 ngân hàng giả lập (A, B, C) mở API nhóm (b) theo Thông tư 64/2024/TT-NHNN.

Chạy:  python api_http.py            (hoặc bấm đúp chay_open_api.bat) → mở http://localhost:8600/docs

Để làm gì: cho ban giám khảo thấy Xì Mi lấy dữ liệu từ ngân hàng ĐÚNG như một bên thứ ba ngoài đời theo LUỒNG CHUYỂN HƯỚNG của
Thông tư 64 (Phụ lục 01, mục 3): Xì Mi đưa khách tới /authorize của ngân hàng → khách đăng nhập, đồng ý trên trang ngân hàng →
ngân hàng chuyển khách về địa chỉ của Xì Mi kèm mã ủy quyền → Xì Mi đổi mã + code_verifier (PKCE) lấy token có hạn → đọc tài
khoản, lịch sử giao dịch. Mỗi ngân hàng trả dữ liệu một kiểu khác nhau
(xem định dạng trong /docs) → Xì Mi chuẩn hóa về một bảng (ket_noi_ngan_hang.py).

- Dùng CHUNG kho dữ liệu với bot Zalo và app ngân hàng (thư mục du_lieu_zalo/): quyền cấp ở đây hiện trong app, và ngược lại.
- KHÔNG có API chuyển tiền / thanh toán (nhóm c): bên thứ ba như Xì Mi chỉ được xem.
- Xác thực bên thứ ba bằng client_id + client_secret ở header (bản demo). Ngoài đời: hợp đồng với từng ngân hàng, mTLS,
  danh sách IP, ký số yêu cầu – ghi trong tài liệu, không mô phỏng ở đây.
- Thư viện fastapi, uvicorn là TÙY CHỌN: bot và app chạy bình thường khi chưa cài (pip install fastapi uvicorn).
"""
import hmac
import os
from datetime import datetime
from urllib.parse import urlencode

try:
    from fastapi import Depends, FastAPI, Header, HTTPException, Path, Query, Request
    from fastapi.responses import JSONResponse, RedirectResponse
    from pydantic import BaseModel, Field
except ImportError:  # pragma: no cover
    raise SystemExit("Chưa cài FastAPI. Chạy:  pip install fastapi uvicorn   rồi chạy lại.")

import lien_ket as lk
import so_lieu_ngan_hang as sl
from may_chu_gia_lap import MayChu
from dia_chi_demo import url_ngan_hang
from open_api_gia_lap import (DANH_MUC_API, KHACH_HANG_OAUTH, KIEU_DONG_Y, NGAN_HANG_GL, SO_NGAY_TOI_DA, LoiApi, OpenApiGiaLap,
                              ten_nh)

THU_MUC = os.path.dirname(os.path.abspath(__file__))
THU_MUC_MAY_CHU = os.environ.get("THU_MUC_MAY_CHU_DEMO") or os.path.join(THU_MUC, "du_lieu_zalo")
CONG = int(os.environ.get("CONG_OPEN_API") or 8600)
# Bên thứ ba đã ký hợp đồng: client_id → (tên trong hợp đồng, client_secret). Secret demo công khai; ngoài đời cấp riêng, lưu két.
KHACH_HANG_API = {"xi-mi": ("Xì Mi", os.environ.get("XI_MI_CLIENT_SECRET") or "demo-secret-xi-mi")}
# Trang đăng nhập / đồng ý của ngân hàng (bản demo: app ngân hàng giả lập, ?nh= chọn ngân hàng)
URL_APP_NGAN_HANG = url_ngan_hang()

kho = MayChu(THU_MUC_MAY_CHU)


def _nguon(den):
    return sl.tien_vao(den, sl.moc_cua_bot(kho.doc_moc(), den))


api = OpenApiGiaLap(kho, _nguon)
MO_TA_DINH_DANG = {
    "a": "a-v1 – thoi_gian ISO (2026-12-28T09:41:00), so_tien CÓ DẤU (âm = tiền ra), tên cột tiếng Việt; tk_dinh_danh = "
            "số phụ tiền hàng tiền đi qua (mã QR quầy), rỗng nếu không qua",
    "b": "b-v2 – ngay_gio dd/mm/yyyy, so_tien luôn dương + cột loai C (có) / D (nợ), đối ứng tách 3 cột doi_ung_*; "
           "so_tk_ao = số phụ tiền hàng (null nếu không qua)",
    "c": "c-json – ts epoch mili-giây UTC, amount là CHUỖI '120000.00', direction IN/OUT, tên cột tiếng Anh; "
           "CHƯA có tài khoản định danh",
}

app = FastAPI(
    title="Open API giả lập – Ngân hàng A, B, C",
    version="1.0",
    description=(
        "Mô phỏng API nhóm (b) của **Thông tư 64/2024/TT-NHNN** để bên thứ ba **Xì Mi** xem dữ liệu tài khoản khi khách đồng ý.\n\n"
        "**Luồng chuyển hướng (Phụ lục 01, mục 3):** Xì Mi đưa khách tới `GET /authorize?response_type=code&client_id=xi-mi"
        "&redirect_uri=…&scope=AIS&state=…&code_challenge=…&code_challenge_method=S256` → khách **đăng nhập và bấm Đồng ý trên "
        "trang ngân hàng** (app ngân hàng giả lập; trong /docs dùng mục *Chỉ cho demo*) → ngân hàng chuyển khách về `redirect_uri"
        "?code=…&state=…` → `POST /token` (mã ủy quyền + `code_verifier`, PKCE; mã dùng 1 lần, sống 180 giây) → nhận "
        "`access_token` (1 giờ) + `refresh_token` → `GET /accounts`, `GET /accounts/{stk}/transactions` (header "
        "`Authorization: Bearer <access_token>`); quá 1 giờ: `POST /token` với `grant_type=refresh_token`.\n\n"
        "**Cả 3 ngân hàng mặc định dùng luồng chuyển hướng ở trên**, đúng Phụ lục 01 mục 3. Mã nguồn còn giữ hai kiểu ngoài mẫu để thử "
        "(cùng ra access_token + refresh_token): **duyệt trên app** (Ngân hàng B, luồng tách rời): `POST /consents/app` với số điện thoại khách → app B hiện yêu cầu, "
        "Xì Mi hiện **số khớp** cho khách chọn trong app → hỏi `GET /consents/app/{ma_yeu_cau}` tới khi có vé; **mã qua tin "
        "nhắn** (Ngân hàng C): `POST /consents/otp` với số tài khoản → ngân hàng nhắn mã 6 số tới số điện thoại khách đăng ký → `POST "
        "/consents/otp/{ma_yeu_cau}/verify` với mã khách đọc được → vé.\n\n"
        f"**Giới hạn:** quyền tối đa {SO_NGAY_TOI_DA} ngày; khách thu hồi lúc nào cũng được; ngân hàng ghi nhật ký mọi lần đọc; "
        "không có API chuyển tiền.\n\n"
        "**Xác thực bên thứ ba (demo):** header `X-Client-Id: xi-mi`, `X-Client-Secret: demo-secret-xi-mi`.\n\n"
        "Ngân hàng giả định, dữ liệu 100% giả lập – đội Xì Mi, AIC 2026."),
    openapi_tags=[
        {"name": "Danh mục", "description": "Ngân hàng và API đang mở"},
        {"name": "Sự đồng ý & token", "description": "Bên thứ ba xin quyền, nhận / làm mới / thu hồi token"},
        {"name": "Dữ liệu tài khoản", "description": "Đọc tài khoản và lịch sử giao dịch (mỗi lần đọc đều kiểm token, ghi nhật ký)"},
        {"name": "Chỉ cho demo (phía khách)", "description": "Thay cho thao tác của khách trong app ngân hàng – ngân hàng thật "
                                                           "KHÔNG mở các API này cho bên thứ ba"},
    ],
)


@app.exception_handler(LoiApi)
def _loi_api(_, e: LoiApi):
    return JSONResponse(status_code=e.http, content=dict(loi=e.ma, thong_diep=e.thong_diep))


# ------------------------------------------------------------------ xác thực
def ben_thu_ba(x_client_id: str = Header(..., description="Mã bên thứ ba đã ký hợp đồng (demo: xi-mi)"),
               x_client_secret: str = Header(..., description="Bí mật cấp kèm hợp đồng (demo: demo-secret-xi-mi)")) -> str:
    kh = KHACH_HANG_API.get(x_client_id)
    if not kh or not hmac.compare_digest(kh[1], x_client_secret):
        raise HTTPException(401, detail=dict(loi="chua_ky_hop_dong", thong_diep="client_id / client_secret không hợp lệ"))
    return kh[0]


def bearer(authorization: str = Header(..., description="Bearer <access_token>")) -> str:
    loai, _, tok = authorization.partition(" ")
    if loai.lower() != "bearer" or not tok:
        raise HTTPException(401, detail=dict(loi="thieu_token", thong_diep="cần header Authorization: Bearer <token>"))
    return tok.strip()


MaNH = Path(..., description="Mã ngân hàng: a, b, c", examples=["c"])


def _kiem_nh(nh):
    if nh not in NGAN_HANG_GL:
        raise LoiApi("ngan_hang_khong_ton_tai", f"không có ngân hàng {nh}", 404)


# ------------------------------------------------------------------ mô hình dữ liệu
class LayToken(BaseModel):
    grant_type: str = Field("authorization_code", description="authorization_code (đổi mã ủy quyền) | refresh_token (làm mới)")
    code: str | None = Field(None, description="authorization_code: mã ủy quyền nhận ở redirect_uri")
    redirect_uri: str = Field(KHACH_HANG_OAUTH["xi-mi"]["redirect_uri"], description="Phải trùng lúc mở /authorize")
    code_verifier: str | None = Field(None, description="authorization_code: chuỗi bí mật Xì Mi tạo; ngân hàng băm SHA-256 để so "
                                                        "với code_challenge")
    refresh_token: str | None = Field(None, description="refresh_token: vé làm mới nhận cùng access_token")


class XinOtp(BaseModel):
    so_tai_khoan: str = Field(..., examples=["8860010001"], description="Số tài khoản khách nhắn cho bên thứ ba")


class GuiOtp(BaseModel):
    otp: str = Field(..., examples=["482913"], description="Mã 6 số khách đọc trong tin nhắn của ngân hàng")


class XinTrenApp(BaseModel):
    so_dien_thoai: str = Field(..., examples=["0900000001"], description="Số điện thoại khách đăng ký app ngân hàng")


class KhachDuyet(BaseModel):
    so_dien_thoai: str = Field(..., examples=["0900000001"], description="Khách đang đăng nhập app ngân hàng bằng số này")
    ma_yeu_cau: str
    dong_y: bool = True
    so_chon: int | None = Field(None, description="Số khách chọn trong app (phải trùng số khớp bên thứ ba đưa)")


class KhachUyQuyen(BaseModel):
    so_dien_thoai: str = Field(..., examples=["0900000001"], description="Khách đăng nhập ngân hàng bằng số này")
    dong_y: bool = True
    tham_so: dict = Field(..., description="Các tham số trên đường dẫn /authorize (response_type, client_id, redirect_uri, scope, "
                                           "state, code_challenge, code_challenge_method)")


# ------------------------------------------------------------------ danh mục
@app.get("/", tags=["Danh mục"], summary="Các ngân hàng giả lập và API nhóm (b) đang mở")
def danh_muc():
    return dict(ngan_hang=[dict(ma=k, ten=v["ten"], dinh_dang=MO_TA_DINH_DANG[k], goc=f"/{k}/open-api/v1",
                                kieu_dong_y=KIEU_DONG_Y[k])
                           for k, v in NGAN_HANG_GL.items()],
                api=[dict(ma=a, mo_ta=m) for a, m in DANH_MUC_API],
                khong_co=["chuyển tiền", "thanh toán", "đổi thông tin tài khoản"],
                tai_lieu="/docs")


# ------------------------------------------------------------------ sự đồng ý & token
@app.get("/{nh}/open-api/v1/authorize", tags=["Sự đồng ý & token"],
         summary="API Xác nhận và lấy sự đồng ý của khách hàng – trang ủy quyền (luồng chuyển hướng)")
def authorize(request: Request, nh: str = MaNH, response_type: str = Query("code"), client_id: str = Query(..., examples=["xi-mi"]),
              redirect_uri: str = Query(...), scope: str = Query("AIS"), state: str = Query(...), code_challenge: str = Query(...),
              code_challenge_method: str = Query("S256")):
    """Trình duyệt của khách mở địa chỉ này. Ngân hàng kiểm bên thứ ba đã ký hợp đồng và redirect_uri đúng địa chỉ đã đăng ký,
    rồi chuyển sang trang đăng nhập / đồng ý (app ngân hàng giả lập). Gọi từ /docs (không phải trình duyệt mở trang) thì trả JSON."""
    ts = dict(response_type=response_type, client_id=client_id, redirect_uri=redirect_uri, scope=scope, state=state,
              code_challenge=code_challenge, code_challenge_method=code_challenge_method)
    yc = api.kiem_yeu_cau_uy_quyen(nh, ts)
    trang = f"{URL_APP_NGAN_HANG}/?" + urlencode(dict(nh=nh, **ts))
    if "text/html" in (request.headers.get("accept") or ""):
        return RedirectResponse(trang, status_code=302)
    return dict(trang_dang_nhap=trang, ben_thu_ba=yc["ben_thu_ba"], pham_vi=yc["pham_vi"], so_ngay=yc["so_ngay"],
                ghi_chu="Mở trang_dang_nhap trong trình duyệt: khách đăng nhập, bấm Đồng ý; ngân hàng chuyển về redirect_uri kèm code.")


@app.post("/{nh}/open-api/v1/token", tags=["Sự đồng ý & token"],
          summary="API Lấy mã truy cập (code + code_verifier, PKCE) và API Làm mới mã truy cập (refresh_token)")
def lay_token(body: LayToken, nh: str = MaNH, btb: str = Depends(ben_thu_ba)):
    """grant_type=authorization_code: đổi mã ủy quyền lấy access_token (1 giờ) + refresh_token (tới hết sự đồng ý).
    grant_type=refresh_token: đổi refresh_token lấy cặp vé mới; cặp cũ bỏ."""
    if body.grant_type == "authorization_code":
        if not body.code or not body.code_verifier:
            raise LoiApi("thieu_tham_so", "authorization_code cần code và code_verifier", 400)
        return api.cap_token(nh, body.code, body.code_verifier, btb, body.redirect_uri)
    if body.grant_type == "refresh_token":
        if not body.refresh_token:
            raise LoiApi("thieu_tham_so", "refresh_token cần refresh_token", 400)
        return api.lam_moi_token(nh, body.refresh_token, btb)
    raise LoiApi("grant_type_khong_ho_tro", "chỉ hỗ trợ authorization_code, refresh_token", 400)


@app.post("/{nh}/open-api/v1/revoke", tags=["Sự đồng ý & token"], summary="API Thu hồi mã truy cập (bên thứ ba tự thu hồi)")
def thu_hoi(nh: str = MaNH, btb: str = Depends(ben_thu_ba), tok: str = Depends(bearer)):
    dy = api.thu_hoi(nh, token=tok, boi="ben_thu_ba")
    return dict(ma_dong_y=dy["ma_dong_y"], trang_thai=dy["trang_thai"])


@app.post("/{nh}/open-api/v1/consents/otp", tags=["Sự đồng ý & token"],
          summary="Kiểu mã qua tin nhắn (Ngân hàng C) – bước 1: gửi số tài khoản, ngân hàng nhắn mã tới số điện thoại khách đăng ký")
def xin_otp(body: XinOtp, nh: str = MaNH, btb: str = Depends(ben_thu_ba)):
    """Ngân hàng tìm chủ tài khoản và nhắn mã 6 số (5 phút, sai 5 lần là hủy) tới số điện thoại chủ tài khoản đăng ký ở NGÂN
    HÀNG. Bên thứ ba không nhận mã, chỉ nhận số điện thoại đã che bớt."""
    return api.yeu_cau_otp(nh, "xi-mi", body.so_tai_khoan)


@app.post("/{nh}/open-api/v1/consents/otp/{ma_yeu_cau}/verify", tags=["Sự đồng ý & token"],
          summary="Kiểu mã qua tin nhắn – bước 2: gửi mã khách đọc được → access_token + refresh_token")
def gui_otp(ma_yeu_cau: str, body: GuiOtp, nh: str = MaNH, btb: str = Depends(ben_thu_ba)):
    try:
        return api.xac_nhan_otp(nh, ma_yeu_cau, body.otp, "xi-mi")
    except LoiApi as e:
        if e.ma == "otp_sai":
            return JSONResponse(status_code=400, content=dict(loi=e.ma, thong_diep=e.thong_diep, con_lai=getattr(e, "con_lai", 0)))
        raise


@app.post("/{nh}/open-api/v1/consents/app", tags=["Sự đồng ý & token"],
          summary="Kiểu duyệt trên app (Ngân hàng B) – bước 1: gửi số điện thoại, app ngân hàng hiện yêu cầu; nhận SỐ KHỚP")
def xin_tren_app(body: XinTrenApp, nh: str = MaNH, btb: str = Depends(ben_thu_ba)):
    """Ngân hàng đẩy thông báo tới app trên điện thoại khách; app hiện 3 số. Bên thứ ba nhận số khớp để hiện cho khách: khách
    chọn đúng số đó trong app và nhập PIN mới duyệt được (chọn sai là hủy)."""
    return api.yeu_cau_tren_app(nh, "xi-mi", body.so_dien_thoai)


@app.get("/{nh}/open-api/v1/consents/app/{ma_yeu_cau}", tags=["Sự đồng ý & token"],
         summary="Kiểu duyệt trên app – bước 2: hỏi kết quả (cho | tu_choi | het_han | huy_sai_so | da_duyet + vé, chỉ một lần)")
def hoi_tren_app(ma_yeu_cau: str, nh: str = MaNH, btb: str = Depends(ben_thu_ba)):
    return api.kiem_tra_yeu_cau_tren_app(nh, ma_yeu_cau, "xi-mi")


# ------------------------------------------------------------------ dữ liệu tài khoản
@app.get("/{nh}/open-api/v1/accounts", tags=["Dữ liệu tài khoản"], summary="Danh sách tài khoản của khách đã đồng ý")
def tai_khoan(nh: str = MaNH, btb: str = Depends(ben_thu_ba), tok: str = Depends(bearer)):
    return dict(ngan_hang=ten_nh(nh), tai_khoan=api.ds_tai_khoan(nh, tok))


@app.get("/{nh}/open-api/v1/accounts/{stk}", tags=["Dữ liệu tài khoản"], summary="Chi tiết một tài khoản")
def chi_tiet(stk: str, nh: str = MaNH, btb: str = Depends(ben_thu_ba), tok: str = Depends(bearer)):
    return api.chi_tiet_tai_khoan(nh, tok, stk)


@app.get("/{nh}/open-api/v1/accounts/{stk}/transactions", tags=["Dữ liệu tài khoản"],
         summary="Lịch sử giao dịch (mỗi ngân hàng một định dạng)")
def giao_dich(stk: str, nh: str = MaNH,
              tu: datetime | None = Query(None, description="Từ thời điểm (giờ Việt Nam), vd 2026-12-28T00:00:00"),
              den: datetime | None = Query(None, description="Tới thời điểm; bỏ trống = bây giờ (giờ demo)"),
              gioi_han: int = Query(500, ge=1, le=5000, description="Số dòng tối đa, mới nhất trước"),
              btb: str = Depends(ben_thu_ba), tok: str = Depends(bearer)):
    den = (den or sl.gio_hien_tai(kho.doc_moc())).replace(tzinfo=None)
    kq = api.lich_su_giao_dich(nh, tok, stk, den, tu.replace(tzinfo=None) if tu else None)
    b = kq.pop("giao_dich")
    kq["mo_ta_dinh_dang"] = MO_TA_DINH_DANG[nh]
    kq["so_dong"] = len(b)
    kq["giao_dich"] = b.iloc[::-1].head(gioi_han).to_dict(orient="records")
    return kq


# ------------------------------------------------------------------ chỉ cho demo: thao tác của khách trong app ngân hàng
@app.post("/{nh}/demo/customer/authorize", tags=["Chỉ cho demo (phía khách)"],
          summary="Khách đăng nhập + bấm Đồng ý / Từ chối trên trang ngân hàng → trả địa chỉ chuyển về (kèm code)")
def khach_uy_quyen(body: KhachUyQuyen, nh: str = MaNH):
    r = api.uy_quyen(nh, body.tham_so, body.so_dien_thoai, body.dong_y)
    return dict(chuyen_ve=r["chuyen_ve"], ma_dong_y=r["ma_dong_y"], trang_thai=r["trang_thai"], het_han=r["het_han"])


@app.post("/{nh}/demo/customer/app-approve", tags=["Chỉ cho demo (phía khách)"],
          summary="Khách duyệt / từ chối yêu cầu trong app ngân hàng (chọn số khớp + PIN trong app)")
def khach_duyet(body: KhachDuyet, nh: str = MaNH):
    return api.duyet_tren_app(nh, body.ma_yeu_cau, body.so_dien_thoai, body.dong_y, body.so_chon)


@app.get("/{nh}/demo/customer/sms", tags=["Chỉ cho demo (phía khách)"],
         summary="Tin nhắn ngân hàng gửi tới điện thoại khách (để lấy mã khi thử trong /docs)")
def tin_nhan(so_dien_thoai: str = Query(..., examples=["0900000001"]), nh: str = MaNH):
    _kiem_nh(nh)
    sdt = lk.chuan_sdt(so_dien_thoai)[0] or ""
    if not lk.tim_ho(sdt):
        raise LoiApi("khong_tim_thay", "không có khách này", 404)
    return dict(tin_nhan=[dict(tu=t["tu"], noi_dung=t["noi_dung"], luc=t["luc"]) for t in kho.dien_thoai(sdt)["tin_nhan"][-5:]])


@app.get("/{nh}/demo/customer/access-log", tags=["Chỉ cho demo (phía khách)"],
         summary="Nhật ký truy cập ngân hàng ghi lại (khách xem trong app)")
def nhat_ky(so_dien_thoai: str = Query(..., examples=["0900000001"]), nh: str = MaNH):
    _kiem_nh(nh)
    if not lk.tim_ho(lk.chuan_sdt(so_dien_thoai)[0] or ""):
        raise LoiApi("khong_tim_thay", "không có khách này", 404)
    return dict(nhat_ky=api.nhat_ky_truy_cap(nh, so_dien_thoai, 50))


if __name__ == "__main__":
    import uvicorn
    print(f"Open API giả lập: http://localhost:{CONG}/docs   (Ctrl+C để tắt)")
    uvicorn.run(app, host="127.0.0.1", port=CONG, log_level="warning")
