from flask import Flask, render_template, request, redirect, url_for, make_response, jsonify
import json
import sys
import os
import threading
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup
import csv
import sqlite3
import re
import math
import uuid
import xml.etree.ElementTree as ET
from html import unescape
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

# === 환경 설정 (인코딩 문제 해결) ===
os.environ['PYTHONIOENCODING'] = 'utf-8'
if sys.platform.startswith('win'):
    # Windows에서 UTF-8 강제 설정
    import locale
    try:
        locale.setlocale(locale.LC_ALL, 'en_US.UTF-8')
    except:
        try:
            locale.setlocale(locale.LC_ALL, 'C.UTF-8')
        except:
            pass  # 설정 실패해도 계속 진행

# 현재 디렉토리를 모듈 검색 경로에 추가
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# 모듈 import
try:
    from scheduler import NewsletterScheduler
    from news_cralwer import fetch, search_news_by_keywords
    from cotent_summarize import get_summarized_news_by_keywords, summarize_text
    from my_email import send_email
    
    # 새로 분리된 모듈들
    from company_search import CompanySearchService, fetch_theise_table, search_companies_by_categories
    from training_search import TrainingSearchService, search_trainings_by_categories, make_session, run_scan
    from email_service import EmailService, send_search_results_email as send_search_email_new
except ImportError as e:
    print(f"모듈 import 오류: {e}")
    # 백업 함수들 (모듈이 없을 경우)
    print("⚠️ 일부 모듈을 찾을 수 없어 기본 함수를 사용합니다.")
    
    def fetch_theise_table():
        return []
    
    def search_trainings_by_categories(categories, regions=None):
        return []

    
app = Flask(__name__)

# 서비스 인스턴스 초기화
try:
    company_service = CompanySearchService()
    print("✅ CompanySearchService 초기화 완료")
except Exception as e:
    print(f"⚠️ CompanySearchService 초기화 실패: {e}")
    company_service = None

try:
    training_service = TrainingSearchService()
    print("✅ TrainingSearchService 초기화 완료")
except Exception as e:
    print(f"⚠️ TrainingSearchService 초기화 실패: {e}")
    training_service = None

try:
    email_service = EmailService()
    print("✅ EmailService 초기화 완료")
except Exception as e:
    print(f"⚠️ EmailService 초기화 실패: {e}")
    email_service = None

# 글로벌 변수
newsletter_scheduler = NewsletterScheduler()
scheduler_thread = None
scheduler_running = False
sent_today = set()  # 오늘 발송한 이메일 추적
last_date = None  # 날짜 변경 감지용

# 결과 저장소
RESULTS = {}

# === 내장 스케줄러 시스템 ===

# === 기존 함수들을 새로운 서비스로 대체 ===
def search_trainings_by_categories(selected_categories, regions=None):
    """HRD-Net API를 통한 훈련 정보 검색 (새로운 서비스 사용)"""
    if training_service:
        return training_service.search_trainings_by_categories(selected_categories, regions)
    else:
        print("❌ 훈련 검색 서비스를 사용할 수 없습니다.")
        return []

# === 내장 스케줄러 시스템 ===

def integrated_scheduler():
    """통합 스케줄러 - 백그라운드에서 실행"""
    global scheduler_running, sent_today, last_date
    scheduler_running = True
    
    print("🚀 통합 스케줄러 시작 - 웹 애플리케이션 내장")
    
    while scheduler_running:
        try:
            current_time = datetime.now().strftime("%H:%M")
            current_date = datetime.now().strftime("%Y-%m-%d")
            
            # 날짜가 바뀌면 발송 기록 초기화
            if last_date != current_date:
                sent_today.clear()
                last_date = current_date
                print(f"📅 날짜 변경 감지: {current_date} - 발송 기록 초기화")
            
            # 디버그: 매번 간단한 상태 표시 (20초마다)
            print(f"⏰ {current_time} - 스케줄러 체크 중...")
            
            # 구독자 목록 로드
            newsletter_scheduler.load_subscribers()
            subscribers = newsletter_scheduler.list_subscribers(active_only=True)
            
            # 디버그: 구독자 상태 확인
            if len(subscribers) > 0:
                sub = subscribers[0]
                print(f"🔍 구독자: {sub['user_name']}, 설정시간: {sub.get('preferred_send_time', '09:00')}")
            
            # 발송 대상 확인
            for subscriber in subscribers:
                preferred_time = subscriber.get('preferred_send_time', '09:00')
                email_key = f"{subscriber['email']}_{current_date}"
                
                # 시간 일치 && 오늘 미발송
                if preferred_time == current_time and email_key not in sent_today:
                    print(f"📧 [{current_time}] {subscriber['user_name']}에게 뉴스레터 발송 시작...")
                    
                    # 중복 발송 방지를 위해 즉시 마킹
                    sent_today.add(email_key)
                    
                    try:
                        # 백그라운드에서 발송
                        threading.Thread(
                            target=send_newsletter_background,
                            args=(subscriber,),
                            daemon=True
                        ).start()
                    except Exception as e:
                        print(f"❌ 발송 스레드 시작 실패: {e}")
                        # 실패 시 마킹 제거
                        sent_today.discard(email_key)
            
            # 20초 대기
            time.sleep(20)
            
        except Exception as e:
            print(f"❌ 스케줄러 오류: {e}")
            time.sleep(60)  # 오류 시 1분 대기
    
    print("⏹️ 통합 스케줄러 종료")

def send_newsletter_background(subscriber):
    """백그라운드에서 뉴스레터 발송"""
    try:
        result = newsletter_scheduler.send_to_subscriber(subscriber)
        
        if result:
            print(f"✅ {subscriber['user_name']} - 뉴스레터 발송 완료")
            
            # 로그 기록
            newsletter_scheduler.log_newsletter_sent(1, 1)
        else:
            print(f"❌ {subscriber['user_name']} - 뉴스레터 발송 실패")
            
    except Exception as e:
        print(f"💥 {subscriber['user_name']} - 발송 중 오류: {e}")

