from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class EtmallScraper(BaseSourceScraper):
    """遵守 etmall.com.tw robots.txt（僅讀取 /c1/*、/c2/* 公開分類頁）"""
    supplier_key = "etmall"
    supplier_name = "東森購物"
    base_url = "https://www.etmall.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "c1/153950")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".n-card, .product-card, li"):
            title_el = card.select_one(".n-name, .product-name, a")
            price_el = card.select_one(".n-price, .price")
            if not title_el or not price_el:
                continue
            name = title_el.get_text(strip=True)
            price = parse_twd_price(price_el.get_text(strip=True))
            if price is None or price < 1000:
                continue
            verified.append({
                "id": f"SL-ETM-{idx:03d}", "name": name, "brand": name.split()[0][:20], "model": name[:25],
                "category": "商用及半商用咖啡機", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": self.base_url + "c1/153950", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (東森購物公開報價)"
            })
            idx += 1
        return verified, quarantine
