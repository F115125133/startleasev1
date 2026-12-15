from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class XintaiScraper(BaseSourceScraper):
    supplier_key = "xintai2017"
    supplier_name = "信泰餐飲設備租賃"
    base_url = "https://xintai2017.com/"
    default_delay = 20.0  # robots.txt 指定 Crawl-Delay: 20

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url + "rental-plan/")
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".elementor-widget-container, .rental-plan, tr"):
            text = card.get_text(" ", strip=True)
            if "月租" not in text and "/月" not in text:
                continue
            price = parse_twd_price(text)
            if price is None or price > 100_000:
                if price is not None:
                    quarantine.append({"supplier": self.supplier_key, "name": text[:40], "reason": f"月租金異常({price})", "url": self.base_url + "rental-plan/"})
                continue
            title_el = card.select_one("h2, h3, h4, strong, td")
            name = title_el.get_text(strip=True) if title_el else text[:40]
            verified.append({
                "id": f"SL-XNT-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "租賃設備方案", "condition": "租賃",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": None, "monthly_rent": price, "deposit": price * 6, "lease_term": 27,
                "url": self.base_url + "rental-plan/", "image_url": "",
                "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開租賃方案; 滿期贈機押金不退)"
            })
            idx += 1
        return verified, quarantine
