# Company Due Diligence Harness (`company-dd-harness`)

이직·협업·스타트업 합류 전, 특정 기업을 감정이나 단편적 소문이 아니라 **근거 기반 체크리스트, 정량 런웨이 추정, 산업 섹터 자금 흐름, 환각 방지 가드레일**로 빠르게 실사(Due Diligence)하기 위한 경량 AI 에이전트 하네스입니다.

Claude Code, Codex, Gemini CLI, Paseo 등 `AGENTS.md` / `CLAUDE.md`를 읽는 모든 AI 코딩·리서치 에이전트에서 별도 서버나 유료 API 없이 바로 동작합니다.

---

## v0.2 핵심 특징

- **개조식 요약 + 하단 근거 분리**: 본문(Section 1~2)은 10초 만에 스캔할 수 있는 짧은 개조식으로 구성하고, 상세 수치·런웨이 계산 가정·출처 URL은 하단 Section 4에 모아서 관리합니다.
- **24~36개월 런웨이 안전선 모델**: 공개 투자금·손익·인원 규모 기반으로 월간 소진액과 예상 런웨이를 정량 추정해 `안정(≥36M) / 양호(24~35M) / 주의(12~23M) / 위험(<12M)`으로 판정합니다.
- **산업 섹터 자금 흐름 & 세간 평판**: 해당 섹터의 VC·빅테크·정책 자금 유입 온도와 함께, 업계·개발자·시장에서 이 회사가 받는 **대외 평판(긍정·비판 양면)**을 평가합니다.
- **내부 리뷰 & LinkedIn 전직자 opt-in 슬롯**: 잡플래닛·블라인드·LinkedIn 등 로그인 필요 사이트는 우회 수집하지 않고, 사용자가 직접 복사한 내부 리뷰(`inputs/<company>-reviews.txt`)와 LinkedIn `Past company` 전직자 목록(`inputs/<company>-alumni.txt`, 모두 `.gitignore` 처리)을 넣으면 반복 조직 시그널과 실제 이직 업계 분포를 자동 요약합니다.
- **Zero-dependency 자동 검증기**: `scripts/validate_report.py`가 출처 누락 `[사실]`, 미등록 `[S#]`/`[E#]`, 런웨이·섹터 항목 누락, 면접 역질문(Green/Red 시그널)과 `dd-metrics` 블록을 검증합니다. 블록이 없는 기존 리포트도 검증할 수 있습니다.
- **정량 시각화**는 Section 4.3의 `dd-metrics` JSON으로 Figure 4종을 구성합니다.
  1. 축별 점수와 상태를 보여주는 스코어카드
  2. 24~36개월 안전선과 시나리오별 추정 범위를 보여주는 런웨이 게이지
  3. 연도별 매출 및 영업손익
  4. 투자 라운드 및 섹터 자금 흐름

---

## Quickstart (3단계)

### 1. 저장소 클론
```bash
git clone https://github.com/JuheonHwang/company-dd-harness.git
cd company-dd-harness
```

### 2. 사용 중인 AI 에이전트로 실사 요청
이 디렉토리에서 Claude Code / Codex / Gemini CLI / Paseo 등을 열고 아래처럼 요청하세요.

```text
<기업명>에 대해 실사 리포트를 작성해줘.
- 프리셋: career-general (필요 시 startup-eval, kr-specialist 추가)
- 병역특례 체크 (kr-specialist 선택 시): [x] 전문연구요원 / [ ] 산업기능요원
- 검토 포지션: Senior ML Engineer (선택)
- JD: <채용 공고 URL 또는 텍스트> (선택)
- 내부 리뷰: inputs/<company>-reviews.txt (선택, 잡플래닛/블라인드 직접 추출 텍스트)
- LinkedIn 전직자: inputs/<company>-alumni.txt (선택, LinkedIn People → Past company 검색 결과 복사본)
```

> `reports/`의 Markdown·PDF·HTML과 `inputs/*`는 `.gitignore`에 등록되어 있습니다.

### 3. 리포트 검증 및 Zero-dependency PDF 내보내기

Section 4.3에 [템플릿](templates/report-template.md)의 `dd-metrics` JSON 블록을 작성합니다. Python 표준 라이브러리로 검증 및 PDF 내보내기 스크립트를 실행하며 별도 Python 패키지 설치는 필요 없습니다.

