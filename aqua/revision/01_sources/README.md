# 01 · 확인 가능한 게시 기록과 판본 충돌

[기존 원본](../../01_inventory/verified_sources.csv) 445개, [가공표](../../01_inventory/processed_snapshot.csv) 12개와 추가 연차 관측표의 지문을 확인했다. 2026년 12월 29일 [금강청 현황표](https://www.mcee.go.kr/gg/web/board/list.do?boardMasterId=715&menuId=10141) 목록 231건 중 보관한 230건은 등록 날짜가 모두 같았다. 마지막 12월 24일 공지는 평가에서 분리했다. [보도자료](https://www.mcee.go.kr/gg/web/board/list.do?boardMasterId=237&menuId=2290)의 제목에서 ‘대청호’와 ‘조류경보’를 검색해 합쳤다. [수집 당시 목록](board_index.csv)은 게시물 번호·날짜·검색어·제목 표지만 담는다. [목록 수집기](../src/board_index.py)는 별도 경로에만 쓴다.

2025~2026년 제목에서 해당 수역의 경보·발령·해제를 확인한 공지 22건은 모두 보관 원문과 연결됐다. 발효일·지점·단계 25건이 일치했다. [회남 9월 30일](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1825360&boardMasterId=237&menuId=2290)과 [문의 10월 2일](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1825370&boardMasterId=237&menuId=2290) 하향은 두 건 모두 2025년 12월 3일 등록됐다. 후자는 요일 표기와 달력도 달라 숫자 날짜를 보존했다. 2025년 1월 시작은 전년도 말 이력에 따라 미발령으로 가정했다. 매주 알려진 공지 중 발효일이 가장 늦은 것을 적용했다.

| year | site_id | n | board_difference | distribution_difference | unconfirmed_start |
| --- | --- | --- | --- | --- | --- |
| 2025 | 문의 | 51 | 9 | 0 | 30 |
| 2025 | 추동 | 51 | 1 | 0 | 33 |
| 2025 | 회남 | 51 | 9 | 0 | 31 |
| 2026 | 문의 | 49 | 0 | 0 | 0 |
| 2026 | 추동 | 49 | 0 | 0 | 0 |
| 2026 | 회남 | 49 | 0 | 0 | 0 |

[공식 단계 차이](stage_sensitivity.csv)의 두 열은 발효 상태를 이미 안다고 본 기존 입력과 각각 게시판 등록일 말, 문서상 배포일 말까지 아는 상태의 차이다. 첫 공지 전의 미발령 가정은 마지막 열에 따로 셌다. 2017~2024년에는 동등한 등록 목록을 확보하지 못했다. 특히 2024년 제목 검색은 결과가 없었다. [연차 일수 대조](duration_checks.csv)에서 매뉴얼과 연차 24개 중 8개, 수자원공사 27개 중 2개 지점·연도가 달랐다. 제목·일수 일치는 누락된 전환이 없다는 보장이 아니다.

## 같은 내용이 다르게 적힌 경우

| year | status | quotes |
| --- | --- | --- |
| 2025 | ambiguous_format | 1 |
| 2025 | match | 32 |
| 2025 | press_only | 18 |
| 2025 | source_conflict | 1 |
| 2026 | match | 31 |
| 2026 | press_conflict | 2 |
| 2026 | press_only | 2 |
| 2026 | source_conflict | 1 |

[인용 횟수](source_comparison.csv)는 같은 채수의 재인용을 포함한다. 2026년 [7월 13일 회남](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1878650&boardMasterId=237&menuId=2290)은 현황표와 발령문이 달랐다. 11월 16일 회남은 [첫 발령문](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1909630&boardMasterId=237&menuId=2290)과 [후속 발령문](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1911920&boardMasterId=237&menuId=2290)의 숫자가 서로 달랐다. 둘 다 농도 등급은 같다. 2025년에 표기가 모호한 1건도 보완 정답에서 제외했다. [10월 문의](https://www.mcee.go.kr/gg/web/board/read.do?boardId=1899320&boardMasterId=237&menuId=2290) 두 건은 발령문에만 있어 민감도 분석용으로 격리했다.

[2026년 현황표 정답 확보율](label_coverage.csv)은 미발령 29/95, 관심 23/26, 경계 20/26이다. 관측된 비율을 연중 발생률로 쓰지 않는다. [MyWater 자료실](https://www.water.or.kr/kor/board/index.do?bid=BD_00022&menuId=15_153_157&mode=list)에서 현재 확인한 최신 연차 채수보고서는 2024년판이다. 2025~2026년 채수대장 전체, 최초 공개와 정정 시각, 게시 전 열람 이력은 미확보다. 보관본은 현재 확보한 판본이며 과거 각 시각의 원본 보존을 보장하지 않는다.
