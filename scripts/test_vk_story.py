import unittest
from vk_story import story_ref, upload_result


class T(unittest.TestCase):
    def test_upload_result_extracted(self):
        self.assertEqual(upload_result({"response": {"upload_result": "abc"}}), "abc")

    def test_upload_error_raises(self):
        with self.assertRaises(RuntimeError):
            upload_result({"error": {"error_code": 1, "error_msg": "bad"}})

    def test_story_ref_from_save(self):
        r = {"response": {"count": 1, "items": [{"id": 456, "owner_id": -243160091}]}}
        self.assertEqual(story_ref(r), (-243160091, 456))

    def test_save_error_raises(self):
        with self.assertRaises(RuntimeError):
            story_ref({"error": {"error_code": 15, "error_msg": "Access denied"}})


if __name__ == "__main__":
    unittest.main()
