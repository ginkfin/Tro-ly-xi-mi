"""THUẾ HỘ KINH DOANH – doanh thu năm để tính thuế, so với ngưỡng 1 tỷ, ước tính số thuế. Không gọi AI.

Doanh thu năm = tiền hàng vào các ngân hàng Xì Mi đang xem (sau khi đã tách tiền tự chuyển, giải ngân, hoàn tiền, tiền cá nhân
chủ hộ đánh dấu, tiền rút từ ví về mà chủ hộ đã báo) + tiền sàn TMĐT trả về + tiền mặt và tiền bán qua ví (MoMo…) chủ hộ tự ghi.
Tiền sàn VẪN tính vào ngưỡng 1 tỷ (doanh thu năm gồm cả phần sàn đã khấu trừ, nộp thay – Nghị định 68/2026/NĐ-CP Điều 8 khoản 1
điểm b, sửa bởi 141/2026); phần thuế sàn đã khấu trừ (Nghị định 117/2025/NĐ-CP) được trừ khi tính số còn phải nộp, khấu trừ dư
thì bù trừ / hoàn (NĐ 68 Điều 12 khoản 3); cả năm từ 1 tỷ trở xuống thì phần sàn đã khấu trừ là nộp thừa, hộ xin hoàn (Điều 12
khoản 1). Năm 2026, GTGT còn được giảm 20% tỷ lệ khi xuất hóa đơn cho hàng hóa, dịch vụ thuộc diện giảm (Nghị quyết 204/2025/QH15)
– Xì Mi không biết khoản nào có hóa đơn nên hiện CẢ HAI số: chưa giảm (tính cho chắc) và nếu có hóa đơn. Trong phần tiền hàng có một phần "tạm tính" (khoản
không có dấu hiệu nào): cơ quan thuế vẫn tính là doanh thu cho tới khi chủ hộ chứng minh khác, nên Xì Mi cũng cộng vào, nhưng
nói rõ phần đó bao nhiêu – chủ hộ xem lại các khoản đó là có thể hạ doanh thu xuống.

Ước tính chỉ để chủ hộ biết trước; số chính thức do chủ hộ kê khai và cơ quan thuế xác định.
"""
from datetime import datetime, timedelta

import cau_hinh_thue as ct
import nghiep_vu as nv


def pt(x):
    """0.005 → "0,5%"."""
    return f"{x * 100:g}".replace(".", ",") + "%"


def la_vi(m):
    return (m.get("nguon") or "tien_mat") == "vi"


