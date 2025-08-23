# Brief_and_Link
> 자동화된 뉴스 브리핑과 통합 채용 검색 플랫폼

## Overview

**Brief and Link**는 개인화된 뉴스 요약을 제공하고 반도체 산업 분야의 기업 및 훈련 프로그램에 대한 종합적인 검색 기능을 제공합니다.

## Features

### 📰 News Brief System
- 키워드 기반 자동 뉴스 수집
- AI 기반 콘텐츠 요약
- 예약된 뉴스레터 발송
- 사용자 관심사 기반 맞춤형 콘텐츠

### 🔍 Integrated Search
- **Company Search**: 실시간 기업 정보 및 채용 공고
- **Training Search**: HRD-Net API 연동 훈련 프로그램 검색
- **Unified Results**: 여러 데이터 소스 통합 검색 결과

### 📧 Email Automation
- 사용자 정의 가능한 발송 일정
- HTML 뉴스레터 템플릿
- 사용자 선호도 관리
- 발송 추적 및 로그

## Quick Start

```bash
# 의존성 설치
pip install -r requirements.txt

# 애플리케이션 실행
python webb.py
```

웹 인터페이스에 접속하려면 `http://localhost:2003`을 방문하세요.

## Architecture

- **Backend**: Flask 웹 애플리케이션
- **Email**: 네이버 메일 SMTP
- **News**: RSS 피드 수집 및 요약
- **Search**: REST API 연동 (Work-net, HRD-Net)
- **Scheduler**: 내장 백그라운드 작업 스케줄러

## Configuration

뉴스레터 설정은 `newsletter_config.json`을 통해 관리됩니다:
- 구독자 선호도
- 발송 일정
- 콘텐츠 카테고리

## License

MIT License
