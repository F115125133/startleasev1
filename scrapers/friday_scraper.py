from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class FridayScraper(BaseSourceScraper):
    supplier_key = "friday"
    supplier_name = "friDay購物"
    base_url = "https://shopping.friday.tw/"
    default_delay = 2.0

    def run(self) -> Tuple[List[dict], List[dict]]:
        target_urls = [
            "https://ec-m.shopping.friday.tw/product/52790558",
        ]
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        for idx, url in enumerate(target_urls, start=1):
            soup = self.fetch_html(url)
            title_el = soup.select_one("h1, title")
            name = title_el.get_text(strip=True).replace(" - friDay購物", "") if title_el else ""
            price = parse_twd_price(soup.get_text(" ", strip=True))
            if not name or price is None:
                continue
            verified.append({
                "id": f"SL-FRD-{idx:03d}", "name": name, "brand": name.split()[0], "model": name[:40],
                "category": "商用及半商用咖啡機", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (friDay購物公開報價)"
            })
        return verified, quarantine
