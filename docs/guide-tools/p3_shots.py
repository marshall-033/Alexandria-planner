"""Phase 3: real screenshots for the user guide."""
import os
import datetime as dt
import sys

from playwright.sync_api import sync_playwright

from common import C, OUT, PW, U, fresh_code, logins, ui

only = set(sys.argv[3:])
NOW = dt.datetime.combine(dt.date.today(), dt.time(10, 40))
L = logins()


def new(b, theme="light", w=1440, h=900):
    ctx = b.new_context(viewport={"width": w, "height": h}, locale=C["browser"], timezone_id=C["tz"], color_scheme=theme, device_scale_factor=2 if w < 500 else 1)
    # the logo splash on page load would cover every shot
    ctx.add_init_script("document.addEventListener('DOMContentLoaded', () => document.head.append(Object.assign(document.createElement('style'), {textContent: '.splash{display:none!important}'})))")
    ctx.clock.install(time=NOW)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: print("pageerror", e))
    return ctx, pg


def login(pg, user, shots=False):
    pg.goto(U); pg.wait_for_timeout(900)
    pg.locator("input").nth(0).fill(L[user]); pg.locator("input[type=password]").fill(PW)
    if shots: pg.screenshot(path=f"{OUT}/04-login.png")
    pg.keyboard.press("Enter"); pg.wait_for_timeout(1000)
    if user == "boss":
        pg.locator("input").first.fill(fresh_code())
        if shots: pg.screenshot(path=f"{OUT}/05-totp.png")
        pg.keyboard.press("Enter")
    pg.wait_for_selector(".matrix", timeout=8000); pg.wait_for_timeout(900)


def shot(pg, name, full=False):
    pg.wait_for_timeout(700); pg.screenshot(path=f"{OUT}/{name}.png", full_page=full); print("shot", name)


