"""Build and verify the private standalone replay. No publication or external API."""

from pathlib import Path
import http.client
import importlib.util
import threading
import zipfile

from core import *
from bundle import render_web
from browser_checks import run_browser
from accessibility import AXE, inspect_web
from brief import make_brief, PDF
from notice_checks import check_dates


def check_local(out):
    spec = importlib.util.spec_from_file_location("demo", out / "serve.py")
    site = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(site)
    with site.ThreadingHTTPServer(("127.0.0.1", 0), site.Demo) as server:
        run = threading.Thread(target=server.serve_forever, daemon=True)
        run.start()
        try:
            for url, status in [
                ("/", 200),
                ("/index.html", 200),
                ("/src/index.html", 404),
                ("/gate.json", 404),
            ]:
                with_connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=4)
                with_connection.request("GET", url)
                response = with_connection.getresponse()
                check(response.status == status, "제한한 시연 경로 대조")
                if status == 200:
                    check(
                        response.read() == (out / "index.html").read_bytes(),
                        "로컬 HTTP와 다운로드 원본 동일성",
                    )
                with_connection.close()
        finally:
            server.shutdown()
            run.join(timeout=3)
    return True


def run(out):
    bytes_web = render_web()
    press = check_dates()
    test = run_browser()
    a11y = inspect_web() if AXE.is_file() else []
    pdf = make_brief()
    http = check_local(out)
    data = load(private(8) / "demo.json")
    counts = dict(
        weeks=len(data["weeks"]),
        rows=len(data["rows"]),
        desktop_mobile_checks=len(test["checks"]),
        layouts=len(test["layouts"]),
        viewport_count=len({r["width"] for r in test["layouts"]}),
        js_errors=len(test["errors"]),
        overflow=sum(bool(p["excess"] or p["bad"]) for p in test["layouts"]),
        external_requests=len(test["requests"]),
        local_http=http,
        web_bytes=bytes_web,
        pdf=pdf,
        a11y_screens=len(a11y),
        notice_verification=press,
    )
    check(counts["overflow"] == counts["external_requests"] == counts["js_errors"] == 0, "화면 조건 미충족")
    dump(out / "browser_test.json", dict(summary=counts, tests=test, accessibility=a11y))
    dump(
        out / "build.json",
        dict(
            data=sha(private(8) / "demo.json"),
            html=sha(out / "index.html"),
            scripts={
                p: sha(ROOT / "scripts" / p)
                for p in [
                    "bundle.py",
                    "browser_checks.py",
                    "brief.py",
                    "accessibility.py",
                    "notice_checks.py",
                    "s09.py",
                ]
            },
        ),
    )
    write(
        out / "README.md",
        f"""# 09 · 대청호 주간 점검 대시보드

개인 작업 폴더의 **index.html**을 브라우저에서 열면 된다. 발표용 묶음은 **AQUA-I-demo.zip**이다. 압축을 풀고 같은 이름의 HTML을 연다. **AQUA-I-brief.pdf**에는 결과 요약, 검증표, 3분 시연 진행안을 담았다. 모두 과거 기록을 재생한다. 실제 기관으로 메시지를 보내지 않는다.

- 파일만으로 실행된다. 선택적으로 이 폴더에서 `python3 serve.py`를 실행하면 이 호스트의 [로컬 화면](http://127.0.0.1:8194/)을 열 수 있다. 원격 개발 환경에서는 해당 포트를 전달하거나 ZIP을 발표 PC로 옮긴다. 서버는 HTML만 제공하고 다른 경로는 차단한다. 종료는 Ctrl+C다.
- 자료 범위는 2026.01.05~12.07 월요일 00시 KST, 49주 × 3지점 = 147건이다. 시작 화면은 8월 3일이다. 시연 중 지도, 글꼴, 지표는 인터넷 없이 표시된다. 별도 기관 원문과 저작권 안내 링크를 방문할 때만 인터넷이 필요하다.
- 사후 결과는 별도 탭과 검증 화면에 제공된다. 실제 입력과 별도로 같은 HTML에 내장돼 있으므로 미래 예측 시험을 위한 블라인드 환경으로 사용할 수 없다.
- 파일·주소·브라우저에 따라 이력 저장 공간이 달라진다. 저장이 제한되면 현재 탭에서만 보관한다. 내려받은 CSV·TXT를 따로 간직하고 개인정보를 입력하지 않는다.

## 추천 시연

| 화면 | 확인할 내용 |
| --- | --- |
| 8월 3일 문의 | 지도 표식 또는 점검 순서를 누른다. 미발령 유지와 별도 상향 신호가 공존한다. 예측 근거에서 그룹별 기여를 읽고 사후 결과에서 18시간 차이를 확인한다. |
| 9월 21일과 10월 12일 문의 | 날짜 선택창의 사례로 이동한다. 오탐과 미탐을 직접 비교한다. 추동의 9월 발령문은 배포일과 발효일이 다르다. |
| 1월 5일 추동 | 자료 보류와 미관측을 확인한다. 점검표 작성에서 메모와 초안을 대조해 검토 후 저장한다. 이력에서 내려받는다. |
| 지점별 관측 추이 | 12주·24주·연초부터 선택한 발행일까지 전환한다. 그래프에 초점을 두고 방향키와 Enter로 상세를 연다. |
| 예측 검증 | 5개 과제의 유지 기준과 고정 모델을 비교한다. 후보 비교에서 개발 순위, 자료 분석에서 공백과 상관, 점검 업무량에서 중복을 뺀 건수를 확인한다. |

Ctrl+K 또는 ⌘K로 지점, 코드, 날짜, 사례, 메뉴를 찾는다. 지표 카드와 도넛 조각은 아래 표의 필터를 바꾼다. 지도는 확대·이동·원위치·큰 화면을 지원하며 지점과 목록이 연결된다. ESC로 대화상자를 닫는다. 세부 근거는 [검증 보고서](../07_validation/README.md)와 [점검 제안](../08_policy/README.md)에 있다.

## 검사 기록

- Chrome {test["chrome"]}의 오프라인 환경에서 Playwright로 기능 {counts["desktop_mobile_checks"]}개를 확인했다. 화면 폭 {counts["viewport_count"]}종에서 총 {counts["layouts"]}개 화면 조합을 검사했다. 가로 넘침, 외부 자동 요청, 스크립트 오류는 각각 0건이었다. 실제 기기와 모든 브라우저에서의 사용성까지 보증하지 않는다.
- 접근성 검사를 실행한 화면 수는 {len(a11y)}개다. 실행한 경우 WCAG 2 A·AA 및 2.1 AA 태그의 자동 검사 결과를 기록한다. 배경 이미지 명도 등 자동 판정이 어려운 항목을 review로 남긴다. [검사 상세](browser_test.json)에서 확인할 수 있다.
- 초기 검토에서 점검표와 이력 메뉴의 연결, 동작 줄이기 설정에서의 지도 갱신, 첫 카드 장식 너비, 보조 문구 명도, 그래프 조작을 수정하고 다시 검사했다. PDF는 2쪽의 바닥글 겹침을 고쳐 최종 3쪽을 확인했다.
- 화면에 연결한 현황표 공지 번호 {press["source_boards"]}개를 수집 목록과 대조했다. 2026년 단계 상향 {press["rises"]}건은 금강청 발령문 {press["press_documents"]}개의 본문에 적힌 지점·단계·날짜·시각으로 다시 확인했다. 자세한 근거는 [자료 대조](../01_inventory/README.md)와 [품질 보고서](../../02_data_analysis/reports/03_data_quality.md)다.

## 제작과 공유 범위

[참고 저장소](https://github.com/junseong00/mujeok-hanbat-02)의 [기본 시연](https://github.com/junseong00/mujeok-hanbat-02/tree/da78ee55d52a580251525b27f10e3407bff35a24/docs/dashboard)과 [유성에어 화면](https://github.com/junseong00/mujeok-hanbat-02/tree/c6f62dcb9eec855c1ccdc2c3d56e7398fbf6075d)에서 메뉴, 지도, 카드, 우선순위, 초안·이력 흐름을 참고했다. 이 화면은 독립 HTML·CSS·JavaScript로 구현했다. 서버에 저장하는 공용 이력이나 기관 연동은 포함하지 않았다.

지도는 [OpenFreeMap](https://openfreemap.org/) · [© OpenMapTiles](https://openmaptiles.org/) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)의 2026.12.27 벡터 타일 32개를 잘라 단순화했다. 지도 경계 자료는 ODbL 1.0을 따른다. [생성 코드](../scripts/prepare_map.py), [가공 경계](assets/basemap.json), [판본 기록](assets/tile_sources.json)을 남겼다. 지점 위치는 운영 매뉴얼과 원래 대응표를 사용했다. 위치의 과거 유효기간은 미확인이다.

[Lucide](assets/Lucide-LICENSE.txt) 1.96.0 아이콘과 [Pretendard GOV](assets/Pretendard-LICENSE.txt) 1.3.9 일부 글자를 별도 이름 Aqua Review KR로 사용했다. 저작권 표시와 허가문은 완성 HTML에도 포함했다. Git에는 템플릿·생성기·검사와 재배포할 수 있는 UI 자료를 담는다. 행별 이력을 재구성할 수 있는 최종 HTML·화면 캡처·PDF·ZIP은 개인 작업 트리에만 둔다. [재현 안내](../README.md)를 참조한다.
""",
    )
    archive = out / "AQUA-I-demo.zip"
    write(
        out / "시연방법.txt",
        """AQUA-I · 대청호 주간 점검 시연

1. 압축을 모두 풀고 index.html을 Chrome, Edge 등 자바스크립트를 지원하는 브라우저에서 엽니다.
2. 첫 화면에서 문의 지점을 눌러 발행 당시 → 예측 근거 → 사후 결과를 확인합니다.
3. 상단 날짜 선택창에서 다른 주나 오탐·미탐 사례로 이동합니다.
4. AQUA-I-brief.pdf 3쪽에서 발표 흐름을 볼 수 있습니다.

데이터와 글꼴, 지도는 HTML에 들어 있습니다. 원문 링크만 외부 인터넷 연결이 필요합니다.
이 화면은 2026년 과거 자료를 재생합니다. 공식 발령이나 실시간 예보에 사용하지 마세요.
점검 메모는 같은 브라우저에만 저장합니다. 개인 정보를 적지 말고 필요한 기록은 따로 내려받으세요.
개인 연구와 내부 시연용입니다. 원자료 공유 조건을 확인하기 전에는 이 묶음을 공개하지 마세요.

선택 사항 · 파일 저장소 사용이 제한될 경우
Python 3이 있는 PC에서 이 폴더의 터미널을 열고 python3 serve.py 를 실행하세요.
브라우저에서 http://127.0.0.1:8194/ 를 열고, 시연을 마치면 터미널에서 Ctrl+C를 누르세요.
""",
    )
    members = ["index.html", PDF.name, "시연방법.txt", "serve.py"]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in members:
            z.write(out / name, name)
    with zipfile.ZipFile(archive) as z:
        check(
            z.testzip() is None
            and z.namelist() == members
            and all(z.read(name) == (out / name).read_bytes() for name in members),
            "압축 및 해제 대조",
        )
    return counts
