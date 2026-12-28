# 税后保底收入与税率精算指南 (`net-revenue-guide.md`)

本文件的静态税率、汇率、地区表和计算器只用于假设测算，不是实时税务或结算依据。Google Play 地区定价统一按 [USD 官方转换流程](play-api-playbook.md)生成；含税 `price`、`taxAmount` 与开发者净收入须分别处理，不用下表覆盖官方换算，也不承诺表中保底已实现。

## 1. 核心精算公式

在 Google Play 收银台中，大多数国家与地区的标价为**含税价（Gross Inclusive of VAT）**。若忽视法定增值税与平台扣费，开发者实际净收入往往远低于预期。

### 净收入标准计算公式：
$$\text{Gross Ex-VAT} = \frac{\text{Retail Gross Price}}{1 + \text{VAT Rate}}$$
$$\text{Net Developer Revenue} = \text{Gross Ex-VAT} \times (1 - \text{Google Play Fee Rate})$$
$$\text{Net in USD} = \text{Net Developer Revenue} \times \text{FX Rate to USD}$$

其中：
- $\text{VAT Rate}$：当地法定数字商品增值税/消费税税率；
- $\text{Google Play Fee Rate}$：15%（首 100 万美元小微企业梯度）或 30%（标准企业梯度，测算保底时建议按 15%~30% 压力测试）；
- $\text{FX Rate to USD}$：当地法币对美元的实际结算汇率。

---

## 2. 真实踩坑案例：土耳其（TR）里拉通胀与保底失守

- **教训实录**：
  在 2026 年初，土耳其里拉（TRY）大幅贬值至 1 USD ≈ 50 TRY。早期团队将土耳其终身版标为 `139 TRY`，表面看起来对应约 $2.80 USD。
  然而真实结算时：
  1. 土耳其征收 **20% 增值税**：$139 / 1.20 = 115.83\text{ TRY}$；
  2. Google Play 扣除 **15% 服务费**：$115.83 \times 0.85 = 98.45\text{ TRY}$；
  3. 折合美元：$98.45 \times 0.020 \approx \mathbf{\$1.96\text{ USD}}$；若按 30% 扣除则仅剩 **$1.62 USD**！
- **修正举措**：
  将土耳其终身实售价重构为 `349 TRY`（月度 179 TRY，年度 449 TRY），使扣税扣费后的净收益稳定恢复至 **$\ge \$4.00\text{ USD}$**，在保住成交量的同时利润翻倍。

---

## 3. 全球 21 国法定增值税与保底基线表

| 国家代码 | 市场分级 | 法定货币 | 默认增值税 (VAT) | Google Play 扣税模式 | 终身实付推荐 | 扣税扣费后净保底 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **US** | 发达 Tier 1 | USD | 0.0% (结账外加) | 结账时由买家额外支付州税 | $18.99 | $\ge \$13.00$ USD |
| **DE** | 发达 Tier 1 | EUR | 19.0% | 标价含税，Google 代扣代缴 | €20.99 | $\ge \$13.00$ USD |
| **GB** | 发达 Tier 1 | GBP | 20.0% | 标价含税，Google 代扣代缴 | £17.99 | $\ge \$13.00$ USD |
| **JP** | 发达 Tier 1 | JPY | 10.0% | 标价含消费税 (JCT) | ¥3,200 | $\ge \$13.00$ USD |
| **KR** | 发达 Tier 1 | KRW | 10.0% | 标价含增值税 (VAT) | ₩28,900 | $\ge \$13.00$ USD |
| **CA** | 发达 Tier 1 | CAD | 5.0% (GST) | 结账时加征联邦及省税 | $26.99 | $\ge \$13.00$ USD |
| **AU** | 发达 Tier 1 | AUD | 10.0% | 标价含商品服务税 (GST) | $31.99 | $\ge \$13.00$ USD |
| **TR** | 发展 Tier 2 | TRY | 20.0% | 标价含税，通胀监控重灾区 | 349 TRY | $\ge \$4.00$ USD |
| **IN** | 发展 Tier 2 | INR | 18.0% | 标价含 GST | ₹590 | $\ge \$4.00$ USD |
| **ID** | 发展 Tier 2 | IDR | 11.0% | 标价含 PPN | 109,000 IDR | $\ge \$4.00$ USD |
| **VN** | 发展 Tier 2 | VND | 5.0% | 标价含承包商税 (FCT) | 159,000 VND | $\ge \$4.00$ USD |
| **BR** | 发展 Tier 2 | BRL | ~15.0% | 标价含综合税 (PIS/COFINS) | R$ 34.90 | $\ge \$4.00$ USD |
| **MX** | 发展 Tier 2 | MXN | 16.0% | 标价含 IVA | $139 MXN | $\ge \$4.00$ USD |
| **EG** | 发展 Tier 2 | EGP | 14.0% | 标价含 VAT | 329 EGP | $\ge \$4.00$ USD |
| **PK** | 发展 Tier 2 | PKR | 16.0% | 标价含销售税 | 1,899 PKR | $\ge \$4.00$ USD |
| **PH** | 发展 Tier 2 | PHP | 12.0% | 标价含 VAT | 389 PHP | $\ge \$4.00$ USD |
| **BD** | 发展 Tier 2 | BDT | 15.0% | 标价含 VAT | 820 BDT | $\ge \$4.00$ USD |
| **CO** | 发展 Tier 3 | COP | 19.0% | 标价含 IVA | 28,900 COP | $\ge \$4.00$ USD |
| **CL** | 发展 Tier 3 | CLP | 19.0% | 标价含 IVA | 6,690 CLP | $\ge \$4.00$ USD |
| **PE** | 发展 Tier 3 | PEN | 18.0% | 标价含 IGV | S/ 25.90 | $\ge \$4.00$ USD |
| **AR** | 发展 Tier 3 | ARS | 21.0% | 标价含 IVA | 8,400 ARS | $\ge \$4.00$ USD |

---

## 4. 自动化精算命令

使用本 Skill 提供的纯 Python 精算脚本，可随时校验任意国家或变动后的定价是否守住底线：

```bash
# 校验土耳其 349 TRY 是否达标保底 $4 USD
python3 scripts/calculate_net_margin.py -c TR -p 349

# 校验英国 £17.99 是否达标保底 $13 USD
python3 scripts/calculate_net_margin.py -c GB -p 17.99

# 输出机器可读 JSON
python3 scripts/calculate_net_margin.py -c IN -p 590 --json
```