def doanh_thu_nam(gd_ho, nam, den: datetime, tien_mat=()):
    """Số liệu doanh thu năm `nam` tới thời điểm `den`. tien_mat: [dict(ngay 'YYYY-MM-DD', so_tien, nguon)] chủ hộ tự ghi –
    cả tiền mặt lẫn tiền bán qua ví (nguon "vi"); cả hai đều cộng vào doanh thu."""
    tu = datetime(nam, 1, 1)
    v = gd_ho[(gd_ho["thoi_gian"] >= tu) & (gd_ho["thoi_gian"] <= den)] if gd_ho is not None and len(gd_ho) else None
    ban = v[v["loai"] == "ban_hang"] if v is not None else None
    tm = [m for m in tien_mat if str(m["ngay"])[:4] == str(nam) and m["ngay"] <= den.date().isoformat()]
    gt = nv.cong_ghi_tay(tm)  # tiền mặt, tiền ví, bán chịu (+), trả hàng (−), tiền vào ngân hàng chưa nối chủ hộ gửi ảnh
    tien_vi, so_lan_vi, tien_tm = gt["tien_vi"], gt["so_tien_vi"], gt["tien_mat"]
    ck = int(ban["so_tien"].sum()) if ban is not None and len(ban) else 0
    # tạm tính: khoản không có dấu hiệu nào + khoản rút ví về chưa hỏi (có thể là tiền ví chủ hộ đã báo → đang đếm 2 lần)
    co_ban = ban is not None and len(ban)
    co_v = v is not None and len(v)
    tam = int(ban.loc[ban["xac_nhan"].isin(["mac_dinh", "rut_vi", "nop_tm"]), "so_tien"].sum()) if co_ban else 0
    rut_cho = int(ban.loc[ban["xac_nhan"] == "rut_vi", "so_tien"].sum()) if co_ban else 0
    nop_cho = int(ban.loc[ban["xac_nhan"] == "nop_tm", "so_tien"].sum()) if co_ban else 0
    rut_da_bao = int(v.loc[v["loai"] == "rut_vi", "so_tien"].sum()) if co_v else 0
    nop_da_ghi = int(v.loc[v["loai"] == "nop_tm", "so_tien"].sum()) if co_v else 0
    trung_ten = int(v.loc[(v["loai"] == "tu_chuyen") & (v["xac_nhan"] == "trung_ten"), "so_tien"].sum()) if co_v else 0
    san = int(v.loc[v["loai"] == "san_tmdt", "so_tien"].sum()) if v is not None and len(v) else 0
    thu_no = int(v.loc[v["loai"] == "thu_no", "so_tien"].sum()) if co_v else 0  # khách trả nợ: đã tính lúc bán chịu
    tu_du_lieu = gd_ho["thoi_gian"].min().date() if gd_ho is not None and len(gd_ho) else None  # ngày đầu tiên ngân hàng có dữ liệu
    # số "từ đầu năm" chủ hộ báo (trước khi dùng Xì Mi) là TỔNG tới ngày đó: chỉ cộng phần vượt quá những gì sổ đã có chi tiết, khỏi tính hai lần
    dau_ky = 0
    for m in [m for m in tm if nv.nguon_cua(m) == "dau_ky"]:
        truoc = nv.cong_ghi_tay([x for x in tm if x["ngay"] <= m["ngay"]])
        if m.get("kieu") == "tien_mat":
            co = truoc["tien_mat"]
        else:
            v0 = v[(v["thoi_gian"].dt.date <= datetime.fromisoformat(m["ngay"]).date()) & v["loai"].isin(["ban_hang", "san_tmdt"])] if co_v else None
            co = truoc["doanh_thu"] + (int(v0["so_tien"].sum()) if v0 is not None and len(v0) else 0)
        dau_ky += max(0, int(m["so_tien"]) - co)
    # dự phóng cả năm: nhịp bán 90 ngày gần nhất (hộ mới có dữ liệu vài tháng vẫn đúng) × số ngày còn lại của năm
    cuoi_nam = datetime(nam, 12, 31, 23, 59, 59)
    con_ngay = max(0, (cuoi_nam.date() - den.date()).days)
    du_phong = None
    if con_ngay and ban is not None and len(ban):
        tu90 = max(den - timedelta(days=90), datetime.combine(tu_du_lieu, datetime.min.time()))
        so_ngay = max(1, (den - tu90).days)
        nhip = ban.loc[ban["thoi_gian"] >= tu90, "so_tien"].sum() / so_ngay
        nhip += sum(nv.DAU_NGUON.get(nv.nguon_cua(m), 1) * int(m["so_tien"]) for m in tm
                    if m["ngay"] >= tu90.date().isoformat()) / so_ngay
        nhip += v.loc[(v["loai"] == "san_tmdt") & (v["thoi_gian"] >= tu90), "so_tien"].sum() / so_ngay
        du_phong = int(ck + gt["doanh_thu"] + san + dau_ky + nhip * con_ngay)
    return dict(nam=nam, den=den, chuyen_khoan=ck, tam_tinh=tam, chac_chan=ck - tam, tien_mat=tien_tm, so_lan_tien_mat=gt["so_tien_mat"],
                tien_vi=tien_vi, so_lan_tien_vi=so_lan_vi, rut_vi_cho=rut_cho, rut_vi_da_bao=rut_da_bao,
                nop_tm_cho=nop_cho, nop_tm_da_ghi=nop_da_ghi, trung_ten_cho=trung_ten,
                ban_chiu=gt["ban_chiu"], so_ban_chiu=gt["so_ban_chiu"], tra_hang=gt["tra_hang"], so_tra_hang=gt["so_tra_hang"],
                no_cu=gt["no_cu"], so_no_cu=gt["so_no_cu"],
                anh_nh=gt["anh_nh"], so_anh_nh=gt["so_anh_nh"], thu_no=thu_no,
                tong=ck + gt["doanh_thu"] + san + dau_ky, dau_ky=dau_ky, san_tmdt=san, du_phong=du_phong, con_ngay=con_ngay,
                du_lieu_tu=tu_du_lieu if tu_du_lieu and tu_du_lieu > tu.date() else None)


