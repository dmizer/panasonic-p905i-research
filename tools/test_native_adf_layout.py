import unittest

from native_adf_layout import PREFIX_SIZE, build, inspect


class NativeAdfLayoutTests(unittest.TestCase):
    def test_build_inspect_round_trip(self):
        jam = b"AppName = Example\r\n"
        data = build(jam, 1, "http://example.invalid/app.jam",
                     "http://example.invalid/app.jar")
        result = inspect(data)
        self.assertEqual(data[PREFIX_SIZE:], jam)
        self.assertTrue(result["embedded_length_matches"])
        self.assertEqual(result["aptype_le"], 1)

    def test_rejects_oversize_url(self):
        with self.assertRaises(ValueError):
            build(b"x", 1, "a" * 0x304, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