def start_integrated_scheduler():
    """통합 스케줄러 시작"""
    global scheduler_thread, scheduler_running
    
    # 이미 실행 중인지 강력하게 체크
    if scheduler_running:
        print("⚠️ 스케줄러가 이미 실행 중입니다. (상태 변수 체크)")
        return False
        
    if scheduler_thread is not None and scheduler_thread.is_alive():
        print("⚠️ 스케줄러 스레드가 이미 실행 중입니다. (스레드 체크)")
        return False
        
    scheduler_running = True
    scheduler_thread = threading.Thread(target=integrated_scheduler, daemon=True)
    scheduler_thread.start()
    print("🎉 자동 뉴스레터 스케줄러가 시작되었습니다!")
    return True

def stop_integrated_scheduler():
    """통합 스케줄러 중지"""
    global scheduler_running
    scheduler_running = False
    print("⏹️ 자동 뉴스레터 스케줄러가 중지되었습니다.")

@app.route("/")
def home():
    """메인 랜딩 페이지 - 세 가지 메뉴 선택"""
    print("🏠 홈페이지 접속 - landing.html 렌더링")
    
    # 피드백 상태 확인
    feedback_status = request.args.get('feedback')
    feedback_message = ""
    
    if feedback_status == "success":
        feedback_message = "✅ 피드백이 성공적으로 전송되었습니다! 소중한 의견 감사합니다."
    elif feedback_status == "error":
        feedback_message = "❌ 피드백 전송 중 오류가 발생했습니다. 다시 시도해주세요."
    elif feedback_status == "empty":
        feedback_message = "⚠️ 메시지를 입력해주세요."
    
    return render_template("landing.html", feedback_message=feedback_message)

@app.route("/main")
def main():
    """기업/훈련 검색 메인 페이지 (Project_0819 통합)"""
    return render_template("main.html")

@app.route("/company_search", methods=["POST"])
def company_search():
    """기업 검색 처리 (새로운 서비스 사용)"""
    try:
        # 폼 데이터 수집
        categories = request.form.getlist('categories')
        per_cat = int(request.form.get('per_category') or 5)
        regions = request.form.getlist('regions')
        
        recommend_training = (request.form.get('recommend_training') or "no").lower()
        training_category_name = (request.form.get('training_category') or "").strip()
        
        # 기업 데이터 검색 (새로운 서비스 사용)
        try:
            if company_service:
                company_rows = company_service.search_companies(categories, per_cat)
            else:
                # 백업: 기존 함수 사용
                all_companies = fetch_theise_table()
                company_rows = []
                if all_companies and company_service:
                    company_rows = company_service.filter_companies_by_categories(
                        all_companies, categories, per_cat
                    )
                    
            if not company_rows:
                return render_template("main.html", error="회사 데이터를 가져올 수 없습니다.")
                    
        except Exception as e:
            return render_template("main.html", error=f"조회 실패: {e}")

        training_rows: List[Dict] = []
        training_error: str = ""
        
        # 훈련 정보 검색 (새로운 서비스 사용)
        if recommend_training == "yes":
            if training_category_name:
                try:
                    if training_service:
                        # 새로운 서비스의 카테고리 검증
                        if training_service.validate_categories([training_category_name]):
                            training_rows = training_service.search_trainings_by_categories(
                                [training_category_name], regions
                            )
                        else:
                            training_error = f"유효하지 않은 훈련 카테고리: {training_category_name}"
                    else:
                        # 백업: 기존 함수 사용
                        training_rows = search_trainings_by_categories([training_category_name], regions)
                        
                    if not training_rows and not training_error:
                        training_error = (
                            f"일치하는 훈련 정보를 찾지 못했습니다. "
                            f"(선택 카테고리: {training_category_name} | 지역: {', '.join(regions)})"
                        )
                except Exception as e:
                    training_error = f"훈련 검색 중 오류: {e}"
            else:
                training_error = "훈련 카테고리를 선택해주세요."
        # 기업 검색은 recommend_training 값과 관계없이 항상 동작

        # 이메일 발송 (새로운 서비스 사용)
        recipient_email = request.form.get("email")
        user_name = request.form.get("user_name", "")
        
        # 사용자 검색 정보 저장 (이메일이 있는 경우)
        if recipient_email:
            try:
                newsletter_scheduler.add_search_user(
                    email=recipient_email,
                    user_name=user_name,
                    job_skill=', '.join(categories) if categories else "",
                    experience=training_category_name if recommend_training == "yes" else "",  # 훈련 분야 저장
                    salary="",      # 기업 검색에서는 연봉 정보 없음
                    regions=regions,
                    search_type="company_search"
                )
            except Exception as e:
                print(f"⚠️ 사용자 검색 정보 저장 실패: {e}")
        
        if recipient_email and (company_rows or training_rows):
            # 새로운 이메일 서비스 사용 (개선된 템플릿)
            search_info = {
                "categories": categories,
                "per_category": per_cat,
                "regions": regions,
                "recommend_training": recommend_training,
                "training_categories": [training_category_name] if training_category_name else []
            }
            
            # 항상 새로운 이메일 서비스를 우선 사용
            try:
                from email_service import EmailService
                # 글로벌 변수 대신 로컬 변수 사용
                current_email_service = email_service if email_service is not None else EmailService()
                
                print(f"📧 개선된 이메일 템플릿으로 발송 시작: {recipient_email}")
                success = current_email_service.send_search_results_email(
                    recipient_email, user_name, company_rows, training_rows, search_info
                )
                if success:
                    print(f"✅ 이메일 발송 성공: {recipient_email}")
                else:
                    print(f"❌ 이메일 발송 실패: {recipient_email}")
                    
            except Exception as e:
                print(f"⚠️ 새로운 이메일 서비스 오류, 백업 사용: {e}")
                success = send_search_results_email_backup(
                    recipient_email, user_name, company_rows, training_rows, 
                    categories, [training_category_name] if training_category_name else [], regions
                )
                
            if not success:
                print(f"⚠️ 이메일 발송 실패: {recipient_email}")

        # 결과 저장 및 리다이렉트
        job_id = uuid.uuid4().hex
        RESULTS[job_id] = {
            "filters": {
                "categories": categories or ["(전체)"],
                "per_category": per_cat,
                "regions": regions or ["(전체)"],
                "훈련추천": "예" if recommend_training == "yes" else "아니요",
                "선택카테고리": [training_category_name] if (recommend_training == "yes" and training_category_name) else [],
            },
            "rows": company_rows,
            "columns": ["회사 유형", "회사명", "링크"],
            "trainings": training_rows,
            "training_columns": ["훈련명", "기관명", "주소"],  # 업데이트된 컬럼명
            "training_error": training_error,
        }
        return redirect(url_for("result_page", job_id=job_id))
        
    except Exception as e:
        print(f"❌ 기업 검색 오류: {e}")
        return render_template("main.html", error="검색 중 오류가 발생했습니다. 다시 시도해주세요.")

