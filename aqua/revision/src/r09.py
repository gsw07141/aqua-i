"""Deliver a reproducible, local-only review package. The trial never embeds answers."""

from collections import Counter
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import os
import runpy
import shutil
import tempfile
import threading
import zipfile

from playwright.sync_api import sync_playwright

from core import check, dump, write, sha
from paths import P, R
from website import build
from browser import run_browser, extended, inspect_web, VIEWPORTS
from presentation import brief, PDF

GUIDE = """AQUA-I 대청호 주간 점검 시제품
2026년 12월 29일 보완판

압축을 먼저 푼 뒤 index.html을 Chrome 또는 Edge에서 여세요.
대시보드와 지도는 인터넷 연결 없이 동작합니다. 기관 원문 링크는 인터넷이 필요합니다.
날짜 선택이나 사례 재생으로 다른 주를 열고 지점에서 발행 당시, 예측 근거, 사후 결과 탭을 번갈아 확인하세요.
AQUA-I-review.pdf 마지막 쪽에 발표 순서가 있습니다.

비교 시연에 참여할 분에게는 trial.html 한 파일만 별도로 전달하세요.
본 묶음의 대시보드와 PDF에는 실제 결과가 표시되므로 처음부터 함께 보여 주지 마세요.
동의한 뒤 여덟 사례를 마치면 참가자가 자신의 익명 응답을 내려받을 수 있습니다.
응답을 온라인으로 보내는 기능은 없습니다. 진행자 채점기와 정답은 이 묶음에서 제외했습니다.

점검표는 사용 중인 브라우저에만 저장됩니다. 개인정보를 입력하지 마세요.
브라우저에서 파일 저장을 제한하면 내려받기를 이용해 기록을 보존하세요.
선택 사항으로 Python 3이 있는 경우 이 폴더에서 python3 serve.py 를 실행하고
http://127.0.0.1:8195/ 를 열 수 있습니다. 종료할 때 Ctrl+C를 누르세요.

과거 공개자료로 시연하는 연구용 도구입니다. 실시간 경보와 외부 통보는 제공하지 않습니다.
공식 발령문을 먼저 확인하세요. 담당자의 실제 준비 시간과 점검 효과는 확인되지 않았습니다.
지도와 글꼴, 아이콘의 출처와 사용 조건은 대시보드의 판정 기준 및 출처에서 읽을 수 있습니다.
"""


def local_checks(root):
    server = ThreadingHTTPServer(
        ("127.0.0.1", 0), runpy.run_path(str(root / "serve.py"))["Demo"]
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    count = 0
    try:
        routes = {
            "/": "index.html",
            "/index.html": "index.html",
            "/trial.html": "trial.html",
            "/trial.html?trial=1": "trial.html",
        }
        for method in ["GET", "HEAD"]:
            for route in [
                *routes,
                "/src/trial.html",
                "/private/trial_key.json",
                "/serve.py",
                "/score_trial.py",
                "/gate.json",
                "/AQUA-I-review.pdf",
            ]:
                c = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                c.request(method, route)
                result = c.getresponse()
                body = result.read()
                check(
                    result.status == (200 if route in routes else 404), "서버 공개 범위"
                )
                if route in routes:
                    check(
                        result.getheader("Cache-Control") == "no-store"
                        and result.getheader("X-Frame-Options") == "DENY",
                        "응답 설정",
                    )
                    check(
                        body
                        == (
                            (root / routes[route]).read_bytes()
                            if method == "GET"
                            else b""
                        ),
                        "로컬 응답 대조",
                    )
                c.close()
                count += 1
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    return count


def inspect_extracted(root):
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get("AQUA_CHROME")
            or shutil.which("google-chrome")
            or shutil.which("chromium"),
            args=["--disable-gpu", "--disable-dev-shm-usage"],
        )
        c = b.new_context(
            viewport=dict(width=1280, height=800),
            offline=True,
            locale="ko-KR",
            reduced_motion="reduce",
        )
        requests = []
        errors = []
        c.on(
            "request",
            lambda r: requests.append(r.url) if r.url.startswith("http") else None,
        )
        c.on(
            "page",
            lambda page: page.on("pageerror", lambda e: errors.append(str(e)[:80])),
        )
        a = c.new_page()
        a.set_default_timeout(5000)
        a.goto((root / "index.html").as_uri())
        a.evaluate("document.fonts.ready")
        check(a.locator(".station").count() == 3, "압축 시연")
        with a.expect_popup() as pop:
            a.locator(".demo-line a").click()
        u = pop.value
        u.wait_for_load_state()
        check(
            u.url == (root / "trial.html").as_uri()
            and u.locator("#start").is_disabled(),
            "시연 이동",
        )
        u.check("#agree")
        u.click("#start")
        check(
            u.locator(".site").count() == 3 and u.locator("#answers").is_hidden(),
            "가림 시연 전환",
        )
        u.click("#reveal")
        check(
            u.locator(".official:visible").count() == 3
            and u.locator("#answers").is_visible(),
            "원문 대조",
        )
        u.close()
        a.locator(".rail [data-v=validation]").click()
        check("25.5%" in a.locator(".denoms").inner_text(), "압축 검증표")
        b.close()
        check(not requests and not errors, "압축 파일 실행")
    return True


