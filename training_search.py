# training_search.py
# 훈련 정보 검색 및 HRD-Net API 관련 기능을 담당하는 모듈

import requests
import xml.etree.ElementTree as ET
import math
import time
import re
import unicodedata
from html import unescape
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Set, Optional
import json
import os
from datetime import datetime

class TrainingSearchService:
    """훈련 정보 검색 서비스 클래스"""
    
    def __init__(self):
        # HRD-Net API 설정
        self.API_KEY = "c6860acf-0f6d-41ed-80fe-3d0d0ce9fbb6"
        self.BASE_URL = "https://www.work24.go.kr/cm/openApi/call/hr/callOpenApiSvcInfo310L01.do"
        self.PAGE_SIZE = 100
        self.MAX_WORKERS = 8
        self.BATCH_SLEEP = 0.15
        
        # 기본 API 파라미터
        self.BASE_PARAMS = {
            "authKey": self.API_KEY,
            "returnType": "XML",
            "outType": "1",
            "pageSize": self.PAGE_SIZE,
        }
        
        # 훈련 분야별 필터링 키워드 맵
        self.FILTER_MAP = {
            "반도체 설계": {
                "and": ["반도체", "설계"],
                "or": ["IP회로", "시스템반도체", "IC회로", "디지털", "아날로그", "파운드리", "CAD", "Verilog", "VHDL", "EDA", "레이아웃", "회로", "ASIC", "Front-End", "Back-End", "SoC", "FPGA", "RTL"],
            },
            "반도체 패키지": {
                "and": ["반도체", "패키지"],
                "or": ["패키징", "공정", "본딩", "와이어", "솔더볼", "SiP", "Fan-Out", "PLP", "웨이퍼레벨"],
            },
            "반도체 소자, 공정": {
                "and": ["반도체", "공정"],
                "or": ["공정", "제조", "실습", "웨이퍼", "식각", "증착", "포토", "제조공정", "반도체 소자", "소자 공정", "FAB", "클린룸", "CMP", "리소그래피", "도핑", "박막", "etch", "deposition", "mask", "프로세스"],
            },
            "IOT": {
                "and": ["IOT"],
                "or": ["센서", "임베디드", "마이크로컨트롤러", "펌웨어", "아두이노", "라즈베리파이", "네트워크", "통신", "스마트홈", "IoT","사물인터넷"],
            },
            "반도체 장비": {
                "and": ["반도체", "장비"],
                "or": ["로봇", "자동화", "클린룸", "설비", "EUV", "노광기", "검사장비", "이송장비", "머신비전", "스마트팩토리", "장비 엔지니어링", "장비 유지보수", "자동 제어", "반송 장비", "반송자동화", "웨이퍼 이송"],
            },
            "AI": {
                "and": ["AI"],
                "or": ["자동화","ai","인공지능","Ai"],
            },
            "SW": {
                "and": ["SW"],
                "or": ["소프트웨어","sw"],
            },
        }
        
        # 제외할 키워드
        self.irrelevant_keywords = ["영업", "경영", "관리", "건축", "가구", "기계"]
        
        # 지역 매핑
        self.REGION_MAP = {
            "서울": ["서울"],
            "경기": ["경기", "수원", "성남", "용인", "고양"],
            "인천": ["인천"],
            "대구경북": ["대구", "경북", "포항", "구미"],
            "부산울산경남": ["부산", "울산", "경남", "창원", "거제"],
            "광주전남": ["광주", "전남"],
            "전북": ["전북"],
            "대전충남": ["대전", "충남"],
            "충북": ["충북"],
            "강원": ["강원"],
            "제주": ["제주"],
        }
        
        # 정규식 패턴
        self._ZW = re.compile(r"[\u200B-\u200F\u2028\u2029\u2060]")
        self._TAG = re.compile(r"<[^>]+>")
        self._WS = re.compile(r"\s+")
    
    def normalize(self, s: str) -> str:
        """텍스트 정규화"""
        if not s: 
            return ""
        s = unescape(s)
        s = self._TAG.sub(" ", s)
        s = self._ZW.sub("", s)
        s = unicodedata.normalize("NFKC", s)
        s = self._WS.sub(" ", s).strip()
        return s.lower()
    
    def normalize_region(self, addr: str) -> str:
        """주소를 표준 지역명으로 변환"""
        for region, keywords in self.REGION_MAP.items():
            for kw in keywords:
                if kw in addr:
                    return region
        return "기타"
    
    def make_session(self) -> requests.Session:
        """HTTP 세션 생성"""
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0"})
        return s
    
    def fetch_page(self, session: requests.Session, page_num: int, extra_params=None) -> ET.Element:
        """API 페이지 요청"""
        params = dict(self.BASE_PARAMS)
        params["pageNum"] = page_num
        if extra_params:
            params.update(extra_params)
        r = session.get(self.BASE_URL, params=params, timeout=15)
        r.raise_for_status()
        return ET.fromstring(r.text)
    
    def pick(self, node, tag):
        """XML 노드에서 특정 태그 값 추출"""
        x = node.findtext(tag)
        return x.strip() if x else ""
    
    def collect_from(self, root, category_keywords: dict, out_set: set, regions: List[str] = None):
        """XML 응답에서 조건에 맞는 훈련 정보 수집"""
        and_k = [self.normalize(k) for k in category_keywords.get("and", [])]
        or_k = [self.normalize(k) for k in category_keywords.get("or", [])]
        not_k = [self.normalize(k) for k in self.irrelevant_keywords]
        norm_regions = [self.normalize_region(r) for r in (regions or [])]

        for n in root.findall(".//scn_list"):
            title = self.pick(n, "title")
            subTitle = self.pick(n, "subTitle")
            contents = self.pick(n, "contents")
            address = self.pick(n, "address")
            
            normalized_text = self.normalize(title + subTitle + contents)

            and_check = all(k in normalized_text for k in and_k)
            or_check = any(k in normalized_text for k in or_k) if or_k else True
            not_check = not any(k in normalized_text for k in not_k)
            
            region_check = True
            if norm_regions:
                region_tag = self.normalize_region(address)
                if region_tag not in norm_regions:
                    region_check = False

            if and_check and or_check and not_check and region_check:
                if title:
                    out_set.add((title, address))
    
    def run_scan(self, session, keyword: str, category_keywords: dict, regions: List[str] = None) -> set:
        """API 스캔 실행"""
        found = set()
        try:
            root = self.fetch_page(session, 1, {"srchTraProcessNm": keyword} if keyword else None)
            scn_cnt_txt = root.findtext("scn_cnt") or "0"
            total_cnt = int("".join(filter(str.isdigit, scn_cnt_txt)) or 0)
            total_pages = max(1, math.ceil(total_cnt / self.PAGE_SIZE))
            
            self.collect_from(root, category_keywords, found, regions)

            if total_pages > 1:
                pages = list(range(2, total_pages + 1))
                with ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as ex:
                    futures = [ex.submit(self.fetch_page, session, p, {"srchTraProcessNm": keyword} if keyword else None) for p in pages]
                    for fu in as_completed(futures):
                        try:
                            r = fu.result()
                            self.collect_from(r, category_keywords, found, regions)
                        except Exception as e:
                            print(f"페이지 수집 중 오류: {e}")
                time.sleep(self.BATCH_SLEEP)
        except Exception as e:
            print(f"페이지 수집 중 오류 발생: {e}")
            found = set()
        return found
    
    def search_trainings_by_categories(self, selected_categories: List[str], regions: List[str] = None) -> List[Dict]:
        """카테고리별 훈련 정보 검색"""
        try:
            print(f"🔍 HRD-Net API로 훈련 검색 시작: {selected_categories}")
            
            results = []
            
            # 선택된 카테고리별로 API 검색 수행
            with self.make_session() as session:
                for category in selected_categories:
                    if category in self.FILTER_MAP:
                        selected_keywords = self.FILTER_MAP[category]
                        search_keyword = selected_keywords["and"][0] if selected_keywords.get("and") else ""
                        
                        api_found = set()
                        try:
                            if search_keyword:
                                api_found = self.run_scan(session, search_keyword, selected_keywords, regions)
                        except Exception:
                            api_found = set()
                        
                        if not api_found:
                            api_found = self.run_scan(session, "", selected_keywords, regions)
                        
                        # 결과를 표준 형식으로 변환
                        for title, address in api_found:
                            # 주소에서 기관명 추출 (첫 번째 시, 구, 동 단위까지만)
                            institution_name = address.split()[0] if address else "정보 없음"
                            
                            results.append({
                                "훈련명": title,  # 실제 훈련 프로그램명
                                "기관명": institution_name,  # 주소에서 추출한 기관명
                                "프로그램": title,  # 하위호환성을 위해 유지
                                "주소": address
                            })
            
            print(f"✅ {len(results)}개 훈련 프로그램 검색 완료")
            return results
            
        except Exception as e:
            print(f"❌ HRD-Net API 훈련 검색 오류: {e}")
            return []
    
    def get_available_categories(self) -> List[str]:
        """사용 가능한 훈련 카테고리 목록"""
        return list(self.FILTER_MAP.keys())
    
    def validate_categories(self, categories: List[str]) -> bool:
        """카테고리 유효성 검증"""
        available_categories = self.get_available_categories()
        return all(category in available_categories for category in categories)
    
    def get_available_regions(self) -> List[str]:
        """사용 가능한 지역 목록"""
        return list(self.REGION_MAP.keys())
    
    def validate_regions(self, regions: List[str]) -> bool:
        """지역 유효성 검증"""
        available_regions = self.get_available_regions()
        return all(region in available_regions for region in regions)
    
    def save_search_log(self, search_data: Dict, results_count: int):
        """검색 로그 저장"""
        try:
            log_file = "training_search_log.json"
            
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
            
            print(f"📝 훈련 검색 로그 저장 완료")
            
        except Exception as e:
            print(f"❌ 검색 로그 저장 오류: {e}")

