import requests, re, html, time

# 네이버 API 자격증명
CLIENT_ID = "1eET0cUIYvVv5RqXMiMg"
CLIENT_SECRET = "QcD2GAbQzd"

URL = "https://openapi.naver.com/v1/search/news.json"
HEADERS = {
    "X-Naver-Client-Id": CLIENT_ID,
    "X-Naver-Client-Secret": CLIENT_SECRET,
}

def strip_tags(s: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(s or "")).strip()

def fetch(query: str, display: int = 10, sort: str = "date"):
    params = {"query": query, "display": max(1, min(display, 100)), "start": 1, "sort": sort}
    r = requests.get(URL, headers=HEADERS, params=params, timeout=10)
    if r.status_code != 200:
        print(f"[{query}] HTTP {r.status_code} -> {r.text[:200]}")
        return []
    return r.json().get("items", [])

def search_news_by_keywords_separated(keywords_list):
    """
    키워드 리스트를 받아서 각 키워드별로 뉴스를 검색하고 분리된 결과를 반환하는 함수
    """
    results_by_keyword = {}
    
    for kw in keywords_list:
        if not kw.strip():
            continue
            
        keyword = kw.strip()
        items = fetch(keyword, display=5, sort="date")  # 각 키워드당 5개씩
        
        news_list = []
        seen = set()   # 같은 뉴스 중복 방지
        
        for item in items:
            title = strip_tags(item.get("title"))
            link = item.get("link") or item.get("originallink")
            description = strip_tags(item.get("description"))
            pub_date = item.get("pubDate")
            
            if not link or link in seen:
                continue
            seen.add(link)
            
            news_list.append({
                "title": title,
                "link": link,
                "description": description,
                "pub_date": pub_date
            })
        
        results_by_keyword[keyword] = news_list
        time.sleep(0.2)  # 과호출 방지
    
    return results_by_keyword

def search_news_by_keywords(keywords_list):
    """
    키워드 리스트를 받아서 뉴스를 검색하고 결과를 반환하는 함수
    """
    all_news = []
    seen = set()
    
    for kw in keywords_list:
        if not kw.strip():
            continue
            
        items = fetch(kw.strip(), display=5, sort="date")  # 각 키워드당 5개씩
        
        for item in items:
            title = strip_tags(item.get("title"))
            link = item.get("link") or item.get("originallink")
            description = strip_tags(item.get("description"))
            pub_date = item.get("pubDate")
            
            if not link or link in seen:
                continue
            seen.add(link)
            
            all_news.append({
                "keyword": kw.strip(),
                "title": title,
                "link": link,
                "description": description,
                "pub_date": pub_date
            })
        
        time.sleep(0.2)  # 과호출 방지
    
    return all_news

def main():
    raw = input("키워드 입력(쉼표로 여러 개, 엔터=기본: FPGA, RTL, Verilog): ").strip()
    keywords = [k.strip() for k in (raw or "FPGA, RTL, Verilog").split(",") if k.strip()]

    seen = set()
    for kw in keywords:
        items = fetch(kw, display=10, sort="date")
        print(f"\n[{kw}] {len(items)}건")
        for i, it in enumerate(items, 1):
            title = strip_tags(it.get("title"))
            link = it.get("link") or it.get("originallink")
            if not link or link in seen:
                continue
            seen.add(link)
            print(f"{i}. {title}\n   {link}")
        time.sleep(0.2)  # 과호출 방지

if __name__ == "__main__":
    main()
