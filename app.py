"""CT실 지식 아카이브 — Streamlit 템플릿.

비밀값(secrets) 없이도 sample_data/의 샘플 데이터로 바로 실행됩니다.
실제 데이터·비밀값은 저장소에 커밋하지 말고 .streamlit/secrets.toml 또는
Streamlit Cloud의 Secrets 설정으로 넣으세요.
"""

import hmac
import json
from datetime import datetime

import streamlit as st

import knowledge_store as ks

st.set_page_config(page_title="CT실 지식 아카이브 (템플릿)", page_icon="🏥", layout="wide")
st.title("🏥 CT실 지식 아카이브")


def get_secret(key: str, default=None):
    """secrets.toml 이 없을 때도 앱이 죽지 않게 안전하게 읽는다."""
    try:
        value = st.secrets.get(key, default)
    except Exception:
        return default
    return default if value is None else value


SECURITY_CODE = str(get_secret("SECURITY_CODE", "") or "")
GITHUB_TOKEN = str(get_secret("GITHUB_TOKEN", "") or "")
GITHUB_REPO = str(get_secret("GITHUB_REPO", "") or "")   # 예: "your-account/ct-knowledge-data"
KNOWLEDGE_PATH = str(get_secret("KNOWLEDGE_PATH", ks.DEFAULT_REMOTE_PATH) or ks.DEFAULT_REMOTE_PATH)
GOOGLE_API_KEY = str(get_secret("GOOGLE_API_KEY", "") or "")
GEMINI_MODEL = str(get_secret("GEMINI_MODEL", "gemini-2.5-flash") or "gemini-2.5-flash")
USE_GITHUB = bool(GITHUB_TOKEN and GITHUB_REPO)


def show_flash() -> None:
    flash = st.session_state.pop("_flash", None)
    if flash:
        kind, message = flash
        getattr(st, kind, st.info)(message)


def set_flash(kind: str, message: str) -> None:
    st.session_state["_flash"] = (kind, message)


# ---------------------------------------------------------------------------
# AI 답변 (선택: GOOGLE_API_KEY 가 있을 때만)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def get_ai_client(api_key: str):
    if not api_key:
        return None
    try:
        from google import genai
    except ImportError:
        return None
    try:
        return genai.Client(api_key=api_key)
    except Exception:
        return None


ai_client = get_ai_client(GOOGLE_API_KEY)


def generate_answer(question: str, results: list[dict]) -> str:
    context = "\n\n".join(f"**{doc['title']}**\n{doc['content']}" for doc in results)
    prompt = f"""당신은 CT실 동료를 돕는 지식 검색 도우미입니다.

아래 '검색된 자료'만 근거로 질문에 답하세요.
- 검색된 자료에 없는 내용은 "자료에 없음"이라고 밝히세요.
- 핵심만 3~5문장으로 정리하고, 필요하면 번호로 나누세요.
- 의료적 판단이 필요하면 담당 의료진 확인을 권하세요.

[검색된 자료]
{context}

[질문]
{question}
"""
    response = ai_client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    return response.text or ""


# ---------------------------------------------------------------------------
# 데이터 불러오기 / 저장
# ---------------------------------------------------------------------------

def load_initial_db() -> tuple[dict, str, str]:
    warning = ""
    if USE_GITHUB:
        try:
            content, _ = ks.github_get_file(GITHUB_TOKEN, GITHUB_REPO, KNOWLEDGE_PATH)
            if content:
                return ks.normalize_db(json.loads(content)), f"GitHub ({GITHUB_REPO})", ""
        except Exception:
            warning = (
                "GitHub에서 데이터를 불러오지 못해 로컬/샘플 데이터로 시작했습니다. "
                "토큰·저장소 이름을 확인하세요."
            )
    db = ks.read_json_file(ks.LOCAL_PATH)
    if db is not None:
        return db, "로컬 data/knowledge.json", warning
    db = ks.read_json_file(ks.SAMPLE_PATH)
    if db is not None:
        return db, "샘플 데이터", warning
    return ks.empty_db(), "빈 데이터", warning


def persist_db(message: str) -> tuple[bool, str]:
    db = st.session_state.knowledge_db
    if USE_GITHUB:
        content = json.dumps(db, ensure_ascii=False, indent=2)
        return ks.github_put_file(GITHUB_TOKEN, GITHUB_REPO, KNOWLEDGE_PATH, content, message)
    ok, _ = ks.save_db_local(db)
    return ok, ("로컬 data/knowledge.json에 저장했습니다." if ok else "로컬 저장에 실패했습니다.")


if "knowledge_db" not in st.session_state:
    db, source, data_warning = load_initial_db()
    st.session_state.knowledge_db = db
    st.session_state.data_source = source
    st.session_state.data_warning = data_warning

