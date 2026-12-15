from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class EspressoTwScraper(BaseSourceScraper):
    supplier_key = "espresso_tw"
    supplier_name = "修咖啡 RepairCoffee Select"
    base_url = "https://www.espresso.tw/"
    default_delay = 2.0

    def run(self) -> Tuple[List[dict], List[dict]]:
        url = self.base_url + "categories/commercial-espresso-machines"
        soup = self.fetch_html(url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select("[data-hook='product-item-root'], .product-item, li"):
            text = card.get_text(" ", strip=True)
            if "NT$" not in text and "$" not in text:
                continue
            price = parse_twd_price(text)
            if price is None:
                continue
            title_el = card.select_one("h2, h3, [data-hook='product-item-name']")
            name = title_el.get_text(strip=True) if title_el else text.split("NT$")[0].strip()[:60]
            if not name:
                continue
            brand = name.split()[0]
            verified.append({
                "id": f"SL-ESP-{idx:03d}", "name": name, "brand": brand, "model": name,
                "category": "商用及半商用咖啡機", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
