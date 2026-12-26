#!/usr/bin/env python3
"""
Project-agnostic configuration loader & auto-initializer for `wilder-store-aso-work-flow`.
Resolves target project root from `--project-root` or `Path.cwd()` (never `__file__`),
so a single shared Skill in `client-ai` serves all projects cleanly without hardcoding.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_EVENT_MAPPING = {
    "first_open": "first_open",
    "app_open": "app_open",
    "core_action": "core_action_completed",
    "paywall_impression": "paywall_impression",
    "purchase_start": "purchase_start",
    "purchase_cta": "purchase_cta_click",
    "purchase_success": "purchase_success",
    "purchase_success_dim": "",
    "purchase_success_val": "",
    "purchase_error_dim": "",
    "purchase_dispatch_event": "",
    "billing_diagnostic_event": "",
    "billing_stage_dim": "",
    "billing_code_dim": "",
    "billing_subcode_dim": "",
    "sub_purchase_success": "in_app_purchase",
}

DEFAULT_TECH_TOKENS = [
    "apk", "apks", "android", "ios", "pro", "root", "app", "apps",
    "gb", "mb", "ui", "pdf", "qr", "hd", "mp4", "ai", "vip",
    "usb", "uvc", "otg", "hdmi", "fps", "mjpeg", "yuyv",
]

DEFAULT_LOCALE_TEMPLATE = [
    {"locale": "en-US", "gl": "US", "hl": "en_US", "flag": "🇺🇸", "country_cn": "美国 (US)", "query": "", "alt_query": ""},
    {"locale": "pt-BR", "gl": "BR", "hl": "pt_BR", "flag": "🇧🇷", "country_cn": "巴西 (BR)", "query": "", "alt_query": ""},
    {"locale": "es-ES", "gl": "ES", "hl": "es_ES", "flag": "🇪🇸", "country_cn": "西班牙 (ES)", "query": "", "alt_query": ""},
    {"locale": "de-DE", "gl": "DE", "hl": "de_DE", "flag": "🇩🇪", "country_cn": "德国 (DE)", "query": "", "alt_query": ""},
    {"locale": "fr-FR", "gl": "FR", "hl": "fr_FR", "flag": "🇫🇷", "country_cn": "法国 (FR)", "query": "", "alt_query": ""},
    {"locale": "ru-RU", "gl": "RU", "hl": "ru_RU", "flag": "🇷🇺", "country_cn": "俄罗斯 (RU)", "query": "", "alt_query": ""},
    {"locale": "hi-IN", "gl": "IN", "hl": "hi", "flag": "🇮🇳", "country_cn": "印度 (IN)", "query": "", "alt_query": ""},
    {"locale": "id", "gl": "ID", "hl": "id", "flag": "🇮🇩", "country_cn": "印尼 (ID)", "query": "", "alt_query": ""},
    {"locale": "ja-JP", "gl": "JP", "hl": "ja_JP", "flag": "🇯🇵", "country_cn": "日本 (JP)", "query": "", "alt_query": ""},
    {"locale": "ko-KR", "gl": "KR", "hl": "ko_KR", "flag": "🇰🇷", "country_cn": "韩国 (KR)", "query": "", "alt_query": ""},
    {"locale": "vi", "gl": "VN", "hl": "vi", "flag": "🇻🇳", "country_cn": "越南 (VN)", "query": "", "alt_query": ""},
    {"locale": "tr-TR", "gl": "TR", "hl": "tr_TR", "flag": "🇹🇷", "country_cn": "土耳其 (TR)", "query": "", "alt_query": ""},
    {"locale": "ar", "gl": "SA", "hl": "ar", "flag": "🇸🇦", "country_cn": "沙特/阿语 (AR)", "query": "", "alt_query": ""},
    {"locale": "zh-CN", "gl": "SG", "hl": "zh_CN", "flag": "🇸🇬", "country_cn": "中文海外 (ZH)", "query": "", "alt_query": ""},
]

DEFAULT_CREATIVE_GUIDELINES = [
    "坚持高转化真实手机界面范式：真实应用 UI + 高对比度品牌高亮框 + 量化用户核心收益胶囊。",
    "严禁使用脱离产品核心功能心智的抽象插画或误导性系统警告弹窗。",
]

DEFAULT_CVR_GUIDELINES = [
    "长描述前 167 字符直击核心痛点与高频使用场景，正文覆盖真实场景，检查重复和关键词堆砌。",
    "严格保持端内付费墙条款与商店实际计费 100% 透明一致，持续监控新兴市场 PPP 定价转化率与 0 撤单健康度。",
]


@dataclass
class ProjectAnalyticsConfig:
    project_root: Path
    config_file: Path | None
    project_name: str
    default_target: str
    targets: dict[str, str]
    ga4_property_id: str = ""
    ga4_stream_id: str = ""
    gcs_bucket: str = ""
    analytics_key_path: Path | None = None
    play_api_key_path: Path | None = None
    asc_key_path: Path | None = None
    asc_app_id: str = ""
    asoworld_token_env: str = "ASOWORLD_TOKEN"
    asoworld_token: str = ""
    default_region: str = "US"
    core_keywords: list[str] = field(default_factory=list)
    keyword_rank_baseline: dict[str, int] = field(default_factory=dict)
    core_action_label: str = "核心功能完成"
    ppp_pricing_active: bool = False
    event_mapping: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_EVENT_MAPPING))
    allowed_tech_tokens: set[str] = field(default_factory=lambda: set(DEFAULT_TECH_TOKENS))
    creative_guidelines: list[str] = field(default_factory=lambda: list(DEFAULT_CREATIVE_GUIDELINES))
    cvr_guidelines: list[str] = field(default_factory=lambda: list(DEFAULT_CVR_GUIDELINES))
    locale_configs: list[dict[str, str]] = field(default_factory=list)

    def resolve_app_id(self, target: str = "", explicit_app_id: str = "") -> tuple[str, str]:
        if explicit_app_id:
            return (target or self.default_target or "custom"), explicit_app_id
        tgt = target or self.default_target
        if tgt in self.targets:
            return tgt, self.targets[tgt]
        if self.targets:
            first_k = next(iter(self.targets))
            return first_k, self.targets[first_k]
        return (tgt or "default"), ""

    @property
    def locale_meta_map(self) -> dict[str, dict[str, str]]:
        return {c["locale"]: c for c in self.locale_configs if c.get("locale")}


def resolve_project_root(explicit_root: str = "") -> Path:
    start = Path(explicit_root).expanduser().resolve() if explicit_root else Path.cwd().resolve()
    markers = ("docs/aso/store-analytics.json", ".store-analytics.json", ".git", "pubspec.yaml", "settings.gradle.kts", "settings.gradle")
    cur = start
    while True:
        if any((cur / m).exists() for m in markers):
            return cur
        if cur.parent == cur:
            return start
        cur = cur.parent


def _resolve_optional_path(project_root: Path, rel_or_abs: str, fallbacks: list[str]) -> Path | None:
    candidates: list[Path] = []
    if rel_or_abs:
        p = Path(rel_or_abs).expanduser()
        candidates.append(p if p.is_absolute() else (project_root / p))
    for fb in fallbacks:
        candidates.append(project_root / fb)
    for cand in candidates:
        if cand.is_file():
            return cand
    return candidates[0] if rel_or_abs else None


def detect_project_defaults(project_root: Path) -> dict[str, Any]:
    targets: dict[str, str] = {}
    gradle_candidates = (
        "app/build.gradle.kts",
        "app/build.gradle",
        "android/app/build.gradle.kts",
        "android/app/build.gradle",
        "android/config.gradle",
    )
    for gradle_rel in gradle_candidates:
        gp = project_root / gradle_rel
        if gp.is_file():
            txt = gp.read_text(encoding="utf-8", errors="ignore")
            raw_ids = re.findall(r'applicationId\s*[:= ]+\s*["\']([a-zA-Z0-9_.]+)["\']', txt)
            ids = [p for p in dict.fromkeys(raw_ids) if not p.endswith((".test", ".debug"))] or list(dict.fromkeys(raw_ids))
            for idx, pkg in enumerate(ids):
                key = "lite" if pkg.endswith(".lite") else ("default" if idx == 0 else f"flavor_{idx}")
                targets[key] = pkg
            if targets:
                break

    if not targets:
        appfile = project_root / "fastlane/Appfile"
        if appfile.is_file():
            m = re.search(r'package_name\s*\(?["\']([a-zA-Z0-9_.]+)["\']', appfile.read_text(encoding="utf-8", errors="ignore"))
            if m:
                targets["default"] = m.group(1)

    if not targets:
        targets["default"] = "com.example.app"
    default_target = next(iter(targets))

    ga4_prop = ""
    analytics_tools_dir = project_root / "tools/analytics"
    if analytics_tools_dir.is_dir():
        for py_f in sorted(analytics_tools_dir.glob("*.py")):
            m = re.search(r'(properties/\d{6,})', py_f.read_text(encoding="utf-8", errors="ignore"))
            if m:
                ga4_prop = m.group(1)
                break

    tools_dir = project_root / "tools"
    billing_dir = project_root / "docs/billing"
    ppp_detected = bool(
        (tools_dir.is_dir() and (list(tools_dir.rglob("*ppp*pricing*.py")) or list(tools_dir.rglob("*emerging*discount*.py"))))
        or (billing_dir.is_dir() and list(billing_dir.glob("catalog-emerging*")))
    )

    analytics_key = next((str(p.relative_to(project_root)) for p in sorted(project_root.glob("docs/*analytics*key*.json"))), "docs/google-play-analytics-key.json")
    play_key = next((str(p.relative_to(project_root)) for p in sorted(project_root.glob("docs/*play*api*key*.json"))), "docs/google-play-api-key.json")

    return {
        "project_name": project_root.name,
        "default_target": default_target,
        "targets": targets,
        "ga4_property_id": ga4_prop,
        "ga4_stream_id": "",
        "gcs_bucket": "",
        "analytics_key_path": analytics_key,
        "play_api_key_path": play_key,
        "asoworld_token_env": "ASOWORLD_TOKEN",
        "default_region": "US",
        "core_keywords": [],
        "keyword_rank_baseline": {},
        "core_action_label": "核心功能完成",
        "ppp_pricing_active": ppp_detected,
        "event_mapping": DEFAULT_EVENT_MAPPING,
        "allowed_tech_tokens": DEFAULT_TECH_TOKENS,
        "creative_guidelines": DEFAULT_CREATIVE_GUIDELINES,
        "cvr_guidelines": DEFAULT_CVR_GUIDELINES,
        "locale_configs": DEFAULT_LOCALE_TEMPLATE,
    }


def init_project_config(project_root: Path, config_arg: str = "", overwrite: bool = False) -> Path:
    out_path = (
        (Path(config_arg).expanduser() if Path(config_arg).is_absolute() else project_root / config_arg)
        if config_arg
        else (project_root / "docs/aso/store-analytics.json")
    )
    if out_path.is_file() and not overwrite:
        return out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = detect_project_defaults(project_root)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


def load_project_config(project_root: Path, config_arg: str = "") -> ProjectAnalyticsConfig:
    candidates = []
    if config_arg:
        p = Path(config_arg).expanduser()
        candidates.append(p if p.is_absolute() else (project_root / p))
    candidates.extend([project_root / "docs/aso/store-analytics.json", project_root / ".store-analytics.json"])

    cfg_file = next((c for c in candidates if c.is_file()), None)
    raw = json.loads(cfg_file.read_text(encoding="utf-8")) if cfg_file else detect_project_defaults(project_root)

    ev_map = dict(DEFAULT_EVENT_MAPPING)
    ev_map.update(raw.get("event_mapping") or {})

    env_analytics = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
    analytics_key = _resolve_optional_path(
        project_root,
        raw.get("analytics_key_path") or env_analytics,
        ["docs/google-play-analytics-key.json"],
    )
    play_key = _resolve_optional_path(
        project_root,
        raw.get("play_api_key_path", ""),
        ["docs/google-play-api-key.json"],
    )
    asc_key = _resolve_optional_path(
        project_root,
        raw.get("asc_key_path", ""),
        ["docs/data/credentials/app-store-connect-api-key.json", "docs/app-store-connect-api-key.json"],
    )

    targets = raw.get("targets") or {"default": raw.get("app_id", "")}
    default_target = raw.get("default_target") or next(iter(targets.keys()), "default")

    return ProjectAnalyticsConfig(
        project_root=project_root,
        config_file=cfg_file,
        project_name=raw.get("project_name") or project_root.name,
        default_target=default_target,
        targets=targets,
        ga4_property_id=str(raw.get("ga4_property_id") or ""),
        ga4_stream_id=str(raw.get("ga4_stream_id") or os.environ.get("GA4_STREAM_ID", "")),
        gcs_bucket=str(raw.get("gcs_bucket") or ""),
        analytics_key_path=analytics_key,
        play_api_key_path=play_key,
        asc_key_path=asc_key,
        asc_app_id=str(raw.get("asc_app_id") or ""),
        asoworld_token_env=str(raw.get("asoworld_token_env") or "ASOWORLD_TOKEN"),
        asoworld_token=str(raw.get("asoworld_token") or ""),
        default_region=str(raw.get("default_region") or "US"),
        core_keywords=list(raw.get("core_keywords") or []),
        keyword_rank_baseline={k: int(v) for k, v in (raw.get("keyword_rank_baseline") or {}).items() if v is not None},
        core_action_label=str(raw.get("core_action_label") or "核心功能完成"),
        ppp_pricing_active=bool(raw.get("ppp_pricing_active", False)),
        event_mapping=ev_map,
        allowed_tech_tokens={str(t).lower() for t in (raw.get("allowed_tech_tokens") or DEFAULT_TECH_TOKENS)},
        creative_guidelines=list(raw.get("creative_guidelines") or DEFAULT_CREATIVE_GUIDELINES),
        cvr_guidelines=list(raw.get("cvr_guidelines") or DEFAULT_CVR_GUIDELINES),
        locale_configs=list(raw.get("locale_configs") or []),
    )