def thue_san_khau_tru(san, nganh):
    """Thuế sàn TMĐT đã khấu trừ (ước tính) trên `san` đồng doanh thu bán qua sàn: tỷ lệ % theo ngành (Nghị định 117/2025/NĐ-CP).
    Xì Mi chỉ thấy tiền sàn TRẢ VỀ (đã trừ phí, thuế) – doanh thu thật trên sàn là giá trị đơn hàng, cao hơn – nên đây là mức thấp;
    số đúng nằm trong chứng từ khấu trừ thuế sàn gửi."""
    tl = ct.TY_LE_NGANH[nganh]
    g, t = round(san * tl["gtgt"], -3), round(san * tl["tncn"], -3)
    return dict(gtgt=g, tncn=t, tong=g + t)


def uoc_tinh_thue(doanh_thu, nganh, nam, san=0):
    """Thuế ước tính theo cách tính trên doanh thu. doanh_thu: doanh thu năm GỒM cả tiền sàn; san: phần bán qua sàn (sàn đã khấu trừ
    thuế). Trả dict(gtgt, tncn, tong = thuế cả năm, san_khau_tru, con_nop = còn phải nộp, nop_thua, ghi_chu[], giam_gtgt = tỷ lệ
    giảm GTGT năm đó (0 nếu không có), gtgt_hd / tong_hd = số GTGT / tổng nếu MỌI khoản có xuất hóa đơn và thuộc diện giảm)."""
    ng = ct.nguong(nam)
    tl = ct.TY_LE_NGANH[nganh]
    mien = ng["mien"]
    kt = thue_san_khau_tru(san, nganh) if san else dict(gtgt=0, tncn=0, tong=0)
    if doanh_thu <= mien:
        return dict(gtgt=0, tncn=0, tong=0, vuot=False, ty_le=tl, nguong=ng, giam_tncn=0.0, san_khau_tru=kt, con_nop=0,
                    nop_thua=kt["tong"], giam_gtgt=0.0, gtgt_hd=0, tong_hd=0,
                    ghi_chu=["Doanh thu năm từ 1 tỷ trở xuống: không nộp thuế GTGT, TNCN, nhưng vẫn phải thông báo doanh thu "
                             f"với cơ quan thuế (hạn {ct.han_thong_bao_doanh_thu(nam):%d/%m/%Y})."])
    gtgt = round(doanh_thu * tl["gtgt"], -3)  # vượt ngưỡng: GTGT tính trên TOÀN BỘ doanh thu
    giam = ct.ty_le_giam_tncn(nam, doanh_thu)  # giảm 30% số thuế TNCN năm 2026, 2027
    giam_g = ct.ty_le_giam_gtgt(nam)  # năm 2026: giảm 20% tỷ lệ GTGT khi xuất hóa đơn cho hàng hóa, dịch vụ thuộc diện giảm
    gtgt_hd = round(doanh_thu * tl["gtgt"] * (1 - giam_g), -3)
    ghi_chu = [f"GTGT {pt(tl['gtgt'])} tính trên toàn bộ doanh thu, không trừ 1 tỷ."]
    if doanh_thu > ng["tinh_theo_thu_nhap_tren"]:
        tncn = None
        ghi_chu.append(f"Doanh thu trên {nv.tien(ng['tinh_theo_thu_nhap_tren'])}: TNCN bắt buộc tính theo thu nhập "
                       "(doanh thu − chi phí có chứng từ); em chưa có chi phí nên chưa ước tính được phần này.")
    else:
        tncn = round((doanh_thu - mien) * tl["tncn"] * (1 - giam), -3)
        ts = ct.thue_suat_theo_thu_nhap(doanh_thu)
        ghi_chu.append(f"TNCN {pt(tl['tncn'])} tính trên phần vượt 1 tỷ"
                       + (f", rồi giảm {pt(giam)} số thuế (Nghị quyết 43/2026/QH16, Nghị định 398/2026/NĐ-CP: năm 2026, 2027, "
                          "hộ doanh thu không quá 10 tỷ)" if giam else "")
                       + f". Hộ cũng được chọn cách {pt(ts)} × (doanh thu − chi phí có chứng từ) nếu có lợi hơn"
                       + (", cũng được giảm 30%" if giam else "")
                       + " – nhưng đã chọn cách này thì phải giữ 2 năm liền (Nghị định 68/2026 Điều 4 khoản 5).")
        if doanh_thu > 3 * ct.TY:
            ghi_chu.append("Doanh thu trên 3 tỷ: tính TNCN theo doanh thu chỉ được chọn từ năm 2027 (Luật 33/2026/QH16); năm trước "
                           "đã tính theo thu nhập thì phải giữ đủ 2 năm, và Chính phủ còn quy định chi tiết thời gian giữ cách tính.")
    if giam_g:
        ghi_chu.append(f"Năm {nam}, khoản bán có xuất hóa đơn cho {tl['mo_ta_giam']} được giảm {pt(giam_g)} tỷ lệ GTGT "
                       f"({pt(tl['gtgt'])} → {pt(tl['gtgt'] * (1 - giam_g))}) – {ct.GIAM_GTGT_CAN_CU}, áp dụng tới hết 31/12/{nam}.")
    con_gtgt = gtgt - kt["gtgt"]
    con_tncn = (tncn - kt["tncn"]) if tncn is not None else 0
    con = max(0, con_gtgt) + max(0, con_tncn)
    return dict(gtgt=gtgt, tncn=tncn, tong=gtgt + (tncn or 0), vuot=True, ty_le=tl, nguong=ng, giam_tncn=giam, san_khau_tru=kt,
                con_nop=con, nop_thua=max(0, -con_gtgt) + max(0, -con_tncn), ghi_chu=ghi_chu,
                giam_gtgt=giam_g, gtgt_hd=gtgt_hd if giam_g else gtgt, tong_hd=(gtgt_hd if giam_g else gtgt) + (tncn or 0))


