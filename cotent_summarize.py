# 요약 포함 버전: 네이버 뉴스 → 5개 수집 → 제목/링크/요약/본문 출력
# KSS + TextRank 기반 한국어 요약 시스템
# 필요 패키지: requests, beautifulsoup4, lxml, readability-lxml, trafilatura, kss, scikit-learn, networkx, numpy

import requests, re, html, time, math
import numpy as np
import networkx as nx
from typing import Optional, Dict, List
from bs4 import BeautifulSoup
from readability import Document
import trafilatura
import kss
from sklearn.feature_extraction.text import TfidfVectorizer

# MeCab 형태소 분석기 (KSS 성능 향상용)
try:
    from konlpy.tag import Mecab
    mecab_available = True
    mecab_tokenizer = None  # 전역 변수로 선언
    print("✅ MeCab 형태소 분석기 로드 완료 - KSS 성능 향상 활성화")
except ImportError:
    mecab_available = False
    mecab_tokenizer = None
    print("⚠️ MeCab 형태소 분석기 없음 - 기본 KSS 사용")

# --- KSS + TextRank 기반 요약 함수 ---
def simple_summarize_kss(text: str, max_sentences: int = 3) -> str:
    """
    간단한 KSS 문장분리 기반 요약 (안전한 폴백)
    """
    try:
        if not text or len(text.strip()) < 50:
            return text
        
        # KSS로 문장 분리
        sentences = kss.split_sentences(text)
        if len(sentences) <= max_sentences:
            return text
        
        # 첫 번째와 마지막 문장, 그리고 중간에서 가장 긴 문장 선택
        selected = []
        selected.append(sentences[0])  # 첫 문장
        
        if max_sentences > 2 and len(sentences) > 2:
            # 중간에서 가장 긴 문장
            middle_sentences = sentences[1:-1]
            if middle_sentences:
                longest = max(middle_sentences, key=len)
                selected.append(longest)
        
        if max_sentences > 1 and len(sentences) > 1:
            selected.append(sentences[-1])  # 마지막 문장
        
        return " ".join(selected[:max_sentences])
        
    except Exception as e:
        print(f"Simple KSS 요약 오류: {type(e).__name__}: {str(e)}")
        # 마지막 폴백: 첫 200자
        return text[:200] + "..." if len(text) > 200 else text

def summarize_textrank_kss(text: str, max_sentences: int = 3) -> str:
    """
    KSS 한국어 문장분리 + scikit-learn TF-IDF + NetworkX TextRank 요약
    """
    if not text or len(text.strip()) < 50:
        return text
    
    try:
        # 1. KSS로 문장 분리
        sentences = kss.split_sentences(text)
        if len(sentences) <= max_sentences:
            return text
        
        # 2. TF-IDF 벡터화 (char n-gram for Korean)
        vectorizer = TfidfVectorizer(
            min_df=1,
            max_features=1000,
            stop_words=None,
            analyzer='char',
            ngram_range=(1, 3)
        )
        
        try:
            tfidf_matrix = vectorizer.fit_transform(sentences)
        except Exception:
            return " ".join(sentences[:max_sentences])
        
        # 3. 문장 간 유사도 계산
        similarity_matrix = (tfidf_matrix * tfidf_matrix.T).toarray()
        
        # 4. NetworkX 그래프 생성 및 PageRank
        try:
            # 유사도 매트릭스가 모두 0인 경우 처리
            if similarity_matrix.max() == 0:
                return " ".join(sentences[:max_sentences])
            
            graph = nx.from_numpy_array(similarity_matrix)
            
            # 연결되지 않은 그래프 처리
            if graph.number_of_edges() == 0:
                return " ".join(sentences[:max_sentences])
            
            scores = nx.pagerank(graph, max_iter=100, tol=1e-6)
        except Exception as nx_error:
            print(f"NetworkX PageRank 오류: {type(nx_error).__name__}: {str(nx_error)}")
            return " ".join(sentences[:max_sentences])
        
        # 5. 상위 점수 문장 선택
        ranked_sentences = sorted(
            [(score, i, sent) for i, (sent, score) in enumerate(zip(sentences, scores.values()))],
            key=lambda x: x[0], reverse=True
        )
        
        # 6. 원래 순서대로 정렬하여 반환
        selected = sorted(ranked_sentences[:max_sentences], key=lambda x: x[1])
        result = " ".join([sent for _, _, sent in selected])
        
        return result if result.strip() else text
        
    except Exception as e:
        print(f"KSS TextRank 요약 오류: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        # 기본 문장 자르기로 폴백
        try:
            sentences = kss.split_sentences(text)
            return " ".join(sentences[:max_sentences])
        except Exception as e2:
            print(f"KSS 폴백 오류: {type(e2).__name__}: {str(e2)}")
            # 마지막 폴백: 정규식 분리
            sentences = re.split(r'[.!?]', text)
            return " ".join(sentences[:max_sentences]) if sentences else text[:200]

# --- 기존 요약 함수들 수정 ---
CLIENT_ID = "1eET0cUIYvVv5RqXMiMg"
CLIENT_SECRET = "QcD2GAbQzd"

URL_NEWS = "https://openapi.naver.com/v1/search/news.json"
HDR_API = {"X-Naver-Client-Id": CLIENT_ID, "X-Naver-Client-Secret": CLIENT_SECRET}
HDR_WEB = {"User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36")}
TIMEOUT_S = 10
PER_KEYWORD = 5
SLEEP_S = 0.2

