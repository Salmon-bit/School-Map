"""Drawer Module"""
from datetime import datetime
import json
import os
from PySide6 import QtWidgets
from PySide6.QtGui import (  # pylint: disable=no-name-in-module
    QPaintEvent, QPainter, QPen, QColor, QFont, QWheelEvent, QMouseEvent
)
from PySide6.QtWidgets import QWidget  # pylint: disable=no-name-in-module
from PySide6.QtCore import QPoint, QPointF, Qt  # pylint: disable=no-name-in-module
from web import get_school_floor


DAY_KEYS = ["Mn", "Tu", "Wd", "Th", "Fr", "St", "Sn"]


def _parse_minutes(time_str: str) -> int | None:
    """Converts 'HH:MM' or 'H:M' to minutes from midnight."""
    try:
        parts = time_str.strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, IndexError):
        return None


def get_active_lesson(schedule: dict, now: datetime | None = None) -> tuple[str, str, str] | None:
    """Returns (cabinet, lesson_name, status) for current day and time, or None."""
    if not schedule:
        return None
    now = now or datetime.now()
    day_key = DAY_KEYS[now.weekday()]
    lessons = schedule.get(day_key, [])
    if not lessons:
        return None

    now_mins = now.hour * 60 + now.minute
    for item in lessons:
        if len(item) < 4:
            continue
        lesson_name = str(item[0])
        cab = str(item[1]).strip().replace(".", "")
        start_s = str(item[2])
        end_s = str(item[3])

        start_m = _parse_minutes(start_s)
        end_m = _parse_minutes(end_s)
        if start_m is None or end_m is None:
            continue
        if start_m <= now_mins <= end_m:
            return cab, lesson_name, "сейчас"
        if now_mins < start_m:
            return cab, lesson_name, f"в {start_s}"
    return None


