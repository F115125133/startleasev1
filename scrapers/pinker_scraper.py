from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class PinkerScraper(BaseSourceScraper):
    supplier_key = "pinker"
    supplier_name = "品客咖啡 Pinker"
    base_url = "https://www.pinker.com.tw/"
    default_delay = 2.0

    def run(self) -> Tuple[List[dict], List[dict]]:
        url = self.base_url + "categories/%E5%92%96%E5%95%A1%E6%A9%9F/%E5%85%A8%E8%87%AA%E5%8B%95%E5%95%86%E7%94%A8%E5%92%96%E5%95%A1%E6%A9%9F"
        soup = self.fetch_html(url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-item, .ProductItem, .product-card"):
            text = card.get_text(" ", strip=True)
            price = parse_twd_price(text)
            if price is None:
                continue
            title_el = card.select_one(".title, .product-title, h3, h4")
            name = title_el.get_text(strip=True) if title_el else text.split("NT$")[0].strip()[:60]
            if not name:
                continue
            brand = "KALERM 咖樂美" if "KALERM" in name.upper() or "咖樂美" in name else name.split()[0]
            verified.append({
                "id": f"SL-PNK-{idx:03d}", "name": name, "brand": brand, "model": name,
                "category": "商用及半商用咖啡機", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
