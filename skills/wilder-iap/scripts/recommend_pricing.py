#!/usr/bin/env python3
"""Interactive & Automated App Pricing Recommendation Engine.

Evaluates App category, marginal cost structure, usage frequency, and audience,
then derives the optimal 3-tier decoy anchored pricing structure and 21-country matrix.

Zero external dependencies - 100% Python standard library.
"""
import argparse
import json
import math
import sys
from decimal import Decimal, ROUND_HALF_UP

# Archetype profiles and recommended default US price anchors
ARCHETYPES = {
    'utility': {
        'name': '硬件工具 / 偶发应急类 (Utility / Hardware Companion)',
        'description': '如 USB Camera、文件解压、投屏传输、格式转换。用户偏好一次性买断，订阅抗拒度高。',
        'recommended_primary': 'lifetime',
        'allow_lifetime': True,
        'base_lifetime_usd': 14.99,
        'lifetime_std_usd': 39.99,
        'ratio_monthly_to_life': 0.65,    # Monthly sale ~$9.99
        'ratio_yearly_to_life': 1.60,     # Yearly sale ~$24.99 (Ceiling Decoy > Lifetime!)
        'monthly_std_usd': 14.99,
        'yearly_std_usd': 49.99,
        'dev_net_floor': 13.0,
        'emerging_net_floor': 4.0,
        'emerging_life_target_usd': 4.0,
    },
    'productivity': {
        'name': '高频刚需 / 生产力工具 (Productivity / SaaS / Creator)',
        'description': '如 扫描仪、PDF 编辑、日常记账、专业播放器。用户持续获益，主推年度订阅以保 MRR。',
        'recommended_primary': 'yearly',
        'allow_lifetime': True,
        'base_lifetime_usd': 49.99,
        'lifetime_std_usd': 99.99,
        'ratio_monthly_to_life': 0.16,    # Monthly sale ~$7.99
        'ratio_yearly_to_life': 0.60,     # Yearly sale ~$29.99 (-50% flagship)
        'monthly_std_usd': 9.99,
        'yearly_std_usd': 59.99,
        'dev_net_floor': 20.0,
        'emerging_net_floor': 6.0,
        'emerging_life_target_usd': 12.0,
    },
    'cloud_ai': {
        'name': '强云端 / AI 算力成本类 (AI Agent / Cloud Processing)',
        'description': '如 AI 绘画、大模型助手、实时音视频转写。单次使用有直接 API 边际成本。',
        'recommended_primary': 'subscription_only',
        'allow_lifetime': False,          # STRICTLY FORBID UNLIMITED LIFETIME
        'base_lifetime_usd': None,
        'lifetime_std_usd': None,
        'monthly_sale_usd': 12.99,
        'monthly_std_usd': 19.99,
        'yearly_sale_usd': 99.99,
        'yearly_std_usd': 199.99,
        'dev_net_floor': 10.0,
        'emerging_net_floor': 5.0,
        'emerging_life_target_usd': None,
    },
    'casual': {
        'name': '轻量娱乐 / 休闲冲动型 (Casual / Wallpaper / Simple Tools)',
        'description': '如 壁纸库、简易滤镜、小测验。冲动小额购买为主，对价格极度敏感。',
        'recommended_primary': 'lifetime',
        'allow_lifetime': True,
        'base_lifetime_usd': 4.99,
        'lifetime_std_usd': 9.99,
        'ratio_monthly_to_life': 0.60,    # Monthly sale ~$2.99
        'ratio_yearly_to_life': 1.60,     # Yearly sale ~$7.99
        'monthly_std_usd': 4.99,
        'yearly_std_usd': 14.99,
        'dev_net_floor': 4.0,
        'emerging_net_floor': 1.5,
        'emerging_life_target_usd': 1.99,
    },
    'prosumer': {
        'name': '专业工业 / B端极客型 (Prosumer / Industrial Protocol)',
        'description': '如 工业协议分析、医疗/内窥镜检测、音视频推流工程。客单价高，付费意愿强烈。',
        'recommended_primary': 'lifetime',
        'allow_lifetime': True,
        'base_lifetime_usd': 29.99,
        'lifetime_std_usd': 79.99,
        'ratio_monthly_to_life': 0.65,    # Monthly sale ~$19.99
        'ratio_yearly_to_life': 1.60,     # Yearly sale ~$49.99
        'monthly_std_usd': 29.99,
        'yearly_std_usd': 99.99,
        'dev_net_floor': 22.0,
        'emerging_net_floor': 8.0,
        'emerging_life_target_usd': 8.0,
    },
}