class Drawer(QWidget):
    """Class that draws school maps, handles zoom/pan and renders schedule markers."""

    def __init__(self, school: str, floor: int, parent: QWidget | None = None):
        super().__init__(parent)
        self.do_paint = False
        self.floor = floor
        self.scale_factor = 1.0
        self.offset = QPointF(20.0, 10.0)
        self._drag_start: QPoint | None = None
        self.markers: list[dict] = []

        self.school = "".join(ch for ch in school if ch.isdigit())
        self._ensure_floor_file()

    def _ensure_floor_file(self) -> None:
        """Downloads floor JSON or generates 2nd/3rd floor from 1st floor template."""
        target_path = f"assets/school_{self.school}_floor_{self.floor}.json"
        if not os.path.exists(target_path):
            get_school_floor(self.school, self.floor)

        if not os.path.exists(target_path) and self.floor > 1:
            base_path = f"assets/school_{self.school}_floor_1.json"
            if not os.path.exists(base_path):
                get_school_floor(self.school, 1)
            if os.path.exists(base_path):
                with open(base_path, "r", encoding="UTF-8") as f:
                    base_data = json.load(f)
                new_cabs = []
                for idx, cab in enumerate(base_data.get("cabinets", []), start=1):
                    raw_num = str(cab[0]).replace(".", "")
                    if raw_num.isdigit() and len(raw_num) >= 4:
                        cab_name = f"{self.floor}{raw_num[1:4]}"
                    else:
                        cab_name = f"{self.floor}{idx:03d}"
                    new_cabs.append([cab_name, cab[1], cab[2]])
                generated = {"points": base_data.get("points", []), "cabinets": new_cabs}
                os.makedirs("assets", exist_ok=True)
                with open(target_path, "w", encoding="UTF-8") as f:
                    json.dump(generated, f, ensure_ascii=False, indent=4)

    def set_school(self, school: str) -> None:
        """Updates current school and reloads map data."""
        self.school = "".join(ch for ch in school if ch.isdigit())
        self._ensure_floor_file()
        self.update()

    def set_markers(self, markers: list[dict]) -> None:
        """Sets list of user/friend markers."""
        self.markers = markers
        self.update()

    def set_zoom(self, scale: float) -> None:
        """Sets zoom level clamped between 0.5x and 3.0x."""
        self.scale_factor = max(0.5, min(3.0, round(scale, 2)))
        self.update()

    def zoom_in(self) -> float:
        """Increases zoom by 0.25x."""
        self.set_zoom(self.scale_factor + 0.25)
        return self.scale_factor

    def zoom_out(self) -> float:
        """Decreases zoom by 0.25x."""
        self.set_zoom(self.scale_factor - 0.25)
        return self.scale_factor

    def reset_zoom(self) -> float:
        """Resets zoom and pan offset."""
        self.scale_factor = 1.0
        self.offset = QPointF(20.0, 10.0)
        self.update()
        return self.scale_factor

    def wheelEvent(self, event: QWheelEvent) -> None:  # pylint: disable=invalid-name
        """Supports mouse wheel zooming."""
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        parent_win = self.window()
        if hasattr(parent_win, "update_zoom_label"):
            parent_win.update_zoom_label()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # pylint: disable=invalid-name
        """Starts panning on left mouse button press."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position().toPoint()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # pylint: disable=invalid-name
        """Pans map when dragging with left mouse button."""
        if self._drag_start is not None:
            delta = event.position().toPoint() - self._drag_start
            self.offset += QPointF(delta.x(), delta.y())
            self._drag_start = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # pylint: disable=invalid-name
        """Stops panning on left mouse button release."""
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = None

    def trigger_paint(self):
        """Triggers to paint widget manually."""
        self.do_paint = True
        self.update()

    def paintEvent(self, _event: QPaintEvent) -> None:  # pylint: disable=invalid-name
        """Draws school map."""
        if not self.do_paint:
            return

        with QPainter(self) as qp:
            qp.setRenderHint(QPainter.RenderHint.Antialiasing)
            self.draw(qp)

    def draw(self, qp: QPainter):
        """Draw method."""
        try:
            with open(
                f"assets/school_{self.school}_floor_{self.floor}.json",
                "r",
                newline="",
                encoding="UTF-8",
            ) as f:
                data = json.load(f)
        except FileNotFoundError:
            QtWidgets.QMessageBox.critical(
                self,
                "Ошибка загрузки файла",
                "Ошибка загрузки файла с интернет-репозитория. Проверьте интернет-подключение.",
            )
            return

        qp.save()
        qp.translate(self.offset)
        qp.scale(self.scale_factor, self.scale_factor)

        wall_pen = QPen(QColor("#2c3e50"), 2.5)
        qp.setPen(wall_pen)
        qp.setBrush(QColor("#f4f6f9"))
        points = [QPoint(p[0], p[1]) for p in data.get("points", [])]
        if points:
            qp.drawPolygon(points)

        cab_font = QFont("Sans", 9, QFont.Weight.Bold)
        qp.setFont(cab_font)
        cab_coords: dict[str, tuple[int, int]] = {}

        for cab in data.get("cabinets", []):
            cab_name = str(cab[0]).replace(".", "")
            cx, cy = int(cab[1]), int(cab[2])
            cab_coords[cab_name] = (cx, cy)

            qp.setPen(QPen(QColor("#7f8c8d"), 1))
            qp.setBrush(QColor("#ffffff"))
            qp.drawRoundedRect(cx - 6, cy - 13, 44, 18, 4, 4)

            qp.setPen(QColor("#1a252f"))
            qp.drawText(QPoint(cx, cy), cab_name)

        grouped: dict[str, list[dict]] = {}
        for m in self.markers:
            target_cab = m["cabinet"]
            if target_cab in cab_coords:
                grouped.setdefault(target_cab, []).append(m)

        badge_font = QFont("Sans", 8, QFont.Weight.Bold)
        qp.setFont(badge_font)
        for cab_name, people in grouped.items():
            cx, cy = cab_coords[cab_name]
            for idx, person in enumerate(people):
                py = cy + 14 + idx * 16
                bg_color = QColor("#2980b9") if person.get("is_self") else QColor("#27ae60")
                label = f"{person['name']} ({person['lesson']}, {person['status']})"
                text_width = qp.fontMetrics().horizontalAdvance(label) + 12

                qp.setPen(Qt.PenStyle.NoPen)
                qp.setBrush(bg_color)
                qp.drawRoundedRect(cx - 6, py - 11, text_width, 15, 6, 6)

                qp.setPen(QColor("#ffffff"))
                qp.drawText(QPoint(cx, py), label)

        qp.restore()