# 전역 인스턴스 생성
training_service = TrainingSearchService()

# 외부에서 사용할 수 있는 함수들 (하위호환성)
def search_trainings_by_categories(selected_categories: List[str], regions: List[str] = None) -> List[Dict]:
    """카테고리별 훈련 검색"""
    return training_service.search_trainings_by_categories(selected_categories, regions)

def get_training_categories() -> List[str]:
    """사용 가능한 훈련 카테고리 목록"""
    return training_service.get_available_categories()

def get_training_regions() -> List[str]:
    """사용 가능한 지역 목록"""
    return training_service.get_available_regions()

# 기존 코드와의 호환성을 위한 함수들
def make_session():
    return training_service.make_session()

def run_scan(session, keyword: str, category_keywords: dict, regions: List[str] = None):
    return training_service.run_scan(session, keyword, category_keywords, regions)

if __name__ == "__main__":
    # 테스트 코드
    print("🧪 훈련 검색 서비스 테스트")
    
    service = TrainingSearchService()
    
    # 카테고리 목록 출력
    print(f"📋 사용 가능한 카테고리: {service.get_available_categories()}")
    print(f"🗺️ 사용 가능한 지역: {service.get_available_regions()}")
    
    # 테스트 검색
    test_categories = ["반도체 설계", "AI"]
    test_regions = ["서울", "경기"]
    
    results = service.search_trainings_by_categories(test_categories, test_regions)
    
    print(f"🔍 테스트 검색 결과: {len(results)}개")
    for result in results[:5]:  # 처음 5개만 출력
        print(f"  - {result['프로그램']} ({result['주소']})")
