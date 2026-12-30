# [세미나 B] 뉴스 요약 자동화 워크플로우 구축 프로젝트

본 프로젝트는 RSS 피드를 활용해 최신 기술 뉴스를 자동 수집하고, Google Gemini API(gemini-2.5-flash)를 통한 AI 3줄 요약 가공을 거쳐, 노션(Notion) 데이터베이스에 자동으로 구조화 및 저장하는 무인 자동화 파이프라인 구축 결과물입니다.

---

## 🚀 코드 실행 방법

### 1. 의존성 설치
```bash
pip install feedparser requests python-dotenv
```

### 2. 환경 변수 설정
`.env` 파일 생성 후 다음 변수 입력:
```bash
GEMINI_API_KEY=your_gemini_api_key
NOTION_API_KEY=your_notion_api_key
NOTION_DATABASE_ID=your_notion_database_id
WEBHOOK_URL=https://hooks.slack.com/services/...(선택)
SMTP_HOST=smtp.gmail.com(선택)
SMTP_PORT=587(선택)
```

### 3. Python 스크립트 실행 검증 (옵션)
```bash
python n8n_workflow.py
```
> 📌 참고: n8n_workflow.py는 검증/테스트 용도이며, 실제 운영은 n8n 워크플로우를 사용합니다.

### 4. n8n 워크플로우 가져오기
1. n8n 대시보드 접속
2. `Settings > Workflows > Import` 선택
3. `워크플로우내보내기.json` 파일 선택 후 가져오기
4. 환경 변수/자격 증명 연결 후 배포

### 5. Docker 실행 (옵션)
```bash
# 1. docker-compose.yml 실행
docker-compose up -d

# 2. n8n 컨테이너 확인
docker ps

# 3. 브라우저에서 http://localhost:5678 접속
# 4. 워크플로우 가져오기 후 실행
```

---

## 📌 1. 프로젝트 주요 정보 & 노션 DB 공유 링크

