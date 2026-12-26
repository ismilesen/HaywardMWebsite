#!/usr/bin/env python3
"""Read Mawaqit's rendered mobile schedule without embedding its widget."""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SOURCE_URL = (
    "https://mawaqit.net/en/m/"
    "masjid-as-salafi-hayward-94544-united-states"
    "?showNotification=0&showSearchButton=0&showFooter=0"
    "&showFlashMessage=0&view=mobile"
)
OUTPUT = Path(__file__).resolve().parents[1] / "data/prayer-times.json"
TZ = ZoneInfo("America/Los_Angeles")
ORDER = ("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")
DAILY_PRAYERS = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")


def normalize_clock(value):
    # Mawaqit splits the clock, A/P, and M across separate DOM elements.
    compact = re.sub(r"\s+", "", value or "").upper()
    if not re.fullmatch(r"(?:0?[1-9]|1[0-2]):[0-5]\d(?:AM|PM)", compact):
        raise ValueError(f"Invalid displayed time: {value!r}")
    return datetime.strptime(compact, "%I:%M%p").strftime("%I:%M %p").lstrip("0")


def build_payload(displayed, now):
    now = now.astimezone(TZ)
    source_date = datetime.strptime(displayed["date"].strip(), "%A, %b %d, %Y").date()
    if source_date != now.date():
        raise ValueError(f"Mawaqit is showing {source_date}, expected {now.date()} in Hayward.")

    rows = displayed["prayers"]
    names = [row["name"].strip() for row in rows]
    if len(names) != len(DAILY_PRAYERS) or set(names) != set(DAILY_PRAYERS):
        raise ValueError(f"Unexpected prayer layout: {names!r}")
    daily = {
        row["name"].strip(): {
            "adhan": normalize_clock(row["adhan"]),
            "iqamah": normalize_clock(row["iqamah"]),
        }
        for row in rows
    }
    daily["Sunrise"] = {"adhan": normalize_clock(displayed["sunrise"]), "iqamah": None}
    jummah = [
        {
            "label": "Jumu'ah" if index == 0 else f"Jumu'ah {index + 1}",
            "description": "Khutbah and prayer",
            "time": normalize_clock(value),
        }
        for index, value in enumerate(displayed.get("jummah", []))
    ]
    return {
        "source": {
            "name": "Mawaqit",
            "url": SOURCE_URL,
            "masjidId": "masjid-as-salafi-hayward-94544-united-states",
        },
        "date": now.strftime("%A, %B %d, %Y").replace(" 0", " "),
        "dateISO": now.date().isoformat(),
        "hijriDate": displayed.get("hijriDate", "").strip(),
        "timezone": str(TZ),
        "updatedAt": now.isoformat(timespec="seconds"),
        "prayers": {name: daily[name] for name in ORDER},
        "jummah": jummah,
    }


def read_displayed_schedule(page):
    page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=60000)
    # Read only the public rendered DOM. Wait for Mawaqit to populate every time.
    page.wait_for_function(
        """() => {
            const clocks = [
                ...document.querySelectorAll('.prayers > div .time, .prayers > div .wait'),
                document.querySelector('.chourouk .time')
            ];
            return clocks.length === 11 && clocks.every(el =>
                el && /^(?:0?[1-9]|1[0-2]):[0-5]\\d(?:AM|PM)$/i.test(
                    el.textContent.replace(/\\s+/g, '')
                )
            ) && document.querySelector('#gregorianDate')?.textContent.trim();
        }""",
        timeout=60000,
    )
    rows = page.locator(".prayers > div").all()
    return {
        "date": page.locator("#gregorianDate").inner_text(),
        "hijriDate": page.locator("#hijriDate").inner_text()
        if page.locator("#hijriDate").count() else "",
        "prayers": [
            {
                "name": row.locator(".name").inner_text(),
                "adhan": row.locator(".time").text_content(),
                "iqamah": row.locator(".wait").text_content(),
            }
            for row in rows
        ],
        "sunrise": page.locator(".chourouk .time").text_content(),
        "jummah": [
            clock.text_content()
            for clock in page.locator(".joumouaa .time").all()
            if clock.is_visible()
        ],
    }


def fetch_payload():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            context = browser.new_context(timezone_id=str(TZ), locale="en-US")
            displayed = read_displayed_schedule(context.new_page())
            return build_payload(displayed, datetime.now(TZ))
        finally:
            browser.close()


def write_payload(payload, output=OUTPUT):
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temporary.replace(output)


def main():
    try:
        payload = fetch_payload()
        write_payload(payload)
        print(f"Updated {OUTPUT.name} for {payload['dateISO']} using Mawaqit's mobile page.")
        return 0
    except Exception as error:
        print(f"Prayer schedule update failed: {error}", file=sys.stderr)
        print("The existing JSON schedule was preserved.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
