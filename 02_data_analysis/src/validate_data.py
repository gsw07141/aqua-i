"""파일 무결성, 자료 단위, 필드별 프로파일과 분석 범위를 기록한다."""

import re

import numpy as np
import pandas as pd

from alerts import historical, press, read_bulletins
from auxiliary import archive, study, treatment, upstream, wamis
from download_data import check
from preprocess import dam, era, weather
from utils import META, RAW, ROOT, TABLE, digest, log, manifest, save


def files():
    records = manifest()
    assert set(records) == {
        p.relative_to(ROOT).as_posix()
        for p in RAW.rglob("*")
        if p.is_file() and p.suffix != ".part"
    }
    for path, row in records.items():
        p = ROOT / path
        assert p.stat().st_size == int(row["bytes"]) and digest(p) == row["sha256"], path
        check(p, p.suffix[1:])
    log("원본 해시와 구조 검증 %d건", len(records))


def main():
    files()
    man = pd.DataFrame(manifest().values()).astype({"bytes": int})
    quality = []
    summary = []
    dictionary = []

    def profile(code, frame, scope, key, period, shape=None, encoding="UTF-8", status="참고용"):
        d = frame.copy()
        subset = man[man.id == code]
        if shape is None:
            shape = d.shape
        summary.append(
            {
                "id": code,
                "files": len(subset),
                "bytes": subset.bytes.sum(),
                "rows": shape[0],
                "cols": shape[1],
                "period": period,
                "encoding": encoding,
                "scope": scope,
                "profile_rows": len(d),
                "profile_cols": d.shape[1],
                "duplicate_rows": d.duplicated().sum(),
                "key": "+".join(key),
                "duplicate_keys": d.duplicated(key).sum() if key else None,
                "missing": d.isna().sum().sum(),
                "status": status,
            }
        )
        for c, s in d.items():
            isnum = pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)
            q1 = q3 = iqr = None
            if isnum and s.notna().any():
                q1, q3 = s.quantile([0.25, 0.75])
                iqr = ((s < q1 - 1.5 * (q3 - q1)) | (s > q3 + 1.5 * (q3 - q1))).sum()
            # 상세주소·기관별 관리 식별자 등은 원본 내부에서만 조회
            sample = (
                "원본 참조"
                if re.search("주소|위치|등록|변경|일련|file|사용자|연락|성명", str(c))
                else "/".join(s.dropna().astype(str).unique()[:2])[:70]
            )
            quality.append(
                {
                    "id": code,
                    "field": c,
                    "dtype": str(s.dtype),
                    "rows": len(s),
                    "n_unique": s.nunique(),
                    "nulls": s.isna().sum(),
                    "null_pct": s.isna().mean() * 100,
                    "iqr_flags": iqr,
                    "minimum": s.min() if isnum else None,
                    "maximum": s.max() if isnum else None,
                    "sample": sample,
                }
            )
            dictionary.append((code, c, str(s.dtype), *meaning(c, code)))
        log("프로파일 %s %s", code, d.shape)

    def span(x):
        return str(x.min())[:10] + "~" + str(x.max())[:10]

    a = archive()
    profile(
        "K01",
        a,
        "수질 데이터 51시트 중 조류측정망 조사 자료 시트. 설명서·코드북 별도",
        [],
        "연월 혼재, 시계열 채택 보류",
        encoding="ZIP/XLSX",
        status="G 조사값 미확인",
    )
    b = read_bulletins()
    profile(
        "K02",
        b,
        "대청호 3지점 조사일마다 재게재 포함, 파일·게시일 포함 7열",
        ["site", "date"],
        span(
            pd.to_datetime(
                b.date[b.date.str[:4].eq(b.published.dt.year.astype(str))].str.rstrip("."),
                format="%Y.%m.%d",
            )
        ),
        encoding="HWP UTF-16LE / HWPX XML",
        status="조사일·공개일 분리",
    )
    h = historical()
    profile(
        "K03",
        h,
        "표 1 대청호 구간만",
        ["site", "start"],
        span(h.start)[:10] + "~" + str(h.end.max())[:10],
        encoding="PDF",
        status="사후 단계",
    )
    w = weather()
    profile(
        "K04",
        w.iloc[:, :6],
        "3개소 일자별 4요소, 마지막 해 12/16 마감",
        ["station", "date"],
        span(w.date),
        encoding="HTML UTF-8",
        status="강수 공란 주의",
    )
    d = dam()
    profile(
        "K06",
        d,
        "대청댐 상세 일자료",
        ["date"],
        span(d.date),
        encoding="XLSX",
        status="공통 회고 보조",
    )
    p = press()
    profile(
        "K07",
        p,
        "보도문별 복수 수역 전개",
        ["site", "effective"],
        span(p.effective),
        encoding="HWPX XML",
        status="최근 공지 기반 복원",
    )
    n, m, begin, end, v = wamis()
    profile(
        "K08",
        v,
        "전국 원본 중 대청댐 6개소 M·E 12열 프로파일",
        ["code", "period", "type"],
        begin + "~" + end + " (전국 월 형식)",
        (n, m),
        "CP949",
        "수층·연도 구분 후 월별",
    )
    for code, name in [("K09", "intake"), ("K13", "plants"), ("K14", "dams")]:
        f = pd.read_csv(RAW / (name + ".csv"), encoding="utf-8-sig" if code == "K09" else "cp949")
        profile(
            code,
            f,
            "전국 시설 제원",
            [f.columns[0]] if code != "K09" else list(f.columns[:2]),
            {"K09": "2024-07", "K13": "2024-09-13", "K14": "2024-12-31"}[code],
            encoding="UTF-8 BOM" if code == "K09" else "CP949",
        )
    checks = []
    for code, name, f, local in treatment():
        day = f.iloc[:, -7 if "toxins" in name else -3]
        profile(
            code,
            f,
            "전국 검사 원표" + (" · 헤더 오류 보존" if code == "K12" else ""),
            [],
            span(day),
            encoding="CP949" if "toxins" in name else "UTF-8 BOM",
            status="시설 연결 보류",
        )
        checks.append(
            [
                code,
                len(local),
                local.duplicated(["site", "sample_date"]).sum(),
                local.before_issue.sum(),
                span(local.sample_date),
            ]
        )
    save(
        pd.DataFrame(
            checks,
            columns=["id", "local_n", "extra_same_site_day", "sample_before_issue", "period"],
        ),
        TABLE / "treatment_checks.csv",
    )
    f, local = study()
    profile(
        "I01",
        f,
        "전국 지점·날짜·항목 원표, 모형 추정 제외",
        ["ptNo", "obs_date", "parameter"],
        span(f.obs_date),
    )
    hourly = upstream().replace(r"^\s*$", np.nan, regex=True)
    hourly = hourly.apply(pd.to_numeric, errors="coerce")
    profile(
        "I02",
        hourly,
        "Sheet1. WL_up은 별도 시트표 참조",
        ["date_o"],
        span(hourly.date_o),
        encoding="XLSX",
    )
    haw = pd.read_csv(RAW / "haw.csv")
    profile("I03", haw, "창녕함안보 비교 전용", ["date"], span(haw.date))
    e = era()
    profile(
        "I04",
        e,
        "단일 격자 일자료",
        ["date"],
        span(e.date),
        encoding="JSON UTF-8",
        status="재분석 회고 전용",
    )
    save(pd.DataFrame(summary).sort_values("id"), META / "data_quality.csv")
    save(pd.DataFrame(quality), TABLE / "column_profile.csv")
    save(
        pd.DataFrame(dictionary, columns=["id", "field", "type", "definition", "unit"]),
        META / "data_dictionary.csv",
    )


