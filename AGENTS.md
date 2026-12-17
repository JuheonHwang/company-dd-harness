# AGENTS.md — Company Due Diligence Harness

이 저장소는 이직·협업·투자 검토 전 특정 기업을 구조적으로 분석하기 위한 **AI 기반 기업 실사(Company Due Diligence) 리서치 하네스**다.

## 에이전트 실행 프로토콜 (필수 준수)

사용자가 특정 기업에 대한 실사 분석을 요청하면 아래 순서대로 실행한다.

1. **파이프라인 로드**: [`prompts/dd-pipeline.md`](prompts/dd-pipeline.md)를 읽고 4단계 절차를 따른다.
2. **루브릭 로드**: [`rubrics/core-rubric.md`](rubrics/core-rubric.md)를 기본 평가 기준으로 로드한다.
3. **프리셋 선택 (opt-in)**:
   - 일반 경력직 이직: [`rubrics/presets/career-general.md`](rubrics/presets/career-general.md)
   - 스타트업 초기 합류/사업성 집중: [`rubrics/presets/startup-eval.md`](rubrics/presets/startup-eval.md)
   - 한국 병역특례/연구직(전문연구요원 등) 검토 시: [`rubrics/presets/kr-specialist.md`](rubrics/presets/kr-specialist.md)
   - 사용자가 프리셋을 지정하지 않으면 `career-general`을 기본 적용한다.
4. **템플릿 준수**: [`templates/report-template.md`](templates/report-template.md) 구조에 맞춰 `reports/<company-slug>-<YYYY-MM-DD>.md`에 리포트를 저장한다.
5. **자동 검증 실행**: 리포트 작성 후 반드시 아래 명령으로 스키마 및 근거 태그 검증을 통과시킨다.
   ```bash
   python3 scripts/validate_report.py reports/<company-slug>-<YYYY-MM-DD>.md
   ```

## 환각 방지 및 신뢰성 절대 규칙 (Hard Guardrails)

1. **3단계 근거 태그 강제**: 모든 핵심 주장과 수치 앞에는 반드시 아래 태그 중 하나를 붙인다.
   - `[사실]` — 공개 출처로 직접 확인된 정보. **반드시 출처 번호(`[S1]`)와 기준 시점(연/월)을 함께 기재**한다.
   - `[추정]` — 공개된 복수 사실로부터 합리적으로 추론한 판단(예: 투자 시점·인원 규모 기반 런웨이 추정). 추론 근거를 한 줄로 명시한다.
   - `[미확인-면접확인필요]` — 공개 자료로 확인할 수 없거나 출처 간 모순이 있는 항목. 절대 지어내지 말고 **면접 역질문 섹션으로 승격**한다.
2. **출처 없는 숫자 금지**: 매출, 투자금, 인원수, 퇴사율, 지정업체 배정 인원 등은 출처 URL 없이 기억에 의존해 작성하지 않는다.
3. **확증편향 차단 (Red-Flag First)**: 장점만 나열하지 않는다. 모든 기업에 대해 **최소 3개 이상의 잠재 리스크 또는 미확인 리스크**를 반드시 도출한다.
4. **언어 규칙**: 사용자가 한국어로 요청하면 한국어(기술·금융 용어는 영어 원문 병기), 영어로 요청하면 영어로 리포트를 작성한다.
5. **면책 고지**: 산출물은 공개 정보 기반의 의사결정 보조 자료이며, 투자·법률·노무 자문이 아니다.
