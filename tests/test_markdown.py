"""마크다운 보기: 원문 다듬기, 메모 창의 MD 버튼."""
import unittest

# support 를 먼저 가져와야 합니다. (offscreen 설정과 프로젝트 경로)
import support
from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QTextBlockFormat
from utils.markdown_text import to_markdown_source


class MarkdownSourceTest(unittest.TestCase):
    def test_memo_habits_become_markdown(self) -> None:
        self.assertEqual(to_markdown_source("☐ 하나\n  ☑ 둘\n• 셋"), "- [ ] 하나  \n  - [x] 둘  \n- 셋  ")

    def test_code_block_is_untouched(self) -> None:
        text = "```\n☐ 그대로\n---\n```"
        self.assertEqual(to_markdown_source(text), text)

    def test_rule_and_table_right_after_text_are_split_off(self) -> None:
        self.assertEqual(to_markdown_source("글\n---"), "글  \n\n---  ")
        self.assertEqual(to_markdown_source("글\n|a|b|\n|-|-|\n|1|2|"), "글  \n\n|a|b|  \n|-|-|  \n|1|2|  ")


class MarkdownViewTest(support.UiTestCase):
    TEXT = "# 제목\n#태그 줄\n둘째 줄\n☑ 끝낸 일\n<b>그대로</b>"

    def window(self, **data):
        w = self.open_window("memo-0000")
        w.memo_data.update(content=self.TEXT, **data)
        w.apply_data()
        return w

    def blocks(self, w) -> list:
        doc = w.md_view.document()
        return [doc.findBlockByNumber(i) for i in range(doc.blockCount())]

    def test_button_shows_markdown_and_goes_back(self) -> None:
        w = self.window()
        w.btn_md.click()
        self.assertTrue(w.md_view.isVisible())
        self.assertFalse(w.fmt_widget.isVisible())
        blocks = self.blocks(w)
        self.assertEqual([b.text() for b in blocks], ["제목", "#태그 줄", "둘째 줄", "끝낸 일", "<b>그대로</b>"])
        self.assertEqual([b.blockFormat().headingLevel() for b in blocks[:2]], [1, 0])
        self.assertEqual(blocks[3].blockFormat().marker(), QTextBlockFormat.MarkerType.Checked)
        w.btn_md.click()
        self.assertFalse(w.md_view.isVisible())
        self.assertTrue(w.fmt_widget.isVisible())

    def test_viewing_does_not_change_the_memo(self) -> None:
        w = self.window()
        w.btn_md.click()
        w.apply_look()
        w.btn_md.click()
        self.assertEqual(w.current_content(), self.TEXT)
        self.assertFalse(w.text_edit.document().isModified())
        self.assertFalse(w._auto_save_timer.isActive())

    def test_view_follows_the_memo_and_its_size(self) -> None:
        w = self.window()
        w.btn_md.click()
        w.memo_data["content"] = "## 새 내용"
        w.apply_data()
        self.assertEqual(self.blocks(w)[0].text(), "새 내용")
        w.resize(500, 600)
        support.app.processEvents()
        self.assertEqual(w.md_view.size(), w.text_edit.size())

    def test_toolbar_formatting_is_kept(self) -> None:
        w = self.window()
        w.text_edit.setHtml("<p>앞 <b>굵게</b> 뒤</p><ol><li>첫째</li><li>둘째</li></ol>")
        self.assertEqual(w.markdown_source(), "앞 **굵게** 뒤  \n1. 첫째  \n2. 둘째  ")

    def test_search_returns_to_editing(self) -> None:
        w = self.window()
        w.btn_md.click()
        w.show_search_only()
        self.assertFalse(w.is_markdown_view())

    def test_hidden_when_folded_or_not_markdown(self) -> None:
        w = self.window()
        self.assertTrue(w.btn_md.isVisibleTo(w))
        w.toggle_rollup()
        self.assertFalse(w.btn_md.isVisibleTo(w))
        w.toggle_rollup()
        self.assertTrue(w.btn_md.isVisibleTo(w))
        w.memo_data.update(is_code_memo=True, code_lang="JSON")
        w.apply_data()
        self.assertFalse(w.btn_md.isVisibleTo(w))
        w.code_lang_box.setCurrentText("Markdown")
        self.assertTrue(w.btn_md.isVisibleTo(w))

    def test_locking_wipes_the_view(self) -> None:
        w = self.window()
        self.answers = ["pw", "pw"]
        w.set_memo_password()
        w.btn_md.click()
        self.assertIn("제목", w.md_view.toPlainText())
        w.lock_now()
        self.assertFalse(w.md_view.isVisible() or w.btn_md.isVisibleTo(w))
        self.assertEqual(w.md_view.toPlainText(), "")

    def test_local_files_are_not_read(self) -> None:
        w = self.window()
        self.assertIsNone(w.md_view.loadResource(2, QUrl("file:///C:/secret.png")))


if __name__ == "__main__":
    unittest.main()
