"""조사 원장. 여섯 점수는 적합성·품질·접근성·시공간·결합·최신성의 검토 의견이다."""

import pandas as pd

from optional_api import BASE, ENDPOINTS
from utils import META, save

# 행별 구분, 기관, 설명, 목적, 변수, 주기, 수정 근거, 시간·공간·관측 단위, 키, 한계, 대안, 점수
ROWS = """K01|P2|국립환경과학원|통합물관리 수질 자료|원표 구조 대조|측정망코드·항목·회차|1회|2026-11-05|월·회차|전국|항목|측정망+연월+회차|100행 조사표에 대상 G 코드 없음|K02|15 5 15 3 4 5
K02|P0|금강유역환경청|금강수계 조류현황|세포수 정답과 직전 수온|조사일·남조류·chl-a·수온|주간·수시|2026-12-16 게시|채수일|대청호 3곳|지점·채수·판본|수역+조사일+게시일|연도 오류와 공백, 공표 지연|K15|30 16 14 14 10 10
K03|P0|환경부·국립환경과학원|조류경보제 운영 매뉴얼 표 1·지점표|과거 상태·코드 복원|관심·경계 구간, 좌표|개정 시|2025-08 판|일 구간|대청호 3곳|지점·단계·기간|지점+시작일|시각·당시 공개 이력 미수록|K07 및 연차보고서|30 18 15 14 9 6
K04|P0|기상청|날씨누리 과거관측|선행 기상 집계|기온·강수·풍속·일조|일|최종 수정일 미확인|일|대전·청주·보은|기상대·일|관서+일자|강수 공란, 위치 이력 미검증|ASOS API·I04|28 15 15 14 9 10
K05|P1|한국수자원공사|경보 시 정수 냄새 검사|정수 시료 분포 확인|지오스민·2-MIB|연|2026-09-15|채수일|전국 정수|검사|지점+채수일+시설 필요|같은 행 반복, 시설 식별 불가|K12 또는 운영기록|19 10 15 6 4 8
K06|P0|한국수자원공사|MyWater 대청댐 일 수문|유입·방류·강우 시차|수위·저수율·강우·유입·총방류|일|최종 수정일 미확인|일|대청댐|댐·일|3008110+일자|댐 공통, 과거 판본 시각 미확인|수문 API·I02|29 19 15 14 10 10
K07|P0|금강유역환경청|대청호 발령·하향·해제 공지|최근 상태 변화 복원|발효일시·수역·단계|사건별|2026-11-30 마지막 발효|시각|대청호 3곳|수역·변경|수역+효력시각|누락 공지 가능성, 배포일과 차이|연차보고서|30 17 14 10 10 10
K08|P1|한강홍수통제소|WAMIS 수질측정망 관련 정보|영양염 과거 배경|측정년월·TN·TP·DO·수온|1회|2023-09-18|월 등|전국 중 대청댐 6곳|시설·기간|B코드+연월+구분|반복 열, 음수 기호, 월 집계|K16·I01|24 13 15 7 6 3
K09|P2|한국수자원공사|취수시설 현황|취수장 계통 식별|수원·취수장·용량|1회|2025-09-08|시점|전국|취수시설|행정구역+취수장|시설 명칭에 의한 추정 위험|K13|15 15 15 6 5 4
K10|P1|한국수자원공사|경보 시 원수 독소 검사|경보기 원수 독소 범위|마이크로시스틴 6종·취수장|연|2026-09-22|채수일|전국 원수|검사|취수장+채수일+시료 필요|발령 후 편의표본, 시료 구분 필요|K15 외 별도 원표|22 14 15 7 6 8
K11|P1|한국수자원공사|경보 시 정수 독소 검사|처리 후 표본 점검|마이크로시스틴 6종|연|2026-09-14|채수일|전국 정수|검사|사업자+지점+채수일+시료 필요|수역별 원수와 일대일 불가|사업자 자료|18 13 15 6 5 8
K12|P1|한국수자원공사|경보 시 원수 냄새 검사|원수 부하 관련 표본|취수장·지오스민·2-MIB|연|2026-09-04|채수일|전국 원수|검사|취수장+채수일+시료 필요|헤더 이동 의심, 실제 열 순서 검토|운영기록|21 7 15 7 5 8
K13|P2|한국수자원공사|광역 정수장 제원정보|전처리 시설 추적|관리번호·정수용량·전처리|수정 시|2026-10-06|시점|전국|정수장|관리번호|실제 처리량 없음|지자체 정수장 대장|16 15 15 6 5 5
K14|P1|한국수자원공사|수문제원현황|댐 이름과 용량 대조|하천·상시만수위·총저수용량|기준일별|2026-08-27|시점|전국|댐|댐 이름+하천|조정지 구별, 일변동 없음|K06|20 15 15 8 7 5
I01|P1|Lee·Kim / Zenodo|전국 내륙 수질 위성 매칭 검증표|대청댐 현장값만 추출|ptNo·obs_date·parameter·y_true|연구판|2026-11-11 v4|비정기|한국 내륙|지점·일·항목|B코드+관측일+항목|위성일 선택편향, 모형값 섞임|K16|24 16 15 10 7 6
I02|P2|Koo / 4TU|대청댐 상류 수위·유입 연구 장부|시간 해상도 보완|date_o·RWL·INF·RF·수위|연구판|2025-03-25|시간|대청댐 상류|시각·관측소|시각+지점|공백 기호, 연구판 고정|K06|19 13 15 8 7 3
I03|P2|Zenodo 연구팀|창녕함안보 녹조 연구표|변수 설계 비교|Cyano·HAB_alarm·Chla·Q|연구판|2026-08-18|주별|낙동강|보·주|자체 날짜|타 수계, 대청호 결합 불가|K02|12 13 15 3 0 4
I04|P1|ECMWF / Open-Meteo|ERA5 일 재분석|단파복사·기상 교차 확인|일사·기온·강수·최대풍속|일|갱신일 미확인|일 KST|36.5N 127.5E 격자|격자·일|격자+일|재분석 지연과 공간 평균|K04 일조시간은 다른 지표|23 17 15 11 8 9
K15|P0|국립환경과학원|조류경보제 조회서비스|장기 채수 보강|chckDe·iemWtrtp·iemBgalageCellCo|실시간 명세|2024-03-06|검사별|전국 경보망|지점·검사|G코드+검사일|키 필요, 명세상 100mL 표기 대조|K02|30 - 7 10 9 8
K16|P1|국립환경과학원|수질 DB 측정망|영양염·수층 확인|ptNo·wmcymd·itemTn·itemTp|조회형|2023-05-19|검사별|전국 수질망|검사·회차|B코드+검사일+회차|키 필요, G망과 다름|K08·I01|25 - 7 9 6 7
K17|P2|한국수자원공사|다목적댐 방류수 수질|댐 방류수 대조|수온·탁도·DO·TP|월|2025-08-22|월|다목적댐|댐·월|댐코드+월|키 필요, 취수원과 다름|K16|16 - 7 7 5 7
K18|P2|한국수자원공사|광역정수장 슬러지 처리실적|처리량 확장|시설·입력연월·케이크량|월 자료|2026-05-07|월|광역정수장|시설·처리월|fcode+연월+방법|2025년 천안·청주 관리번호 조회는 표제만 반환, 코드 동등성 미확인|운영기관 확인|16 - 5 5 3 6
K19|P2|국립환경과학원|국가 녹조 예측 원발표본|같은 시각의 외부 비교|발행일·대상일·예보등급|월·목 계획|2026-05 운영계획|7일 예측|대청호 등|발행·지점·대상일|발표시각+지점+유효일|계획서만 확인, 원발표 전체 이력 경로 미확인|B0 유지 기준선|26 - 3 6 5 7
I05|P2|NASA POWER|일별 대기·복사|기상 대체 경로|T2M·PRECTOTCORR·WS2M·단파|일|미확인|일 LST|대청호 인근 격자|격자·일|위경도+일|태양시·지연, I04와 중복 목적|I04|19 - 15 9 6 8
I06|P2|NOAA NCEI|GSOD 지상 일요약|국외 기상 교차대조|TEMP·PRCP·WDSP|일|미확인|일 UTC|대전·청주|역·일|WMO 대응+일|보은 2024·대전 2026 경로 404, 단위 변환 필요|K04|18 - 14 7 6 6"""
EXTRA = {
    "K19": (
        "https://mcee.go.kr/home/web/board/read.do?boardId=1861480&boardMasterId=939&menuId=10598",
        "https://www.korea.kr/common/download.do?fileId=198450138&tblKey=GMN",
    ),
    "I05": (
        "https://power.larc.nasa.gov/docs/services/api/temporal/daily/",
        "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M,PRECTOTCORR,WS2M,ALLSKY_SFC_SW_DWN&community=AG&longitude=127.53&latitude=36.41&start=20240501&end=20240502&format=JSON",
    ),
    "I06": (
        "https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ncdc%3AC00516",
        "https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/2024/47133099999.csv",
    ),
}


