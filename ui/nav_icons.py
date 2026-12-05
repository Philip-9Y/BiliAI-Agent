"""轻量线性导航图标（QPainter 绘制，无外部资源）。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def nav_icon(name: str, color: str = "#6f6f69", size: int = 40) -> QIcon:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    pen = QPen(QColor(color), 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.NoBrush)

    s = size / 40.0
    painter.scale(s, s)

    if name == "chat":
        path = QPainterPath()
        path.addRoundedRect(QRectF(6, 8, 28, 21), 6, 6)
        path.moveTo(13, 29)
        path.lineTo(18, 35)
        path.lineTo(24, 29)
        painter.drawPath(path)
        for x in (14, 20, 26):
            painter.drawPoint(QPointF(x, 19))
    elif name == "notes":
        path = QPainterPath()
        path.addRoundedRect(QRectF(9, 5, 22, 30), 4, 4)
        painter.drawPath(path)
        for y in (13, 19, 25):
            painter.drawLine(QPointF(14, y), QPointF(26, y))
    elif name == "memory":
        painter.drawEllipse(QPointF(20, 11), 4.5, 4.5)
        painter.drawEllipse(QPointF(11, 26), 4.5, 4.5)
        painter.drawEllipse(QPointF(29, 26), 4.5, 4.5)
        painter.drawLine(QPointF(17, 15), QPointF(13, 22))
        painter.drawLine(QPointF(23, 15), QPointF(27, 22))
        painter.drawLine(QPointF(15, 26), QPointF(25, 26))
    elif name == "plugins":
        path = QPainterPath()
        path.addRoundedRect(QRectF(12, 13, 16, 16), 4, 4)
        painter.drawPath(path)
        painter.drawLine(QPointF(16, 13), QPointF(16, 7))
        painter.drawLine(QPointF(24, 13), QPointF(24, 7))
        painter.drawLine(QPointF(16, 29), QPointF(16, 35))
        painter.drawLine(QPointF(24, 29), QPointF(24, 35))
    elif name == "settings":
        painter.drawEllipse(QPointF(20, 20), 6, 6)
        for x1, y1, x2, y2 in (
            (20, 4, 20, 10),
            (20, 30, 20, 36),
            (4, 20, 10, 20),
            (30, 20, 36, 20),
        ):
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif name == "profile":
        painter.drawEllipse(QPointF(20, 14), 6, 6)
        path = QPainterPath()
        path.moveTo(8, 34)
        path.cubicTo(9, 25, 14, 22, 20, 22)
        path.cubicTo(26, 22, 31, 25, 32, 34)
        painter.drawPath(path)
    elif name == "cultivation":
        painter.drawEllipse(QPointF(20, 20), 7, 7)
        for x1, y1, x2, y2 in (
            (20, 5, 20, 10),
            (20, 30, 20, 35),
            (5, 20, 10, 20),
            (30, 20, 35, 20),
        ):
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    else:
        painter.drawEllipse(QPointF(20, 20), 13, 13)

    painter.end()
    return QIcon(pixmap)
