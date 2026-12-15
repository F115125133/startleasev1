from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class MomoshopScraper(BaseSourceScraper):
    """遵守 momoshop.com.tw robots.txt（僅讀取公開熱銷/分類頁，不存取 /api/* 或 /ajax/*）"""
    supplier_key = "momoshop"
    supplier_name = "momo購物網"
    base_url = "https://www.momoshop.com.tw/"
    category_paths = [
        ("best-sellers?cn=1000300016", "製冰機"),
        ("best-sellers?cn=1000300025", "磨豆機"),
    ]

    def run(self) -> Tuple[List[dict], List[dict]]:
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for path, cat in self.category_paths:
            soup = self.fetch_html(self.base_url + path)
            for card in soup.select(".goodsItemLi, .prdListArea li, .best-seller-item"):
                title_el = card.select_one(".prdName, .goodsName, h3, a")
                price_el = card.select_one(".price, .prdPrice")
                link_el = card.select_one("a[href]")
                if not title_el or not price_el:
                    continue
                name = title_el.get_text(strip=True)
                if is_excluded_item(name) or "濾網" in name or "交換禮物" in name and "研磨" not in name:
                    continue
                price = parse_twd_price(price_el.get_text(strip=True))
                if price is None or price < 1000:
                    continue
                url = link_el["href"] if link_el else self.base_url + path
                if url.startswith("/"):
                    url = self.base_url.rstrip("/") + url
                verified.append({
                    "id": f"SL-MMO-{idx:03d}", "name": name, "brand": name.split()[0][:20], "model": name[:25],
                    "category": cat, "condition": "全新",
                    "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                    "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                    "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                    "quality": "Verified (momo購物網公開報價)"
                })
                idx += 1
        return verified, quarantine
