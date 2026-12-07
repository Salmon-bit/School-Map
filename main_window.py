"""Creates Main Window Class"""
import json
import os
import sys
import webbrowser
from PySide6.QtCore import QSize, QTimer  # pylint: disable=no-name-in-module
from PySide6.QtWidgets import (
    QMainWindow, QApplication, QWidget, QMessageBox, QPushButton,
    QInputDialog, QLabel, QComboBox
)
from PySide6.QtGui import QAction  # pylint: disable=no-name-in-module
import web
from ui.ui_main_window import Ui_MainWindow
from ui.ui_list_widget import ListWidget
from database_manager import DatabaseManager
from school_draw import Drawer, get_active_lesson
from schedule_editor import ScheduleEdit


class MainWindow(QMainWindow, Ui_MainWindow):  # pylint:disable=too-many-instance-attributes
    """Main Window class. The main window of the program."""

    def __init__(self,  # pylint: disable=too-many-statements
                 username: str = "",
                 email: str = "",
                 parent: QWidget | None = None,
                 app: QApplication | None = None):  # pylint: disable=redefined-outer-name
        super().__init__()

        self.sf = None
        self.ss = None
        self.cr = None
        self.ui = None
        self.se = None
        self.cs = None
        self.cb = None

        self.dm = DatabaseManager()
        self.parent = parent
        self.username = username
        self.email = email
        self.school = self.dm.get_school_by_username(self.username)

        self.setupUi(self)
        self.setMaximumSize(QSize(800, 600))
        self.setMinimumSize(QSize(800, 600))

        self.drawers: dict[int, Drawer] = {}

        old_geom = self.school_view_floor_1.geometry()
        self.school_view_floor_1.deleteLater()
        self.school_view_floor_1 = Drawer(self.school, 1, self.floor_1)
        self.school_view_floor_1.setGeometry(old_geom)
        self.drawers[1] = self.school_view_floor_1

        self.school_view_floor_2 = Drawer(self.school, 2, self.floor_2)
        self.school_view_floor_2.setGeometry(old_geom)
        self.drawers[2] = self.school_view_floor_2

        self.floor_3 = QWidget()
        self.floor_3.setObjectName("floor_3")
        self.floor_veiw.addTab(self.floor_3, "Этаж 3")
        self.school_view_floor_3 = Drawer(self.school, 3, self.floor_3)
        self.school_view_floor_3.setGeometry(old_geom)
        self.drawers[3] = self.school_view_floor_3

        for drawer in self.drawers.values():
            drawer.trigger_paint()

        self.biggerView.clicked.connect(self.zoom_out_current)
        self.smallerView.clicked.connect(self.zoom_in_current)
        self.resetView.clicked.connect(self.reset_zoom_current)
        self.floor_veiw.currentChanged.connect(self.update_zoom_label)

        self.refresh_schedule_markers()
        self.marker_timer = QTimer(self)
        self.marker_timer.timeout.connect(self.refresh_schedule_markers)
        self.marker_timer.start(30_000)

        if self.parent is not None:
            self.actionExit.triggered.connect(self.parent.quit)
        else:
            if app is not None:
                self.actionExit.triggered.connect(sys.exit)
            else:
                sys.exit(1)

        self.actionExit.setStatusTip('Выйти из программы')
        self.actionAddFriendByEmail.setStatusTip('Добавить нового друга используя его почту')
        self.actionAddFriendById.setStatusTip(
            'Добавить нового друга используя его уникальный идентификатор'
        )
        self.actionAddFriendByUsername.setStatusTip(
            'Добавить нового друга используя его имя пользователя'
        )
        self.actionAddSchedule.setStatusTip('Добавить или изменить расписание в Ваш профиль')
        self.actionChangeSchool.setStatusTip('Изменить Вашу школу на новую из списка')
        self.actionCredits.setStatusTip('Посмотреть информацию о создателях программы')
        self.actionEULA.setStatusTip('Посмотреть пользовательское соглашение')
        self.actionHelp.setStatusTip(
            'Перейти на WEB-страницу с документацией по использованию программы'
        )
        self.actionLicense.setStatusTip(
            'Перейти на WEB-страницу с лицензией, которую использует данный продукт'
        )
        self.actionRemoveSchedule.setStatusTip('Посмотреть текущее расписание')
        self.actionUserInfo.setStatusTip('Посмотреть информацию о Вас')
        self.actionViewFriends.setStatusTip('Посмотреть Ваших друзей')
        self.actionViewStudents.setStatusTip('Посмотреть учеников, которые учатся в Вашей школе')
        self.floor_1.setStatusTip('Схема первого этажа Вашей школы')
        self.floor_2.setStatusTip('Схема второго этажа Вашей школы')
        self.floor_3.setStatusTip('Схема третьего этажа Вашей школы')
        self.smallerView.setStatusTip('Увеличить масштаб схемы выбранного Вами этажа')
        self.biggerView.setStatusTip('Уменьшить масштаб схемы выбранного Вами этажа')
        self.resetView.setStatusTip(
            'Вернуть масштаб схемы выбранного Вами этажа к значению по умолчанию'
        )

        self.actionAddFriendById.triggered.connect(self.add_friend_by_id)
        self.actionAddFriendByEmail.triggered.connect(self.add_friend_by_email)
        self.actionAddFriendByUsername.triggered.connect(self.add_friend_by_username)
        self.actionViewFriends.triggered.connect(self.view_friends)

        self.actionViewStudents.triggered.connect(self.view_students)
        self.actionChangeSchool.triggered.connect(self.update_school)

        self.actionAddSchedule.triggered.connect(self.add_schedule)
        self.actionAddSchedule.setText('Редактировать расписание')
        self.menuSchedule.removeAction(self.actionEditSchedule)
        self.actionRemoveSchedule.triggered.connect(self.view_schedule)

        self.actionHelp.triggered.connect(self.open_help)
        self.actionCredits.triggered.connect(self.open_credits)
        self.actionUserInfo.triggered.connect(self.view_user_info)
        self.actionLicense.triggered.connect(self.view_license)
        self.actionEULA.triggered.connect(self.view_eula)

        if os.path.exists('assets/hide_on_start'):
            self.action_hide = QAction(self, text='Показывать окно при старте')
            self.menuProgramm.addSeparator()
            self.menuProgramm.addAction(self.action_hide)
            self.action_hide.triggered.connect(self.show_window_on_start)

    def current_drawer(self) -> Drawer:
        """Returns Drawer widget for currently selected floor tab."""
        floor_num = self.floor_veiw.currentIndex() + 1
        return self.drawers[floor_num]

    def zoom_in_current(self) -> None:
        """Zooms in current floor map."""
        self.current_drawer().zoom_in()
        self.update_zoom_label()

    def zoom_out_current(self) -> None:
        """Zooms out current floor map."""
        self.current_drawer().zoom_out()
        self.update_zoom_label()

    def reset_zoom_current(self) -> None:
        """Resets zoom on current floor map."""
        self.current_drawer().reset_zoom()
        self.update_zoom_label()

    def update_zoom_label(self) -> None:
        """Updates bottom zoom indicator label."""
        scale = self.current_drawer().scale_factor
        self.currentSize.setText(f"Масштаб: {scale:g}x")

    def refresh_schedule_markers(self) -> None:
        """Loads schedules for user and friends and updates markers on all floor maps."""
        markers_by_floor: dict[int, list[dict]] = {1: [], 2: [], 3: []}
        my_id = self.dm.get_id_by_username(self.username)
        if not my_id:
            return

        users_to_check = [(int(my_id), self.username, True)]
        for fid in self.dm.get_user_friends(my_id):
            if fid.isdigit():
                fname = self.dm.get_username_by_id(fid)
                if fname:
                    users_to_check.append((int(fid), fname, False))

        for uid, uname, is_self in users_to_check:
            raw_sched = self.dm.get_schedule(uid)
            try:
                sched_data = json.loads(raw_sched)
            except (json.JSONDecodeError, TypeError):
                continue

            active = get_active_lesson(sched_data)
            if active is None:
                continue
            cab, lesson_name, status = active
            if cab and cab[0].isdigit():
                fl = int(cab[0])
                if fl in markers_by_floor:
                    markers_by_floor[fl].append({
                        "name": f"{uname} (Вы)" if is_self else uname,
                        "cabinet": cab,
                        "lesson": lesson_name,
                        "status": status,
                        "is_self": is_self,
                    })

        for fl, drawer in self.drawers.items():
            drawer.set_markers(markers_by_floor.get(fl, []))

    def view_schedule(self) -> None:
        """Shows current user schedule in a list window."""
        my_id = int(self.dm.get_id_by_username(self.username))
        raw = self.dm.get_schedule(my_id)
        try:
            sched = json.loads(raw) if raw else {}
        except (json.JSONDecodeError, TypeError):
            sched = {}
        day_names = {"Mn": "Пн", "Tu": "Вт", "Wd": "Ср", "Th": "Чт", "Fr": "Пт", "St": "Сб"}
        lines = []
        for code, title in day_names.items():
            for lesson in sched.get(code, []):
                lines.append(f"{title}: {lesson[0]} — каб. {lesson[1]} ({lesson[2]}-{lesson[3]})")
        if not lines:
            lines = ["Расписание пока не заполнено."]
        self.sf = ListWidget(f"Расписание ({self.username})", lines, "Расписание")
        self.sf.show()

    def update_school(self):
        """Opens school selector dialog."""
        self.cs = QWidget()
        self.cs.setWindowTitle("Смена школы")
        self.cs.setGeometry(300, 300, 200, 80)
        self.cs.setMaximumSize(200, 80)
        self.cs.setMinimumSize(200, 80)

        lb = QLabel("Выберите школу из списка:", self.cs)
        lb.setGeometry(5, 5, 200, 15)
        self.cb = QComboBox(self.cs)
        self.cb.setGeometry(5, 30, 190, 20)

        ac = QPushButton('Сменить школу', self.cs)
        ac.setGeometry(5, 55, 190, 20)
        ac.pressed.connect(self.cs_save_and_exit)

        web.get_available_schools()
        try:
            with open('assets/schools.txt', 'r', encoding='utf-8') as f:
                data = [l.strip() for l in f.readlines() if l.strip()]
            self.cb.addItems(data)
        except FileNotFoundError:
            self.cs.close()
            self.cs = None
            self.cb = None
            QMessageBox.critical(self, 'Ошибка', "Не удалось получить файл с сервера")
            return
        self.cs.show()

    def cs_save_and_exit(self):
        """Saves selected school and redraws floors."""
        if self.cb is None:
            return
        selected_school = self.cb.currentText()
        self.dm.update_school(selected_school, int(self.dm.get_id_by_username(self.username)))
        self.school = self.dm.get_school_by_username(self.username)
        for drawer in self.drawers.values():
            drawer.set_school(self.school)
        self.refresh_schedule_markers()
        self.cs.close()
        self.cs = None
        self.cb = None

    def show_window_on_start(self) -> None:
        """Shows window when start or does not show it."""
        try:
            os.remove('assets/hide_on_start')
        except FileNotFoundError:
            return
        if hasattr(self, 'action_hide'):
            self.menuProgramm.removeAction(self.action_hide)

    def add_schedule(self):
        """Opens schedule editor window."""
        if self.se is not None:
            self.se.close()
            self.se = None
        self.se = ScheduleEdit(
            self.dm.get_id_by_username(self.username),
            on_save=self.refresh_schedule_markers
        )
        self.se.show()

    @staticmethod
    def view_eula():
        """Opens EULA in browser."""
        webbrowser.open(url='https://github.com/Salmon-bit/School-Map/blob/main/\
EULA.md#1-%D0%BE%D0%B1%D1%89%D0%B8%D0%B5-%D0%BF%D0%BE%D0%BB%D0%BE%D0%B6%D0%B5%D0%BD%D0%B8%D1%8F', new=2)

    @staticmethod
    def view_license():
        """Opens License in browser."""
        webbrowser.open(url='https://github.com/Salmon-bit/School-Map?tab=MIT-1-ov-file', new=2)

    def view_user_info(self):
        """Shows current user info."""
        self.ui = ListWidget(
            'Пользователь',
            [
                f"ID: {self.dm.get_id_by_username(self.username)}",
                f"Имя пользователя: {self.username}",
                f"E-Mail: {self.dm.get_email_by_username(self.username)}",
                f"Школа: {self.dm.get_school_by_username(self.username)}"
            ],
            'User'
        )
        self.ui.show()

    def open_credits(self):
        """Shows developers list."""
        web.get_devs()
        try:
            os.makedirs('assets', exist_ok=True)
            with open('assets/devs.txt', 'r', encoding='UTF-8', newline='') as f:
                devs = [l.strip() for l in f.readlines()]
        except FileNotFoundError:
            devs = ["Не удалось получить список разработчиков.\nПроверьте интернет-подключение."]
        self.cr = ListWidget("Создатели:", devs, "Developers")
        self.cr.show()

    @staticmethod
    def open_help():
        """Opens README on GitHub."""
        webbrowser.open("https://github.com/Salmon-bit/School-Map#school-map", 2)

    def view_friends(self):
        """Shows friends list."""
        f = self.dm.get_user_friends(self.dm.get_id_by_username(self.username))
        f = list(map(self.dm.get_username_by_id, f))
        self.sf = ListWidget(self.username, f, 'Friends')
        self.sf.show()

    def view_students(self):
        """Shows students in user's school."""
        f = self.dm.get_students(self.dm.get_school_by_username(self.username))
        f = list(map(self.dm.get_username_by_id, f))
        self.school = self.dm.get_school_by_username(self.username)
        self.ss = ListWidget(f'Ученики школы "{self.school}"', f, "Students")
        self.ss.show()

    def destroy(self):
        """Closes DB connection before destroying widget."""
        self.dm.close_connection()
        return super().close()

    def add_friend_by_id(self):
        """Adds friend by ID."""
        uid_2, result = QInputDialog.getInt(
            self, 'Добавить друга по ID',
            'Введите ID пользователя, которого хотите добавить в друзья:', 1, 1
        )
        if result:
            try:
                uid_1 = self.dm.get_id_by_username(self.username)
                self.dm.add_friends(uid_1, uid_2)
            except ValueError as e:
                QMessageBox.critical(self, 'Ошибка!', e.args[0])
                return
            self.refresh_schedule_markers()
            QMessageBox.information(
                self, 'Инфо',
                f'Вы с {self.dm.get_username_by_id(uid_2)} успешно стали друзьями!'
            )

    def add_friend_by_email(self):
        """Adds friend by E-Mail."""
        email_2, result = QInputDialog.getText(
            self, 'Добавить друга по E-Mail',
            'Введите E-Mail друга, которого хотите добавить в друзья:'
        )
        if result:
            uid_2 = self.dm.get_id_by_email(email_2)
            if uid_2 == '':
                QMessageBox.critical(self, 'Ошибка!', 'Пользователя с таким E-Mail не существует!')
                return
            uid_1 = self.dm.get_id_by_username(self.username)
            try:
                self.dm.add_friends(uid_1, uid_2)
            except ValueError as e:
                QMessageBox.critical(self, 'Ошибка!', e.args[0])
                return
            self.refresh_schedule_markers()
            QMessageBox.information(
                self, 'Инфо',
                f'Вы с {self.dm.get_username_by_email(email_2)} успешно стали друзьями!'
            )

    def add_friend_by_username(self):
        """Adds friend by username."""
        us_2, result = QInputDialog.getText(
            self, 'Добавить друга по имени пользователя',
            'Введите имя пользователя человека, с которым вы хотите стать друзьями:'
        )
        if result:
            uid_2 = self.dm.get_id_by_username(us_2)
            if uid_2 == '':
                QMessageBox.critical(self, 'Ошибка!', 'Пользователя с таким именем не существует!')
                return
            uid_1 = self.dm.get_id_by_username(self.username)
            try:
                self.dm.add_friends(uid_1, uid_2)
            except ValueError as e:
                QMessageBox.critical(self, 'Ошибка!', e.args[0])
                return
            self.refresh_schedule_markers()
            QMessageBox.information(self, 'Инфо', f'Вы с {us_2} успешно стали друзьями!')


if __name__ == "__main__":
    app = QApplication(sys.argv)
    mw = MainWindow('Salmon228', app=app)
    mw.show()
    sys.exit(app.exec())