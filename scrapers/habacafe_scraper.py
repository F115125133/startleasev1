from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class HabacafeScraper(BaseSourceScraper):
    supplier_key = "habacafe"
    supplier_name = "HABA 咖啡租賃"
    base_url = "https://habacafe.com/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".plan, .pricing, .product, .elementor-widget-container"):
            text = card.get_text(" ", strip=True)
            if "/月" not in text and "月租" not in text:
                continue
            price = parse_twd_price(text)
            if price is None:
                continue
            title_el = card.select_one("h2, h3, h4, .title")
            name = title_el.get_text(strip=True) if title_el else text[:40]
            verified.append({
                "id": f"SL-HBA-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "商用及半商用咖啡機", "condition": "租賃",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": None, "monthly_rent": price, "deposit": None, "lease_term": None,
                "url": self.base_url, "image_url": "", "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開租賃報價)"
            })
            idx += 1
        return verified, quarantine
