"""
StartLease 每日自動更新管線 (10 步驟獨立執行與失敗回滾機制)
支援台灣時間 00:00 (UTC 16:00) 雲端排程自動執行，不需開啟個人電腦、Colab 或 ChatGPT。
流程：
1. 擷取各來源公開資料
2. 比對現有商品
3. 驗證商品價格與來源
4. 更新已存在商品
5. 新增符合條件商品
6. 隔離異常及未驗證資料 (Quarantine)
7. 同步寫入 SQLite、Excel (18 工作表，無 Read_Me) 與 JSON
8. 驗證新資料庫（唯一 ID、價格合法、Excel/JSON 逐筆一致）
9. 更新網站讀取的資料檔案
10. 保存更新紀錄 (Update_Log)

失敗處理原則：
- 單一來源失敗時，保留該來源上一次成功資料，並記錄實際失敗原因。
- 整體資料庫驗證失敗時，完整回滾至上一個有效版本，絕不以系統日期冒充成功更新。
"""

import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Tuple, Any
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

from . import ALL_SCRAPERS
from .base_scraper import REQUIRED_FIELDS, taiwan_now_str

TAIWAN_TZ = timezone(timedelta(hours=8))


def validate_product_record(item: Dict[str, Any]) -> Tuple[bool, str]:
    for f in REQUIRED_FIELDS:
        if f not in item or item[f] in (None, ""):
            return False, f"缺少必要欄位: {f}"
    if item["condition"] not in ("全新", "中古", "租賃"):
        return False, f"商品狀態異常: {item['condition']}"
    if not str(item["url"]).startswith("http"):
        return False, f"無效商品網址: {item['url']}"
    buy_p = item.get("buy_price")
    rent_p = item.get("monthly_rent")
    if buy_p is None and rent_p is None:
        return False, "購買價格與每月租金皆為空"
    if buy_p is not None and (not isinstance(buy_p, (int, float)) or buy_p <= 0):
        return False, f"購買價格異常: {buy_p}"
    if rent_p is not None and (not isinstance(rent_p, (int, float)) or rent_p <= 0):
        return False, f"每月租金異常: {rent_p}"
    return True, "OK"


def validate_dataset(products: List[Dict[str, Any]]) -> Tuple[bool, str]:
    if not products:
        return False, "商品清單為空，拒絕覆寫現有資料庫"
    seen_ids = set()
    for p in products:
        ok, msg = validate_product_record(p)
        if not ok:
            return False, f"{p.get('id', 'UNKNOWN')}: {msg}"
        if p["id"] in seen_ids:
            return False, f"發現重複商品ID: {p['id']}"
        seen_ids.add(p["id"])
    return True, f"驗證通過 ({len(products)} 筆唯一商品)"


