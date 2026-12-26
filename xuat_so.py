"""XUẤT SỔ RA EXCEL theo mẫu của Thông tư 152/2025/TT-BTC (đọc bản Công báo số 51 ngày 23/01/2026): chủ hộ in, ký, giữ ít nhất 5 năm.

- Mẫu S1a-HKD (Điều 4): hộ không phải nộp GTGT, TNCN (doanh thu năm từ 1 tỷ trở xuống). Ba cột ngày, diễn giải, số tiền.
- Mẫu S2a-HKD (Điều 5): hộ nộp thuế theo tỷ lệ % trên doanh thu (trên 1 tỷ). Bốn cột số hiệu, ngày tháng, diễn giải, số tiền; ghi theo ngành nghề,
  cuối sổ là thuế GTGT, TNCN. Cột số hiệu để trống cho chủ hộ điền số hóa đơn.

Viết thẳng định dạng .xlsx (Office Open XML) nên không cần thư viện ngoài – cùng cách với sao_ke.tao_xlsx. Mỗi tháng một trang; xuất cả năm thì
thêm trang "Cả năm". Ô tổng là công thức SUM để chủ hộ sửa số nào thì tổng tự đổi.
"""
import io
import zipfile

import nghiep_vu as nv

_TEN = (("ck", "chuyển khoản"), ("san", "sàn, app giao hàng trả"), ("tien_mat", "tiền mặt"), ("tien_vi", "ví điện tử"), ("ban_chiu", "bán chịu"),
        ("no_cu", "nợ cũ khách trả"), ("anh_nh", "ngân hàng chưa nối"))


def dien_giai(x):
    """Cột B của một ngày: các phần cộng thành tiền bán hôm đó."""
    phan = [f"{ten} {nv.so(x[k])}" for k, ten in _TEN if x.get(k)]
    if x.get("tra_hang"):
        phan.append(f"trừ hàng khách trả lại {nv.so(x['tra_hang'])}")
    return "Bán hàng trong ngày: " + "; ".join(phan)