@app.route("/result/<job_id>", methods=["GET"])
def result_page(job_id):
    """검색 결과 페이지"""
    payload = RESULTS.get(job_id)
    if not payload:
        return "결과가 만료되었거나 존재하지 않습니다.", 404
    return render_template("results.html", **payload)

# === 뉴스레터 관련 라우트 ===

@app.route("/test_post", methods=["GET", "POST"])
def test_post():
    """POST 요청 테스트"""
    if request.method == "GET":
        return """
        <html>
        <body>
            <h1>POST 테스트</h1>
            <form method="POST">
                <input type="text" name="test_data" value="테스트" required>
                <button type="submit">전송</button>
            </form>
        </body>
        </html>
        """
    else:  # POST
        test_data = request.form.get('test_data', '')
        print(f"🔍 테스트 POST 요청 받음: {test_data}")
        return f"<h1>POST 성공!</h1><p>받은 데이터: {test_data}</p>"

@app.route("/newsletter", methods=["GET", "POST"])
def newsletter():
    """뉴스레터 구독 페이지 및 처리"""
    if request.method == "GET":
        response = make_response(render_template("newsletter.html"))
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
    
    # POST 요청 처리
    return newsletter_subscribe()

@app.route("/newsletter_subscribe", methods=["POST"])
def newsletter_subscribe():
    """뉴스레터 구독 처리"""
    print("🔍 뉴스레터 구독 요청 시작")
    try:
        # 폼 데이터 수집
        form_data = {
            'user_name': request.form.get('user_name', '').strip(),
            'email': request.form.get('email', '').strip(),
            'industry': request.form.get('industry', ''),
            'job_function': request.form.get('job_function', ''),
            'job_skill': request.form.get('job_skill', ''),
            'experience': request.form.get('experience', ''),
            'salary': request.form.get('salary', ''),
            'regions': request.form.getlist('regions'),  # 다중 선택
            'preferred_send_time': request.form.get('preferred_send_time', '09:00')
        }
        
        print(f"📝 수집된 폼 데이터: {form_data}")
        
        # 필수 필드 검증
        if not form_data['user_name'] or not form_data['email']:
            print("❌ 필수 필드 누락")
            return render_template("newsletter.html", 
                                 error="이름과 이메일은 필수 입력 사항입니다.")
        
        # 이메일 형식 간단 검증
        if '@' not in form_data['email']:
            print("❌ 이메일 형식 오류")
            return render_template("newsletter.html",
                                 error="올바른 이메일 형식을 입력해주세요.")
        
        # 뉴스레터 구독 추가
        print("📧 뉴스레터 구독자 추가 시작")
        result = newsletter_scheduler.add_subscriber(
            user_name=form_data['user_name'],
            email=form_data['email'],
            industry=form_data['industry'],
            job_function=form_data['job_function'],
            job_skill=form_data['job_skill'],
            experience=form_data['experience'],
            salary=form_data['salary'],
            regions=form_data['regions'],
            preferred_send_time=form_data['preferred_send_time']
        )
        
        print(f"✅ 구독자 추가 결과: {result}")
        
        # 결과 처리 (새로운 dict 형식 또는 기존 boolean 형식 모두 지원)
        if isinstance(result, dict):
            success = result.get("success", False)
            error_message = result.get("error", "구독 처리 중 오류가 발생했습니다.")
        else:
            success = result
            error_message = "구독 처리 중 오류가 발생했습니다."
        
        if success:
            print(f"✅ 구독자 추가 완료: {form_data['user_name']} ({form_data['email']})")
            print("🎯 success.html 템플릿 렌더링 시작")
            # 예쁜 구독 완료 페이지 반환
            return f"""
            <!DOCTYPE html>
            <html lang="ko">
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>구독 완료 | Chat-취피티</title>
                <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
                <style>
                    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
                    
                    * {{
                        margin: 0;
                        padding: 0;
                        box-sizing: border-box;
                    }}
                    
                    body {{
                        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
                        background: linear-gradient(135deg, #667eea 0%, #764ba2 50%, #8b5fbf 100%);
                        background-attachment: fixed;
                        min-height: 100vh;
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        padding: 20px;
                    }}
                    
                    .success-container {{
                        max-width: 700px;
                        background: rgba(255, 255, 255, 0.95);
                        backdrop-filter: blur(20px);
                        border-radius: 24px;
                        padding: 50px 40px;
                        text-align: center;
                        box-shadow: 0 20px 40px rgba(0, 0, 0, 0.1);
                        border: 1px solid rgba(255, 255, 255, 0.3);
                        position: relative;
                        overflow: hidden;
                    }}
                    
                    .success-container::before {{
                        content: '';
                        position: absolute;
                        top: 0;
                        left: 0;
                        right: 0;
                        bottom: 0;
                        background: linear-gradient(135deg, rgba(102, 126, 234, 0.05) 0%, transparent 50%);
                    }}
                    
                    .success-icon {{
                        font-size: 4em;
                        background: linear-gradient(135deg, #667eea, #764ba2);
                        -webkit-background-clip: text;
                        -webkit-text-fill-color: transparent;
                        background-clip: text;
                        margin-bottom: 20px;
                        animation: bounce 2s infinite;
                    }}
                    
                    @keyframes bounce {{
                        0%, 20%, 50%, 80%, 100% {{ transform: translateY(0); }}
                        40% {{ transform: translateY(-10px); }}
                        60% {{ transform: translateY(-5px); }}
                    }}
                    
                    .success-title {{
                        font-size: 2.2em;
                        font-weight: 700;
                        color: #1f2937;
                        margin-bottom: 15px;
                    }}
                    
                    .success-message {{
                        font-size: 1.1em;
                        color: #6b7280;
                        line-height: 1.6;
                        margin-bottom: 30px;
                    }}
                    
                    .email-info {{
                        background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, rgba(118, 75, 162, 0.1) 100%);
                        padding: 25px;
                        border-radius: 15px;
                        margin: 25px 0;
                        border: 1px solid rgba(102, 126, 234, 0.2);
                    }}
                    
                    .email-info strong {{
                        color: #667eea;
                        font-weight: 600;
                    }}
                    
                    .features-grid {{
                        display: grid;
                        grid-template-columns: 1fr 1fr;
                        gap: 20px;
                        margin: 30px 0;
                        text-align: left;
                    }}
                    
                    .feature-item {{
                        display: flex;
                        align-items: center;
                        gap: 12px;
                        padding: 15px;
                        background: rgba(102, 126, 234, 0.05);
                        border-radius: 12px;
                        border: 1px solid rgba(102, 126, 234, 0.1);
                        transition: all 0.3s ease;
                    }}
                    
                    .feature-item:hover {{
                        transform: translateY(-2px);
                        box-shadow: 0 5px 15px rgba(102, 126, 234, 0.2);
                    }}
                    
                    .feature-icon {{
                        color: #667eea;
                        font-size: 1.3em;
                        min-width: 24px;
                    }}
                    
                    .feature-text {{
                        font-size: 0.95em;
                        color: #4b5563;
                        font-weight: 500;
                    }}
                    
                    .newsletter-info {{
                        background: linear-gradient(135deg, rgba(34, 197, 94, 0.1) 0%, rgba(16, 185, 129, 0.1) 100%);
                        padding: 25px;
                        border-radius: 15px;
                        margin: 25px 0;
                        border: 1px solid rgba(34, 197, 94, 0.2);
                        text-align: left;
                    }}
                    
                    .newsletter-info h3 {{
                        color: #059669;
                        margin-bottom: 15px;
                        font-size: 1.2em;
                    }}
                    
                    .newsletter-info ul {{
                        list-style: none;
                        padding: 0;
                        margin: 0;
                    }}
                    
                    .newsletter-info li {{
                        margin-bottom: 10px;
                        padding-left: 25px;
                        position: relative;
                        color: #374151;
                        line-height: 1.5;
                    }}
                    
                    .newsletter-info li::before {{
                        content: '📋';
                        position: absolute;
                        left: 0;
                        font-size: 14px;
                    }}
                    
                    .action-buttons {{
                        display: grid;
                        grid-template-columns: 1fr 1fr;
                        gap: 15px;
                        margin-top: 30px;
                        position: relative;
                        z-index: 10;
                    }}
                    
                    .btn {{
                        padding: 14px 25px;
                        border: none;
                        border-radius: 12px;
                        font-size: 14px;
                        font-weight: 600;
                        text-decoration: none;
                        text-align: center;
                        transition: all 0.3s ease;
                        cursor: pointer;
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        gap: 8px;
                    }}
                    
                    .btn-primary {{
                        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                        color: white;
                        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
                    }}
                    
                    .btn-primary:hover {{
                        transform: translateY(-2px);
                        box-shadow: 0 8px 25px rgba(102, 126, 234, 0.4);
                    }}
                    
                    .btn-secondary {{
                        background: rgba(102, 126, 234, 0.1);
                        color: #667eea;
                        border: 1px solid rgba(102, 126, 234, 0.3);
                    }}
                    
                    .btn-secondary:hover {{
                        background: rgba(102, 126, 234, 0.15);
                        transform: translateY(-2px);
                    }}
                    
                    @media (max-width: 768px) {{
                        .success-container {{
                            margin: 20px;
                            padding: 40px 30px;
                        }}
                        
                        .features-grid {{
                            grid-template-columns: 1fr;
                        }}
                        
                        .action-buttons {{
                            grid-template-columns: 1fr;
                        }}
                    }}
                </style>
            </head>
            <body>
                <div class="success-container">
                    <div class="success-icon">🎉</div>
                    <h1 class="success-title">뉴스레터 구독 완료!</h1>
                    <p class="success-message">
                        {form_data['user_name']}님, 반도체 업계 뉴스레터 구독이 성공적으로 완료되었습니다!<br>
                        이제 매일 설정한 시간에 뉴스레터를 받아보실 수 있습니다.
                    </p>
                    
                    <div class="email-info">
                        📧 <strong>{form_data['email']}</strong>로 뉴스레터가 발송됩니다.<br>
                        🕐 매일 <strong>{form_data['preferred_send_time']}</strong>에 받으실 수 있습니다.<br>
                        🔬 관심 분야: <strong>{form_data.get('industry', '미설정')} </strong><br>
                        🦾 관심 직무: <strong>{form_data.get('job_function', '미설정')}</strong>
                    </div>
                    
                    
                    <div class="features-grid">
                        <div class="feature-item">
                            <div class="feature-icon">🤖</div>
                            <div class="feature-text"> 스마트한 뉴스 요약</div>
                        </div>
                        <div class="feature-item">
                            <div class="feature-icon">🎯</div>
                            <div class="feature-text">맞춤형 콘텐츠 큐레이션</div>
                        </div>
                        <div class="feature-item">
                            <div class="feature-icon">📱</div>
                            <div class="feature-text">모바일 최적화 디자인</div>
                        </div>
                        <div class="feature-item">
                            <div class="feature-icon">⚡</div>
                            <div class="feature-text">빠른 핵심 정보 전달</div>
                        </div>
                    </div>
                    
                    <div class="action-buttons">
                        <a href="/" class="btn btn-primary">
                            <i class="fas fa-home"></i>
                            홈으로 돌아가기
                        </a>
                        <a href="/main" class="btn btn-secondary">
                            <i class="fas fa-search"></i>
                            기업정보 검색
                        </a>
                    </div>
                </div>
            </body>
            </html>
            """
        else:
            print("❌ 구독자 추가 실패")
            return render_template("newsletter.html",
                                 error=error_message)
            
    except Exception as e:
        print(f"❌ 뉴스레터 구독 오류: {e}")
        print(f"📋 오류 상세: {type(e).__name__}: {str(e)}")
        return render_template("newsletter.html",
                             error="시스템 오류가 발생했습니다. 잠시 후 다시 시도해주세요.")

