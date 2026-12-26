"""Evidence-based report shared by Markdown and HTML."""
import html
from datetime import date as calendar_date, timedelta


def render_standard_report(bundle):
    meta = bundle["meta"]
    ga4 = bundle.get("ga4", {})
    queries = bundle.get("report_details", {}).get("queries", {})
    mapping = meta.get("event_mapping", {})
    rows = ga4.get("daily_rows", []) if ga4.get("status") == "ok" else []
    out = [f"# {meta.get('project_name', '应用')} 数据日报", "",
           f"生成时间 {meta.get('generated_at', '未知')}，统计 {ga4.get('start_date', '未知')} 至 {ga4.get('end_date', '未知')}。",
           f"应用 {meta.get('app_id', '未知')}，平台 {meta.get('platform') or '未指定'}，GA4 数据流 {ga4.get('stream_id') or '未指定，可能包含多个平台'}。", "",
           "## 一、核心结论", ""]
    complete = [r for r in rows if not r.get("is_partial")]
    if complete:
        last = complete[-1]
        out.append(f"最近完整日 {last['date']} 日活 {last.get('active_users', '—')} 人。订单和退款需以商店记录核验。")
    else:
        out.append(f"无可用完整日数据。GA4 状态 {ga4.get('status', '未查询')}。")
    out += ["", "## 二、活跃与核心功能", "",
            "| 日期 | 日活 | 新增 | 返访 | 人均互动时长 | 总事件 | 核心操作人数 |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    eng = queries.get("daily_engagement", {})
    daily = {v["date"]: v for v in eng.get("rows", [])} if eng.get("status") == "ok" else {}
    returns = queries.get("daily_returning", {})
    returning = {v["date"]: v["activeUsers"] for v in returns.get("rows", []) if v.get("newVsReturning") == "returning"} if returns.get("status") == "ok" else {}
    for row in rows:
        date = row["date"]
        e = daily.get(date.replace("-", ""), {})
        duration = e.get("userEngagementDuration")
        avg = f"{duration / e['activeUsers']:.1f} 秒" if duration is not None and e.get("activeUsers") else "—"
        core = row.get("events", {}).get(mapping.get("core_action", ""), {}).get("users", 0) if mapping.get("core_action") else "—"
        label = date + ("（未完结）" if row.get("is_partial") else "")
        ret = returning.get(date.replace("-", ""), 0) if returns.get("status") == "ok" else "—"
        out.append(f"| {label} | {row.get('active_users', '—')} | {e.get('newUsers', '—')} | {ret} | {avg} | {row.get('event_count', '—')} | {core} |")
    out += ["", "返访采用 GA4 新老用户维度。人均时长为互动时长除以活跃人数。", "",
            "### 留存", "", "| 首次使用日期 | D0 | D1 | D2 | D3 | D7 |",
            "| --- | ---: | ---: | ---: | ---: | ---: |"]
    cohorts = ga4.get("retention", {}).get("cohorts", [])
    partial_days = {row["date"] for row in rows if row.get("is_partial")}
    for cohort in cohorts[-5:]:
        vals = [str(cohort.get("d0", "—"))]
        for key in ("d1", "d2", "d3", "d7"):
            val = cohort.get(key)
            observed = (calendar_date.fromisoformat(cohort["date"]) + timedelta(days=int(key[1:]))).isoformat()
            vals.append("未成熟" if val is None else f"{val}（{cohort.get(key + '_pct', '—')}%）" + (" 未完结" if observed in partial_days else ""))
        out.append("| " + cohort["date"] + " | " + " | ".join(vals) + " |")
    if not cohorts:
        out.append("| 未查询或查询失败 | — | — | — | — | — |")
    out += ["", "## 三、付费漏斗与订单", "",
            "| 日期 | 进入内购页 人/次 | 配置点击 人/次 | 触发购买 人/次 | 成功事件 人/次 | 取消次数 | 错误次数 | 商店实付 |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    outcome = queries.get("purchase_results", {})
    sales = bundle.get("play_sales", {})
    dimension = mapping.get("purchase_success_dim", "")

    def ev(row, name):
        event = mapping.get(name)
        if not event or (name == "purchase_success" and dimension and ga4.get("success_query_status") != "ok"):
            return "—"
        data = row.get("events", {}).get(event, {})
        return f"{data.get('users', 0)}/{data.get('count', 0)}"

    for row in rows:
        matching = [x for x in outcome.get("rows", []) if x.get("date") == row["date"].replace("-", "")]
        def count(types):
            return str(sum(x.get("eventCount", 0) for x in matching if x.get(dimension, "").lower() in types)) if outcome.get("status") == "ok" else "—"
        orders = sum(1 for x in sales.get("rows", []) if x.get("date") == row["date"] and x.get("status") == "Charged")
        order_text = f"已报 {orders} 笔，覆盖待核" if sales.get("status") in ("ok", "partial") else "待核"
        out.append(f"| {row['date']} | {ev(row, 'paywall_impression')} | {ev(row, 'purchase_cta')} | {ev(row, 'purchase_start')} | {ev(row, 'purchase_success')} | {count(('canceled', 'cancelled', 'cancel'))} | {count(('error', 'unavailable', 'failed'))} | {order_text} |")
    out += ["", "配置点击可能为选档，须参照项目埋点契约。成功事件需要商店订单核实。取消原因、失败底层原因和收入需独立数据。", "",
            "### 付款结果地区分布", "", "| 日期 | 地区 | 结果 | 事件次数 |", "| --- | --- | --- | ---: |"]
    if outcome.get("status") == "ok":
        for item in outcome.get("rows", []):
            out.append(f"| {item.get('date', '—')} | {item.get('country', '—')} | {item.get(dimension, '—')} | {item.get('eventCount', '—')} |")
    else:
        out.append("| — | — | 未配置或查询失败 | — |")
    out += ["", "### 支付错误原因", "", "| 日期 | 地区 | 结果 | 错误码 | 次数 |",
            "| --- | --- | --- | --- | ---: |"]
    error_data = queries.get("purchase_errors", {})
    error_dim = mapping.get("purchase_error_dim", "")
    stage_dim = mapping.get("billing_stage_dim", "")
    code_dim = mapping.get("billing_code_dim", "")
    subcode_dim = mapping.get("billing_subcode_dim", "")

    def _diag_suffix(item):
        parts = []
        for lbl, key in (("stage", stage_dim), ("code", code_dim), ("sub", subcode_dim)):
            val = item.get(key, "") if key else ""
            if val and val != "(not set)":
                parts.append(f"{lbl}={val}")
        return f" ({', '.join(parts)})" if parts else ""

    errors = [r for r in error_data.get("rows", []) if r.get(dimension, "").lower() in ("error", "unavailable", "failed")] if error_data.get("status") == "ok" else []
    for item in errors:
        code = item.get(error_dim, "") if error_dim else ""
        code = code if code and code != "(not set)" else "未上报"
        out.append(f"| {item.get('date', '—')} | {item.get('country', '—')} | {item.get(dimension, '—')} | {code}{_diag_suffix(item)} | {item.get('eventCount', '—')} |")
    if not errors:
        msg = f"维度 {error_dim} 未在 GA4 后台登记，暂不可拆分" if error_data.get("status") == "unregistered" else "未配置、无错误或查询失败，详见来源状态"
        out.append(f"| — | — | {msg} | — | — |")
    meta_dims = queries.get("metadata_dims", {})
    if meta_dims.get("unregistered"):
        out.append("")
        out.append(f"GA4 自定义维度尚未登记（代码参数可发送但无法按维度聚合）：{', '.join(meta_dims['unregistered'])}。")

    def _group_diag(rows_list, with_result=False):
        grouped = {}
        for item in rows_list:
            res_val = ((item.get(dimension, "") if dimension else "") or "—") if with_result else ""
            code_val = item.get(error_dim, "") if error_dim else ""
            code_val = (code_val if code_val and code_val != "(not set)" else "未上报") + _diag_suffix(item)
            key = (res_val, code_val) if with_result else code_val
            bucket = grouped.setdefault(key, {"users": 0, "count": 0, "countries": {}})
            bucket["users"] += item.get("totalUsers", 0)
            bucket["count"] += item.get("eventCount", 0)
            c_name = item.get("country", "")
            if c_name and c_name != "(not set)":
                bucket["countries"][c_name] = bucket["countries"].get(c_name, 0) + item.get("eventCount", 0)
        return sorted(grouped.items(), key=lambda x: (-x[1]["count"], str(x[0])))

    def _top_countries(info):
        return ", ".join(f"{k}({v})" for k, v in sorted(info["countries"].items(), key=lambda x: -x[1])[:3]) or "—"

    dispatch_data = queries.get("purchase_dispatch", {})
    if dispatch_data:
        out += ["", "### 购买预检调度明细", "", "| 结果 | 错误码 | 累计人日 | 次数 | 主要地区 |",
                "| --- | --- | ---: | ---: | --- |"]
        if dispatch_data.get("status") in ("ok", "limited"):
            grouped = _group_diag(dispatch_data.get("rows", []), with_result=True)
            for (res_val, code_val), info in grouped:
                out.append(f"| {res_val} | {code_val} | {info['users']} | {info['count']} | {_top_countries(info)} |")
            if not grouped:
                out.append("| 无预检事件记录 | — | — | — | — |")
        else:
            out.append(f"| {dispatch_data.get('status', '未查询')} | — | — | — | — |")

    diag_data = queries.get("billing_diagnostics", {})
    if diag_data:
        out += ["", "### 底层计费诊断汇总", "", "| 诊断码（含阶段/原始码） | 累计人日 | 次数 | 主要地区 |",
                "| --- | ---: | ---: | --- |"]
        if diag_data.get("status") in ("ok", "limited"):
            grouped = _group_diag(diag_data.get("rows", []), with_result=False)
            for code_val, info in grouped:
                out.append(f"| {code_val} | {info['users']} | {info['count']} | {_top_countries(info)} |")
            if not grouped:
                out.append("| 无诊断事件记录 | — | — | — |")
        else:
            out.append(f"| {diag_data.get('status', '未查询')} | — | — | — |")
    voids = bundle.get("voided_purchases", {})
    apple = bundle.get("apple_history", {})
    refunds = sum(1 for x in sales.get("rows", []) if x.get("status") == "Refund")
    void_count = voids.get("window_voided", "未知") if voids.get("status") in ("ok", "partial") else "未知"
    out += ["", f"Google Play 销售报表状态 {sales.get('status', '未查询')}，报告更新于 {sales.get('updated_at', '未知')}。扣款按订单号去重，缺少订单号 {sales.get('missing_order_ids', '未知')} 条。按原扣款日期筛选，包含退款记录 {refunds if sales.get('status') in ('ok', 'partial') else '未知'} 条。退款发生日、报表完整性及到账金额须另核。",
            f"Google Play 撤单查询状态 {voids.get('status', '未查询')}，窗口内记录 {void_count}。接口仅覆盖近 30 天，部分退款按记录计算。", "",
            f"Apple 交易和退款查询状态 {apple.get('status', '未查询')}。仅覆盖已提供交易所属客户，无法代表全量订单。"]
    for item in apple.get("lookups", []):
        orders, refunds_lookup = item.get("orders", {}), item.get("refunds", {})
        out.append(f"- 交易组 {item['lookup']}：交易 {orders.get('status', '未知')} / {orders.get('count', '未知')} 条，退款 {refunds_lookup.get('status', '未知')} / {refunds_lookup.get('count', '未知')} 条。")
    if apple.get("lookups"):
        out.append("Apple 返回的是签名记录条数，本报告尚未解码验签或核对金额。")
    out += ["",
            "### 销售记录", "", "| 扣款日期 | 状态 | 地区 | 商品 | 币种 | 金额 | 撤单核对 |", "| --- | --- | --- | --- | --- | ---: | --- |"]
    void_refs = {x.get("order_ref") for x in voids.get("records", []) if x.get("order_ref")}
    for item in sales.get("rows", []):
        label = {"Charged": "已扣款", "Refund": "退款记录"}.get(item.get("status"), item.get("status", "未知"))
        def cell(key):
            return str(item.get(key, "—")).replace("|", " ").replace("\n", " ")
        ref = item.get("order_ref", "")
        matched = "窗口内有撤单记录" if ref and ref in void_refs else ("未发现匹配，范围有限" if ref and voids.get("status") == "ok" else "未知")
        out.append(f"| {cell('date')} | {label} | {cell('country')} | {cell('product')} | {cell('currency')} | {cell('amount')} | {matched} |")
    if not sales.get("rows"):
        out.append("| — | 未取得或无记录，覆盖待核 | — | — | — | — | — |")
    out += ["",
            "### 限时体验与购买", ""]
    trial = bundle.get("trial_funnels", {})
    for key, label in (("view_to_success", "看到体验后成功"), ("claim_to_success", "领取体验后成功")):
        item = trial.get("funnels", {}).get(key, {})
        if item.get("status") == "ok":
            out.append(f"- {label}：起点 {item['first_users']} 人，随后出现成功事件 {item['success_users']} 人。")
        else:
            out.append(f"- {label}：{item.get('status', '未查询')}。")
    out += ["", "按同一用户事件顺序统计。两组存在交集，无法据此计算看到但未领取的人数或证明体验带来增量。成功事件需商店核验。", "",
            "## 四、地区与设备", ""]
    for key, title, dim in (("countries", "地区", "country"), ("devices", "设备类型", "deviceCategory"), ("models", "设备型号", "deviceModel"), ("systems", "系统版本", "operatingSystemVersion"), ("versions", "应用版本", "appVersion")):
        query = queries.get(key, {})
        out.extend([f"### {title}", "", "| 分类 | 活跃人数 |", "| --- | ---: |"])
        valid_rows = query.get("rows", []) if query.get("status") == "ok" else []
        for item in sorted(valid_rows, key=lambda r: r.get("activeUsers", 0), reverse=True)[:15]:
            out.append(f"| {item.get(dim, '—')} | {item.get('activeUsers', '—')} |")
        if not valid_rows:
            out.append(f"| {query.get('status', '未查询')} | — |")
        out.append("")
    out += ["### 地区付费行为", "", "| 地区 | 行为事件 | 用户数 | 次数 |", "| --- | --- | ---: | ---: |"]
    country_events = queries.get("country_events", {})
    if country_events.get("status") == "ok":
        for item in sorted(country_events.get("rows", []), key=lambda r: r.get("eventCount", 0), reverse=True)[:15]:
            out.append(f"| {item.get('country', '—')} | {item.get('eventName', '—')} | {item.get('totalUsers', '—')} | {item.get('eventCount', '—')} |")
    else:
        out.append("| 未配置或查询失败 | — | — | — |")
    out += ["", "表中列事件次数最多的 15 行，完整查询结果见数据包。不同事件的用户数不能直接相减。", ""]
    out += ["## 五、搜索排名", "", "| 关键词 | 当前排名 | 热度 |", "| --- | ---: | ---: |"]
    for item in bundle.get("us_keywords", []):
        out.append(f"| {item.get('keyword', '—')} | {item.get('curr_rank') or '未确认'} | {item.get('hot') or '未确认'} |")
    if not bundle.get("us_keywords"):
        out.append("| 未查询或未返回 | — | — |")
    out += ["", "### 各语种排名", "", "| 市场 | 主词排名 | 副词排名 | 来源 |", "| --- | ---: | ---: | --- |"]
    serp = bundle.get("global_serp", {}).get("rows", [])
    for item in serp:
        out.append(f"| {item.get('locale', '—')} | {item.get('main_rank') or '未确认'} | {item.get('alt_rank') or '未确认'} | {item.get('source', '未知')} |")
    if not serp:
        out.append("| 未查询或未返回 | — | — | — |")
    out += ["", "## 六、异常与待核事项", "", "- 核对事件上报、取消与错误原因，确认是否影响用户。",
            "- 对照商店订单与退款后再判断实际付费。", "- 未采集的明细及失败查询请按范围补查，不以零代替。",
            "", "### 数据来源状态", ""]
    out.append(f"- ASO World：{meta.get('asoworld_status', '历史数据未记录')}")
    out.append(f"- 购买成功结果筛选：{ga4.get('success_query_status', '历史数据未记录')}")
    out.append(f"- 留存查询：{ga4.get('retention_query_status', '历史数据未记录')}")
    for key in ("ga4", "gcs", "voided_purchases"):
        item = bundle.get(key, {})
        out.append(f"- {key}：{item.get('status', '未查询')}" + (f"，最新日期 {item['latest_date']}" if item.get("latest_date") else ""))
    for key, item in queries.items():
        out.append(f"- {key}：{item.get('status', '未查询')}")
    return "\n".join(out) + "\n"


def render_html_report(markdown):
    lines = []
    in_table = False
    region_table = False
    for line in markdown.splitlines():
        if line == "### 付款结果地区分布":
            lines.append('<p><button type="button" id="open-regions">查看付款结果地区分布</button></p><dialog id="regions-dialog" aria-labelledby="regions-title"><h3 id="regions-title">付款结果地区分布</h3><button type="button" id="close-regions">关闭</button>')
            region_table = True
            continue
        if line.startswith("| "):
            if not set(line.replace("|", "").replace("-", "").replace(":", "").strip()):
                continue
            if not in_table:
                lines.append("<table>")
                in_table = True
            lines.append("<tr>" + "".join(f"<td>{html.escape(cell.strip())}</td>" for cell in line.strip("|").split("|")) + "</tr>")
            continue
        if in_table:
            lines.append("</table>")
            in_table = False
            if region_table:
                lines.append("</dialog>")
                region_table = False
        if line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")), 3)
            lines.append(f"<h{level}>{html.escape(line[level:].strip())}</h{level}>")
        elif line:
            lines.append(f"<p>{html.escape(line)}</p>")
    if in_table:
        lines.append("</table>")
    return "<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content=width=device-width,initial-scale=1><title>应用数据日报</title><style>body{font:15px system-ui;background:#0c1117;color:#ecf0f4;max-width:1200px;margin:auto;padding:24px}h1,h2{color:#50b9f7}table{border-collapse:collapse;display:block;overflow:auto;margin:16px 0}td{border:1px solid #354452;padding:8px;white-space:nowrap}tr:first-child{background:#213141}p{color:#c2cad3;line-height:1.6}dialog{background:#17222e;color:#ecf0f4;border:1px solid #506476;border-radius:12px;max-width:min(90vw,960px);max-height:80vh}dialog::backdrop{background:#000a}button{background:#29455a;color:#ecf0f4;border:1px solid #50b9f7;border-radius:6px;padding:8px 12px;cursor:pointer}</style>" + "\n".join(lines) + '<script>const d=document.getElementById("regions-dialog"),o=document.getElementById("open-regions"),c=document.getElementById("close-regions");if(d&&o&&c){o.addEventListener("click",()=>d.showModal());c.addEventListener("click",()=>d.close());d.addEventListener("close",()=>o.focus())}</script></html>'
