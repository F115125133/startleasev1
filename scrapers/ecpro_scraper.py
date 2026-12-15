from typing import List, Tuple
from .base_scraper import BaseSourceScraper


class EcproScraper(BaseSourceScraper):
    supplier_key = "ecpro"
    supplier_name = "Ecpro 餐飲設備行情"
    base_url = "https://ecpro.tw/report/price/"

    def run(self) -> Tuple[List[dict], List[dict]]:
        # ecpro.tw/report/price/ 僅提供 90 天分類行情統計指數，無單一可購買商品明細
        soup = self.fetch_html(self.base_url)
        quarantine = [{
            "supplier": self.supplier_key,
            "name": "分類行情指數報告 (咖啡機/磨豆機/製冰機)",
            "reason": "僅提供90日彙總統計指數，無單一商品型號與可購買網址，依原則隔離",
            "url": self.base_url,
            "page_title": soup.title.get_text(strip=True) if soup and soup.title else ""
        }]
        return [], quarantine
