import os
import json
import logging
import logging.handlers
import datetime
import time
import csv
import re
from engine import fetch_announcements_by_date
from config import OUTPUT_DIR


# --- 日志系统配置 ---
def setup_custom_logging():
    LOG_DIR = "logs"
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)

    # 1. 定义日志文件名（按天命名）
    today_str = datetime.date.today().strftime('%Y-%m-%d')
    log_file = os.path.join(LOG_DIR, f"crawler_{today_str}.log")

    # 2. 创建格式化器
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    # 3. 文件处理器 (按天滚动，保留最近 30 天的日志)
    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_file, when='D', interval=1, backupCount=30, encoding='utf-8'
    )
    file_handler.setFormatter(formatter)

    # 4. 控制台处理器 (方便你手动调试时查看)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # 5. 配置根日志器
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


# 初始化日志
logger = setup_custom_logging()

LOCAL_STOCK_JSON = "szse_stock.json"


def save_to_group_csv(group_num, announcements):
    """按组保存数据：g1_increment.csv, g2_increment.csv ..."""
    if not announcements:
        return

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = f"g{group_num}_increment.csv"
    filepath = os.path.join(OUTPUT_DIR, filename)

    for ann in announcements:
        if 'announcementTitle' in ann:
            ann['announcementTitle'] = re.sub(r"<.*?>", "", ann['announcementTitle']).strip()

    fieldnames = sorted(list(announcements[0].keys()))
    file_exists = os.path.exists(filepath)

    try:
        with open(filepath, 'a', newline='', encoding='utf-8-sig') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerows(announcements)
    except Exception as e:
        logger.error(f"写入 CSV 失败 (Group {group_num}): {e}")


def run_batch_incremental(start_date, end_date=None):
    """批量增量同步逻辑"""
    if end_date is None:
        end_date = datetime.date.today().strftime('%Y-%m-%d')

    try:
        with open(LOCAL_STOCK_JSON, 'r', encoding='utf-8') as f:
            stocks = json.load(f).get('stockList', [])
    except Exception as e:
        logger.critical(f"无法读取股票列表文件: {e}")
        return

    logger.info(f"======== 任务启动: {start_date} 至 {end_date} ========")

    for idx, stock in enumerate(stocks, 1):
        group_num = (idx - 1) // 1000 + 1
        code = stock.get('code')
        name = stock.get('zwjc')
        org_id = stock.get('orgId')

        if not all([code, name, org_id]):
            logger.warning(f"跳过信息不全的股票: {stock}")
            continue

        logger.info(f"进度: {idx}/{len(stocks)} | 组: g{group_num} | 股票: {name}({code})")

        page = 1
        stock_added = 0

        while True:
            data = fetch_announcements_by_date(code, org_id, start_date, end_date, page)
            if not data or "announcements" not in data:
                # 即使单只股票失败，也要记录并继续下一只，不要让主程序崩溃
                logger.error(f"股票 {code} 第 {page} 页抓取异常")
                break

            page_anns = data["announcements"]
            if not page_anns:
                break

            save_to_group_csv(group_num, page_anns)
            stock_added += len(page_anns)

            if page * 30 >= data.get('totalRecordNum', 0):
                break
            page += 1
            time.sleep(0.3)

        if stock_added > 0:
            logger.info(f"成功同步 {name}, 新增 {stock_added} 条")

    logger.info("======== 任务圆满结束 ========")


if __name__ == "__main__":
    MY_START_DATE = "2025-11-20"
    run_batch_incremental(start_date=MY_START_DATE)