def dong_giam_gtgt(t, nam, g):
    """Dòng giải thích GTGT nếu có xuất hóa đơn (năm có giảm 20% tỷ lệ), hoặc None."""
    if not (t.get("vuot") and t.get("giam_gtgt")):
        return None
    tl = t["ty_le"]
    moc = "khoảng" if tl.get("giam_gtgt") == "phan_lon" else "thấp nhất khoảng"
    return (f"  – Năm {nam}, khoản bán **có xuất hóa đơn** cho {tl['mo_ta_giam']} được giảm {pt(t['giam_gtgt'])} tỷ lệ GTGT "
            f"({pt(tl['gtgt'])} → {pt(tl['gtgt'] * (1 - t['giam_gtgt']))}): nếu mọi khoản đều vậy thì GTGT {moc} "
            f"**{nv.tien(t['gtgt_hd'])}** ({ct.GIAM_GTGT_CAN_CU}). Khoản không xuất hóa đơn thì không được giảm.")


def muc_canh_bao(doanh_thu, nam):
    """Mốc cao nhất đã chạm trong MOC_CANH_BAO (0.8 / 0.9 / 1.0) hoặc None."""
    mien = ct.nguong(nam)["mien"]
    cham = [m for m in ct.MOC_CANH_BAO if doanh_thu >= m * mien]
    return max(cham) if cham else None


