from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class BijiaScraper(BaseSourceScraper):
    supplier_key = "bijia"
    supplier_name = "比價網 (bijia.tw)"
    base_url = "https://bijia.tw/"
    target_paths = ["ai/products/11", "ai/products/3"]

    def run(self) -> Tuple[List[dict], List[dict]]:
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for path in self.target_paths:
            soup = self.fetch_html(self.base_url + path)
            for card in soup.select(".product-card, .card, li"):
                title_el = card.select_one("h2, h3, .title, a")
                price_el = card.select_one(".price, .amount")
                if not title_el:
                    continue
                name = title_el.get_text(strip=True)
                url = self.base_url + path
                if is_excluded_item(name):
                    quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "非咖啡廳設備", "url": url})
                    continue
                price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
                if price is None:
                    continue
                verified.append({
                    "id": f"SL-BJA-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                    "category": "家電與小型咖啡設備", "condition": "全新",
                    "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                    "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                    "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                    "quality": "Verified (官網公開報價)"
                })
                idx += 1
        return verified, quarantine
