from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class IcekingmakerScraper(BaseSourceScraper):
    supplier_key = "icekingmaker"
    supplier_name = "製冰機王"
    base_url = "https://www.icekingmaker.com/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "plans-pricing")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select("[data-testid='plan-card'], .plan-card, li"):
            text = card.get_text(" ", strip=True)
            if "製冰機" not in text:
                continue
            price = parse_twd_price(text)
            if price is None:
                continue
            verified.append({
                "id": f"SL-ICK-{idx:03d}", "name": text[:45], "brand": "製冰機王", "model": text[:30],
                "category": "製冰機", "condition": "租賃",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": None, "monthly_rent": price, "deposit": None,
                "lease_term": 15 if "二手" in text else 24,
                "url": self.base_url + "plans-pricing", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開租賃方案)"
            })
            idx += 1
        return verified, quarantine
