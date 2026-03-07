#!/usr/bin/env python3
"""
Japan Trip Hotel Price Scraper
==============================
一键抓取所有候选酒店在 Booking.com 和 Trip.com 上的真实价格，
自动生成对比表格 Markdown 文件。

使用方法:
  # 1. 安装依赖
  pip install playwright
  playwright install chromium

  # 2. 运行（抓取全部城市）
  python scrape_hotels.py

  # 3. 只抓取某个城市
  python scrape_hotels.py --city osaka

  # 4. 查看结果
  cat hotel_prices_report.md
"""
import asyncio
import json
import re
import sys
import os
import argparse
from datetime import datetime
from playwright.async_api import async_playwright


# ============================================================
#  酒店数据定义
# ============================================================
HOTELS = [
    {
        "city": "osaka",
        "city_cn": "大阪",
        "checkin": "2026-04-25",
        "checkout": "2026-04-28",
        "nights": 3,
        "hotels": [
            {
                "name": "Super Hotel 难波日本桥",
                "name_en": "Super Hotel Namba Nippombashi",
                "booking_slug": "super-namba-nihonbashi",
                "trip_id": "992484",
            },
            {
                "name": "Dormy Inn Premium ANNEX",
                "name_en": "Dormy Inn Premium Namba ANNEX",
                "booking_slug": "dormy-inn-premium-namba-annex",
                "trip_id": "18431746",
            },
            {
                "name": "东横INN 心斋桥西",
                "name_en": "Toyoko Inn Osaka Shinsaibashi Nishi",
                "booking_slug": "toyoko-inn-osaka-shinsaibashi-nishi",
                "trip_id": "688503",
            },
            {
                "name": "东横INN 堺筋本町",
                "name_en": "Toyoko Inn Osaka Semba Higashi",
                "booking_slug": "toyoko-inn-osaka-semba-higashi",
                "trip_id": "688537",
            },
        ],
    },
    {
        "city": "kyoto",
        "city_cn": "京都",
        "checkin": "2026-04-28",
        "checkout": "2026-04-30",
        "nights": 2,
        "hotels": [
            {
                "name": "Rakuten STAY URBAN 四条河原町",
                "name_en": "Rakuten STAY URBAN Shijo Kawaramachi",
                "booking_slug": "meldia-shijo-kawaramachi",
                "trip_id": "49490579",
            },
            {
                "name": "Super Hotel 京都四条河原町",
                "name_en": "Super Hotel Kyoto Shijokawaramachi",
                "booking_slug": "super-kyoto-shijokawaramachi",
                "trip_id": "2197022",
            },
            {
                "name": "Floral Green Maple House",
                "name_en": "Floral Green Maple House",
                "booking_slug": "floral-green-maple-house",
                "trip_id": None,
            },
            {
                "name": "东横INN 京都四条大宫",
                "name_en": "Toyoko Inn Kyoto Shijo Omiya",
                "booking_slug": "toyoko-inn-kyoto-shijo-omiya-kyoto",
                "trip_id": "689297",
            },
        ],
    },
    {
        "city": "kawaguchiko",
        "city_cn": "河口湖",
        "checkin": "2026-04-30",
        "checkout": "2026-05-01",
        "nights": 1,
        "hotels": [
            {
                "name": "Hotel Route Inn Kawaguchiko",
                "name_en": "Hotel Route Inn Kawaguchiko",
                "booking_slug": "route-inn-kawaguchiko",
                "trip_id": "704380",
            },
            {
                "name": "Super Hotel 富士河口湖",
                "name_en": "Super Hotel Fujikawaguchiko",
                "booking_slug": "supahoterufu-shi-he-kou-hu-tian-ran-wen-quan",
                "trip_id": "76325560",
            },
            {
                "name": "东横INN 富士河口湖大桥",
                "name_en": "Toyoko Inn Fuji Kawaguchiko Ohashi",
                "booking_slug": "toyoko-inn-fuji-kawaguchiko-ohashi",
                "trip_id": "29772899",
            },
            {
                "name": "湖南荘 Konansou",
                "name_en": "Konansou",
                "booking_slug": "konanso",
                "trip_id": "706401",
            },
        ],
    },
    {
        "city": "hakone",
        "city_cn": "箱根",
        "checkin": "2026-05-01",
        "checkout": "2026-05-02",
        "nights": 1,
        "hotels": [
            {
                "name": "天悠 Ten-yu",
                "name_en": "Hakone Kowakien Ten-yu",
                "booking_slug": "hakone-kowakien-tenyu",
                "trip_id": "7891958",
            },
            {
                "name": "紗ら Sara",
                "name_en": "Tsuki no Yado Sara",
                "booking_slug": "hakone-tsukino-yado-sara",
                "trip_id": "10789988",
            },
            {
                "name": "パークス吉野",
                "name_en": "Hakone Pax Yoshino",
                "booking_slug": "hakone-pax-yoshino",
                "trip_id": "701498",
            },
            {
                "name": "ゆとりろ庵",
                "name_en": "Yutorelo An",
                "booking_slug": "yutorelo-an",
                "trip_id": None,
            },
        ],
    },
    {
        "city": "tokyo",
        "city_cn": "东京",
        "checkin": "2026-05-02",
        "checkout": "2026-05-05",
        "nights": 3,
        "hotels": [
            {
                "name": "Route Inn Grand 浅草桥",
                "name_en": "Route Inn Grand Tokyo Asakusabashi",
                "booking_slug": "route-inn-grand-tokyo-asakusabashi",
                "trip_id": "17514687",
            },
            {
                "name": "Super Hotel 浅草",
                "name_en": "Super Hotel Asakusa",
                "booking_slug": "super-asakusa",
                "trip_id": "1182256",
            },
            {
                "name": "Super Hotel 上野御徒町",
                "name_en": "Super Hotel Ueno Okachimachi",
                "booking_slug": "super-hotel-ueno-okachimachi",
                "trip_id": "695461",
            },
            {
                "name": "APA Hotel 浅草站前",
                "name_en": "APA Hotel Asakusa Ekimae",
                "booking_slug": "apa-hotel-asakusa-ekimae",
                "trip_id": "24710220",
            },
            {
                "name": "Sotetsu Fresa Inn 上野御徒町",
                "name_en": "Sotetsu Fresa Inn Ueno Okachimachi",
                "booking_slug": "sotetsu-fresa-inn-ueno-okachimachi",
                "trip_id": "10930000",
            },
        ],
    },
]


