import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from typing import Dict, List, Optional
import sys
import os

# Windows 환경에서 인코딩 문제 해결
if sys.platform.startswith('win'):
    import locale
    os.environ['PYTHONIOENCODING'] = 'utf-8'

# -------------------------
# 네이버 SMTP 계정 정보
# -------------------------
SMTP_SERVER = "smtp.naver.com"
SMTP_PORT = 587
EMAIL = "shk6650@naver.com"       # 발신자 이메일
PASSWORD = "PY6JMZXDS3Y4"          # 앱 비밀번호

def send_email(to_email, subject, body, content_type="plain"):
    """이메일 발송 함수 (텍스트 또는 HTML 지원) - Windows 환경 최적화"""
    try:
        # Windows 환경에서 인코딩 문제 해결
        if sys.platform.startswith('win'):
            # 제목과 본문을 UTF-8로 명시적 처리
            if isinstance(subject, str):
                subject = subject.encode('utf-8').decode('utf-8')
            if isinstance(body, str):
                body = body.encode('utf-8').decode('utf-8')
        
        if content_type == "html":
            msg = MIMEText(body, "html", "utf-8")
        else:
            msg = MIMEText(body, "plain", "utf-8")
            
        msg["From"] = EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject  # Windows에서는 단순하게 처리

        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL, PASSWORD)
        
        # Windows 환경에서는 sendmail 사용
        if sys.platform.startswith('win'):
            text = msg.as_string()
            server.sendmail(EMAIL, to_email, text)
        else:
            server.send_message(msg)
        
        server.quit()
        server.quit()
        print(f"✅ 이메일 전송 성공: {to_email}")
        return True
    except Exception as e:
        print("❌ 이메일 전송 실패:", e)
        return False

def send_newsletter(recipient_email: str, user_name: str, news_data: Dict, user_interests: Dict = None):
    """뉴스레터 HTML 이메일 발송 함수"""
    try:
        # 이메일 메시지 생성
        message = MIMEMultipart("alternative")
        today_date = datetime.now().strftime('%Y년 %m월 %d일')
        subject = f"📰 {user_name}님, 🔥따끈따끈🔥한 {today_date}자 키워드 브리핑을 보내드려요"
        
        # 제목 인코딩 처리 - 더 안전한 방법
        from email.header import Header
        encoded_subject = Header(subject, "utf-8")
        message["Subject"] = str(encoded_subject)
        message["From"] = EMAIL
        message["To"] = recipient_email
        
        # HTML 콘텐츠 생성
        html_content = generate_html_content(user_name, news_data, user_interests)
        
        # HTML 파트 추가
        html_part = MIMEText(html_content, "html", "utf-8")
        message.attach(html_part)
        
        # SMTP 서버로 전송
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL, PASSWORD)
        text = message.as_string()
        server.sendmail(EMAIL, recipient_email, text)
        server.quit()
        
        print(f"✅ 뉴스레터 전송 성공: {user_name} ({recipient_email})")
        return True
        
    except Exception as e:
        print(f"❌ 뉴스레터 전송 실패 ({recipient_email}): {e}")
        return False

