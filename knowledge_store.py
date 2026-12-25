"""CT실 지식 아카이브 템플릿 — 데이터 저장/검색 도우미.

Streamlit 없이도 쓸 수 있는 순수 함수 모음입니다.
- 지식 DB(JSON) 불러오기/저장
- 토큰 기반 검색
- (선택) GitHub 저장소 파일 읽기/쓰기
"""

from __future__ import annotations

import base64
import json
import os
import re
import tempfile
import uuid
from datetime import datetime
from typing import Any, Optional

import requests

GITHUB_API = "https://api.github.com"

SAMPLE_PATH = os.path.join("sample_data", "knowledge.sample.json")
LOCAL_PATH = os.path.join("data", "knowledge.json")
DEFAULT_REMOTE_PATH = "data/knowledge.json"
CATEGORIES = ["프로토콜", "안전수칙", "장비운용", "응급상황", "기타"]


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def empty_db() -> dict:
    return {"documents": {}, "last_updated": now_iso()}


def normalize_db(data: Any) -> dict:
    """여러 JSON 형태를 앱이 쓰는 표준 형태로 맞춘다.

    표준 형태: {"documents": {id: {id, title, content, category, tags, created_at}}, "last_updated": ...}
    원본 앱의 백업 파일({"backup_time", "total_documents", "knowledge_db": {...}})도 그대로 받는다.
    """
    if isinstance(data, dict) and "knowledge_db" in data:
        data = data["knowledge_db"]
    if not isinstance(data, dict):
        return empty_db()

    docs = data.get("documents", {})
    if isinstance(docs, list):
        docs = {str(d.get("id", i)): d for i, d in enumerate(docs) if isinstance(d, dict)}
    if not isinstance(docs, dict):
        docs = {}

    clean: dict[str, dict] = {}
    for doc_id, doc in docs.items():
        if not isinstance(doc, dict):
            continue
        doc_id = str(doc_id)
        item = {
            "id": str(doc.get("id", doc_id)),
            "title": str(doc.get("title", "")),
            "content": str(doc.get("content", "")),
            "category": str(doc.get("category", "기타")),
            "tags": str(doc.get("tags", "")),
            "created_at": str(doc.get("created_at", "")),
        }
        if doc.get("updated_at"):
            item["updated_at"] = str(doc["updated_at"])
        clean[doc_id] = item

    return {"documents": clean, "last_updated": str(data.get("last_updated", ""))}


