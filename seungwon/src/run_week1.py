"""AQUA-I week1 (seungwon): 예측 경보의 비용-손실 분석과 대전 정수장 실적 정리.

사용법 (저장소 최상위 폴더에서):
  python seungwon/src/run_week1.py --data <원자료 폴더> --oof <순차 검증 예측 표 CSV>

원자료 폴더에 필요한 파일
  대전광역시 상수도사업본부_정수장 통계_20221231.xlsx
  대전광역시 상수도사업본부_원수 유입수 수질검사 및 성적 관리 현황_20261201.csv   (없으면 건너뜀)
예측 표는 프로젝트 예측 모형의 2022~2025년 순차 검증 출력이다.
필요한 열: site_id, issue_at, target_sample_date, year, target_band, B0_Persistence, prob_ENS_2
결과는 seungwon/outputs/tables, seungwon/outputs/figures 에 저장된다.
"""
import argparse, re
from pathlib import Path
import numpy as np, pandas as pd, openpyxl
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

OUT = Path(__file__).resolve().parent.parent / "outputs"
PLANTS = ["송촌", "월평", "신탄진"]          # 통계 원문 주석의 순서. 약품 사용량 덧셈식의 항 순서로 사용
TAUS = np.round(np.arange(0.02, 0.92, 0.02), 2)
TAU_FIXED = 0.18                             # 고정해서 보는 운영 문턱
# Kim & Choi (2015) 실공정 조견표: 원수 지오스민(ng/L) -> 분말활성탄(mg/L)
CHART = {10: 2, 25: 11, 50: 16, 100: 21, 300: 29}


def set_font():
    have = {f.name for f in fm.fontManager.ttflist}
    for name in ["Noto Sans CJK KR", "Malgun Gothic", "AppleGothic", "NanumGothic"]:
        if name in have:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def val(v):
    """숫자 또는 '=a+b+c' 꼴의 단순 덧셈식만 값으로 바꾼다."""
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str) and re.fullmatch(r"=[\d+.\s]+", v):
        return float(sum(float(x) for x in v[1:].split("+")))
    return np.nan


def parts(v):
    if isinstance(v, str) and re.fullmatch(r"=[\d+.\s]+", v):
        return [float(x) for x in v[1:].split("+")]
    return [float(v)] if isinstance(v, (int, float)) else []


def load_wtp(data):
    wb = openpyxl.load_workbook(data / "대전광역시 상수도사업본부_정수장 통계_20221231.xlsx")
    ws = wb["원수량 및 정수량"]
    raw = pd.DataFrame([[i + 1] + [val(x) for x in r[3:6]] for i, r in
                        enumerate(ws.iter_rows(min_row=7, max_row=18, values_only=True))],
                       columns=["월", "월평_원수_m3", "송촌_원수_m3", "신탄진_원수_m3"])
    ws = wb["슬러지 처리량"]
    sl = pd.DataFrame([[int(r[0])] + [val(x) for x in r[1:7]] for r in
                       ws.iter_rows(min_row=7, max_row=18, values_only=True)],
                      columns=["월", "송촌_슬러지_톤", "송촌_처리비_천원", "월평_슬러지_톤", "월평_처리비_천원",
                               "신탄진_슬러지_톤", "신탄진_처리비_천원"])
    mon = raw.merge(sl, on="월")
    for p in PLANTS:
        mon[p + "_슬러지_kg_per_1000m3"] = mon[p + "_슬러지_톤"] * 1000 / (mon[p + "_원수_m3"] / 1000)
    ws = wb["정수약품 사용 및 재고현황"]
    rows = []
    for r in ws.iter_rows(min_row=7, values_only=True):
        if r[0]:
            rows.append({"약품": r[0], "용도": r[1], "구입량": val(r[3]), "구입금액_천원": val(r[4]),
                         "사용량": val(r[5]), "사용량_정수장별": "+".join("%d" % x for x in parts(r[5]))})
    chem = pd.DataFrame(rows)
    chem["구입단가_원"] = chem["구입금액_천원"] * 1000 / chem["구입량"]
    tot = raw[[p + "_원수_m3" for p in PLANTS]].sum()
    chem["원수1000m3당_사용량"] = chem["사용량"] / (tot.sum() / 1000)
    return mon, chem, tot


