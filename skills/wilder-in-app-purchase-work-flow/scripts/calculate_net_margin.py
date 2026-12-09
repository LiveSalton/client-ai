#!/usr/bin/env python3
"""Calculate net developer revenue after local VAT and Google Play service fee.

Formula:
  gross_ex_vat = gross_price / (1.0 + vat_rate)
  net_revenue = gross_ex_vat * (1.0 - play_fee_rate)

Zero external dependencies - 100% Python standard library.
"""
import argparse
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

# Default VAT rates for 21 benchmark markets
DEFAULT_VAT_RATES = {
    'US': 0.00,  # Sales tax added at checkout by state
    'DE': 0.19,  # 19% German / Eurozone VAT
    'GB': 0.20,  # 20% UK VAT
    'JP': 0.10,  # 10% JCT
    'KR': 0.10,  # 10% Korea VAT
    'CA': 0.05,  # 5% Federal GST base
    'AU': 0.10,  # 10% Australia GST
    'TR': 0.20,  # 20% Turkey VAT
    'IN': 0.18,  # 18% India GST
    'ID': 0.11,  # 11% Indonesia PPN
    'VN': 0.05,  # 5% Vietnam Foreign Contractor Tax
    'BR': 0.15,  # ~15% Brazil blended digital taxes (PIS/COFINS/ISS)
    'MX': 0.16,  # 16% Mexico IVA
    'EG': 0.14,  # 14% Egypt VAT
    'PK': 0.16,  # 16% Pakistan provincial sales tax
    'PH': 0.12,  # 12% Philippines VAT
    'BD': 0.15,  # 15% Bangladesh VAT
    'CO': 0.19,  # 19% Colombia IVA
    'CL': 0.19,  # 19% Chile IVA
    'PE': 0.18,  # 18% Peru IGV
    'AR': 0.21,  # 21% Argentina IVA
}

# Indicative FX rates to 1 USD for floor verification (Nov 2026 baseline)
BENCHMARK_FX_TO_USD = {
    'USD': 1.0,
    'EUR': 1.08,
    'GBP': 1.28,
    'CAD': 0.72,
    'AUD': 0.65,
    'JPY': 0.0066,
    'KRW': 0.00072,
    'TRY': 0.029,
    'INR': 0.0118,
    'IDR': 0.000063,
    'VND': 0.000039,
    'BRL': 0.174,
    'MXN': 0.050,
    'EGP': 0.020,
    'PKR': 0.0036,
    'PHP': 0.017,
    'BDT': 0.0084,
    'COP': 0.00023,
    'CLP': 0.00105,
    'PEN': 0.265,
    'ARS': 0.0010,
}


def calculate_net(price, vat_rate, play_fee=0.15, fx_to_usd=1.0):
    price_dec = Decimal(str(price))
    vat_dec = Decimal(str(vat_rate))
    fee_dec = Decimal(str(play_fee))
    fx_dec = Decimal(str(fx_to_usd))

    gross_ex_vat = price_dec / (Decimal('1.0') + vat_dec)
    net_local = gross_ex_vat * (Decimal('1.0') - fee_dec)
    net_usd = net_local * fx_dec

    return {
        'gross_price': float(price_dec.quantize(Decimal('0.01'), ROUND_HALF_UP)),
        'vat_rate_pct': float(vat_dec * 100),
        'vat_amount': float((price_dec - gross_ex_vat).quantize(Decimal('0.01'), ROUND_HALF_UP)),
        'gross_ex_vat': float(gross_ex_vat.quantize(Decimal('0.01'), ROUND_HALF_UP)),
        'play_fee_pct': float(fee_dec * 100),
        'play_fee_amount': float((gross_ex_vat * fee_dec).quantize(Decimal('0.01'), ROUND_HALF_UP)),
        'net_local': float(net_local.quantize(Decimal('0.01'), ROUND_HALF_UP)),
        'net_usd': float(net_usd.quantize(Decimal('0.01'), ROUND_HALF_UP)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--country', '-c', default='US', help='Country code (e.g., US, DE, TR, IN)')
    parser.add_argument('--price', '-p', type=float, required=True, help='Gross retail price in local currency')
    parser.add_argument('--vat', type=float, default=None, help='Override VAT rate (e.g. 0.20 for 20%%)')
    parser.add_argument('--fee', type=float, default=0.15, help='Google Play service fee rate (default: 0.15 for 15%% Tier 1, or 0.30)')
    parser.add_argument('--fx', type=float, default=None, help='Custom FX to 1 USD')
    parser.add_argument('--json', action='store_true', help='Output JSON instead of text table')
    args = parser.parse_args()

    country = args.country.upper()
    vat = args.vat if args.vat is not None else DEFAULT_VAT_RATES.get(country, 0.0)
    fx = args.fx if args.fx is not None else BENCHMARK_FX_TO_USD.get(country, 1.0)

    result = calculate_net(args.price, vat, args.fee, fx)
    result['country'] = country

    if args.json:
        print(json.dumps(result, indent=2))
        return

    print("=" * 48)
    print(f" Net Revenue Margin Analysis: {country}")
    print("=" * 48)
    print(f" Retail Price (Gross):        {result['gross_price']:>10.2f}")
    print(f" Local VAT Rate:              {result['vat_rate_pct']:>9.1f}%")
    print(f" VAT Deducted:               -{result['vat_amount']:>10.2f}")
    print(f" Price Excluding VAT:         {result['gross_ex_vat']:>10.2f}")
    print(f" Google Play Fee ({result['play_fee_pct']:.0f}%):       -{result['play_fee_amount']:>10.2f}")
    print("-" * 48)
    print(f" Net Developer Revenue:       {result['net_local']:>10.2f} (Local)")
    print(f" Est. Net in USD:            ${result['net_usd']:>9.2f} USD")
    print("=" * 48)


if __name__ == '__main__':
    main()