def read_json_file(path: str) -> Optional[dict]:
    """로컬 JSON 파일을 읽는다. 파일이 없거나 깨졌으면 None."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return None
    return normalize_db(data)


def save_db_local(db: dict, path: str = LOCAL_PATH) -> tuple[bool, str]:
    """지식 DB를 로컬 JSON 파일로 저장한다(임시 파일에 쓴 뒤 교체)."""
    try:
        directory = os.path.dirname(path) or "."
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(db, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
        return True, "저장했습니다."
    except OSError as exc:
        return False, f"로컬 저장 실패: {exc}"


# ---------------------------------------------------------------------------
# 검색
# ---------------------------------------------------------------------------

def tokenize(query: str) -> list[str]:
    """질문을 소문자 검색어 토큰으로 나눈다."""
    return [t for t in re.split(r"\s+", (query or "").strip().lower()) if t]


def search_documents(db: dict, query: str, limit: int = 5) -> list[dict]:
    """질문의 각 단어를 제목·카테고리·태그·내용에서 찾아 점수를 매기고 상위 문서를 돌려준다.

    예전처럼 질문 전체가 한 문자열로 들어맞아야 하는 방식이 아니라,
    '조영제 부작용 대응 방법'처럼 여러 단어가 섞인 질문도 관련 문서를 찾는다.
    """
    tokens = tokenize(query)
    if not tokens:
        return []

    full_query = " ".join(tokens)
    results: list[dict] = []
    for doc in db.get("documents", {}).values():
        title = doc.get("title", "").lower()
        content = doc.get("content", "").lower()
        category = doc.get("category", "").lower()
        tags = doc.get("tags", "").lower()

        score = 0
        matched = 0
        for token in tokens:
            hit = False
            if token in title:
                score += 15
                hit = True
            if token in category:
                score += 10
                hit = True
            if token in tags:
                score += 12
                hit = True
            if token in content:
                score += min(content.count(token) * 3, 10)
                hit = True
            if hit:
                matched += 1

        if matched == 0:
            continue
        if matched == len(tokens):
            score += 10          # 질문의 모든 단어가 걸린 문서
        if full_query in title:
            score += 10
        if full_query in content:
            score += 5

        item = dict(doc)
        item["score"] = score
        results.append(item)

    results.sort(key=lambda d: (-d["score"], d.get("title", "")))
    return results[:limit]


# ---------------------------------------------------------------------------
# 문서 추가/수정/삭제 (원본 dict를 바꾸지 않고 새 dict를 돌려준다)
# ---------------------------------------------------------------------------

def _copy_db(db: dict) -> dict:
    return json.loads(json.dumps(db, ensure_ascii=False))


def new_doc_id() -> str:
    return f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"


def add_document(db: dict, title: str, content: str, category: str = "기타", tags: str = "") -> tuple[dict, str]:
    new_db = _copy_db(db)
    doc_id = new_doc_id()
    while doc_id in new_db["documents"]:
        doc_id = new_doc_id()
    new_db["documents"][doc_id] = {
        "id": doc_id,
        "title": title.strip(),
        "content": content.strip(),
        "category": category if category in CATEGORIES else "기타",
        "tags": tags.strip(),
        "created_at": now_iso(),
    }
    new_db["last_updated"] = now_iso()
    return new_db, doc_id


def update_document(db: dict, doc_id: str, title: str, content: str, category: str = "기타", tags: str = "") -> dict:
    new_db = _copy_db(db)
    old = new_db["documents"].get(doc_id)
    if old is None:
        return new_db
    old_created = old.get("created_at", now_iso())
    old["title"] = title.strip()
    old["content"] = content.strip()
    old["category"] = category if category in CATEGORIES else "기타"
    old["tags"] = tags.strip()
    old["created_at"] = old_created
    old["updated_at"] = now_iso()
    new_db["last_updated"] = now_iso()
    return new_db


def delete_document(db: dict, doc_id: str) -> dict:
    new_db = _copy_db(db)
    new_db["documents"].pop(doc_id, None)
    new_db["last_updated"] = now_iso()
    return new_db


def sorted_documents(db: dict) -> list[dict]:
    docs = list(db.get("documents", {}).values())
    return sorted(docs, key=lambda d: d.get("created_at", ""), reverse=True)


# ---------------------------------------------------------------------------
# GitHub 저장소 파일 읽기/쓰기 (선택)
# ---------------------------------------------------------------------------

def _headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def github_get_file(token: str, repo: str, path: str, timeout: int = 10) -> tuple[Optional[str], Optional[str]]:
    """GitHub 저장소의 파일 내용과 sha를 가져온다. 파일이 없으면 (None, None).

    repo는 'owner/name' 형식. 실패하면 예외를 올린다.
    """
    url = f"{GITHUB_API}/repos/{repo}/contents/{path}"
    resp = requests.get(url, headers=_headers(token), timeout=timeout)
    if resp.status_code == 404:
        return None, None
    resp.raise_for_status()
    payload = resp.json()
    content = base64.b64decode(payload["content"]).decode("utf-8")
    return content, payload.get("sha")


def github_put_file(
    token: str,
    repo: str,
    path: str,
    content: str,
    message: str,
    timeout: int = 15,
) -> tuple[bool, str]:
    """GitHub 저장소에 파일을 저장한다.

    저장 직전에 현재 sha를 직접 다시 읽어서 그 값으로 PUT 하므로,
    앱을 열어 둔 사이에 바뀐 내용을 오래된 sha로 덮어쓰는 일을 줄인다.
    """
    try:
        _, sha = github_get_file(token, repo, path, timeout=timeout)
    except Exception as exc:  # 네트워크 오류 등
        return False, f"GitHub 파일 확인 실패: {exc}"

    body = {
        "message": message,
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
    }
    if sha:
        body["sha"] = sha

    url = f"{GITHUB_API}/repos/{repo}/contents/{path}"
    try:
        resp = requests.put(url, headers=_headers(token), json=body, timeout=timeout)
    except Exception as exc:
        return False, f"GitHub 저장 요청 실패: {exc}"

    if resp.status_code in (200, 201):
        return True, "GitHub에 저장했습니다."
    if resp.status_code == 409:
        return False, "그사이 GitHub 파일이 바뀌어 저장하지 못했습니다. 새로고침 후 다시 시도하세요."
    if resp.status_code in (401, 403):
        return False, "GitHub 권한을 확인하세요. 토큰이 비공개 저장소에 contents 쓰기 권한을 가져야 합니다."
    return False, f"GitHub 저장 실패 (HTTP {resp.status_code})"
