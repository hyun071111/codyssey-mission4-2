#!/usr/bin/env python3
"""
뉴스 요약 자동화 워크플로우 (Python 버전)
RSS 수집 -> AI 요약 -> 노션 DB 저장
"""
import json
import os
import time
from datetime import datetime
from typing import Optional, Dict, Any, List
import hashlib
import logging

import feedparser
import requests

# .env 파일 로드 (python-dotenv 의존성 없이 수동 파싱)
def load_env(path: str = ".env"):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip())

load_env(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# 설정
RSS_URLS = ["https://rss.etnews.com/Section902.xml"]  # 전자신문 IT/기획 RSS
FILTER_KEYWORDS = ["AI", "LLM", "GPT", "Claude", "Agent", "인공지능", "머신러닝"]
TARGET_ARTICLES = 5  # 최신 5개 기사 가져오기
MAX_RETRIES = 2
RETRY_DELAY = 3  # seconds

# 환경 변수에서 API 키 로드
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
NOTION_API_KEY = os.getenv("NOTION_API_KEY", "")
NOTION_DATABASE_ID = os.getenv("NOTION_DATABASE_ID", "43f77f38-a862-8163-a3bb-c5f9cca64c5e")
GEMINI_MODEL = "gemini-2.5-flash"

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def fetch_rss_feeds(urls: List[str]) -> List[Dict]:
    """RSS 피드에서 기사 목록 수집"""
    articles = []
    for url in urls:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries:
                articles.append({
                    "title": entry.get("title", ""),
                    "link": entry.get("link", ""),
                    "contentSnippet": entry.get("summary", entry.get("content", [{}])[0].get("value", ""))[:2000],
                    "pubDate": entry.get("published", entry.get("updated", "")),
                })
        except Exception as e:
            logger.error(f"RSS 수집 실패: {url} - {e}")
    return articles


def filter_articles(articles: List[Dict], keywords: List[str]) -> List[Dict]:
    """키워드 기반 필터링"""
    pattern = "|".join(keywords)
    filtered = []
    for article in articles:
        text = f"{article['title']} {article['contentSnippet']}"
        if __import__('re').search(pattern, text, __import__('re').IGNORECASE):
            filtered.append(article)
    return filtered


def summarize_with_gemini(text: str, max_retries: int = MAX_RETRIES) -> Optional[str]:
    """Gemini API로 요약 생성 (3줄 이내)"""
    if not GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY가 설정되지 않음")
        return None

    system_prompt = """당신은 IT/기술 전문 뉴스 요약 에이전트입니다.
전달받은 뉴스 기사를 읽고, 바쁜 기획자와 개발자를 위해 한국어로 정확히 3줄 이내로 핵심을 요약해주세요.

규칙:
1. 3개의 글머리 기호(- )로 구성
2. 매력적이고 이해하기 쉬운 한국어 톤앤매너 사용
3. 핵심 사실만 다루며 3줄을 넘지 않음"""

    user_prompt = f"제목: {text[:200]}\n내용: {text[200:3200]}"

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    headers = {"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"}
    data = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.3},
    }

    for attempt in range(max_retries):
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=30)
            resp.raise_for_status()
            result = resp.json()
            summary = result["candidates"][0]["content"]["parts"][0]["text"].strip()
            # 3줄 요약 검증
            lines = [l for l in summary.split('\n') if l.strip()]
            return '\n'.join(lines[:3])
        except Exception as e:
            logger.warning(f"Gemini API 시도 {attempt+1}/{max_retries} 실패: {e}")
            if attempt < max_retries - 1:
                time.sleep(RETRY_DELAY * (attempt + 1))
    return None