def meaning(c, code):
    if code == "I03" and c in ("Temp", "Cyano", "Chla"):
        return {"Temp": "수온", "Cyano": "남조류", "Chla": "클로로필a"}[c], "저자 정의 확인 필요"
    if isinstance(c, str) and c in UNITS:
        return UNITS[c]
    if code == "I02" and str(c).isdigit():
        return "상류 수위 관측소 " + str(c), "수위 원단위 확인 필요"
    if code == "I03" and "_" in c:
        return "타 유역 지점·수질 연구 변수 " + c, "저자 코드북 대조 필요"
    if code in ("K10", "K11", "K12", "K05") and ("시스틴" in c or "검사결과" in c):
        return c + " 원표 기준" + (
            " (원수 헤더 주의)" if code == "K12" else ""
        ), "검출한계·단위 확인 필요"
    if re.search("[가-힣]", str(c)):
        return c + (" (헤더·값 불일치 검토)" if code == "K12" else ""), "표제 참조 또는 미확인"
    return c + " (비교 원자료)", "미확인"


UNITS = {}
for unit, fields in {
    "°C": "wt_raw=수온원문 water_temp=수온 air_temp=일평균기온 era_temp=격자평균기온 Temp=수온",
    "mg/m³": "chla_raw=클로로필a원문 chla=클로로필a Chla=클로로필a",
    "세포/mL": "cells_raw=유해남조류수와우점종 Cyano=남조류",
    "mg/L": "tn=총질소 tp=총인 do=용존산소 ss=부유물질 TN=총질소 TP=총인 SS=부유물질 DO=용존산소",
    "EL.m": "level=댐수위 tailwater=방수로수위 RWL=저수위",
    "백만m³": "storage=저수량",
    "%": "storage_pct=저수율",
    "mm": "rain=일강수량 dam_rain=댐강우량 era_rain=격자강수량 RF=강우",
    "시간": "sunshine=일조시간 hour_kst=경보효력시각",
    "m/s": "wind=평균풍속 era_wind=격자최대풍속",
    "MJ/m²": "era_solar=격자단파일사량",
    "m³/s": "inflow=유입량 local_inflow=자체유입 yongdam_release=용담방류 outflow=총방류 power=발전 gate=수문 maintenance=하천유지 fish=어도방류 spillway=보조여수로 daejeon=대전도수로 cheongju=청주생공 irrigation=청주농업환경 INF=유입량",
    "일": "published=게시일 date=조사일·관측일 start=단계시작 end=단계마지막날 effective=발효일 obs_date=현장관측일 delta_days=위성과관측일차",
    "식별·범주": "file=첨부파일 site=수역 stage=발령단계 source=근거면 board_id=게시물번호 station=기상관서 code=수질코드 name=지점명 admin_code=행정코드 type=집계단위 ptNo=관측지점 st_type=망유형 parameter=수질항목 val_fold=검증분할",
    "연월·연도": "period=수질집계기간",
    "YYYYMMDDHH": "date_o=수문시각",
    "항목별 상이": "y_true=현장값 y_pred=예측값 mu_pred=모형중심 sigma_pred=모형불확실성 sigma_cal=보정불확실성",
    "무차원": "ph=산성도",
}.items():
    for part in fields.split():
        k, v = part.split("=")
        UNITS[k] = (v, unit)

if __name__ == "__main__":
    main()
