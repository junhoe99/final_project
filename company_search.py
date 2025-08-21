# company_search.py
# 기업 정보 검색 및 관련 기능을 담당하는 모듈

import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
from typing import List, Dict, Optional

class CompanySearchService:
    """기업 검색 서비스 클래스"""
    
    def __init__(self):
        # 회사 카테고리 매핑
        self.THEISE_CAT_MAP = {
            "Fabless": ["Fabless"],
            "Design house": ["Design house"],
            "CAD": ["CAD"],
            "Foundry": ["Foundry"],
            "Integrated Device Manufacturer": ["Integrated Device Manufacturer"],
            "SW": ["SW"],
            "기계제조 및 센서": ["기계제조 및 센서"],
            "반도체 유통": ["반도체 유통"],
            "부품 제조": ["부품 제조"],
            "제조업": ["제조업"],
            "해외기업 지사": ["해외기업 지사"],
            "해외기업 지사(유통)": ["해외기업 지사(유통)"],
            "해외기업(중국,유통)": ["해외기업(중국,유통)"],
            "CAD(해외기업 지사)": ["CAD(해외기업 지사)"],
            "IT기업": ["IT기업"]
        }
        
        # 크롤링 URL
        self.COMPANY_URL = "https://www.theise.org/dome-company/"
        
        # HTTP 헤더
        self.HEADERS = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
    
    def fetch_theise_table(self) -> List[Dict]:
        """theise.org에서 회사 데이터를 크롤링"""
        try:
            print("🌐 theise.org에서 회사 데이터 크롤링 중...")
            response = requests.get(self.COMPANY_URL, headers=self.HEADERS, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 테이블 찾기
            table = soup.find('table')
            if not table:
                print("❌ 테이블을 찾을 수 없습니다.")
                return []
            
            rows = []
            for tr in table.find_all('tr')[1:]:  # 헤더 제외
                cols = tr.find_all('td')
                if len(cols) >= 3:
                    company_type = cols[0].get_text(strip=True)
                    company_name = cols[1].get_text(strip=True)
                    link_tag = cols[2].find('a')
                    link = link_tag['href'] if link_tag else ''
                    
                    rows.append({
                        "회사 유형": company_type,
                        "회사명": company_name,
                        "링크": link
                    })
            
            print(f"✅ {len(rows)}개 회사 데이터 크롤링 완료")
            return rows
            
        except Exception as e:
            print(f"❌ theise.org 크롤링 오류: {e}")
            return []
    
    def filter_companies_by_categories(self, companies: List[Dict], categories: List[str], per_category: int = 5) -> List[Dict]:
        """카테고리별로 회사 필터링 및 개수 제한"""
        try:
            filtered_companies = []
            
            for category in categories:
                if category in self.THEISE_CAT_MAP:
                    category_companies = [
                        company for company in companies 
                        if company['회사 유형'] in self.THEISE_CAT_MAP[category]
                    ]
                    # 카테고리당 개수 제한
                    filtered_companies.extend(category_companies[:per_category])
            
            print(f"📊 카테고리별 필터링 완료: {len(filtered_companies)}개 회사")
            return filtered_companies
            
        except Exception as e:
            print(f"❌ 회사 필터링 오류: {e}")
            return []
    
    def search_companies(self, categories: List[str], per_category: int = 5) -> List[Dict]:
        """기업 검색 메인 함수"""
        try:
            # 전체 회사 데이터 크롤링
            all_companies = self.fetch_theise_table()
            if not all_companies:
                return []
            
            # 카테고리별 필터링
            filtered_companies = self.filter_companies_by_categories(
                all_companies, categories, per_category
            )
            
            return filtered_companies
            
        except Exception as e:
            print(f"❌ 기업 검색 오류: {e}")
            return []
    
    def get_available_categories(self) -> List[str]:
        """사용 가능한 카테고리 목록 반환"""
        return list(self.THEISE_CAT_MAP.keys())
    
    def validate_categories(self, categories: List[str]) -> bool:
        """카테고리 유효성 검증"""
        available_categories = self.get_available_categories()
        return all(category in available_categories for category in categories)
    
    def save_search_log(self, search_data: Dict, results_count: int):
        """검색 로그 저장"""
        try:
            log_file = "company_search_log.json"
            
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "search_data": search_data,
                "results_count": results_count
            }
            
            # 기존 로그 로드
            logs = []
            if os.path.exists(log_file):
                try:
                    with open(log_file, 'r', encoding='utf-8') as f:
                        logs = json.load(f)
                except Exception:
                    logs = []
            
            # 새 로그 추가 (최신순)
            logs.insert(0, log_entry)
            
            # 최대 100개까지만 유지
            logs = logs[:100]
            
            # 파일에 저장
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(logs, f, ensure_ascii=False, indent=2)
            
            print(f"📝 기업 검색 로그 저장 완료")
            
        except Exception as e:
            print(f"❌ 검색 로그 저장 오류: {e}")

# 전역 인스턴스 생성
company_service = CompanySearchService()

# 외부에서 사용할 수 있는 함수들
def fetch_theise_table():
    """기업 데이터 크롤링 (하위호환성)"""
    return company_service.fetch_theise_table()

def search_companies_by_categories(categories: List[str], per_category: int = 5) -> List[Dict]:
    """카테고리별 기업 검색"""
    return company_service.search_companies(categories, per_category)

def get_company_categories():
    """사용 가능한 기업 카테고리 목록"""
    return company_service.get_available_categories()

if __name__ == "__main__":
    # 테스트 코드
    print("🧪 기업 검색 서비스 테스트")
    
    service = CompanySearchService()
    
    # 카테고리 목록 출력
    print(f"📋 사용 가능한 카테고리: {service.get_available_categories()}")
    
    # 테스트 검색
    test_categories = ["Fabless", "Design house"]
    results = service.search_companies(test_categories, per_category=3)
    
    print(f"🔍 테스트 검색 결과: {len(results)}개")
    for result in results[:5]:  # 처음 5개만 출력
        print(f"  - {result['회사명']} ({result['회사 유형']})")
