"""Verify the additional interactions against the packaged pages in offline Chrome."""

import csv
import os
import shutil
import zipfile
from playwright.sync_api import sync_playwright
from build import BASE, DIST

PAGE = (DIST / "index.html").as_uri()
SIZES = [
    (320, 568),
    (365, 800),
    (366, 800),
    (375, 812),
    (390, 844),
    (440, 844),
    (441, 844),
    (680, 900),
    (681, 900),
    (768, 1024),
    (830, 960),
    (831, 960),
    (970, 768),
    (971, 768),
    (1024, 768),
    (1070, 768),
    (1071, 768),
    (1160, 768),
    (1161, 768),
    (1280, 720),
    (1281, 720),
    (1366, 768),
    (1440, 900),
    (1650, 960),
    (1920, 1080),
]


def inspect_layout(page):
    errors = []
    for width, height in SIZES:
        page.set_viewport_size(dict(width=width, height=height))
        page.evaluate("document.fonts.ready")
        for day in ["2026-08-03", "2026-01-05", "2026-10-12"]:
            result = page.evaluate(
                """day=>{
              changeDay(day)
              const box = el=>el.getBoundingClientRect()
              const hits = (a,b) => a.right>b.left+1 && a.left<b.right-1 && a.bottom>b.top+1 && a.top<b.bottom-1
              const bad = []
              for(const node of $$('html, .priority, .prio-list button, .heading, .stat, .stat-note, .date-box, .heading-tools, .donut-key button, .card, .segment')) {
                if(node.clientWidth && node.scrollWidth>node.clientWidth+1) bad.push(node.className||node.tagName)
              }
              const bounds = box($('.map-window'))
              const tools = $$('.map-tools .ib, .map-north,.attribution').map(box)
              for(const s of $$('.station span')) {
                const r = box(s)
                if(r.left<bounds.left || r.right>bounds.right || tools.some(t=>hits(t,r))) bad.push(s.innerText)
              }
              for (const s of $$('.stat')) {
                const art = $('.mini-lake,.sparkbars,.gauge,.held',s)
                const text = $('.stat-value',s)
                if(art && hits(box(art),box(text))) bad.push('value '+text.innerText)
                const names = $('.stat-sites',s)
                if(art && names && hits(box(art),box(names))) bad.push('names '+names.innerText)
              }
              if(innerWidth===390 && box($('.priority')).bottom > box($('.dock')).top) bad.push('fold')
              return bad
            }""",
                day,
            )
            if result:
                errors.append((width, day, result))
    print("layout", len(SIZES) * 3, errors)
    assert not errors


def compare_weekly(page):
    # Capture the rows passed to CSV in-memory. Also check a real download separately.
    count = page.evaluate("""()=>{
      const original = csv
      let exported = null, count = 0
      csv = (name,rows)=>{exported=rows}
      try {
        for (const day of D.weeks) {
          changeDay(day)
          const rows = D.rows.filter(r=>r.issue_at===day)
          for (const [idx,tile] of $$('.stat').entries()) {
            const k = ['official','fresh','high','rise'][idx]
            const held = idx>1 && rows.every(r=>r.defer)
            const matches = rows.filter(r=> k==='fresh' ? !r.defer : !!r[k])
            const value = $('.stat-value',tile).firstChild.nodeValue
            if(value!==(held?'—':String(matches.length))) throw Error(day+' '+k+' '+value)
          }
          for(const b of $$('.donut-key button')) {
            const group = Number(b.dataset.ring)
            if(+b.dataset.n!==rows.filter(r=>group===(r.defer?3:r.cells)).length) throw Error('ring '+day)
          }
          for (const [filter,,test] of filterSet) {
            S.filter=filter
            $('#summary-table').innerHTML=tableContents()
            const listed = $$('.records tr[data-hover]').map(tr=>tr.dataset.hover)
            const expected = rows.filter(test).map(r=>r.site_id).sort().join()
            if([...listed].sort().join()!==expected) throw Error(day+' '+filter+' rows')
            A.exportWeek()
            const actual=exported.slice(1)
            if(actual.map(row=>row[2]).join()!==listed.join() || actual.some(r=>r.length!==15 || r[0]!==day+' 00:00'))
              throw Error(day+' '+filter+' csv')
            if($('[data-act=exportWeek]').disabled!==!listed.length) throw Error('empty '+day)
            count++
          }
        }
      } finally {csv=original}
      return count
    }""")
    print("weekly filters", count)