```bash
python3 scripts/validate_report.py reports/<company-slug>-<YYYY-MM-DD>.md &&
python3 scripts/export_pdf.py reports/<company-slug>-<YYYY-MM-DD>.md
```

---

## 6대 평가 축 & Opt-in 프리셋

| 기본 평가 축 (`rubrics/core-rubric.md`) | 핵심 검증 질문 |
|---|---|
| 1. 재무·자금 런웨이 | **24~36개월 안전선** 기준, 버틸 현금·투자·손익 구조가 있는가? |
| 2. 섹터 자금 흐름 & BM | **이 산업 섹터에 돈이 몰리고 있는가?** 반복 유료 고객이 존재하는가? |
| 3. 기술력 & 도메인 실체 | 마케팅 뒤에 실제 프로덕션 엔지니어링·연구 역량이 있는가? |
| 4. 경영진·조직 & 내부 리뷰 | 경영진 실행력과 (opt-in 리뷰 기반) 내부 조직 운영이 건강한가? |
| 5. 역할 적합성 & 출신 이직 경로 | 2~3년 후 시장가치가 오르는가? **실제 출신 인력들은 어느 업계·기업으로 이직하는가?** |
| 6. 면접 역질문 검증 | 공개 자료의 공백을 면접 자리에서 어떻게 확인할 것인가? |

### 선택 프리셋 (`rubrics/presets/`)
- `career-general`: 일반 경력직 이직 관점 (보상/스톡옵션, 엔지니어링 성숙도, 초기 90일 기대치)
- `startup-eval`: 초기 스타트업 합류·사업성 관점 (PMF, 유닛 이코노믹스, 다음 라운드 마일스톤)
- `kr-specialist`: 한국 병역특례(**전문연구요원** / **산업기능요원** 체크 선택) 관점 — **병역지정업체 지정 여부(병무청 병역일터 기준)**, 배정(TO)/전직 수용 시그널, 24~36M 런웨이 가중 필터, 직무 정합성 점검

---

## 공개 데모 리포트

실제 공개 자료 검색과 v0.2 `validate_report.py` 검증을 통과한 샘플 리포트입니다.

- [`examples/sample-report-upstage.md`](examples/sample-report-upstage.md)
- PDF 데모 경로는 `examples/sample-report-upstage.pdf`입니다. 재생성하려면 `python3 scripts/export_pdf.py examples/sample-report-upstage.md`를 실행합니다.

---

## 디렉토리 구조

```text
company-dd-harness/
├── README.md
├── LICENSE
├── AGENTS.md                        # 에이전트 진입 규칙 & 환각 방지 가드레일 (v0.2)
├── CLAUDE.md                        # Claude Code 호환 포인터
├── prompts/
│   └── dd-pipeline.md               # 4단계 실사 파이프라인 (런웨이·섹터·리뷰 포함)
├── rubrics/
│   ├── core-rubric.md               # 6대 공통 실사 평가 축
│   └── presets/
│       ├── career-general.md        # 경력직 이직 프리셋
│       ├── startup-eval.md          # 스타트업 사업성 프리셋
│       └── kr-specialist.md         # 한국 연구직/지정업체 opt-in 프리셋
├── templates/
│   └── report-template.md           # 개조식 요약 + 하단 근거 분리 템플릿
├── scripts/
│   ├── charts.py                    # dd-metrics 기반 Figure 생성
│   ├── export_pdf.py                # Markdown 리포트 PDF 내보내기
│   ├── validate_report.py           # Zero-dependency 리포트 자동 검증기
│   └── test_validate_report.py      # 검증기 단위 테스트
├── examples/
│   ├── sample-report-upstage.md     # 공개 기업 드라이런 데모 리포트 (v0.2)
│   └── sample-report-upstage.pdf    # 시각화가 포함된 공개 PDF 데모
├── inputs/                          # 로컬 내부 리뷰 입력용 (.gitignore 처리)
└── reports/                         # 로컬 생성 리포트 저장소 (.gitignore 처리)
```

---

## 면책 고지 (Disclaimer)

본 저장소와 이를 통해 생성되는 모든 리포트는 공개 자료(및 사용자 제공 리뷰)를 정리·구조화하는 의사결정 보조 도구이며, **투자·법률·세무·노무·병역 행정에 관한 공식 자문이 아닙니다.** 중요한 커리어·재무·행정 의사결정 전에는 반드시 공시 자료(DART 등), 공식 기관 안내, 그리고 당사자(기업)와의 직접 확인을 거치시기 바랍니다.
