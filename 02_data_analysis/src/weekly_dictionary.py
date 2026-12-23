"""주별 통합표에서 각 열의 출처, 단위, 이용 가능 범위를 기록한다."""

import pandas as pd

from utils import META, save

FIELDS = {
    "site_id": ("대청호 경보 지점명", "지점", "K02·03"),
    "issue_at": ("매주 월요일 발행 기준시각", "KST", "달력"),
    "season_sin": ("연초부터의 경과일을 해당 연도 길이로 나눈 주기의 사인", "무차원", "달력"),
    "season_cos": ("같은 연중 주기의 코사인", "무차원", "달력"),
    "g_code": ("매뉴얼의 경보 지점 코드, 과거 유효기간 미상", "코드", "K03"),
    "lat": ("경보 지점 북위", "도", "K03"),
    "lon": ("경보 지점 동경", "도", "K03"),
    "station": ("대응 기상관서 후보", "관서 번호", "K04"),
    "state_asof": ("발행 직전 일요일 말 복원한 단계", "0 미발령, 1 관심, 2 경계", "K03·07"),
    "state_t7": ("다음 주 월요일 직전 복원한 단계", "0 미발령, 1 관심, 2 경계", "K03·07"),
    "source": ("발행 직전 단계 복원 근거", "자료 ID", "K03·07"),
    "target_date": ("발행일에서 7일 뒤인 목표일", "KST 일자", "달력"),
    "target_cells": ("목표창 내 유효 유해남조류 세포수", "세포/mL", "K02"),
    "target_sample_date": ("선택된 목표 채수일", "KST 일자", "K02"),
    "target_available_at": ("정답 최초 게시일 말", "KST", "K02"),
    "lead_days": ("발행일에서 목표 채수일까지 일수", "일", "K02"),
    "target_file": ("정답의 최초 게시 파일", "파일명", "K02"),
    "sample_date": ("최근 공개 세포수의 채수일", "KST 일자", "K02"),
    "source_record_id": ("최근 공개 세포수의 출처", "파일명", "K02"),
    "water_temp_mean2": ("최근 공개된 유효 수온 두 건의 평균, 시간 간격 가변", "°C", "K02"),
    "target_band": ("목표 채수 구간", "0 <1천, 1 ≥1천 및 <1만, 2 ≥1만 세포/mL", "K02"),
    "last_band": ("최근 공개 채수 구간", "target_band와 동일", "K02"),
    "level_last": ("D−2 댐 수위", "EL.m", "K06"),
    "level_change": ("D−2 수위에서 D−9 수위를 차감", "m", "K06"),
}
DAILY = {
    "air_temp": ("기온 평균", "°C", "K04"),
    "rain": ("원열 강수량 합", "mm", "K04"),
    "rain_checked": ("월합 대조 후 강수량 합", "mm", "K04"),
    "wind": ("풍속 평균", "m/s", "K04"),
    "sunshine": ("일조시간 합", "시간", "K04"),
    "inflow": ("댐 유입량 평균", "m³/s", "K06"),
    "outflow": ("댐 총방류량 평균", "m³/s", "K06"),
    "storage_pct": ("댐 저수율 평균", "%", "K06"),
    "dam_rain": ("댐 강우량 합", "mm", "K06"),
    "era_solar": ("재분석 단파 일사량 합", "MJ/m²", "I04"),
    "era_rain": ("재분석 강수량 합", "mm", "I04"),
    "era_temp": ("재분석 기온 평균", "°C", "I04"),
}


def write_dictionary(frame, inputs):
    fields = FIELDS.copy()
    for stem, label, unit in [
        ("cells", "유해남조류 세포수", "세포/mL"),
        ("water_temp", "현장 수온", "°C"),
        ("chla", "클로로필 a", "mg/m³"),
    ]:
        fields[stem + "_last"] = ("최근 공개 " + label, unit, "K02")
        fields[stem + "_age_days"] = (label + " 채수일부터 발행일까지", "일", "K02")
        fields[stem + "_available_at"] = (label + "의 최초 게시일 말", "KST", "K02")
    for stem, (label, unit, code) in DAILY.items():
        fields[stem + "_days"] = ("D−8~D−2 " + label + "의 유효 관측 일수", "일", code)
        for suffix, span in [("", "D−8~D−2"), ("_prev", "D−15~D−9"), ("_lag2", "D−22~D−16")]:
            fields[stem + "_7d" + suffix] = (span + " " + label, unit, code)
    rows = []
    for col in frame:
        label, unit, code = fields[col]
        if col in ("site_id", "issue_at"):
            role = "결합 키"
        elif col.startswith("target_") or col in ("state_t7", "lead_days"):
            role = "정답·평가 전용"
        elif col in ("source_record_id", "sample_date") or col.endswith("_available_at"):
            role = "시점·출처 검산"
        elif col in inputs:
            role = "입력 후보"
        elif col in ("lat", "lon", "g_code", "station"):
            role = "공간 대응 후보"
        else:
            role = "회고 분석"
        rows.append([col, str(frame[col].dtype), label, unit, code, role])
    save(
        pd.DataFrame(rows, columns=["field", "type", "definition", "unit", "source", "role"]),
        META / "weekly_dictionary.csv",
    )