def _dong_doanh_thu(d, g):
    s = [f"• Tiền hàng qua ngân hàng: **{nv.tien(d['chuyen_khoan'])}**"]
    if d["tam_tinh"]:
        s.append(f"  – trong đó **{nv.tien(d['tam_tinh'])}** là tạm tính (khoản không có dấu hiệu tiền hàng; người nhà chuyển cũng "
                 f"nằm ở đây cho tới khi {g} đánh dấu)")
    if d.get("rut_vi_cho"):
        s.append(f"  – trong đó **{nv.tien(d['rut_vi_cho'])}** là tiền {g} rút từ ví về, em chưa hỏi: nếu là tiền ví {g} đã báo thì "
                 f"đang bị cộng 2 lần")
    if d.get("nop_tm_cho"):
        s.append(f"  – trong đó **{nv.tien(d['nop_tm_cho'])}** là tiền mặt {g} nộp vào tài khoản, em chưa hỏi: nếu là tiền mặt {g} đã ghi "
                 f"thì đang bị cộng 2 lần")
    s.append(f"• Tiền mặt {g} tự ghi: **{nv.tien(d['tien_mat'])}**" + (f" ({d['so_lan_tien_mat']} lần ghi)" if d["so_lan_tien_mat"]
                                                                       else " – chưa ghi lần nào"))
    if d.get("so_lan_tien_vi"):
        s.append(f"• Tiền bán qua ví (MoMo…) {g} tự báo: **{nv.tien(d['tien_vi'])}** ({d['so_lan_tien_vi']} lần báo)")
    if d.get("so_ban_chiu"):
        s.append(f"• Bán chịu {g} ghi sổ nợ: **{nv.tien(d['ban_chiu'])}** – tính vào ngày bán dù chưa thu tiền (Nghị định 68 Điều 5)")
    if d.get("so_no_cu"):
        s.append(f"• Nợ cũ khách trả (ghi trước khi dùng em, tính vào ngày bán): **{nv.tien(d['no_cu'])}**")
    if d.get("so_tra_hang"):
        s.append(f"• Trừ hàng khách trả lại: **−{nv.tien(d['tra_hang'])}** ({d['so_tra_hang']} lần)")
    if d.get("so_anh_nh"):
        s.append(f"• Tiền vào ngân hàng chưa nối với em ({g} gửi ảnh, tự xác nhận): **{nv.tien(d['anh_nh'])}** ({d['so_anh_nh']} khoản)")
    if d.get("thu_no"):
        s.append(f"• Không cộng tiền khách chuyển khoản trả nợ **{nv.tien(d['thu_no'])}** ở dòng ngân hàng: bán chịu đã tính lúc bán"
                 + (", nợ cũ tính ở dòng “nợ cũ khách trả”." if d.get("so_no_cu") else "."))
    if d.get("rut_vi_da_bao"):
        s.append(f"• Không cộng tiền rút từ ví về **{nv.tien(d['rut_vi_da_bao'])}**: đã tính lúc {g} báo tiền ví.")
    if d.get("nop_tm_da_ghi"):
        s.append(f"• Không cộng tiền mặt nộp vào tài khoản **{nv.tien(d['nop_tm_da_ghi'])}**: đã tính lúc {g} ghi tiền mặt.")
    if d.get("trung_ten_cho"):
        s.append(f"• Chưa cộng **{nv.tien(d['trung_ten_cho'])}** chuyển từ người **trùng họ tên {g}**: em đang coi là {g} tự chuyển giữa "
                 f"các tài khoản của mình. Nếu là khách trùng tên thì doanh thu cao hơn – nhắn **xem khoản chưa rõ** để xác nhận.")
    if d["san_tmdt"]:
        s.append(f"• Tiền sàn TMĐT trả về: **{nv.tien(d['san_tmdt'])}** – vẫn tính vào doanh thu (ngưỡng 1 tỷ cộng mọi kênh bán, cả "
                 f"trên sàn). Đây là tiền sàn trả sau khi trừ phí, thuế; doanh thu thật trên sàn là tổng giá trị đơn hàng, cao hơn số "
                 f"này – {g} xem báo cáo doanh thu của sàn để cộng cho đủ.")
    return s


