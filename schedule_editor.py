"""Provides a Schedule Editor class"""
import json
import sys
from PySide6.QtGui import QCloseEvent  # pylint: disable=no-name-in-module
from PySide6.QtWidgets import QApplication, QWidget, QInputDialog, QMessageBox, QListWidget
from ui.ui_schedule_editor import Ui_ScheduleEdit
from database_manager import DatabaseManager


class ScheduleEdit(Ui_ScheduleEdit, QWidget):
    """Creates Schedule Edit Window"""

    def __init__(self, user_id, on_save=None):
        super().__init__()

        self.setupUi(self)
        self.user_id = int(user_id)
        self.on_save = on_save
        self.db = DatabaseManager()
        self._saved = False

        self.schedule = {}
        self.lessons = [0, 0, 0, 0, 0, 0]
        self.lesson_timings = []

        self.addLEssonBtn.clicked.connect(self.add_lesson)
        self.pushButton.clicked.connect(self.exit)
        self.deleteLesson.clicked.connect(self.delete_last_lesson)
        self.editLesson.clicked.connect(self.edit_lesson)

        self.schedule = json.loads(self.db.get_schedule(self.user_id))
        self.draw_lessons()
        self.count_lessons()

    def get_lesson_info(self) -> tuple[str, str] | None:
        """Opens two dialogs and returns lesson name and validated 4-digit cabinet number."""
        lesson_name, result = QInputDialog.getText(
            self,
            "Добавление урока",
            "Введите название урока:"
        )
        if not result or not lesson_name.strip():
            return None

        cab, result_2 = QInputDialog.getInt(
            self,
            "Добавление урока",
            "Введите номер кабинета (1001–1999 для 1 эт., 2001–2999 для 2 эт., 3001–3999 для 3 эт.):",
            1001, 1001, 3999
        )
        if result_2:
            return lesson_name.strip(), str(cab)
        return None

    def count_lessons(self) -> None:
        """Count lessons"""
        day_map = {'Mn': 0, 'Tu': 1, 'Wd': 2, 'Th': 3, 'Fr': 4, 'St': 5}
        for key, idx in day_map.items():
            self.lessons[idx] = len(self.schedule.get(key, []))

    def count_lesson_times(self):
        """Calculates lesson start and lesson end time"""
        self.lesson_timings.clear()
        time = self.timeEdit_6.dateTime().time()
        long_break_after = {
            1: self.checkBox.isChecked(),
            2: self.checkBox_2.isChecked(),
            3: self.checkBox_3.isChecked(),
            4: self.checkBox_4.isChecked(),
            5: self.checkBox_5.isChecked(),
            6: self.checkBox_6.isChecked(),
        }

        for lesson_idx in range(9):
            start_str = time.toString("HH:mm")
            time = time.addSecs(self.lessonDur_6.value() * 60)
            end_str = time.toString("HH:mm")
            self.lesson_timings.append([start_str, end_str])

            if long_break_after.get(lesson_idx, False):
                time = time.addSecs(self.longBreakDur_6.value() * 60)
            else:
                time = time.addSecs(self.breakDur_6.value() * 60)

        self.breakDur_6.setDisabled(True)
        self.longBreakDur_6.setDisabled(True)
        self.lessonDur_6.setDisabled(True)
        self.timeEdit_6.setDisabled(True)
        for cb in (self.checkBox, self.checkBox_2, self.checkBox_3,
                   self.checkBox_4, self.checkBox_5, self.checkBox_6):
            cb.setDisabled(True)

    def draw_lessons(self):
        """Shows added lessons"""
        mapping = [
            (self.mn_lw, 'Mn'), (self.tu_lw, 'Tu'), (self.wd_lw, 'Wd'),
            (self.th_lw, 'Th'), (self.fr_lw, 'Fr'), (self.st_lw, 'St')
        ]
        for widget, key in mapping:
            widget.clear()
            widget.addItems(
                [f'{i[0]} в каб. {i[1]} ({i[2]} - {i[3]})' for i in self.schedule.get(key, [])]
            )

    def delete_last_lesson(self):
        """Deletes last lesson in selected day of week"""
        day_map = {'Mn': 0, 'Tu': 1, 'Wd': 2, 'Th': 3, 'Fr': 4, 'St': 5}
        key = self.tabWidget.currentWidget().objectName()
        day = day_map.get(key, 0)

        if self.lessons[day] == 0:
            return

        self.schedule[key] = self.schedule.get(key, [])[:-1]
        self.count_lessons()
        self.draw_lessons()

    def edit_lesson(self):
        """Edits selected lesson"""
        lw: QListWidget = self.tabWidget.currentWidget().findChild(QListWidget)
        if lw is None or len(lw.selectedItems()) == 0:
            return

        if (o := self.get_lesson_info()) is None:
            return
        lesson_name, cab = o

        key = self.tabWidget.currentWidget().objectName()
        lesson = lw.selectedIndexes()[0].row()
        time = self.schedule.get(key, [])[lesson][-2:]

        self.schedule[key][lesson] = [lesson_name, str(cab), *time]
        self.draw_lessons()

    def add_lesson(self):
        """Adds new lesson to the schedule"""
        cur_day = self.tabWidget.currentWidget()
        key = cur_day.objectName()
        self.count_lesson_times()

        if (o := self.get_lesson_info()) is not None:
            lesson_name, cab = o
            day_map = {'Mn': 0, 'Tu': 1, 'Wd': 2, 'Th': 3, 'Fr': 4, 'St': 5}
            day = day_map.get(key, 0)

            if self.lessons[day] >= 9:
                QMessageBox.critical(self, 'Ошибка', 'Нельзя добавить более 9-ти уроков в один день!')
                return

            self.schedule[key] = self.schedule.get(key, []) + [
                [lesson_name, str(cab), *self.lesson_timings[self.lessons[day]]]
            ]
            self.lessons[day] += 1
            self.draw_lessons()

    def exit(self):
        """Saves schedule and closes editor window"""
        if not self._saved:
            self._saved = True
            self.db.set_schedule(self.user_id, json.dumps(self.schedule, ensure_ascii=False))
            self.db.close_connection()
            if callable(self.on_save):
                self.on_save()
        self.close()

    def closeEvent(self, event: QCloseEvent) -> None:  # pylint: disable=invalid-name
        """Overrides closeEvent"""
        if self._saved:
            event.accept()
            return

        reply = QMessageBox.question(
            self,
            'Подтверждение',
            'Вы хотите сохранить изменения перед выходом?',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._saved = True
            self.db.set_schedule(self.user_id, json.dumps(self.schedule, ensure_ascii=False))
            self.db.close_connection()
            if callable(self.on_save):
                self.on_save()
            event.accept()
        elif reply == QMessageBox.StandardButton.No:
            self._saved = True
            self.db.close_connection()
            event.accept()
        else:
            event.ignore()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    se = ScheduleEdit(1)
    se.show()
    sys.exit(app.exec())
