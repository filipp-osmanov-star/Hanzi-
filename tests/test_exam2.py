"""Regression checks for the photographed 14–19 exam and 16–20 course pack."""
from pathlib import Path
import unittest

from server import CourseRepository
from access_store import PACKAGES

ROOT = Path(__file__).resolve().parents[1]

class DecemberExamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = CourseRepository(ROOT / "index.html")

    def payload(self, book=20, blocked=False):
        return self.repo.filtered({"book":book,"hsk":0,"blocked":blocked})

    def test_exact_exam_structure_and_points(self):
        exam = self.payload()["exam2"]
        self.assertEqual(len(exam["questions"]), 66)
        self.assertEqual(len({q["id"] for q in exam["questions"]}), 66)
        self.assertEqual(sum(q["points"] for q in exam["questions"]), 100)
        self.assertEqual(
            [sum(q["points"] for q in exam["questions"] if q["section"] == sec["id"]) for sec in exam["sections"]],
            [10, 10, 30, 15, 10, 10, 15]
        )
        self.assertEqual(sum(q["type"] in ("text","select") for q in exam["questions"]), 40)
        self.assertEqual(sum(q["type"] in ("manual","essay") for q in exam["questions"]), 26)
        # Printed part A uses each item from the given word bank exactly once.
        word_bank = {"律师","阅读","照片","练习","出租车","公园","中药","邮件","正在","教"}
        first_fill = [q for q in exam["questions"] if q["section"] == "fill"][:10]
        self.assertEqual({q["answer"] for q in first_fill}, word_bank)
        self.assertEqual(next(q for q in first_fill if q["id"] == "fill-8")["answer"], "阅读")
        for q in exam["questions"]:
            self.assertTrue(q["prompt"] and q["answer"] and q["explain"])
            if q["type"] == "select":
                self.assertEqual(len(q["options"]),3)

    def test_lesson_16_20_cards_and_examples(self):
        material = self.payload()["curriculum"]
        self.assertEqual(len(material["titles"]),20)
        counts = {n:len([e for e in material["book"] if e["s"]==f"L{n}" and e.get("exCN")]) for n in range(16,21)}
        self.assertEqual(counts,{16:36,17:26,18:27,19:18,20:23})
        self.assertEqual(sum(counts.values()),130)

    def test_protect_new_questions_and_lessons(self):
        self.assertIsNone(self.payload(3)["exam2"])
        self.assertIsNone(self.payload(16)["exam2"])
        self.assertIsNone(self.payload(0,True)["exam2"])
        for n in (3,16):
            p=self.payload(n)
            self.assertFalse(any(int(e["s"][1:])>n for e in p["curriculum"]["book"] if e["s"].startswith("L")))
        self.assertIsNotNone(self.payload(20)["exam2"])
        self.assertEqual(PACKAGES["book16"][1],16)
        self.assertEqual(PACKAGES["book20"][1],20)

    def test_signed_shell_strips_both_exam_banks(self):
        shell = self.repo.shell("test-nonce")
        self.assertIn("const EXAM_DATA=BOOT.exam;",shell)
        self.assertIn("const EXAM2_DATA=BOOT.exam2;",shell)
        self.assertNotIn("december-14-19-photographs-v1",shell)
        self.assertNotIn("review-1-13-v1",shell)

if __name__ == "__main__":
    unittest.main()
