"""Evidence-based report shared by Markdown and HTML."""
import html
from datetime import date as calendar_date, timedelta

_BILLING_RESTRICTED_REGIONS = frozenset({"RU", "IR", "AF", "SY", "CU", "SD", "KP"})


def _render_region_priority_section(out, queries, sales, mapping):
    out.extend(["### 地区用户分布与重点关注分级", ""])
    c_query = queries.get("countries", {})
    c_rows = c_query.get("rows", []) if c_query.get("status") == "ok" else []
    if not c_rows:
        out.extend(["| 地区 | 活跃人数 |", "| --- | ---: |", f"| {c_query.get('status', '未查询')} | — |", ""])
        return
    total_active = sum(int(r.get("activeUsers", 0)) for r in c_rows)
    ev_by_country = {}
    ce_query = queries.get("country_events", {})
    if ce_query.get("status") == "ok":
        for row in ce_query.get("rows", []):
            ev_by_country.setdefault(row.get("country", ""), {})[row.get("eventName", "")] = int(row.get("totalUsers", 0))
    res_by_country = {}
    pr_query = queries.get("purchase_results", {})
    res_dim = mapping.get("purchase_success_dim", "")
    if pr_query.get("status") == "ok" and res_dim:
        for row in pr_query.get("rows", []):
            c = row.get("country", "")
            rv = str(row.get(res_dim, "")).lower()
            rec = res_by_country.setdefault(c, {"cancel": 0, "error": 0})
            if rv in ("canceled", "cancelled"):
                rec["cancel"] += int(row.get("eventCount", 0))
            elif rv in ("error", "unavailable"):
                rec["error"] += int(row.get("eventCount", 0))
    sales_by_cc = {}
    for item in sales.get("rows", []) if sales.get("status") in ("ok", "partial") else []:
        cc = str(item.get("country", "")).strip().upper()
        if not cc:
            continue
        rec = sales_by_cc.setdefault(cc, {"charged": 0, "refund": 0})
        if item.get("status") == "Refund":
            rec["refund"] += 1
        elif item.get("status") == "Charged":
            rec["charged"] += 1
    core_ev = mapping.get("core_action", "")
    pw_ev = mapping.get("paywall_impression", "")
    st_ev = mapping.get("purchase_start", "")
    sorted_rows = sorted(c_rows, key=lambda r: int(r.get("activeUsers", 0)), reverse=True)
    top20 = sorted_rows[:20]
    out.extend([
        "| 分级 | 国家/地区 | 活跃（占比） | 新增 | 核心完成（率） | 进内购 | 触发 | 商店实付 / 退款 | 取消 / 错误 |",
        "| :---: | :--- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |",
    ])
    top20_ccs = set()
    for idx, item in enumerate(top20):
        cname = str(item.get("country", "—")).replace("|", " ")
        cc = str(item.get("countryId", "")).strip().upper()
        if cc:
            top20_ccs.add(cc)
        label = f"{cname} ({cc})" if cc else cname
        au = int(item.get("activeUsers", 0))
        nu = int(item.get("newUsers", 0))
        share = f"{au / total_active * 100:.1f}%" if total_active else "—"
        ev_map = ev_by_country.get(cname, {})
        core_u = ev_map.get(core_ev, 0) if core_ev else None
        core_cell = f"{core_u}（{core_u / au * 100:.1f}%）" if core_u is not None and au else ("0" if core_u == 0 else "—")
        pw_u = ev_map.get(pw_ev, 0) if pw_ev else "—"
        st_u = ev_map.get(st_ev, 0) if st_ev else "—"
        sr = sales_by_cc.get(cc, {"charged": 0, "refund": 0}) if cc else None
        paid_cell = f"{sr['charged']} / {sr['refund']}" if sr is not None and sales.get("status") in ("ok", "partial") else "待核"
        rr = res_by_country.get(cname, {"cancel": 0, "error": 0})
        ce_cell = f"{rr['cancel']} / {rr['error']}" if pr_query.get("status") == "ok" else "—"
        charged = sr["charged"] if sr else 0
        if cc in _BILLING_RESTRICTED_REGIONS and charged == 0:
            tier = "受限"
        elif charged >= 2 or (charged >= 1 and au >= 100):
            tier = "S 重点"
        elif charged == 0 and (idx < 15 or au >= 50):
            tier = "A 待攻"
        else:
            tier = "B 观察"
        out.append(f"| {tier} | {label} | {au}（{share}） | {nu} | {core_cell} | {pw_u} | {st_u} | {paid_cell} | {ce_cell} |")
    extras = [(cc, v) for cc, v in sorted(sales_by_cc.items(), key=lambda kv: -kv[1]["charged"]) if cc not in top20_ccs and v["charged"] > 0]
    if extras:
        extra_text = "、".join(f"{cc}（实付 {v['charged']} / 退 {v['refund']}）" for cc, v in extras[:10])
        out.extend(["", f"Top 20 活跃外实付出单国：{extra_text}。"])
    out.extend(["", "分级口径：`S 重点`=核心出单区，`A 待攻`=高流量零成交可付费区，`受限`=已知商店计费受限区（勿混入全盘付费率），`B 观察`=常规长尾；活跃占比分母为同窗各地区活跃之和。", ""])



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
    out += ["", "## 二、活跃与核心功能", ""]
    partial_days = {row["date"] for row in rows if row.get("is_partial")}
    stream_core = queries.get("stream_daily_core", {})
    stream_rows = stream_core.get("rows", []) if stream_core.get("status") == "ok" else []
    stream_ids = sorted({(r.get("streamId", ""), r.get("streamName", "")) for r in stream_rows if r.get("streamId")})
    if len(stream_ids) > 1 and not ga4.get("stream_id"):
        out.append("属性包含多个应用流，以下已按流物理拆表（严禁跨流混列）：")
        for sid, sname in stream_ids:
            out += ["", f"### {sname or sid}（stream `{sid}`）独立核心趋势", "",
                    "| 日期 | 日活 | 新增 | 人均互动时长 | 总事件 |",
                    "| --- | ---: | ---: | ---: | ---: |"]
            s_daily = sorted((r for r in stream_rows if r.get("streamId") == sid), key=lambda r: r.get("date", ""))
            for r in s_daily:
                raw_d = str(r.get("date", ""))
                iso_d = f"{raw_d[:4]}-{raw_d[4:6]}-{raw_d[6:8]}" if len(raw_d) == 8 else raw_d
                label = iso_d + ("（未完结）" if iso_d in partial_days else "")
                au = int(r.get("activeUsers", 0))
                dur = r.get("userEngagementDuration")
                avg = f"{dur / au:.1f} 秒" if dur is not None and au else "—"
                out.append(f"| {label} | {au} | {r.get('newUsers', '—')} | {avg} | {r.get('eventCount', '—')} |")
        out.append("")
    else:
        out += ["| 日期 | 日活 | 新增 | 返访 | 人均互动时长 | 总事件 | 核心操作人数 |",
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
        out += ["", "返访采用 GA4 新老用户维度。人均时长为互动时长除以活跃人数。", ""]
    out += ["### 留存", "", "| 首次使用日期 | D0 | D1 | D2 | D3 | D7 |",
            "| --- | ---: | ---: | ---: | ---: | ---: |"]
    cohorts = ga4.get("retention", {}).get("cohorts", [])
    for cohort in cohorts[-5:]:
        vals = [str(cohort.get("d0", "—"))]
        for key in ("d1", "d2", "d3", "d7"):
            val = cohort.get(key)
            observed = (calendar_date.fromisoformat(cohort["date"]) + timedelta(days=int(key[1:]))).isoformat()
            vals.append("未成熟" if val is None else f"{val}（{cohort.get(key + '_pct', '—')}%）" + (" 未完结" if observed in partial_days else ""))
        out.append("| " + cohort["date"] + " | " + " | ".join(vals) + " |")
    if not cohorts:
        out.append("| 未查询或查询失败 | — | — | — | — | — |")
    hot_f = queries.get("hot_features", {})
    hot_rows = [r for r in (hot_f.get("rows", []) if hot_f.get("status") == "ok" else []) if r.get("contentId") not in ("", "(not set)")]
    if hot_rows:
        out += ["", "### 热点功能分布（按流拆分）"]
        for sname in sorted({r.get("streamName", "") for r in hot_rows}):
            out += ["", f"#### {sname or '默认流'}", "", "| 类型 | 功能标识 | 使用人数 | 点击次数 |", "| --- | --- | ---: | ---: |"]
            top = sorted((r for r in hot_rows if r.get("streamName", "") == sname), key=lambda r: (-int(r.get("activeUsers", 0)), -int(r.get("eventCount", 0))))[:12]
            for r in top:
                out.append(f"| {r.get('contentType', '—')} | `{r.get('contentId', '—')}` | {r.get('activeUsers', '—')} | {r.get('eventCount', '—')} |")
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
    _render_region_priority_section(out, queries, sales, mapping)
    for key, title, dim in (("devices", "设备类型", "deviceCategory"), ("models", "设备型号", "deviceModel"), ("systems", "系统版本", "operatingSystemVersion"), ("versions", "应用版本", "appVersion")):
        query = queries.get(key, {})
        out.extend([f"### {title}", "", "| 分类 | 活跃人数 |", "| --- | ---: |"])
        valid_rows = query.get("rows", []) if query.get("status") == "ok" else []
        for item in sorted(valid_rows, key=lambda r: r.get("activeUsers", 0), reverse=True)[:15]:
            out.append(f"| {item.get(dim, '—')} | {item.get('activeUsers', '—')} |")
        if not valid_rows:
            out.append(f"| {query.get('status', '未查询')} | — |")
        out.append("")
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
