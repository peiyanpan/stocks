import requests
import time
import logging
from config import HEADERS, QUERY_URL


def fetch_announcements_by_date(stock_code, org_id, start_date, end_date, page_num=1):
    """
    根据日期区间抓取公告
    seDate 格式: '2025-01-01~2026-04-09'
    """
    payload = {
        "stock": f"{stock_code},{org_id}",
        "tabName": "fulltext",
        "pageSize": "30",
        "pageNum": str(page_num),
        "column": "sse",  # 上交所通常是 sse, 深交所是 szse
        "seDate": f"{start_date}~{end_date}",
        "sortName": "time",
        "sortType": "desc",
        "isHLtitle": "true"
    }

    try:
        response = requests.post(QUERY_URL, data=payload, headers=HEADERS, timeout=20)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logging.error(f"抓取股票 {stock_code} 第 {page_num} 页失败: {e}")
        return None