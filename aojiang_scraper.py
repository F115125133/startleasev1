from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class AojiangScraper(BaseSourceScraper):
    supplier_key = "aojiangcoffee"
    supplier_name = "奧將咖啡設備"
    base_url = "https://www.aojiangcoffee.com/"
    target_paths = ["%E7%A3%A8%E8%B1%86%E6%A9%9F", "%E4%BA%8C%E6%89%8B%E5%92%96%E5%95%A1%E6%A9%9F", "%E5%91%A8%E9%82%8A%E7%94%A8%E5%93%81"]

    def run(self) -> Tuple[List[dict], List[dict]]:
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for path in self.target_paths:
            soup = self.fetch_html(self.base_url + path)
            for item in soup.select("[data-hook='product-item-root']"):
                name_el = item.select_one("[data-hook='product-item-name']")
                price_el = item.select_one("[data-hook='product-item-price-to-pay']")
                link_el = item.select_one("a[href]")
                if not name_el:
                    continue
                name = name_el.get_text(strip=True)
                url = link_el["href"] if link_el else self.base_url + path
                if is_excluded_item(name):
                    quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "排除項目", "url": url})
                    continue
                price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
                if price is None:
                    quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "無公開價格", "url": url})
                    continue
                cond = "中古" if ("二手" in name or "中古" in name) else "全新"
                verified.append({
                    "id": f"SL-AOJ-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                    "category": "磨豆機與咖啡機設備", "condition": cond,
                    "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                    "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                    "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                    "quality": "Verified (官網公開報價)"
                })
                idx += 1
        return verified, quarantine
