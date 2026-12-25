import unittest

from analysis_engine import analyze, extract


DIMENSIONS = {"交互设计": ["触控", "按键", "nfc"], "机械结构": ["铰链", "转轴"]}


class AnalysisTests(unittest.TestCase):
    def test_baseline_and_no_change(self):
        text = "双击按键。\n铰链为钢材。"
        self.assertEqual(analyze(None, text, DIMENSIONS), [])
        self.assertEqual(analyze(text, text, DIMENSIONS), [])

    def test_whitespace_order_and_duplicates(self):
        old = "双击按键。铰链阻尼 0.35 N·m。\n双击按键。"
        new = "铰链阻尼0.35  N·m。\r\n双 击按键。"
        self.assertEqual(analyze(old, new, DIMENSIONS), [])
        self.assertEqual(analyze("双击\n按键。", "双击按键。", DIMENSIONS), [])

    def test_diff_preserves_changed_evidence_in_dimension_order(self):
        old = "新品介绍。铰链阻尼 0.35 N·m。\n双击按键。触控关闭。"
        new = "铰链阻尼 0.50 N·m。新品介绍。\n长按按键。触控开启。"
        self.assertEqual(analyze(old, new, DIMENSIONS), [
            {"dimension": "交互设计", "before": "双击按键。\n触控关闭。",
             "after": "长按按键。\n触控开启。"},
            {"dimension": "机械结构", "before": "铰链阻尼 0.35 N·m。",
             "after": "铰链阻尼 0.50 N·m。"},
        ])

    def test_shared_evidence_and_uncategorized(self):
        text = "新增黑色。转轴集成 NFC 触控。"
        self.assertEqual(analyze("", text, DIMENSIONS), [
            {"dimension": "交互设计", "before": "", "after": "转轴集成 NFC 触控。"},
            {"dimension": "机械结构", "before": "", "after": "转轴集成 NFC 触控。"},
            {"dimension": "其他变化", "before": "", "after": "新增黑色。"},
        ])
        self.assertEqual(extract(text, DIMENSIONS),
                         {"交互设计": "转轴集成 NFC 触控。", "机械结构": "转轴集成 NFC 触控。"})

    def test_removals_do_not_invent_replacements(self):
        self.assertEqual(analyze("新增黑色。双击按键。", "新增黑色。", DIMENSIONS),
                         [{"dimension": "交互设计", "before": "双击按键。", "after": ""}])

    def test_extract_uses_literal_case_insensitive_keywords(self):
        text = "NFC 轻触配对。NFC 轻触配对。材质铝。"
        self.assertEqual(extract(text, DIMENSIONS), {"交互设计": "NFC 轻触配对。", "机械结构": ""})
        self.assertEqual(extract(text, {"材质": ["  ", ".", ".*"]}), {"材质": ""})

    def test_long_paragraph_centers_change_and_matrix_keyword(self):
        prefix, suffix = "产品" * 800 + "铰 链" + "规格" * 800, "说明" * 800
        old, new = prefix + "90°" + suffix, prefix + "120°" + suffix
        change, = analyze(old, new, DIMENSIONS)
        self.assertIn("90°", change["before"])
        self.assertIn("120°", change["after"])
        self.assertLessEqual(len(change["before"]), 180)
        self.assertLessEqual(len(change["after"]), 180)
        self.assertIn("铰 链", extract(new, DIMENSIONS)["机械结构"])

    def test_many_changes_are_bounded_and_grouped(self):
        old = "\n".join(f"按键位置 {i}" for i in range(4000))
        new = "\n".join(f"按键位置 {i}" for i in reversed(range(4000)))
        self.assertEqual(analyze(old, new, DIMENSIONS), [])
        change, = analyze(old, "按键位置 0", DIMENSIONS)
        self.assertTrue(change["before"].startswith("按键位置 1\n"))
        self.assertTrue(change["before"].endswith("…"))
        self.assertEqual(change["after"], "")


if __name__ == "__main__":
    unittest.main()
