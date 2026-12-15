from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class SenaoScraper(BaseSourceScraper):
    """遵守 online.senao.com.tw robots.txt（Allow: /，不存取 /api）"""
    supplier_key = "senao"
    supplier_name = "神腦生活"
    base_url = "https://online.senao.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "Category/3/GP1702-011")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-item, .goods-item, .card"):
            title_el = card.select_one("h3, h4, .product-name, a")
            price_el = card.select_one(".price, .sale-price")
            if not title_el or not price_el:
                continue
            name = title_el.get_text(strip=True)
            price = parse_twd_price(price_el.get_text(strip=True))
            if price is None or price < 1000:
                continue
            verified.append({
                "id": f"SL-SNO-{idx:03d}", "name": name, "brand": name.split()[0][:20], "model": name[:25],
                "category": "商用及半商用咖啡機", "condition": "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": self.base_url + "Category/3/GP1702-011", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (神腦生活公開報價)"
            })
            idx += 1
        return verified, quarantine
