from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class ElifemallScraper(BaseSourceScraper):
    supplier_key = "elifemall"
    supplier_name = "全國電子線上購物"
    base_url = "https://www.elifemall.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "autopage/%E8%A3%BD%E5%86%B0%E6%A9%9F")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-item, .goods-item, .card"):
            title_el = card.select_one("h3, h4, .name, .title")
            price_el = card.select_one(".price, .sale-price")
            if not title_el or not price_el:
                continue
            name = title_el.get_text(strip=True)
            price = parse_twd_price(price_el.get_text(strip=True))
            if price is None:
                continue
            cat = "冰箱及冷藏冷凍設備" if ("冰箱" in name or "冷凍櫃" in name) else "製冰機"
            verified.append({
                "id": f"SL-ELF-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": cat, "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": self.base_url + "autopage/%E8%A3%BD%E5%86%B0%E6%A9%9F", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