def go(pg, path):
    pg.goto(U + path); pg.wait_for_timeout(1200)


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True, args=[f"--lang={C['browser']}"], env={**os.environ, "LANGUAGE": C["browser"].replace("-", "_"), "LANG": C["browser"].replace("-", "_") + ".UTF-8"})
    if not only or "boss" in only:
        ctx, pg = new(b)
        login(pg, "boss", shots=True)
        shot(pg, "10-board")
        pg.click("button.tr-start"); pg.wait_for_selector(".triage"); shot(pg, "17-triage")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        pg.get_by_text(C["main"]).first.click(); pg.wait_for_selector(".sheet .panel"); shot(pg, "12-sheet")
        pg.locator(".sheet").get_by_role("button", name=ui("action.resolve"), exact=True).first.click(); pg.wait_for_timeout(300)
        pg.locator(".sheet").get_by_role("button", name=ui("outcome.approved"), exact=True).first.click()
        pg.locator(".sheet textarea").last.fill(C["resolve"])
        pg.locator(".sheet .panel").evaluate("e => e.scrollTop = e.scrollHeight"); shot(pg, "13-resolve")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400); pg.keyboard.press("Escape")
        go(pg, "/"); pg.get_by_text(C["trip"]).first.click(); pg.wait_for_selector(".sheet .panel"); shot(pg, "14-sheet-question")
        go(pg, "/"); pg.click("button.create"); pg.wait_for_timeout(500)
        sel = pg.locator("select").first
        sel.select_option(label=[o for o in sel.locator("option").all_inner_texts() if C["iv"][0] in o][0])
        pg.get_by_placeholder(ui("compose.titlePh")).fill(C["ct"])
        pg.get_by_placeholder(ui("compose.bodyPh")).fill(C["cb"])
        pg.get_by_role("button", name=ui("compose.important"), exact=True).last.click()
        shot(pg, "15-compose")
        go(pg, "/"); pg.locator("header button, .brand button, button[aria-label]").first.click(); shot(pg, "16-feed")
        go(pg, "/archive"); shot(pg, "20-archive")
        go(pg, "/stats"); shot(pg, "21-stats")
        pg.set_viewport_size({"width": 1440, "height": 1010}); go(pg, "/profile"); shot(pg, "22-profile"); pg.set_viewport_size({"width": 1440, "height": 900})
        pg.locator("#p-away").scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0, -40)"); shot(pg, "23-profile-away")
        for path, n in [("/admin", "30-admin-users"), ("/admin/departments", "31-admin-departments"), ("/admin/logins", "32-admin-logins"), ("/admin/telegram", "33-admin-telegram"), ("/admin/updates", "34-admin-updates"), ("/admin/mode", "35-admin-mode")]:
            go(pg, path); shot(pg, n)
        # one-click update: the throwaway instance has no newer release, so the updates API is faked for these shots
        fake = {"enabled": True, "current": "0.3.0", "checked_at": NOW.isoformat() + "Z", "beta_update": None,
                "stable_update": {"version": "0.3.1", "url": "https://github.com/marshall-033/Alexandria-planner/releases", "published_at": NOW.isoformat() + "Z"},
                "updater": {"available": True, "state": "idle", "message": "", "finished_at": None, "version": None, "request_exists": False}}
        import json as _json
        pg.route("**/api/admin/updates", lambda r: r.fulfill(status=200, content_type="application/json", body=_json.dumps(fake)))
        go(pg, "/admin/updates"); shot(pg, "36-update-available")
        pg.get_by_role("button", name=ui("ch.updateNow"), exact=True).first.click(); shot(pg, "37-update-confirm")
        pg.unroute("**/api/admin/updates")
        ctx.close()
    if not only or "extras" in only:
        # checklist, repeat, template, focus, streak, themes (0.3)
        ctx, pg = new(b); login(pg, "boss")
        pg.evaluate("localStorage.removeItem('planner.focus')")
        pg.click("button.create"); pg.wait_for_selector(".sheet.narrow")
        pg.select_option("#c-to", "me"); pg.fill("#c-title", C["xt"])
        for x in C["xs"]:
            pg.fill("#c-step", x); pg.keyboard.press("Enter")
        pg.get_by_role("button", name=ui("compose.urgent"), exact=True).last.click()
        pg.get_by_role("button", name=ui("compose.important"), exact=True).last.click()
        pg.fill("#c-deadline", (NOW + dt.timedelta(days=3)).date().isoformat())
        shot(pg, "60-compose-checklist")
        pg.click("button[type=submit]"); pg.wait_for_selector(".sheet .check")
        pg.locator(".check li input").nth(0).check(); pg.wait_for_timeout(400); pg.locator(".check li input").nth(1).check(); pg.wait_for_timeout(500)
        shot(pg, "61-sheet-checklist")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        pg.click("button.create"); pg.wait_for_selector(".sheet.narrow")
        pg.select_option("#c-to", "me"); pg.fill("#c-title", C["rt"])
        for x in C["rs"]:
            pg.fill("#c-step", x); pg.keyboard.press("Enter")
        pg.select_option("#c-repeat", "weekly")
        days = pg.locator(".toggles.days .tgl")
        for i in range(7):
            on = days.nth(i).get_attribute("aria-pressed") == "true"
            if on != (i in (0, 3)):
                days.nth(i).click()
        pg.once("dialog", lambda d: d.accept(C["tpl"]))
        pg.get_by_role("button", name=ui("template.save"), exact=True).click(); pg.wait_for_selector(".notice")
        pg.locator(".sheet .panel").evaluate("e => e.scrollTop = e.scrollHeight")
        shot(pg, "62-compose-repeat")
        pg.click("button[type=submit]"); pg.wait_for_timeout(900)
        pg.set_viewport_size({"width": 1440, "height": 900}); go(pg, "/profile")
        pg.locator("#p-repeat").scroll_into_view_if_needed(); pg.evaluate("window.scrollBy(0, -40)"); shot(pg, "63-profile-repeats")
        go(pg, "/"); pg.locator(".p-q1 button.focus-btn").click(); pg.wait_for_selector(".focus")
        pg.get_by_role("button", name=ui("focus.start"), exact=True).click(); pg.clock.run_for(7 * 60_000 + 12_000); pg.wait_for_timeout(700)
        shot(pg, "64-focus")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        for th, n in (("emerald", "65-theme-emerald"), ("ember", "66-theme-ember")):
            pg.evaluate("t => fetch('api/profile',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({theme:t})})", th)
            go(pg, "/"); pg.wait_for_timeout(2800); shot(pg, n)
        pg.evaluate("localStorage.setItem('planner.sidebar','compact')"); go(pg, "/"); pg.mouse.move(900, 500); pg.wait_for_timeout(2800); shot(pg, "67-compact")
        pg.evaluate("localStorage.removeItem('planner.sidebar'); localStorage.removeItem('planner.focus')")
        pg.evaluate("fetch('api/profile',{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({theme:'light'})})")
        ctx.close()
    if not only or "v04" in only:
        # 0.4: Ctrl+K, weekly review, import, AI hint, integrations, directory sign-in, AI setup, region + holidays, backup
        ctx, pg = new(b); login(pg, "boss")
        pg.keyboard.press("Control+k"); pg.wait_for_selector(".palette")
        pg.keyboard.type(C["a"].split()[-1][:5]); pg.wait_for_timeout(1200); shot(pg, "70-palette")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        pg.click("button.rv-open"); pg.wait_for_selector(".triage"); shot(pg, "71-review")
        pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        csv = OUT.parent / "tasks.csv"
        csv.write_text("title,deadline,urgent,important\n" + "".join(f"{C[k]},{(NOW + dt.timedelta(days=d)).date().isoformat()},{u},yes\n"
                       for k, d, u in (("b", 6, "no"), ("g", 1, "yes"), ("j", 9, "no"))), encoding="utf-8")
        go(pg, "/profile"); pg.locator("#p-import").scroll_into_view_if_needed()
        pg.locator("section:has(#p-import) input[type=file]").set_input_files(str(csv)); pg.wait_for_selector(".imp-pre")
        pg.evaluate("document.querySelector('#p-import').closest('section').scrollIntoView({block: 'center'})"); shot(pg, "72-import")
        # AI hint: this throwaway instance has no model, so the two AI calls are answered here
        import json as _json

        def me_with_ai(route):
            r = route.fetch(); d = r.json(); d["ai"] = True
            route.fulfill(response=r, body=_json.dumps(d))
        pg.route("**/api/auth/me", me_with_ai)
        pg.route("**/api/ai/suggest", lambda r: r.fulfill(status=200, content_type="application/json", body=_json.dumps(
            {"quadrant": "do", "deadline": (NOW + dt.timedelta(days=1)).date().isoformat(), "reason": C["aiwhy"]})))
        go(pg, "/"); pg.click("button.create"); pg.wait_for_selector(".sheet.narrow")
        pg.select_option("#c-to", "me"); pg.fill("#c-title", C["ait"]); pg.fill("#c-body", C["aib"])
        pg.click("button.ai-btn"); pg.wait_for_selector(".ai-out"); shot(pg, "73-ai-hint")
        pg.unroute("**/api/auth/me"); pg.unroute("**/api/ai/suggest"); pg.keyboard.press("Escape"); pg.wait_for_timeout(400)
        for path, n in [("/admin/integrations", "74-admin-integrations"), ("/admin/ldap", "75-admin-ldap"), ("/admin/ai", "76-admin-ai"),
                        ("/admin/backup", "78-admin-backup")]:
            go(pg, path); shot(pg, n)
        go(pg, "/admin/mode"); pg.evaluate("window.scrollTo(0, document.body.scrollHeight)"); shot(pg, "77-admin-holidays")
        ctx.close()
    if not only or "dark" in only:
        ctx, pg = new(b, "dark"); login(pg, "boss"); shot(pg, "11-board-dark"); ctx.close()
    if not only or "ma" in only:
        ctx, pg = new(b); login(pg, "ma"); shot(pg, "40-employee-board")
        go(pg, "/sent"); shot(pg, "41-sent")
        pg.locator("textarea").first.fill(C["tripa"]); shot(pg, "43-answer")
        go(pg, "/"); pg.click("button.create"); pg.wait_for_timeout(500); pg.locator("select").first.click(); shot(pg, "42-compose-employee")
        ctx.close()
    if not only or "mobile" in only:
        ctx, pg = new(b, "light", 390, 844); login(pg, "boss"); shot(pg, "50-mobile-board")
        pg.get_by_text(C["main"]).first.click(); pg.wait_for_timeout(600); shot(pg, "51-mobile-sheet")
        ctx.close()
        ctx, pg = new(b, "light", 390, 844); login(pg, "ma"); go(pg, "/sent"); shot(pg, "52-mobile-sent"); ctx.close()
    b.close()
