from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class DinghongScraper(BaseSourceScraper):
    supplier_key = "dinghong"
    supplier_name = "鼎宏餐飲設備"
    base_url = "https://dinghong.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product-small, .product, li.product"):
            title_el = card.select_one(".name, .woocommerce-loop-product__title, a")
            price_el = card.select_one(".price, .amount")
            link_el = card.select_one("a[href]")
            if not title_el:
                continue
            name = title_el.get_text(strip=True)
            url = link_el["href"] if link_el else self.base_url
            if is_excluded_item(name):
                quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "排除項目", "url": url})
                continue
            price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
            if price is None:
                quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "無公開價格", "url": url})
                continue
            cond = "中古" if ("二手" in name or "中古" in name) else "全新"
            verified.append({
                "id": f"SL-DNH-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "餐飲冷凍製冰與烤箱設備", "condition": cond,
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網含稅報價)"
            })
            idx += 1
        return verified, quarantine