def save_to_notion(title: str, summary: str, url: str, pubDate: str) -> bool:
    """노션 DB에 저장"""
    if not NOTION_API_KEY or not NOTION_DATABASE_ID:
        logger.warning("NOTION_API_KEY 또는 NOTION_DATABASE_ID가 설정되지 않음")
        return False

    headers = {
        "Authorization": f"Bearer {NOTION_API_KEY}",
        "Content-Type": "application/json",
        "Notion-Version": "2022-06-28"
    }

    # pubDate 파싱 (RSS RFC 2822 형식 -> ISO)
    try:
        from email.utils import parsedate_to_datetime
        iso_date = parsedate_to_datetime(pubDate).strftime("%Y-%m-%d")
    except Exception:
        iso_date = datetime.now().strftime("%Y-%m-%d")

    data = {
        "parent": {"database_id": NOTION_DATABASE_ID},
        "properties": {
            # 실제 노션 DB의 title 속성명은 '이름'
            "이름": {"title": [{"text": {"content": title}}]},
            "요약문": {"rich_text": [{"text": {"content": summary}}]},
            "원문 링크": {"url": url},
            "발행일시": {"date": {"start": iso_date}}
        }
    }

    for attempt in range(MAX_RETRIES):
        try:
            resp = requests.post("https://api.notion.com/v1/pages", headers=headers, json=data)
            resp.raise_for_status()
            logger.info("노션 DB 저장 완료")
            return True
        except Exception as e:
            logger.warning(f"Notion API 시도 {attempt+1}/{MAX_RETRIES} 실패: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY * (attempt + 1))
    return False


def check_duplicate(url: str) -> bool:
    """중복 저장 방지 (URL 해시 체크)"""
    if not os.path.exists("saved_urls.json"):
        return False
    with open("saved_urls.json", "r", encoding="utf-8") as f:
        saved = json.load(f)
    h = hashlib.md5(url.encode()).hexdigest()
    return any(e.get("hash") == h for e in saved)


def mark_saved(url: str):
    """저장된 URL 기록"""
    saved = []
    if os.path.exists("saved_urls.json"):
        with open("saved_urls.json", "r") as f:
            saved = json.load(f)
    saved.append({"url": url, "hash": hashlib.md5(url.encode()).hexdigest(), "saved_at": datetime.now().isoformat()})
    with open("saved_urls.json", "w") as f:
        json.dump(saved, f, indent=2, ensure_ascii=False)


def run_workflow():
    """전체 워크플로우 실행"""
    logger.info("="*50)
    logger.info("뉴스 요약 자동화 워크플로우 시작")
    start_time = time.time()

    # 1. RSS 수집
    articles = fetch_rss_feeds(RSS_URLS)
    logger.info(f"수집 완료: {len(articles)}개 기사 (소스: {len(RSS_URLS)}개 RSS)")
    if not articles:
        logger.warning("수집된 기사가 없음")
        logger.info(f"워크플로우 종료 (총 소요시간: {time.time() - start_time:.1f}초)")
        logger.info("="*50)
        return

    # 2. 필터링
    filtered = filter_articles(articles, FILTER_KEYWORDS)
    logger.info(f"필터링 완료: {len(filtered)}개 기사 매칭 (키워드: {', '.join(FILTER_KEYWORDS[:3])}...)")

    if not filtered:
        logger.info("필터링 결과 없음 - AI 관련 기사 없음, 스킵")
        logger.info(f"워크플로우 종료 (총 소요시간: {time.time() - start_time:.1f}초)")
        logger.info("="*50)
        return

    # 3. 최신 5건 선택
    sorted_articles = sorted(filtered, key=lambda x: x.get("pubDate", ""), reverse=True)[:TARGET_ARTICLES]
    logger.info(f"타것 기사 선택: {len(sorted_articles)}건 (최신순)")

    # 4. 중복 제거 (원문 링크 URL 해시 키)
    before_dedup = len(sorted_articles)
    sorted_articles = [a for a in sorted_articles if not check_duplicate(a["link"])]
    logger.info(f"중복 검사 완료: {before_dedup}건 중 신규 {len(sorted_articles)}건 (중복 스킵: {before_dedup - len(sorted_articles)}건)")
    if not sorted_articles:
        logger.info("신규 기사 없음 - 모두 이미 저장됨, 스킵")
        logger.info(f"워크플로우 종료 (총 소요시간: {time.time() - start_time:.1f}초)")
        logger.info("="*50)
        return

    # 5. AI 요약 (Gemini) - 각 기사별 처리
    logger.info("Gemini API 호출 시작 (모델: gemini-2.5-flash)")
    for i, target in enumerate(sorted_articles, 1):
        logger.info(f"[{i}/{len(sorted_articles)}] 처리 중: '{target['title'][:40]}...'")

        summary = summarize_with_gemini(f"제목: {target['title']}\n링크: {target['link']}\n내용: {target['contentSnippet']}")
        if not summary:
            logger.error("요약 생성 실패 - 재시도 후에도 실패")
            # 알림 발송 (예: Slack/Webhook)
            logger.critical(f"CRITICAL: Gemini API 실패 - {target['title']}")
            continue  # 다른 기사로 진행

        logger.info("요약 생성 완료 (3줄 요약)")

        # 6. 노션 저장
        logger.info("노션 DB 저장 시도 중...")
        if save_to_notion(target["title"], summary, target["link"], target["pubDate"]):
            mark_saved(target["link"])
            logger.info(f"[{i}/{len(sorted_articles)}] 노션 저장 완료")
        else:
            logger.error("노션 저장 실패 - 재시도 후에도 실패")
            logger.critical(f"CRITICAL: Notion API 실패 - {target['title']}")

    elapsed = time.time() - start_time
    logger.info(f"워크플로우 완료 (총 소요시간: {elapsed:.1f}초)")
    logger.info("="*50)


if __name__ == "__main__":
    run_workflow()