import tempfile
import unittest
from pathlib import Path

from bot import SkillStore


class TestSkillStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "skills.json"
        self.store = SkillStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_list(self):
        self.assertTrue(self.store.add(1, "Python"))
        self.assertTrue(self.store.add(1, "Docker"))
        self.assertEqual(self.store.list(1), ["Python", "Docker"])

    def test_add_duplicate(self):
        self.assertTrue(self.store.add(1, "Python"))
        self.assertFalse(self.store.add(1, "Python"))
        self.assertEqual(self.store.list(1), ["Python"])

    def test_remove(self):
        self.store.add(1, "Python")
        self.assertTrue(self.store.remove(1, "Python"))
        self.assertEqual(self.store.list(1), [])

    def test_remove_missing(self):
        self.assertFalse(self.store.remove(1, "Nope"))

    def test_users_are_isolated(self):
        self.store.add(1, "Python")
        self.store.add(2, "Go")
        self.assertEqual(self.store.list(1), ["Python"])
        self.assertEqual(self.store.list(2), ["Go"])

    def test_persistence(self):
        self.store.add(1, "Python")
        # Reload from disk
        store2 = SkillStore(self.path)
        self.assertEqual(store2.list(1), ["Python"])


if __name__ == "__main__":
    unittest.main()