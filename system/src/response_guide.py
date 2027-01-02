#!/usr/bin/env python3
"""4단계. 예측 단계 → 법령상 조치와 약품 시나리오 (FR-50~54).

guide("관심") 처럼 부르면 ① 모니터링 주기 ② 권고 정수처리 조치 ③ 약품 시나리오를 돌려준다.

근거
  법령: 물환경보전법 시행령 별표 3(단계 기준), 별표 4(단계별 조치, 2025-10-01 개정)
  활성탄 주입률: Kim & Choi 2015 (doi:10.4491/KSEE.2015.37.1.7) 의 실공정 조견표. 한강 원수, 서울 암사정수장 2011~2013년.
  원수량·단가: 대전 3개 정수장(송촌·월평·신탄진) 2022년 실적
      seungwon/outputs/tables/01_wtp_2022_chemicals.csv, 05_precaution_week_cost.csv

주의 (FR-53): 시나리오 값은 실제 정수장 운전 자료로 검증하지 않았다.
  조류경보 단계는 세포수 기준이고 활성탄 주입률은 원수 지오스민 농도로 정한다. 단계만으로 주입률이 정해지지 않으므로
  단계별 값은 '준비 수준'을 보여 주는 가정이다. 실제 주입률은 원수 냄새물질 측정값으로 정한다.

실행:  python src/response_guide.py                     세 단계 모두 출력하고 표 저장
       python src/response_guide.py --stage 관심
       python src/response_guide.py --stage "경계 이상" --geosmin 60
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
STAGES = ["미발생", "관심", "경계 이상"]
S_TABLES = "seungwon/outputs/tables/"

GUIDE = {
    "미발생": {
        "기준": "유해남조류 세포수 1,000 세포/mL 미만 (별표 3)",
        "모니터링": "정기 조사 유지",
        "조치": ["평소 정수처리 공정 유지", "분말활성탄 재고와 투입 설비 점검"],
        "준비_주입률_mg_per_L": [0],
    },
    "관심": {
        "기준": "2회 연속 1,000 세포/mL 이상 10,000 미만 (별표 3)",
        "모니터링": "주 1회 이상 시료 채취·분석 (별표 4)",
        "조치": ["정수 처리 강화: 활성탄 처리, 오존 처리 (별표 4)", "원수 냄새물질(지오스민·2-MIB) 확인 후 분말활성탄 주입률 결정"],
        "준비_주입률_mg_per_L": [2],
    },
    "경계 이상": {
        "기준": "2회 연속 10,000 세포/mL 이상 (별표 3)",
        "모니터링": "주 2회 이상 시료 채취·분석, 냄새물질과 조류독소 분석 추가 (별표 4)",
        "조치": ["정수 처리 강화: 활성탄 처리, 오존 처리 (별표 4)", "조류증식 수심 이하로 취수구 이동 (별표 4)", "정수의 조류독소 분석 (별표 4)"],
        "준비_주입률_mg_per_L": [11, 16, 21, 29],
    },
}


def load_tables(root: Path = HERE.parent):
    chart = pd.read_csv(Path(root) / (S_TABLES + "05_precaution_week_cost.csv"))
    chem = pd.read_csv(Path(root) / (S_TABLES + "01_wtp_2022_chemicals.csv"))
    return chart, chem


def plant_facts(root: Path = HERE.parent) -> dict:
    """대전 3개 정수장 2022년 실적에서 계산에 쓰는 값."""
    chart, chem = load_tables(root)
    ac = chem[chem["약품"].str.startswith("활성탄")].iloc[0]
    pac = chem[chem["약품"].str.startswith("PAC")].iloc[0]
    week_m3 = chart["주간_활성탄_kg"].iloc[0] / (chart["활성탄_mg_per_L"].iloc[0] / 1000)   # kg ÷ (g/m³ ÷ 1000) = m³
    return {"주간_원수_m3": week_m3, "일_원수_m3": week_m3 / 7,
            "활성탄_단가_원_per_kg": float(ac["구입단가_원"]), "활성탄_2022_사용량_kg": float(ac["사용량"]),
            "활성탄_2022_평균_mg_per_L": float(ac["원수1000m3당_사용량"]),
            "응집제_단가_원_per_L": float(pac["구입단가_원"]), "응집제_2022_L_per_1000m3": float(pac["원수1000m3당_사용량"])}


def carbon_scenario(dose_mg_per_L: float, root: Path = HERE.parent) -> dict:
    """분말활성탄을 이 주입률로 한 주 넣을 때의 소요량과 비용."""
    f = plant_facts(root)
    kg_week = dose_mg_per_L / 1000 * f["주간_원수_m3"]
    return {"활성탄_주입률_mg_per_L": dose_mg_per_L, "하루_소요량_t": kg_week / 7 / 1000, "한_주_소요량_t": kg_week / 1000,
            "한_주_비용_백만원": kg_week * f["활성탄_단가_원_per_kg"] / 1e6,
            "2022년_연간_사용량_대비_주": f["활성탄_2022_사용량_kg"] / kg_week if kg_week else float("inf")}


def dose_from_geosmin(geosmin_ng_per_L: float, root: Path = HERE.parent):
    """조견표에서 원수 지오스민 농도에 해당하는 주입률. 점 사이는 잇지 않고 위쪽 점을 쓴다.
    10 ng/L 미만이면 0, 300 ng/L 초과면 None (근거 범위 밖, EX-08)."""
    chart, _ = load_tables(root)
    if geosmin_ng_per_L < chart["지오스민_ng_per_L"].min():
        return 0.0
    if geosmin_ng_per_L > chart["지오스민_ng_per_L"].max():
        return None
    return float(chart[chart["지오스민_ng_per_L"] >= geosmin_ng_per_L].iloc[0]["활성탄_mg_per_L"])


def coagulant_reference(root: Path = HERE.parent) -> dict:
    """응집제(PAC, 폴리염화알루미늄)는 평소 수준만 제시한다. 단계에 따라 얼마나 늘어나는지는 대청호 근거가 없다."""
    f = plant_facts(root)
    L_week = f["응집제_2022_L_per_1000m3"] * f["주간_원수_m3"] / 1000
    return {"응집제_2022_평균_L_per_1000m3": f["응집제_2022_L_per_1000m3"], "한_주_사용량_kL": L_week / 1000,
            "한_주_비용_백만원": L_week * f["응집제_단가_원_per_L"] / 1e6}


def guide(stage: str, geosmin_ng_per_L: float | None = None, root: Path = HERE.parent) -> dict:
    """예측 단계(와 원수 지오스민 측정값이 있으면 그 값)에 대한 대응 가이드."""
    if stage not in GUIDE:
        raise ValueError(f"단계는 {STAGES} 중 하나")
    g = GUIDE[stage]
    note = "단계에 따른 준비 수준 (가정). 실제 주입률은 원수 지오스민 측정값으로 정한다."
    if geosmin_ng_per_L is None:
        doses = g["준비_주입률_mg_per_L"]
    else:
        d = dose_from_geosmin(geosmin_ng_per_L, root)
        if d is None:
            doses, note = [], f"지오스민 {geosmin_ng_per_L:g} ng/L 는 조견표 범위(10~300 ng/L) 밖이라 계산하지 않는다."
        else:
            doses, note = [d], f"원수 지오스민 {geosmin_ng_per_L:g} ng/L: 조견표에서 이 농도 이상인 가장 가까운 점의 주입률 (점 사이는 잇지 않는다)."
    return {"예측_단계": stage, "단계_기준": g["기준"], "모니터링": g["모니터링"], "정수처리_조치": g["조치"],
            "활성탄_시나리오": pd.DataFrame([carbon_scenario(d, root) for d in doses]), "시나리오_설명": note,
            "응집제_참고": coagulant_reference(root),
            "주의": "한강 원수 조견표와 대전 2022년 실적으로 만든 시나리오이며 실제 운전 자료로 검증하지 않았다."}


def guide_table(root: Path = HERE.parent) -> pd.DataFrame:
    rows = []
    for s in STAGES:
        g = guide(s, root=root); sc = g["활성탄_시나리오"]
        lo, hi = sc.iloc[0], sc.iloc[-1]
        rng = lambda c, f: f.format(lo[c]) if len(sc) == 1 else f.format(lo[c]) + " ~ " + f.format(hi[c])
        rows.append({"예측 단계": s, "단계 기준 (별표 3)": g["단계_기준"].replace(" (별표 3)", ""), "모니터링 (별표 4)": g["모니터링"].replace(" (별표 4)", ""),
                     "정수처리 조치": " / ".join(a.replace(" (별표 4)", "") for a in g["정수처리_조치"]),
                     "활성탄 준비 주입률 (mg/L, 가정)": rng("활성탄_주입률_mg_per_L", "{:g}"),
                     "하루 소요량 (t)": rng("하루_소요량_t", "{:.1f}"), "한 주 비용 (백만원)": rng("한_주_비용_백만원", "{:.1f}")})
    return pd.DataFrame(rows)


def chart_table(root: Path = HERE.parent) -> pd.DataFrame:
    chart, _ = load_tables(root)
    t = pd.DataFrame([carbon_scenario(d, root) for d in chart["활성탄_mg_per_L"]])
    t.insert(0, "원수_지오스민_ng_per_L", chart["지오스민_ng_per_L"].to_numpy())
    return t


def show(g: dict) -> None:
    print(f"\n[{g['예측_단계']}] {g['단계_기준']}")
    print(f"  모니터링: {g['모니터링']}")
    for a in g["정수처리_조치"]:
        print(f"  조치: {a}")
    print(f"  활성탄 시나리오: {g['시나리오_설명']}")
    if len(g["활성탄_시나리오"]):
        print(g["활성탄_시나리오"].round(2).to_string(index=False))
    c = g["응집제_참고"]
    print(f"  응집제(PAC) 평소 수준: {c['응집제_2022_평균_L_per_1000m3']:.1f} L/1000 m³, 한 주 {c['한_주_사용량_kL']:.1f} kL, {c['한_주_비용_백만원']:.1f} 백만원")
    print(f"  주의: {g['주의']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=str(HERE.parent), help="seungwon/ 이 있는 저장소 폴더")
    ap.add_argument("--out", default=None, help="outputs/ 를 쓸 폴더 (기본: --root)")
    ap.add_argument("--stage", choices=STAGES, default=None); ap.add_argument("--geosmin", type=float, default=None)
    a = ap.parse_args()
    root = Path(a.root)
    if a.stage:
        show(guide(a.stage, a.geosmin, root)); return
    out = Path(a.out or a.root) / "outputs"; out.mkdir(parents=True, exist_ok=True)
    f = plant_facts(root)
    print("대전 3개 정수장 2022년 실적:", {k: round(v, 2) for k, v in f.items()})
    for s in STAGES:
        show(guide(s, root=root))
    gt, ct = guide_table(root), chart_table(root)
    gt.to_csv(out / "response_guide_table.csv", index=False, encoding="utf-8-sig")
    ct.to_csv(out / "chemical_scenario_table.csv", index=False, encoding="utf-8-sig")
    print("\n== response_guide_table.csv"); print(gt.to_string(index=False))
    print("\n== chemical_scenario_table.csv"); print(ct.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