# === 관리 페이지 라우트 ===

@app.route("/manage")
def manage():
    """통합 사용자 관리 페이지 (뉴스레터 구독자 + 검색 사용자)"""
    try:
        # 통합 사용자 목록 가져오기
        all_users = newsletter_scheduler.get_all_users_unified()
        
        # 상태 메시지 처리
        status_message = None
        if request.args.get('scheduler') == 'started':
            status_message = "통합 뉴스레터 스케줄러가 시작되었습니다."
        elif request.args.get('scheduler') == 'stopped':
            status_message = "통합 뉴스레터 스케줄러가 중지되었습니다."
        elif request.args.get('scheduler') == 'already_running':
            status_message = "스케줄러가 이미 실행 중입니다."
        elif request.args.get('scheduler') == 'error':
            status_message = "스케줄러 제어 중 오류가 발생했습니다."
        
        return render_template("manage.html", 
                             users=all_users,
                             status_message=status_message)
    except Exception as e:
        print(f"❌ 관리 페이지 오류: {e}")
        return render_template("manage.html", 
                             users=[],
                             error="사용자 목록을 불러오는 중 오류가 발생했습니다.")

@app.route("/delete")
def delete_user():
    """통합 사용자 삭제 (뉴스레터 구독자 + 검색 사용자)"""
    try:
        email = request.args.get('email')
        if not email:
            print("❌ 이메일 주소가 제공되지 않았습니다.")
            return redirect("/manage")
        
        print(f"🗑️ 사용자 삭제 시작: {email}")
        
        # 최신 데이터 로드
        newsletter_scheduler.load_subscribers()
        newsletter_scheduler.load_all_users()
        
        # 통합 삭제 함수 사용
        success = newsletter_scheduler.remove_user_completely(email)
        
        if success:
            print(f"🎉 사용자 삭제 성공: {email}")
        else:
            print(f"⚠️ 사용자 삭제 실패 또는 해당 사용자 없음: {email}")
        
        return redirect("/manage")
        
    except Exception as e:
        print(f"❌ 사용자 삭제 중 심각한 오류: {e}")
        import traceback
        traceback.print_exc()
        return redirect("/manage")

