import unittest
from sentinel.engine import plan,run_evals
class TestSentinel(unittest.TestCase):
    def test_evaluation_suite(self):
        for case in run_evals()["cases"]:
            with self.subTest(case=case["name"]): self.assertTrue(case["pass"],case["detail"])
    def test_bad_scenario(self):
        with self.assertRaises(ValueError): plan("invalid")
    def test_bad_rate(self):
        with self.assertRaises(ValueError): plan(apy=25)
    def test_bad_buffer(self):
        with self.assertRaises(ValueError): plan(buffer=-1)
if __name__=="__main__": unittest.main()
