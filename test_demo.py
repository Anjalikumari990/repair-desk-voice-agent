import json
import unittest

from agent import Details, answer, extract
from demo import CASES, GOOD, batch, run


class Demo(unittest.TestCase):
    def test_cases(self):
        expected = [
            ("human", "Invalid"),
            ("human", "No answer"),
            ("unavailable", "away"),
            ("unclear", "uncertain"),
            ("human", "full"),
            ("urgent", "hazard"),
            ("human", "don’t know"),
            ("opt_out", "stop calling"),
        ]
        for c, (action, fragment) in zip(CASES, expected, strict=True):
            with self.subTest(case=c):
                d = run(4, c, [[i, "09-11"] for i in (1, 2, 3)])
                self.assertTrue(d["human"])
                self.assertEqual(d["action"], action)
                self.assertIn(fragment, d["reason"])
                self.assertNotIn("assignment", d)
        self.assertTrue(d["suppressed"])

    def test_roster(self):
        data = batch()
        self.assertEqual(len(data["schedule"]), 8)
        self.assertEqual(len({(t, s) for t, s, i in data["schedule"]}), 8)
        self.assertEqual(
            [d["id"] for d in data["docs"] if d["action"] == "standby"], [11, 12]
        )
        self.assertEqual([d["id"] for d in data["docs"] if d["human"]], [7, 8, 9])
        self.assertEqual(data["docs"][5]["assignment"], [3, "16-18"])

    def test_faq(self):
        self.assertIn("250", answer("What is the inspection fee?"))
        self.assertIsNone(answer("How much will the repair cost?"))
        self.assertIsNone(answer("Can I get a refund?"))

    def test_examples(self):
        with open("samples.jsonl") as f:
            examples = list(map(json.loads, f))
        self.assertEqual(len(examples), 10)
        for e in examples:
            self.assertEqual(
                extract.invoke({"reply": e["input"]}), Details(**e["output"])
            )

    def test_failure(self):
        with self.assertRaises(TimeoutError):
            run(1, ("1", GOOD), [], fail=True)

    def test_guards(self):
        self.assertTrue(run(1, ("1", "जलने की गंध"), [])["human"])
        self.assertTrue(run(1, ("1", "Washer leaking"), [])["human"])
        self.assertTrue(run(1, ("Do not call me again", ""), [])["suppressed"])
        self.assertEqual(run(1, ("1", "Cancel my visit"), [])["action"], "cancel")
