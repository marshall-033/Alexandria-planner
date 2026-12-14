"""Phase 1: first launch through the real UI (intro, region, language, mode, form), admin 2FA enrollment.
Fictional people only."""
import json
import os
import re

from playwright.sync_api import sync_playwright

from common import C, LANG, OUT, PW, U, WORK, fresh_code

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True, args=[f"--lang={C['browser']}"], env={**os.environ, "LANGUAGE": C["browser"].replace("-", "_"), "LANG": C["browser"].replace("-", "_") + ".UTF-8"})
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, locale=C["browser"], timezone_id=C["tz"], color_scheme="light")
    # the logo splash on page load would cover every shot
    ctx.add_init_script("document.addEventListener('DOMContentLoaded', () => document.head.append(Object.assign(document.createElement('style'), {textContent: '.splash{display:none!important}'})))")
    pg = ctx.new_page()
    pg.goto(U); pg.wait_for_selector(".intro-start", timeout=15000); pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{OUT}/06-intro.png")
    pg.click(".intro-skip-link"); pg.wait_for_timeout(1500)
    # region: the wizard starts in English and suggests a region from the browser's time zone
    pg.locator("select").first.select_option(C["region"]); pg.wait_for_timeout(400)
    pg.screenshot(path=f"{OUT}/07-region.png")
    pg.click("button.primary.big"); pg.wait_for_timeout(900)
    pg.locator("select").first.select_option(LANG); pg.wait_for_timeout(700)
    pg.screenshot(path=f"{OUT}/08-language.png")
    pg.click("button.primary.big"); pg.wait_for_timeout(900)
    pg.screenshot(path=f"{OUT}/00-mode.png")
    pg.locator(".modecard.m-team").click(); pg.wait_for_timeout(900)
    ins = pg.locator("input:not([type=checkbox])")
    ins.nth(0).fill(C["dept"]); ins.nth(1).fill(C["boss"][0]); ins.nth(2).fill(C["boss"][1])
    pg.wait_for_timeout(400)
    pg.locator("input[type=password]").nth(0).fill(PW); pg.locator("input[type=password]").nth(1).fill(PW)
    pg.screenshot(path=f"{OUT}/01-setup.png")
    (WORK / "logins.json").write_text(json.dumps({"boss": ins.nth(3).input_value()}))
    pg.click("button.primary"); pg.wait_for_selector(".secret", state="attached", timeout=10000); pg.wait_for_timeout(800)
    pg.screenshot(path=f"{OUT}/02-totp-setup.png")
    (WORK / "totp.txt").write_text(re.sub(r"\s", "", pg.locator(".secret").first.text_content()))
    pg.locator("input").last.fill(fresh_code())
    pg.keyboard.press("Enter"); pg.wait_for_timeout(1500)
    pg.screenshot(path=f"{OUT}/03-empty-board.png")
    print("setup done", pg.url)
    b.close()
