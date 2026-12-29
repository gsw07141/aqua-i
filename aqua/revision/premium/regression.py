"""Run the existing offline user flows on the new pages, keeping private keys outside dist."""

import sys
from build import BASE, CACHE, DIST
import browser as qa


def run(suites):
    root = CACHE / "regression"
    root.mkdir(exist_ok=True, parents=True)
    for path in (
        DIST / "index.html",
        DIST / "trial.html",
        BASE / "score_trial.py",
        BASE / "private/trial_key.json",
    ):
        target = root / path.relative_to(DIST if path.is_relative_to(DIST) else BASE)
        target.parent.mkdir(exist_ok=True)
        if not target.exists():
            target.symlink_to(path)
        if target.resolve() != path:
            raise ValueError(target)
    qa.WEB = root
    qa.ADDRESS = (root / "index.html").as_uri()
    qa.CACHE = CACHE
    qa.PREVIEWS = CACHE / "previews"
    qa.VIEWPORTS += [
        (320, 568),
        (375, 812),
        (680, 800),
        (681, 800),
        (830, 900),
        (831, 900),
        (970, 768),
        (971, 768),
        (1280, 720),
        (1366, 768),
        (1440, 900),
    ]
    for name, suite in [
        ("core", qa.run_browser),
        ("extended", qa.extended),
        ("accessibility", qa.inspect_web),
    ]:
        if suites and name not in suites:
            continue
        if name == "accessibility":
            print(name, len(suite()))
        else:
            report = suite(False)
            print(name, len(report["checks"]), len(report["layouts"]))


if __name__ == "__main__":
    run(sys.argv[1:])
