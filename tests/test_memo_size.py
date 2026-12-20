"""메모 크기 제한 · 크기 단축키 · 크기와 위치 초기화 · 화면 밖으로 나가지 않기."""
import support
from support import UiTestCase, app

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PyQt6.QtGui import QKeySequence, QMouseEvent, QShortcut

from ui import ios_menu, memo_geometry
from ui.ios_sections import SectionList

AREA = QRect(0, 0, 1000, 700)


class GeometryTest(support.unittest.TestCase):
    def test_fit_and_unfold(self) -> None:
        self.assertEqual(memo_geometry.fit_size(AREA, 1500, 900), (1000, 700))
        self.assertEqual(memo_geometry.fit_size(AREA, 300, 200), (300, 200))
        x, y, w, h = memo_geometry.unfold_target({'width': 400, 'height': 2000}, (50, 600, 200, 40), AREA)
        self.assertEqual((y, w, h), (0, 400, 700))

    def test_reset_clears_pins_and_rolled_place(self) -> None:
        data = {'width': 9, 'rolled_width': 5, 'rolled_pin': {}, 'unrolled_pin': {}, 'unrolled_return': {}, 'is_rolled_up': True}
        memo_geometry.reset(data, (350, 380), (60, 60))
        self.assertEqual((data['width'], data['unrolled_height'], data['rolled_position_x'], data['position_y']), (350, 380, 60, 60))
        self.assertFalse({'rolled_width', 'rolled_pin', 'unrolled_pin', 'unrolled_return'} & set(data))
        self.assertTrue(data['is_rolled_up'])


