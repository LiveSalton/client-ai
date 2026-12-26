"""Export the verified report content to SVG and spreadsheets."""
import html
from pathlib import Path


def svg_table(title, headers, rows):
    height = 90 + max(1, len(rows)) * 30
    columns = len(headers)
    def cell_width(text):
        return sum(13 if ord(char) > 127 else 8 for char in str(text)) + 24
    widths = [max(100, *(cell_width(row[i]) for row in [headers, *rows] if i < len(row))) for i in range(columns)]
    width = max(900, 40 + sum(widths))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
             f'<rect width="{width}" height="{height}" fill="#0c1117"/>',
             f'<text x="20" y="30" fill="#50b9f7" font-size="18">{html.escape(title)}</text>']
    for i, row in enumerate([headers, *rows]):
        y = 62 + i * 30
        for j, value in enumerate(row):
            x = 20 + sum(widths[:j])
            parts.append(f'<text x="{x}" y="{y}" fill="#ecf0f4" font-size="13">{html.escape(str(value))}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def report_tables(markdown):
    sections = []
    current = None
    for line in markdown.splitlines():
        if line.startswith("## "):
            current = {"title": line[3:].strip(), "lines": []}
            sections.append(current)
        elif current is not None:
            current["lines"].append(line)
    return sections


def render_report_svg(markdown, title, after=""):
    sections = report_tables(markdown)
    selected = next((s for s in sections if title in s["title"]), None)
    if not selected:
        return svg_table(title, ["数据"], [["未取得"]])
    rows = []
    started = False
    active = not after
    for line in selected["lines"]:
        if after and line == "### " + after:
            active = True
            continue
        if not active:
            continue
        if line.startswith("|"):
            cells = [x.strip() for x in line.strip("|").split("|")]
            if all(not x.replace("-", "").replace(":", "").strip() for x in cells):
                continue
            rows.append(cells)
            started = True
        elif started:
            break
    return svg_table(title, rows[0], rows[1:]) if rows else svg_table(title, ["数据"], [["未取得"]])


def render_daily_plot(bundle):
    ga4 = bundle.get("ga4", {})
    rows = ga4.get("daily_rows", [])[-8:] if ga4.get("status") == "ok" else []
    extra = bundle.get("report_details", {}).get("queries", {}).get("daily_engagement", {})
    new = {x["date"]: x.get("newUsers") for x in extra.get("rows", [])} if extra.get("status") == "ok" else {}
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 320">',
             '<rect width="900" height="320" fill="#0c1117"/>',
             '<text x="22" y="30" fill="#ecf0f4" font-size="18">日活与新增用户</text>',
             '<text x="22" y="53" fill="#9aa5b1" font-size="13">蓝色：日活　绿色：新增　空心：当日未完结</text>']
    if not rows:
        return "\n".join(parts + ['<text x="25" y="120" fill="#9aa5b1">未取得 GA4 日数据</text></svg>'])
    maximum = max([1] + [r.get("active_users", 0) for r in rows] + [v for v in new.values() if v is not None])
    for key, color in (("active_users", "#50b9f7"), ("new", "#80d3a5")):
        last = None
        for i, row in enumerate(rows):
            value = row.get(key) if key != "new" else new.get(row["date"].replace("-", ""))
            x = 55 + i * (790 / max(1, len(rows) - 1))
            if value is None:
                last = None
                continue
            y = 245 - 155 * value / maximum
            if last:
                parts.append(f'<line x1="{last[0]:.1f}" y1="{last[1]:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="2"/>')
            fill = "#0c1117" if row.get("is_partial") else color
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{fill}" stroke="{color}" stroke-width="2"/>')
            parts.append(f'<text x="{x:.1f}" y="{y - 9:.1f}" text-anchor="middle" font-size="11" fill="{color}">{value}</text>')
            last = (x, y)
    for i, row in enumerate(rows):
        x = 55 + i * (790 / max(1, len(rows) - 1))
        parts.append(f'<text x="{x:.1f}" y="275" text-anchor="middle" font-size="11" fill="#9aa5b1">{html.escape(row["date"])}</text>')
    return "\n".join(parts + ["</svg>"])


def render_payment_plot(bundle):
    ga4 = bundle.get("ga4", {})
    mapping = bundle.get("meta", {}).get("event_mapping", {})
    rows = ga4.get("daily_rows", [])[-8:] if ga4.get("status") == "ok" else []
    height = 80 + max(len(rows), 1) * 48
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}">',
             f'<rect width="900" height="{height}" fill="#0c1117"/>',
             '<text x="22" y="30" fill="#ecf0f4" font-size="18">每日购买事件</text>',
             '<text x="22" y="53" fill="#9aa5b1" font-size="13">蓝色：触发购买次数　绿色：成功事件次数，订单需另核</text>']
    if not rows:
        return "\n".join(parts + ['<text x="25" y="100" fill="#9aa5b1">未取得 GA4 日数据</text></svg>'])
    maximum = max([1] + [r.get("events", {}).get(mapping.get("purchase_start", ""), {}).get("count", 0) for r in rows])
    for i, row in enumerate(rows):
        y = 85 + i * 48
        parts.append(f'<text x="20" y="{y + 7}" fill="#ecf0f4" font-size="12">{html.escape(row["date"])}{"*" if row.get("is_partial") else ""}</text>')
        for j, (key, color) in enumerate((("purchase_start", "#50b9f7"), ("purchase_success", "#80d3a5"))):
            event = mapping.get(key)
            valid = bool(event) and (key != "purchase_success" or not mapping.get("purchase_success_dim") or ga4.get("success_query_status") == "ok")
            value = row.get("events", {}).get(event, {}).get("count", 0) if valid else None
            yy = y - 6 + j * 17
            if value is not None:
                parts.append(f'<rect x="145" y="{yy}" width="{min(value / maximum * 650, 650):.1f}" height="12" fill="{color}"/>')
            label = str(value) if value is not None else "未核验"
            parts.append(f'<text x="815" y="{yy + 11}" fill="{color}" font-size="12">{label}</text>')
    return "\n".join(parts + ["</svg>"])


def export_report_excel(markdown, output: Path):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        return False
    wb = Workbook()
    wb.remove(wb.active)
    for index, section in enumerate(report_tables(markdown), 1):
        ws = wb.create_sheet(f"{index:02d} " + section["title"][:25])
        for line in section["lines"]:
            if not line:
                continue
            if line.startswith("|"):
                vals = [x.strip() for x in line.strip("|").split("|")]
                if all(not x.replace("-", "").replace(":", "").strip() for x in vals):
                    continue
            else:
                vals = [line]
            ws.append(["'" + v if v.startswith(("=", "+", "-", "@")) else v for v in vals])
        ws.freeze_panes = "B2"
        ws.column_dimensions["A"].width = 28
        for cell in ws[1]:
            cell.font = Font(bold=True)
    if not wb.sheetnames:
        wb.create_sheet("数据")
    wb.save(output)
    return True
