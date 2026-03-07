"""
Scrape real hotel prices from Trip.com using Playwright.
Queries specific dates and returns actual pricing.
"""
import asyncio
import json
import sys
from playwright.async_api import async_playwright

HOTELS = [
    # Osaka: 4/25-28 (3 nights)
    {
        "city": "osaka",
        "city_id": "219",
        "checkin": "2026-04-25",
        "checkout": "2026-04-28",
        "hotels": [
            {"name": "Super Hotel Namba Nippombashi", "id": "992484"},
            {"name": "Dormy Inn Premium Namba ANNEX", "id": "18431746"},
            {"name": "Toyoko Inn Osaka Shinsaibashi Nishi", "id": "688503"},
        ]
    },
    # Kyoto: 4/28-30 (2 nights)
    {
        "city": "kyoto",
        "city_id": "318",
        "checkin": "2026-04-28",
        "checkout": "2026-04-30",
        "hotels": [
            {"name": "Rakuten STAY URBAN Shijo Kawaramachi (Hotel Meldia)", "id": "49490579"},
            {"name": "Super Hotel Kyoto Shijokawaramachi", "id": "2197022"},
            {"name": "Toyoko Inn Kyoto Shijo Omiya", "id": "689297"},
        ]
    },
    # Kawaguchiko: 4/30-5/1 (1 night)
    {
        "city": "kawaguchiko",
        "city_id": "57670",
        "checkin": "2026-04-30",
        "checkout": "2026-05-01",
        "hotels": [
            {"name": "Hotel Route Inn Kawaguchiko", "id": "704380"},
            {"name": "Super Hotel Fujikawaguchiko Tennenonsen", "id": "76325560"},
            {"name": "Toyoko Inn Fuji Kawaguchiko Ohashi", "id": "29772899"},
        ]
    },
    # Hakone: 5/1-5/2 (1 night)
    {
        "city": "hakone",
        "city_id": "1498",
        "checkin": "2026-05-01",
        "checkout": "2026-05-02",
        "hotels": [
            {"name": "Hakone Kowakien Ten-yu", "id": "7891958"},
            {"name": "Tsuki no Yado Sara", "id": "10789988"},
            {"name": "Hakone Parks Yoshino", "id": "701498"},
        ]
    },
    # Tokyo: 5/2-5/5 (3 nights)
    {
        "city": "tokyo",
        "city_id": "228",
        "checkin": "2026-05-02",
        "checkout": "2026-05-05",
        "hotels": [
            {"name": "Route Inn Grand Tokyo Asakusabashi", "id": "17514687"},
            {"name": "Super Hotel Asakusa", "id": "1182256"},
            {"name": "APA Hotel Asakusa Ekimae", "id": "24710220"},
            {"name": "Super Hotel Ueno Okachimachi", "id": "695461"},
        ]
    },
]


async def scrape_hotel_price(page, hotel_id, hotel_name, checkin, checkout):
    """Scrape a single hotel's price from Trip.com"""
    url = f"https://www.trip.com/hotels/detail/?hotelId={hotel_id}&checkin={checkin}&checkout={checkout}&adult=2&children=0&rooms=1&curr=JPY"

    result = {
        "name": hotel_name,
        "id": hotel_id,
        "checkin": checkin,
        "checkout": checkout,
        "url": url,
        "price": None,
        "currency": "JPY",
        "error": None,
    }

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        # Wait for price to load
        await page.wait_for_timeout(5000)

        # Try multiple selectors for price
        price_selectors = [
            '[class*="price"]',
            '[class*="Price"]',
            '[data-testid*="price"]',
            '.hotel-price',
            '.totalPrice',
            '.room-price',
        ]

        price_text = None
        for selector in price_selectors:
            elements = await page.query_selector_all(selector)
            for el in elements:
                text = await el.inner_text()
                # Look for JPY amounts (numbers with commas or yen symbol)
                if any(c.isdigit() for c in text) and ('¥' in text or 'JPY' in text or ',' in text):
                    # Extract numeric value
                    import re
                    numbers = re.findall(r'[\d,]+', text)
                    for num in numbers:
                        val = int(num.replace(',', ''))
                        if 1000 < val < 500000:  # Reasonable hotel price in JPY
                            if price_text is None or val < int(price_text.replace(',', '')):
                                price_text = num
            if price_text:
                break

        if not price_text:
            # Fallback: get all text and search for price patterns
            body_text = await page.inner_text('body')
            import re
            # Look for JPY prices like ¥12,345 or 12,345円
            matches = re.findall(r'[¥￥]?\s*([\d,]{4,7})\s*(?:円|JPY)?', body_text)
            reasonable_prices = []
            for m in matches:
                val = int(m.replace(',', ''))
                if 3000 < val < 300000:
                    reasonable_prices.append(val)
            if reasonable_prices:
                price_text = f"{min(reasonable_prices):,}"

        if price_text:
            result["price"] = price_text
        else:
            # Take a screenshot for debugging
            screenshot_path = f"/home/user/claude-code-dev/screenshots/{hotel_id}.png"
            await page.screenshot(path=screenshot_path, full_page=False)
            result["error"] = f"Price not found. Screenshot saved to {screenshot_path}"

    except Exception as e:
        result["error"] = str(e)

    return result


async def main():
    import os
    os.makedirs("/home/user/claude-code-dev/screenshots", exist_ok=True)

    # Process one city at a time (from command line arg)
    if len(sys.argv) > 1:
        city_filter = sys.argv[1]
        cities = [h for h in HOTELS if h["city"] == city_filter]
    else:
        cities = HOTELS

    results = {}

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=['--no-sandbox', '--disable-dev-shm-usage']
        )

        context = await browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            locale="en-US",
        )

        page = await context.new_page()

        for city_data in cities:
            city = city_data["city"]
            checkin = city_data["checkin"]
            checkout = city_data["checkout"]
            results[city] = {
                "checkin": checkin,
                "checkout": checkout,
                "hotels": []
            }

            print(f"\n=== {city.upper()} ({checkin} ~ {checkout}) ===", flush=True)

            for hotel in city_data["hotels"]:
                print(f"  Querying: {hotel['name']}...", end="", flush=True)
                result = await scrape_hotel_price(
                    page, hotel["id"], hotel["name"], checkin, checkout
                )
                results[city]["hotels"].append(result)
                if result["price"]:
                    print(f" ¥{result['price']}", flush=True)
                else:
                    print(f" {result.get('error', 'No price found')}", flush=True)

        await browser.close()

    # Save results
    output_path = f"/home/user/claude-code-dev/hotel_prices.json"
    with open(output_path, "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\nResults saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
