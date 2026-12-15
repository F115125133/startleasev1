from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, is_excluded_item, taiwan_now_str, taiwan_date_str


class ChuinyangScraper(BaseSourceScraper):
    supplier_key = "chuinyang"
    supplier_name = "華昌餐飲設備"
    base_url = "https://chuinyang.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product, .item, li.product, .et_pb_portfolio_item"):
            title_el = card.select_one("h2, h3, h4, .woocommerce-loop-product__title, .title")
            price_el = card.select_one(".price, .amount")
            link_el = card.select_one("a[href]")
            if not title_el:
                continue
            name = title_el.get_text(strip=True)
            url = link_el["href"] if link_el else self.base_url
            if is_excluded_item(name):
                quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "非咖啡廳核心設備", "url": url})
                continue
            price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
            if price is None:
                quarantine.append({"supplier": self.supplier_key, "name": name, "reason": "無公開價格($詢價)", "url": url})
                continue
            cond = "中古" if ("二手" in name or "中古" in name) else "全新"
            verified.append({
                "id": f"SL-CHY-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "冷凍冷藏與烤箱設備", "condition": cond,
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": price, "monthly_rent": None, "deposit": None, "lease_term": None,
                "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