def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(s or "")).strip()

def fetch_news(q: str, n: int = PER_KEYWORD):
    try:
        r = requests.get(URL_NEWS, headers=HDR_API,
                         params={"query": q, "display": max(1, min(n, 100)), "start": 1, "sort": "date"},
                         timeout=TIMEOUT_S)
        r.raise_for_status()
        return r.json().get("items", [])
    except Exception:
        return []

def extract_maintext(url: str) -> Optional[str]:
    # 1) trafilatura
    try:
        downloaded = trafilatura.fetch_url(url, headers=HDR_WEB, timeout=TIMEOUT_S * 1000)
        if downloaded:
            txt = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
            if txt and len(txt.strip()) >= 50:
                return txt.strip()
    except Exception:
        pass
    # 2) readability-lxml
    resp = None
    try:
        resp = requests.get(url, headers=HDR_WEB, timeout=TIMEOUT_S)
        resp.raise_for_status()
        doc_html = Document(resp.text).summary()
        txt = BeautifulSoup(doc_html, "lxml").get_text("\n", strip=True)
        if txt and len(txt) >= 50:
            return txt
    except Exception:
        pass
    # 3) fallback: 전체 텍스트
    try:
        if resp is None:
            resp = requests.get(url, headers=HDR_WEB, timeout=TIMEOUT_S)
            resp.raise_for_status()
        txt = BeautifulSoup(resp.text, "lxml").get_text("\n", strip=True)
        return txt if txt else None
    except Exception:
        return None

def optimize_kss_performance():
    """KSS 성능 최적화를 위한 MeCab 설정"""
    global mecab_tokenizer
    if mecab_available and mecab_tokenizer is None:
        try:
            # Windows 환경에서 MeCab 초기화 (기본 사전 사용)
            mecab_tokenizer = Mecab()
            print("🚀 KSS + MeCab 최적화 활성화")
            return True
        except Exception as e:
            print(f"⚠️ MeCab 초기화 실패 (기본 KSS 사용): {str(e)[:100]}...")
            mecab_tokenizer = None
            return False
    elif mecab_tokenizer is not None:
        # 이미 초기화됨
        return True
    else:
        print("💡 MeCab 없음 - 기본 KSS 사용")
        return False