# 21 Benchmark Country Profiles
COUNTRY_PROFILES = {
    'US': {'name': 'United States', 'curr': 'USD', 'tier': 'dev', 'vat': 0.00, 'fx': 1.0, 'charm_type': '99'},
    'DE': {'name': 'Germany (Eurozone)', 'curr': 'EUR', 'tier': 'dev', 'vat': 0.19, 'fx': 1.08, 'charm_type': '99'},
    'GB': {'name': 'United Kingdom', 'curr': 'GBP', 'tier': 'dev', 'vat': 0.20, 'fx': 1.28, 'charm_type': '99'},
    'JP': {'name': 'Japan', 'curr': 'JPY', 'tier': 'dev', 'vat': 0.10, 'fx': 0.0066, 'charm_type': '100'},
    'KR': {'name': 'South Korea', 'curr': 'KRW', 'tier': 'dev', 'vat': 0.10, 'fx': 0.00072, 'charm_type': '100'},
    'CA': {'name': 'Canada', 'curr': 'CAD', 'tier': 'dev', 'vat': 0.05, 'fx': 0.72, 'charm_type': '99'},
    'AU': {'name': 'Australia', 'curr': 'AUD', 'tier': 'dev', 'vat': 0.10, 'fx': 0.65, 'charm_type': '99'},
    'TR': {'name': 'Turkey', 'curr': 'TRY', 'tier': 'emerging', 'vat': 0.20, 'fx': 0.029, 'charm_type': 'int9'},
    'IN': {'name': 'India', 'curr': 'INR', 'tier': 'emerging', 'vat': 0.18, 'fx': 0.0118, 'charm_type': 'int0'},
    'ID': {'name': 'Indonesia', 'curr': 'IDR', 'tier': 'emerging', 'vat': 0.11, 'fx': 0.000063, 'charm_type': 'int000'},
    'VN': {'name': 'Vietnam', 'curr': 'VND', 'tier': 'emerging', 'vat': 0.05, 'fx': 0.000039, 'charm_type': 'int000'},
    'BR': {'name': 'Brazil', 'curr': 'BRL', 'tier': 'emerging', 'vat': 0.15, 'fx': 0.174, 'charm_type': '90'},
    'MX': {'name': 'Mexico', 'curr': 'MXN', 'tier': 'emerging', 'vat': 0.16, 'fx': 0.050, 'charm_type': 'int9'},
    'EG': {'name': 'Egypt', 'curr': 'EGP', 'tier': 'emerging', 'vat': 0.14, 'fx': 0.020, 'charm_type': 'int9'},
    'PK': {'name': 'Pakistan', 'curr': 'PKR', 'tier': 'emerging', 'vat': 0.16, 'fx': 0.0036, 'charm_type': 'int99'},
    'PH': {'name': 'Philippines', 'curr': 'PHP', 'tier': 'emerging', 'vat': 0.12, 'fx': 0.017, 'charm_type': 'int9'},
    'BD': {'name': 'Bangladesh', 'curr': 'BDT', 'tier': 'emerging', 'vat': 0.15, 'fx': 0.0084, 'charm_type': 'int0'},
    'CO': {'name': 'Colombia', 'curr': 'COP', 'tier': 'emerging', 'vat': 0.19, 'fx': 0.00023, 'charm_type': 'int00'},
    'CL': {'name': 'Chile', 'curr': 'CLP', 'tier': 'emerging', 'vat': 0.19, 'fx': 0.00105, 'charm_type': 'int0'},
    'PE': {'name': 'Peru', 'curr': 'PEN', 'tier': 'emerging', 'vat': 0.18, 'fx': 0.265, 'charm_type': '90'},
    'AR': {'name': 'Argentina', 'curr': 'ARS', 'tier': 'emerging', 'vat': 0.21, 'fx': 0.0010, 'charm_type': 'int00'},
}


