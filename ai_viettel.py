"""AI CỦA VIETTEL (Viettel AI Model Hub, platform.viettelai.vn) và cách nối nhiều AI với nhau.

Tài liệu đọc ngày 26/12/2026 trên trang Model Hub:
- Chữ:   POST {GOC}/chat/completions, khuôn chung kiểu OpenAI, khóa gửi ở đầu "Authorization: Bearer". Mô hình "VAI-1.3" (Viettel phát triển trên Nemotron 3 Super,
         huấn luyện thêm tiếng Việt, công bố 16/12/2026): gọi hàm CÓ, trả JSON CÓ, đọc ảnh KHÔNG.
- Ảnh:   cùng địa chỉ, mô hình "Qwen3-VL-32B-Instruct-FP8" (của Alibaba, chạy trên máy chủ Viettel).
- Giọng: POST {GOC}/audio/transcriptions, mô hình "vai-stt".
- Giá niêm yết (credits; gói 240.000 đồng = 240.000 credits; chưa VAT): VAI-1.3 1.800 vào / 3.550 ra mỗi triệu token; Qwen3-VL-32B 4.140 / 16.600; vai-stt 666 mỗi phút.
  Tài khoản mới được tặng 60.000 credits.

Vì sao dùng: mô hình hiểu tiếng Việt, dữ liệu xử lý ở Việt Nam (theo lời giới thiệu của Viettel) nên đỡ phần chuyển dữ liệu ra nước ngoài (Nghị định 356/2025/NĐ-CP).
Lưu ý: chính sách của Model Hub cho phép dùng dữ liệu để huấn luyện AI (Điều 3) → vẫn che tên, số tài khoản như với mọi AI khác, đừng gửi ảnh thật của khách.

Khóa: VIETTEL_API_KEY trong .streamlit/secrets.toml. Thứ tự dùng AI: AI_UU_TIEN, ví dụ "viettel,gemini,claude" (mặc định claude,gemini,viettel)."""
import base64
import hashlib
import json
import re
import secrets
import time
import urllib.error
import urllib.request
from datetime import date

from ai_gemini import (HD_CHEP_LOI, HD_DIEN_GIAI, HD_DOC_BILL, HD_Y_DINH, TAM_NGHI_GIAY, Y_DINH_HOP_LE, LoiAI, doc_json, lam_sach_anh,  # noqa: F401
                       thu_nho_anh)

GOC = "https://viettelai.vn/model-as-a-service/v1"
MO_HINH_CHU, MO_HINH_ANH, MO_HINH_GIONG = "VAI-1.3", "Qwen3-VL-32B-Instruct-FP8", "vai-stt"
GIA = {MO_HINH_CHU: (1_800, 3_550), MO_HINH_ANH: (4_140, 16_600)}  # credits mỗi triệu token vào / ra
_KHOA_HONG = re.compile(r"\((401|403)\)|không hợp lệ|bị thu hồi|không có quyền|hết credits|hết tín dụng", re.I)


def _bo_suy_nghi(chu):
    """Mô hình suy luận có thể trả kèm đoạn nháp <think>…</think>: bỏ, chỉ giữ câu trả lời."""
    return re.sub(r"<think>.*?</think>", "", str(chu or ""), flags=re.S).split("</think>")[-1].strip()


