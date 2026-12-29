# 실행 및 검증

실행 위치는 저장소 안의 `aqua/`다. 기존 분석은 그대로 두고 별도 디렉터리에서 읽는다. [단계별 통과 조건](../00_plan/protocol.json)은 평가 전에 정했다.

## 완성본 확인

```bash
python3 run.py verify-shared
python3 run.py verify
```

첫 명령은 Python 3.12 표준 라이브러리만으로 Git에 포함된 자료의 지문을 대조한다. 두 번째는 개인 작업본의 비공개 입력·결과와 브라우저용 파일까지 확인한다. 각각 00~09의 PASS와 마지막 연결 확인 메시지를 출력한다. 원본이 없는 Git 복제본은 첫 명령을 사용한다.

[실행 이력](progress.jsonl)은 단계 상태, 통과 조건, 시각과 지표를 기록한다. 각 단계의 `gate.json`에는 산출물별 SHA-256도 있다. 이전 단계 확인이 실패하면 다음 단계는 실행하지 않는다. 오류가 난 실행은 REVIEW를 남기고 중단한다. 원인과 생성 결과를 대조한 뒤 같은 단계를 다시 실행한다. 07의 평가 예측이 만들어지면 00~06은 기존 기록을 대조해 재사용하고, 07은 같은 예측을 읽는다. 재선정이 필요하면 새 작업 트리에서 연구 목표와 평가 기간을 다시 정한다.

## 재현에 필요한 입력

- 01단계 [원본 대조표](../01_inventory/verified_sources.csv)와 [가공표 대조표](../01_inventory/processed_snapshot.csv)에 기록한 판본이 필요하다. `AQUA_SOURCE`는 그 자료의 `data`를 포함하는 `02_data_analysis` 경로다. 현재 서버에서 개인 작업본은 옆의 `지속가능_프로젝트/02_data_analysis`를 자동으로 찾는다.
- 공개 Git에는 원자료, 가공행, 모델 파일, 예측행과 완성 시연본이 들어 있지 않다. [원래 수집 안내](../../02_data_analysis/README.md)와 [연차자료 안내](../../02_data_analysis/annual_review/README.md)에서 동일 판본의 확보 가능성을 확인한다. 판본이 바뀌면 지문 대조에서 중단한다. 01단계의 별도 12월 24일 [추가 공지](../01_inventory/supplement.json)는 최초 실행 때 받으며 입력·평가에서 분리한다.
- 원본을 바꾸지 않기 위해 새 실험은 별도의 Git 복제본에서 실행한다. 이미 생성된 작업 트리에서 모델을 임의로 바꾸고 2026년을 다시 채점하지 않는다.

## 환경 준비

