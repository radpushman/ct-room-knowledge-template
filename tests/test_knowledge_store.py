"""knowledge_store.py 기본 동작 테스트 (stdlib unittest).

실행: 저장소 루트에서 `python -m unittest discover -s tests -v`
"""

import base64
import json
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import knowledge_store as ks  # noqa: E402


class KnowledgeStoreTest(unittest.TestCase):
    def setUp(self):
        self.sample = ks.read_json_file(os.path.join(ROOT, ks.SAMPLE_PATH))
        self.assertIsNotNone(self.sample, "샘플 데이터를 읽지 못했습니다")

    def test_sample_data_has_documents(self):
        self.assertGreaterEqual(len(self.sample["documents"]), 3)
        for doc in self.sample["documents"].values():
            self.assertTrue(doc["title"])
            self.assertTrue(doc["content"])

    def test_multi_word_question_finds_document(self):
        results = ks.search_documents(self.sample, "조영제 부작용 대응 방법")
        self.assertTrue(results, "여러 단어 질문으로 검색되지 않았습니다")
        self.assertEqual(results[0]["title"], "조영제 부작용 대응")

    def test_search_returns_empty_for_unrelated_query(self):
        self.assertEqual(ks.search_documents(self.sample, "zzzz없는단어"), [])

    def test_add_update_delete(self):
        db = ks.empty_db()
        db, doc_id = ks.add_document(db, "테스트 문서", "내용입니다", "프로토콜", "태그1, 태그2")
        self.assertIn(doc_id, db["documents"])
        self.assertEqual(ks.search_documents(db, "테스트")[0]["id"], doc_id)

        db = ks.update_document(db, doc_id, "수정된 문서", "새 내용", "안전수칙", "태그3")
        self.assertEqual(db["documents"][doc_id]["title"], "수정된 문서")
        self.assertEqual(db["documents"][doc_id]["category"], "안전수칙")
        self.assertIn("updated_at", db["documents"][doc_id])

        db = ks.delete_document(db, doc_id)
        self.assertNotIn(doc_id, db["documents"])

    def test_normalize_accepts_original_backup_format(self):
        original_style = {
            "backup_time": "2025-01-01T00:00:00",
            "total_documents": 1,
            "knowledge_db": {
                "documents": {
                    "abc": {
                        "id": "abc",
                        "title": "제목",
                        "content": "내용",
                        "category": "기타",
                        "tags": "태그",
                        "created_at": "2025-01-01T00:00:00",
                    }
                },
                "last_updated": "2025-01-01T00:00:00",
            },
        }
        normalized = ks.normalize_db(original_style)
        self.assertIn("abc", normalized["documents"])
        self.assertEqual(normalized["documents"]["abc"]["title"], "제목")

    def test_local_save_roundtrip(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "nested", "knowledge.json")
            db = self.sample
            ok, msg = ks.save_db_local(db, path)
            self.assertTrue(ok, msg)
            loaded = ks.read_json_file(path)
            self.assertEqual(set(loaded["documents"]), set(db["documents"]))

    def test_github_put_reads_fresh_sha(self):
        get_resp = mock.Mock(status_code=200)
        get_resp.json.return_value = {
            "content": base64.b64encode(b"{}").decode("ascii"),
            "sha": "abc123",
        }
        put_resp = mock.Mock(status_code=200)
        with mock.patch("knowledge_store.requests.get", return_value=get_resp), mock.patch(
            "knowledge_store.requests.put", return_value=put_resp
        ) as put_mock:
            ok, msg = ks.github_put_file("test-token", "me/my-data", "data/knowledge.json", "{}", "msg")
        self.assertTrue(ok, msg)
        body = put_mock.call_args.kwargs["json"]
        self.assertEqual(body["sha"], "abc123")
        self.assertIn("Authorization", put_mock.call_args.kwargs["headers"])


if __name__ == "__main__":
    unittest.main()