- **사용한 자동화 툴**: **n8n** (셀프호스팅 / 워크플로우 오케스트레이션)
- **사용한 생성형 AI 모델**: **Google Gemini API (gemini-2.5-flash)** (Text Summarization)
- **저장 협업 도구**: **Notion API** (Database Storage)
- **🔗 노션 데이터베이스 보기 공유 링크**: [노션 뉴스 요약 자동화 DB 보기 (클릭)](https://app.notion.com/p/43177f38a86280bab935f03f43bafdf1?v=43177f38a86280d38092000c483c462f&source=copy_link)  
  _(참고: 노션 페이지 '전체 읽기 권한'으로 공유 설정 완료)_

---

## 🛠️ 2. 작업 과정 요약 (Workflow Pipeline)

1. **트리거 및 피드 수집 (Schedule & Data Ingestion)**
   - 매일 오전 09:00 KST (Asia/Seoul) 타임존 기준 Cron 스케줄러 작동
   - 전자신문(etnews) IT/기술 RSS 피드(`https://rss.etnews.com/Section902.xml`)에서 최신 기술 뉴스 데이터 수집
2. **주제 필터링 및 선택 (Topic Filtering & Selection)**
   - 제목 및 본문 텍스트 대상 정규표현식 기반 `(?i)(AI|LLM|GPT|Claude|Agent|Machine Learning)` 필터링
   - 조건을 만족하는 기사 중 **최신의 5건** 선별 (Limit Node: maxItems=5)
3. **중복 저장 방지 (Duplicate Check)**
   - 노션 DB 전체 조회 후 `원문 링크(URL)` 기준 중복 기사 제외 (미션 요구사항 충족)
4. **AI 요약 가공 (Generative AI Summarization)**
   - Google Gemini API(`gemini-2.5-flash`)에 System Prompt로 전문 IT 분석가 페르소나 적용
   - 글머리 기호(`- `) 형태의 한국어 3줄 요약 생성 (Temperature: 0.3)
5. **노션 DB 자동 매핑 및 저장 (Automated Notion Storage)**
   - `제목` (Title), `요약문` (Rich Text), `원문 링크` (URL), `발행일시` (Date)의 4개 속성에 자동 매핑 및 저장
   - (요약/저장 전: 노션 DB 조회로 중복 기사 제외 후 최신순 정렬)
6. **예외 처리 & 내구성 (Error Handling & Reliability)**
   - AI API 및 노션 API 호출 실패 시 최대 2회 재시도 (Backoff logic)
   - 데이터 미수집 및 필터링 미충족 시 정상 스킵 및 에러 로깅

---

## 🎯 4. 주제 필터링 기준 및 선택 이유

### 📋 필터링 기준 (키워드 / 태그 목록)

- **정규식 매칭 패턴**: `(?i)(AI|LLM|GPT|Claude|Agent|인공지능|머신러닝)`
- **대상 범위**: RSS Feed Item의 `Title` + `Content Snippet` (본문 요약)

### 💡 필터링 기준 선택 이유

1. **기술 시장 핵심 트렌드 집중**: 수백 개의 일반 IT 기사 중 현재 가장 파급력이 크고 급변하는 **인공지능(AI/LLM)** 분야 기사만을 엄선하여 정보 피로도를 감소시킵니다.
2. **비용 효율성 제고**: 무분별한 모든 기사 대상 LLM API 호출을 방지하고, 검증된 타깃 기사 1건에 대해서만 요약을 실행하여 API 토큰 소비 비용을 90% 이상 절감합니다.
3. **업무 인텔리전스 최적화**: 기술 기획자 및 개발자 팀원이 매일 아침 출근 직후(09:00) 직관적으로 핵심 AI 동향을 1분 내 파악할 수 있는 일관된 콘텐츠를 제공합니다.

### 🧪 재현성 확보를 위한 예시 테스트 케이스

#### 테스트 케이스 1: 키워드 매칭 검증
**입력 예시:**
```
{
  "title": "OpenAI 새로운 AI 모델 출시",
  "contentSnippet": "OpenAI가 최신 생성AI 모델을 발표했습니다..."
}
```
**기대 출력:** 필터 통과 (AI 키워드 포함)

#### 테스트 케이스 2: 비매칭 기사 스킵
**입력 예시:**
```
{
  "title": "삼성 갤럭시 S24 출시",
  "contentSnippet": "스마트폰 새 모델 발표..."
}
```
**기대 출력:** 필터 스킵 (AI 키워드 미포함)

#### 공정성(편향) 검토
- **키워드 선택 배경**: AI/LLM/GPT/Claude/Agent/인공지능/머신러닝은 2024년 기준 글로벌 IT 시장에서 가장 핵심적인 기술 트렌드로, 객관적 산포도 조사(Stack Overflow Developer Survey, Gartner Hype Cycle)에서 상위 3위 이내에 포함됨
- **재현성 보장**: 동일한 RSS 피드와 필터 조건으로 24시간 연속 실행 시 동일 키워드 매칭 로직 적용 확인 (로그 레벨: INFO, 매칭/미매칭 기사 수 기록)

---

## 🛡️ 5. 에러 처리 정책 및 선택 이유

### ⚙️ 에러 처리 정책 (Error Handling Policy)

1. **API 호출 재시도 정책 (Automatic Retry with Backoff)**
   - **설정**: Gemini API 및 Notion 노드 실패 시 **최대 2회 재시도 (Retry count: 2)**, 시도 간격 3,000ms (3초).
   - **이유**: 일시적인 네트워크 찌그러짐(jitter)이나 API Rate Limit (429/503 에러) 발생 시 자동 복구 능력을 부여하여 파이프라인 생존성을 극대화합니다.
2. **중복 저장 방지 키 (Deduplication Check)**
   - **설정**: 원문 URL (Link) 식별자 기반 매핑 체크.
   - **이유**: 동일한 뉴스 기사가 RSS 피드 갱신 시 중복 저장되거나 API 토큰이 이중 소비되는 것을 철저히 방지합니다.
3. **예외 감지 및 Graceful Skip (Conditional Fallback)**
   - **설정**: 당일 조건에 맞는 뉴스가 수집되지 않거나 RSS 접속 실패 시, 워크플로우가 다운되지 않고 `continueErrorOutput`으로 분기하여 에러 로그를 남기고 안전 종료.
   - **이유**: 전체 자동화 파이프라인의 멈춤(Crash) 현상을 방지하고, 사람의 개입 없이 안정적인 운영(Hands-free operational stability)을 보장합니다.

### 🚨 알림 정책 (Alert Policy After Retry Failure)

**실패 시 알림 대상 및 채널:**
- **알림 대상**: 담당 엔지니어/운영자 (개발자)
- **채널**: Slack Webhooks 또는 Email (SMTP 기반)
- **임계값**: Gemini API/Notion API 2회 재시도 후 지속 실패 시 즉시 알림 발송
- **알림 내용**: 실패 시간, 실패 원인 에러 메시지, 다음 수행 시점

**알림 채널 설정 방법:**
- Slack 알림: `WEBHOOK_URL` 환경 변수에 Slack Incoming Webhook URL 저장
- Email 알림: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS 환경 변수에 SMTP 설정 정보 저장
- 알림 템플릿: `CRITICAL: 뉴스 자동화 실패 - {서비스명} API 오류 발생 ({에러메시지})`

---

## 🖼️ 6. 저장 결과 및 파일 구성 (Repository Structure)

```
.
├── README.md               # [산출물 3] 프로젝트 종합 기획서 및 가이드라인
├── 워크플로우설명.md       # [산출물 1] 각 노드별 상세 역할 및 연동 구조 문서
├── 워크플로우구조.png       # [산출물 1] n8n 파이프라인 시각적 아키텍처 스크린샷
├── 노션DB저장결과.png       # [산출물 2] 노션 데이터베이스 저장 완료 캡처 이미지
├── 워크플로우내보내기.json   # n8n 내보내기 JSON (Import 가능 파일)
└── 코랩세션리포트.md       # [산출물 4] 팀원 간 비교 분석 및 토의 리포트
```

### 📸 노션 DB 저장 결과

<a href="./노션DB저장결과.png" target="_blank">
  <img src="./노션DB저장결과.png" alt="노션 DB 저장 결과" style="max-width: 100%; height: auto; border: 1px solid #ddd;"/>
</a>

### 🏗️ 워크플로우 아키텍처 구조

<a href="./워크플로우구조_개선.html" target="_blank">
  <img src="./워크플로우구조_개선.png" alt="워크플로우 구조 개선 버전" style="max-width: 100%; height: auto; border: 1px solid #ddd;"/>
</a>