# ---------- 비용-손실 모형 (Richardson의 cost-loss decision model) ----------
# 한 주 대응하면 비용 C, 대응하지 않은 주에 고농도가 오면 손실 L. 아래는 L = 1 단위, alpha = C/L.
def expense(y, act, alpha):
    y, act = np.asarray(y), np.asarray(act)
    return alpha * act.sum() + ((act == 0) & (y == 1)).sum()


def value(y, act, alpha):
    """상대 가치 V = (예측 없이 최선 - 이 정책) / (예측 없이 최선 - 완전 예측). 1이면 완전 예측, 0 이하면 쓸모없음."""
    n, e = len(y), int(np.sum(y))
    e_clim = min(alpha * n, e)
    return (e_clim - expense(y, act, alpha)) / (e_clim - alpha * e)


def counts(y, act):
    y, act = np.asarray(y), np.asarray(act)
    return int(((act == 1) & (y == 1)).sum()), int(((act == 1) & (y == 0)).sum()), int(((act == 0) & (y == 1)).sum())


def loyo_actions(d, col, alpha):
    """평가할 해를 뺀 나머지 해에서 비용이 가장 작은 문턱을 고르고, 그 문턱을 뺀 해에 적용한다."""
    act = np.zeros(len(d), int)
    for yr in sorted(d.year.unique()):
        tr = d[d.year != yr]
        best = min(TAUS, key=lambda t: expense(tr.y, (tr.prob >= t).astype(int), alpha))
        act[(d.year == yr).values] = (d.loc[d.year == yr, "prob"] >= best).astype(int)
    return act


