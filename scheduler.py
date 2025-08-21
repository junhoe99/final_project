"""
뉴스레터 자동 발송 스케줄러
- 매일 지정된 시간에 뉴스 수집, 요약, 이메일 발송
- 사용자별 맞춤 설정 지원
"""

import schedule
import time
from datetime import datetime, timedelta
import json
import os
from typing import Dict, List
import threading

# 로컬 모듈 import
from cotent_summarize import get_summarized_news_by_keywords
from my_email import send_newsletter

class NewsletterScheduler:
    def __init__(self, config_file="newsletter_config.json", users_file="users_data.json"):
        self.config_file = config_file
        self.users_file = users_file
        self.subscribers = self.load_subscribers()
        self.all_users = self.load_all_users()
        
    def load_subscribers(self) -> List[Dict]:
        """구독자 정보 로드"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    return json.load(f).get('subscribers', [])
            except Exception as e:
                print(f"구독자 정보 로드 실패: {e}")
                return []
        return []
    
    def load_all_users(self) -> List[Dict]:
        """모든 사용자 정보 로드 (검색 기록 포함)"""
        if os.path.exists(self.users_file):
            try:
                with open(self.users_file, 'r', encoding='utf-8') as f:
                    return json.load(f).get('users', [])
            except Exception as e:
                print(f"사용자 정보 로드 실패: {e}")
                return []
        return []
    
    def save_subscribers(self):
        """구독자 정보 저장"""
        try:
            config_data = {"subscribers": self.subscribers}
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"구독자 정보 저장 실패: {e}")
    
    def save_all_users(self):
        """모든 사용자 정보 저장"""
        try:
            users_data = {"users": self.all_users}
            with open(self.users_file, 'w', encoding='utf-8') as f:
                json.dump(users_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"사용자 정보 저장 실패: {e}")
    
    def add_search_user(self, email: str, user_name: str = "", job_skill: str = "", 
                       experience: str = "", salary: str = "", regions: List[str] = None,
                       search_type: str = "job_search"):
        """기업/훈련 검색 사용자 정보 추가"""
        # 기존 사용자인지 확인
        existing_user = None
        for user in self.all_users:
            if user['email'] == email:
                existing_user = user
                break
        
        if existing_user:
            # 기존 사용자 정보 업데이트
            if user_name:
                existing_user['user_name'] = user_name
            if job_skill:
                existing_user['job_skill'] = job_skill
            if experience:
                existing_user['experience'] = experience
            if salary:
                existing_user['salary'] = salary
            if regions:
                existing_user['regions'] = regions
            existing_user['last_search_date'] = datetime.now().isoformat()
            existing_user['search_count'] = existing_user.get('search_count', 0) + 1
        else:
            # 새 사용자 추가
            new_user = {
                "email": email,
                "user_name": user_name,
                "job_skill": job_skill,
                "experience": experience,
                "salary": salary,
                "regions": regions or [],
                "search_type": search_type,
                "first_search_date": datetime.now().isoformat(),
                "last_search_date": datetime.now().isoformat(),
                "search_count": 1,
                "is_newsletter_subscriber": False
            }
            self.all_users.append(new_user)
        
        self.save_all_users()
        print(f"✅ 검색 사용자 정보 저장: {user_name or email}")
        return True
    
    def get_all_users_unified(self) -> List[Dict]:
        """구독자와 검색 사용자를 통합한 전체 사용자 목록 반환"""
        unified_users = []
        processed_emails = set()
        
        # 뉴스레터 구독자들을 기준으로 시작
        for subscriber in self.subscribers:
            user_data = subscriber.copy()
            user_data['is_newsletter_subscriber'] = True
            user_data['user_type'] = 'newsletter_subscriber'
            
            # 같은 이메일의 검색 데이터가 있으면 병합
            for search_user in self.all_users:
                if search_user['email'] == subscriber['email']:
                    # 검색 관련 정보 병합
                    if not user_data.get('job_skill') and search_user.get('job_skill'):
                        user_data['job_skill'] = search_user['job_skill']
                    if not user_data.get('experience') and search_user.get('experience'):
                        user_data['experience'] = search_user['experience']
                    if not user_data.get('salary') and search_user.get('salary'):
                        user_data['salary'] = search_user['salary']
                    if not user_data.get('regions') and search_user.get('regions'):
                        user_data['regions'] = search_user['regions']
                    
                    # 검색 통계 정보 추가
                    user_data['search_count'] = search_user.get('search_count', 0)
                    user_data['last_search_date'] = search_user.get('last_search_date', '')
                    user_data['first_search_date'] = search_user.get('first_search_date', '')
                    break
            
            unified_users.append(user_data)
            processed_emails.add(subscriber['email'])
        
        # 검색만 한 사용자들 추가 (뉴스레터 구독자가 아닌 경우만)
        for search_user in self.all_users:
            if search_user['email'] not in processed_emails:
                user_data = search_user.copy()
                user_data['is_newsletter_subscriber'] = False
                user_data['user_type'] = 'search_only'
                unified_users.append(user_data)
        
        return unified_users
    
    def add_subscriber(self, user_name: str, email: str, industry: str = "", job_function: str = "", 
                      job_skill: str = "", experience: str = "", salary: str = "", regions: List[str] = None,
                      preferred_send_time: str = "09:00"):
        """새 구독자 추가 (뉴스레터 + 채용정보 통합)"""
        subscriber = {
            "user_name": user_name,
            "email": email,
            # 뉴스레터 관련 정보
            "industry": industry,
            "job_function": job_function,
            # 채용정보 관련 정보
            "job_skill": job_skill,
            "experience": experience,
            "salary": salary,
            "regions": regions or [],
            # 이메일 발송 시간 설정
            "preferred_send_time": preferred_send_time,
            "subscribed_date": datetime.now().isoformat(),
            "active": True
        }
        
        # 중복 확인
        for existing in self.subscribers:
            if existing["email"] == email:
                print(f"이미 등록된 이메일입니다: {email}")
                return {"success": False, "error": "이미 사용중인 이메일 주소입니다."}
        
        self.subscribers.append(subscriber)
        self.save_subscribers()
        print(f"✅ 구독자 추가 완료: {user_name} ({email})")
        return {"success": True}
    
    def update_subscriber(self, email: str, user_name: str = None, industry: str = None, job_function: str = None,
                         job_skill: str = None, experience: str = None, salary: str = None, regions: List[str] = None,
                         preferred_send_time: str = None):
        """기존 구독자 정보 수정 (뉴스레터 + 채용정보 통합)"""
        for subscriber in self.subscribers:
            if subscriber["email"] == email:
                if user_name is not None:
                    subscriber["user_name"] = user_name
                if preferred_send_time is not None:
                    subscriber["preferred_send_time"] = preferred_send_time
                # 뉴스레터 관련 정보 업데이트
                if industry is not None:
                    subscriber["industry"] = industry
                if job_function is not None:
                    subscriber["job_function"] = job_function
                # 채용정보 관련 정보 업데이트
                if job_skill is not None:
                    subscriber["job_skill"] = job_skill
                if experience is not None:
                    subscriber["experience"] = experience
                if salary is not None:
                    subscriber["salary"] = salary
                if regions is not None:
                    subscriber["regions"] = regions
                subscriber["modified_date"] = datetime.now().isoformat()
                
                self.save_subscribers()
                print(f"✅ 구독자 정보 수정 완료: {subscriber['user_name']} ({email})")
                return True
        
        print(f"❌ 해당 이메일의 구독자를 찾을 수 없습니다: {email}")
        return False
    
    def remove_subscriber(self, email: str):
        """구독자 삭제"""
        removed = False
        for i, subscriber in enumerate(self.subscribers):
            if subscriber["email"] == email:
                removed_subscriber = self.subscribers.pop(i)
                self.save_subscribers()
                print(f"✅ 구독자 삭제 완료: {removed_subscriber['user_name']} ({email})")
                removed = True
                break
        
        if not removed:
            print(f"ℹ️ 뉴스레터 구독자에서 {email}을 찾을 수 없습니다.")
        
        return removed
    
    def remove_search_user(self, email: str):
        """검색 사용자 삭제"""
        original_count = len(self.all_users)
        self.all_users = [user for user in self.all_users if user['email'] != email]
        new_count = len(self.all_users)
        
        if original_count > new_count:
            self.save_all_users()
            print(f"✅ 검색 사용자 삭제 완료: {email}")
            return True
        else:
            print(f"ℹ️ 검색 사용자에서 {email}을 찾을 수 없습니다.")
            return False
    
    def remove_user_completely(self, email: str):
        """사용자 완전 삭제 (뉴스레터 구독자 + 검색 사용자)"""
        newsletter_removed = self.remove_subscriber(email)
        search_removed = self.remove_search_user(email)
        
        if newsletter_removed or search_removed:
            deleted_types = []
            if newsletter_removed:
                deleted_types.append("뉴스레터 구독자")
            if search_removed:
                deleted_types.append("검색 사용자")
            
            print(f"🎉 사용자 완전 삭제 완료: {email} ({', '.join(deleted_types)})")
            return True
        else:
            print(f"⚠️ {email}에 해당하는 사용자 데이터를 찾을 수 없습니다.")
            return False
    
    def deactivate_subscriber(self, email: str):
        """구독자 비활성화 (삭제하지 않고 이메일 발송만 중지)"""
        for subscriber in self.subscribers:
            if subscriber["email"] == email:
                subscriber["active"] = False
                subscriber["deactivated_date"] = datetime.now().isoformat()
                self.save_subscribers()
                print(f"✅ 구독자 비활성화 완료: {subscriber['user_name']} ({email})")
                return True
        
        print(f"❌ 해당 이메일의 구독자를 찾을 수 없습니다: {email}")
        return False
    
    def reactivate_subscriber(self, email: str):
        """구독자 재활성화"""
        for subscriber in self.subscribers:
            if subscriber["email"] == email:
                subscriber["active"] = True
                if "deactivated_date" in subscriber:
                    del subscriber["deactivated_date"]
                subscriber["reactivated_date"] = datetime.now().isoformat()
                self.save_subscribers()
                print(f"✅ 구독자 재활성화 완료: {subscriber['user_name']} ({email})")
                return True
        
        print(f"❌ 해당 이메일의 구독자를 찾을 수 없습니다: {email}")
        return False
    
    def delete_subscriber(self, email: str):
        """구독자 완전 삭제"""
        for i, subscriber in enumerate(self.subscribers):
            if subscriber["email"] == email:
                deleted_subscriber = self.subscribers.pop(i)
                self.save_subscribers()
                print(f"🗑️ 구독자 삭제 완료: {deleted_subscriber['user_name']} ({email})")
                return True
        
        print(f"❌ 해당 이메일의 구독자를 찾을 수 없습니다: {email}")
        return False
    
    def get_subscriber(self, email: str):
        """특정 구독자 정보 조회"""
        for subscriber in self.subscribers:
            if subscriber["email"] == email:
                return subscriber
        return None
    
    def list_subscribers(self, active_only: bool = True):
        """구독자 목록 조회"""
        if active_only:
            return [sub for sub in self.subscribers if sub.get('active', True)]
        return self.subscribers
    
    def send_newsletter_to_all(self):
        """모든 구독자에게 뉴스레터 발송"""
        print(f"\n🚀 뉴스레터 발송 시작 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        if not self.subscribers:
            print("📭 구독자가 없습니다.")
            return
        
        # Gmail 설정이 불필요해졌습니다 (my_email.py에서 네이버 SMTP 사용)
        success_count = 0
        total_count = len([s for s in self.subscribers if s.get('active', True)])
        
        print("📧 네이버 SMTP를 사용하여 실제 이메일 발송을 시작합니다...")
        
        for subscriber in self.subscribers:
            if not subscriber.get('active', True):
                continue
                
            try:
                # 사용자별 맞춤 키워드 생성
                keywords = []
                if subscriber.get('industry'):
                    keywords.append(subscriber['industry'])
                if subscriber.get('job_function'):
                    keywords.append(subscriber['job_function'])
                
                # 기본 키워드
                if not keywords:
                    keywords = ["반도체", "취업"]
                
                print(f"📰 {subscriber['user_name']}님 뉴스 수집 중... (키워드: {keywords})")
                
                # 뉴스 수집 및 요약
                news_data = get_summarized_news_by_keywords(keywords, per_keyword=3)
                
                if not any(news_data.values()):
                    print(f"⚠️  {subscriber['user_name']}님: 수집된 뉴스가 없습니다.")
                    continue
                
                # my_email 모듈을 사용한 이메일 발송
                user_interests = {
                    'industry': subscriber.get('industry', ''),
                    'job_function': subscriber.get('job_function', '')
                }
                
                result = send_newsletter(
                    recipient_email=subscriber['email'],
                    user_name=subscriber['user_name'],
                    news_data=news_data,
                    user_interests=user_interests
                )
                
                if result:
                    success_count += 1
                    print(f"✅ {subscriber['user_name']}님 발송 완료")
                else:
                    print(f"❌ {subscriber['user_name']}님 발송 실패")
                
                # 발송 간격 (네이버 SMTP 제한 고려)
                time.sleep(3)
                
            except Exception as e:
                print(f"❌ {subscriber['user_name']}님 처리 중 오류: {e}")
        
        print(f"\n📊 발송 완료: {success_count}/{total_count}명 성공")
        
        # 로그 기록
        self.log_newsletter_sent(success_count, total_count)
    
    def log_newsletter_sent(self, success_count: int, total_count: int):
        """발송 로그 기록"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "success_count": success_count,
            "total_count": total_count,
            "success_rate": f"{success_count/total_count*100:.1f}%" if total_count > 0 else "0%"
        }
        
        log_file = "newsletter_log.json"
        logs = []
        
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs = json.load(f)
            except:
                logs = []
        
        logs.append(log_entry)
        
        # 최근 30일 로그만 유지
        logs = logs[-30:]
        
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)
    
    def setup_schedule(self, send_times: List[str] = None):
        """스케줄 설정 - 구독자별 개별 발송 시간 지원"""
        if send_times is None:
            # 모든 구독자의 개별 발송 시간을 수집
            send_times = set()
            for subscriber in self.subscribers:
                if subscriber.get('active', True):
                    preferred_time = subscriber.get('preferred_send_time', '09:00')
                    send_times.add(preferred_time)
            send_times = list(send_times)
            
        if not send_times:
            send_times = ["09:00", "18:00"]  # 기본값
            
        print(f"📅 뉴스레터 스케줄 설정: {send_times}")
        
        for send_time in send_times:
            schedule.every().day.at(send_time).do(self.send_newsletter_at_time, send_time)
            print(f"   - 매일 {send_time}에 발송 예약")
    
    def send_newsletter_at_time(self, target_time: str):
        """특정 시간에 해당하는 구독자들에게만 발송"""
        print(f"\n🚀 {target_time} 뉴스레터 발송 시작 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # 해당 시간에 받기를 원하는 구독자들만 필터링
        target_subscribers = []
        for subscriber in self.subscribers:
            if subscriber.get('active', True):
                preferred_time = subscriber.get('preferred_send_time', '09:00')
                if preferred_time == target_time:
                    target_subscribers.append(subscriber)
        
        if not target_subscribers:
            print(f"📭 {target_time}에 발송할 구독자가 없습니다.")
            return
            
        print(f"📮 {len(target_subscribers)}명의 구독자에게 발송합니다.")
        
        for subscriber in target_subscribers:
            try:
                self.send_to_subscriber(subscriber)
                print(f"✅ {subscriber['user_name']} ({subscriber['email']}) - 발송 완료")
                time.sleep(2)  # API 제한 고려
            except Exception as e:
                print(f"❌ {subscriber['user_name']} ({subscriber['email']}) - 발송 실패: {e}")
                
                self.log_newsletter_activity(f"{target_time} 뉴스레터 발송", len(target_subscribers), len(target_subscribers))
    
    def send_to_subscriber(self, subscriber):
        """개별 구독자에게 맞춤형 뉴스레터 발송"""
        try:
            from my_email import send_newsletter
            from cotent_summarize import get_summarized_news_by_keywords
            from news_cralwer import search_news_by_keywords_separated
            
            # 구독자 관심사 기반으로 키워드 생성
            keywords = []
            if subscriber.get('industry'):
                keywords.append(subscriber['industry'])
            if subscriber.get('job_function'):
                keywords.append(subscriber['job_function'])
            if subscriber.get('job_skill'):
                keywords.append(subscriber['job_skill'])
            
            # 기본 키워드가 없으면 일반적인 키워드 사용
            if not keywords:
                keywords = ["취업", "채용", "뉴스"]
            
            # 뉴스 수집 및 요약
            try:
                summarized_news = get_summarized_news_by_keywords(keywords, per_keyword=3)
                
                # 이메일 발송
                send_newsletter(
                    recipient_email=subscriber['email'],
                    user_name=subscriber['user_name'],
                    news_data=summarized_news
                )
                
                return True
                
            except Exception as e:
                print(f"뉴스 수집/발송 오류: {e}")
                # 간단한 테스트 메일 발송
                send_newsletter(
                    recipient_email=subscriber['email'],
                    user_name=subscriber['user_name'],
                    news_data={"테스트": [{"title": "테스트 뉴스", "summary": "뉴스레터 테스트입니다."}]}
                )
                return True
                
        except Exception as e:
            print(f"이메일 발송 오류: {e}")
            raise e
    
    def run_scheduler(self):
        """스케줄러 실행"""
        print("🔄 뉴스레터 스케줄러 시작...")
        print("Ctrl+C로 중지할 수 있습니다.")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # 1분마다 체크
        except KeyboardInterrupt:
            print("\n⏹️  스케줄러 중지됨")
    
    def run_scheduler_in_background(self):
        """백그라운드에서 스케줄러 실행"""
        def scheduler_thread():
            print("🔄 백그라운드 스케줄러 시작...")
            while True:
                schedule.run_pending()
                time.sleep(30)
        
        thread = threading.Thread(target=scheduler_thread, daemon=True)
        thread.start()
        return thread
    
    def start(self):
        """스케줄러 시작 - 웹앱에서 호출용"""
        print("🚀 뉴스레터 스케줄러 시작 중...")
        
        # 구독자 데이터 다시 로드
        self.load_subscribers()
        
        # 개별 구독자 발송 시간으로 스케줄 설정
        self.setup_schedule()
        
        # 백그라운드에서 실행
        thread = self.run_scheduler_in_background()
        print("✅ 스케줄러가 백그라운드에서 실행 중입니다.")
        return thread
    
    def stop(self):
        """스케줄러 중지"""
        schedule.clear()
        print("⏹️ 모든 스케줄이 제거되었습니다.")

def main():
    """메인 실행 함수"""
    scheduler = NewsletterScheduler()
    
    print("=== 뉴스레터 자동화 시스템 ===")
    print("1. 즉시 발송 테스트")
    print("2. 스케줄 설정 및 실행")
    print("3. 구독자 추가")
    print("4. 구독자 목록 보기")
    
    choice = input("선택하세요 (1-4): ").strip()
    
    if choice == "1":
        # 즉시 발송 테스트
        scheduler.send_newsletter_to_all()
        
    elif choice == "2":
        # 스케줄 설정
        times_input = input("발송 시간 입력 (예: 09:00,18:00): ").strip()
        if times_input:
            send_times = [t.strip() for t in times_input.split(",")]
        else:
            send_times = ["09:00", "18:00"]
        
        scheduler.setup_schedule(send_times)
        scheduler.run_scheduler()
        
    elif choice == "3":
        # 구독자 추가
        user_name = input("사용자 이름: ").strip()
        email = input("이메일 주소: ").strip()
        industry = input("관심 산업군 (선택사항): ").strip()
        job_function = input("관심 직무 (선택사항): ").strip()
        
        scheduler.add_subscriber(user_name, email, industry, job_function)
        
    elif choice == "4":
        # 구독자 목록
        if scheduler.subscribers:
            print(f"\n📋 구독자 목록 ({len(scheduler.subscribers)}명):")
            for i, sub in enumerate(scheduler.subscribers, 1):
                status = "✅" if sub.get('active', True) else "❌"
                print(f"{i}. {status} {sub['user_name']} ({sub['email']})")
                if sub.get('industry') or sub.get('job_function'):
                    print(f"   관심사: {sub.get('industry', '')} / {sub.get('job_function', '')}")
        else:
            print("📭 등록된 구독자가 없습니다.")

if __name__ == "__main__":
    main()