def generate_html_content(user_name: str, news_data: Dict, user_interests: Dict = None):
    """뉴스레터 HTML 콘텐츠 생성"""
    
    # 사용자 관심사 정보
    interests_info = ""
    if user_interests:
        industry = user_interests.get('industry', '')
        job_function = user_interests.get('job_function', '')
        if industry or job_function:
            interests_info = f"<p style='color: #666; margin: 10px 0;'>관심 분야: {industry} / {job_function}</p>"
    
    # 뉴스 콘텐츠 생성
    news_sections = ""
    total_news = 0
    
    for keyword, news_list in news_data.items():
        if not news_list:
            continue
            
        total_news += len(news_list)
        
        news_sections += f"""
        <div style="margin: 30px 0; border: 2px solid #e9ecef; border-radius: 15px; overflow: hidden; box-shadow: 0 4px 8px rgba(0,0,0,0.1);">
            <div style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; text-align: center;">
                <h2 style="margin: 0; font-size: 20px;">🔍 "{keyword}" 관련 뉴스 ({len(news_list)}건)</h2>
            </div>
            <div style="padding: 25px; background: #f8f9fa;">
        """
        
        for i, news in enumerate(news_list[:5], 1):  # 최대 5개 뉴스
            # 안전한 데이터 추출
            title = news.get('title', '제목 없음')
            link = news.get('link', '#')
            
            # description이나 summary 중 더 나은 것 선택
            description = news.get('description', '')
            summary = news.get('summary', '')
            
            # 표시할 내용 결정 (더 긴 것 또는 의미있는 것 선택)
            display_content = ""
            if len(summary) > 100 and '브라우저가' not in summary and 'video 태그' not in summary:
                display_content = summary[:300] + "..." if len(summary) > 300 else summary
            elif len(description) > 50:
                display_content = description[:300] + "..." if len(description) > 300 else description
            else:
                display_content = "요약 내용을 불러올 수 없습니다."
            
            # HTML 태그 제거 및 텍스트 정리
            import re
            display_content = re.sub(r'<[^>]+>', '', display_content)  # HTML 태그 제거
            display_content = display_content.replace('&nbsp;', ' ')  # HTML 엔티티 변환
            display_content = display_content.replace('&lt;', '<').replace('&gt;', '>')
            display_content = display_content.strip()
            
            if not display_content or len(display_content) < 10:
                display_content = "이 뉴스의 요약 내용을 확인하려면 링크를 클릭해주세요."
            
            pub_date = news.get('pub_date', '')[:16] if news.get('pub_date') else '날짜 정보 없음'
            
            news_sections += f"""
            <div style="background: white; padding: 20px; margin: 15px 0; border-radius: 12px; border-left: 5px solid #007bff; box-shadow: 0 2px 6px rgba(0,0,0,0.1);">
                <div style="display: flex; align-items: center; margin-bottom: 10px;">
                    <span style="background: #007bff; color: white; padding: 5px 10px; border-radius: 20px; font-size: 12px; font-weight: bold; margin-right: 10px;">
                        #{i}
                    </span>
                    <h3 style="margin: 0; color: #2c3e50; font-size: 16px; line-height: 1.4;">{title}</h3>
                </div>
                <p style="margin: 10px 0; color: #555; font-size: 14px; line-height: 1.6;">{display_content}</p>
                <div style="margin-top: 15px; display: flex; justify-content: space-between; align-items: center;">
                    <a href="{link}" target="_blank" 
                       style="background: linear-gradient(45deg, #007bff, #0056b3); color: white; padding: 8px 16px; 
                              border-radius: 20px; text-decoration: none; font-size: 13px; font-weight: bold;">
                        📰 기사 읽기
                    </a>
                    <span style="color: #999; font-size: 12px;">
                        📅 {pub_date}
                    </span>
                </div>
            </div>
            """
        
        news_sections += """
            </div>
        </div>
        """
    
    # 전체 HTML 구성
    html_content = f"""
    <!DOCTYPE html>
    <html lang="ko">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>🔥 오늘의 HOT 뉴스</title>
    </head>
    <body style="font-family: 'Malgun Gothic', Arial, sans-serif; line-height: 1.6; margin: 0; padding: 0; background-color: #f5f5f5;">
        <div style="max-width: 800px; margin: 0 auto; background: white; box-shadow: 0 0 20px rgba(0,0,0,0.1);">
            
            <!-- 헤더 -->
            <div style="background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%); color: white; padding: 40px; text-align: center;">
                <h1 style="margin: 0; font-size: 28px; font-weight: bold;">📰 취업 뉴스레터</h1>
                <p style="margin: 10px 0 0 0; font-size: 16px; opacity: 0.9;">반도체 분야 맞춤형 뉴스 - {datetime.now().strftime('%Y년 %m월 %d일')}</p>
            </div>
            
            <!-- 인사말 -->
            <div style="padding: 30px; background: white;">
                <div style="background: #e8f4fd; padding: 25px; border-radius: 15px; border-left: 5px solid #007bff;">
                    <h2 style="margin: 0 0 10px 0; color: #2c3e50;">안녕하세요, {user_name}님! 오늘도 좋은 정보 가져왔어요!👋</h2>
                    <p style="margin: 0; color: #555; font-size: 16px;">오늘의 반도체 시장 관련 뉴스를 정리해서 보내드립니다.</p>
                    {interests_info}
                </div>
            </div>
            
            <!-- 뉴스 섹션 -->
            <div style="padding: 0 30px;">
                <div style="text-align: center; margin: 20px 0;">
                    <h2 style="color: #2c3e50; margin: 0;">📊 오늘의 뉴스 요약</h2>
                    <p style="color: #666; margin: 10px 0;">총 {total_news}건의 뉴스를 수집했습니다</p>
                </div>
                
                {news_sections if news_sections else '<p style="text-align: center; color: #666; padding: 40px;">오늘은 관련 뉴스가 없습니다.</p>'}
            </div>
            
            <!-- 푸터 -->
            <div style="background: #2c3e50; color: white; padding: 30px; text-align: center;">
                <h3 style="margin: 0 0 15px 0;">📧 뉴스레터 정보</h3>
                <p style="margin: 5px 0; opacity: 0.8;">발송: 반도체 시장 뉴스레터 시스템</p>
                <p style="margin: 5px 0; opacity: 0.8;">이메일: {EMAIL}</p>
                <p style="margin: 15px 0 0 0; font-size: 12px; opacity: 0.6;">
                    이 메일은 자동으로 발송되었습니다. 매일 업데이트된 뉴스를 받아보세요! 🚀
                </p>
            </div>
        </div>
    </body>
    </html>
    """
    
    return html_content