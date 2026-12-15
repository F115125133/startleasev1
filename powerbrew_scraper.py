from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class PowerbrewScraper(BaseSourceScraper):
    supplier_key = "powerbrewcoffee"
    supplier_name = "PowerBrew Coffee 威力布"
    base_url = "https://www.powerbrewcoffee.com/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "products")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-item, .ProductList-item, .boxify-item"):
            title_el = card.select_one(".title, .Product-title, h3, a")
            price_el = card.select_one(".price, .Product-price")
            link_el = card.select_one("a[href]")
            if not title_el:
                continue
            name = title_el.get_text(strip=True)
            url = link_el["href"] if link_el else self.base_url + "products"
            if url.startswith("/"):
                url = self.base_url.rstrip("/") + url
            if is_excluded_item(name):
                continue
            price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
            if price is None:
                continue
            verified.append({
                "id": f"SL-PWB-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "磨豆機與咖啡機設備", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
