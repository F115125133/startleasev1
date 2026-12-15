"""
StartLease 完整軟體測試與金融模型驗證套件
涵蓋所有要求之驗收項目：
1. 商品資料來源與價格正確性
2. 商品去重及唯一 ID
3. Excel 與 JSON 逐筆一致（且無 Read_Me 工作表）
4. 品牌與型號搜尋、Panasonic 等一般設備搜尋、全新/中古/租賃篩選
5. 金融試算獨立案例驗證：全新與中古購買、全租賃、混合租購、零利率貸款、
   分析期間短於貸款期限（未償本金結算）、押金退還與設備殘值（不重複計算）、
   超出創業預算與營運預備金不足警示、6 種情境比較
6. 每日自動更新流程、單一來源失敗回退與整體驗證失敗資料回滾測試
"""

import json
import os
import shutil
import tempfile
import unittest
import openpyxl

import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, PROJECT_ROOT)

from finance.financial_model import (
    ProjectSettings,
    EquipmentLineItem,
    calc_loan_schedule,
    evaluate_portfolio,
    generate_six_scenarios,
)
from scrapers.run_daily_update import run_update_pipeline, validate_dataset
from scrapers.base_scraper import BaseSourceScraper


JSON_PATH = os.path.join(PROJECT_ROOT, "products.json")
XLSX_PATH = os.path.join(PROJECT_ROOT, "StartLease_Equipment_Database.xlsx")
HTML_PATH = os.path.join(PROJECT_ROOT, "index.html")


