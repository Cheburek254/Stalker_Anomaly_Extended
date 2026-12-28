"""Optional offline UI check for the generated report. No game process involved."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="msedge",headless=True)
    page=browser.new_page(viewport={"width":1300,"height":920},offline=True)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto((ROOT/'build/economy.html').as_uri())
    assert not errors,errors
    assert page.locator('#origins tr').count()==12
    page.screenshot(path=ROOT/'build/guide-desktop.png')
    for i in range(12):
        page.locator('#origins button').nth(i).click()
        assert page.locator('#origins button').nth(i).inner_text().lower() in page.locator('#story').inner_text().lower()
    before=page.locator('#story strong').inner_text()
    page.select_option('#pace','6')
    assert before!=page.locator('#story strong').inner_text()
    page.locator('nav button').nth(1).click()
    assert page.locator('#shop option').count()==66
    page.fill('#query','бинт')
    assert page.locator('#goods tr').count()==1
    assert page.locator('#events tr').count()==7
    page.select_option('#shop','0')
    page.fill('#query','')
    assert page.locator('#goods tr').count()>0
    page.set_viewport_size({"width":390,"height":844})
    for i in (1,2,0):
        page.locator('nav button').nth(i).click()
        assert page.evaluate('document.body.scrollWidth <= window.innerWidth')
    assert not errors,errors
    browser.close()
    print("HTML controls OK")