@app.route("/update_form")
def update_form():
    """회원정보 수정 폼 (통합 사용자 데이터)"""
    try:
        email = request.args.get('email')
        if not email:
            return redirect("/manage")

        # 검색 사용자 정보 가져오기 (기능1 정보) - 파일에서 직접 로드
        search_user = None
        newsletter_scheduler.load_all_users()  # 최신 데이터 로드
        for user in newsletter_scheduler.all_users:
            if user['email'] == email:
                search_user = user
                break


        # 뉴스레터 구독자 정보 가져오기
        subscriber = None
        newsletter_scheduler.load_subscribers()  # 최신 데이터 로드
        subscribers = newsletter_scheduler.list_subscribers()
        for sub in subscribers:
            if sub['email'] == email:
                subscriber = sub
                break
        
        
        
        # 통합 사용자 객체 생성
        if subscriber:
            # 뉴스레터 구독자가 기본
            user = subscriber.copy()
        elif search_user:
            # 검색 사용자만 있는 경우
            user = search_user.copy()
            user['preferred_send_time'] = '09:00'  # 기본 발송 시간
            user['industry'] = ''
            user['job_function'] = ''
        else:
            # 사용자를 찾을 수 없음
            return redirect("/manage")
        
        print(f"✅ 회원정보 수정 폼 로드:")
        print(f"   - 이메일: {email}")
        print(f"   - 뉴스레터 정보: {'있음' if subscriber else '없음'}")
        print(f"   - 검색(기능1) 정보: {'있음' if search_user else '없음'}")
        
        return render_template("update_subscriber.html", 
                             user=user, 
                             search_user=search_user)
    except Exception as e:
        print(f"❌ 회원정보 수정 폼 로드 오류: {e}")
        return redirect("/manage")