def _x(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


# kiểu ô (thứ tự trong cellXfs): 0 thường, 1 đậm, 2 đậm giữa, 3 nghiêng giữa, 4 tiêu đề lớn, 5 giữa, 6 đầu bảng, 7 đầu bảng nghiêng,
# 8 ngày (viền), 9 chữ (viền, xuống dòng), 10 số (viền), 11 tổng chữ, 12 tổng số, 13 nghiêng phải, 14 nghiêng
_STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="#,##0"/><numFmt numFmtId="165" formatCode="dd/mm/yyyy"/></numFmts>
<fonts count="4"><font><sz val="12"/><name val="Times New Roman"/></font><font><b/><sz val="12"/><name val="Times New Roman"/></font><font><i/><sz val="12"/><name val="Times New Roman"/></font><font><b/><sz val="15"/><name val="Times New Roman"/></font></fonts>
<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFEFEFEF"/></patternFill></fill></fills>
<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"/><right style="thin"/><top style="thin"/><bottom style="thin"/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="15"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="center"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="center"/></xf>
<xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="center"/></xf>
<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="center"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf>
<xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center" vertical="top"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
<xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right" vertical="top"/></xf>
<xf numFmtId="0" fontId="1" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="center"/></xf>
<xf numFmtId="164" fontId="1" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1" applyAlignment="1"><alignment horizontal="right"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment horizontal="right"/></xf>
<xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>"""


def _so_ngay(d):
    from datetime import date
    return (d - date(1899, 12, 30)).days


def _trang(ten_ho, ky, dong, tam_tinh=0, theo_thang=False, s2a=None):
    """XML một trang. dong: [(date hoặc chữ, diễn giải, số tiền)]. s2a: None = mẫu S1a; dict(nganh, tl_gtgt, tl_tncn, gtgt, tncn, chu_tncn) = mẫu S2a."""
    o, gop, cot = {}, [], "ABCD" if s2a else "ABC"
    cuoi = len(cot) - 1  # cột số tiền

    def dat(r, c, v, kieu=0, cong_thuc=None):
        ref = f"{cot[c]}{r}"
        if cong_thuc:
            s = f'<c r="{ref}" s="{kieu}"><f>{cong_thuc}</f><v>{v}</v></c>'
        elif isinstance(v, (int, float)):
            s = f'<c r="{ref}" s="{kieu}"><v>{v}</v></c>'
        elif v is None:
            s = f'<c r="{ref}" s="{kieu}"/>'
        else:
            s = f'<c r="{ref}" s="{kieu}" t="inlineStr"><is><t xml:space="preserve">{_x(v)}</t></is></c>'
        o.setdefault(r, []).append(s)

    dat(1, 0, f"HỘ, CÁ NHÂN KINH DOANH: {ten_ho}", 1)
    dat(1, cuoi, "Mẫu số S2a-HKD" if s2a else "Mẫu số S1a-HKD", 2)
    dat(2, 0, "Địa chỉ: ........................................")
    dat(2, cuoi, "(Kèm theo Thông tư số 152/2025/TT-BTC", 3)
    dat(3, 0, "Mã số thuế: ....................................")
    dat(3, cuoi, "ngày 31 tháng 12 năm 2025 của Bộ trưởng Bộ Tài chính)", 3)
    for r, v, k in ((5, "SỔ DOANH THU BÁN HÀNG HÓA, DỊCH VỤ", 4), (6, "Địa điểm kinh doanh: ..............................", 5), (7, f"Kỳ kê khai: {ky}", 5)):
        dat(r, 0, v, k)
        gop.append(f"A{r}:{cot[cuoi]}{r}")
    dat(8, cuoi, "Đơn vị tính: đồng", 13)
    if s2a:
        for c, v in enumerate(("Chứng từ", None, "Diễn giải", "Số tiền")):
            dat(9, c, v, 6)
        for c, v in enumerate(("Số hiệu", "Tháng" if theo_thang else "Ngày, tháng", None, None)):
            dat(10, c, v, 6)
        gop += ["A9:B9", "C9:C10", "D9:D10"]
        for c, v in enumerate("ABC1"):
            dat(11, c, v, 7)
        for c, v in enumerate((None, None, f"1. Ngành nghề: {s2a['nganh']}", None)):
            dat(12, c, v, 9)
        r = dau = 13
    else:
        for c, v in enumerate(("Tháng" if theo_thang else "Ngày tháng", "Diễn giải", "Số tiền")):
            dat(9, c, v, 6)
        for c, v in enumerate("AB1"):
            dat(10, c, v, 7)
        r = dau = 11
    for a, b, tien in dong:
        if s2a:
            dat(r, 0, None, 9)
        dat(r, cuoi - 2, a if isinstance(a, str) else _so_ngay(a), 9 if isinstance(a, str) else 8)
        dat(r, cuoi - 1, b, 9)
        dat(r, cuoi, int(tien), 10)
        r += 1
    tong = sum(int(x[2]) for x in dong)
    for c in range(cuoi - 1):
        dat(r, c, None, 11)
    dat(r, cuoi - 1, "Tổng cộng (1)" if s2a else "Tổng cộng", 11)
    dat(r, cuoi, tong, 12, f"SUM({cot[cuoi]}{dau}:{cot[cuoi]}{r - 1})" if dong else None)
    tong_r = r
    if s2a:
        for chu, so in ((f"Thuế GTGT (tỷ lệ {s2a['tl_gtgt']})", s2a["gtgt"]), (f"Thuế TNCN (tỷ lệ {s2a['tl_tncn']}, trên phần vượt 1 tỷ của cả năm{s2a['giam']})", s2a["tncn"]),
                        *(() if s2a["tncn"] is None else (("Tổng số thuế GTGT phải nộp (ước tính)", s2a["gtgt"]), ("Tổng số thuế TNCN phải nộp (ước tính)", s2a["tncn"])))):
            r += 1
            dam = chu.startswith("Tổng")
            dat(r, 0, None, 11)
            dat(r, 1, None, 11)
            dat(r, 2, chu, 11 if dam else 9)
            dat(r, 3, s2a["chu_tncn"] if so is None else int(so), 9 if so is None else 12 if dam else 10)
    ghi_chu = ([f"Trong đó {nv.so(tam_tinh)} đồng là khoản chưa rõ nguồn, tạm tính là tiền bán."] if tam_tinh else []) + (
        ["Cột Số hiệu: chủ hộ điền số hóa đơn. Số thuế là ước tính theo tiền bán trong sổ, chủ hộ tự khai."] if s2a else [])
    for v in ghi_chu:
        r += 1
        dat(r, 0, v, 14)
        gop.append(f"A{r}:{cot[cuoi]}{r}")
    for v, k in (("Ngày ..... tháng ..... năm .......", 3), ("NGƯỜI ĐẠI DIỆN HỘ KINH DOANH/", 2), ("CÁ NHÂN KINH DOANH", 2), ("(Ký, ghi rõ họ tên, đóng dấu (nếu có))", 3)):
        r += 2 if v.startswith("Ngày") else 1
        dat(r, cuoi, v, k)
    cao = {5: 26}
    hang = "".join(f'<row r="{i}"' + (f' ht="{cao[i]}" customHeight="1"' if i in cao else "") + f'>{"".join(o[i])}</row>' for i in sorted(o))
    rong = (13, 14, 62, 50) if s2a else (15, 62, 52)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView workbookViewId="0"><pane ySplit="{dau - 1}" topLeftCell="A{dau}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            "<cols>" + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(rong, 1)) + "</cols>"
            f'<sheetData>{hang}</sheetData><mergeCells count="{len(gop)}">{"".join(f"<mergeCell ref=%s/>" % (chr(34) + x + chr(34)) for x in gop)}</mergeCells>'
            '<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
            '<pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="0"/></worksheet>'), tong_r


def _pt(x):
    return f"{x * 100:.4g}%".replace(".", ",")


def tao_so(ten_ho, cac_ky, thue=None):
    """cac_ky: [dict(ten="Tháng 12", ky="tháng 12/2026", dong=[dict của tach_bach.so_doanh_thu], tam_tinh)] → tệp .xlsx (bytes). Trên một kỳ thì
    thêm trang "Cả năm" đứng đầu: mỗi tháng một dòng. thue: None = mẫu S1a; dict(nganh, gtgt, tncn (tỷ lệ), thue_gtgt, thue_tncn (số tiền cả năm)) = mẫu S2a."""
    trang = []

    def s2a(tong, ca_nam):
        if not thue:
            return None
        return dict(nganh=thue["nganh"], tl_gtgt=_pt(thue["gtgt"]), tl_tncn=_pt(thue["tncn"]), gtgt=thue["thue_gtgt"] if ca_nam else round(tong * thue["gtgt"]),
                    tncn=thue["thue_tncn"] if ca_nam else None, giam=f", đã giảm {_pt(thue['giam'])}" if thue.get("giam") else "", chu_tncn="xem trang Cả năm" if len(cac_ky) > 1 else "tính khi hết năm")
    if len(cac_ky) > 1:
        nam = cac_ky[0]["ky"].rsplit("/", 1)[-1]
        trang.append(("Cả năm", _trang(ten_ho, f"năm {nam}", [(k["ten"], "Doanh thu bán hàng trong tháng", sum(x["tong"] for x in k["dong"])) for k in cac_ky],
                                       sum(k.get("tam_tinh") or 0 for k in cac_ky), theo_thang=True, s2a=s2a(0, True))[0]))
    for k in cac_ky:
        trang.append((k["ten"], _trang(ten_ho, k["ky"], [(x["ngay"], dien_giai(x), x["tong"]) for x in k["dong"]], k.get("tam_tinh") or 0,
                                       s2a=s2a(sum(x["tong"] for x in k["dong"]), False))[0]))
    n = len(trang)
    ct_ = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    qh = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    tep = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                               f'<Override PartName="/xl/workbook.xml" ContentType="{ct_}sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="{ct_}styles+xml"/>'
                               + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="{ct_}worksheet+xml"/>' for i in range(1, n + 1)) + "</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       f'<Relationship Id="rId1" Type="{qh}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="{qh}"><sheets>'
                           + "".join(f'<sheet name="{_x(t)}" sheetId="{i}" r:id="rId{i}"/>' for i, (t, _) in enumerate(trang, 1)) + '</sheets><calcPr fullCalcOnLoad="1"/></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      + "".join(f'<Relationship Id="rId{i}" Type="{qh}/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, n + 1))
                                      + f'<Relationship Id="rId{n + 1}" Type="{qh}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": _STYLES,
    }
    for i, (_, x) in enumerate(trang, 1):
        tep[f"xl/worksheets/sheet{i}.xml"] = x
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in tep.items():
            z.writestr(k, v)
    return b.getvalue()