이 실행은 Linux, Python 3.12.3과 기존 PyTorch 2.14.1+cu130 환경의 CPU를 사용했다. 분석과 브라우저 환경은 [잠금 파일](../requirements.lock)에 있다. `requirements.txt`는 핵심 분석 라이브러리만 적은 목록이다.

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python --link-mode=copy -r requirements.lock
export CUDA_VISIBLE_DEVICES=""
```

순환망 비교는 별도 Python 프로세스를 사용한다. 같은 환경에 호환되는 PyTorch와 NumPy가 있으면 설정이 필요 없다. 다른 호환 환경을 사용한다면 `AQUA_TORCH_PYTHON`을 그 환경의 Python 절대 경로로 지정한다. 현재 개인 작업본에서는 `source .local/env`로 기존 경로를 설정한다. 기존 PyTorch는 변경하지 않았다. 이 서버에서 새 환경에 PyTorch를 설치해야 할 때만 활성화한 새 가상환경에서 `uv pip install torch --torch-backend=cu130`을 사용한다. 설치 후 장비 점검은 서버 공통 지침을 따른다.

09단계는 Chrome 또는 Chromium 실행 파일을 사용한다. 기본 경로 외에는 `AQUA_CHROME`으로 지정한다. `pdfinfo`와 `pdftotext`가 있으면 PDF 페이지 수와 텍스트를 검산한다. 접근성 재검사는 선택 사항이며 아래처럼 로컬 테스트 전용 라이브러리를 설치할 수 있다.

```bash
npm install --prefix .local/assets --no-save --ignore-scripts --no-audit --no-fund axe-core@4.11.1
```

## 순서대로 실행

환경과 입력을 준비한 새 작업본에서 다음 명령으로 실행한다.

```bash
.venv/bin/python run.py 00-05
.venv/bin/python run.py 06
.venv/bin/python run.py 07-09
.venv/bin/python run.py verify
```

- 05단계는 시간 분리와 미래값 교란을 검사한다. 06은 개발 기간의 누적 연도별 예측을 `.local`에 중간 저장하고 [선정 기록](../06_models/selection.json)을 남긴다. LSTM과 GRU는 시드 1729·6599·3041로 각각 학습해 평균했다.
- 07의 `private/test_snapshot.json`이 생성되면 예측행과 추정기 파일을 고정한다. 검증표·설명이나 화면을 다시 만들 때 설정과 파일이 변경되면 중지한다. `joblib`은 이 실행에서 직접 생성하고 지문을 확인한 모델에만 사용한다.
- 08의 `private/demo.json`은 발행일 입력, 예측과 사후 결과를 별도 배열로 보관한다. 09가 이 자료를 묶는다. 기존 작업본의 시연 재생성은 `.venv/bin/python run.py 09`로 가능하다.
- 지도와 아이콘, 글꼴은 가공 결과를 Git에 보관해 기본 실행 때 다시 받지 않는다. 지도 재제작을 위한 선택 패키지는 mapbox-vector-tile 2.3.0, protobuf 7.37.1, pyclipper 1.4.0이다. [지도 생성기](../scripts/prepare_map.py)는 기록한 OpenFreeMap 판본을 사용한다. [글꼴·아이콘 생성기](../scripts/prepare_assets.py)는 원본 패키지를 로컬 `.local/assets/font`, `.local/assets/lucide`로 각각 푼 경우에만 필요하다.

## 완료 후 재검토

- **재현** [12a6015의 별도 Git 아카이브에서 다시 실행한 결과](reproduction.json)다. 00~06의 산출물 66개를 비교했다. 65개는 파일 지문이 같고 선정 JSON은 실행 시각만 제외했을 때 같았다. 해당 재현 작업에서는 시험 기간을 채점하지 않았다.
- **브라우저** [Chrome 검사표](../09_dashboard/browser_test.json)는 56개 기능, 11개 폭 × 12개 화면 조합을 담는다. 접근성 도구는 두 화면 폭에서 13개 보기를 점검했다. 배경색이나 SVG처럼 자동 판단을 유보한 항목이 있어 접근성 인증으로 해석하지 않는다. 캡처는 개인 작업본의 `09_dashboard/previews/`에 있다.
- **원문** 2026년 실측 출처 링크 18개와 발령문 4개를 확인했다. [시각 대조 코드](../scripts/notice_checks.py)는 발령문 본문을 다시 읽는다. 9월 추동 사례는 [배포일과 발효일이 달랐다](https://mcee.go.kr/gg/web/board/read.do?boardId=1893050&boardMasterId=237&menuId=2291).
- **발표용 파일** ZIP만 새 폴더에 풀어 네 파일의 바이트 일치를 확인했다. 오프라인 HTML 직접 열기와 임시 로컬 HTTP 접속을 각각 브라우저 폭 1,366px와 390px에서 점검했다. 두 경우 모두 문의 지점의 18시간 사후 결과 조회, 점검표 작성·저장·새로고침·TXT 내보내기까지 확인했다.
- **실행 장비** CPU 한 스레드로 모델 실험을 마쳤다. GPU 작업은 실행하지 않았다. 개인 작업본 로그는 `.local/logs/06-rnn.log`, `.local/logs/06-compare.log`, `.local/logs/09-delivery.log`, `.local/logs/repro-00-06.log`에 남겼다.