db = st.session_state.knowledge_db
show_flash()
if st.session_state.get("data_warning"):
    st.warning(st.session_state.pop("data_warning"))

# ---------------------------------------------------------------------------
# 사이드바
# ---------------------------------------------------------------------------

total_docs = len(db["documents"])
st.sidebar.info(f"📚 총 지식: {total_docs}개")
st.sidebar.caption(f"데이터: {st.session_state.data_source}")

menu = st.sidebar.radio("🔧 기능 선택", ["💬 질문하기", "📚 지식 검색", "📝 지식 추가", "✏️ 지식 편집"])

st.sidebar.markdown("---")
st.sidebar.subheader("☁️ 데이터 저장")

if USE_GITHUB:
    st.sidebar.success(f"GitHub 백업 사용 중\n\n`{GITHUB_REPO}` → `{KNOWLEDGE_PATH}`")
    if st.sidebar.button("💾 지금 GitHub에 백업"):
        with st.spinner("백업 중..."):
            ok, msg = persist_db("지식 업데이트 (수동 백업)")
        if ok:
            st.sidebar.success(msg)
        else:
            st.sidebar.error(msg)

    with st.sidebar.expander("📥 GitHub에서 다시 불러오기"):
        reload_code = st.text_input("보안 코드", type="password", key="reload_code")
        if st.button("다시 불러오기"):
            if SECURITY_CODE and hmac.compare_digest(reload_code, SECURITY_CODE):
                try:
                    content, _ = ks.github_get_file(GITHUB_TOKEN, GITHUB_REPO, KNOWLEDGE_PATH)
                    if content is None:
                        st.warning("GitHub에 아직 지식 파일이 없습니다.")
                    else:
                        st.session_state.knowledge_db = ks.normalize_db(json.loads(content))
                        set_flash("success", "GitHub에서 다시 불러왔습니다.")
                        st.rerun()
                except Exception:
                    st.error("GitHub에서 불러오지 못했습니다. 토큰·저장소 이름을 확인하세요.")
            else:
                st.error("보안 코드가 맞지 않습니다.")
else:
    st.sidebar.info("로컬 저장 모드\n\n`data/knowledge.json`에 저장합니다. (Streamlit Cloud에서는 재배포 시 사라질 수 있음)")
    if st.sidebar.button("💾 지금 백업"):
        ok, msg = persist_db("지식 업데이트 (수동 백업)")
        (st.sidebar.success if ok else st.sidebar.error)(msg)

st.sidebar.markdown("---")
if ai_client is not None:
    st.sidebar.success(f"🤖 AI 답변 사용 중 ({GEMINI_MODEL})")
else:
    st.sidebar.info("🔍 키워드 검색만 사용 중\n\n(`GOOGLE_API_KEY`를 설정하면 AI 요약 답변을 켭니다)")

if st.session_state.get("editor_ok"):
    st.sidebar.success("🔓 편집 잠금 해제됨")
    if st.sidebar.button("🔒 편집 잠금"):
        st.session_state.editor_ok = False
        st.rerun()

# ---------------------------------------------------------------------------
# 편집 잠금 확인 도우미
# ---------------------------------------------------------------------------

def unlock_editor(key: str) -> bool:
    """보안 코드를 확인해 세션의 편집 잠금을 푼다. (잠금 해제되었으면 True)"""
    if st.session_state.get("editor_ok"):
        return True
    if not SECURITY_CODE:
        st.warning(
            "보안 코드가 설정되지 않아 지식 추가·편집이 잠겨 있습니다. "
            "`.streamlit/secrets.toml`(또는 Streamlit Cloud Secrets)에 `SECURITY_CODE`를 설정하세요."
        )
        return False
    code = st.text_input("보안 코드", type="password", key=key)
    if code:
        if hmac.compare_digest(code, SECURITY_CODE):
            st.session_state.editor_ok = True
            st.rerun()
        else:
            st.error("보안 코드가 맞지 않습니다.")
    else:
        st.info("💡 보안 코드를 입력하면 추가·편집할 수 있습니다.")
    return False


def render_results(results: list[dict]) -> None:
    for doc in results:
        label = f"📄 {doc['title']} — {doc['category']} ({doc.get('score', 0)}점)"
        with st.expander(label):
            st.markdown(doc["content"])
            if doc.get("tags"):
                st.caption(f"태그: {doc['tags']}")


# ---------------------------------------------------------------------------
# 메인 화면
# ---------------------------------------------------------------------------