def main():
    m = pd.read_csv(META / "download_manifest.csv")
    q = pd.read_csv(META / "data_quality.csv").set_index("id")
    records = []
    for row in ROWS.splitlines():
        (
            k,
            rank,
            provider,
            title,
            use,
            fields,
            freq,
            modified,
            unit,
            space,
            obs,
            key,
            caveat,
            alternative,
            ratings,
        ) = row.split("|")
        got = k in q.index
        api = k in ENDPOINTS
        reg = "필요" if api else "미확인" if k == "K19" else "불필요"
        if got:
            ex = m[m.id == k].iloc[0]
            detail, url = ex.detail, ex.url
            path = (
                ex.path
                if q.loc[k, "files"] == 1
                else ex.path.rsplit("/", 1)[0]
                if k != "K04"
                else "data/raw/kma"
            )
            size, n, cols, period, fmt = q.loc[k, ["bytes", "rows", "cols", "period", "encoding"]]
            state = "부분 성공" if k == "K02" else "성공"
        else:
            if api:
                route, _, num = ENDPOINTS[k]
                detail, url = (
                    f"https://www.data.go.kr/data/{num}/"
                    + ("fileData.do" if k == "K18" else "openapi.do"),
                    BASE + route,
                )
            else:
                detail, url = EXTRA[k]
            path = "미저장"
            size = n = cols = "미확인"
            state = (
                "실패·빈 응답"
                if k == "K18"
                else "인증 대기"
                if api
                else "미확보"
                if k == "K19"
                else "대체 경로만 확인"
            )
            period = {
                "K19": "2026.05~10 계획",
                "I06": "2024 표본 경로",
                "I05": "2024-05 표본 경로",
            }.get(k, "미확인")
            fmt = {
                "K15": "XML",
                "K18": "CSV/API",
                "K19": "원본 형식 미확인",
                "I05": "JSON",
                "I06": "CSV",
            }.get(k, "JSON/XML")
        lic = (
            "이용허락범위 제한 없음"
            if k
            in ["K01", "K05", "K08", "K09", "K10", "K11", "K12", "K13", "K14", "K16", "K17", "K18"]
            else "공공누리 1유형"
            if k == "K15"
            else "CC BY 4.0"
            if k in ("I01", "I02", "I03", "I04")
            else "출처 인용·원 제공자 조건"
            if k == "I05"
            else "해당 원본 재배포 조건 미확인"
        )
        redist = (
            "출처·변경 명시 등 조건부"
            if lic in ["CC BY 4.0", "공공누리 1유형"]
            else "포털상 제한 없음"
            if lic == "이용허락범위 제한 없음"
            else "미확인·보류"
        )
        scores = [int(x) if x != "-" else None for x in ratings.split()]
        assert len(scores) == 6 and all(
            x is None or 0 <= x <= limit for x, limit in zip(scores, [30, 20, 15, 15, 10, 10])
        )
        records.append(
            {
                "id": k,
                "priority": rank,
                "dataset": title,
                "provider": provider,
                "country": {
                    "I01": "한국/Zenodo",
                    "I02": "한국/네덜란드",
                    "I03": "한국/Zenodo",
                    "I04": "유럽/국제",
                    "I05": "미국",
                    "I06": "미국",
                }.get(k, "한국"),
                "detail": detail,
                "download_example": url,
                "description": title + " · " + space + " " + obs,
                "usage": use,
                "variables": fields,
                "format": fmt,
                "bytes": size,
                "period": period,
                "cycle": freq,
                "updated_or_basis": modified,
                "time_unit": unit,
                "spatial_unit": space,
                "observation": obs,
                "rows": n,
                "cols": cols,
                "join_key": key,
                "free": "비상업 연구 무료"
                if k == "I04"
                else "이력 미확인"
                if k == "K19"
                else "무료 범위",
                "registration": reg,
                "api_key": "API 필요·화면 불필요" if k == "K18" else reg,
                "license": lic,
                "redistribution": redist,
                "status": state,
                "path": path,
                "limits": caveat,
                "alternative": alternative,
                "fit30": scores[0],
                "quality20": scores[1] if got else "미검증",
                "access15": scores[2],
                "coverage15": scores[3],
                "join10": scores[4],
                "freshness10": scores[5],
                "total100": sum(scores) if got else "보류",
                "verified_subtotal80": sum(scores[:1] + scores[2:]),
                "rationale": f"{rank} {use} / "
                + (f"{n}행, " + str(q.loc[k, "status"]) if got else "품질 미검증")
                + f" / {space} {unit} / {key} / {freq} / {caveat}",
            }
        )
    assert set(q.index) == {r["id"] for r in records if r["path"] != "미저장"}
    save(pd.DataFrame(records), META / "data_catalog.csv")


if __name__ == "__main__":
    main()
