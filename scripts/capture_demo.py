"""Capture real ClaimTrace UI screenshots and a narrated-demo-ready browser recording.

Run against a local, fresh synthetic demo instance only.
"""
import argparse
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def capture(url: str, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000},
            device_scale_factor=1,
            record_video_dir=str(output / "recording"),
            record_video_size={"width": 1440, "height": 1000},
        )
        page = context.new_page()
        page.set_default_timeout(15000)
        video = page.video
        try:
            page.goto(url, wait_until="networkidle")
            expect(page.get_by_text("Synthetic demo accounts")).to_be_visible()
            page.screenshot(path=str(output / "01-sign-in.png"), full_page=True)
            page.wait_for_timeout(1800)
            page.get_by_label("Username").fill("reviewer")
            page.get_by_label("Password").fill("reviewer-demo")
            page.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.get_by_role("heading", name="Denial workbench")).to_be_visible()
            page.get_by_role("button").filter(has_text="CT-1042").click()
            page.get_by_role("button", name="Find evidence").click()
            expect(page.get_by_text("AUTH-01", exact=True)).to_be_visible()
            page.screenshot(path=str(output / "02-policy-evidence.png"), full_page=True)
            page.wait_for_timeout(3500)
            page.get_by_label("Disposition").select_option("accepted")
            note = "Synthetic demo: verified AUTH-01 evidence."
            page.get_by_label("Review note").fill(note)
            page.get_by_role("button", name="Save review").click()
            expect(page.get_by_text(note, exact=True).first).to_be_visible()
            page.screenshot(path=str(output / "03-review-history.png"), full_page=True)
            page.wait_for_timeout(3500)
            page.get_by_role("button").filter(has_text="CT-1045").click()
            page.get_by_role("button", name="Find evidence").click()
            expect(page.get_by_text("No matching policy in the corpus. Escalate for manual verification.")).to_be_visible()
            page.screenshot(path=str(output / "04-insufficient-evidence.png"), full_page=True)
            page.wait_for_timeout(3500)
            page.get_by_role("button", name="Search policies").click()
            page.get_by_label("Payer").select_option("Harbor")
            page.get_by_label("Policy terms").fill("timely filing")
            page.get_by_role("button", name="Search", exact=True).click()
            expect(page.get_by_text("TIME-05", exact=True)).to_be_visible()
            page.screenshot(path=str(output / "05-policy-search.png"), full_page=True)
            page.wait_for_timeout(3500)
        finally:
            context.close()
            if video:
                video.save_as(str(output / "claimtrace-demo.webm"))
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:3000")
    parser.add_argument("--output", type=Path, default=Path("demo-artifacts"))
    args = parser.parse_args()
    if args.url.rstrip("/") not in ("http://127.0.0.1:3000", "http://localhost:3000"):
        parser.error("Use a local synthetic demo at port 3000 only.")
    capture(args.url, args.output)
