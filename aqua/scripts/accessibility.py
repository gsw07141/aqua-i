"""Optional offline checks. The npm test library is never shipped to site visitors."""

from playwright.sync_api import sync_playwright
import shutil
from core import *

AXE = Path(os.environ.get("AQUA_AXE_SCRIPT", CACHE / "assets/node_modules/axe-core/axe.min.js"))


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
                viewport=dict(width=w, height=h), locale="ko-KR", offline=True, reduced_motion="reduce"
            )
            a.goto((DIRS[9] / "index.html").as_uri())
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
            a.context.close()
        browser.close()
    dump(CACHE / "accessibility.json", results)
    failures = [(v["screen"], v["width"], t["key"]) for v in results for t in v["violations"]]
    check(not failures, "접근성 재검토 " + str(failures))
    return results


if __name__ == "__main__":
    print("checked", len(inspect_web()))
