"""SQLite transactional, permission, and learning-content integrity checks."""
import concurrent.futures
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from access_store import AccessStore
from server import CourseRepository

ROOT = Path(__file__).resolve().parents[1]
USER = 997001
ADMIN = 998002

class DatabaseIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "nested" / "access.sqlite3"
        self.store = AccessStore(self.path)
        self.store.register({"id":USER,"first_name":"Тест 用户","username":"tester","language_code":"ru"})

    def tearDown(self):
        self.temp.cleanup()

    def test_sqlite_integrity_wal_and_persistent_permissions(self):
        self.store.mutate(ADMIN,USER,"grant","book20")
        self.store.mutate(ADMIN,USER,"grant","hsk2")
        with sqlite3.connect(self.path) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0],"wal")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
            self.assertTrue({"users","grants","requests","audit","updates","meta"}.issubset({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}))
        reopened=AccessStore(self.path)
        self.assertEqual(reopened.user(USER)["name"],"Тест 用户")
        self.assertEqual(reopened.permissions(USER)["book"],20)
        self.assertEqual(reopened.permissions(USER)["hsk"],2)
        reopened.mutate(ADMIN,USER,"revoke","book20")
        self.assertEqual(AccessStore(self.path).permissions(USER)["book"],3)

    def test_block_and_expiry_do_not_leak_paid_lessons(self):
        repository=CourseRepository(ROOT / "index.html")
        self.store.mutate(ADMIN,USER,"grant","book20",expires=2000)
        self.assertEqual(self.store.permissions(USER,now=1999)["book"],20)
        self.assertEqual(self.store.permissions(USER,now=2000)["book"],3)
        self.store.mutate(ADMIN,USER,"grant","all")
        full=repository.filtered(self.store.permissions(USER))
        self.assertEqual(len([v for v in full["curriculum"]["book"] if v["s"]=="L20" and v.get("exCN")]),23)
        self.assertIsNotNone(full["exam2"])
        self.store.mutate(ADMIN,USER,"block")
        blocked=repository.filtered(self.store.permissions(USER))
        self.assertIsNone(blocked["exam2"])
        self.assertFalse(blocked["curriculum"]["book"])
        self.store.mutate(ADMIN,USER,"unblock")
        self.assertEqual(self.store.permissions(USER)["book"],20)

    def test_simultaneous_access_requests_are_idempotent(self):
        workers=10
        barrier=threading.Barrier(workers)
        def request(_):
            barrier.wait(timeout=10)
            return self.store.request(USER,"book20",now=12345678)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            responses=list(pool.map(request,range(workers)))
        self.assertEqual(responses.count(True),1,"A pending request must be created exactly once")
        self.assertEqual(responses.count(False),workers-1)
        self.assertEqual(len(self.store.pending()),1)

    def test_learning_words_and_exam_bank_are_consistent(self):
        photo=json.loads((ROOT/"data/hanyu_16_20_user_photos.json").read_text(encoding="utf-8"))
        exam=json.loads((ROOT/"data/exam_14_19_training.json").read_text(encoding="utf-8"))
        words=photo["items"]
        self.assertEqual(len(words),130)
        self.assertEqual(len({(q["s"],q["h"]) for q in words}),130)
        self.assertTrue(all(q["p"] and q["r"] and q["exCN"] and q["exRU"] for q in words))
        self.assertEqual({n:len([q for q in words if q["s"]==f"L{n}"]) for n in range(16,21)},{16:36,17:26,18:27,19:18,20:23})
        self.assertEqual(len(exam["questions"]),66)
        self.assertEqual(sum(q["points"] for q in exam["questions"]),100)
        self.assertTrue(all(q["answer"] and q["explain"] for q in exam["questions"]))
        self.assertEqual(len({q["id"] for q in exam["questions"]}),66)
        for q in exam["questions"]:
            if q["type"]=="select":
                self.assertEqual(len(q["options"]),3)
                self.assertEqual(len({option[0] for option in q["options"]}),3)
                self.assertIn(q["answer"],{option[0] for option in q["options"]})
        from_header={q["answer"] for q in exam["questions"] if q["section"]=="fill" and int(q["id"].split("-")[1])<=10}
        self.assertEqual(from_header,{"律师","阅读","照片","练习","出租车","公园","中药","邮件","正在","教"})

if __name__=="__main__":
    unittest.main()