def returns(page, width, height):
    page.set_viewport_size(dict(width=width, height=height))
    page.goto(PAGE + "#overview?week=2026-08-03")
    page.evaluate("document.fonts.ready")
    page.click(".stat[data-v=rise]")
    for sort in ["count", "score", "count"]:
        page.select_option("#sort", sort)
    assert page.locator(".station.matches").count() == 2
    assert page.locator(".priority .matches").count() == 2
    assert page.locator(".stat[aria-pressed=true]").count() == 1
    with page.expect_download() as job:
        page.click("[data-act=exportWeek]")
    downloaded = list(
        csv.reader(job.value.path().read_text(encoding="utf-8-sig").splitlines())
    )
    assert len(downloaded) == 3 and [r[2] for r in downloaded[1:]] == ["문의", "추동"]
    page.click("[data-act=showMap]")
    page.click(".map-results" if width <= 970 else "#scope [data-act=results]")
    page.click(".records button")
    before = page.evaluate("scrollY")
    page.click("[data-act=related][data-v=trend]")
    page.go_back()
    page.wait_for_selector(".records button")
    state = page.evaluate(
        "()=>[S.filter,S.sort,scrollY,document.activeElement.textContent.slice(0,2)]"
    )
    print(width, "return", before, state)
    assert state == ["rise", "count", before, "문의"]
    page.reload()
    page.evaluate("document.fonts.ready")
    assert page.evaluate("[S.filter,S.sort]") == ["rise", "count"]
    assert abs(page.evaluate("scrollY") - before) < 4, (
        width,
        page.evaluate("scrollY"),
        before,
    )
    page.click(".table-scope button")
    assert page.locator(".records tr[data-hover]").count() == 3
    page.click(".examples-btn")
    assert page.locator(".example-list button").count() == 8
    page.keyboard.press("Escape")
    page.wait_for_selector(".examples-btn:focus")
    page.click(".examples-btn")
    page.click('.example-list [data-v="문의2026-10-05"]')
    assert page.evaluate("S.day") == "2026-10-05"
    page.click("#layer [data-act=detailTab][data-v=why]")
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement.dataset.v") == "after"
    page.keyboard.press("Escape")
    page.wait_for_selector(".examples-btn:focus")
    page.click("#week")
    page.click('.month [data-v="2026-01-05"]')
    page.wait_for_selector("#week:focus")
    assert page.locator(".stat[data-v=defer]").count() == 2
    assert not page.locator(".mini-lake,.sparkbars").count()
    page.click(".stat[data-v=defer]")
    assert page.locator(".records tr[data-hover]").count() == 3
    page.click("[data-act=clearScope]")
    assert page.evaluate("S.filter==='all'")
    assert page.evaluate("!document.getAnimations().length")


def map_actions(page):
    page.goto(PAGE)
    page.evaluate("document.fonts.ready")
    page.click('.map-tools [data-v="1"]')
    el = page.locator(".map-window")

    def position():
        return page.locator(".basemap").first.evaluate(
            "el=>[el.style.width,el.style.left,el.style.top]"
        )

    before = position()
    bounds = el.bounding_box()
    x, y = bounds["x"] + 100, bounds["y"] + 110
    for interrupt in ["Escape", "pointercancel", "commit"]:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(x + 35, y + 25, steps=4)
        assert before != position()
        if interrupt == "Escape":
            page.keyboard.press("Escape")
        if interrupt == "pointercancel":
            el.dispatch_event("pointercancel", {"pointerId": 1})
        page.mouse.up()
        assert (before == position()) == (interrupt != "commit")
    moved = position()
    page.click("[data-act=mode][data-v=observed]")
    page.keyboard.press("ArrowLeft")
    assert page.evaluate("S.map==='official'") and position() == moved
    page.click("[data-act=expand]")
    page.click("dialog [data-act=mode][data-v=action]")
    page.keyboard.press("Escape")
    page.wait_for_selector("[data-act=expand]:focus")
    assert (
        page.locator("#main [data-act=mode][aria-pressed=true]").get_attribute("data-v")
        == "action"
    )
    assert position() == moved
    page.click('[data-act=zoom][data-v="0"]')
    page.locator(".map-window").focus()
    page.keyboard.press("+")
    assert position() == before
    page.keyboard.press("ArrowLeft")
    assert position() != before
    page.click(".rail [data-act=theme]")
    assert page.evaluate("document.documentElement.classList.contains('dark')")
    page.click(".rail [data-act=theme]")
    page.set_viewport_size(dict(width=390, height=844))
    page.tap(".mobile-bar [data-act=menu]")
    page.set_viewport_size(dict(width=971, height=768))
    page.wait_for_selector("#main:not([inert])")
    page.set_viewport_size(dict(width=390, height=844))
    page.tap(".examples-btn")
    page.tap(".example-list button")
    assert page.locator("#layer.case[open]").count() == 1
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    page.fill("#q", "ZZZ99999")
    assert page.locator("#results .empty").count() == 1
    page.keyboard.press("Escape")
    page.tap(".dock [data-v=overview]")
    page.tap(".stat[data-v=rise]")
    page.evaluate("""()=>{
      for(const sort of ['score','count','site','count']) {
        const input=$('#sort')
        input.value=sort
        input.dispatchEvent(new Event('change',{bubbles:true}))
      }
    }""")
    page.wait_for_timeout(800)
    assert page.evaluate("S.sort==='count'&& !document.getAnimations().length")
    print("pointer, keyboard, touch and interrupted sort OK")


def run():
    with zipfile.ZipFile(DIST / "AQUA-I-premium.zip") as z:
        assert set(z.namelist()) == {"index.html", "trial.html", "serve.py"}
        for name in z.namelist():
            assert z.read(name) == (DIST / name).read_bytes()
        assert z.read("trial.html") == (BASE / "trial.html").read_bytes()
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.getenv("AQUA_CHROME") or shutil.which("google-chrome"),
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        errors = []
        a = b.new_page(
            offline=True, has_touch=True, locale="ko-KR", reduced_motion="reduce"
        )
        a.set_default_timeout(4000)
        a.on("pageerror", lambda e: errors.append(str(e)))
        a.on("console", lambda e: errors.append(e.text) if e.type == "error" else None)
        a.on(
            "request",
            lambda r: errors.append(r.url[:90]) if r.url.startswith("http") else None,
        )
        a.goto(PAGE)
        print("Chrome", b.version)
        a.evaluate("document.fonts.ready")
        inspect_layout(a)
        compare_weekly(a)
        for size in [(1440, 900), (390, 844), (320, 568)]:
            returns(a, *size)
        a.set_viewport_size(dict(width=1440, height=900))
        a.emulate_media(reduced_motion="no-preference")
        map_actions(a)
        print("errors", errors)
        assert not errors
        b.close()


if __name__ == "__main__":
    run()
