# Company Due Diligence Harness (`company-dd-harness`)

이직·협업·스타트업 합류 전, 특정 기업을 감정이나 단편적 소문이 아니라 **근거 기반 체크리스트와 환각 방지 가드레일**로 빠르게 실사(Due Diligence)하기 위한 경량 AI 에이전트 하네스입니다.

Claude Code, Codex, Gemini CLI, Paseo 등 `AGENTS.md` / `CLAUDE.md`를 읽는 모든 AI 코딩·리서치 에이전트에서 별도 서버나 유료 API 없이 바로 동작합니다.

---

## 왜 만들었나?

- 이직이나 스타트업 합류 전에 투자 이력, 런웨이, 실제 매출 구조, 기술 실체, 조직 리스크를 수동으로 조사하면 회사당 2~3시간씩 소요되고, 확증편향으로 중요한 레드플래그를 놓치기 쉽습니다.
- 일반 LLM에 단순히 *"A 회사 어때?"*라고 물으면 홍보성 기사만 요약하거나, 출처 없는 수치를 그럴듯하게 지어내는(Hallucination) 문제가 자주 발생합니다.
- 이 하네스는 **6대 실사 평가 축 + 3단계 근거 태그(`[사실]`/`[추정]`/`[미확인-면접확인필요]`) + 면접 역질문 자동 변환 + 파이썬 자동 검증기**를 결합해 15~30분 안에 검증 가능한 실사 리포트를 뽑아냅니다.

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
- 검토 포지션: Senior ML Engineer (선택)
- JD: <채용 공고 URL 또는 텍스트> (선택)
```

에이전트는 자동으로 [`AGENTS.md`](AGENTS.md) → [`prompts/dd-pipeline.md`](prompts/dd-pipeline.md) → [`rubrics/core-rubric.md`](rubrics/core-rubric.md)를 따라 공개 웹 자료를 조사하고 `reports/<company>-<YYYY-MM-DD>.md`를 생성합니다.

> `reports/*.md`는 `.gitignore`에 등록되어 있어, 개인적으로 조사한 회사 리포트가 실수로 원격 저장소에 푸시되지 않습니다.

### 3. 리포트 자동 검증 (Guardrail Validator)
```bash
python3 scripts/validate_report.py reports/<company>-<YYYY-MM-DD>.md
```

---

## 핵심 설계 원칙 (Harness Guardrails)

1. **3단계 근거 태그 강제**:
   - `[사실]`: 공개 출처로 직접 확인된 항목 (**출처 ID `[S#]` + 기준 시점 필수**)
   - `[추정]`: 복수의 공개 사실로부터 도출한 합리적 추론
   - `[미확인-면접확인필요]`: 공개 자료에 없거나 모순되는 항목 → 면접 역질문으로 자동 승격
2. **레드플래그 우선 (Anti-Confirmation Bias)**:
   - 모든 리포트에 **최소 3개 이상의 핵심 리스크/미확인 사항**을 의무적으로 포함합니다.
3. **실행 가능한 면접 역질문 (5~7개)**:
   - 뻔한 문화 질문 대신, 실사 중 발견된 불확실성을 직접 검증하는 질문과 **긍정 시그널(Green) / 경고 시그널(Red)**을 함께 생성합니다.
4. **자동 검증 스크립트 (`scripts/validate_report.py`)**:
   - Python 표준 라이브러리만 사용하며, 필수 섹션·`[사실]` 출처 누락·미등록 출처 ID·리스크 개수·면접 질문 및 Green/Red 시그널 누락을 자동으로 잡아냅니다.

---

## 6대 평가 축 & Opt-in 프리셋

| 기본 평가 축 (`rubrics/core-rubric.md`) | 핵심 검증 질문 |
|---|---|
| 1. 재무·자금 런웨이 | 향후 18~24개월 버틸 현금·투자·수익 구조가 있는가? |
| 2. 비즈니스 모델 & 시장성 | 데모/MOU/과제가 아니라 실제 반복 유료 고객이 존재하는가? |
| 3. 기술력 & 도메인 실체 | 마케팅 뒤에 실제 프로덕션 엔지니어링·연구 역량이 있는가? |
| 4. 경영진 & 조직 건강도 | 경영진 트랙레코드와 조직 안정성에 구조적 결함은 없는가? |
| 5. 역할 적합성 & 커리어 복리 | 2~3년 후 내 시장가치와 다음 선택권이 실제로 올라가는가? |
| 6. 면접 역질문 검증 | 공개 자료의 공백을 면접 자리에서 어떻게 확인할 것인가? |

### 선택 프리셋 (`rubrics/presets/`)
- `career-general`: 일반 경력직 이직 관점 (보상/스톡옵션, 엔지니어링 성숙도, 초기 90일 기대치)
- `startup-eval`: 초기 스타트업 합류·사업성 관점 (PMF, 유닛 이코노믹스, 다음 라운드 마일스톤)
- `kr-specialist`: 한국 병역지정업체/장기 의무 재직 연구직(전문연구요원 등) 관점 (지정업체 안정성, R&D 직무 정합성, 행정 프로세스)

---

## 공개 데모 리포트

실제 공개 자료 검색과 `validate_report.py` 검증을 통과한 샘플 리포트를 확인할 수 있습니다.

- [`examples/sample-report-upstage.md`](examples/sample-report-upstage.md)

---

## 디렉토리 구조

```text
company-dd-harness/
├── README.md
├── LICENSE
├── AGENTS.md                        # 에이전트 진입 규칙 & 환각 방지 가드레일
├── CLAUDE.md                        # Claude Code 호환 포인터
├── prompts/
│   └── dd-pipeline.md               # 4단계 실사 파이프라인
├── rubrics/
│   ├── core-rubric.md               # 6대 공통 실사 평가 축
│   └── presets/
│       ├── career-general.md        # 경력직 이직 프리셋
│       ├── startup-eval.md          # 스타트업 사업성 프리셋
│       └── kr-specialist.md         # 한국 연구직/지정업체 opt-in 프리셋
├── templates/
│   └── report-template.md           # 표준 리포트 마크다운 스키마
├── scripts/
│   ├── validate_report.py           # Zero-dependency 리포트 자동 검증기
│   └── test_validate_report.py      # 검증기 단위 테스트
├── examples/
│   └── sample-report-upstage.md     # 공개 기업 드라이런 데모 리포트
└── reports/                         # 로컬 생성 리포트 저장소 (.gitignore 처리)
```

---

## 면책 고지 (Disclaimer)

본 저장소와 이를 통해 생성되는 모든 리포트는 공개 자료를 정리·구조화하는 의사결정 보조 도구이며, **투자·법률·세무·노무·병역 행정에 관한 공식 자문이 아닙니다.** 중요한 커리어·재무·행정 의사결정 전에는 반드시 공시 자료(DART 등), 공식 기관 안내, 그리고 당사자(기업)와의 직접 확인을 거치시기 바랍니다.
