# AGENTS.md — Company Due Diligence Harness (v0.2)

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
4. **내부 리뷰 & 전직자 데이터 (opt-in)**:
   - 사용자가 직접 추출한 잡플래닛·블라인드 내부 리뷰(`inputs/<company>-reviews.txt`) 또는 LinkedIn `Past company` 전직자 목록(`inputs/<company>-alumni.txt`)을 제공한 경우에만 반영한다.
   - **로그인/인증이 필요한 사이트(잡플래닛·블라인드·LinkedIn 등)를 자동 우회·스크래핑하지 않는다.** 미제공 시 내부 조직 시그널 및 정량 이직 분포는 `[미확인-면접확인필요]`로 표기한다.
5. **템플릿 준수 (개조식 + 하단 근거 분리)**:
   - [`templates/report-template.md`](templates/report-template.md) 구조에 맞춰 `reports/<company-slug>-<YYYY-MM-DD>.md`에 작성한다.
   - 본문(Section 1~2)은 **간결한 개조식(Bullet)**으로 핵심 결론만 제시하고, 상세 수치·계산 가정·원문 근거·URL은 **하단 Section 4(`상세 근거 및 출처`)에 분리 정리**한다.
6. **Step 4. 자동 검증 및 PDF 생성**
   - Section 4.3에 템플릿 스키마를 따르는 `dd-metrics` fenced JSON 블록을 한 개 작성한다. `axis_scores`와 `runway`를 포함하고, 시각화 수치와 단위를 본문 및 Section 4 근거에 맞춘다.
   - 검증에서 `PASS`를 확인한 뒤 PDF를 생성하고 Figure와 한글 표시를 확인한다.
   ```bash
   python3 scripts/validate_report.py reports/<company-slug>-<YYYY-MM-DD>.md
   python3 scripts/export_pdf.py reports/<company-slug>-<YYYY-MM-DD>.md
   ```

## 환각 방지 및 신뢰성 절대 규칙 (Hard Guardrails)

1. **3단계 근거 태그 강제**: 모든 핵심 주장 앞에는 반드시 아래 태그 중 하나를 붙인다.
   - `[사실]` — 공개 출처 또는 사용자 제공 내부 리뷰로 직접 확인된 정보. **반드시 근거/출처 번호(`[E#]` 또는 `[S#]`)를 함께 기재**한다.
   - `[추정]` — 공개 사실 기반의 합리적 추론(예: 런웨이 계산, 섹터 자금 흐름 해석). **하단 Section 4에 계산 가정/논리를 명시**한다.
   - `[미확인-면접확인필요]` — 확인 불가하거나 상충하는 항목. 절대 지어내지 말고 **면접 역질문(Section 3)으로 승격**한다.
2. **런웨이 24~36개월 안전선 기준**: 모든 스타트업/비상장 기업 분석에는 **추정 런웨이(개월)와 계산 가정**을 반드시 포함한다 (24~36개월 미만이면 리스크 경고).
3. **섹터 자금 흐름 & 대외 평판 포함**: 기업 개별 지표와 별개로, ① 해당 **산업 섹터의 자금 흐름(순풍/정체/역풍)**과 ② **세간/대외 평판(개발자·업계·투자자 시선의 긍정·비판 양면)**을 반드시 평가한다.
4. **확증편향 차단 (Red-Flag First)**: 모든 기업에 대해 **최소 3개 이상의 핵심 리스크 또는 미확인 사항**을 도출한다.
5. **언어 및 면책**: 사용자 입력 언어(한국어/영어)에 맞춰 작성하며, 산출물은 의사결정 보조 자료일 뿐 투자·법률·노무 자문이 아님을 명시한다.