class MemoSizeTest(UiTestCase):
    def setUp(self) -> None:
        super().setUp()
        # 정렬 뒤의 저장은 다른 스레드에서 하므로, 임시 폴더를 지우는 때와 겹치지 않게 바로 저장합니다.
        saver = support.mock.patch.object(self.ui, "_async_save_memos", lambda ws: [self.sm.save_memo_locally(w.memo_data) for w in ws])
        saver.start()
        self.addCleanup(saver.stop)

    def area(self) -> QRect:
        return app.primaryScreen().availableGeometry()

    def assertInside(self, w) -> None:
        self.assertTrue(self.area().contains(w.geometry()), (w.geometry(), self.area()))

    def drag(self, grip, dx: int, dy: int) -> None:
        start = QPointF(grip.mapToGlobal(QPoint(3, 3)))
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        for kind, spot, button, held in ((QEvent.Type.MouseButtonPress, start, left, left),
                                         (QEvent.Type.MouseMove, start + QPointF(dx, dy), none, left),
                                         (QEvent.Type.MouseButtonRelease, start + QPointF(dx, dy), left, none)):
            app.sendEvent(grip, QMouseEvent(kind, QPointF(3, 3), spot, button, held, Qt.KeyboardModifier.NoModifier))

    def test_saved_size_larger_than_screen_is_limited(self) -> None:
        m = self.disk("memo-0000")
        m.update(width=5000, height=5000, position_x=100, position_y=100)
        self.ui.create_new_memo(m, show_on_create=True)
        w = self.ui.memo_windows["memo-0000"]
        self.assertInside(w)
        self.assertEqual(w.size(), self.area().size())

    def test_grip_stops_at_work_area(self) -> None:
        w = self.open_window("memo-0000")
        w.setGeometry(100, 100, 400, 300)
        self.drag(w.grip, 50, 60)
        self.assertEqual(w.geometry(), QRect(100, 100, 450, 360))
        self.drag(w.grip, 5000, 5000)
        self.assertInside(w)
        self.assertEqual((w.x(), w.y()), (100, 100))
        self.assertEqual(w.geometry().bottomRight(), self.area().bottomRight())
        self.assertTrue(w._wheel_save_timer.isActive())

    def test_rolled_edge_changes_width_only(self) -> None:
        w = self.open_window("memo-0000")
        w.toggle_rollup()
        w.move(10, 10)
        width, height = w.width(), w.height()
        self.drag(w.rolled_edge, 30, 90)
        self.assertEqual((w.width(), w.height()), (width + 30, height))

    def test_shortcut_sizes(self) -> None:
        w = self.open_window("memo-0000")
        w.setGeometry(100, 100, 400, 300)
        keys = {s.key().toString(): s for s in w.findChildren(QShortcut) if s.isEnabled()}
        keys[QKeySequence("Alt+=").toString()].activated.emit()
        self.assertEqual(w.geometry(), QRect(100, 100, 440, 340))
        self.assertEqual((w.memo_data['width'], w.memo_data['height']), (440, 340))
        keys[QKeySequence("Alt+-").toString()].activated.emit()
        self.assertEqual((w.width(), w.height()), (400, 300))
        for _ in range(60):
            w.resize_by(w.SIZE_STEP)
        self.assertEqual(w.size(), self.area().size())
        self.assertInside(w)
        for _ in range(60):
            w.resize_by(-w.SIZE_STEP)
        self.assertEqual((w.width(), w.height()), w.smallest_size())
        keys[QKeySequence("Alt+0").toString()].activated.emit()
        self.assertEqual((w.width(), w.height()), self.ui.default_memo_size(False))

    def test_shortcut_on_rolled_memo_keeps_height(self) -> None:
        w = self.open_window("memo-0000")
        w.toggle_rollup()
        w.move(10, 10)
        width, height = w.width(), w.height()
        w.resize_by(40)
        self.assertEqual((w.width(), w.height(), w.memo_data['rolled_width']), (width + 40, height, width + 40))

    def test_locked_compact_memo_is_left_alone(self) -> None:
        w = self.open_window("memo-0000")
        before = w.geometry()
        w.memo_data['_locked'] = True
        w.resize_by(40)
        w.reset_size()
        self.assertEqual(w.geometry(), before)

    def test_smallest_size_keeps_every_button_apart(self) -> None:
        for style in ("ios", "ios_mono", "neo", "modern"):
            self.sm.settings["ui_style"] = style
            for code in (False, True):
                memo_id = f"small-{style}-{code}"
                self.ui.create_new_memo({"id": memo_id, "title": "t", "content": "x", "is_code_memo": code, "width": 200, "height": 150,
                                         "folder": "아주 긴 폴더 이름입니다", "updated_at": "2026-01-01T00:00:00"}, show_on_create=True)
                w = self.ui.memo_windows[memo_id]
                self.assertEqual((w.width(), w.height()), w.smallest_size(), memo_id)      # 작게 저장된 메모도 키워서 엶
                self.drag(w.grip, -900, -900)
                app.processEvents()
                self.assertEqual((w.width(), w.height()), w.smallest_size(), memo_id)
                for row in (w.title_row, w.fmt_bar):
                    shown = [row.itemAt(i).widget() for i in range(row.count())]
                    boxes = [QRect(b.mapTo(w, QPoint(0, 0)), b.size()) for b in shown if b is not None and b.isVisible()]
                    for i, box in enumerate(boxes):
                        self.assertTrue(w.rect().contains(box), (memo_id, box))
                        self.assertFalse(any(box.intersects(other) for other in boxes[i + 1:]), (memo_id, box))
                self.ui.close_memo_window_by_id(memo_id)

    def test_folding_is_not_held_by_smallest_size(self) -> None:
        w = self.open_window("memo-0000")
        w.toggle_rollup()
        self.assertLess(w.height(), 60)
        w.toggle_rollup()
        self.assertEqual((w.minimumWidth(), w.minimumHeight()), w.smallest_size())

    def test_reset_open_memo(self) -> None:
        w = self.open_window("memo-0000")
        w.setGeometry(300, 250, 420, 430)
        w.pin_position()
        self.ui.reset_memo_place("memo-0000")
        self.assertEqual((w.width(), w.height()), self.ui.default_memo_size(False))
        self.assertLess(w.x(), 300)
        saved = self.disk("memo-0000")
        self.assertNotIn('unrolled_pin', saved)
        self.assertEqual((saved['position_x'], saved['width']), (w.x(), w.width()))

    def test_reset_rolled_open_memo(self) -> None:
        w = self.open_window("memo-0000")
        w.toggle_rollup()
        w.setGeometry(300, 600, 500, w.height())
        self.ui.reset_memo_place("memo-0000")
        self.assertTrue(w._is_rolled_up)
        self.assertEqual((w.x(), w.y(), w.width()), (60, 60, self.ui.default_memo_size(False)[0]))

    def test_reset_closed_memo_keeps_content_and_stays_closed(self) -> None:
        m = self.disk("memo-0001")
        m.update(position_x=-9000, position_y=9000, width=900, height=900)
        self.sm.save_memo_locally(m)
        self.ui.reset_memo_place("memo-0001")
        saved = self.disk("memo-0001")
        self.assertEqual((saved['position_x'], saved['width'], saved['content'], saved['updated_at']),
                         (60, 350, m['content'], m['updated_at']))
        self.assertNotIn("memo-0001", self.ui.memo_windows)

    def test_reset_is_in_both_explorer_menus(self) -> None:
        for style in ("neo", "ios"):
            self.sm.settings["ui_style"] = style
            ex = self.explorer()
            ex.apply_explorer_arrangement()
            asked = []
            with support.mock.patch.object(self.ui, "reset_memo_place", asked.append), \
                    support.mock.patch.object(support.uim.QMenu, "exec",
                                              lambda menu, *a: [x.trigger() for x in menu.actions() if x.text() == "크기와 위치 초기화"]):
                if style == "neo":
                    row = self.row_of(ex, "memo-0000")
                    ex.show_table_context_menu(ex.table.visualItemRect(ex.table.item(row, 2)).center())
                else:
                    ex.ios_view._memo_menu(self.disk("memo-0000")).exec()
            self.assertEqual(asked, ["memo-0000"], style)
        self.assertEqual(ios_menu.icon_name("크기와 위치 초기화"), "restore")

    def test_arrange_never_leaves_screen(self) -> None:
        for i in range(12):
            self.sm.save_memo_locally({"id": f"many-{i:04}", "title": f"m{i}", "content": "x", "width": 300, "height": 300,
                                       "updated_at": "2026-01-01T00:00:00", "is_visible": False, "is_code_memo": i % 3 == 0})
            self.open_window(f"many-{i:04}")
        self.ui.arrange_memos()
        spots = set()
        for w in self.ui.memo_windows.values():
            self.assertInside(w)
            spots.add((w.x(), w.y()))
        self.assertGreater(len(spots), 4)                  # 한자리에 모두 포개지지 않음

    def test_memo_shown_again_comes_back_on_screen(self) -> None:
        w = self.open_window("memo-0000")
        self.ui.toggle_all()
        self.assertFalse(w.isVisible())
        w.move(5000, 5000)
        self.ui.toggle_all()
        self.assertTrue(w.isVisible())
        self.assertInside(w)

    def test_screen_change_brings_memos_inside(self) -> None:
        w = self.open_window("memo-0000")
        w.move(5000, 5000)
        app.primaryScreen().availableGeometryChanged.emit(self.area())
        self.assertTrue(self.ui._screen_timer.isActive())
        self.ui._screen_timer.stop()
        self.ui.bring_memos_inside()
        self.assertInside(w)


class SectionWidthTest(support.unittest.TestCase):
    def test_rows_follow_list_width(self) -> None:
        self.assertEqual(SectionList(lambda *_: None).resizeMode(), SectionList.ResizeMode.Adjust)


if __name__ == "__main__":
    support.unittest.main()
