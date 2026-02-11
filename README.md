# 네이버 바이럴 노출 관리 대시보드

쇼핑몰 상품별 네이버 바이럴 원고(블로그/카페)의 통합검색 1페이지 노출 여부를 자동으로 모니터링하는 웹 대시보드입니다.

## 주요 기능

- **상품/키워드/블로그/카페 계정** CRUD 관리 (웹 UI)
- **키워드 CSV 일괄 업로드** (중복 자동 방지)
- **노출 매핑 관리** (상품 + 키워드 + 계정 조합)
- **2단계 모니터링**
  - 1차: 네이버 Search API로 후보 필터링
  - 2차: Playwright 브라우저 자동화로 통합검색 1페이지 실제 노출 확인
- **매일 자동 실행** (APScheduler cron)
- **전일 대비 상태 변화 감지**
- **텔레그램 알림** (1페이지 진입/이탈, 순위 급변)
- **날짜별 히스토리** 조회

## 기술 스택

| 영역 | 기술 |
|------|------|
| Backend | Python, FastAPI, SQLAlchemy (async) |
| Database | SQLite (기본) / 다른 RDB로 교체 가능 |
| Monitoring | Naver Search API, Playwright |
| Scheduler | APScheduler |
| Frontend | Jinja2 Templates, CSS |
| Notification | Telegram Bot API |

## 프로젝트 구조

```
naver-viral-dashboard/
├── app/
│   ├── main.py                  # FastAPI 앱 엔트리
│   ├── config.py                # 환경 설정 (pydantic-settings)
│   ├── database.py              # SQLAlchemy async 엔진/세션
│   ├── models/                  # DB 모델
│   │   ├── product.py
│   │   ├── keyword.py
│   │   ├── blog_account.py
│   │   ├── cafe_account.py
│   │   ├── exposure_mapping.py
│   │   └── monitoring_result.py
│   ├── schemas/                 # Pydantic 스키마
│   ├── routers/                 # API/페이지 라우터
│   │   ├── dashboard.py
│   │   ├── products.py
│   │   ├── keywords.py
│   │   ├── blog_accounts.py
│   │   ├── cafe_accounts.py
│   │   └── exposure_mappings.py
│   ├── services/                # 비즈니스 로직
│   │   ├── naver_api.py         # 네이버 검색 API 클라이언트
│   │   ├── browser_checker.py   # Playwright 브라우저 자동화
│   │   ├── monitoring.py        # 모니터링 오케스트레이터
│   │   └── telegram.py          # 텔레그램 알림
│   ├── scheduler/
│   │   └── jobs.py              # APScheduler 작업 설정
│   ├── templates/               # Jinja2 HTML 템플릿
│   └── static/css/style.css     # 스타일시트
├── .env.example                 # 환경 변수 예제
├── requirements.txt
├── run.py                       # 서버 실행 스크립트
└── README.md
```

## 설치 및 실행

### 1. 저장소 클론 및 가상환경 생성

```bash
cd naver-viral-dashboard
python -m venv venv

# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 2. 패키지 설치

```bash
pip install -r requirements.txt
```

### 3. Playwright 브라우저 설치

```bash
playwright install chromium
```

### 4. 환경 변수 설정

```bash
cp .env.example .env
```

`.env` 파일을 편집하여 다음 값을 설정합니다:

| 변수 | 설명 | 필수 |
|------|------|------|
| `NAVER_CLIENT_ID` | [네이버 개발자센터](https://developers.naver.com/) 에서 발급 | O |
| `NAVER_CLIENT_SECRET` | 네이버 API 시크릿 | O |
| `TELEGRAM_BOT_TOKEN` | [BotFather](https://t.me/BotFather) 에서 생성 | 알림 사용 시 |
| `TELEGRAM_CHAT_ID` | 알림 받을 채팅 ID | 알림 사용 시 |
| `SCHEDULE_HOUR` | 자동 실행 시각 (시, 기본 6) | X |
| `SCHEDULE_MINUTE` | 자동 실행 시각 (분, 기본 0) | X |

### 5. 서버 실행

```bash
python run.py
```

브라우저에서 `http://localhost:8000` 접속

### 6. 네이버 API 키 발급 방법

1. [네이버 개발자센터](https://developers.naver.com/) 접속
2. 애플리케이션 등록 > 검색 API 선택
3. Client ID, Client Secret을 `.env`에 입력

### 7. 텔레그램 봇 설정 방법

1. Telegram에서 [@BotFather](https://t.me/BotFather) 검색
2. `/newbot` 명령으로 봇 생성
3. 발급된 토큰을 `.env`의 `TELEGRAM_BOT_TOKEN`에 입력
4. 봇과 대화 시작 후, `https://api.telegram.org/bot<TOKEN>/getUpdates`로 chat_id 확인
5. `TELEGRAM_CHAT_ID`에 입력

## 사용 방법

### 기본 워크플로우

1. **상품 등록** (`/products`) - 모니터링할 쇼핑몰 상품 등록
2. **키워드 등록** (`/keywords`) - 상품별 검색 키워드 등록 (CSV 일괄 업로드 지원)
3. **블로그/카페 계정 등록** (`/blog-accounts`, `/cafe-accounts`) - 모니터링할 블로그/카페 ID 등록
4. **노출 매핑 생성** (`/mappings`) - 상품 + 키워드 + 계정 조합 매핑
5. **대시보드 확인** (`/`) - 모니터링 결과 확인, 수동 실행

### 스케줄 설정

기본적으로 매일 06:00에 자동 실행됩니다. `.env`에서 `SCHEDULE_HOUR`, `SCHEDULE_MINUTE`으로 조정 가능합니다.

대시보드에서 "수동 모니터링 실행" 버튼으로 즉시 실행도 가능합니다.

### CSV 형식

키워드 CSV 파일은 다음 형식을 따릅니다:

```csv
다이어트 식품
여성 건강기능식품
비타민C 추천
```

- 각 행의 첫 번째 열이 키워드
- UTF-8 인코딩 (BOM 포함 가능)
- 이미 등록된 키워드는 자동으로 건너뜀

## 알림 조건

텔레그램으로 다음 경우에 알림이 발송됩니다:

- 미노출 → 1페이지 진입
- 1페이지 → 이탈
- 순위 급변 (기본 5단계 이상 변동, `RANK_CHANGE_THRESHOLD`로 조정)

## 데이터베이스

기본적으로 SQLite를 사용하며, `DATABASE_URL` 환경 변수를 변경하여 PostgreSQL/MySQL 등으로 교체할 수 있습니다.

```env
# PostgreSQL 예시
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/naver_dashboard
```

## 라이선스

MIT License
