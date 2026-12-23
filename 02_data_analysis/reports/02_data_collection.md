# 02 | 확보한 원본과 비어 있는 자료

2026년 12월 23일 10시 37분 49초부터 10시 43분 40초까지 한국시간으로 **436개 파일, 237,094,980바이트**를 보존했다. 조사한 25종 중 정한 범위에서 성공 17종, 부분 성공 1종, 미저장 7종이다. P0는 6종 중 5종, P1은 9종 중 8종, P2는 10종 중 5종을 확보했다. 부분 성공도 확보에 포함했다.

[원본별 다운로드 기록](../data/metadata/download_manifest.csv)에 상세 페이지, 직접 주소, 경로, 수집 시각, 범위, 바이트, SHA-256이 있다. 아래 행과 열은 CSV 원표 또는 지정한 시트·문서 표를 읽은 크기다. 날짜는 관측 기간이나 제원 기준일이다. 게시일과 측정일이 다른 경우 측정일을 썼다. 시각은 연월일시 10자리다.

| ID | 자료 | 파일 | 바이트 | 행 × 열 | 기간 또는 기준일 |
|---|---|---:|---:|---:|---|
| K01 | [통합물관리 수질 자료](https://www.data.go.kr/data/15169680/fileData.do) | 1 | 576,206 | 100 × 9 | 연월 혼재, 시계열 채택 보류 |
| K02 | [금강수계 조류현황](https://mcee.go.kr/gg/web/board/read.do?boardId=1916280&boardMasterId=715&menuId=10141) | 232 | 11,505,249 | 2,142 × 7 | 2017-05-29~2026-12-14 |
| K03 | [조류경보제 운영 매뉴얼 표 1·지점표](https://www.water.or.kr/upload/board/2026/04/20260416110044_1.pdf) | 1 | 2,531,487 | 42 × 5 | 2016-08-03~2024-11-20 |
| K04 | [날씨누리 과거관측](https://www.weather.go.kr/w/weather/land/past-obs/obs-by-element.do) | 144 | 22,185,951 | 13,104 × 6 | 2015-01-01~2026-12-16 |
| K05 | [경보 시 정수 냄새 검사](https://www.data.go.kr/data/15117560/fileData.do) | 1 | 69,049 | 972 × 8 | 2025-01-02~2025-12-29 |
| K06 | [MyWater 대청댐 일 수문](https://www.water.or.kr/kor/menu/sub.do?menuId=13_91) | 24 | 746,228 | 4,368 × 18 | 2015-01-01~2026-12-16 |
| K07 | [대청호 발령·하향·해제 공지](https://mcee.go.kr/gg/web/board/read.do?boardId=1757320&boardMasterId=237&menuId=2291) | 22 | 9,457,799 | 25 × 5 | 2025-07-31~2026-11-30 |
| K08 | [WAMIS 수질측정망 관련 정보](https://www.data.go.kr/data/15122594/fileData.do) | 1 | 140,882,790 | 358,906 × 176 | 198901~202112 (전국 월 형식) |
| K09 | [취수시설 현황](https://www.data.go.kr/data/15131378/fileData.do) | 1 | 63,568 | 541 × 9 | 2024-07 |
| K10 | [경보 시 원수 독소 검사](https://www.data.go.kr/data/15117553/fileData.do) | 1 | 54,952 | 590 × 16 | 2025-01-02~2025-12-17 |
| K11 | [경보 시 정수 독소 검사](https://www.data.go.kr/data/15117559/fileData.do) | 1 | 84,871 | 1,006 × 15 | 2025-01-02~2025-12-17 |
| K12 | [경보 시 원수 냄새 검사](https://www.data.go.kr/data/15117555/fileData.do) | 1 | 61,027 | 599 × 10 | 2025-01-02~2025-12-29 |
| K13 | [광역 정수장 제원정보](https://www.data.go.kr/data/15049844/fileData.do) | 1 | 3,880 | 42 × 7 | 2024-09-13 |
| K14 | [수문제원현황](https://www.data.go.kr/data/15083336/fileData.do) | 1 | 6,034 | 61 × 20 | 2024-12-31 |
| I01 | [전국 내륙 수질 위성 매칭 검증표](https://zenodo.org/records/23750573) | 1 | 20,527,563 | 281,598 × 11 | 2016-01-04~2024-12-30 |
| I02 | [대청댐 상류 수위·유입 연구 장부](https://data.4tu.nl/datasets/e343331b-496f-40ab-83eb-f546df6dffa6/1) | 1 | 27,860,147 | 82,441 × 20 | 2011080700~2021010100 |
| I03 | [창녕함안보 녹조 연구표](https://zenodo.org/records/21995825) | 1 | 331,096 | 400 × 139 | 2014-01-06~2022-12-12 |
| I04 | [ERA5 일 재분석](https://open-meteo.com/en/docs/historical-weather-api) | 1 | 147,083 | 4,368 × 5 | 2015-01-01~2026-12-16 |

### 범위를 읽는 법

- K02는 [게시 목록](../data/metadata/bulletins.csv) 230건 중 229건에서 현황 첨부 232개를 확보했다. 한 게시물에 첨부가 여러 개일 수 있다. [2026년 8월 26일 게시물](https://mcee.go.kr/gg/web/board/read.do?boardId=1886530&boardMasterId=715&menuId=10141)에서는 내려받을 첨부 경로를 찾지 못했다. 게시 범위는 2017년 6월 15일부터 2026년 12월 16일이다. [파일별 추출 건수](../outputs/tables/bulletin_audit.csv)는 대청호 세 지점만 집계한다. 중복 게재도 포함한다.
- K03은 운영 매뉴얼 PDF의 17·20면에서 관심 34개, 경계 8개 구간을 추출했다. 25면의 지점표는 별도 대응표에 썼다. K07은 발령문 22개에서 수역별 변경 25건을 읽었다. 보도문 전체 연혁을 확인할 독립 원장이 필요하다.
- K04는 날씨누리에서 3개 관서 × 12년 × 4요소를 읽어 일별로 펼쳤다. K06은 대청댐 3008110의 반기별 일자료다. I04는 Open-Meteo 응답의 ERA5 단일 격자다. 세 자료 모두 2026년 12월 16일까지 잘랐다.
- K01은 [압축 내부 시트 목록](../outputs/tables/archive_sheets.csv)에서 조류측정망 조사표만 표시했다. K08의 표 크기는 전국 전체다. 항목 검토 범위는 3008B 계열의 호소 열 12개다. I01은 전국 검증표이며 해당 지역의 현장값만 따로 피벗했다. [I02 시트 목록](../outputs/tables/upstream_sheets.csv)의 추가 WL_up 시트는 187,798행 × 24열, 2001-01-01 00시부터 2022-06-04 21시까지다. I03은 다른 수계의 설계 비교용이다.

### 저장하지 않은 7종

| ID와 경로 | 사유와 대안 |
|---|---|
| [K15 조류경보](https://www.data.go.kr/data/15126738/openapi.do) | 인증키가 없어 K02를 사용했다. 물환경정보시스템 직접 요청의 차단 응답을 우회하지 않았다. 원 DB의 세포수 단위와 코드 적용 기간을 대조해야 한다. |
| [K16 수질 DB](https://www.data.go.kr/data/15081073/openapi.do) | 인증 대기. K08과 I01은 다른 망의 월 자료와 연구 표본으로 제한된다. |
| [K17 방류수 수질](https://www.data.go.kr/data/15099032/openapi.do) | 인증 대기. K06은 수량을 제공하며 방류수 성분을 알 수 없다. |
| [K18 슬러지](https://www.data.go.kr/data/15064529/fileData.do) | [공개 조회](https://opendata.kwater.or.kr/pubdata/waterWays/csv_Sludge.do?fcode=1900000057&stdt=202501&eddt=202512)에서 헤더만 있는 51바이트 응답을 받았다. 천안·청주 관리번호와 조회용 시설코드가 같은지 미확인이다. [K-water 안내](https://opendata.kwater.or.kr/open/data/list/view.do?seqNo=301)와 대조 후 승인 API를 사용한다. |
| [K19 국가 녹조 예측](https://mcee.go.kr/home/web/board/read.do?boardId=1861480&boardMasterId=939&menuId=10598) | 공개 계획과 안내는 확인했다. 같은 발표일·마감시각·목표일의 예보 원본 이력을 확보하지 못했다. |
| [I05 NASA POWER](https://power.larc.nasa.gov/docs/services/api/temporal/daily/) · [I06 NOAA GSOD](https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/2024/47133099999.csv) | 기상 대체 경로만 조사했다. K04와 I04를 이미 확보했고 현지 태양시·UTC 차이와 관서별 연속성 검증이 필요해 수집 범위에서 제외했다. 다운로드 실패로 세지 않았다. |

### 수집 재현과 변경 감지

[수집 코드](../src/download_data.py)는 목록의 HTTPS 주소를 순차 처리한다. 공공데이터포털의 다운로드 제한을 확인하고 수동 확인이 필요하면 중지한다. 일시적 오류에는 GET 재시도를 두며, 검사한 임시 파일만 원본으로 전환한다. 같은 경로가 있으면 크기·해시 검증을 거치며 덮어쓰지 않는다. 다른 경로에 같은 해시가 있어도 중단한다.

저장된 원본으로 전체 재실행을 확인했다. 별도 표본 재요청에서 K02 첨부와 K04 HTML 각 1건은 해시가 같았다. K06의 2015년 상반기 엑셀은 바이트가 달랐고 표 181행 × 18열을 다시 읽어 값과 열 순서가 같음을 확인했다. 새로 받은 파일은 로컬 수집 기록에 분리한다. 변경 경고가 나면 해당 표의 값과 기간을 대조해야 한다. 모든 원본의 재요청 시험을 뜻하지 않는다.

[인증 후 수집 방법](../README.md) · [자료별 품질](03_data_quality.md) · [이용 조건](../data/metadata/licenses.md)