def tin_thue(d, nganh, g, G, ngan_hang=()):
    """Trả lời lệnh "thuế năm nay"."""
    nam, mien = d["nam"], ct.nguong(d["nam"])["mien"]
    tl = ct.TY_LE_NGANH[nganh]
    phan_tram = d["tong"] / mien * 100
    s = [f"🧾 **Doanh thu {nam} để tính thuế** (tính tới {nv.gio(d['den'])} ngày {d['den']:%d/%m}): **{nv.tien(d['tong'])}** "
         f"= {phan_tram:.0f}% ngưỡng 1 tỷ"] + _dong_doanh_thu(d, g)
    if d.get("dau_ky"):
        s.append(f"• Số {g} báo từ đầu năm, phần trước khi dùng em: **{nv.tien(d['dau_ky'])}**")
    if d["du_lieu_tu"]:
        s.append(f"_Ngân hàng chỉ trả dữ liệu từ {d['du_lieu_tu']:%d/%m/%Y}; tiền vào trước ngày đó em không thấy, có thì {g} cộng thêm._")
    if ngan_hang:
        s.append(f"_Em đang xem: {', '.join(ngan_hang)}. Tài khoản nhận tiền hàng khác (nếu có) chưa được tính._")
    t = uoc_tinh_thue(d["tong"], nganh, nam, san=d["san_tmdt"])
    kt = t["san_khau_tru"]
    s.append("")
    if t["vuot"]:
        s.append(f"⚠️ **Đã vượt 1 tỷ** – phải nộp thuế theo tỷ lệ ngành {tl['ten']}:")
        s.append(f"• GTGT {pt(tl['gtgt'])}: khoảng **{nv.tien(t['gtgt'])}**")
        dg = dong_giam_gtgt(t, nam, g)
        if dg:
            s.append(dg)
        if t["tncn"] is not None:
            s.append(f"• TNCN {pt(tl['tncn'])} phần vượt 1 tỷ" + (f", đã giảm {pt(t['giam_tncn'])}" if t["giam_tncn"] else "")
                     + f": khoảng **{nv.tien(t['tncn'])}**")
        s.append(f"• Tổng ước tính cả năm: **{nv.tien(t['tong'])}**" + ("" if t["tncn"] is not None else " (chưa gồm TNCN)")
                 + (f"; nếu mọi khoản có xuất hóa đơn và được giảm GTGT: khoảng **{nv.tien(t['tong_hd'])}**" if t["giam_gtgt"] else ""))
        if kt["tong"]:
            s.append(f"• Sàn TMĐT đã khấu trừ thay (ước tính): khoảng **{nv.tien(kt['tong'])}** → còn phải nộp khoảng "
                     f"**{nv.tien(t['con_nop'])}**" + (f"; nộp thừa khoảng {nv.tien(t['nop_thua'])} được bù trừ hoặc hoàn"
                                                     if t["nop_thua"] else "") + ". Số đúng theo chứng từ khấu trừ sàn gửi.")
        if d["tam_tinh"] and d["tong"] - d["tam_tinh"] <= mien:
            s.append(f"\n👉 Bỏ phần tạm tính thì doanh thu còn {nv.tien(d['tong'] - d['tam_tinh'])} – **dưới 1 tỷ**. {G} nhắn "
                     f"**xem khoản chưa rõ** để em hỏi từng khoản lớn; khoản nào là tiền nhà thì loại ra.")
    else:
        con = mien - d["tong"]
        s.append(f"✅ Chưa tới 1 tỷ: chưa phải nộp GTGT, TNCN (vẫn thông báo doanh thu, hạn {ct.han_thong_bao_doanh_thu(nam):%d/%m/%Y}). Còn **{nv.tien(con)}** "
                 "nữa là chạm ngưỡng.")
        if kt["tong"]:
            s.append(f"💸 Sàn TMĐT đã khấu trừ thuế thay {g} khoảng **{nv.tien(kt['tong'])}**. Cả năm từ 1 tỷ trở xuống thì số này là "
                     f"**nộp thừa**: {g} làm hồ sơ xin hoàn với cơ quan thuế quản lý (giữ chứng từ khấu trừ sàn gửi).")
        if d["du_phong"] and d["du_phong"] > mien:
            s.append(f"📈 Theo nhịp bán 90 ngày gần đây, cả năm có thể tới khoảng **{nv.tien(d['du_phong'])}** – **vượt 1 tỷ**. "
                     f"Vượt ngưỡng thì GTGT {pt(tl['gtgt'])} tính trên **toàn bộ** doanh thu (khoảng "
                     f"{nv.tien(round(d['du_phong'] * tl['gtgt'], -3))}), không chỉ phần vượt.")
    s += ["", *[f"_{x}_" for x in t["ghi_chu"][1:] if t["vuot"] and not x.startswith(f"Năm {nam}, khoản bán")],
          f"_Từ năm {nam + 1} (Luật 33/2026/QH16): hộ doanh thu tới 10 tỷ được chọn tính thuế theo doanh thu hoặc theo thu nhập._"
          if nam == 2026 else "",
          f"_Đây là số ước tính để {g} biết trước; số chính thức do {g} kê khai và cơ quan thuế xác định._"]
    return "\n".join(x for x in s if x is not None).replace("\n\n\n", "\n\n").strip()