@app.route("/update_subscriber", methods=["POST"])
def update_subscriber():
    """회원정보 업데이트 및 즉시 기능 실행"""
    try:
        old_email = request.form.get('email')
        new_email = request.form.get('new_email')
        user_name = request.form.get('user_name')
        preferred_send_time = request.form.get('preferred_send_time', '09:00')
        
        # 뉴스레터 관련 필드
        industry = request.form.get('industry', '')
        job_function = request.form.get('job_function', '')
        
        # 기업/훈련 검색 관련 필드
        job_skill = request.form.getlist('job_skill')  # 체크박스로 변경됨
        experience = request.form.getlist('experience')  # 체크박스로 변경됨
        regions = request.form.getlist('regions')  # 체크박스로 변경됨
        
        print(f"📝 받은 데이터: job_skill={job_skill}, experience={experience}, regions={regions}")
        
        if not old_email or not new_email or not user_name:
            return redirect("/manage")
            
        print(f"📝 회원정보 업데이트 시작: {old_email} -> {new_email}")
        
        # 기존 정보 가져오기
        newsletter_scheduler.load_subscribers()
        newsletter_scheduler.load_all_users()
        
        old_search_user = None
        old_newsletter_user = None
        
        # 기존 뉴스레터 구독자 정보 찾기
        for sub in newsletter_scheduler.subscribers:
            if sub['email'] == old_email:
                old_newsletter_user = sub.copy()
                break
                
        # 기존 검색 사용자 정보 찾기
        for user in newsletter_scheduler.all_users:
            if user['email'] == old_email:
                old_search_user = user.copy()
                break
        
        # 1. 뉴스레터 구독자 정보 업데이트
        updated_newsletter = False
        for sub in newsletter_scheduler.subscribers:
            if sub['email'] == old_email:
                sub['email'] = new_email
                sub['user_name'] = user_name
                sub['preferred_send_time'] = preferred_send_time
                
                # 산업분야/직무가 변경되었으면 업데이트
                if industry:
                    sub['industry'] = industry
                if job_function:
                    sub['job_function'] = job_function
                    
                updated_newsletter = True
                newsletter_scheduler.save_subscribers()
                print(f"✅ 뉴스레터 구독자 정보 업데이트: {old_email} -> {new_email}")
                break
        
        # 2. 검색 사용자 정보 업데이트
        updated_search = False
        for user in newsletter_scheduler.all_users:
            if user['email'] == old_email:
                user['email'] = new_email
                user['user_name'] = user_name
                user['last_search_date'] = datetime.now().isoformat()
                
                # 검색 조건이 변경되었으면 업데이트
                if job_skill:
                    user['job_skill'] = job_skill
                if experience:
                    user['experience'] = experience
                if regions:
                    user['regions'] = regions
                    
                updated_search = True
                newsletter_scheduler.save_all_users()
                print(f"✅ 검색 사용자 정보 업데이트: {old_email} -> {new_email}")
                break
        
        # 3. 기능1 검색 조건이 실제로 변경되었는지 정확하게 확인하고 즉시 검색 실행
        search_conditions_changed = False
        
        if old_search_user:
            # 기존 검색 사용자가 있는 경우에만 변경사항 확인
            
            # 기존 값 정규화 (None이나 빈 문자열을 빈 리스트로 변환)
            old_job_skill = old_search_user.get('job_skill', [])
            if isinstance(old_job_skill, str):
                old_job_skill = [s.strip() for s in old_job_skill.split(',') if s.strip()] if old_job_skill else []
            elif not old_job_skill:
                old_job_skill = []
                
            old_experience = old_search_user.get('experience', [])
            if isinstance(old_experience, str):
                old_experience = [s.strip() for s in old_experience.split(',') if s.strip()] if old_experience else []
            elif not old_experience:
                old_experience = []
                
            old_regions = old_search_user.get('regions', [])
            if not old_regions:
                old_regions = []
            
            # 새 값 정규화
            new_job_skill = job_skill if job_skill else []
            new_experience = experience if experience else []
            new_regions = regions if regions else []
            
            # 정확한 변경사항 확인 (리스트 정렬 후 비교)
            job_skill_changed = sorted(new_job_skill) != sorted(old_job_skill)
            experience_changed = sorted(new_experience) != sorted(old_experience)
            regions_changed = sorted(new_regions) != sorted(old_regions)
            
            search_conditions_changed = job_skill_changed or experience_changed or regions_changed
            
            if search_conditions_changed:
                print(f"🔍 기능1 검색 조건 변경 감지: {new_email}")
                print(f"   - 기업 유형 변경: {old_job_skill} → {new_job_skill} ({'예' if job_skill_changed else '아니요'})")
                print(f"   - 훈련 분야 변경: {old_experience} → {new_experience} ({'예' if experience_changed else '아니요'})")
                print(f"   - 지역 변경: {old_regions} → {new_regions} ({'예' if regions_changed else '아니요'})")
                
                # 검색 조건이 실제로 변경되었고, 새로운 조건이 비어있지 않은 경우에만 검색 실행
                if new_job_skill or new_experience or new_regions:
                    try:
                        from threading import Thread
                        search_thread = Thread(
                            target=execute_immediate_search,
                            args=(new_email, user_name, new_job_skill, new_experience, new_regions)
                        )
                        search_thread.daemon = True
                        search_thread.start()
                        print(f"🚀 기능1 즉시 검색 백그라운드 실행 시작: {new_email}")
                    except Exception as e:
                        print(f"❌ 기능1 즉시 검색 실행 오류: {e}")
                else:
                    print(f"ℹ️ 새로운 검색 조건이 비어있어 검색을 실행하지 않음: {new_email}")
            else:
                print(f"ℹ️ 기능1 검색 조건 변경 없음: {new_email}")
        elif (job_skill or experience or regions):
            # 기존 검색 사용자가 없지만 새로운 검색 조건이 있는 경우
            # 이 경우는 검색 이메일을 보내지 않음 (새로 추가된 조건이므로)
            print(f"ℹ️ 새로운 사용자에게 검색 조건 추가됨 (이메일 발송 안함): {new_email}")
        
        # 4. 기능2 뉴스레터 설정이 변경되었으면 스케줄 업데이트
        if old_newsletter_user and (industry or job_function or preferred_send_time != old_newsletter_user.get('preferred_send_time', '09:00')):
            newsletter_changed = (
                industry != old_newsletter_user.get('industry', '') or
                job_function != old_newsletter_user.get('job_function', '') or
                preferred_send_time != old_newsletter_user.get('preferred_send_time', '09:00')
            )
            
            if newsletter_changed:
                print(f"📧 기능2 뉴스레터 설정 변경 감지: {new_email}")
                print(f"   - 발송시간: {old_newsletter_user.get('preferred_send_time', '09:00')} -> {preferred_send_time}")
                print(f"   - 산업분야: {old_newsletter_user.get('industry', '')} -> {industry}")
                print(f"   - 직무: {old_newsletter_user.get('job_function', '')} -> {job_function}")
        
        print(f"✅ 회원정보 업데이트 완료: {old_email} -> {new_email}")
        return redirect("/manage")
        
    except Exception as e:
        print(f"❌ 회원정보 업데이트 오류: {e}")
        return redirect("/manage")

def execute_immediate_search(email, user_name, job_skill, experience, regions):
    """즉시 검색 실행 함수 (백그라운드) - 새로운 서비스 사용"""
    try:
        print(f"🔍 즉시 검색 시작: {email}")
        
        # 회사 검색 (새로운 서비스 사용)
        company_results = []
        if job_skill and company_service:
            try:
                company_results = company_service.search_companies(job_skill, per_category=5)
                print(f"📊 회사 검색 결과: {len(company_results)}건")
            except Exception as e:
                print(f"❌ 회사 검색 오류: {e}")
        
        # 훈련 검색 (새로운 서비스 사용)
        training_results = []
        if experience and training_service:
            try:
                training_results = training_service.search_trainings_by_categories(experience, regions)
                print(f"📚 훈련 검색 결과: {len(training_results)}건")
            except Exception as e:
                print(f"❌ 훈련 검색 오류: {e}")
        
        # 이메일 전송 (새로운 서비스 사용)
        if company_results or training_results:
            search_info = {
                "categories": job_skill,
                "per_category": 5,
                "regions": regions,
                "recommend_training": "yes" if experience else "no",
                "training_categories": experience if experience else []
            }
            
            # 항상 새로운 이메일 서비스를 우선 사용
            try:
                from email_service import EmailService
                current_email_service = EmailService()
                
                print(f"📧 개선된 이메일 템플릿으로 즉시 검색 결과 발송: {email}")
                success = current_email_service.send_search_results_email(
                    email, user_name, company_results, training_results, search_info
                )
                
            except Exception as e:
                print(f"⚠️ 새로운 이메일 서비스 오류, 백업 사용 (즉시 검색): {e}")
                success = send_search_results_email_backup(
                    email, user_name, company_results, training_results, 
                    job_skill, experience, regions
                )
                
            if success:
                print(f"✅ 즉시 검색 결과 이메일 전송 성공: {email}")
            else:
                print(f"❌ 즉시 검색 결과 이메일 전송 실패: {email}")
        else:
            print(f"⚠️ 검색 결과가 없어 이메일을 전송하지 않음: {email}")
            
    except Exception as e:
        print(f"❌ 즉시 검색 실행 오류: {e}")