# ============================================================
#  URL 构造
# ============================================================
def booking_url(slug, checkin, checkout):
    return (
        f"https://www.booking.com/hotel/jp/{slug}.html"
        f"?checkin={checkin}&checkout={checkout}"
        f"&group_adults=2&no_rooms=1&selected_currency=JPY"
    )


def trip_url(hotel_id, checkin, checkout):
    if not hotel_id:
        return None
    return (
        f"https://us.trip.com/hotels/detail/"
        f"?hotelId={hotel_id}&checkin={checkin}&checkout={checkout}"
        f"&adult=2&children=0&rooms=1&curr=JPY"
    )


# ============================================================
#  价格提取逻辑
# ============================================================
def extract_jpy_price(text):
    """从文本中提取合理的 JPY 价格（住宿总价范围 3,000~500,000）"""
    matches = re.findall(r'[\d,]+', text)
    prices = []
    for m in matches:
        try:
            val = int(m.replace(',', ''))
            if 3000 <= val <= 500000:
                prices.append(val)
        except ValueError:
            continue
    return prices


async def scrape_booking_price(page, url, hotel_name, screenshot_dir):
    """从 Booking.com 抓取价格"""
    result = {"price": None, "error": None}
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(4000)

        # 处理可能的弹窗/cookie banner
        for dismiss_sel in [
            'button[aria-label="Dismiss sign-in info."]',
            '#onetrust-accept-btn-handler',
            'button:has-text("Accept")',
            'button:has-text("OK")',
        ]:
            try:
                btn = await page.query_selector(dismiss_sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    await page.wait_for_timeout(500)
            except Exception:
                pass

        await page.wait_for_timeout(2000)

        # Booking.com 价格选择器（按优先级）
        selectors = [
            'span[data-testid="price-and-discounted-price"]',
            'div[data-testid="price-for-x-nights"]',
            '.bui-price-display__value',
            '.prco-valign-middle-helper',
            'span.fcab3ed991.fbd1d3018c',  # 常见的价格 class
            '[class*="price"]',
        ]

        for sel in selectors:
            elements = await page.query_selector_all(sel)
            for el in elements:
                text = await el.inner_text()
                prices = extract_jpy_price(text)
                if prices:
                    result["price"] = min(prices)
                    return result

        # Fallback：搜索整个页面文本
        body = await page.inner_text('body')
        # 找 ¥ 或 JPY 附近的数字
        yen_matches = re.findall(r'[¥￥]\s*([\d,]{4,7})', body)
        for m in yen_matches:
            val = int(m.replace(',', ''))
            if 3000 <= val <= 500000:
                result["price"] = val
                return result

        # 截图调试
        safe_name = re.sub(r'[^\w]', '_', hotel_name)
        path = os.path.join(screenshot_dir, f"booking_{safe_name}.png")
        await page.screenshot(path=path, full_page=False)
        result["error"] = f"未找到价格 (截图: {path})"

    except Exception as e:
        result["error"] = str(e)[:200]

    return result


async def scrape_trip_price(page, url, hotel_name, screenshot_dir):
    """从 Trip.com 抓取价格"""
    result = {"price": None, "error": None}
    if not url:
        result["error"] = "无 Trip.com ID"
        return result

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(5000)

        # Trip.com 价格选择器
        selectors = [
            '[class*="priceCard"]',
            '[class*="totalPrice"]',
            '[class*="room-price"]',
            '[class*="Price"]',
            '[class*="price"]',
        ]

        for sel in selectors:
            elements = await page.query_selector_all(sel)
            for el in elements:
                text = await el.inner_text()
                if any(c.isdigit() for c in text):
                    prices = extract_jpy_price(text)
                    if prices:
                        result["price"] = min(prices)
                        return result

        # Fallback
        body = await page.inner_text('body')
        yen_matches = re.findall(r'[¥￥]\s*([\d,]{4,7})', body)
        for m in yen_matches:
            val = int(m.replace(',', ''))
            if 3000 <= val <= 500000:
                result["price"] = val
                return result

        safe_name = re.sub(r'[^\w]', '_', hotel_name)
        path = os.path.join(screenshot_dir, f"trip_{safe_name}.png")
        await page.screenshot(path=path, full_page=False)
        result["error"] = f"未找到价格 (截图: {path})"

    except Exception as e:
        result["error"] = str(e)[:200]

    return result


# ============================================================
#  主流程
# ============================================================
async def main():
    parser = argparse.ArgumentParser(description="抓取日本酒店真实价格")
    parser.add_argument("--city", help="只抓取指定城市 (osaka/kyoto/kawaguchiko/hakone/tokyo)")
    parser.add_argument("--output", default="hotel_prices_report.md", help="输出 Markdown 文件路径")
    parser.add_argument("--json", default="hotel_prices.json", help="输出 JSON 文件路径")
    parser.add_argument("--screenshots", default="screenshots", help="截图保存目录")
    parser.add_argument("--headed", action="store_true", help="使用有头浏览器（调试用）")
    args = parser.parse_args()

    os.makedirs(args.screenshots, exist_ok=True)

    cities = HOTELS
    if args.city:
        cities = [c for c in HOTELS if c["city"] == args.city]
        if not cities:
            print(f"错误: 未知城市 '{args.city}'，可选: osaka/kyoto/kawaguchiko/hakone/tokyo")
            sys.exit(1)

    all_results = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=not args.headed,
            args=['--no-sandbox', '--disable-dev-shm-usage', '--disable-blink-features=AutomationControlled'],
        )
        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            locale="en-US",
            java_script_enabled=True,
        )
        # 隐藏 webdriver 标识
        await context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """)

        page_booking = await context.new_page()
        page_trip = await context.new_page()

        total_hotels = sum(len(c["hotels"]) for c in cities)
        done = 0

        for city_data in cities:
            city = city_data["city"]
            city_cn = city_data["city_cn"]
            checkin = city_data["checkin"]
            checkout = city_data["checkout"]
            nights = city_data["nights"]

            print(f"\n{'='*60}")
            print(f"  {city_cn} ({city.upper()})  |  {checkin} → {checkout}  |  {nights}晚")
            print(f"{'='*60}")

            city_results = []

            for hotel in city_data["hotels"]:
                done += 1
                name = hotel["name"]
                print(f"\n  [{done}/{total_hotels}] {name}")

                b_url = booking_url(hotel["booking_slug"], checkin, checkout)
                t_url = trip_url(hotel.get("trip_id"), checkin, checkout)

                # 并行抓取两个平台
                booking_task = scrape_booking_price(page_booking, b_url, name, args.screenshots)
                trip_task = scrape_trip_price(page_trip, t_url, name, args.screenshots)
                b_result, t_result = await asyncio.gather(booking_task, trip_task)

                bp = b_result["price"]
                tp = t_result["price"]

                # 计算每晚价格
                bp_per_night = round(bp / nights) if bp else None
                tp_per_night = round(tp / nights) if tp else None

                hotel_result = {
                    "name": name,
                    "name_en": hotel["name_en"],
                    "booking_url": b_url,
                    "trip_url": t_url,
                    "booking_total": bp,
                    "booking_per_night": bp_per_night,
                    "trip_total": tp,
                    "trip_per_night": tp_per_night,
                    "booking_error": b_result.get("error"),
                    "trip_error": t_result.get("error"),
                }

                # 最低价
                valid_prices = [x for x in [bp, tp] if x]
                if valid_prices:
                    hotel_result["best_total"] = min(valid_prices)
                    hotel_result["best_per_night"] = round(min(valid_prices) / nights)
                    hotel_result["best_source"] = "Booking" if bp and (not tp or bp <= tp) else "Trip.com"
                else:
                    hotel_result["best_total"] = None
                    hotel_result["best_per_night"] = None
                    hotel_result["best_source"] = None

                city_results.append(hotel_result)

                # 打印结果
                b_str = f"¥{bp:,}" if bp else f"✗ ({b_result.get('error', '?')[:50]})"
                t_str = f"¥{tp:,}" if tp else f"✗ ({t_result.get('error', '?')[:50]})"
                print(f"    Booking.com: {b_str}")
                print(f"    Trip.com:    {t_str}")
                if valid_prices:
                    print(f"    → 最低: ¥{min(valid_prices):,} ({hotel_result['best_source']})")

            all_results[city] = {
                "city_cn": city_cn,
                "checkin": checkin,
                "checkout": checkout,
                "nights": nights,
                "hotels": city_results,
            }

        await browser.close()

    # 保存 JSON
    with open(args.json, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n✓ JSON 数据已保存: {args.json}")

    # 生成 Markdown 报告
    generate_markdown(all_results, args.output)
    print(f"✓ Markdown 报告已生成: {args.output}")


# ============================================================
#  生成 Markdown 对比报告
# ============================================================
def generate_markdown(results, output_path):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    lines = [
        f"# 日本旅行酒店价格对比（实时抓取）",
        f"",
        f"> 数据抓取时间: {now}",
        f"> 条件: 2位成人 / 1间房 / JPY",
        f"> 价格为住宿总价（非每晚价格），括号内为每晚均价",
        f"",
    ]

    grand_total_min = 0
    grand_total_max = 0

    for city, data in results.items():
        city_cn = data["city_cn"]
        checkin = data["checkin"]
        checkout = data["checkout"]
        nights = data["nights"]

        lines.append(f"---")
        lines.append(f"")
        lines.append(f"## {city_cn}（{checkin} → {checkout}，{nights}晚）")
        lines.append(f"")
        lines.append(f"| 酒店 | Booking.com | Trip.com | 最低价 | 每晚均价 |")
        lines.append(f"|------|-----------|---------|-------|---------|")

        city_best = None

        for h in data["hotels"]:
            bp = h["booking_total"]
            tp = h["trip_total"]

            b_cell = f"¥{bp:,}" if bp else "—"
            t_cell = f"¥{tp:,}" if tp else "—"

            if h["best_total"]:
                best_cell = f"**¥{h['best_total']:,}**"
                per_night_cell = f"¥{h['best_per_night']:,}/晚"
                if city_best is None or h["best_total"] < city_best:
                    city_best = h["best_total"]
            else:
                best_cell = "—"
                per_night_cell = "—"

            name = h["name"]
            lines.append(f"| {name} | {b_cell} | {t_cell} | {best_cell} | {per_night_cell} |")

        lines.append(f"")
        if city_best:
            grand_total_min += city_best
            # 也计算最大值（用最贵的酒店）
            city_max = max(h["best_total"] for h in data["hotels"] if h["best_total"])
            grand_total_max += city_max

    # 汇总
    lines.append(f"---")
    lines.append(f"")
    lines.append(f"## 预算汇总")
    lines.append(f"")
    if grand_total_min > 0:
        lines.append(f"| 项目 | 金额 |")
        lines.append(f"|------|------|")
        lines.append(f"| 最低总预算（每城选最便宜） | **¥{grand_total_min:,}** |")
        lines.append(f"| 最高总预算（每城选最贵） | **¥{grand_total_max:,}** |")
    else:
        lines.append(f"*未能获取到有效价格数据*")

    lines.append(f"")
    lines.append(f"---")
    lines.append(f"*此报告由 scrape_hotels.py 自动生成*")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(main())
