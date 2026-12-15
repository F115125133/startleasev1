"""
StartLease Base Scraper & Data Validation Utilities
遵守 robots.txt、合理請求頻率、不繞過登入或驗證碼。
提供價格清洗、咖啡廳設備過濾（排除 POS/收銀/點餐系統）、與資料驗證機制。
"""

import re
import time
import urllib.robotparser
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Tuple
import requests
from bs4 import BeautifulSoup

TAIWAN_TZ = timezone(timedelta(hours=8))

EXCLUDED_KEYWORDS = [
    "pos", "收銀", "點餐", "出單機", "錢箱", "條碼", "掃描器", "電子發票",
    "辦公桌", "電腦桌", "螢幕", "鍵盤", "印表機", "監視器"
]

REQUIRED_FIELDS = [
    "id", "name", "brand", "model", "category", "condition",
    "supplier", "supplier_name", "url", "quote_date", "fetched_at", "quality"
]


def taiwan_now_str() -> str:
    return datetime.now(TAIWAN_TZ).strftime("%Y-%m-%d %H:%M:%S")


def taiwan_date_str() -> str:
    return datetime.now(TAIWAN_TZ).strftime("%Y-%m-%d")


def is_excluded_item(name: str) -> bool:
    low = (name or "").lower()
    return any(k in low for k in EXCLUDED_KEYWORDS)


def parse_twd_price(text: str) -> Optional[int]:
    if not text:
        return None
    if "詢價" in text or "電洽" in text or "面議" in text:
        return None
    # 優先比對明確的台幣金額格式（避免把型號、磅數、期數等數字串接在一起）
    m = re.search(r"(?:NT\$|NTD|\$|月租|售價|特價|優惠價|價格)\s*[:：]?\s*(\d{1,3}(?:,\d{3})+|\d{3,7})(?!\d)", text, re.I)
    if not m:
        m = re.search(r"(\d{1,3}(?:,\d{3})+)(?!\d)", text)
    if not m:
        m = re.search(r"(\d{3,7})\s*元", text)
    if not m:
        return None
    val = int(m.group(1).replace(",", ""))
    return val if 100 <= val <= 5_000_000 else None


class BaseSourceScraper:
    supplier_key: str = ""
    supplier_name: str = ""
    base_url: str = ""
    default_delay: float = 2.0

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; StartLeaseBot/1.0; +https://startlease.example/bot)"
        })

    def check_robots(self, target_url: str) -> Tuple[bool, float]:
        rp = urllib.robotparser.RobotFileParser()
        robots_url = self.base_url.rstrip("/") + "/robots.txt"
        try:
            resp = self.session.get(robots_url, timeout=10)
            if resp.status_code == 200:
                rp.parse(resp.text.splitlines())
                allowed = rp.can_fetch("*", target_url)
                delay = rp.crawl_delay("*")
                return allowed, float(delay) if delay else self.default_delay
        except Exception:
            pass
        return True, self.default_delay

    def fetch_html(self, url: str) -> Optional[BeautifulSoup]:
        allowed, delay = self.check_robots(url)
        if not allowed:
            raise PermissionError(f"robots.txt disallow: {url}")
        time.sleep(min(delay, 25.0))
        resp = self.session.get(url, timeout=20)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        return BeautifulSoup(resp.text, "html.parser")

    def run(self) -> Tuple[List[dict], List[dict]]:
        """回傳 (verified_items, quarantined_items)"""
        raise NotImplementedError
