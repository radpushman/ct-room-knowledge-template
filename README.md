# 🏥 CT실 지식 아카이브 — Streamlit 템플릿

CT실(영상검사실)에서 쓰던 지식 관리 앱을 **개인정보·병원 내부 정보를 모두 뺀 템플릿**으로 다시 만든 것입니다.
샘플 데이터만 들어 있으며, 비밀값 없이도 바로 실행됩니다.

- 🔍 **키워드 검색**: 여러 단어가 섞인 질문도 문서를 찾습니다.
- 🤖 **AI 요약(선택)**: Google Gemini API 키를 넣으면 검색 결과를 요약해 줍니다. 키가 없으면 키워드 검색만 합니다.
- 📝 **지식 추가·편집·삭제**: 관리자 보안 코드(secrets)로 잠급니다.
- ☁️ **GitHub 백업(선택)**: 비공개 저장소의 JSON 파일에 저장·복원합니다.

---

## 1. 바로 실행해 보기 (로컬)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

비밀값을 설정하지 않아도 `sample_data/knowledge.sample.json`의 샘플 지식으로 앱이 열립니다.
(보안 코드를 설정하지 않으면 지식 추가·편집만 잠깁니다.)

테스트:

```bash
python -m unittest discover -s tests -v
```

---

## 2. 내 데이터로 바꾸기

지식 데이터는 JSON 파일 하나입니다. 형식은 `sample_data/knowledge.sample.json`을 참고하세요.

```json
{
  "documents": {
    "문서ID": {
      "id": "문서ID",
      "title": "제목",
      "content": "내용 (마크다운 가능)",
      "category": "프로토콜 | 안전수칙 | 장비운용 | 응급상황 | 기타",
      "tags": "쉼표, 구분, 태그",
      "created_at": "2026-01-01T09:00:00"
    }
  },
  "last_updated": "2026-01-01T09:00:00"
}
```

데이터를 앱이 읽는 순서:

1. secrets에 `GITHUB_TOKEN`·`GITHUB_REPO`가 있으면 → 그 저장소의 `KNOWLEDGE_PATH`(기본 `data/knowledge.json`)
2. 없으면 로컬 `data/knowledge.json` (`.gitignore`에 있어 커밋되지 않음)
3. 그것도 없으면 `sample_data/knowledge.sample.json`

- 앱에서 지식을 추가·편집하면 GitHub 모드에서는 GitHub에, 로컬 모드에서는 `data/knowledge.json`에 저장됩니다.
- 기존 앱의 백업 파일 형식(`{"knowledge_db": {"documents": {...}}}`)도 그대로 읽을 수 있습니다.
- **실제 데이터는 공개 저장소에 커밋하지 마세요.** 로컬 `data/`에 두거나, 아래 GitHub 백업용 **비공개** 저장소를 쓰세요.

---

## 3. 비밀값(secrets) 설정

`secrets.example.toml`을 `.streamlit/secrets.toml`로 복사해 값을 채웁니다.
`.streamlit/secrets.toml`은 `.gitignore`에 있어 저장소에 올라가지 않습니다.

```toml
SECURITY_CODE = "관리자_보안_코드"      # 필수(없으면 추가·편집 잠김)

# 선택 — AI 요약
GOOGLE_API_KEY = "..."                # https://aistudio.google.com/apikey
GEMINI_MODEL = "gemini-2.5-flash"     # 바꿔도 됨

# 선택 — GitHub 비공개 저장소 백업
GITHUB_TOKEN = "github_pat_..."       # 데이터 저장소에 Contents 쓰기 권한
GITHUB_REPO = "내계정/ct-knowledge-data"
KNOWLEDGE_PATH = "data/knowledge.json"
```

> ⚠️ `GITHUB_REPO`에는 **데이터 전용 비공개 저장소**를 적으세요. 앱 소스가 있는 공개 저장소를 적으면
> 지식 내용이 공개 저장소 커밋으로 올라갑니다.

GitHub 토큰은 Fine-grained personal access token으로 그 비공개 저장소의 **Contents: Read and write**만 주는 것을 권장합니다.

---

## 4. Streamlit Community Cloud에 배포하기

1. 이 저장소를 **Fork**하거나 **Use this template**으로 내 GitHub에 새 저장소를 만듭니다.
   (공개 저장소여도 소스에는 샘플 데이터만 있어야 합니다.)
2. [share.streamlit.io](https://share.streamlit.io) → **Create app** → 저장소·브랜치(`main`)·파일(`app.py`) 선택.
3. **Advanced settings → Secrets**에 위 `secrets.toml` 내용을 붙여넣습니다.
   (여기 넣은 값은 저장소가 아니라 Streamlit Cloud에 암호화되어 보관됩니다.)
4. **Deploy** → 주소가 만들어집니다.

참고:

- Streamlit Cloud에서 로컬 파일 `data/knowledge.json`은 재배포·재시작 시 초기화될 수 있습니다.
  오래 보관하려면 GitHub 비공개 저장소 백업을 설정하세요.
- 앱 주소는 공개이므로 `SECURITY_CODE`를 반드시 설정하고, `APP` 자체를 아무에게나 열어도 되는 내용만 넣으세요.
  접근 자체를 막고 싶다면 Streamlit Cloud의 앱 공개 범위(비공개 앱) 설정이나 별도 로그인 게이트를 쓰세요.

---

## 5. 개인정보·민감정보 주의사항

- ❌ 공개 저장소(그리고 git 이력)에 **환자 정보, 직원 실명, 내선 번호, 교수·의료진 실명, 특정 환자 사례, 병원 내부 일정·불만 기록** 등을 올리지 마세요.
  한 번 커밋되면 이력에 남습니다.
- ✅ 공개 저장소에는 `sample_data/`의 가짜 샘플만 둡니다.
- ✅ 실제 데이터는 비공개 저장소(백업) 또는 로컬 `data/`에만 둡니다.
- ✅ AI 요약은 등록된 자료를 바탕으로 한 참고용입니다. 응급상황·의료 판단은 기관 프로토콜과 담당 의료진을 따르세요.

---

## 6. 원본 앱에서 고친 점

- 종료된 `google-generativeai` 패키지·`gemini-2.0-flash-exp` 모델 → `google-genai` SDK + `gemini-2.5-flash`(secrets로 변경 가능)
- 질문 전체를 부분 문자열로만 찾던 검색 → 단어 토큰별 점수 검색(여러 단어 질문도 검색됨)
- 보안 코드 기본값 하드코딩 제거 → secrets의 `SECURITY_CODE` 필수(없으면 추가·편집 잠김)
- API 키 앞자리 출력 제거
- 저장소 이름 하드코딩 제거 → `GITHUB_REPO` secrets로 지정, 없으면 로컬/샘플로 동작
- 데이터 저장 시 sha를 저장 직전에 다시 읽어 덮어쓰기 위험 축소

### 남은 한계 / TODO

- 동시 편집 잠금은 없습니다(마지막 저장이 이깁니다).
- 검색은 형태소 분석 없는 토큰 매칭입니다. 더 정확한 검색이 필요하면 형태소 분석기나 임베딩 검색을 붙이세요.
- Streamlit Cloud 무료 플랜은 로컬 파일이 영구 저장이 아닙니다 → GitHub 비공개 저장소 백업 권장.

---

## 파일 구조

```
app.py                          Streamlit 앱
knowledge_store.py              검색·저장·GitHub 백업 도우미
requirements.txt
secrets.example.toml            secrets.toml 예시
sample_data/knowledge.sample.json  샘플 지식 데이터
tests/test_knowledge_store.py   기본 테스트
```
