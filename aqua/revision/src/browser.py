"""Functional, accessibility and responsive checks against the downloadable offline file."""

from playwright.sync_api import sync_playwright
import csv
import shutil
import os
from pathlib import Path
from core import check, dump

from paths import OUT, R

WEB = OUT[9]
CACHE = R / ".local"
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
            page.on(
                "console",
                lambda m: log.append(m.text[:130]) if m.type == "error" else None,
            )
            page.on(
                "request",
                lambda r: requests.append(r.url[:70])
                if r.url.startswith("http")
                else None,
            )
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
            a.screenshot(
                path=PREVIEWS / (name + ".png"), full_page=full, animations="disabled"
            )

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
            a.evaluate(
                """() => $$('[data-act]').every(b=>Object.hasOwn(A,b.dataset.act))"""
            ),
        )
        passed(
            "initial_cards",
            a.locator(".stat-value").all_inner_texts()[0].startswith("1")
            and "2026.08.03" in text("#week"),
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
                    height=min(
                        960, int(dashboard_end["y"] + dashboard_end["height"] + 18)
                    ),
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
        passed(
            "explanation",
            "0.937" in text(".score-formula") and a.locator(".impact-row").count() == 4,
        )
        capture("explanation")
        for t in ["cells", "count", "chla", "up"]:
            click(f"[data-act=xai][data-v={t}]")
            check(a.locator(".impact-row").count() >= 3, "변수 설명 " + t)
        passed("all_shap_tabs")
        click('[data-v="after"]')
        passed(
            "observed_result", "4,044" in text("dialog") and "18시간" in text("dialog")
        )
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
        passed(
            "pan", a.locator(".basemap").first.bounding_box()["x"] > bigger["x"] + 40
        )
        click('[data-act=zoom][data-v="0"]')
        passed(
            "map_reset",
            abs(a.locator(".basemap").first.bounding_box()["width"] - original["width"])
            < 1,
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
            "band_filter",
            a.locator(".records tbody tr").count() == 1
            and "회남" in text(".records tbody"),
        )
        a.select_option("#filter", "all")
        a.select_option("#sort", "count")
        passed("sort_count", "회남" in text(".records tbody tr"))
        body = download("[data-act=exportWeek]")
        parsed = list(csv.reader(body.splitlines()))
        passed(
            "week_csv",
            len(parsed) == 4
            and all(len(r) == 15 for r in parsed)
            and "사후" not in body,
        )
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
        passed(
            "abstain_when_stale",
            "예측 보류" in text("dialog") and "구간별 점수" not in text("dialog"),
        )
        click("[data-v=why]")
        passed(
            "abstain_explanation",
            "보류" in text("dialog") and a.locator(".impact-row").count() == 0,
        )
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
        passed(
            "trends_tooltip", a.locator("#tip").is_visible() and "추동" in text("#tip")
        )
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
        passed(
            "dark_persist",
            a.evaluate("document.documentElement.classList.contains('dark')"),
        )
        capture("trend-dark")
        click("[data-act=theme]")
        click("[data-act=fold]")
        passed("sidebar_collapse", a.locator(".rail").bounding_box()["width"] < 100)
        click("[data-act=fold]")
        click(".rail [data-v=validation]")
        passed(
            "event_review",
            "9.9%" in text(".compare-grid")
            and a.locator("[data-act=actualCase]").count() == 5,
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
        passed(
            "coverage_and_rank",
            "0 / 57" in text("#month-info") and "0.455" in text("dialog"),
        )
        click("[data-act=researchArea][data-v=workload]")
        passed("overlap_55", "55건" in text("#job-result"))
        a.uncheck("#policies [value=official]")
        passed(
            "overlap_28",
            "28건" in text("#job-result") and "25건" in text("#job-result"),
        )
        a.keyboard.press("Escape")
        passed(
            "scores_csv", len(download("[data-act=exportScores]").splitlines()) == 19
        )
        click(".rail [data-v=write]")
        passed("unconfirmed_disabled", a.locator("#save-note").is_disabled())
        sample = '=1+2 <b>확인 필요</b> & "메모"'
        a.fill("#memo", sample)
        click("[data-act=draft]")
        a.reload()
        passed(
            "draft_persist",
            sample in a.input_value("#draft") and a.input_value("#memo") == sample,
        )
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
        passed(
            "deferred_record",
            a.locator(".entry").count() == 2 and "보류" in text(".entry"),
        )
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
            "이 탭" in text("#draft-status")
            and "테스트" in download("[data-act=draftDownload]"),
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
            page.screenshot(
                path=PREVIEWS / "mobile.png", full_page=True, animations="disabled"
            )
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
        chrome=version,
        checks=checks,
        offline=True,
        requests=requests,
        errors=log,
        layouts=probes,
    )
    dump(CACHE / "browser_report.json", report)
    bad = [r for r in probes if r["excess"] > 0 or r["bad"]]
    check(not log, "스크립트 오류 " + str(log[:2]))
    check(not requests, "외부 요청 " + str(requests))
    check(not bad, "너비 초과 " + str(bad[:4]))
    return report


def trial_checks(page, width, group, record):
    import json

    def act(sel):
        page.locator(sel).first.click()

    # Keep the two screenshot fixtures stable. This override is only in these test pages.
    if record:
        seed = 1 if group == 1 else 5
        page.add_init_script(
            "(()=>{let x="
            + str(seed)
            + ";Math.random=()=>((x=(Math.imul(1664525,x)+1013904223)>>>0)/4294967296)})()"
        )
    page.goto((WEB / "trial.html").as_uri())
    page.evaluate("document.fonts.ready")
    cases = json.loads(page.locator("#cases").text_content())
    allowed = {"state_asof", "cells_last", "cells_age_days", "defer", "rise", "simple"}
    check(
        len(cases) == 8
        and all(len(c) == 3 and all(set(r) == allowed for r in c) for c in cases),
        "가림 인터페이스 열 제한",
    )
    html = (WEB / "trial.html").read_text()
    check(
        not any(
            t in html
            for t in [
                "state_t7",
                "target_cells",
                "notice_hours",
                "2026-08-03",
                "문의",
                "추동",
                "회남",
                "상향 오탐",
                "상향 적중",
            ]
        ),
        "정답·지점 이름 유출",
    )
    check(page.locator("#start").is_disabled(), "동의 없이 시작")
    page.locator("#agree").check()
    page.select_option("#group", str(group))
    act("#start")
    for j in range(8):
        check(
            page.locator(".official:visible").count() == 0
            and page.locator("#answers").is_hidden(),
            "대조 전 응답",
        )
        act("#reveal")
        check(page.locator(".official:visible").count() == 3, "공식 상태 확인")
        if j == 0 and record:
            page.screenshot(
                path=PREVIEWS / ("trial-" + str(width) + ".png"),
                full_page=True,
                animations="disabled",
            )
        check(
            page.evaluate("document.documentElement.scrollWidth<=window.innerWidth"),
            "가림 화면 폭",
        )
        gap = page.locator(".flag.gap").count() == 3
        choice = "defer" if gap else "0"
        page.locator(f'[name=pick][value="{choice}"]').check()
        meaning = "review" if group == 1 else "state"
        page.locator(f"[name=meaning][value={meaning}]").check()
        answer = "safe" if gap and group == 2 else "verify" if gap else "usable"
        page.locator(f"[name=gap][value={answer}]").check()
        act("[type=submit]")
    with page.expect_download() as fs:
        act("#download")
    data = json.loads(fs.value.path().read_text())
    check(data["group"] == group and len(data["results"]) == 8, "응답 내보내기")
    check(
        all(
            row["choice"]
            == ("defer" if cases[row["case_index"]][0]["defer"] else row["order"][0])
            for row in data["results"]
        ),
        "무작위 지점 매칭",
    )
    return data


def extended(record=True):
    import runpy
    from core import load
    from website import trial_rows, payload

    errors, requests, tests, layouts = [], [], [], []

    def ok(label, cond):
        check(cond, label)
        tests.append(label)

    def on_load(page):
        page.set_default_timeout(5000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "request",
            lambda r: requests.append(r.url[:60]) if r.url.startswith("http") else None,
        )
        page.goto(ADDRESS)
        page.evaluate("document.fonts.ready")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            headless=True,
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(
            viewport={"width": 1440, "height": 990},
            locale="ko-KR",
            offline=True,
            reduced_motion="reduce",
        )
        on_load(page)

        def click(s):
            page.locator(s).first.click()

        def body(s="body"):
            return page.locator(s).first.inner_text()

        def capture(s):
            if record:
                page.mouse.move(1, 1)
                page.screenshot(path=PREVIEWS / (s + ".png"), animations="disabled")

        selected = page.evaluate("""()=>D.rows.map(r=>[keyOf(r),r.simple,r.rank,r.tied,r.disagree,
          r.defer?true:issueDetail(r).includes(ruleText(r)),outcome(r).includes('발령문에서만 확인한 시료')])""")
        raw, _ = payload()
        expected = [
            [
                r["site_id"] + r["issue_at"],
                r["simple"],
                r["rank"],
                r["tied"],
                r["disagree"],
                True,
            ]
            for r in raw["rows"]
        ]
        ok(
            "147개 입력·단순 규칙·공동 순위·출력 차이",
            len(selected) == 147 and [r[:-1] for r in selected] == expected,
        )
        ok(
            "키보드로 접근하는 지도 영역과 이름",
            page.get_by_role("region", name="대청호 지도").count() == 1
            and page.locator(".map-window").get_attribute("tabindex") == "0",
        )
        ok("발령문 전용 표식 두 건", sum(r[-1] for r in selected) == 2)
        ok("참가자용 자료 분리", len(trial_rows(raw)) == 8)
        ok(
            "전체 주 공동순위 재계산",
            page.evaluate("""()=>D.rows.every(r=>{
             const g=weekRows(r.issue_at);const score=x=>(x.defer?6:x.rise&&x.high?0:x.rise?1:x.high?2:x.official?3:4)*10-(x.defer?x.state_asof:x.rise_score)
             return 1+g.filter(x=>score(x)<score(r)).length===r.rank && (g.filter(x=>score(x)===score(r)).length>1)===r.tied
        })"""),
        )
        page.evaluate("changeDay('2026-10-12')")
        ok(
            "10월 공동 1위",
            body(".priority").count("공동 1위") >= 3
            and page.locator(".ordinal.joint").count() == 3,
        )
        capture("tie")
        click("[data-act=rankMode][data-v=rule]")
        ok("단순 규칙으로 전환", body(".priority").count("신호 없음") == 3)
        click(".priority .prio-list button")
        ok(
            "사후 결과 기본 숨김",
            "41,395" not in body("dialog") and "공동 1위" in body("dialog"),
        )
        click("[data-v=after]")
        ok(
            "공동 순위 미탐과 등록일",
            "10월 14일" in body("dialog")
            and "놓쳤습니다" in body("dialog")
            and body("dialog").count("상향 놓침") >= 2,
        )
        capture("october")
        page.keyboard.press("Escape")
        for key, phrase in [
            ("문의2026-10-05", "41,395"),
            ("문의2026-09-28", "17,576"),
            ("문의2026-08-10", "8주 연속"),
            ("추동2026-08-10", "6주 연속"),
            ("추동2026-08-17", "6,690"),
            ("회남2026-07-06", "54,178"),
            ("회남2026-11-09", "126세포"),
            ("추동2026-01-05", "실제 미채수"),
        ]:
            page.evaluate("key=>detail(key,'after')", key)
            ok(key, phrase in body("dialog"))
            page.keyboard.press("Escape")
        page.evaluate("detail('문의2026-08-10')")
        ok(
            "분류 회귀 충돌",
            "분류와 회귀의 결과" in body("dialog")
            and "상향 신호 비교" in body("dialog"),
        )
        capture("discordance")
        page.keyboard.press("Escape")
        page.evaluate("go('validation')")
        ok(
            "오탐률 상향 분모",
            all(t in body(".denoms") for t in ["9.9%", "25.5%", "142", "55", "1/55"]),
        )
        click(".denom-more summary")
        ok(
            "상향 가능과 관심",
            all(x in body(".denom-more") for x in ["14/38", "14/24", "1/24", "0/87"]),
        )
        with page.expect_download() as item:
            click("[data-act=exportScope]")
        text = item.value.path().read_text(encoding="utf-8-sig")
        ok("평가 분모 CSV", "25.5%" in text and "단순 규칙" in text and "전체" in text)
        click("[data-act=validationTab][data-v=cells]")
        ok(
            "고농도 오탐 분모",
            all(x in body(".denoms") for x in ["11.8%", "17.1%", "3/35", "51", "35"]),
        )
        click('[data-act=slots][data-v="2"]')
        ok("고농도 2곳", "14 / 16건" in body("#capacity"))
        page.locator("#capacity").scroll_into_view_if_needed()
        capture("budget")
        click("[data-act=goal][data-v=up]")
        ok("상향 2곳", "4~5 / 5건" in body("#capacity"))
        click('[data-act=slots][data-v="1"]')
        ok("상향 1곳", "3~4 / 5건" in body("#capacity"))
        click("[data-act=reviewJobs]")
        page.uncheck("#policies [value=rise]")
        page.uncheck("#policies [value=high]")
        page.check("#policies [value=simple]")
        ok("공식과 규칙 55건", "55건" in body("#job-result"))
        page.check("#policies [value=defer]")
        ok("보류를 포함한 133건", "133건" in body("#job-result"))
        page.keyboard.press("Escape")
        page.context.close()
        responses = []
        for width, group in [(1440, 1), (390, 2)]:
            p = browser.new_page(
                viewport={"width": width, "height": 900},
                locale="ko-KR",
                offline=True,
                reduced_motion="reduce",
                has_touch=width == 390,
                is_mobile=width == 390,
            )
            on_load(p)
            responses.append(trial_checks(p, width, group, record))
            p.context.close()
        summary = runpy.run_path(str(WEB / "score_trial.py"))["summarize"]
        keys = load(WEB / "private/trial_key.json")
        metrics = summary(responses, keys)
        ok(
            "모의 시연 두 순서 16응답·정답 분리",
            all(
                group["n"] == 8
                and group["interpret_error"] == 4
                and group["gap_error"] == 1
                and len(group["cases"]) == 8
                for group in metrics["groups"].values()
            ),
        )
        try:
            summary([responses[0]] * 2, keys)
        except ValueError:
            tests.append("중복 익명 기록 거부")
        else:
            raise ValueError("중복 제출")
        from copy import deepcopy

        for idea in ["version", "time", "unexpected", "case", "allocation", "choice"]:
            invalid = deepcopy(responses[0])
            row = invalid["results"][0]
            if idea == "version":
                invalid["version"] = 1
            elif idea == "time":
                row["total_ms"] = -1
            elif idea == "unexpected":
                row["unknown"] = "unsupported"
            elif idea == "case":
                row["case_index"] = invalid["results"][1]["case_index"]
            elif idea == "allocation":
                row["method"] = "rise" if row["method"] == "simple" else "simple"
            elif idea == "choice":
                row["choice"] = False
            try:
                summary([invalid], keys)
            except ValueError:
                tests.append("잘못된 응답 거부 " + idea)
            else:
                raise ValueError(idea)
        lost = deepcopy(responses[0])
        for row in lost["results"]:
            row["tab_hidden"] = True
        single = summary([lost], keys)
        ok(
            "탭 이탈과 배정 균형",
            metrics["fully_counterbalanced"]
            and not single["fully_counterbalanced"]
            and all(
                r["timed"] == 0 and r["choice_median_seconds"] is None
                for r in single["groups"].values()
            ),
        )
        for width, height in VIEWPORTS:
            p = browser.new_page(
                viewport={"width": width, "height": height},
                locale="ko-KR",
                offline=True,
                reduced_motion="reduce",
            )
            on_load(p)
            for name, expr in [
                ("tie", "changeDay('2026-10-12')"),
                ("rule", "A.rankMode('rule')"),
                ("conflict", "detail('문의2026-08-10')"),
                (
                    "validation",
                    "go('validation');document.querySelector('.denom-more').open=true",
                ),
                ("budget", "A.slots('2');A.goal('cells')"),
                ("dark", "document.documentElement.classList.add('dark')"),
            ]:
                p.evaluate("()=>{" + expr + "}")
                bad = p.evaluate(
                    """()=>Array.from(document.querySelectorAll('html,.priority,.decision,.denoms,.review-summary,dialog[open],.rank-note,.signal-pair,.capacity-bars')).filter(t=>t.scrollWidth>t.clientWidth+1).map(t=>t.className||t.nodeName)"""
                )
                layouts.append(dict(width=width, view=name, issues=bad))
            p.goto((WEB / "trial.html").as_uri())
            p.evaluate("document.fonts.ready")
            p.check("#agree")
            p.click("#start")
            p.click("#reveal")
            bad = p.evaluate(
                """()=>Array.from(document.querySelectorAll('html,main,.site,fieldset,label')).filter(t=>t.scrollWidth>t.clientWidth+1).map(t=>t.className||t.nodeName)"""
            )
            layouts.append(dict(width=width, view="trial", issues=bad))
            p.context.close()
        browser.close()
    report = dict(
        checks=tests,
        layouts=layouts,
        errors=errors,
        requests=requests,
        simulations=16,
        real_responses=0,
    )
    dump(CACHE / "extended.json", report)
    check(
        not errors and not requests and not any(r["issues"] for r in layouts),
        "추가 화면 오류",
    )
    return report


AXE = Path(
    os.environ.get(
        "AQUA_AXE_SCRIPT", R.parent / ".local/assets/node_modules/axe-core/axe.min.js"
    )
)


def inspect_web():
    check(AXE.is_file(), "로컬 접근성 검사 라이브러리 경로")
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            headless=True,
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        for w, h in [(1440, 960), (390, 844)]:
            a = browser.new_page(
                viewport=dict(width=w, height=h),
                locale="ko-KR",
                offline=True,
                reduced_motion="reduce",
            )
            a.goto((WEB / "index.html").as_uri())
            a.evaluate("document.fonts.ready")
            a.evaluate(AXE.read_text())
            nav = ".dock" if w <= 430 else ".rail nav"

            def run(label):
                result = a.evaluate("""async()=>{const r=await axe.run(document,{
                  runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});
                  return {version:axe.version,passes:r.passes.length,review:r.incomplete.length,review_rules:r.incomplete.map(t=>t.id),
                      violations:r.violations.map(v=>({key:v.id,impact:v.impact,
                      nodes:v.nodes.map(n=>[n.target,n.failureSummary])}))}}""")
                results.append(dict(screen=label, width=w, **result))

            run("overview")
            a.locator(".station").first.click()
            for tab in ["issue", "why", "after"]:
                a.locator(f"dialog [data-v={tab}]").click()
                run(tab)
            a.keyboard.press("Escape")
            a.keyboard.press("Control+k")
            run("search")
            a.keyboard.press("Escape")
            for page in ["trend", "validation", "write", "history", "overview"]:
                a.locator(f"{nav} [data-v={page}]").click()
                if page != "overview":
                    run(page)
                if page == "validation":
                    for key in ["models", "stats", "workload"]:
                        a.locator(f"[data-act=research][data-v={key}]").click()
                        run(key)
                        a.keyboard.press("Escape")
            if w == 390:
                a.locator(".mobile-bar [data-act=menu]").click()
            a.locator(".rail [data-act=theme]").click()
            if w == 390:
                a.locator(".rail [data-act=menu]").click()
            run("dark")
            a.evaluate("changeDay('2026-10-12')")
            run("shared_rank")
            a.evaluate("detail('문의2026-08-10')")
            run("divergent")
            a.keyboard.press("Escape")
            a.evaluate(
                "go('validation');document.querySelector('.denom-more').open=true"
            )
            run("population")
            a.locator("[data-act=validationTab][data-v=cells]").click()
            a.locator('[data-act=slots][data-v="2"]').click()
            run("capacity")
            for task in ["stage", "count", "chla"]:
                a.locator(f"[data-act=validationTab][data-v={task}]").click()
                run(task)
            a.goto((WEB / "trial.html").as_uri())
            a.evaluate("document.fonts.ready")
            a.evaluate(AXE.read_text())
            run("consent")
            a.check("#agree")
            a.click("#start")
            run("trial")
            a.click("#reveal")
            run("choices")
            a.context.close()
        browser.close()
    dump(CACHE / "accessibility.json", results)
    failures = [
        (v["screen"], v["width"], t["key"]) for v in results for t in v["violations"]
    ]
    check(not failures, "접근성 재검토 " + str(failures))
    return results


if __name__ == "__main__":
    import sys

    for test in [run_browser, extended]:
        result = test("--dry" not in sys.argv)
        print(len(result["checks"]), len(result["layouts"]))
    print("accessibility", len(inspect_web()))