def block_boot(d, alpha, rng, reps=2000):
    """연속 4주를 한 묶음으로 복원추출해 (기준선 비용 - 모형 비용)의 2.5, 50, 97.5 백분위를 구한다."""
    wk = d.issue_at.drop_duplicates().sort_values().reset_index(drop=True)
    blk = pd.Series(np.arange(len(wk)) // 4, index=wk)
    groups = [g for _, g in d.assign(blk=d.issue_at.map(blk)).groupby("blk")]
    out = []
    for _ in range(reps):
        s = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        out.append(expense(s.y, s.b0, alpha) - expense(s.y, (s.prob >= TAU_FIXED).astype(int), alpha))
    return np.percentile(out, [2.5, 50, 97.5])


def main(data, oof, keep=False):
    data, oof = Path(data), Path(oof)
    set_font()
    (OUT / "tables").mkdir(parents=True, exist_ok=True)
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    T = lambda df, name, **k: df.to_csv(OUT / "tables" / name, encoding="utf-8-sig", **k)
    figs = {}

    # ---------- 1. 대전 정수장 2022년 실적 ----------
    mon, chem, tot = load_wtp(data)
    T(chem.round(3), "01_wtp_2022_chemicals.csv", index=False)
    T(mon.round(2), "02_wtp_2022_monthly.csv", index=False)
    get = lambda name: [float(x) for x in chem[chem["약품"].str.startswith(name)].iloc[0]["사용량_정수장별"].split("+")]
    byp = pd.DataFrame({"정수장": PLANTS, "원수_m3": [tot[p + "_원수_m3"] for p in PLANTS],
                        "응집제_L": get("PAC"), "활성탄_kg": get("활성탄")})
    byp["응집제_L_per_1000m3"] = byp["응집제_L"] / (byp["원수_m3"] / 1000)
    byp["활성탄_mg_per_L"] = byp["활성탄_kg"] / byp["원수_m3"] * 1000
    T(byp.round(3), "03_wtp_2022_dose_by_plant.csv", index=False)
    print(chem.round(2).to_string(index=False))
    print(byp.round(2).to_string(index=False))
    ac = chem[chem["약품"].str.startswith("활성탄")].iloc[0]
    raw_year = float(tot.sum())
    price = float(ac["구입단가_원"])
    print("원수 합계 m3/년 %.0f, 일평균 %.0f, 주평균 %.0f" % (raw_year, raw_year / 365, raw_year / 365 * 7))
    print("활성탄 사용 %.0f kg, 연평균 %.2f mg/L, 구입단가 %.1f 원/kg, 구입금액 %.0f 천원" %
          (ac["사용량"], ac["사용량"] / raw_year * 1000, price, ac["구입금액_천원"]))

    f = data / "대전광역시 상수도사업본부_원수 유입수 수질검사 및 성적 관리 현황_20261201.csv"
    if f.exists():
        rq = pd.read_csv(f, encoding="cp949", dtype=str)
        rq.columns = [c.strip() for c in rq.columns]
        cols = [c for c in ["정수장명", "채수일자", "수온", "총유기탄소", "총인", "클로로필(a)", "탁도",
                            "지오즈민(Geosmin)", "2-메틸아이소보르네올(2-MIB)"] if c in rq.columns]
        T(rq[cols], "04_raw_water_check_20261104.csv", index=False)
        print(rq[cols].to_string(index=False))

    # ---------- 2. 예방 대응 한 주의 비용 C ----------
    week_m3 = raw_year / 365 * 7
    cost = pd.DataFrame({"지오스민_ng_per_L": list(CHART), "활성탄_mg_per_L": list(CHART.values())})
    cost["주간_활성탄_kg"] = cost["활성탄_mg_per_L"] / 1000 * week_m3
    cost["주간_비용_백만원"] = cost["주간_활성탄_kg"] * price / 1e6
    cost["2022년_사용량의_환산주수"] = ac["사용량"] / cost["주간_활성탄_kg"]
    T(cost.round(2), "05_precaution_week_cost.csv", index=False)
    print(cost.round(2).to_string(index=False))

    # ---------- 3. 예측값과 문턱별 적중·오탐 ----------
    o = pd.read_csv(oof, encoding="utf-8-sig", parse_dates=["issue_at", "target_sample_date"])
    o["y"] = (o.target_band == 2).astype(int)         # 다음 주 채수가 1만 세포/mL 이상
    o["b0"] = (o.B0_Persistence == 2).astype(int)     # 기준선: 직전 공개 구간이 1만 이상이면 경고
    o["prob"] = o.prob_ENS_2                          # 앙상블 모형의 고농도 확률
    scopes = {"추동": o[o.site_id == "추동"].reset_index(drop=True), "3개 지점": o.reset_index(drop=True)}
    rows = []
    for name, d in scopes.items():
        tp, fp, fn = counts(d.y, d.b0)
        rows.append({"범위": name, "정책": "기준선", "tau": np.nan, "주": len(d), "고농도": int(d.y.sum()), "적중": tp, "오탐": fp, "미탐": fn})
        for t in TAUS:
            tp, fp, fn = counts(d.y, (d.prob >= t).astype(int))
            rows.append({"범위": name, "정책": "모형", "tau": t, "주": len(d), "고농도": int(d.y.sum()), "적중": tp, "오탐": fp, "미탐": fn})
    cnt = pd.DataFrame(rows)
    T(cnt, "06_threshold_counts.csv", index=False)
    print(cnt[(cnt["정책"] == "기준선") | cnt.tau.isin([0.1, 0.14, 0.18, 0.22, 0.3, 0.4, 0.5])].to_string(index=False))

    # ---------- 4. 상대 가치 곡선 ----------
    ratios = np.round(np.logspace(np.log10(1.2), 2, 60), 3)     # L/C: 놓침 손실이 대응 비용의 몇 배인가
    rows = []
    for name, d in scopes.items():
        for r in ratios:
            a = 1 / r
            rows.append({"범위": name, "손실_대_비용": r,
                         "기준선": value(d.y, d.b0, a),
                         "모형_문턱0.18": value(d.y, (d.prob >= TAU_FIXED).astype(int), a),
                         "모형_연도제외선택": value(d.y, loyo_actions(d, "prob", a), a)})
    V = pd.DataFrame(rows)
    T(V.round(4), "07_value_curve.csv", index=False)

    # ---------- 5. 손익분기와 금액 환산 ----------
    rows = []
    for name, d in scopes.items():
        n, e = len(d), int(d.y.sum())
        for lab, act in [("기준선", d.b0), ("모형_문턱0.18", (d.prob >= TAU_FIXED).astype(int))]:
            tp, fp, fn = counts(d.y, act)
            lo = (tp + fp) / (e - fn)            # 이 배수보다 손실이 커야 '대응 안 함'보다 낫다
            hi = (n - tp - fp) / fn              # 이 배수보다 손실이 작아야 '매주 대응'보다 낫다
            v = V[V["범위"] == name]
            lab_col = lab
            rows.append({"범위": name, "정책": lab, "적중": tp, "오탐": fp, "미탐": fn, "쓸모있는_하한_배수": lo, "쓸모있는_상한_배수": hi,
                         "최대_상대가치": v[lab_col].max(), "최대일_때_배수": v.loc[v[lab_col].idxmax(), "손실_대_비용"]})
    be = pd.DataFrame(rows)
    for g, mg in CHART.items():
        c_week = mg / 1000 * week_m3 * price / 1e6
        be["하한_백만원_활성탄%dmg" % mg] = be["쓸모있는_하한_배수"] * c_week
    T(be.round(3), "08_breakeven.csv", index=False)
    print(be.round(2).to_string(index=False))
    for name in scopes:
        v = V[V["범위"] == name]
        print(name, "연도 제외 선택: 가치>0인 배수 범위", v[v["모형_연도제외선택"] > 0]["손실_대_비용"].agg(["min", "max"]).tolist(),
              "최대", round(v["모형_연도제외선택"].max(), 3), "at", v.loc[v["모형_연도제외선택"].idxmax(), "손실_대_비용"])
        print(v[v["손실_대_비용"].isin(ratios[[4, 14, 24, 34, 44, 54]])].round(3).to_string(index=False))

    rng = np.random.default_rng(42)
    rows = []
    for name, d in scopes.items():
        for r in [2.5, 5, 10, 20]:
            lo, md, hi = block_boot(d, 1 / r, rng)
            obs = expense(d.y, d.b0, 1 / r) - expense(d.y, (d.prob >= TAU_FIXED).astype(int), 1 / r)
            rows.append({"범위": name, "손실_대_비용": r, "기준선-모형_비용차_L단위": obs, "p2.5": lo, "p50": md, "p97.5": hi})
    bt = pd.DataFrame(rows)
    T(bt.round(3), "09_bootstrap_cost_difference.csv", index=False)
    print(bt.round(2).to_string(index=False))

    # ---------- 그림 1 ----------
    # Shows: 예측 경보의 상대 가치: 선 그래프 2칸(추동, 3개 지점), 가로 놓침 손실 ÷ 대응 비용(로그), 세로 상대 가치, 정책 3개(기준선, 모형 문턱 0.18, 모형 연도 제외 선택). 추동에서 모형 문턱 0.18은 손실이 비용의 1.7~82배일 때 가치가 0보다 크고, 기준선은 2.25~12.9배일 때만 0보다 크다.
    # Methods:
    # 1. 프로젝트 예측 모형의 2022~2025년 순차 검증 예측 296건(추동 99건) 사용. 사건은 다음 주 채수 1만 세포/mL 이상
    # 2. 한 주 대응 비용 C, 대응하지 않은 고농도 주의 손실 L로 두는 비용-손실 모형으로 정책별 총비용 계산
    # 3. 상대 가치 = (예측 없이 최선 - 정책) / (예측 없이 최선 - 완전 예측). 예측 없이 최선은 '매주 대응'과 '대응 안 함' 중 싼 쪽
    # 4. 기준선은 직전 공개 구간이 1만 이상일 때 경고, 모형은 고농도 확률이 문턱 이상일 때 경고
    # 5. 연도 제외 선택은 평가할 해를 뺀 세 해에서 비용이 가장 작은 문턱을 골라 그 해에 적용
    fig1, ax = plt.subplots(1, 2, figsize=(7.2, 3.9), sharey=True)
    fig1.subplots_adjust(left=0.1, right=0.985, top=0.9, bottom=0.3, wspace=0.06)
    style = {"기준선": ("#6B6B6B", "--", "기준선 (직전 구간 유지)"), "모형_문턱0.18": ("#1B7F5C", "-", "모형, 문턱 0.18 고정"),
             "모형_연도제외선택": ("#B5651D", "-.", "모형, 문턱을 다른 해에서 선택")}
    for a, name in zip(ax, scopes):
        v = V[V["범위"] == name]
        for col, (c, ls, lab) in style.items():
            a.plot(v["손실_대_비용"], v[col], color=c, ls=ls, lw=1.8, label=lab)
        a.axhline(0, color="#333333", lw=0.8)
        a.set_xscale("log")
        a.set_xticks([2, 5, 10, 20, 50, 100])
        a.set_xticklabels(["2", "5", "10", "20", "50", "100"])
        a.set_xlim(1.2, 100)
        a.set_ylim(-0.6, 1.0)
        a.grid(color="#E3E3E3", lw=0.6)
        a.set_axisbelow(True)
        d = scopes[name]
        a.set_title("%s (%d주, 고농도 %d주)" % (name, len(d), int(d.y.sum())))
        a.set_xlabel("놓침 손실 ÷ 한 주 대응 비용")
    ax[0].set_ylabel("상대 가치 (1 = 완전 예측)")
    ax[1].tick_params(labelleft=False)
    h, l = ax[0].get_legend_handles_labels()
    fig1.legend(h, l, loc="lower center", ncols=3, fontsize=9, frameon=False, bbox_to_anchor=(0.54, 0.02))
    figs["fig1_forecast_value.png"] = fig1
    fig1.savefig(OUT / "figures" / "fig1_forecast_value.png")

    # ---------- 그림 2 ----------
    # Shows: 대전 정수장 2022년: 왼쪽 선 그래프는 가로 1~12월, 세로 원수 1000 m³당 슬러지 처리량(kg)으로 송촌·월평·신탄진 3개 선. 오른쪽은 정수장별 활성탄 연평균 주입률(mg/L) 점 그래프로 월평 1.87, 신탄진 0.17, 송촌 0.10.
    # Methods:
    # 1. 대전광역시 상수도사업본부 정수장 통계(2022) 엑셀의 원수량, 슬러지 처리량, 정수약품 시트 사용
    # 2. 슬러지: 월 처리량(톤)을 같은 달 원수 취수량으로 나눠 원수 1000 m³당 kg으로 환산
    # 3. 활성탄: 연간 사용량(kg)을 연간 원수량으로 나눠 mg/L로 환산
    # 4. 약품 사용량 셀의 덧셈식 항을 원문 주석의 순서(송촌, 월평, 신탄진)로 읽음
    mths = np.arange(1, 13)
    fig2, ax = plt.subplots(1, 2, figsize=(7.2, 3.6), layout="constrained", width_ratios=[2.2, 1])
    for p, col, mk in zip(PLANTS, ["#3B6FB6", "#B5651D", "#6B6B6B"], ["o", "s", "^"]):
        ax[0].plot(mon["월"], mon[p + "_슬러지_kg_per_1000m3"], color=col, marker=mk, ms=4, lw=1.3, label=p)
    ax[0].set_xticks(mths)
    ax[0].set_xticklabels(["%d월" % m for m in mths], fontsize=9)
    ax[0].set_ylabel("슬러지 (kg / 원수 1000 m³)")
    ax[0].set_ylim(bottom=0)
    ax[0].set_title("월별 슬러지 처리량, 2022")
    ax[0].legend(loc="upper left", ncols=3, fontsize=9)
    ax[0].grid(axis="y", color="#E3E3E3", lw=0.6)
    ax[0].set_axisbelow(True)
    yv = byp["활성탄_mg_per_L"].values
    ax[1].vlines(range(3), 0, yv, color="#BBBBBB", lw=1.2)
    ax[1].plot(range(3), yv, "o", color="#1B7F5C", ms=6)
    for i, v_ in enumerate(yv):
        ax[1].annotate("%.2f" % v_, (i, v_), xytext=(0, 6), textcoords="offset points", ha="center", fontsize=10)
    ax[1].set_xticks(range(3))
    ax[1].set_xticklabels(PLANTS)
    ax[1].set_xlim(-0.6, 2.6)
    ax[1].set_ylim(0, yv.max() * 1.25)
    ax[1].set_ylabel("활성탄 연평균 주입률 (mg/L)")
    ax[1].set_title("활성탄, 2022")
    figs["fig2_wtp_2022.png"] = fig2
    fig2.savefig(OUT / "figures" / "fig2_wtp_2022.png")
    if not keep:
        plt.close("all")
    return figs


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(Path(__file__).resolve().parent.parent / "data" / "raw"))
    ap.add_argument("--oof", required=True, help="순차 검증 예측 표 CSV")
    a = ap.parse_args()
    main(a.data, a.oof)