def summarize_text(text: str, sent_count: int = 3) -> str:
    """안전한 한국어 요약 시스템 (폴백 포함)"""
    # KSS 성능 최적화 적용 (한 번만)
    optimize_kss_performance()
    
    try:
        # 1차 시도: TextRank 기반 요약
        result = summarize_textrank_kss(text, max_sentences=sent_count)
        if result and len(result.strip()) > 10:
            return result
    except Exception as e:
        print(f"TextRank 요약 1차 실패: {type(e).__name__}: {str(e)}")
    
    try:
        # 2차 시도: 간단한 KSS 요약
        result = simple_summarize_kss(text, max_sentences=sent_count)
        if result and len(result.strip()) > 10:
            return result
    except Exception as e:
        print(f"Simple KSS 요약 2차 실패: {type(e).__name__}: {str(e)}")
    
    # 3차 시도: 기본 텍스트 자르기
    try:
        if len(text) > 200:
            return text[:200] + "..."
        return text
    except Exception as e:
        print(f"기본 요약 3차 실패: {type(e).__name__}: {str(e)}")
        return "요약을 생성할 수 없습니다."

def get_summarized_news_by_keywords(keywords_list: List[str], per_keyword: int = 3) -> Dict[str, List[Dict]]:
    """
    키워드 리스트를 받아서 요약된 뉴스를 반환하는 함수
    
    Args:
        keywords_list: 검색할 키워드 리스트
        per_keyword: 키워드당 가져올 뉴스 개수
        
    Returns:
        {키워드: [{"title": "제목", "link": "링크", "summary": "요약", "full_text": "본문"}]}
    """
    results = {}
    seen_global = set()
    
    for kw in keywords_list:
        if not kw.strip():
            continue
            
        keyword = kw.strip()
        items = fetch_news(keyword, n=per_keyword)
        news_list = []
        
        for item in items:
            title = strip_tags(item.get("title") or "")
            link = item.get("originallink") or item.get("link") or ""
            description = strip_tags(item.get("description") or "")  # 네이버에서 제공하는 요약
            
            if not link or link in seen_global:
                continue
            seen_global.add(link)
            
            # 본문 추출
            body = extract_maintext(link)
            
            # 요약 생성 (우선순위: 본문 요약 > 네이버 description > 기본 메시지)
            summary = ""
            if body and len(body.strip()) > 100:
                # 본문이 충분히 길면 자체 요약 생성
                summary = summarize_text(body, sent_count=3)
            
            # 요약이 실패했거나 너무 짧으면 네이버 description 사용
            if not summary or len(summary.strip()) < 50:
                if description and len(description.strip()) > 20:
                    summary = description.strip()
                else:
                    summary = "요약을 생성할 수 없습니다. 링크를 클릭하여 전체 기사를 확인해주세요."
            
            news_list.append({
                "title": title if title else "[제목 없음]",
                "link": link,
                "description": description,  # 네이버 원본 요약도 포함
                "summary": summary,
                "full_text": body if body else "",
                "pub_date": item.get("pubDate", "")
            })
            
            time.sleep(SLEEP_S)  # API 제한 준수
            
        results[keyword] = news_list
        
    return results

# 기존 실행 코드 (테스트용)
def main():
    """테스트용 메인 함수"""
    raw_kw = input("키워드(쉼표 구분, 기본: FPGA, RTL): ").strip() or "FPGA, RTL"
    keywords = [k.strip() for k in raw_kw.split(",") if k.strip()]
    
    results = get_summarized_news_by_keywords(keywords)
    
    for keyword, news_list in results.items():
        print(f"\n{'='*80}")
        print(f"키워드: {keyword} ({len(news_list)}건)")
        print('='*80)
        
        for i, news in enumerate(news_list, 1):
            print(f"\n[{i}] {news['title']}")
            print(f"링크: {news['link']}")
            print("-" * 60)
            print("[요약]")
            print(news['summary'])
            print("-" * 60)
            time.sleep(0.1)

if __name__ == "__main__":
    main()
