from typing import List, Tuple
from .base_scraper import BaseSourceScraper, parse_twd_price, taiwan_now_str, taiwan_date_str


class CycmScraper(BaseSourceScraper):
    supplier_key = "cycm"
    supplier_name = "成億咖啡機"
    base_url = "https://www.cycm.com.tw/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        soup = self.fetch_html(self.base_url)
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        idx = 1
        for card in soup.select(".product, .item, .pro_box"):
            title_el = card.select_one("h2, h3, .title, a")
            price_el = card.select_one(".price, .nt")
            link_el = card.select_one("a[href]")
            if not title_el:
                continue
            name = title_el.get_text(strip=True)
            url = link_el["href"] if link_el else self.base_url
            if url.startswith("/"):
                url = self.base_url.rstrip("/") + url
            price = parse_twd_price(price_el.get_text(strip=True) if price_el else "")
            if price is None:
                continue
            is_rent = "租" in name or "月" in (price_el.get_text() if price_el else "")
            verified.append({
                "id": f"SL-CYC-{idx:03d}", "name": name, "brand": name.split()[0], "model": name,
                "category": "商用及半商用咖啡機", "condition": "租賃" if is_rent else "全新",
                "supplier": self.supplier_key, "supplier_name": self.supplier_name,
                "buy_price": None if is_rent else price,
                "monthly_rent": price if is_rent else None,
                "deposit": None, "lease_term": 24 if is_rent else None,
                "url": url, "image_url": "", "quote_date": today, "fetched_at": now,
                "quality": "Verified (官網公開報價)"
            })
            idx += 1
        return verified, quarantine