def send_search_results_email_backup(email, user_name, company_results, training_results, job_skill, experience, regions):
    """검색 결과 이메일 전송 (기존 방식 백업)"""
    try:
        from my_email import send_email
        
        # 이메일 제목
        subject = f"📍 {user_name}님, 기업정보 및 훈련과정과 관련된 검색 결과를 안내드려요📍"
        
        # 간단한 HTML 이메일 내용 생성
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.6; color: #333;">
            <div style="max-width: 800px; margin: 0 auto; padding: 20px;">
                <h1 style="color: #2c3e50;">🔍 {user_name}님을 위한 검색 결과</h1>
                
                <h2>📋 검색 조건</h2>
                <ul>
                    <li><strong>기업 카테고리:</strong> {', '.join(job_skill) if job_skill else '전체'}</li>
                    <li><strong>훈련 분야:</strong> {', '.join(experience) if experience else '없음'}</li>
                    <li><strong>지역:</strong> {', '.join(regions) if regions else '전체'}</li>
                </ul>
                
                <h2>🏢 기업 검색 결과 ({len(company_results)}개)</h2>
                <table style="width: 100%; border-collapse: collapse;">
                    <thead>
                        <tr style="background-color: #f0f0f0;">
                            <th style="padding: 8px; border: 1px solid #ddd;">회사 유형</th>
                            <th style="padding: 8px; border: 1px solid #ddd;">회사명</th>
                            <th style="padding: 8px; border: 1px solid #ddd;">링크</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        for company in company_results:
            html_content += f"""
                        <tr>
                            <td style="padding: 8px; border: 1px solid #ddd;">{company['회사 유형']}</td>
                            <td style="padding: 8px; border: 1px solid #ddd;">{company['회사명']}</td>
                            <td style="padding: 8px; border: 1px solid #ddd;">
                                {'<a href="' + company['링크'] + '">바로가기</a>' if company['링크'] else '링크 없음'}
                            </td>
                        </tr>
            """
        
        html_content += f"""
                    </tbody>
                </table>
                
                <h2>🎓 훈련 검색 결과 ({len(training_results)}개)</h2>
                <table style="width: 100%; border-collapse: collapse;">
                    <thead>
                        <tr style="background-color: #f0f0f0;">
                            <th style="padding: 8px; border: 1px solid #ddd;">기관명</th>
                            <th style="padding: 8px; border: 1px solid #ddd;">프로그램</th>
                            <th style="padding: 8px; border: 1px solid #ddd;">주소</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        for training in training_results:
            html_content += f"""
                        <tr>
                            <td style="padding: 8px; border: 1px solid #ddd;">{training['기관명']}</td>
                            <td style="padding: 8px; border: 1px solid #ddd;">{training['프로그램']}</td>
                            <td style="padding: 8px; border: 1px solid #ddd;">{training['주소']}</td>
                        </tr>
            """
        
        html_content += """
                    </tbody>
                </table>
                
                <p>※ Chat-취피티에서 제공하는 검색 결과입니다.</p>
            </div>
        </body>
        </html>
        """

        return send_email(email, subject, html_content, "html")
        
    except Exception as e:
        print(f"❌ 백업 이메일 전송 오류: {e}")
        return False

@app.route("/deactivate")
def deactivate_subscriber():
    """구독자 비활성화"""
    try:
        email = request.args.get('email')
        if email:
            success = newsletter_scheduler.deactivate_subscriber(email)
            if success:
                print(f"⏸️ 구독자 비활성화 완료: {email}")
            else:
                print(f"❌ 구독자 비활성화 실패: {email}")
        return redirect("/manage")
    except Exception as e:
        print(f"❌ 구독자 비활성화 오류: {e}")
        return redirect("/manage")

@app.route("/reactivate")
def reactivate_subscriber():
    """구독자 재활성화"""
    try:
        email = request.args.get('email')
        if email:
            success = newsletter_scheduler.reactivate_subscriber(email)
            if success:
                print(f"▶️ 구독자 재활성화 완료: {email}")
            else:
                print(f"❌ 구독자 재활성화 실패: {email}")
        return redirect("/manage")
    except Exception as e:
        print(f"❌ 구독자 재활성화 오류: {e}")
        return redirect("/manage")

@app.route("/convert_to_subscriber")
def convert_to_subscriber():
    """검색 사용자를 뉴스레터 구독자로 전환"""
    try:
        email = request.args.get('email')
        if email:
            # 검색 사용자 정보 찾기
            search_user = None
            for user in newsletter_scheduler.all_users:
                if user['email'] == email:
                    search_user = user
                    break
            
            if search_user:
                # 뉴스레터 구독자로 추가
                success = newsletter_scheduler.add_subscriber(
                    user_name=search_user.get('user_name', ''),
                    email=email,
                    industry='',
                    job_function='',
                    job_skill=search_user.get('job_skill', ''),
                    experience=search_user.get('experience', ''),
                    salary=search_user.get('salary', ''),
                    regions=search_user.get('regions', []),
                    preferred_send_time='09:00'
                )
                
                if success:
                    print(f"✅ 검색 사용자를 구독자로 전환 완료: {email}")
                else:
                    print(f"❌ 구독자 전환 실패: {email}")
        
        return redirect("/manage")
    except Exception as e:
        print(f"❌ 구독자 전환 오류: {e}")
        return redirect("/manage")

@app.route("/delete_search_user")
def delete_search_user():
    """검색 사용자 삭제"""
    try:
        email = request.args.get('email')
        if email:
            # 검색 사용자 목록에서 삭제
            newsletter_scheduler.all_users = [
                user for user in newsletter_scheduler.all_users 
                if user['email'] != email
            ]
            newsletter_scheduler.save_all_users()
            print(f"🗑️ 검색 사용자 삭제 완료: {email}")
        
        return redirect("/manage")
    except Exception as e:
        print(f"❌ 검색 사용자 삭제 오류: {e}")
        return redirect("/manage")

# === 뉴스레터 발송 관련 라우트 ===

@app.route("/send-newsletter")
def send_newsletter_now():
    """즉시 뉴스레터 발송 (테스트용)"""
    try:
        # 활성 구독자 목록 가져오기
        subscribers = newsletter_scheduler.list_subscribers(active_only=True)
        
        if not subscribers:
            return render_template("manage.html", 
                                 error="발송할 구독자가 없습니다.",
                                 subscribers=[])
        
        print(f"📤 즉시 뉴스레터 발송 시작 - 대상: {len(subscribers)}명")
        
        # 뉴스레터 발송 실행
        success_count = 0
        for subscriber in subscribers:
            try:
                result = newsletter_scheduler.send_to_subscriber(subscriber)
                if result:
                    success_count += 1
                    print(f"✅ {subscriber['user_name']} - 발송 완료")
                else:
                    print(f"❌ {subscriber['user_name']} - 발송 실패")
            except Exception as e:
                print(f"❌ {subscriber['user_name']} - 발송 오류: {e}")
        
        # 결과 로그 기록
        newsletter_scheduler.log_newsletter_sent(success_count, len(subscribers))
        
        print(f"📊 뉴스레터 발송 완료: {success_count}/{len(subscribers)}명")
        
        status_message = f"뉴스레터 발송 완료: {success_count}/{len(subscribers)}명"
        return redirect(f"/manage?newsletter=sent&success={success_count}&total={len(subscribers)}")
        
    except Exception as e:
        print(f"❌ 뉴스레터 발송 오류: {e}")
        return redirect("/manage?newsletter=error")

# === 피드백 처리 라우트 ===

@app.route("/send_feedback", methods=["POST"])
def send_feedback():
    """개발자에게 피드백 메시지 전송"""
    try:
        # 폼 데이터 수집
        name = request.form.get('name', '익명')
        email = request.form.get('email', '')
        message = request.form.get('message', '')
        
        if not message.strip():
            return redirect("/?feedback=empty")
        
        # 현재 시간
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 피드백을 JSON 파일에 저장
        feedback_data = {
            "id": str(uuid.uuid4())[:8],  # 짧은 고유 ID
            "name": name if name else "익명",
            "email": email if email else "",
            "message": message,
            "timestamp": current_time,
            "status": "new"  # new, read, replied
        }
        
        # feedback.json 파일에 저장
        feedback_file = "feedback.json"
        try:
            # 기존 피드백 데이터 로드
            if os.path.exists(feedback_file):
                with open(feedback_file, 'r', encoding='utf-8') as f:
                    feedbacks = json.load(f)
            else:
                feedbacks = []
            
            # 새 피드백 추가 (최신순으로 정렬)
            feedbacks.insert(0, feedback_data)
            
            # 파일에 저장
            with open(feedback_file, 'w', encoding='utf-8') as f:
                json.dump(feedbacks, f, ensure_ascii=False, indent=2)
            
            print(f"💾 피드백 저장 완료: {feedback_data['id']}")
            
        except Exception as e:
            print(f"❌ 피드백 저장 오류: {e}")
        
        # 피드백 이메일 내용 구성 (개선된 이메일 서비스 사용)
        feedback_subject = f"💌 Chat-취피티 사용자 피드백 - {current_time}"
        
        # 개선된 이메일 서비스를 사용한 피드백 전송
        try:
            if email_service is None:
                from email_service import EmailService
                current_email_service = EmailService()
            else:
                current_email_service = email_service
            
            success = current_email_service.send_feedback_email(
                developer_email="junhoe99@naver.com",  # 실제 개발자 이메일로 변경
                feedback_data=feedback_data
            )
            
        except Exception as e:
            print(f"⚠️ 새로운 이메일 서비스 오류, 기존 방식 사용: {e}")
            # 백업: 기존 방식으로 발송
            from my_email import send_email
            success = send_email(
                to_email="junhoe99@naver.com",
                subject=feedback_subject,
                body=f"<h3>피드백</h3><p>보낸 사람: {name} ({email})</p><p>내용: {message}</p>"
            )
        
        if success:
            return jsonify({
                'status': 'success',
                'message': '피드백이 성공적으로 전송되었습니다! 소중한 의견 감사합니다.'
            })
        else:
            return jsonify({
                'status': 'error', 
                'message': '피드백 전송에 실패했습니다. 다시 시도해주세요.'
            })
            
    except Exception as e:
        print(f"❌ 피드백 처리 오류: {e}")
        return redirect("/?feedback=error")

# === 스케줄러 제어 라우트 ===

@app.route("/start-scheduler")
def start_scheduler():
    """통합 스케줄러 시작"""
    try:
        success = start_integrated_scheduler()
        if success:
            print("🚀 통합 뉴스레터 스케줄러 시작")
            return redirect("/manage?scheduler=started")
        else:
            return redirect("/manage?scheduler=already_running")
    except Exception as e:
        print(f"❌ 스케줄러 시작 오류: {e}")
        return redirect("/manage?scheduler=error")

@app.route("/stop-scheduler")
def stop_scheduler():
    """통합 스케줄러 중지"""
    try:
        stop_integrated_scheduler()
        print("⏹️ 통합 뉴스레터 스케줄러 중지")
        return redirect("/manage?scheduler=stopped")
    except Exception as e:
        print(f"❌ 스케줄러 중지 오류: {e}")
        return redirect("/manage?scheduler=error")

if __name__ == "__main__":
    import os
    
    print("🚀 Flask 애플리케이션을 시작합니다...")
    print("📱 접속 주소: http://127.0.0.1:2003")
    print("🔧 개발 모드로 실행 중...")
    
    # Flask auto-reload로 인한 중복 실행 방지
    # WERKZEUG_RUN_MAIN이 'true'일 때만 스케줄러 시작 (재시작된 자식 프로세스에서만)
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        print("\n🤖 자동 뉴스레터 스케줄러 초기화 중...")
        start_integrated_scheduler()
        print("🎉 자동 뉴스레터 스케줄러가 시작되었습니다!")
        print("✅ 이제 사용자가 설정한 시간에 자동으로 뉴스레터가 발송됩니다!")
        print("💡 별도의 스케줄러 실행이 필요하지 않습니다!")
    else:
        print("🔄 Flask 메인 프로세스 시작 중...")
    
    # Flask 앱 실행
    app.run(host="0.0.0.0", port=2003, debug=True)