def tin_thue_gon(d, nganh, g, G, dang_chay=True, nguon=()):
    """Trả lời ngắn cho "thuế năm nay": bán được bao nhiêu, còn cách mốc bao xa, phải làm gì. Cách tính đầy đủ: "chi tiết thuế"."""
    nam, mien = d["nam"], ct.nguong(d["nam"])["mien"]
    t = uoc_tinh_thue(d["tong"], nganh, nam, san=d["san_tmdt"])
    han = ct.han_thong_bao_doanh_thu(nam)
    nay = f"Năm {nam} tới giờ" if dang_chay else f"Cả năm {nam}"
    if not t["vuot"]:
        s = [f"🧾 {nay} {g} bán được **{nv.tien(d['tong'])}**, còn cách mốc 1 tỷ **{nv.tien(mien - d['tong'])}**.",
             (f"✅ **Chưa phải nộp thuế** nếu cả năm vẫn từ 1 tỷ trở xuống, chỉ cần báo doanh thu chậm nhất {han:%d/%m/%Y}." if dang_chay else
              f"✅ **Chưa phải nộp thuế**, chỉ cần báo doanh thu chậm nhất {han:%d/%m/%Y}.")]
        if dang_chay and d["du_phong"] and d["du_phong"] > mien:
            s.append(f"📈 Bán đều như 3 tháng nay thì cuối năm có thể **vượt 1 tỷ**, lúc đó thuế khoảng {nv.tien(uoc_tinh_thue(d['du_phong'], nganh, nam)['tong'])}.")
    else:
        s = [f"⚠️ {nay} {g} bán được **{nv.tien(d['tong'])}**, **đã vượt mốc 1 tỷ**.",
             f"Thuế cả năm khoảng **{nv.tien(t['tong'])}**" + ("" if t["tncn"] is not None else " (chưa gồm thuế thu nhập)")
             + (f"; khoản nào có xuất hóa đơn thì được giảm, ít nhất còn khoảng {nv.tien(t['tong_hd'])}" if t["giam_gtgt"] else "")
             + ". Hộ trên 1 tỷ phải khai theo quý và dùng hóa đơn điện tử."]
    if d.get("dau_ky"):
        s.append(f"📌 Trong đó {nv.tien(d['dau_ky'])} là số {g} báo cho phần trước khi dùng em.")
    if len(nguon) >= 3:
        s.append(f"🏦 Cộng từ **{len(nguon)} ngân hàng**: {', '.join(nguon)}" + (", và tiền mặt" if d["so_lan_tien_mat"] else "") + ".")
    if d["tam_tinh"]:
        s.append(f"❓ Có **{nv.tien(d['tam_tinh'])}** em chưa chắc là tiền bán" + (" (tách ra hết thì còn dưới 1 tỷ)" if t["vuot"] and d["tong"] - d["tam_tinh"] <= mien else "")
                 + ". Nhắn **xem khoản chưa rõ cả năm** để tách tiền nhà ra.")
    if not d["so_lan_tien_mat"]:
        s.append(f"Chưa có tiền mặt: {g} nhắn em số tiền mặt để cộng cho đủ.")
    s.append(f"_Số ước tính, {g} tự khai. Nhắn **chi tiết thuế** để xem cách tính._")
    return "\n".join(s)


def tin_canh_bao(d, muc, nganh, g, G):
    """Tin chủ động khi doanh thu năm chạm 80% / 90% / 100% ngưỡng 1 tỷ (mỗi mốc một lần mỗi năm)."""
    nam = d["nam"]
    tl = ct.TY_LE_NGANH[nganh]
    if muc >= 1.0:
        t = uoc_tinh_thue(d["tong"], nganh, nam)
        dau = (f"🧾 {G} ơi, doanh thu {nam} em tính được là **{nv.tien(d['tong'])}**, **đã vượt ngưỡng 1 tỷ**. Năm nay hộ phải nộp "
               f"GTGT {pt(tl['gtgt'])} trên toàn bộ doanh thu (khoảng {nv.tien(t['gtgt'])}"
               + (f"; khoản có xuất hóa đơn được giảm {pt(t['giam_gtgt'])} tỷ lệ" if t["giam_gtgt"] else "")
               + ") và TNCN, kê khai theo quy định.")
    else:
        dau = (f"🧾 {G} ơi, doanh thu {nam} em tính được là **{nv.tien(d['tong'])}**, đã tới **{muc * 100:.0f}% ngưỡng 1 tỷ**. "
               f"Vượt 1 tỷ thì GTGT {pt(tl['gtgt'])} tính trên **toàn bộ** doanh thu, không chỉ phần vượt.")
    s = [dau]
    if d["tam_tinh"]:
        s.append(f"Trong đó **{nv.tien(d['tam_tinh'])}** là tạm tính. Nhắn **xem khoản chưa rõ** để em hỏi từng khoản lớn – tiền nhà "
                 f"thì loại ra, đừng để bị tính oan.")
    s.append(f"Nhắn **thuế năm nay** để xem chi tiết. _Số ước tính; số chính thức do {g} kê khai và cơ quan thuế xác định._")
    return "\n\n".join(s)