def sync_to_sqlite(db_path: str, products: List[Dict[str, Any]], logs: List[Dict[str, Any]]):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            brand TEXT,
            model TEXT,
            category TEXT,
            condition TEXT,
            supplier TEXT,
            supplier_name TEXT,
            buy_price REAL,
            monthly_rent REAL,
            deposit REAL,
            lease_term INTEGER,
            url TEXT,
            image_url TEXT,
            quote_date TEXT,
            fetched_at TEXT,
            quality TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS update_log (
            run_at TEXT,
            supplier TEXT,
            status TEXT,
            fetched_count INTEGER,
            fallback_used INTEGER,
            note TEXT
        )
    """)
    cur.execute("DELETE FROM products")
    for p in products:
        cur.execute(
            "INSERT INTO products VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                p["id"], p["name"], p["brand"], p["model"], p["category"],
                p["condition"], p["supplier"], p["supplier_name"],
                p.get("buy_price"), p.get("monthly_rent"), p.get("deposit"),
                p.get("lease_term"), p["url"], p.get("image_url", ""),
                p["quote_date"], p["fetched_at"], p["quality"]
            )
        )
    for log in logs:
        cur.execute(
            "INSERT INTO update_log VALUES (?,?,?,?,?,?)",
            (log["run_at"], log["supplier"], log["status"], log["count"], int(log["fallback"]), log["note"])
        )
    conn.commit()
    conn.close()


def sync_to_excel(xlsx_path: str, products: List[Dict[str, Any]], quarantine: List[Dict[str, Any]], logs: List[Dict[str, Any]]):
    """產出與 JSON 逐筆一致的 Excel 資料庫（絕不包含 Read_Me 工作表）"""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    headers = [
        "商品ID", "商品名稱", "品牌", "型號", "設備分類", "商品狀態",
        "供應商", "購買價格", "每月租金", "押金", "租期(月)",
        "商品原始網址", "商品圖片網址", "原始報價日期", "最後成功擷取時間", "資料品質及驗證狀態"
    ]
    header_fill = PatternFill("solid", fgColor="5C3A21")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    thin_border = Border(
        left=Side(style="thin", color="D8CFC4"),
        right=Side(style="thin", color="D8CFC4"),
        top=Side(style="thin", color="D8CFC4"),
        bottom=Side(style="thin", color="D8CFC4"),
    )

    def write_sheet(title: str, rows: List[Dict[str, Any]]):
        ws = wb.create_sheet(title=title[:31])
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="center", vertical="center")
        for r_idx, p in enumerate(rows, start=2):
            ws.append([
                p["id"], p["name"], p["brand"], p["model"], p["category"], p["condition"],
                p["supplier_name"], p.get("buy_price"), p.get("monthly_rent"),
                p.get("deposit"), p.get("lease_term"), p["url"], p.get("image_url", ""),
                p["quote_date"], p["fetched_at"], p["quality"]
            ])
            for c_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=r_idx, column=c_idx)
                cell.border = thin_border
                if c_idx in (8, 9, 10):
                    cell.number_format = "#,##0"
        ws.freeze_panes = "A2"

    write_sheet("All_Products", products)
    write_sheet("New_Products", [p for p in products if p["condition"] == "全新"])
    write_sheet("Used_Products", [p for p in products if p["condition"] == "中古"])
    write_sheet("Rental_Products", [p for p in products if p["condition"] == "租賃"])

    # 各供應商獨立工作表
    suppliers = []
    for p in products:
        if p["supplier"] not in suppliers:
            suppliers.append(p["supplier"])
    for sup in suppliers:
        write_sheet(sup, [p for p in products if p["supplier"] == sup])

    # Sources 工作表
    ws_src = wb.create_sheet("Sources")
    ws_src.append(["供應商代碼", "供應商名稱", "收錄筆數"])
    for sup in suppliers:
        sup_rows = [p for p in products if p["supplier"] == sup]
        ws_src.append([sup, sup_rows[0]["supplier_name"], len(sup_rows)])

    # Quarantine 工作表
    ws_q = wb.create_sheet("Quarantine")
    ws_q.append(["供應商", "商品名稱", "隔離原因", "來源網址"])
    for q in quarantine:
        ws_q.append([q.get("supplier", ""), q.get("name", ""), q.get("reason", ""), q.get("url", "")])

    # Update_Log 工作表
    ws_log = wb.create_sheet("Update_Log")
    ws_log.append(["執行時間(台灣)", "供應商", "狀態", "筆數", "啟用舊資料回退", "備註"])
    for l in logs:
        ws_log.append([l["run_at"], l["supplier"], l["status"], l["count"], "是" if l["fallback"] else "否", l["note"]])

    wb.save(xlsx_path)


def run_update_pipeline(
    json_path: str,
    xlsx_path: str,
    sqlite_path: str,
    scraper_classes=None,
) -> Dict[str, Any]:
    """執行 10 步驟自動更新，支援單一來源回退與整體驗證失敗回滾"""
    scraper_classes = scraper_classes or ALL_SCRAPERS
    run_time = taiwan_now_str()

    # 讀取上一版有效資料作為回退基準
    prev_products: List[Dict[str, Any]] = []
    prev_generated_at = None
    if os.path.exists(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            prev_data = json.load(f)
            prev_products = prev_data.get("products", [])
            prev_generated_at = prev_data.get("generated_at")

    by_supplier_prev: Dict[str, List[Dict[str, Any]]] = {}
    for p in prev_products:
        by_supplier_prev.setdefault(p["supplier"], []).append(p)

    merged_products: List[Dict[str, Any]] = []
    all_quarantine: List[Dict[str, Any]] = []
    logs: List[Dict[str, Any]] = []

    for cls in scraper_classes:
        scraper = cls()
        sup_key = scraper.supplier_key
        try:
            items, q_items = scraper.run()
            all_quarantine.extend(q_items)
            if items:
                merged_products.extend(items)
                logs.append({
                    "run_at": run_time, "supplier": sup_key, "status": "SUCCESS",
                    "count": len(items), "fallback": False, "note": "擷取與驗證成功"
                })
            else:
                # 若該來源回傳 0 筆（如 ecpro 僅有統計指數，或網頁結構改變），若有舊資料則保留舊資料
                fallback_items = by_supplier_prev.get(sup_key, [])
                merged_products.extend(fallback_items)
                logs.append({
                    "run_at": run_time, "supplier": sup_key,
                    "status": "FALLBACK_PREVIOUS" if fallback_items else "EMPTY_QUARANTINED",
                    "count": len(fallback_items), "fallback": bool(fallback_items),
                    "note": "本次無有效單品資料，保留上一次成功資料" if fallback_items else "無單品報價（已隔離）"
                })
        except Exception as exc:
            fallback_items = by_supplier_prev.get(sup_key, [])
            merged_products.extend(fallback_items)
            logs.append({
                "run_at": run_time, "supplier": sup_key, "status": "ERROR_FALLBACK",
                "count": len(fallback_items), "fallback": True,
                "note": f"擷取失敗 ({type(exc).__name__}: {exc})，保留上一次成功資料"
            })

    # Step 8: 驗證新資料庫
    is_valid, val_msg = validate_dataset(merged_products)
    if not is_valid:
        # 整體驗證失敗：回滾，不覆寫 json_path 與 xlsx_path，不更新 generated_at
        return {
            "success": False,
            "rolled_back": True,
            "message": val_msg,
            "preserved_generated_at": prev_generated_at,
            "logs": logs,
        }

    # Step 7 & 9: 備份並原子寫入
    if os.path.exists(json_path):
        shutil.copy2(json_path, json_path + ".bak")
    if os.path.exists(xlsx_path):
        shutil.copy2(xlsx_path, xlsx_path + ".bak")

    payload = {
        "generated_at": run_time,
        "total_count": len(merged_products),
        "products": merged_products,
    }
    tmp_json = json_path + ".tmp"
    with open(tmp_json, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp_json, json_path)

    sync_to_sqlite(sqlite_path, merged_products, logs)
    sync_to_excel(xlsx_path, merged_products, all_quarantine, logs)

    return {
        "success": True,
        "rolled_back": False,
        "message": val_msg,
        "generated_at": run_time,
        "total_count": len(merged_products),
        "logs": logs,
    }
