from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class BremaicetwScraper(BaseSourceScraper):
    supplier_key = "bremaicetw"
    supplier_name = "Brema 義式製冰機租賃"
    base_url = "https://www.bremaicetw.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "leasing-repair.html")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".plan, .pricing, .card, tr, p"):
            text = card.get_text(" ", strip=True)
            if "製冰機" not in text or ("月" not in text and "租" not in text):
                continue
            price = parse_twd_price(text)
            if price is None:
                continue
            verified.append({
                "id": f"SL-BRM-{idx:03d}", "name": text[:50], "brand": "台製/Brema", "model": text[:30],
                "category": "製冰機", "condition": "租賃",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": None, "monthly_rent": price, "deposit": price * 8 if idx == 1 else None,
                "lease_term": 24, "url": self.base_url + "leasing-repair.html", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開租賃方案)"
            })
            idx += 1
        return verified, quarantine
