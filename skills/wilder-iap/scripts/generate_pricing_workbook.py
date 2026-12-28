#!/usr/bin/env python3
"""Zero-dependency OpenXML (.xlsx) generator for global pricing review workbooks.

Preserves the canonical dual-sheet structure (`分档汇总` + `v2.0`), styles,
frozen panes, Excel table AutoFilter, row-5 discount parameters, fixed FX table,
raw price table, and live COUNTIFS / INDEX-MATCH formulas with cached values.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import xml.etree.ElementTree as ET
import zipfile
from xml.sax.saxutils import escape

NS_MAIN = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
NS = {'s': NS_MAIN}

HEADERS_24 = [
    '地区', '平台', '店面代码', '建议档位', '币种',
    '月订阅实售价', '月订阅测算原价', '年订阅实售价', '年订阅测算原价',
    '永久会员实售价', '永久会员测算原价', '双端价格对照', '永久价与年费检查',
    '分档依据', '专项状态', '完整专项记录', '原明细标记', '备注',
    '收入分组', 'Numbeo 餐费 USD', '午餐估价 USD', '月生活费 USD',
    '人均国民收入 USD', '收入年份',
]
COLS = [chr(ord('A') + i) for i in range(24)]
ZERO_DEC_CURRENCIES = {'JPY', 'KRW', 'IDR', 'VND', 'CLP', 'HUF', 'PYG', 'TZS', 'MMK', 'MNT', 'UZS', 'IQD', 'XAF', 'XOF'}


def _cell_text(c: ET.Element) -> str:
    t = c.attrib.get('t')
    if t == 'inlineStr':
        parts = [el.text or '' for el in c.findall('.//s:t', NS)]
        return ''.join(parts)
    v = c.find('s:v', NS)
    return v.text if (v is not None and v.text is not None) else ''


def extract_metadata_and_fx(source_xlsx: pathlib.Path) -> tuple[dict[str, dict], dict[str, float], str]:
    """Read Google Play market metadata (tier, meal, GNI, etc.) and FX table from an existing workbook."""
    meta: dict[str, dict] = {}
    fx: dict[str, float] = {'USD': 1.0}
    fx_header = '美元折算汇率 · 参考固定汇率'
    with zipfile.ZipFile(source_xlsx, 'r') as z:
        root = ET.fromstring(z.read('xl/worksheets/sheet2.xml'))
    for row in root.findall('.//s:sheetData/s:row', NS):
        rnum = int(row.attrib['r'])
        vals = {}
        for c in row.findall('s:c', NS):
            col = re.match(r'[A-Z]+', c.attrib['r']).group(0)
            vals[col] = _cell_text(c)
        if rnum >= 9 and vals.get('B') == 'Google Play' and vals.get('C'):
            code = vals['C'].strip()
            meta[code] = {
                'name': vals.get('A', code),
                'tier': vals.get('D', '中档'),
                'rationale': vals.get('N', ''),
                'income_group': vals.get('S', ''),
                'numbeo_meal': vals.get('T', ''),
                'lunch_usd': vals.get('U', ''),
                'monthly_cost': vals.get('V', ''),
                'gni_usd': vals.get('W', ''),
                'income_year': vals.get('X', ''),
            }
        elif vals.get('A', '').startswith('美元折算汇率'):
            fx_header = vals['A']
        elif len(vals.get('A', '')) == 3 and vals['A'].isupper() and vals.get('B'):
            try:
                fx[vals['A']] = float(vals['B'])
            except ValueError:
                pass
    return meta, fx, fx_header


def money_to_float(m: dict | None) -> tuple[float | None, str]:
    if not m:
        return None, ''
    units = int(m.get('units', 0) or 0)
    nanos = int(m.get('nanos', 0) or 0)
    return round(units + nanos / 1e9, 2), m.get('currencyCode', '')


def fmt_num(val: float, currency: str) -> str:
    if currency in ZERO_DEC_CURRENCIES or abs(val - round(val)) < 1e-6 and currency in {'TWD', 'ARS', 'COP', 'KRW', 'JPY'}:
        return f'{val:,.0f}'
    return f'{val:,.2f}'


def _c_str(ref: str, text: str, style: str = '2') -> str:
    if not text:
        return f'<c r="{ref}" s="{style}" t="n" />'
    return f'<c r="{ref}" s="{style}" t="inlineStr"><is><t>{escape(text)}</t></is></c>'


def _c_num(ref: str, val: str | float | int, style: str = '0') -> str:
    if val == '' or val is None:
        return f'<c r="{ref}" s="{style}" t="n" />'
    return f'<c r="{ref}" s="{style}" t="n"><v>{val}</v></c>'


def _c_formula(ref: str, formula: str, cached: str, style: str = '2', result_type: str = 'str') -> str:
    if result_type == 'n':
        return f'<c r="{ref}" s="{style}" t="n"><f>{escape(formula)}</f><v>{cached}</v></c>'
    return f'<c r="{ref}" s="{style}" t="str"><f>{escape(formula)}</f><v>{escape(cached)}</v></c>'


def build_workbook(
    *,
    style_donor: pathlib.Path,
    output_path: pathlib.Path,
    title_prefix: str,
    snapshot_note: str,
    rows: list[dict],
    fx_rates: dict[str, float],
    fx_header: str,
    discounts: tuple[float, float, float],
) -> None:
    d_m, d_y, d_l = discounts
    n_rows = len(rows)
    data_start = 9
    data_end = data_start + n_rows - 1

    # Layout row positions below main table
    src_title_row = data_end + 3
    src_note1_row = src_title_row + 1
    src_note2_row = src_title_row + 2
    src_links_row = src_title_row + 3
    fx_title_row = src_links_row + 2
    fx_hdr_row = fx_title_row + 1
    fx_start = fx_hdr_row + 1
    sorted_currencies = sorted(fx_rates.keys())
    fx_row_map = {cc: fx_start + idx for idx, cc in enumerate(sorted_currencies)}
    fx_end = fx_start + len(sorted_currencies) - 1

    raw_title_row = fx_end + 2
    raw_hdr_row = raw_title_row + 1
    raw_start = raw_hdr_row + 1
    raw_end = raw_start + n_rows - 1

    # Summary counts for Sheet 1
    low_cnt = sum(1 for r in rows if r['platform'] == 'Google Play' and r['tier'] == '低档')
    mid_cnt = sum(1 for r in rows if r['platform'] == 'Google Play' and r['tier'] in ('中档', '单独定价'))
    high_cnt = sum(1 for r in rows if r['platform'] == 'Google Play' and r['tier'] == '高档')
    gp_total = low_cnt + mid_cnt + high_cnt
    meal_cnt = sum(1 for r in rows if r['platform'] == 'Google Play' and (r.get('numbeo_meal') or r.get('lunch_usd')))
    no_meal_cnt = gp_total - meal_cnt

    with zipfile.ZipFile(style_donor, 'r') as zin:
        donor_files = {name: zin.read(name) for name in zin.namelist()}
        orig_s1 = donor_files['xl/worksheets/sheet1.xml'].decode('utf-8')
        orig_s2 = donor_files['xl/worksheets/sheet2.xml'].decode('utf-8')
        orig_table = donor_files['xl/tables/table1.xml'].decode('utf-8')

    # --- Build Sheet 1 (`分档汇总`) ---
    s1_prefix = orig_s1[: orig_s1.index('<sheetData>')]
    s1_suffix = orig_s1[orig_s1.index('</sheetData>'):]
    s1_rows = [
        f'<row r="2" ht="24" customHeight="1" s="26">{_c_str("A2","","13")}{_c_str("B2", f"{title_prefix} 消费水平与定价","14")}{_c_str("C2","","15")}{_c_str("D2","","15")}{_c_str("E2","","15")}</row>',
        f'<row r="3">{_c_str("A3","","13")}{_c_str("B3","分档汇总","16")}{_c_str("C3","","13")}{_c_str("D3","","13")}{_c_str("E3","","13")}</row>',
        f'<row r="5">{_c_str("A5","","13")}{_c_str("B5", snapshot_note, "13")}{_c_str("C5","","13")}{_c_str("D5","","13")}{_c_str("E5","","13")}</row>',
        f'<row r="7" ht="24" customHeight="1">{_c_str("A7","x","13")}{_c_str("B7","建议档位","17")}{_c_str("C7","地区数","17")}{_c_str("D7","分档依据","17")}{_c_str("E7","价格策略","17")}</row>',
        f'<row r="8">{_c_str("A8","","13")}{_c_str("B8","低档","18")}{_c_formula("C8", f"COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$D${data_start}:$D${data_end},\"低档\")", str(low_cnt), "19", "n")}{_c_str("D8","消费较低且平价餐费低于 4 美元","20")}{_c_str("E8","沿用官方地区含税换算并核对底线","20")}</row>',
        f'<row r="9">{_c_str("A9","","13")}{_c_str("B9","中档单独定价","21")}{_c_formula("C9", f"COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$D${data_start}:$D${data_end},\"中档\")+COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$D${data_start}:$D${data_end},\"单独定价\")", str(mid_cnt), "19", "n")}{_c_str("D9","餐费达标、有专项价格或资料待核实","20")}{_c_str("E9","逐区评估并核对永久价低于年费","20")}</row>',
        f'<row r="10">{_c_str("A10","","13")}{_c_str("B10","高档维持","22")}{_c_formula("C10", f"COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$D${data_start}:$D${data_end},\"高档\")", str(high_cnt), "19", "n")}{_c_str("D10","成熟市场、高收入市场及既有高档","20")}{_c_str("E10","沿用官方地区含税换算三档价格","20")}</row>',
        f'<row r="11">{_c_str("A11","","13")}{_c_str("B11","合计","23")}{_c_formula("C11", "SUM(C8:C10)", str(gp_total), "24", "n")}{_c_str("D11","","20")}{_c_str("E11","","20")}</row>',
        f'<row r="13" ht="24" customHeight="1">{_c_str("A13","x","13")}{_c_str("B13","餐费覆盖","17")}{_c_str("C13","地区数","17")}{_c_str("D13","说明","17")}{_c_str("E13","","13")}</row>',
        f'<row r="14">{_c_str("A14","","13")}{_c_str("B14","有餐费样本","20")}{_c_formula("C14", f"COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$T${data_start}:$T${data_end},\">0\")+COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$U${data_start}:$U${data_end},\">0\")-COUNTIFS(\'v2.0\'!$B${data_start}:$B${data_end},\"Google Play\",\'v2.0\'!$T${data_start}:$T${data_end},\">0\",\'v2.0\'!$U${data_start}:$U${data_end},\">0\")", str(meal_cnt), "19", "n")}{_c_str("D14","Numbeo 平价餐或 LivingCost 午餐有样本","20")}{_c_str("E14","","13")}</row>',
        f'<row r="15">{_c_str("A15","","13")}{_c_str("B15","餐费缺样","20")}{_c_formula("C15", "C11-C14", str(no_meal_cnt), "19", "n")}{_c_str("D15","用收入水平和现有价格辅助判断","20")}{_c_str("E15","","13")}</row>',
        f'<row r="17">{_c_str("A17","","13")}{_c_str("B17","餐费和月生活费以美元列示，会员现价以当地币种列示。","13")}{_c_str("C17","","13")}{_c_str("D17","","13")}{_c_str("E17","","13")}</row>',
        f'<row r="18">{_c_str("A18","","13")}{_c_str("B18", f"三档审查折扣参数：月 {d_m*100:.1f}% / 年 {d_y*100:.1f}% / 永久 {d_l*100:.1f}%（见 v2.0 第 5 行）。","13")}{_c_str("C18","","13")}{_c_str("D18","","13")}{_c_str("E18","","13")}</row>',
    ]
    new_s1 = s1_prefix + '<sheetData>' + ''.join(s1_rows) + s1_suffix

    # --- Build Sheet 2 (`v2.0`) ---
    s2_prefix = re.sub(
        r'<dimension ref="[^"]+" />',
        f'<dimension ref="A1:X{raw_end}" />',
        orig_s2[: orig_s2.index('<sheetData>')],
    )
    s2_tail = (
        f'</sheetData><hyperlinks>'
        f'<hyperlink xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ref="A{src_links_row}" display="Numbeo 餐费" r:id="rId1" />'
        f'<hyperlink xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ref="C{src_links_row}" display="LivingCost 午餐" r:id="rId2" />'
        f'<hyperlink xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ref="E{src_links_row}" display="世行收入分组" r:id="rId3" />'
        f'<hyperlink xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ref="G{src_links_row}" display="世行人均收入" r:id="rId4" />'
        f'</hyperlinks><pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3" />'
        f'<tableParts count="1"><tablePart xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId5" /></tableParts></worksheet>'
    )

    s2_rows: list[str] = []
    # Rows 1..7 header banner
    s2_rows.append(f'<row r="1" ht="26" customHeight="1" s="26">{_c_str("A1", f"{title_prefix} v2.0 全球定价对照", "1")}</row>')
    s2_rows.append(f'<row r="2">{_c_str("A2", f"{len(rows)} 条记录 · Google Play {gp_total} 区 · 含官方 174 区转换与原价测算", "2")}</row>')
    s2_rows.append(f'<row r="3">{_c_str("A3", snapshot_note, "2")}</row>')
    s2_rows.append(f'<row r="4">{_c_str("A4", "美元折算采用表尾固定汇率。测算原价仅供审查，消费数据与来源链接见表尾。", "2")}</row>')
    s2_rows.append(
        f'<row r="5">'
        f'{_c_str("A5","月订阅折扣","2")}{_c_num("B5", d_m, "27")}{_c_str("C5","","2")}'
        f'{_c_str("D5","年订阅折扣","2")}{_c_num("E5", d_y, "27")}{_c_str("F5","","2")}'
        f'{_c_str("G5","永久会员折扣","2")}{_c_num("H5", d_l, "27")}'
        f'</row>'
    )
    s2_rows.append(f'<row r="6">{_c_str("A6", "价格以「本币 / 美元」并列。公式引用表尾固定汇率区与原始数值区，可直接修改第 5 行折扣率联动重算。", "2")}</row>')
    s2_rows.append(f'<row r="7">{_c_str("A7", "主推永久买断档（验证永久价低于年费），并保留月订阅与年订阅参照基础方案。", "2")}</row>')
    # Row 8: 24 column headers
    hdr_cells = ''.join(_c_str(f'{COLS[i]}8', HEADERS_24[i], '4') for i in range(24))
    s2_rows.append(f'<row r="8" ht="26" customHeight="1">{hdr_cells}</row>')

    # Rows 9..data_end
    for idx, r in enumerate(rows):
        rn = data_start + idx
        cc = r['currency']
        fx_row = fx_row_map.get(cc, fx_row_map['USD'])
        rate = fx_rates.get(cc, 1.0)
        num_fmt = '#,##0' if cc in ZERO_DEC_CURRENCIES else '#,##0.00'

        def price_pair_cells(col_sale: str, col_orig: str, raw_col_idx: int, disc_cell: str, sale_val: float | None, disc_val: float) -> str:
            if sale_val is None:
                return _c_str(f'{col_sale}{rn}', '', '5') + _c_str(f'{col_orig}{rn}', '', '2')
            idx_expr = f'INDEX($B${raw_start}:$D${raw_end},MATCH($B{rn}&"|"&$C{rn},$A${raw_start}:$A${raw_end},0),{raw_col_idx})'
            f_sale = f'IF(COUNT({idx_expr})=1,TEXT({idx_expr},"{num_fmt}")&" / $"&TEXT(ROUND({idx_expr}/$B${fx_row},2),"#,##0.00"),"")'
            f_orig = f'IF(COUNT({idx_expr})=1,TEXT(ROUND({idx_expr}/(1-{disc_cell}),2),"{num_fmt}")&" / $"&TEXT(ROUND(ROUND({idx_expr}/(1-{disc_cell}),2)/$B${fx_row},2),"#,##0.00"),"")'
            orig_local = round(sale_val / (1.0 - disc_val), 2)
            cached_sale = f'{fmt_num(sale_val, cc)} / ${sale_val / rate:,.2f}'
            cached_orig = f'{fmt_num(orig_local, cc)} / ${orig_local / rate:,.2f}'
            return (
                _c_formula(f'{col_sale}{rn}', f_sale, cached_sale, '5', 'str')
                + _c_formula(f'{col_orig}{rn}', f_orig, cached_orig, '2', 'str')
            )

        life_check = '通过' if (r['lifetime'] is not None and r['yearly'] is not None and r['lifetime'] < r['yearly']) else '复核'
        cells = [
            _c_str(f'A{rn}', r['name'], '2'),
            _c_str(f'B{rn}', r['platform'], '2'),
            _c_str(f'C{rn}', r['code'], '2'),
            _c_str(f'D{rn}', r['tier'], '2'),
            _c_str(f'E{rn}', cc, '2'),
            price_pair_cells('F', 'G', 1, '$B$5', r['monthly'], d_m),
            price_pair_cells('H', 'I', 2, '$E$5', r['yearly'], d_y),
            price_pair_cells('J', 'K', 3, '$H$5', r['lifetime'], d_l),
            _c_str(f'L{rn}', r.get('cross_platform', '仅 Google Play'), '2'),
            _c_str(f'M{rn}', life_check, '2'),
            _c_str(f'N{rn}', r.get('rationale', ''), '2'),
            _c_str(f'O{rn}', r.get('special_status', '未见专项'), '2'),
            _c_str(f'P{rn}', r.get('special_record', ''), '2'),
            _c_str(f'Q{rn}', '', '2'),
            _c_str(f'R{rn}', r.get('note', ''), '2'),
            _c_str(f'S{rn}', r.get('income_group', ''), '2'),
            _c_num(f'T{rn}', r.get('numbeo_meal', ''), '2'),
            _c_num(f'U{rn}', r.get('lunch_usd', ''), '2'),
            _c_num(f'V{rn}', r.get('monthly_cost', ''), '2'),
            _c_num(f'W{rn}', r.get('gni_usd', ''), '2'),
            _c_num(f'X{rn}', r.get('income_year', ''), '2'),
        ]
        s2_rows.append(f'<row r="{rn}" ht="26" customHeight="1">{"".join(cells)}</row>')

    # Footer: Sources
    s2_rows.append(f'<row r="{src_title_row}">{_c_str(f"A{src_title_row}", "数据来源", "10")}</row>')
    s2_rows.append(f'<row r="{src_note1_row}">{_c_str(f"A{src_note1_row}", snapshot_note, "0")}</row>')
    s2_rows.append(f'<row r="{src_note2_row}">{_c_str(f"A{src_note2_row}", "原价测算公式：ROUND(实售价 / (1 - 折扣率), 2)，仅供内部定价审查，不作为客户端硬编码依据。", "0")}</row>')
    s2_rows.append(
        f'<row r="{src_links_row}">'
        f'{_c_str(f"A{src_links_row}","Numbeo 餐费","11")}'
        f'{_c_str(f"C{src_links_row}","LivingCost 午餐","11")}'
        f'{_c_str(f"E{src_links_row}","世行收入分组","11")}'
        f'{_c_str(f"G{src_links_row}","世行人均收入","11")}'
        f'</row>'
    )

    # Footer: Fixed FX table
    s2_rows.append(f'<row r="{fx_title_row}">{_c_str(f"A{fx_title_row}", fx_header, "0")}</row>')
    s2_rows.append(f'<row r="{fx_hdr_row}">{_c_str(f"A{fx_hdr_row}","币种","0")}{_c_str(f"B{fx_hdr_row}","每 1 美元折合本币","0")}</row>')
    for cc in sorted_currencies:
        fr = fx_row_map[cc]
        s2_rows.append(f'<row r="{fr}">{_c_str(f"A{fr}", cc, "0")}{_c_num(f"B{fr}", fx_rates[cc], "28")}</row>')

    # Footer: Raw numeric prices table
    s2_rows.append(f'<row r="{raw_title_row}">{_c_str(f"A{raw_title_row}", "商店实售价原始数据", "10")}</row>')
    s2_rows.append(
        f'<row r="{raw_hdr_row}">'
        f'{_c_str(f"A{raw_hdr_row}","平台与店面代码","4")}'
        f'{_c_str(f"B{raw_hdr_row}","月订阅（本币）","4")}'
        f'{_c_str(f"C{raw_hdr_row}","年订阅（本币）","4")}'
        f'{_c_str(f"D{raw_hdr_row}","永久会员（本币）","4")}'
        f'</row>'
    )
    for idx, r in enumerate(rows):
        rr = raw_start + idx
        row_key = f"{r['platform']}|{r['code']}"
        s2_rows.append(
            f'<row r="{rr}">'
            f'{_c_str(f"A{rr}", row_key, "0")}'
            f'{_c_num(f"B{rr}", r["monthly"] if r["monthly"] is not None else "", "0")}'
            f'{_c_num(f"C{rr}", r["yearly"] if r["yearly"] is not None else "", "0")}'
            f'{_c_num(f"D{rr}", r["lifetime"] if r["lifetime"] is not None else "", "0")}'
            f'</row>'
        )

    new_s2 = s2_prefix + '<sheetData>' + ''.join(s2_rows) + s2_tail
    new_table = re.sub(r'ref="A8:X\d+"', f'ref="A8:X{data_end}"', orig_table)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, 'w', compression=zipfile.ZIP_DEFLATED) as zout:
        for name, content in donor_files.items():
            if name == 'xl/worksheets/sheet1.xml':
                zout.writestr(name, new_s1.encode('utf-8'))
            elif name == 'xl/worksheets/sheet2.xml':
                zout.writestr(name, new_s2.encode('utf-8'))
            elif name == 'xl/tables/table1.xml':
                zout.writestr(name, new_table.encode('utf-8'))
            else:
                zout.writestr(name, content)
    print(f'Wrote {output_path} ({len(rows)} rows, GP={gp_total}, FX={len(sorted_currencies)})')


def build_from_convert_jsons(args: argparse.Namespace) -> None:
    donor = pathlib.Path(args.template)
    meta, fx, fx_header = extract_metadata_and_fx(donor)
    c_m = json.loads(pathlib.Path(args.monthly).read_text(encoding='utf-8'))
    c_y = json.loads(pathlib.Path(args.yearly).read_text(encoding='utf-8'))
    c_l = json.loads(pathlib.Path(args.lifetime).read_text(encoding='utf-8'))
    c_ms = json.loads(pathlib.Path(args.monthly_std).read_text(encoding='utf-8')) if args.monthly_std else None
    c_ys = json.loads(pathlib.Path(args.yearly_std).read_text(encoding='utf-8')) if args.yearly_std else None

    d_m, d_y, d_l = [float(x) for x in args.discounts.split(',')]
    rv = c_m.get('regionVersion', {}).get('version', 'unknown')
    today = dt.date.today().isoformat()

    all_codes = sorted(c_m.get('convertedRegionPrices', {}).keys())
    rows = []
    for code in all_codes:
        m_val, cc = money_to_float(c_m['convertedRegionPrices'].get(code, {}).get('price'))
        y_val, _ = money_to_float(c_y['convertedRegionPrices'].get(code, {}).get('price'))
        l_val, _ = money_to_float(c_l['convertedRegionPrices'].get(code, {}).get('price'))
        # Ensure FX table has every currency encountered (approximate fallback from USD ratio if missing)
        if cc and cc not in fx and m_val and m_val > 0:
            fx[cc] = round(m_val / 0.99, 6)
        m_info = meta.get(code, {})
        note_parts = [f'Play 官方换算({rv})']
        if c_ms and code in c_ms.get('convertedRegionPrices', {}):
            ms_v, _ = money_to_float(c_ms['convertedRegionPrices'][code].get('price'))
            ys_v, _ = money_to_float(c_ys['convertedRegionPrices'][code].get('price')) if c_ys else (None, '')
            if ms_v is not None and ys_v is not None:
                note_parts.append(f'线上参照档 月原{fmt_num(ms_v, cc)}/年原{fmt_num(ys_v, cc)}')
        rows.append({
            'name': m_info.get('name', code),
            'platform': 'Google Play',
            'code': code,
            'tier': m_info.get('tier', '中档'),
            'currency': cc or 'USD',
            'monthly': m_val,
            'yearly': y_val,
            'lifetime': l_val,
            'cross_platform': '仅 Google Play（iOS 待上架同步）',
            'rationale': m_info.get('rationale', ''),
            'special_status': '未见专项',
            'special_record': '首版按官方转换基线配置',
            'note': '；'.join(note_parts),
            'income_group': m_info.get('income_group', ''),
            'numbeo_meal': m_info.get('numbeo_meal', ''),
            'lunch_usd': m_info.get('lunch_usd', ''),
            'monthly_cost': m_info.get('monthly_cost', ''),
            'gni_usd': m_info.get('gni_usd', ''),
            'income_year': m_info.get('income_year', ''),
        })

    rows.sort(key=lambda r: (r['name'], r['code']))
    build_workbook(
        style_donor=donor,
        output_path=pathlib.Path(args.output),
        title_prefix=args.title,
        snapshot_note=f'来源：Google Play monetization.convertRegionPrices（regionVersion {rv}，{today}）；含月/年参照基础方案。',
        rows=rows,
        fx_rates=fx,
        fx_header=fx_header,
        discounts=(d_m, d_y, d_l),
    )


def build_sanitized_template(args: argparse.Namespace) -> None:
    donor = pathlib.Path(args.build_template)
    meta, fx, fx_header = extract_metadata_and_fx(donor)
    sample_codes = [
        ('US', 'USD', 0.99, 3.99, 1.99),
        ('DE', 'EUR', 1.09, 4.39, 2.19),
        ('JP', 'JPY', 180.0, 720.0, 350.0),
        ('IN', 'INR', 110.0, 440.0, 220.0),
        ('BR', 'BRL', 5.49, 22.99, 10.99),
        ('TR', 'TRY', 60.99, 244.99, 124.99),
    ]
    rows = []
    for code, cc, m_v, y_v, l_v in sample_codes:
        m_info = meta.get(code, {})
        rows.append({
            'name': m_info.get('name', code),
            'platform': 'Google Play',
            'code': code,
            'tier': m_info.get('tier', '中档'),
            'currency': cc,
            'monthly': m_v,
            'yearly': y_v,
            'lifetime': l_v,
            'cross_platform': '样例占位（双端接入后自动对照）',
            'rationale': m_info.get('rationale', ''),
            'special_status': '未见专项',
            'special_record': '脱敏样例行，请用项目真实快照替换',
            'note': '样例数据：仅展示双表结构、第 5 行折扣率联动与表尾公式',
            'income_group': m_info.get('income_group', ''),
            'numbeo_meal': m_info.get('numbeo_meal', ''),
            'lunch_usd': m_info.get('lunch_usd', ''),
            'monthly_cost': m_info.get('monthly_cost', ''),
            'gni_usd': m_info.get('gni_usd', ''),
            'income_year': m_info.get('income_year', ''),
        })
    keep_fx = {cc: fx.get(cc, 1.0) for cc in ('USD', 'EUR', 'JPY', 'INR', 'BRL', 'TRY')}
    build_workbook(
        style_donor=donor,
        output_path=pathlib.Path(args.output),
        title_prefix='【模板】全球三档定价审查表',
        snapshot_note='脱敏样例模板：保留分档汇总 + v2.0 24 列结构、第 5 行折扣参数与表尾汇率/数值联动公式。',
        rows=rows,
        fx_rates=keep_fx,
        fx_header=fx_header,
        discounts=(0.599, 0.699, 0.799),
    )


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument('--build-template', help='Source xlsx to extract sanitized template from')
    p.add_argument('--template', help='Donor xlsx with styles & market metadata')
    p.add_argument('--monthly', help='convertRegionPrices JSON for monthly sale price')
    p.add_argument('--yearly', help='convertRegionPrices JSON for yearly sale price')
    p.add_argument('--lifetime', help='convertRegionPrices JSON for lifetime sale price')
    p.add_argument('--monthly-std', help='Optional convertRegionPrices JSON for monthly-standard reference')
    p.add_argument('--yearly-std', help='Optional convertRegionPrices JSON for yearly-standard reference')
    p.add_argument('--discounts', default='0.599,0.699,0.799', help='Comma-separated monthly,yearly,lifetime discount rates')
    p.add_argument('--title', default='Reprint Google Play 174 区', help='Workbook title prefix')
    p.add_argument('--output', required=True, help='Output .xlsx path')
    args = p.parse_args()
    if args.build_template:
        build_sanitized_template(args)
    else:
        build_from_convert_jsons(args)


if __name__ == '__main__':
    main()
