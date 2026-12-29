"""Functional, accessibility and responsive checks against the downloadable offline file."""

from playwright.sync_api import sync_playwright
import csv, shutil
from core import *

WEB = DIRS[9]
ADDRESS = (WEB / "index.html").as_uri()
PREVIEWS = WEB / "previews"
VIEWPORTS = [
    (320, 700),
    (360, 800),
    (390, 844),
    (430, 920),
    (768, 1024),
    (820, 1090),
    (980, 720),
    (1024, 768),
    (1280, 800),
    (1440, 960),
    (1920, 1080),
]


def run_browser(record=True):
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    checks = []
    log, requests = [], []

    def passed(name, condition=True):
        check(condition, name)
        checks.append(name)
        print("OK", name, flush=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            headless=True,
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        version = browser.version

        def start(width=1440, height=960, private_mode=False):
            c = browser.new_context(
                viewport=dict(width=width, height=height),
                accept_downloads=True,
                locale="ko-KR",
                timezone_id="Asia/Seoul",
                reduced_motion="reduce",
                offline=True,
                has_touch=width <= 430,
                is_mobile=width <= 430,
            )
            if private_mode:
                c.add_init_script(
                    """Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})"""
                )
            page = c.new_page()
            page.set_default_timeout(4000)
            page.on("pageerror", lambda e: log.append(str(e)[:180]))
            page.on("console", lambda m: log.append(m.text[:130]) if m.type == "error" else None)
            page.on("request", lambda r: requests.append(r.url[:70]) if r.url.startswith("http") else None)
            page.goto(ADDRESS)
            page.evaluate("document.fonts.ready")
            page.wait_for_function("document.querySelectorAll('.station').length===3")
            return page

        a = start()

        def click(sel):
            a.locator(sel).first.click()

        def download(selector):
            with a.expect_download() as x:
                click(selector)
            item = x.value
            check(not item.failure(), "다운로드 오류")
            return item.path().read_text(encoding="utf-8-sig")

        def text(sel="body"):
            return a.locator(sel).first.inner_text()

        def capture(name, full=False):
            if not record:
                return
            a.mouse.move(1, 1)
            a.screenshot(path=PREVIEWS / (name + ".png"), full_page=full, animations="disabled")

        passed(
            "offline_snapshot",
            a.evaluate(
                "()=>D.rows.length===147&&D.outcomes.length===147&&D.weeks.length===49&&Object.keys(D.explanations).length===147"
            ),
        )
        passed(
            "every_issue_and_outcome",
            a.evaluate("""() => D.rows.every(r=>{
          const d=truth[keyOf(r)]
          if(!d||r.target<=r.issue_at||r.cells_available_at>=r.issue_at||r.defer!==(r.cells_age_days>14))return false
          const f=issueDetail(r),o=outcome(r)
          if(r.defer&&(f.includes('bar-line')||!f.includes('예측 보류')))return false
          if(!r.defer&&!f.includes(num(r.cells_last)))return false
          if(d.target_cells==null&&!o.includes('정답 없음'))return false
          for(const [task,model] of Object.entries(D.explanations[keyOf(r)])){
            const sum=model.base+Object.values(model.parts).reduce((a,b)=>a+b,0)
            const goal={cells:r.band_high,up:r.rise_score,chla:r.chla,count:r.count}[task]
            if(Math.abs(sum-goal)>1e-6)return false
          }
          return true
        })"""),
        )
        passed(
            "runtime_actions",
            a.evaluate("""() => $$('[data-act]').every(b=>Object.hasOwn(A,b.dataset.act))"""),
        )
        passed(
            "initial_cards",
            a.locator(".stat-value").all_inner_texts()[0].startswith("1") and "2026.08.03" in text("#week"),
        )
        capture("overview", True)
        if record:
            dashboard_end = a.locator(".overview").bounding_box()
            a.screenshot(
                path=PREVIEWS / "first-screen.png",
                clip=dict(
                    x=0,
                    y=0,
                    width=1440,
                    height=min(960, int(dashboard_end["y"] + dashboard_end["height"] + 18)),
                ),
                animations="disabled",
            )
        a.locator(".station").first.hover()
        passed("linked_hover", a.locator(".prio-list .lit").count() == 1)
        click(".station")
        passed(
            "issue_only",
            "발행 당시 공개 기록" in text("dialog")
            and "4,044" not in text("dialog")
            and "2,861" in text("dialog"),
        )
        click('[data-v="why"]')
        passed("explanation", "0.937" in text(".score-formula") and a.locator(".impact-row").count() == 4)
        capture("explanation")
        for t in ["cells", "count", "chla", "up"]:
            click(f"[data-act=xai][data-v={t}]")
            check(a.locator(".impact-row").count() >= 3, "변수 설명 " + t)
        passed("all_shap_tabs")
        click('[data-v="after"]')
        passed("observed_result", "4,044" in text("dialog") and "18시간" in text("dialog"))
        click('[data-act=detailStep][data-v="1"]')
        passed("false_alarm_case", "상향 오탐" in text("dialog"))
        a.keyboard.press("Escape")
        for mode in ["official", "observed", "action"]:
            click(f".map-panel [data-v={mode}]")
            check(a.locator(".station").count() == 3, "표식 수")
        passed("all_map_modes")
        original = a.locator(".basemap").first.bounding_box()
        click('.map-tools [data-v="1"]')
        bigger = a.locator(".basemap").first.bounding_box()
        passed("zoom", bigger["width"] > original["width"])
        box = a.locator(".map-window").first.bounding_box()
        a.mouse.move(box["x"] + 110, box["y"] + 95)
        a.mouse.down()
        a.mouse.move(box["x"] + 170, box["y"] + 135, steps=5)
        a.mouse.up()
        passed("pan", a.locator(".basemap").first.bounding_box()["x"] > bigger["x"] + 40)
        click('[data-act=zoom][data-v="0"]')
        passed(
            "map_reset", abs(a.locator(".basemap").first.bounding_box()["width"] - original["width"]) < 1
        )
        click("[data-act=expand]")
        click('dialog [data-v="official"]')
        click('dialog .station[data-hover="회남"]')
        passed("expanded_map_to_detail", "회남 지점" in text("dialog"))
        click("[data-act=close]")
        click(".stats [data-v=rise]")
        passed("kpi_to_list", a.locator(".records tbody tr").count() == 2)
        click(".donut-key [data-v=band2]")
        passed(
            "band_filter", a.locator(".records tbody tr").count() == 1 and "회남" in text(".records tbody")
        )
        a.select_option("#filter", "all")
        a.select_option("#sort", "count")
        passed("sort_count", "회남" in text(".records tbody tr"))
        body = download("[data-act=exportWeek]")
        parsed = list(csv.reader(body.splitlines()))
        passed("week_csv", len(parsed) == 4 and all(len(r) == 12 for r in parsed) and "사후" not in body)
        a.select_option("#filter", "defer")
        passed("empty_filter", a.locator("[data-act=exportWeek]").is_disabled())
        click(".empty + .btn")
        click('[data-act=step][data-v="1"]')
        passed("forward_week", "08.10" in text("#week"))
        click('[data-act=step][data-v="-1"]')
        click("#week")
        passed("calendar_49", a.locator(".month button").count() == 49)
        click('[data-v="2026-01-05"]')
        passed("earliest_week", a.locator('[data-act=step][data-v="-1"]').is_disabled())
        click(".station")
        passed("abstain_when_stale", "예측 보류" in text("dialog") and "구간별 점수" not in text("dialog"))
        click("[data-v=why]")
        passed("abstain_explanation", "보류" in text("dialog") and a.locator(".impact-row").count() == 0)
        click("[data-v=after]")
        passed("missing_not_zero", "정답 없음" in text("dialog"))
        a.keyboard.press("Escape")
        click("#week")
        click('[data-v="2026-12-07"]')
        passed("last_week", a.locator('[data-act=step][data-v="1"]').is_disabled())
        a.keyboard.press("Control+k")
        a.fill("#q", "문의 2026-10-12")
        a.keyboard.press("Enter")
        click("[data-v=after]")
        passed("keyboard_search_miss", "상향 놓침" in text("dialog"))
        a.keyboard.press("Escape")
        click(".rail [data-act=find]")
        a.fill("#q", "3008G30")
        a.keyboard.press("ArrowDown")
        a.keyboard.press("ArrowUp")
        a.keyboard.press("Enter")
        passed("site_code_search", "회남 지점" in text("dialog"))
        click("[data-act=close]")
        click('.demo-line [data-v="문의2026-08-03"]')
        click("[data-act=related][data-v=trend]")
        for k in ["chla", "temp", "risk", "cells"]:
            a.select_option("#chart", k)
            check(a.locator(".point").count() > 0, "그래프 " + k)
        click("[data-act=span][data-v=all]")
        click('.chart-key [data-v="추동"]')
        a.locator("#plot").hover()
        passed("trends_tooltip", a.locator("#tip").is_visible() and "추동" in text("#tip"))
        a.select_option("#rowsMode", "signal")
        body = download("[data-act=exportTrend]")
        passed("trend_csv", "추동" in body and "회남" not in body)
        a.locator('.point[tabindex="0"]').first.focus()
        a.keyboard.press("ArrowDown")
        a.keyboard.press("Enter")
        passed("keyboard_chart_detail", a.locator("dialog").is_visible())
        a.keyboard.press("Escape")
        click(".point")
        passed("point_detail", a.locator("dialog").is_visible())
        a.keyboard.press("Escape")
        click("[data-act=theme]")
        a.reload()
        passed("dark_persist", a.evaluate("document.documentElement.classList.contains('dark')"))
        capture("trend-dark")
        click("[data-act=theme]")
        click("[data-act=fold]")
        passed("sidebar_collapse", a.locator(".rail").bounding_box()["width"] < 100)
        click("[data-act=fold]")
        click(".rail [data-v=validation]")
        passed(
            "event_review",
            "9.9%" in text(".compare-grid") and a.locator("[data-act=actualCase]").count() == 5,
        )
        capture("validation", True)
        for t in ["stage", "chla", "cells", "count", "up"]:
            click(f"[data-act=validationTab][data-v={t}]")
            check(a.locator(".verify-table tbody tr").count() == 3, "평가 열 " + t)
        passed("five_tasks")
        click("[data-act=research][data-v=models]")
        click("[data-act=showRank][data-v=all]")
        n = 0
        for task in ["stage", "up", "cells", "count", "chla"]:
            a.select_option("#checkTask", task)
            n += a.locator(".model-row").count()
            check(a.locator(".model-row.chosen").count() == 1, "선정 후보 수 불일치")
        passed("candidate_ranks", n == 167)
        click("[data-act=researchArea][data-v=stats]")
        click('[data-act=monthInfo][data-v="1"]')
        passed("coverage_and_rank", "0 / 57" in text("#month-info") and "0.455" in text("dialog"))
        click("[data-act=researchArea][data-v=workload]")
        passed("overlap_55", "55건" in text("#job-result"))
        a.uncheck("#policies [value=official]")
        passed("overlap_28", "28건" in text("#job-result") and "25건" in text("#job-result"))
        a.keyboard.press("Escape")
        passed("scores_csv", len(download("[data-act=exportScores]").splitlines()) == 19)
        click(".rail [data-v=write]")
        passed("unconfirmed_disabled", a.locator("#save-note").is_disabled())
        sample = '=1+2 <b>확인 필요</b> & "메모"'
        a.fill("#memo", sample)
        click("[data-act=draft]")
        a.reload()
        passed("draft_persist", sample in a.input_value("#draft") and a.input_value("#memo") == sample)
        click("[data-act=draft]")
        click("dialog [data-act=close]")
        passed("draft_overwrite_guard", sample in a.input_value("#draft"))
        a.check("#confirm")
        passed("incomplete_guard", a.locator("#save-note").is_disabled())
        for el in a.locator(".task-check").all():
            el.check()
        passed("editing_clears_consent", not a.locator("#confirm").is_checked())
        a.check("#confirm")
        click("#save-note")
        passed(
            "local_history",
            a.locator(".entry").count() == 1
            and sample in text(".entry")
            and not a.locator(".entry p b").count(),
        )
        a.reload()
        body = download("[data-act=exportNotes]")
        passed("history_csv_literal", "'" + "=1+2" in body)
        click(".entry")
        body = download("[data-act=entryDownload]")
        passed("history_txt", "검토 완료" in body and sample in body)
        a.keyboard.press("Escape")
        a.select_option("#historySite", "문의")
        passed("history_filter", a.locator(".entry").count() == 0)
        click("[data-act=resetHistory]")
        click(".rail [data-v=write]")
        click("#week")
        click('[data-v="2026-01-05"]')
        a.fill("#memo", "최근 시료를 확인할 때까지 보류")
        click("[data-act=draft]")
        a.check("#confirm")
        click("#save-note")
        passed("deferred_record", a.locator(".entry").count() == 2 and "보류" in text(".entry"))
        click(".rail [data-act=guide]")
        passed(
            "source_license",
            "OpenStreetMap" in text("dialog")
            and "SIL OPEN FONT LICENSE" in a.locator("dialog pre").text_content(),
        )
        a.keyboard.press("Escape")
        a.context.close()
        a = start(390, 844, True)
        a.locator(".mobile-bar [data-act=menu]").tap()
        a.locator(".rail [data-v=write]").tap()
        a.fill("#memo", "테스트")
        click("[data-act=draft]")
        passed(
            "storage_fallback",
            "이 탭" in text("#draft-status") and "테스트" in download("[data-act=draftDownload]"),
        )
        a.locator(".dock [data-v=overview]").tap()
        passed("mobile_dock", a.locator(".station").count() == 3)
        a.locator(".station").last.tap()
        passed("touch_detail", a.locator("dialog").is_visible())
        click("dialog [data-act=close]")
        a.context.close()
        return finish(browser, version, checks, log, requests, start, record)


def finish(browser, version, checks, log, requests, start, record):
    probes = []
    for width, height in VIEWPORTS:
        page = start(width, height)

        def inspect(name):
            dims = page.evaluate("""() => {
             const bad = Array.from(document.querySelectorAll('dialog[open],.card,.stat,.segment,.heading,.rail,.btn,.date-box'))
               .filter(el=>el.clientWidth&&el.scrollWidth>el.clientWidth+1).map(el=>el.className)
             return {excess:document.documentElement.scrollWidth-window.innerWidth, bad}
            }""")
            probes.append(dict(width=width, height=height, view=name, **dims))

        inspect("dashboard")
        if width == 390 and record:
            page.screenshot(path=PREVIEWS / "mobile.png", full_page=True, animations="disabled")
        page.locator(".station").first.click()
        inspect("site")
        for area in ["why", "after"]:
            page.locator(f"[data-act=detailTab][data-v={area}]").click()
            inspect(area)
        page.keyboard.press("Escape")
        page.locator("#week").click()
        inspect("calendar")
        page.keyboard.press("Escape")
        nav = ".dock" if width <= 970 else ".rail"
        for section in ["trend", "validation", "write", "history"]:
            page.locator(f"{nav} [data-v={section}]").click()
            inspect(section)
            if section == "validation":
                page.locator("[data-act=research][data-v=models]").click()
                for key in ["models", "stats", "workload"]:
                    page.locator(f"[data-act=researchArea][data-v={key}]").click()
                    inspect(key)
                page.keyboard.press("Escape")
        page.context.close()
        print("width", width, flush=True)
    browser.close()
    report = dict(
        chrome=version, checks=checks, offline=True, requests=requests, errors=log, layouts=probes
    )
    dump(CACHE / "browser_report.json", report)
    bad = [r for r in probes if r["excess"] > 0 or r["bad"]]
    check(not log, "스크립트 오류 " + str(log[:2]))
    check(not requests, "외부 요청 " + str(requests))
    check(not bad, "너비 초과 " + str(bad[:4]))
    return report


if __name__ == "__main__":
    import sys

    result = run_browser("--dry" not in sys.argv)
    print(len(result["checks"]), len(result["layouts"]))