def _dong_ngan(d, g):
    """Các phần cộng thành doanh thu, một dòng mỗi phần (dùng trong tin nhắc hạn)."""
    s = [f"• Tiền hàng qua ngân hàng em đang xem: {nv.tien(d['chuyen_khoan'])}"]
    for k, ten in (("san_tmdt", "Tiền sàn TMĐT trả về"), ("tien_mat", f"Tiền mặt {g} ghi"), ("tien_vi", f"Tiền ví {g} báo"),
                   ("ban_chiu", "Bán chịu (ghi sổ nợ)"), ("no_cu", "Nợ cũ khách trả"), ("anh_nh", f"Ngân hàng chưa nối ({g} gửi ảnh)")):
        if d.get(k):
            s.append(f"• {ten}: {nv.tien(d[k])}")
    if d.get("tra_hang"):
        s.append(f"• Trừ hàng khách trả lại: −{nv.tien(d['tra_hang'])}")
    return s


def tin_nhac_han(d, han, con_ngay, nganh, g, G, quy=None, d_truoc=None):
    """Tin chủ động trước hạn báo doanh thu năm (hộ từ 1 tỷ trở xuống) / khai thuế quý (hộ trên 1 tỷ), kèm con số để điền.
    d: doanh_thu_nam tới cuối kỳ; quy: 1–3 (khai quý) hoặc None (cả năm, gồm khai quý 4); d_truoc: doanh_thu_nam tới cuối quý trước
    (tính doanh thu riêng của quý). Xì Mi không nộp thay: làm thủ tục thuế thay hộ phải là đại lý thuế đủ điều kiện."""
    nam, mien = d["nam"], ct.nguong(d["nam"])["mien"]
    khi = "**hôm nay** là hạn" if con_ngay <= 0 else f"còn **{con_ngay} ngày** nữa (hạn {han:%d/%m/%Y}) là hạn"
    if quy:
        dt_quy = d["tong"] - (d_truoc["tong"] if d_truoc else 0)
        s = [f"⏰ {G} ơi, {khi} **khai thuế quý {quy}/{nam}** (doanh thu năm của {g} đã trên 1 tỷ nên khai theo quý).",
             f"Doanh thu quý {quy}: **{nv.tien(dt_quy)}** · cộng dồn từ đầu năm: **{nv.tien(d['tong'])}**."]
    else:
        s = [f"⏰ {G} ơi, {khi} **báo doanh thu năm {nam}** với cơ quan thuế" + (" (kiêm khai thuế quý 4)" if d["tong"] > mien else "")
             + ".", f"Số {g} điền – doanh thu cả năm {nam}: **{nv.tien(d['tong'])}**"] + _dong_ngan(d, g)
        if d["tong"] <= mien:
            s.append(f"Từ 1 tỷ trở xuống nên năm {nam} {g} **không phải nộp** GTGT, TNCN – chỉ cần báo con số này.")
        else:
            t = uoc_tinh_thue(d["tong"], nganh, nam, san=d["san_tmdt"])
            s.append(f"Trên 1 tỷ: thuế ước tính cả năm khoảng **{nv.tien(t['tong'])}**" + ("" if t["tncn"] is not None else
                     " (chưa gồm TNCN)")
                     + (f" – nếu mọi khoản có xuất hóa đơn và được giảm GTGT {pt(t['giam_gtgt'])} tỷ lệ thì khoảng "
                        f"**{nv.tien(t['tong_hd'])}**" if t["giam_gtgt"] else "") + f". Nhắn **thuế năm nay** để xem chi tiết.")
    if d.get("tam_tinh"):
        s.append(f"Trong đó **{nv.tien(d['tam_tinh'])}** đang tạm tính (khoản chưa rõ nguồn). Trước khi điền, {g} nhắn **xem khoản chưa rõ** "
                 f"– khoản nào là tiền nhà thì loại ra.")
    s.append(f"_Em không nộp thay được (làm thủ tục thuế thay hộ phải là đại lý thuế đủ điều kiện). {G} tự khai trên eTax Mobile hoặc "
             f"ở cơ quan thuế quản lý. Số là ước tính theo dữ liệu em thấy; {g} tự chịu trách nhiệm số đã khai._")
    return "\n".join(s)


def tong_tien_mat_thang(tien_mat, tu: datetime, den: datetime):
    ds = [m for m in tien_mat if tu.date().isoformat() <= m["ngay"] <= den.date().isoformat()]
    return sum(int(m["so_tien"]) for m in ds), len(ds)