def round_charm(raw_amount, charm_type):
    """Round local nominal amount into cultural charm pricing formats."""
    val = float(raw_amount)
    if charm_type == '99':
        return math.floor(val) + 0.99
    elif charm_type == '90':
        return math.floor(val) + 0.90
    elif charm_type == '100':
        return round(val / 100) * 100.0
    elif charm_type == 'int9':
        base = round(val)
        return float(base if base % 10 == 9 else (base // 10) * 10 + 9)
    elif charm_type == 'int99':
        base = round(val)
        return float((base // 100) * 100 + 99)
    elif charm_type == 'int0':
        return float(round(val / 10) * 10)
    elif charm_type == 'int00':
        return float(round(val / 100) * 100)
    elif charm_type == 'int000':
        return float(round(val / 1000) * 1000)
    return round(val, 2)


def to_money(amount, curr):
    """Convert float amount to Google Play Money object."""
    units = int(amount)
    nanos = int(round((amount - units) * 10**9))
    return {'currencyCode': curr, 'units': str(units), 'nanos': nanos}


def generate_matrix(archetype_key, custom_lifetime_usd=None):
    arch = ARCHETYPES[archetype_key]
    allow_life = arch['allow_lifetime']

    base_life = custom_lifetime_usd if custom_lifetime_usd else arch['base_lifetime_usd']

    if allow_life:
        m_sale_usd = round_charm(base_life * arch['ratio_monthly_to_life'], '99')
        y_sale_usd = round_charm(base_life * arch['ratio_yearly_to_life'], '99')
        m_std_usd = arch['monthly_std_usd']
        y_std_usd = arch['yearly_std_usd']
        life_std_usd = arch['lifetime_std_usd']
        life_sale_usd = base_life
    else:
        m_sale_usd = arch['monthly_sale_usd']
        m_std_usd = arch['monthly_std_usd']
        y_sale_usd = arch['yearly_sale_usd']
        y_std_usd = arch['yearly_std_usd']
        life_sale_usd = None
        life_std_usd = None

    matrix = {}
    for code, info in COUNTRY_PROFILES.items():
        curr = info['curr']
        fx = info['fx']
        charm = info['charm_type']
        is_emerging = info['tier'] == 'emerging'

        # Scaling factor based on purchasing power parity
        ppp_factor = 0.30 if is_emerging else 1.0

        # In emerging markets, lifetime is calibrated to golden price threshold
        if allow_life:
            c_life_usd = (arch['emerging_life_target_usd'] if is_emerging else life_sale_usd)
            c_life_local = round_charm(c_life_usd / fx, charm)
            c_m_sale_local = round_charm((m_sale_usd * ppp_factor) / fx, charm)
            c_m_std_local = round_charm((m_std_usd * ppp_factor) / fx, charm)
            c_y_sale_local = round_charm((y_sale_usd * ppp_factor) / fx, charm)
            c_y_std_local = round_charm((y_std_usd * ppp_factor) / fx, charm)
        else:
            c_life_local = None
            c_m_sale_local = round_charm((m_sale_usd * ppp_factor) / fx, charm)
            c_m_std_local = round_charm((m_std_usd * ppp_factor) / fx, charm)
            c_y_sale_local = round_charm((y_sale_usd * ppp_factor) / fx, charm)
            c_y_std_local = round_charm((y_std_usd * ppp_factor) / fx, charm)

        entry = {
            'curr': curr,
            'm_std': to_money(c_m_std_local, curr),
            'm_sale': to_money(c_m_sale_local, curr),
            'y_std': to_money(c_y_std_local, curr),
            'y_sale': to_money(c_y_sale_local, curr),
        }
        if allow_life:
            entry['life_sale'] = to_money(c_life_local, curr)
            entry['life_target'] = c_life_local

        matrix[code] = entry

    return matrix


def display_money(money):
    units = money["units"]
    nanos = money.get("nanos", 0)
    return f"{units}.{nanos:09d}".rstrip("0") if nanos else str(units)


def print_plan_report(archetype_key, matrix):
    arch = ARCHETYPES[archetype_key]
    print("\n" + "=" * 68)
    print(f" 🎯 定价策略建议报告: {arch['name']}")
    print("=" * 68)
    print(f" 核心定位: {arch['description']}")
    print(f" 推荐主推形态: 【{arch['recommended_primary'].upper()}】")
    if not arch['allow_lifetime']:
        print(" ⚠️  警告: 本类应用含持续 API/云端边际成本，严禁提供不限量终身买断！")
    else:
        us = matrix["US"]
        print(f" 美元报价: 终身 ${display_money(us['life_sale'])} | 年度 ${display_money(us['y_sale'])} | 月度 ${display_money(us['m_sale'])}")
    print("-" * 68)

    print(f" 🌍 重点市场 {len(matrix)} 地区基准价格矩阵:")
    print(f" {'地区':<4} | {'币种':<4} | {'月度实付':<12} | {'年度实付(诱饵)':<14} | {'终身实付(主力)':<14}")
    print("-" * 68)
    for code, m in matrix.items():
        curr = m['curr']
        m_s = f"{curr} {display_money(m['m_sale'])}"
        y_s = f"{curr} {display_money(m['y_sale'])}"
        l_s = f"{curr} {display_money(m['life_sale'])}" if 'life_sale' in m else "不开放终身"
        print(f" {code:<4} | {curr:<4} | {m_s:<12} | {y_s:<14} | {l_s:<14}")
    print("=" * 68 + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--type', '-t', choices=list(ARCHETYPES.keys()), default=None,
                        help='App archetype: utility, productivity, cloud_ai, casual, prosumer')
    parser.add_argument('--lifetime-usd', type=float, default=None,
                        help='Override target US Lifetime price (e.g. 14.99, 18.99, 29.99)')
    parser.add_argument('--export-config', type=str, default=None,
                        help='Export generated 21-country pricing configuration JSON file path')
    args = parser.parse_args()

    arch_key = args.type
    if not arch_key:
        print("\n请选择您的 App 商业与业务类型:")
        for idx, (k, v) in enumerate(ARCHETYPES.items(), 1):
            print(f"  [{idx}] {k:<13} - {v['name']}")
        try:
            choice = input("\n请输入编号 (默认 1 - utility): ").strip()
            idx = int(choice) if choice else 1
            arch_key = list(ARCHETYPES.keys())[idx - 1]
        except (ValueError, IndexError):
            arch_key = 'utility'

    matrix = generate_matrix(arch_key, args.lifetime_usd)
    print_plan_report(arch_key, matrix)

    if args.export_config:
        export_data = {
            'archetype': arch_key,
            'archetype_name': ARCHETYPES[arch_key]['name'],
            'configs': matrix,
        }
        with open(args.export_config, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        print(f"✅ 配置文件已导出至: {args.export_config}\n")


if __name__ == '__main__':
    main()