class ViettelAI:
    ten = "Viettel"

    def __init__(self, api_key, model=None, goc=GOC, stt=None):
        self.khoa, self.model, self.goc, self.stt = api_key, model or MO_HINH_CHU, goc.rstrip("/"), stt
        self.bo_nho, self.luot_cuoi, self.model_dang_dung = {}, [], None
        self.tam_nghi_den, self.loi_lien_tiep = 0.0, 0
        self.credits, self._ngay = 0.0, date.today()

    # ---------- gọi mạng
    def _gui(self, duong, du_lieu, loai, cho):
        if time.time() < self.tam_nghi_den:
            raise LoiAI(f"Viettel AI vừa lỗi liên tiếp → tạm nghỉ thêm {int(self.tam_nghi_den - time.time())} giây")
        req = urllib.request.Request(self.goc + duong, data=du_lieu, method="POST", headers={"Authorization": f"Bearer {self.khoa}", "Content-Type": loai})
        t = time.time()
        try:
            with urllib.request.urlopen(req, timeout=max(2.0, cho)) as r:
                kq = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            chu = e.read()[:300].decode("utf-8", "replace") if e.fp else ""
            self.luot_cuoi.append(dict(mo_hinh=self.model, ms=int((time.time() - t) * 1000), ket_qua=f"lỗi {e.code}"))
            if e.code in (401, 403):
                raise LoiAI(f"Khóa Viettel AI không hợp lệ hoặc không có quyền ({e.code})") from e
            if e.code == 402 or re.search(r"credit|balance|quota", chu, re.I):
                raise LoiAI(f"Viettel AI báo hết credits hoặc hết hạn mức ({e.code})") from e
            if e.code == 429 or e.code >= 500:
                self._loi()
                raise LoiAI(f"Viettel AI đang bận ({e.code})") from e
            raise LoiAI(f"Viettel AI không nhận yêu cầu ({e.code}): {chu[:160]}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            self._loi()
            raise LoiAI(f"Không gọi được Viettel AI ({type(e).__name__})") from e
        except ValueError as e:
            raise LoiAI("Viettel AI trả dữ liệu không đọc được") from e
        self.loi_lien_tiep = 0
        self.luot_cuoi.append(dict(mo_hinh=self.model, ms=int((time.time() - t) * 1000), ket_qua="ok"))
        return kq

    def _loi(self):
        self.loi_lien_tiep += 1
        if self.loi_lien_tiep >= 2:
            self.tam_nghi_den, self.loi_lien_tiep = time.time() + TAM_NGHI_GIAY, 0

    def _tinh_credits(self, mo_hinh, usage):
        if self._ngay != date.today():
            self._ngay, self.credits = date.today(), 0.0
        vao, ra = GIA.get(mo_hinh, GIA[MO_HINH_CHU])
        self.credits += (int((usage or {}).get("prompt_tokens") or 0) * vao + int((usage or {}).get("completion_tokens") or 0) * ra) / 1e6

    def tom_tat_chi_phi(self):
        return f"{self.credits:.1f} credits hôm nay"

    def _chat(self, tin, cho, cong_cu=None, la_json=False, toi_da=1200, mo_hinh=None, nhiet=0.2):
        mo_hinh = mo_hinh or self.model
        than = dict(model=mo_hinh, messages=tin, temperature=nhiet, max_tokens=toi_da, stream=False)
        if cong_cu:
            than.update(tools=[dict(type="function", function=dict(name=k["name"], description=k["description"], parameters=k["parameters"])) for k in cong_cu], tool_choice="auto")
        if la_json:
            than["response_format"] = {"type": "json_object"}
        kq = self._gui("/chat/completions", json.dumps(than, ensure_ascii=False).encode("utf-8"), "application/json", cho)
        chon = (kq.get("choices") or [{}])[0].get("message") if isinstance(kq, dict) else None
        if not chon:
            raise LoiAI("Viettel AI không trả lời")
        self.model_dang_dung = kq.get("model") or mo_hinh
        self._tinh_credits(mo_hinh, kq.get("usage"))
        return chon

    def _chu(self, noi_dung, he_thong, cho, la_json=False, toi_da=1200):
        chu = _bo_suy_nghi(self._chat([dict(role="system", content=he_thong), dict(role="user", content=noi_dung)], cho, la_json=la_json, toi_da=toi_da).get("content"))
        if not chu:
            raise LoiAI("Viettel AI trả lời trống")
        return chu

    # ---------- các việc bot cần (cùng tên hàm với ai_gemini, ai_claude)
    def tro_chuyen_cong_cu(self, lich_su, he_thong, khai_bao, chay_ham, so_buoc=5, cho_toi_da=15.0):
        """Vòng tác tử: mô hình chọn hàm, xem kết quả, gọi tiếp hoặc trả lời. Trả (câu trả lời, [(tên hàm, tham số, kết quả)])."""
        he = "\n\n".join(x for x in he_thong if x) if isinstance(he_thong, tuple) else he_thong
        tin = [dict(role="system", content=he)] + [dict(role="assistant" if v == "model" else "user", content=c) for v, c in lich_su]
        cac_lan, bat_dau, self.luot_cuoi = [], time.time(), []
        for _ in range(so_buoc):
            con = cho_toi_da - (time.time() - bat_dau)
            if con <= 2:
                raise LoiAI("Tác tử AI quá thời gian chờ")
            m = self._chat(tin, con, cong_cu=khai_bao)
            goi = m.get("tool_calls") or []
            if not goi:
                chu = _bo_suy_nghi(m.get("content"))
                if not chu:
                    raise LoiAI("Viettel AI không trả lời")
                return chu, cac_lan
            tin.append(dict(role="assistant", content=m.get("content") or "", tool_calls=goi))
            for x in goi:
                f = x.get("function") or {}
                try:
                    ts = f.get("arguments")
                    ts = ts if isinstance(ts, dict) else json.loads(ts or "{}")
                except ValueError:
                    ts = None
                kq = chay_ham(f.get("name"), ts) if isinstance(ts, dict) else {"loi": "tham số không phải JSON, gọi lại cho đúng"}
                cac_lan.append((f.get("name"), ts or {}, kq))
                tin.append(dict(role="tool", tool_call_id=x.get("id") or "", content=json.dumps(kq, ensure_ascii=False, default=str, separators=(",", ":"))))
        raise LoiAI("Tác tử AI gọi hàm quá nhiều bước")

    def hieu_y_dinh(self, cau_da_che, cho_toi_da=8.0):
        khoa = ("yd", cau_da_che.strip().lower())
        if khoa in self.bo_nho:
            return dict(self.bo_nho[khoa], tu_bo_nho=True)
        kq = doc_json(self._chu(cau_da_che, HD_Y_DINH, cho_toi_da, la_json=True, toi_da=500))
        ds = [y for y in kq.get("y_dinh", []) if isinstance(y, dict) and y.get("loai") in Y_DINH_HOP_LE][:3]
        try:
            tin_cay = float(kq.get("do_tin_cay") if kq.get("do_tin_cay") is not None else 0.5)
        except (TypeError, ValueError):
            tin_cay = 0.5
        kq = dict(y_dinh=ds or [{"loai": "khong_ro", "tham_so": {}}], do_tin_cay=tin_cay, hoi_lai=kq.get("hoi_lai") if isinstance(kq.get("hoi_lai"), str) else None)
        self.bo_nho[khoa] = kq
        return kq

    def dien_giai(self, cau_hoi, dieu_khoan, goi, cho_toi_da=8.0):
        nguon = "\n".join(f"[{d['ma']} – {d['nguon']}] {d['tieu_de']}: {d['noi_dung']}" for d in dieu_khoan)
        return self._chu(f"Điều khoản:\n{nguon}\n\nCâu hỏi của khách: {cau_hoi}", HD_DIEN_GIAI.format(goi=goi), cho_toi_da, toi_da=600)

    def json_ngan(self, noi_dung, he_thong, cho_toi_da=9.0):
        return doc_json(self._chu(noi_dung, he_thong, cho_toi_da, la_json=True))

    def doan_loai_tien(self, ds, he_thong, cho_toi_da=9.0):
        return doc_json(self._chu("\n".join(f"{i}. {x}" for i, x in enumerate(ds, 1)), he_thong, cho_toi_da, la_json=True, toi_da=2500))

    def doc_anh_bill(self, du_lieu, mime, cho_toi_da=40.0):
        """VAI-1.3 không đọc ảnh → dùng Qwen3-VL trên cùng Model Hub. Ảnh gửi nguyên, không che trước được."""
        du_lieu, mime = thu_nho_anh(du_lieu, mime)
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            raise LoiAI(f"Định dạng ảnh chưa hỗ trợ ({mime})")
        anh = f"data:{mime};base64,{base64.b64encode(du_lieu).decode('ascii')}"
        m = self._chat([dict(role="system", content=HD_DOC_BILL), dict(role="user", content=[dict(type="text", text="Đọc ảnh này, chỉ trả JSON."),
                                                                                               dict(type="image_url", image_url=dict(url=anh))])],
                       cho_toi_da, la_json=True, toi_da=4000, mo_hinh=MO_HINH_ANH, nhiet=0.0)
        return lam_sach_anh(doc_json(_bo_suy_nghi(m.get("content"))))

    def chep_loi(self, du_lieu, mime, cho_toi_da=12.0):
        khoa = ("stt", hashlib.sha1(du_lieu).hexdigest())
        if khoa in self.bo_nho:
            return dict(self.bo_nho[khoa], tu_bo_nho=True)
        ranh, duoi = "----XiMi" + secrets.token_hex(12), {"audio/mpeg": "mp3", "audio/mp4": "m4a", "audio/aac": "aac", "audio/ogg": "ogg", "audio/amr": "amr"}.get(mime, "wav")
        than = b"".join(f'--{ranh}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in (("model", MO_HINH_GIONG), ("language", "vi")))
        than += f'--{ranh}\r\nContent-Disposition: form-data; name="file"; filename="tin_thoai.{duoi}"\r\nContent-Type: {mime}\r\n\r\n'.encode() + du_lieu + f"\r\n--{ranh}--\r\n".encode()
        try:
            chu = str(self._gui("/audio/transcriptions", than, f"multipart/form-data; boundary={ranh}", cho_toi_da).get("text") or "").strip()
        except LoiAI:
            if self.stt is None:
                raise
            return self.stt.chep_loi(du_lieu, mime, cho_toi_da)
        kq = dict(van_ban=chu, nghe_ro=bool(chu))
        self.bo_nho[khoa] = kq
        return kq

    def kiem_tra(self):
        t = time.time()
        try:
            self._chu("Trả lời đúng một chữ: chào", "Bạn trả lời thật ngắn.", 15, toi_da=200)
            return True, f"{self.ten} {self.model_dang_dung} ({int((time.time() - t) * 1000)} ms)"
        except LoiAI as e:
            return False, str(e)


class AINoiTiep:
    """Nhiều AI xếp hàng: cái đầu lỗi thì thử cái sau, hỏng khóa thì bỏ hẳn, hết cả hàng thì bot dùng quy tắc. Dùng như một AI thường."""

    def __init__(self, ds, bao=print):
        self.ds, self.bao, self._dung = list(ds), bao, None
        self.bo_nho = {}

    @property
    def dang(self):
        return self._dung if self._dung in self.ds else (self.ds[0] if self.ds else None)

    ten = property(lambda s: getattr(s.dang, "ten", "AI"))
    model = property(lambda s: getattr(s.dang, "model", None))
    model_dang_dung = property(lambda s: getattr(s.dang, "model_dang_dung", None))
    chi_phi = property(lambda s: getattr(s.dang, "chi_phi", None))

    @property
    def luot_cuoi(self):
        return [x for a in self.ds for x in (getattr(a, "luot_cuoi", None) or [])]

    @luot_cuoi.setter
    def luot_cuoi(self, v):
        for a in self.ds:
            try:
                a.luot_cuoi = list(v)
            except AttributeError:
                pass

    def tom_tat_chi_phi(self):
        return "; ".join(f"{a.ten}: {a.tom_tat_chi_phi()}" for a in self.ds if hasattr(a, "tom_tat_chi_phi")) or "chưa tính"

    def _thu(self, ham, *a, cho_toi_da, **k):
        loi, bat_dau = None, time.time()
        for ai in list(self.ds):
            con = cho_toi_da - (time.time() - bat_dau)
            if not hasattr(ai, ham) or con < 2.5:
                continue
            try:
                kq = getattr(ai, ham)(*a, cho_toi_da=con, **k)
                self._dung = ai
                return kq
            except LoiAI as e:
                loi = e
                if _KHOA_HONG.search(str(e)) and len(self.ds) > 1:
                    self.ds.remove(ai)
                    self.bao(f"[AI] Bỏ {ai.ten} khỏi hàng: {str(e)[:120]}")
        raise loi or LoiAI("Không còn AI nào trả lời kịp")

    def tro_chuyen_cong_cu(self, lich_su, he_thong, khai_bao, chay_ham, so_buoc=5, cho_toi_da=15.0):
        return self._thu("tro_chuyen_cong_cu", lich_su, he_thong, khai_bao, chay_ham, so_buoc=so_buoc, cho_toi_da=cho_toi_da)

    def hieu_y_dinh(self, cau, cho_toi_da=8.0):
        return self._thu("hieu_y_dinh", cau, cho_toi_da=cho_toi_da)

    def dien_giai(self, cau_hoi, dieu_khoan, goi, cho_toi_da=8.0):
        return self._thu("dien_giai", cau_hoi, dieu_khoan, goi, cho_toi_da=cho_toi_da)

    def json_ngan(self, noi_dung, he_thong, cho_toi_da=9.0):
        return self._thu("json_ngan", noi_dung, he_thong, cho_toi_da=cho_toi_da)

    def doan_loai_tien(self, ds, he_thong, cho_toi_da=9.0):
        return self._thu("doan_loai_tien", ds, he_thong, cho_toi_da=cho_toi_da)

    def doc_anh_bill(self, du_lieu, mime, cho_toi_da=40.0):
        return self._thu("doc_anh_bill", du_lieu, mime, cho_toi_da=cho_toi_da)

    def doc_pdf(self, du_lieu, he_thong, cho_toi_da=90.0):
        return self._thu("doc_pdf", du_lieu, he_thong, cho_toi_da=cho_toi_da)

    def chep_loi(self, du_lieu, mime, cho_toi_da=12.0):
        return self._thu("chep_loi", du_lieu, mime, cho_toi_da=cho_toi_da)

    def kiem_tra(self):
        """Gọi thử từng AI lúc bật bot: bỏ cái hỏng khóa, chọn cái đầu tiên chạy được."""
        tot, hong = [], []
        for ai in list(self.ds):
            duoc, mo_ta = ai.kiem_tra()
            (tot if duoc else hong).append((ai, mo_ta))
            if not duoc and _KHOA_HONG.search(mo_ta) and len(self.ds) > 1:
                self.ds.remove(ai)
        if tot:
            self._dung = tot[0][0]
        return bool(tot), " | ".join([f"dùng {a.ten}: {m}" if i == 0 else f"dự phòng {a.ten}: {m}" for i, (a, m) in enumerate(tot)] + [f"KHÔNG dùng được {a.ten}: {m}" for a, m in hong])


def tao_ai_noi_tiep(khoa, uu_tien=None, bao=print):
    """khoa: dict(claude, viettel, gemini, model_claude, model_gemini, model_viettel, tran_usd_ngay). Một khóa → AI đó; nhiều khóa → AINoiTiep; không có → None."""
    from ai_claude import ClaudeAI
    from ai_gemini import GeminiAI
    ds, co = {}, lambda x: bool(x) and not str(x).startswith("DAN_")
    tao = dict(gemini=lambda: GeminiAI(khoa["gemini"], khoa.get("model_gemini")), viettel=lambda: ViettelAI(khoa["viettel"], khoa.get("model_viettel"), stt=ds.get("gemini")),
               claude=lambda: ClaudeAI(khoa["claude"], khoa.get("model_claude"), khoa.get("tran_usd_ngay"), stt=ds.get("viettel") or ds.get("gemini")))
    for ten in ("gemini", "viettel", "claude"):  # tạo theo thứ tự này để AI sau mượn phần nghe tin thoại của AI trước
        if co(khoa.get(ten)):
            try:
                ds[ten] = tao[ten]()
            except Exception as e:  # noqa: BLE001
                bao(f"Không khởi tạo được {ten} ({str(e)[:100]})")
    thu_tu = [x.strip().lower() for x in str(uu_tien or "claude,gemini,viettel").split(",")]
    hang = [ds[x] for x in thu_tu if x in ds] + [a for x, a in ds.items() if x not in thu_tu]
    return None if not hang else hang[0] if len(hang) == 1 else AINoiTiep(hang, bao)