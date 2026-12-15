import time
from typing import List, Tuple
from .base_scraper import BaseSourceScraper, is_excluded_item, taiwan_now_str, taiwan_date_str


class Pchome24hScraper(BaseSourceScraper):
    """使用 PChome 24h 公開搜尋 JSON 端點（ecshweb.pchome.com.tw robots.txt 允許 /search/v4.3/）"""
    supplier_key = "pchome24h"
    supplier_name = "PChome 24h購物"
    base_url = "https://ecshweb.pchome.com.tw/"

    QUERIES = [
        ("義式咖啡機", "商用及半商用咖啡機"),
        ("磨豆機", "磨豆機"),
        ("製冰機", "製冰機"),
        ("雙門冰箱", "冰箱及冷藏冷凍設備"),
        ("旋風烤箱", "烤箱"),
        ("洗碗機", "洗碗機"),
        ("商用淨水器", "淨水設備"),
        ("冰沙機", "果汁機及調理機"),
        ("商用攪拌機", "攪拌機"),
        ("展示冷藏櫃", "展示冷藏櫃"),
    ]
    EXCLUDE_EXTRA = ["咖啡豆", "濾紙", "濾杯", "清潔劑", "玩具", "模型", "手機", "咖啡粉", "膠囊", "糖漿", "隨行杯", "馬克杯", "保溫瓶", "手沖壺", "濾網"]

    def run(self) -> Tuple[List[dict], List[dict]]:
        verified, quarantine = [], []
        now, today = taiwan_now_str(), taiwan_date_str()
        seen = set()
        api_url = self.base_url + "search/v4.3/all/results"

        for q, cat in self.QUERIES:
            for page in range(1, 5):
                time.sleep(1.0)
                resp = self.session.get(api_url, params={"q": q, "page": page}, timeout=15)
                if resp.status_code != 200:
                    break
                prods = resp.json().get("Prods", [])
                if not prods:
                    break
                for p in prods:
                    pid = p.get("Id")
                    name = (p.get("Name") or "").strip()
                    price = p.get("Price")
                    if not pid or pid in seen or not price or price < 1000:
                        continue
                    if is_excluded_item(name) or any(k in name.lower() for k in self.EXCLUDE_EXTRA):
                        continue
                    seen.add(pid)
                    pic = p.get("PicS") or ""
                    verified.append({
                        "id": f"SL-PCH-{pid}",
                        "name": name,
                        "brand": name.split()[0][:20],
                        "model": pid,
                        "category": cat,
                        "condition": "全新",
                        "supplier": self.supplier_key,
                        "supplier_name": self.supplier_name,
                        "buy_price": int(price),
                        "monthly_rent": None,
                        "deposit": None,
                        "lease_term": None,
                        "url": f"https://24h.pchome.com.tw/prod/{pid}",
                        "image_url": f"https://cs-a.ecimg.tw{pic}" if pic else "",
                        "quote_date": today,
                        "fetched_at": now,
                        "quality": "Verified (PChome 24h 公開API報價)",
                    })
        return verified, quarantine