def deliver(out):
    path = out / "AQUA-I-review.zip"
    entries = ["index.html", "trial.html", PDF.name, "serve.py"]
    note = "시연방법.txt"
    with zipfile.ZipFile(
        path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=8
    ) as z:
        for name in entries:
            z.write(out / name, arcname=name)
        z.writestr(note, GUIDE.encode("utf-8-sig"))
    with (
        tempfile.TemporaryDirectory(dir=R / ".local") as tmp,
        zipfile.ZipFile(path) as z,
    ):
        check(
            z.namelist() == entries + [note] and z.testzip() is None, "묶음 파일 목록"
        )
        z.extractall(tmp)
        root = Path(tmp)
        check(
            all(sha(out / name) == sha(root / name) for name in entries),
            "압축 전후 지문",
        )
        check((root / note).read_text(encoding="utf-8-sig") == GUIDE, "시연 안내")
        http = local_checks(root)
        opened = inspect_extracted(root)
    return dict(
        members=entries + [note],
        http_tests=http,
        opened_offline=opened,
        bytes=path.stat().st_size,
        sha256=sha(path),
    )


def run(out):
    d = build()
    check(
        len(d["rows"]) == len(d["outcomes"]) == 147
        and sum(not r["defer"] for r in d["rows"]) == 60,
        "시연 모집단",
    )
    original = run_browser(True)
    extra = extended(True)
    wcag = inspect_web()
    review = Counter(k for r in wcag for k in r["review_rules"])
    total = len(original["checks"]) + len(extra["checks"])
    layouts = len(original["layouts"]) + len(extra["layouts"])
    check(
        len(original["checks"]) == 56
        and len(extra["checks"]) >= 36
        and layouts == len(VIEWPORTS) * 19
        and len(wcag) == 46,
        "화면 검사 범위",
    )
    results = dict(
        chrome=original["chrome"],
        functional=total,
        layouts=layouts,
        viewport_count=len(VIEWPORTS),
        offline=True,
        standard=original,
        additions=extra,
        accessibility=dict(
            version=wcag[0]["version"],
            tags=["wcag2a", "wcag2aa", "wcag21aa"],
            states=len(wcag),
            violations=sum(len(r["violations"]) for r in wcag),
            incomplete_rule_screen_pairs=dict(review),
            screens=wcag,
        ),
    )
    dump(out / "browser_test.json", results)
    pdf = brief()
    delivery = deliver(out)
    dump(
        out / "build.json",
        dict(
            selection=P["selection_sha256"],
            frozen=P["frozen_predictions_sha256"],
            html=sha(out / "index.html"),
            trial=sha(out / "trial.html"),
            offline=delivery,
            pdf=pdf | dict(sha256=sha(PDF)),
            checks=sha(out / "browser_test.json"),
            assessment="사후 진단 및 브라우저 모의 시험",
            trial_sessions=0,
            prospective_evaluation=False,
            automatic_dispatch=False,
        ),
    )
    write(
        out / "README.md",
        f"""# 09 · 대청호 주간 점검 시연

[대시보드](index.html) · [가림 시연](trial.html) · [발표용 4쪽 PDF](AQUA-I-review.pdf) · [오프라인 ZIP](AQUA-I-review.zip) · [참가자 시험 절차](TRIAL.md)

개인 작업본의 ZIP을 먼저 풀고 `index.html`을 연다. 지도와 글꼴, 자료는 파일 안에 있다. 기관 원문 링크에는 인터넷이 필요하다. 이 폴더에서 `python3 serve.py`로 [로컬 화면](http://127.0.0.1:8195/)을 열 수도 있다. 원격 VS Code는 포트 8195를 전달한다. 기존 8194 시연과 별개다. 정답·채점기·자료 파일은 로컬 웹서버가 제공하지 않는다.

## 시작하는 방법

1. 8월 3일 문의 또는 추동을 누르고 **발행 당시 → 예측 근거 → 사후 결과**로 이동한다. 최근 시료, 단순 규칙, 공식 단계와 당일 발효를 구분한다. 원문 링크와 게시일을 함께 확인한다.
2. **사례 재생**에서 8월 10일 문의의 반복 오탐과 분류·회귀 차이를 본다. 10월 5일 문의의 고농도 시료는 발령문에만 남아 있다. 10월 12일 문의는 공동 1위이며 모델과 단순 규칙이 모두 놓쳤다. 1월 5일 추동은 자료가 오래돼 판단을 보류한다.
3. **예측 검증**에서 과제를 바꾼다. 전체·표시 분모와 세부 집단, 모델 선정 시점, 최근값·계절 중앙값 비교를 확인한다. **분모별 CSV**는 전체와 부분집합을 함께 담는다. 범위를 합산하지 않는다. [계산 근거](../07_evaluation/README.md)
4. 목표를 공식 상향 또는 실측 고농도로 바꾸고 주당 1곳·2곳을 비교한다. 동점에서 가능한 최소·최대 적중을 구분한다. **대상 비교**에서는 기존 발령과 중복을 제거한다. [점검 순서와 확인 부담](../08_policy/README.md)
5. **점검표 작성**은 외부 전송 없이 브라우저에만 기록한다. 저장이 제한될 때는 파일로 내려받는다. 개인정보를 적지 않는다. Ctrl+K 또는 ⌘K로 날짜·지점·사례를 검색하고 Esc로 닫는다.

실제 비교 시험 전에는 이 페이지나 발표 자료를 보여 주지 않는다. 결과를 모르는 참가자에게는 **trial.html 한 파일만** 전달한다. 실제 참가자나 신규 기간을 대상으로 한 성능 검증은 남아 있다.

## 검사 결과

- Chrome {original["chrome"]}에서 [기능 {total}개와 배치 {layouts}건](browser_test.json)을 검사했다. 너비 {len(VIEWPORTS)}종, 320~1,920 CSS px를 사용했다. 자동 외부 요청·스크립트 오류·점검한 요소의 가로 넘침은 없었다. 147개 지점·주 표시값을 대조하고 두 배정 방식의 모의 응답 16건을 확인했다.
- axe-core {wcag[0]["version"]}에서 1,440px와 390px의 {len(wcag)}개 화면 상태를 확인했다. 선택한 규칙에서 자동 위반 0건이다. 색 대비 등 자동 판정 보류는 검사 기록에 따로 남겼다. 보조기기·모든 브라우저의 접근성 또는 사용성 인증을 뜻하지 않는다.
- [빌드 결과](build.json)는 PDF 한글 추출·표 숫자·4쪽 여백, ZIP 파일별 일치, 압축 해제 후 오프라인 화면 전환과 서버 경로 검사 {delivery["http_tests"]}건을 포함한다. 외부 사이트에 게시하지 않았다.

## 제작 자료

[기존 화면](../../09_dashboard/README.md)의 지도·아이콘·스타일과 [디자인 참고 저장소](https://github.com/junseong00/mujeok-hanbat-02)를 바탕으로 화면을 보완했다. [지도](../../09_dashboard/assets/basemap.json)는 [OpenFreeMap](https://openfreemap.org/) · [© OpenMapTiles](https://openmaptiles.org/) · [© OpenStreetMap 기여자](https://www.openstreetmap.org/copyright)의 자료를 가공했다. ODbL 1.0을 따른다. 지도 경계와 지점은 현장 위치 판단용이 아니다.

아이콘은 [Lucide](../../09_dashboard/assets/Lucide-LICENSE.txt), Aqua Review KR은 [Pretendard GOV](../../09_dashboard/assets/Pretendard-LICENSE.txt) 일부 글자를 담은 이름 변경본이다. 허가문을 시연 파일에 포함했다. Git에는 생성기와 검사표를 저장한다. 행별 자료를 담은 완성 HTML·캡처·PDF·ZIP과 정답 파일은 기존 연구 자료와 같이 개인 작업본에만 둔다.""",
    )
    return dict(
        issues=147,
        checked=total,
        layouts=layouts,
        accessibility=len(wcag),
        violations=0,
        offline=True,
        http=delivery["http_tests"],
        pages=pdf["pages"],
        simulated=16,
        human_sessions=0,
        automatic_dispatch=False,
    )