if menu == "💬 질문하기":
    st.header("💬 질문하기")
    if ai_client is None:
        st.caption("현재는 키워드 검색만 합니다. `GOOGLE_API_KEY`를 설정하면 Gemini가 검색 결과를 요약해 줍니다.")

    question = st.text_input("궁금한 것을 입력하세요:", placeholder="예: 조영제 부작용 대응 방법")

    if question:
        results = ks.search_documents(st.session_state.knowledge_db, question)
        if results:
            st.success(f"🎯 관련 자료 {len(results)}건을 찾았습니다.")

            if ai_client is not None:
                with st.spinner("AI가 검색 결과를 요약하는 중..."):
                    try:
                        answer = generate_answer(question, results)
                    except Exception:
                        answer = ""
                if answer:
                    st.markdown("### 🤖 AI 요약")
                    st.markdown(answer)
                    st.caption("AI 요약은 등록된 자료를 바탕으로 한 참고용입니다. 응급상황·의료 판단은 기관 프로토콜과 담당 의료진을 따르세요.")
                else:
                    st.warning("AI 요약을 만들지 못했습니다. 아래 검색 결과를 확인하세요.")

            st.markdown("### 📋 검색된 자료")
            render_results(results)
        else:
            st.warning("관련 자료를 찾지 못했습니다. 다른 키워드로 검색해 보세요.")
            st.info("💡 새 지식을 추가하면 검색 범위가 넓어집니다.")

elif menu == "📚 지식 검색":
    st.header("📚 지식 검색")
    search_term = st.text_input("검색어:", placeholder="예: 조영제, 장비 점검")
    if search_term:
        results = ks.search_documents(st.session_state.knowledge_db, search_term)
        if results:
            st.success(f"🔍 {len(results)}건")
            render_results(results)
        else:
            st.warning("검색 결과가 없습니다.")

elif menu == "📝 지식 추가":
    st.header("📝 지식 추가")
    if unlock_editor("add_code"):
        with st.form("add_form", clear_on_submit=True):
            title = st.text_input("제목")
            category = st.selectbox("카테고리", ks.CATEGORIES)
            content = st.text_area("내용", height=220)
            tags = st.text_input("태그 (쉼표로 구분)")
            submitted = st.form_submit_button("➕ 추가")

        if submitted:
            if not title.strip() or not content.strip():
                st.error("제목과 내용을 모두 입력하세요.")
            else:
                new_db, _ = ks.add_document(st.session_state.knowledge_db, title, content, category, tags)
                st.session_state.knowledge_db = new_db
                ok, msg = persist_db(f"Add knowledge: {title.strip()}")
                set_flash("success" if ok else "warning", f"추가했습니다. {msg}")
                st.rerun()

elif menu == "✏️ 지식 편집":
    st.header("✏️ 지식 편집")
    all_docs = ks.sorted_documents(st.session_state.knowledge_db)
    if not all_docs:
        st.info("편집할 지식이 없습니다.")
    elif unlock_editor("edit_code"):
        labels = [f"{doc['title']} ({doc['category']})" for doc in all_docs]
        selected = st.selectbox("편집할 지식", range(len(all_docs)), format_func=lambda i: labels[i])
        doc = all_docs[selected]

        cat_index = ks.CATEGORIES.index(doc["category"]) if doc["category"] in ks.CATEGORIES else len(ks.CATEGORIES) - 1
        with st.form("edit_form"):
            new_title = st.text_input("제목", value=doc["title"])
            new_category = st.selectbox("카테고리", ks.CATEGORIES, index=cat_index)
            new_content = st.text_area("내용", value=doc["content"], height=220)
            new_tags = st.text_input("태그", value=doc.get("tags", ""))
            col1, col2 = st.columns(2)
            with col1:
                saved = st.form_submit_button("💾 저장")
            with col2:
                deleted = st.form_submit_button("🗑️ 삭제")

        if saved:
            if not new_title.strip() or not new_content.strip():
                st.error("제목과 내용을 모두 입력하세요.")
            else:
                st.session_state.knowledge_db = ks.update_document(
                    st.session_state.knowledge_db, doc["id"], new_title, new_content, new_category, new_tags
                )
                ok, msg = persist_db(f"Update knowledge: {new_title.strip()}")
                set_flash("success" if ok else "warning", f"저장했습니다. {msg}")
                st.rerun()
        if deleted:
            st.session_state.knowledge_db = ks.delete_document(st.session_state.knowledge_db, doc["id"])
            ok, msg = persist_db(f"Delete knowledge: {doc['title']}")
            set_flash("success" if ok else "warning", f"삭제했습니다. {msg}")
            st.rerun()

st.markdown("---")
st.caption(
    "템플릿 앱입니다. 실제 운영 데이터(환자 정보·직원 실명·병원 내부 정보)는 공개 저장소에 올리지 말고 "
    "비공개 GitHub 저장소 백업이나 로컬 저장을 사용하세요. 자세한 내용은 README.md를 참고하세요."
)
