# email_service.py
# 이메일 발송 관련 기능을 담당하는 모듈 (기존 my_email.py 확장)

import sys
import os
from datetime import datetime
from typing import Dict, List, Optional

# 기존 my_email 모듈 import
try:
    from my_email import send_email
except ImportError as e:
    print(f"⚠️ my_email 모듈 import 오류: {e}")
    
    def send_email(to_email, subject, body, email_type="html"):
        """대체 이메일 함수 (실제 환경에서는 my_email.py 사용)"""
        print(f"📧 이메일 발송 (모의): {to_email}")
        print(f"제목: {subject}")
        return True

class EmailService:
    """이메일 발송 서비스 클래스"""
    
    def __init__(self):
        self.email_templates = {}
        self._init_templates()
    
    def _init_templates(self):
        """이메일 템플릿 초기화"""
        # 기본 스타일 정의 (개선된 모던 디자인)
        self.base_style = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;600;700&display=swap');
            
            * { box-sizing: border-box; }
            
            body { 
                font-family: 'Noto Sans KR', 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
                line-height: 1.6; 
                color: #2d3748; 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                margin: 0; 
                padding: 20px;
            }
            
            .email-wrapper {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                padding: 30px 20px;
                min-height: 100vh;
            }
            
            .container { 
                max-width: 900px; 
                margin: 0 auto; 
                background-color: #ffffff; 
                border-radius: 20px; 
                box-shadow: 0 25px 50px rgba(0,0,0,0.15);
                overflow: hidden;
                position: relative;
            }
            
            .container::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                height: 6px;
                background: linear-gradient(90deg, #667eea 0%, #764ba2 50%, #f093fb 100%);
            }
            
            .header { 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                color: white; 
                padding: 40px 30px; 
                text-align: center; 
                position: relative;
                overflow: hidden;
            }
            
            .header::before {
                content: '';
                position: absolute;
                top: -50%;
                left: -50%;
                width: 200%;
                height: 200%;
                background: radial-gradient(circle, rgba(255,255,255,0.1) 0%, transparent 70%);
                animation: float 6s ease-in-out infinite;
            }
            
            @keyframes float {
                0%, 100% { transform: translateY(0px) rotate(0deg); }
                50% { transform: translateY(-20px) rotate(180deg); }
            }
            
            .header h1 { 
                margin: 0; 
                font-size: 36px; 
                font-weight: 700; 
                position: relative;
                z-index: 2;
                text-shadow: 0 2px 4px rgba(0,0,0,0.1);
                letter-spacing: -0.5px;
            }
            
            .header p { 
                margin: 20px 0 0 0; 
                opacity: 0.95; 
                font-size: 20px; 
                font-weight: 300;
                position: relative;
                z-index: 2;
            }
            
            .search-conditions { 
                background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%); 
                padding: 40px 30px; 
                margin: 0; 
                border-bottom: 1px solid #e2e8f0;
                position: relative;
            }
            
            .search-conditions::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: url('data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><pattern id="grain" width="100" height="100" patternUnits="userSpaceOnUse"><circle cx="25" cy="25" r="1" fill="rgba(102,126,234,0.03)"/><circle cx="75" cy="75" r="1" fill="rgba(118,75,162,0.03)"/></pattern></defs><rect width="100%" height="100%" fill="url(%23grain)"/></svg>');
                opacity: 0.5;
            }
            
            .search-conditions h3 {
                color: #2d3748; 
                margin-bottom: 30px; 
                font-size: 24px; 
                font-weight: 700;
                display: flex;
                align-items: center;
                gap: 12px;
                position: relative;
                z-index: 2;
            }
            
            .condition-grid { 
                display: grid; 
                gap: 20px; 
                grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                position: relative;
                z-index: 2;
            }
            
            .condition-item { 
                background: white; 
                padding: 25px; 
                border-radius: 16px; 
                border-left: 6px solid #667eea;
                box-shadow: 0 8px 25px rgba(0,0,0,0.08);
                transition: all 0.3s ease;
                font-size: 16px;
                position: relative;
                overflow: hidden;
            }
            
            .condition-item::before {
                content: '';
                position: absolute;
                top: 0;
                right: 0;
                width: 60px;
                height: 60px;
                background: linear-gradient(135deg, rgba(102, 126, 234, 0.1) 0%, transparent 100%);
                border-radius: 50%;
                transform: translate(20px, -20px);
            }
            
            .condition-item:hover {
                transform: translateY(-4px);
                box-shadow: 0 15px 35px rgba(0,0,0,0.12);
                border-left-color: #764ba2;
            }
            
            .condition-item strong {
                color: #4a5568;
                font-weight: 700;
                font-size: 15px;
                display: block;
                margin-bottom: 8px;
            }
            
            .results-section { 
                padding: 40px 30px; 
            }
            
            .results-header { 
                color: #2d3748; 
                margin-bottom: 30px; 
                font-size: 28px; 
                font-weight: 700;
                display: flex; 
                align-items: center; 
                gap: 15px;
                position: relative;
                padding-bottom: 15px;
            }
            
            .results-header::after {
                content: '';
                position: absolute;
                bottom: 0;
                left: 0;
                width: 60px;
                height: 4px;
                background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
                border-radius: 2px;
            }
            
            .results-count { 
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                color: white; 
                padding: 10px 20px; 
                border-radius: 30px; 
                font-size: 16px; 
                font-weight: 700;
                box-shadow: 0 6px 20px rgba(102, 126, 234, 0.4);
                letter-spacing: 0.5px;
                min-width: 60px;
                text-align: center;
            }
            
            .company-grid {
                display: grid;
                gap: 25px;
                grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
                margin-top: 20px;
            }
            
            .company-card {
                background: white;
                border-radius: 20px;
                padding: 30px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
                border: 1px solid #e2e8f0;
                transition: all 0.3s ease;
                position: relative;
                overflow: hidden;
                min-height: 160px;
                display: flex;
                flex-direction: column;
                justify-content: space-between;
            }
            
            .company-card::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                height: 5px;
                background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            }
            
            .company-card:hover {
                transform: translateY(-8px);
                box-shadow: 0 20px 40px rgba(0,0,0,0.15);
            }
            
            .company-type {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 8px 16px;
                border-radius: 25px;
                font-size: 13px;
                font-weight: 600;
                display: inline-block;
                margin-bottom: 20px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
            }
            
            .company-name {
                font-size: 20px;
                font-weight: 700;
                color: #2d3748;
                margin-bottom: 20px;
                line-height: 1.3;
                flex-grow: 1;
            }
            
            .company-link {
                display: inline-flex;
                align-items: center;
                justify-content: center;
                gap: 8px;
                color: white;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                text-decoration: none;
                font-weight: 600;
                padding: 12px 20px;
                border-radius: 25px;
                transition: all 0.3s ease;
                font-size: 14px;
                box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
                text-align: center;
                min-width: 120px;
            }
            
            .company-link:hover {
                transform: translateY(-2px);
                box-shadow: 0 8px 25px rgba(102, 126, 234, 0.4);
                background: linear-gradient(135deg, #5a67d8 0%, #6b46c1 100%);
            }
            
            .training-grid {
                display: grid;
                gap: 25px;
                grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
                margin-top: 20px;
            }
            
            .training-card {
                background: white;
                border-radius: 20px;
                padding: 30px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.1);
                border: 1px solid #e2e8f0;
                transition: all 0.3s ease;
                position: relative;
                overflow: hidden;
                min-height: 180px;
            }
            
            .training-card::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                height: 5px;
                background: linear-gradient(90deg, #28a745 0%, #20c997 100%);
            }
            
            .training-card:hover {
                transform: translateY(-8px);
                box-shadow: 0 20px 40px rgba(0,0,0,0.15);
            }
            
            .training-institution {
                background: linear-gradient(135deg, #28a745 0%, #20c997 100%);
                color: white;
                padding: 8px 16px;
                border-radius: 25px;
                font-size: 13px;
                font-weight: 600;
                display: inline-block;
                margin-bottom: 20px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                box-shadow: 0 4px 15px rgba(40, 167, 69, 0.3);
            }
            
            .training-program {
                font-size: 18px;
                font-weight: 700;
                color: #2d3748;
                margin-bottom: 15px;
                line-height: 1.4;
            }
            
            .training-address {
                color: #718096;
                font-size: 15px;
                display: flex;
                align-items: center;
                gap: 8px;
                margin-top: auto;
                padding: 12px 16px;
                background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%);
                border-radius: 12px;
                border-left: 4px solid #28a745;
            }
            
            .footer { 
                background: linear-gradient(135deg, #2d3748 0%, #4a5568 100%); 
                color: white; 
                padding: 30px; 
                text-align: center; 
            }
            
            .footer p {
                margin: 0;
                font-size: 15px;
                line-height: 1.6;
            }
            
            .footer strong {
                color: #667eea;
            }
            
            .no-results {
                background: linear-gradient(135deg, #fff3cd 0%, #ffeaa7 100%);
                border: 1px solid #ffeaa7;
                color: #856404;
                padding: 30px;
                border-radius: 15px;
                text-align: center;
                margin: 20px 0;
            }
            
            .no-results h3 {
                margin: 0 0 10px 0;
                font-size: 18px;
            }
            
            .no-results p {
                margin: 0;
                font-size: 15px;
            }
            
            @media (max-width: 768px) {
                .email-wrapper { padding: 15px 10px; }
                .container { border-radius: 15px; }
                .header { padding: 30px 20px; }
                .header h1 { font-size: 26px; }
                .search-conditions, .results-section { padding: 25px 20px; }
                .condition-grid { grid-template-columns: 1fr; }
                .company-grid, .training-grid { grid-template-columns: 1fr; }
            }
        </style>
        """
    
    def create_search_results_email(self, user_name: str, company_results: List[Dict], 
                                   training_results: List[Dict], search_info: Dict) -> str:
        """검색 결과 이메일 HTML 생성"""
        
        # 검색 조건 섹션
        conditions_html = f"""
        <div class="search-conditions">
            <h3 style="color: #495057; margin-bottom: 20px; font-size: 18px;">📋 검색 조건</h3>
            <div class="condition-grid">
                <div class="condition-item">
                    <strong>기업 카테고리:</strong> {', '.join(search_info.get('categories', [])) if search_info.get('categories') else '전체'}
                </div>
                <div class="condition-item">
                    <strong>카테고리당 개수:</strong> {search_info.get('per_category', 5)}개
                </div>
        """
        
        if search_info.get('training_categories'):
            conditions_html += f"""
                <div class="condition-item" style="border-left-color: #28a745;">
                    <strong>훈련 분야:</strong> {', '.join(search_info.get('training_categories', []))}
                </div>
            """
        
        if search_info.get('regions'):
            conditions_html += f"""
                <div class="condition-item" style="border-left-color: #ffc107;">
                    <strong>지역:</strong> {', '.join(search_info.get('regions', []))}
                </div>
            """
        
        conditions_html += """
            </div>
        </div>
        """
        
        # 기업 검색 결과 섹션 (카드 기반 레이아웃)
        company_html = f"""
        <div class="results-section">
            <h2 class="results-header">
                🏢 기업 검색 결과 <span class="results-count">{len(company_results)}개</span>
            </h2>
        """
        
        if company_results:
            company_html += '<div class="company-grid">'
            for company in company_results:
                # 링크 처리
                link_html = ""
                if company.get('링크'):
                    link_html = f'<a href="{company["링크"]}" class="company-link" target="_blank">🔗 바로가기</a>'
                else:
                    link_html = '<span style="color: #718096; font-size: 14px;">링크 없음</span>'
                
                company_html += f"""
                <div class="company-card">
                    <div class="company-type">{company.get('회사 유형', '정보 없음')}</div>
                    <div class="company-name">{company.get('회사명', '정보 없음')}</div>
                    <div style="margin-top: 15px;">
                        {link_html}
                    </div>
                </div>
                """
            company_html += '</div>'
        else:
            company_html += '''
            <div class="no-results">
                <h3>🔍 검색 결과가 없습니다</h3>
                <p>검색 조건을 조정하여 다시 시도해보세요.</p>
            </div>
            '''
        
        company_html += '</div>'
        
        # 훈련 검색 결과 섹션 (카드 기반 레이아웃)
        training_html = ""
        if training_results:
            training_html = f"""
            <div style="padding: 0 30px 30px;">
                <h2 class="results-header">
                    🎓 훈련 검색 결과 <span class="results-count" style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%);">{len(training_results)}개</span>
                </h2>
                <div class="training-grid">
            """
            
            for training in training_results:
                # 기관명과 주소 처리
                institution = training.get('기관명', '정보 없음')
                program = training.get('훈련명', training.get('프로그램', '정보 없음'))
                address = training.get('주소', '정보 없음')
                
                training_html += f"""
                <div class="training-card">
                    <div class="training-institution">{institution}</div>
                    <div class="training-program">{program}</div>
                    <div class="training-address">📍 {address}</div>
                </div>
                """
            
            training_html += """
                </div>
            </div>
            """
        elif search_info.get('recommend_training') == 'yes':
            training_html = """
            <div style="padding: 0 30px 30px;">
                <h2 class="results-header">
                    🎓 훈련 검색 결과 <span class="results-count" style="background: linear-gradient(135deg, #ffc107 0%, #fd7e14 100%);">0개</span>
                </h2>
                <div class="no-results" style="background: linear-gradient(135deg, #fff3cd 0%, #ffeaa7 100%);">
                    <h3 style="margin: 0 0 10px 0;">⚠️ 훈련 정보 없음</h3>
                    <p style="margin: 0;">선택하신 조건에 맞는 훈련 정보를 찾을 수 없습니다.</p>
                </div>
            </div>
            """
        
        # 전체 HTML 조합
        html_content = f"""
        <!DOCTYPE html>
        <html lang="ko">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>검색 결과</title>
            {self.base_style}
        </head>
        <body>
            <div class="email-wrapper">
                <div class="container">
                    <div class="header">
                        <h1>🔍 {user_name}님에게 필요한 관련 정보를 찾아봤어요! 🚨</h1>
                        <p>반도체 기업/훈련 정보</p>
                    </div>
                    
                    {conditions_html}
                    {company_html}
                    {training_html}
                    
                    <div class="footer">
                        <p style="margin: 0; font-size: 15px; line-height: 1.6;">
                            ✨ <strong>Chat-취피티</strong>에서 제공하는 맞춤형 검색 결과입니다.<br>
                            더 자세한 정보는 각 기업의 공식 웹사이트를 방문해주세요.
                        </p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html_content
    
    def create_feedback_email(self, feedback_data: Dict) -> str:
        """피드백 이메일 HTML 생성"""
        html_content = f"""
        <!DOCTYPE html>
        <html lang="ko">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>사용자 피드백</title>
            {self.base_style}
        </head>
        <body>
            <div class="email-wrapper">
                <div class="container">
                    <div class="header">
                        <h1>💌 Chat-취피티 사용자 피드백</h1>
                        <p>{feedback_data.get('timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))}</p>
                    </div>
                    
                    <div style="padding: 40px 30px;">
                        <div style="background: linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%); padding: 25px; border-radius: 15px; border-left: 5px solid #667eea; font-size: 16px; line-height: 1.6;">
                            {feedback_data.get('message', '').replace(chr(10), '<br>')}
                        </div>
                    </div>
                    
                    <div class="footer">
                        <p style="margin: 0; font-size: 15px;">
                            <strong>Chat-취피티</strong> 개발팀
                        </p>
                    </div>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html_content
    
    def send_search_results_email(self, email: str, user_name: str, company_results: List[Dict], 
                                 training_results: List[Dict], search_info: Dict) -> bool:
        """검색 결과 이메일 발송"""
        try:
            subject = f"🔍 {user_name}님에게 필요한 관련 정보를 찾아봤어요! 💼"
            
            html_content = self.create_search_results_email(
                user_name, company_results, training_results, search_info
            )
            
            return send_email(email, subject, html_content, "html")
            
        except Exception as e:
            print(f"❌ 검색 결과 이메일 발송 오류: {e}")
            return False
    
    def send_feedback_email(self, developer_email: str, feedback_data: Dict) -> bool:
        """피드백 이메일 발송"""
        try:
            subject = f"💌 Chat-취피티 사용자 피드백 - {feedback_data.get('timestamp', '')}"
            
            html_content = self.create_feedback_email(feedback_data)
            
            return send_email(developer_email, subject, html_content, "html")
            
        except Exception as e:
            print(f"❌ 피드백 이메일 발송 오류: {e}")
            return False
    
    def send_newsletter_email(self, email: str, user_name: str, newsletter_content: str) -> bool:
        """뉴스레터 이메일 발송"""
        try:
            subject = f"📰 {user_name}님을 위한 반도체 업계 뉴스레터"
            
            # 뉴스레터는 별도 템플릿 사용 (기존 news_crawler, content_summarize 연동)
            return send_email(email, subject, newsletter_content, "html")
            
        except Exception as e:
            print(f"❌ 뉴스레터 이메일 발송 오류: {e}")
            return False

# 전역 인스턴스 생성
email_service = EmailService()

# 외부에서 사용할 수 있는 함수들 (하위호환성)
def send_search_results_email(email: str, user_name: str, company_results: List[Dict], 
                             training_results: List[Dict], search_info: Dict) -> bool:
    """검색 결과 이메일 발송 (하위호환성)"""
    return email_service.send_search_results_email(
        email, user_name, company_results, training_results, search_info
    )

def send_feedback_email(developer_email: str, feedback_data: Dict) -> bool:
    """피드백 이메일 발송 (하위호환성)"""
    return email_service.send_feedback_email(developer_email, feedback_data)

if __name__ == "__main__":
    # 테스트 코드
    print("🧪 이메일 서비스 테스트")
    
    service = EmailService()
    
    # 테스트 데이터
    test_company_results = [
        {"회사 유형": "Fabless", "회사명": "테스트 회사1", "링크": "http://example.com"},
        {"회사 유형": "Design house", "회사명": "테스트 회사2", "링크": ""}
    ]
    
    test_training_results = [
        {"기관명": "테스트 기관", "프로그램": "반도체 설계 과정", "주소": "서울시"}
    ]
    
    test_search_info = {
        "categories": ["Fabless", "Design house"],
        "per_category": 5,
        "training_categories": ["반도체 설계"],
        "regions": ["서울", "경기"],
        "recommend_training": "yes"
    }
    
    # HTML 생성 테스트
    html = service.create_search_results_email(
        "테스트 사용자", test_company_results, test_training_results, test_search_info
    )
    
    print("✅ 이메일 HTML 생성 완료")
    print(f"📏 HTML 길이: {len(html)} 문자")
