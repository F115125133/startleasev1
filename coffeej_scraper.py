from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class CoffeejScraper(BaseSourceScraper):
    supplier_key = "coffeej"
    supplier_name = "咖啡匠 CoffeeJ"
    base_url = "https://www.coffeej.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for path in ["products-59.html", "products-31.html"]:
            soup = self.fetch_html(self.base_url + path)
            for card in soup.select(".product, .item, .pro-box, li"):
                title_el = card.select_one("h2, h3, h4, .title, a")
                price_el = card.select_one(".price, .nt")
                if not title_el or not price_el:
                    continue
                name = title_el.get_text(strip=True)
                price = parse_twd_price(price_el.get_text(strip=True))
                if price is None:
                    continue
                cat = "磨豆機" if ("磨豆" in name or "EK43" in name or "X64" in name) else "商用及半商用咖啡機"
                verified.append({
                    "id": f"SL-CFJ-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                    "category": cat, "condition": "全新",
                    "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                    "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                    "url": self.base_url + path, "image_url": "", "quote_date": today, "fetched_at": now,
                    "quality": "Verified (官網公開報價)"
                })
                idx += 1
        return verified, quarantine
