"""Check both the complete local run and the smaller publishable source tree."""

from core import CFG, DIRS, ROOT, RULES, check, load, sha


def local_only(stage, key):
    return key.startswith("private/") or (
        stage == 9
        and (key.startswith("previews/") or key in {"index.html", "AQUA-I-brief.pdf", "AQUA-I-demo.zip"})
    )


def verify_stage(stage, shared=False):
    directory = DIRS[stage]
    gate = load(directory / "gate.json")
    check(gate["stage"] == stage and gate["status"] == "PASS", f"{stage:02d} 통과 기록")
    check(
        gate["criterion"] == CFG["gates"][stage] and gate["protocol"] == sha(RULES),
        "통과 목표 또는 계획 판본",
    )
    code = ROOT / "scripts" / f"s{stage:02d}.py"
    check(sha(code) == gate["code_sha256"], f"단계 코드가 달라짐 · {stage:02d}")
    checked = 0
    for key, digest in gate["artifacts"].items():
        if shared and local_only(stage, key):
            continue
        file = directory / key
        check(file.is_file() and sha(file) == digest, f"{stage:02d} 파일 누락·변경 · {key}")
        checked += 1
    check(checked >= 2, f"{stage:02d} 산출물 부족")
    return checked


def integrity(shared=False):
    mode = "Git" if shared else "local"
    for stage in range(10):
        n = verify_stage(stage, shared=shared)
        print(f"{stage:02d} PASS {mode} {n}")
    lock = load(DIRS[6] / "selection.json")
    after = load(DIRS[7] / "evaluation.json")
    build = load(DIRS[9] / "build.json")
    for name, digest in {**lock["code"], **build["scripts"]}.items():
        check(sha(ROOT / "scripts" / name) == digest, "코드 판본 변경 " + name)
    check(
        lock["protocol"] == sha(RULES) and after["selection"] == sha(DIRS[6] / "selection.json"),
        "계획과 고정 설정 대조",
    )
    for stage, key, digest in [
        (6, "private/all_oof.csv", lock["oof"]),
        (7, "private/predictions.csv", after["predictions"]),
        (8, "private/demo.json", build["data"]),
        (9, "index.html", build["html"]),
    ]:
        check(load(DIRS[stage] / "gate.json")["artifacts"][key] == digest, "단계 사이 해시 불일치 " + key)
    check(load(DIRS[8] / "controls.json")["data_digest"] == build["data"], "점검표와 대시보드 입력 대조")
    if not shared:
        snap = load(DIRS[7] / "private/test_snapshot.json")
        check(snap["script"] == sha(ROOT / "scripts/replay.py"), "최종 평가 스크립트 불일치")
        check(
            snap["selection"] == after["selection"]
            and snap["files"]["predictions.csv"] == after["predictions"],
            "고정 예측 연결 확인",
        )
    print("설정 · 예측 · 시연 자료 연결 확인")
