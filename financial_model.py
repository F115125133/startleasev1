"""
StartLease Financial Engine (Python)
獨立開發之咖啡廳創業租購金融試算模型，與前端 JavaScript 試算引擎維持 100% 數學邏輯一致。
支援：
- 現金購買、貸款購買（等額本息 / 零利率）、租賃（含押金退還與租轉自有押金不退）
- 分析期間短於貸款期限（期末未償還本金精確結算，不重複計算）
- 設備殘值、押金退還、NPV（月有效折現率）、總淨成本、超預算與營運預備金警示
- 6 種創業情境即時比較
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import math


@dataclass
class ProjectSettings:
    project_name: str = "台北咖啡廳創業專案"
    startup_capital: float = 1_500_000.0
    operating_reserve: float = 300_000.0
    analysis_months: int = 36
    discount_rate_annual: float = 5.0
    default_loan_ratio: float = 70.0       # %
    default_loan_rate_annual: float = 3.5  # % (支援 0%)
    default_loan_months: int = 36
    est_rent_monthly_pct: float = 4.5      # 無真實租賃報價時之估算月租金比例 (%)
    est_rent_deposit_months: int = 2       # 估算租賃押金月數
    residual_rate_new: float = 30.0        # 全新設備期末殘值率 (%)
    residual_rate_used: float = 15.0       # 中古設備期末殘值率 (%)


@dataclass
class EquipmentLineItem:
    product_id: str
    name: str
    brand: str
    model: str
    category: str
    condition: str                         # 全新 / 中古 / 租賃
    supplier_name: str
    url: str
    quantity: int = 1
    mode: str = "cash"                     # cash / loan / rental
    unit_buy_price: Optional[float] = None
    unit_monthly_rent: Optional[float] = None
    unit_deposit: Optional[float] = None
    lease_term: Optional[int] = None
    deposit_refundable: bool = True
    is_estimated_price: bool = False
    is_estimated_rent: bool = False
    loan_ratio: Optional[float] = None     # 若為 None 則使用專案預設
    loan_rate_annual: Optional[float] = None
    loan_months: Optional[int] = None


def calc_loan_schedule(principal: float, annual_rate_pct: float, loan_months: int, analysis_months: int) -> Dict[str, Any]:
    """計算等額本息還款表（支援 0% 利率與 analysis_months < loan_months）"""
    if principal <= 0 or loan_months <= 0:
        return {
            "monthly_payment": 0.0,
            "payments": [0.0] * analysis_months,
            "interests": [0.0] * analysis_months,
            "total_interest_paid": 0.0,
            "total_principal_paid": 0.0,
            "unpaid_principal": 0.0,
        }

    monthly_rate = (annual_rate_pct / 100.0) / 12.0
    if monthly_rate == 0.0:
        pmt = principal / loan_months
    else:
        factor = (1.0 + monthly_rate) ** loan_months
        pmt = principal * (monthly_rate * factor) / (factor - 1.0)

    balance = principal
    payments = []
    interests = []
    total_interest = 0.0
    total_principal = 0.0

    for m in range(1, analysis_months + 1):
        if m <= loan_months and balance > 1e-6:
            interest = balance * monthly_rate
            principal_paid = pmt - interest
            if principal_paid > balance:
                principal_paid = balance
                actual_pmt = principal_paid + interest
            else:
                actual_pmt = pmt
            balance = max(0.0, balance - principal_paid)
            payments.append(actual_pmt)
            interests.append(interest)
            total_interest += interest
            total_principal += principal_paid
        else:
            payments.append(0.0)
            interests.append(0.0)

    return {
        "monthly_payment": pmt,
        "payments": payments,
        "interests": interests,
        "total_interest_paid": total_interest,
        "total_principal_paid": total_principal,
        "unpaid_principal": max(0.0, balance),
    }


def evaluate_portfolio(settings: ProjectSettings, items: List[EquipmentLineItem]) -> Dict[str, Any]:
    T = max(1, int(settings.analysis_months))
    monthly_discount = (1.0 + settings.discount_rate_annual / 100.0) ** (1.0 / 12.0) - 1.0

    initial_cash_out = 0.0
    monthly_cash_out = [0.0] * T
    monthly_interest = [0.0] * T
    total_loan_principal = 0.0
    total_unpaid_principal = 0.0
    total_deposit_out = 0.0
    total_deposit_refund = 0.0
    total_rent_paid = 0.0
    total_residual_value = 0.0
    total_nominal_monthly_pmt = 0.0
    has_estimated_quote = False
    item_results = []

    for item in items:
        qty = max(1, int(item.quantity))
        mode = item.mode

        if mode in ("cash", "loan"):
            unit_p = float(item.unit_buy_price or 0.0)
            if item.is_estimated_price or item.unit_buy_price is None:
                has_estimated_quote = True
            total_val = unit_p * qty
            res_rate = settings.residual_rate_used if item.condition == "中古" else settings.residual_rate_new
            res_val = total_val * (res_rate / 100.0)
            total_residual_value += res_val

            if mode == "cash":
                initial_cash_out += total_val
                item_results.append({
                    "id": item.product_id, "name": item.name, "mode": "cash", "qty": qty,
                    "initial_out": total_val, "monthly_pmt": 0.0, "interest_paid": 0.0,
                    "unpaid_principal": 0.0, "residual_value": res_val, "deposit_refund": 0.0,
                    "is_estimated": item.is_estimated_price
                })
            else:
                ratio = item.loan_ratio if item.loan_ratio is not None else settings.default_loan_ratio
                rate = item.loan_rate_annual if item.loan_rate_annual is not None else settings.default_loan_rate_annual
                l_months = item.loan_months if item.loan_months is not None else settings.default_loan_months

                loan_p = total_val * (max(0.0, min(100.0, ratio)) / 100.0)
                down_pmt = total_val - loan_p
                initial_cash_out += down_pmt
                total_loan_principal += loan_p

                sched = calc_loan_schedule(loan_p, rate, l_months, T)
                for m in range(T):
                    monthly_cash_out[m] += sched["payments"][m]
                    monthly_interest[m] += sched["interests"][m]
                total_unpaid_principal += sched["unpaid_principal"]
                total_nominal_monthly_pmt += sched["monthly_payment"]

                item_results.append({
                    "id": item.product_id, "name": item.name, "mode": "loan", "qty": qty,
                    "initial_out": down_pmt, "monthly_pmt": sched["monthly_payment"],
                    "interest_paid": sched["total_interest_paid"],
                    "unpaid_principal": sched["unpaid_principal"],
                    "residual_value": res_val, "deposit_refund": 0.0,
                    "is_estimated": item.is_estimated_price
                })

        elif mode == "rental":
            if item.unit_monthly_rent is not None and not item.is_estimated_rent:
                unit_rent = float(item.unit_monthly_rent)
                unit_dep = float(item.unit_deposit or 0.0)
                is_est = False
            else:
                has_estimated_quote = True
                is_est = True
                base_p = float(item.unit_buy_price or 50000.0)
                unit_rent = base_p * (settings.est_rent_monthly_pct / 100.0)
                unit_dep = unit_rent * settings.est_rent_deposit_months

            dep_total = unit_dep * qty
            rent_total_m = unit_rent * qty
            term = item.lease_term if item.lease_term and item.lease_term > 0 else T
            active_months = min(T, term)

            initial_cash_out += dep_total
            total_deposit_out += dep_total
            total_nominal_monthly_pmt += rent_total_m

            item_rent_sum = 0.0
            for m in range(active_months):
                monthly_cash_out[m] += rent_total_m
                item_rent_sum += rent_total_m
            total_rent_paid += item_rent_sum

            # 押金退還判定：若為租轉自有（不退押金），則無押金退還；否則期末退還
            dep_refund = dep_total if item.deposit_refundable else 0.0
            total_deposit_refund += dep_refund

            item_results.append({
                "id": item.product_id, "name": item.name, "mode": "rental", "qty": qty,
                "initial_out": dep_total, "monthly_pmt": rent_total_m,
                "interest_paid": 0.0, "unpaid_principal": 0.0,
                "residual_value": 0.0, "deposit_refund": dep_refund,
                "is_estimated": is_est
            })

    # 計算累計現金支出曲線（含期末結算與不含期末結算）
    cumulative_outflow = []
    running = initial_cash_out
    for m in range(T):
        running += monthly_cash_out[m]
        cumulative_outflow.append(round(running, 2))

    # 期末淨結算（不重複計算：實際現金流 + 期末未償還本金 - 押金退還 - 設備殘值）
    total_gross_cash_out = running
    total_interest_paid = sum(monthly_interest)
    net_total_cost = (
        total_gross_cash_out
        + total_unpaid_principal
        - total_deposit_refund
        - total_residual_value
    )

    # NPV 計算（現金流視角：流出為負，期末殘值與押金退還為正，期末未償本金為負）
    npv = -initial_cash_out
    for m in range(T):
        npv += (-monthly_cash_out[m]) / ((1.0 + monthly_discount) ** (m + 1))
    terminal_net = total_residual_value + total_deposit_refund - total_unpaid_principal
    npv += terminal_net / ((1.0 + monthly_discount) ** T)

    remaining_capital = settings.startup_capital - initial_cash_out
    over_budget = remaining_capital < 0
    low_reserve = remaining_capital < settings.operating_reserve

    return {
        "analysis_months": T,
        "initial_cash_out": round(initial_cash_out, 2),
        "remaining_startup_capital": round(remaining_capital, 2),
        "nominal_monthly_payment": round(total_nominal_monthly_pmt, 2),
        "monthly_cash_out": [round(x, 2) for x in monthly_cash_out],
        "cumulative_cash_out": cumulative_outflow,
        "total_gross_cash_out": round(total_gross_cash_out, 2),
        "total_interest_paid": round(total_interest_paid, 2),
        "total_unpaid_principal": round(total_unpaid_principal, 2),
        "total_deposit_out": round(total_deposit_out, 2),
        "total_deposit_refund": round(total_deposit_refund, 2),
        "total_rent_paid": round(total_rent_paid, 2),
        "total_residual_value": round(total_residual_value, 2),
        "net_total_cost": round(net_total_cost, 2),
        "npv": round(npv, 2),
        "over_budget": over_budget,
        "low_reserve": low_reserve,
        "has_estimated_quote": has_estimated_quote,
        "items": item_results,
    }


def generate_six_scenarios(settings: ProjectSettings, items: List[EquipmentLineItem]) -> Dict[str, Any]:
    """產生 6 種創業情境比較結果"""
    # 1. 全新設備現金購買
    s1_items = [
        EquipmentLineItem(**{**i.__dict__, "mode": "cash", "condition": "全新",
                             "unit_buy_price": i.unit_buy_price or (i.unit_monthly_rent or 3000) * 24,
                             "is_estimated_price": i.unit_buy_price is None})
        for i in items
    ]
    # 2. 全新設備貸款購買
    s2_items = [
        EquipmentLineItem(**{**i.__dict__, "mode": "loan", "condition": "全新",
                             "unit_buy_price": i.unit_buy_price or (i.unit_monthly_rent or 3000) * 24,
                             "is_estimated_price": i.unit_buy_price is None})
        for i in items
    ]
    # 3. 全中古設備購買（若無中古價格則以 55% 估算並明確標記）
    s3_items = []
    for i in items:
        is_used_real = (i.condition == "中古" and i.unit_buy_price is not None)
        base_p = i.unit_buy_price or (i.unit_monthly_rent or 3000) * 24
        used_p = base_p if is_used_real else round(base_p * 0.55)
        s3_items.append(EquipmentLineItem(**{
            **i.__dict__, "mode": "cash", "condition": "中古",
            "unit_buy_price": used_p, "is_estimated_price": not is_used_real
        }))
    # 4. 全租賃設備
    s4_items = [
        EquipmentLineItem(**{**i.__dict__, "mode": "rental",
                             "is_estimated_rent": i.unit_monthly_rent is None})
        for i in items
    ]
    # 5. 部分購買、部分租賃（有真實租金或高單價設備採租賃，其餘現金購買）
    s5_items = []
    for idx, i in enumerate(items):
        prefer_rent = (i.unit_monthly_rent is not None) or (idx % 2 == 0 and (i.unit_buy_price or 0) >= 40000)
        s5_items.append(EquipmentLineItem(**{
            **i.__dict__,
            "mode": "rental" if prefer_rent else "cash",
            "is_estimated_rent": prefer_rent and (i.unit_monthly_rent is None),
            "is_estimated_price": (not prefer_rent) and (i.unit_buy_price is None),
        }))
    # 6. 使用者自訂混合配置
    s6_items = items

    return {
        "new_cash": {"label": "全新設備現金購買", **evaluate_portfolio(settings, s1_items)},
        "new_loan": {"label": "全新設備貸款購買", **evaluate_portfolio(settings, s2_items)},
        "used_cash": {"label": "全中古設備購買", **evaluate_portfolio(settings, s3_items)},
        "all_rental": {"label": "全租賃設備", **evaluate_portfolio(settings, s4_items)},
        "hybrid_split": {"label": "部分購買、部分租賃", **evaluate_portfolio(settings, s5_items)},
        "user_custom": {"label": "使用者自訂混合配置", **evaluate_portfolio(settings, s6_items)},
    }