class TestDatabaseIntegrity(unittest.TestCase):
    def setUp(self):
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            self.db = json.load(f)
        self.wb = openpyxl.load_workbook(XLSX_PATH, data_only=True)

    def test_01_source_and_price_validity(self):
        products = self.db["products"]
        self.assertGreaterEqual(len(products), 60)
        ok, msg = validate_dataset(products)
        self.assertTrue(ok, msg)

    def test_02_unique_ids_and_dedup(self):
        ids = [p["id"] for p in self.db["products"]]
        self.assertEqual(len(ids), len(set(ids)), "發現重複商品ID")

    def test_03_excel_matches_json_1_to_1_and_no_readme(self):
        self.assertNotIn("Read_Me", self.wb.sheetnames, "不可包含 Read_Me 工作表")
        for req_sheet in ["All_Products", "New_Products", "Used_Products", "Rental_Products", "Sources", "Quarantine", "Update_Log"]:
            self.assertIn(req_sheet, self.wb.sheetnames)
        ws = self.wb["All_Products"]
        excel_rows = list(ws.iter_rows(min_row=2, values_only=True))
        json_rows = self.db["products"]
        self.assertEqual(len(excel_rows), len(json_rows), "Excel 與 JSON 筆數不一致")
        for idx, (erow, jitem) in enumerate(zip(excel_rows, json_rows)):
            self.assertEqual(erow[0], jitem["id"], f"第 {idx+1} 筆 ID 不一致")
            self.assertEqual(erow[1], jitem["name"], f"第 {idx+1} 筆名稱不一致")
            self.assertEqual(erow[7], jitem["buy_price"], f"第 {idx+1} 筆買價不一致")
            self.assertEqual(erow[8], jitem["monthly_rent"], f"第 {idx+1} 筆月租不一致")
            self.assertEqual(erow[11], jitem["url"], f"第 {idx+1} 筆網址不一致")

    def test_04_search_panasonic_brand_model_and_filters(self):
        products = self.db["products"]
        panasonic = [p for p in products if "panasonic" in (p["name"] + p["brand"] + p["model"]).lower()]
        self.assertGreaterEqual(len(panasonic), 1, "應可搜尋到 Panasonic 設備")
        e61 = [p for p in products if "e61" in (p["name"] + p["model"]).lower()]
        self.assertGreaterEqual(len(e61), 1, "應可搜尋到 E61 型號")
        for cond in ["全新", "中古", "租賃"]:
            self.assertGreaterEqual(len([p for p in products if p["condition"] == cond]), 1, f"應有 {cond} 資料")

    def test_05_html_quick_search_only_three_items(self):
        with open(HTML_PATH, "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn("quickSearch('咖啡機'", html)
        self.assertIn("quickSearch('磨豆機'", html)
        self.assertIn("quickSearch('冰箱'", html)
        self.assertNotIn("quickSearch('製冰機'", html)
        self.assertNotIn("quickSearch('烤箱'", html)


class TestFinancialModelIndependentCases(unittest.TestCase):
    def test_06_zero_interest_loan_and_short_analysis_period(self):
        # 獨立手算案例：本金 120,000，0% 利率，24 期，分析期間僅 12 個月
        # 預期：每月付款 = 5,000，12個月總付款 = 60,000，總利息 = 0，期末未償本金 = 60,000
        sched = calc_loan_schedule(principal=120_000, annual_rate_pct=0.0, loan_months=24, analysis_months=12)
        self.assertAlmostEqual(sched["monthly_payment"], 5000.0, places=2)
        self.assertAlmostEqual(sched["total_interest_paid"], 0.0, places=2)
        self.assertAlmostEqual(sched["total_principal_paid"], 60_000.0, places=2)
        self.assertAlmostEqual(sched["unpaid_principal"], 60_000.0, places=2)

    def test_07_new_and_used_cash_residual_no_double_count(self):
        # 獨立手算案例：全新 100,000 (殘值 30% = 30,000) + 中古 50,000 (殘值 15% = 7,500)
        # 預期：初期支出 150,000，期末殘值 37,500，期間總淨成本 = 112,500
        settings = ProjectSettings(startup_capital=500_000, operating_reserve=100_000, analysis_months=36,
                                   discount_rate_annual=0.0, residual_rate_new=30.0, residual_rate_used=15.0)
        items = [
            EquipmentLineItem("T1", "全新咖啡機", "B", "M1", "咖啡機", "全新", "S", "https://a.tw", quantity=1, mode="cash", unit_buy_price=100_000),
            EquipmentLineItem("T2", "中古冰箱", "B", "M2", "冰箱", "中古", "S", "https://b.tw", quantity=1, mode="cash", unit_buy_price=50_000),
        ]
        res = evaluate_portfolio(settings, items)
        self.assertAlmostEqual(res["initial_cash_out"], 150_000.0, places=2)
        self.assertAlmostEqual(res["total_residual_value"], 37_500.0, places=2)
        self.assertAlmostEqual(res["net_total_cost"], 112_500.0, places=2)
        self.assertFalse(res["over_budget"])
        self.assertFalse(res["low_reserve"])

    def test_08_rental_deposit_refund_vs_nonrefundable_lease_to_own(self):
        # 案例 A：可退押金 10,000 + 月租 2,000 * 12期 -> 總現金流出 34,000，退押金 10,000，淨成本 = 24,000
        # 案例 B：滿期贈機不可退押金 10,000 + 月租 2,000 * 12期 -> 退押金 0，淨成本 = 34,000
        settings = ProjectSettings(startup_capital=200_000, operating_reserve=50_000, analysis_months=12, discount_rate_annual=0.0)
        item_ref = EquipmentLineItem("R1", "可退押租賃", "B", "M", "製冰機", "租賃", "S", "https://r.tw",
                                     quantity=1, mode="rental", unit_monthly_rent=2000, unit_deposit=10000, lease_term=12, deposit_refundable=True)
        item_nonref = EquipmentLineItem("R2", "租轉自有", "B", "M", "製冰機", "租賃", "S", "https://r.tw",
                                        quantity=1, mode="rental", unit_monthly_rent=2000, unit_deposit=10000, lease_term=12, deposit_refundable=False)
        res_ref = evaluate_portfolio(settings, [item_ref])
        res_nonref = evaluate_portfolio(settings, [item_nonref])
        self.assertAlmostEqual(res_ref["total_deposit_refund"], 10_000.0, places=2)
        self.assertAlmostEqual(res_ref["net_total_cost"], 24_000.0, places=2)
        self.assertAlmostEqual(res_nonref["total_deposit_refund"], 0.0, places=2)
        self.assertAlmostEqual(res_nonref["net_total_cost"], 34_000.0, places=2)

    def test_09_over_budget_and_multi_quantity_and_six_scenarios(self):
        settings = ProjectSettings(startup_capital=100_000, operating_reserve=30_000, analysis_months=24)
        items = [
            EquipmentLineItem("M1", "咖啡機", "FAEMA", "E61", "咖啡機", "全新", "成億", "https://www.cycm.com.tw/",
                              quantity=2, mode="cash", unit_buy_price=260_000),
        ]
        res = evaluate_portfolio(settings, items)
        self.assertTrue(res["over_budget"])
        self.assertTrue(res["low_reserve"])
        self.assertEqual(res["initial_cash_out"], 520_000.0)
        scenarios = generate_six_scenarios(settings, items)
        self.assertEqual(len(scenarios), 6)
        self.assertTrue(scenarios["all_rental"]["has_estimated_quote"])


class DummyOkScraper(BaseSourceScraper):
    supplier_key = "chuinyang"
    supplier_name = "華昌餐飲設備"
    base_url = "https://chuinyang.com.tw/"

    def run(self):
        return [{
            "id": "SL-CHY-001", "name": "測試更新冰箱", "brand": "瑞興", "model": "RS-R120C",
            "category": "冰箱", "condition": "全新", "supplier": "chuinyang", "supplier_name": "華昌餐飲設備",
            "buy_price": 35000, "monthly_rent": None, "deposit": None, "lease_term": None,
            "url": "https://chuinyang.com.tw/", "image_url": "", "quote_date": "2026-12-15",
            "fetched_at": "2026-12-15 12:30:00", "quality": "Verified"
        }], []


class DummyFailScraper(BaseSourceScraper):
    supplier_key = "aojiangcoffee"
    supplier_name = "奧將咖啡設備"
    base_url = "https://www.aojiangcoffee.com/"

    def run(self):
        raise ConnectionError("模擬網站斷線")


class DummyCorruptScraper(BaseSourceScraper):
    supplier_key = "chuinyang"
    supplier_name = "華昌餐飲設備"
    base_url = "https://chuinyang.com.tw/"

    def run(self):
        # 故意回傳重複 ID 與負價格，應觸發整體驗證失敗與回滾
        return [
            {"id": "DUP-1", "name": "A", "brand": "B", "model": "M", "category": "C", "condition": "全新",
             "supplier": "chuinyang", "supplier_name": "華昌", "buy_price": -100, "url": "https://a.tw",
             "quote_date": "2026-12-15", "fetched_at": "2026-12-15", "quality": "Bad"},
        ], []


class TestDailyUpdateAndRollback(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.tmp_json = os.path.join(self.tmp_dir, "products.json")
        self.tmp_xlsx = os.path.join(self.tmp_dir, "db.xlsx")
        self.tmp_sqlite = os.path.join(self.tmp_dir, "db.sqlite")
        shutil.copy2(JSON_PATH, self.tmp_json)
        shutil.copy2(XLSX_PATH, self.tmp_xlsx)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir)

    def test_10_partial_failure_uses_previous_supplier_data(self):
        result = run_update_pipeline(
            self.tmp_json, self.tmp_xlsx, self.tmp_sqlite,
            scraper_classes=[DummyOkScraper, DummyFailScraper]
        )
        self.assertTrue(result["success"])
        with open(self.tmp_json, "r", encoding="utf-8") as f:
            updated = json.load(f)
        # chuinyang 更新為 1 筆 35000，aojiangcoffee 失敗回退保留原本 7 筆
        aoj = [p for p in updated["products"] if p["supplier"] == "aojiangcoffee"]
        self.assertEqual(len(aoj), 7)

    def test_11_validation_failure_rolls_back_entire_db(self):
        with open(self.tmp_json, "r", encoding="utf-8") as f:
            before = json.load(f)
        result = run_update_pipeline(
            self.tmp_json, self.tmp_xlsx, self.tmp_sqlite,
            scraper_classes=[DummyCorruptScraper]
        )
        self.assertFalse(result["success"])
        self.assertTrue(result["rolled_back"])
        with open(self.tmp_json, "r", encoding="utf-8") as f:
            after = json.load(f)
        # 驗證失敗必須完整保留原版資料與原本的 generated_at，不得以當日日期冒充
        self.assertEqual(before["total_count"], after["total_count"])
        self.assertEqual(before["generated_at"], after["generated_at"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
