from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class Coffee93Scraper(BaseSourceScraper):
    supplier_key = "coffee93"
    supplier_name = "93咖啡設備"
    base_url = "https://www.93coffee.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "collections/coffee-equipment-instruments")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-card, .grid-product, .product-item"):
            title_el = card.select_one(".product-card__title, .grid-product__title, h3, a")
            price_el = card.select_one(".price, .product-price")
            if not title_el or not price_el:
                continue
            name = title_el.get_text(strip=True)
            if is_excluded_item(name):
                continue
            price = parse_twd_price(price_el.get_text(strip=True))
            if price is None:
                continue
            verified.append({
                "id": f"SL-C93-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "咖啡廳設備與淨水系統", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": self.base_url + "collections/coffee-equipment-instruments", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
