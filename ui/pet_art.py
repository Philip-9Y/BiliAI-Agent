"""桌宠形象：原创白瓷机器人“零”。

不使用任何官方或第三方角色素材；黑面罩 + 白瓷外壳，程序化绘制。
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

PORCELAIN = QColor("#fbfbf8")
PORCELAIN_SHADOW = QColor("#deded7")
SEAM = QColor("#aaaaa3")
METAL = QColor("#b9b9b2")
METAL_DARK = QColor("#8e8e88")
VISOR = QColor("#111111")
INK = QColor("#1a1a18")


def _draw_head(painter: QPainter, mood: str, blink: bool) -> None:
    # 耳侧舱体
    for cx in (45.0, 115.0):
        painter.setPen(QPen(SEAM, 1.4))
        painter.setBrush(QColor("#efefea"))
        painter.drawEllipse(QPointF(cx, 62.0), 8.0, 9.0)
        painter.setPen(QPen(METAL, 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, 62.0), 4.2, 5.0)

    # 头部外壳：上圆下收的白瓷
    head = QPainterPath()
    head.moveTo(48.0, 48.0)
    head.cubicTo(48.0, 22.0, 112.0, 22.0, 112.0, 48.0)
    head.lineTo(108.0, 78.0)
    head.cubicTo(104.0, 96.0, 56.0, 96.0, 52.0, 78.0)
    head.closeSubpath()
    gradient = QLinearGradient(52.0, 28.0, 112.0, 92.0)
    gradient.setColorAt(0.0, QColor("#ffffff"))
    gradient.setColorAt(0.72, PORCELAIN)
    gradient.setColorAt(1.0, PORCELAIN_SHADOW)
    painter.setPen(QPen(SEAM, 1.8))
    painter.setBrush(gradient)
    painter.drawPath(head)

    # 头顶细缝
    painter.setPen(QPen(SEAM, 1.1))
    painter.drawLine(QPointF(69.0, 29.0), QPointF(91.0, 29.0))

    # 黑色一体面罩
    visor = QPainterPath()
    visor.addRoundedRect(QRectF(45.0, 48.0, 70.0, 21.0), 7.0, 7.0)
    painter.setPen(QPen(QColor("#2a2a27"), 1.0))
    painter.setBrush(VISOR)
    painter.drawPath(visor)

    # 面罩高光 + 状态显示
    painter.setPen(QPen(QColor("#8a8a84"), 1.0))
    painter.drawLine(QPointF(53.0, 54.0), QPointF(79.0, 54.0))
    if mood == "thinking":
        painter.setPen(QPen(QColor("#f2f2ed"), 1.5, Qt.SolidLine, Qt.RoundCap))
        for index in range(3):
            alpha = 105 + int(85 * (0.5 + 0.5 * math.sin(index * 1.7)))
            painter.setPen(QPen(QColor(245, 245, 240, alpha), 1.6, Qt.SolidLine, Qt.RoundCap))
            painter.drawPoint(QPointF(73.0 + index * 6.0, 59.0))
    elif mood == "done":
        painter.setPen(QPen(QColor("#f7f7f2"), 1.8, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(75.0, 59.0), QPointF(79.0, 63.0))
        painter.drawLine(QPointF(79.0, 63.0), QPointF(87.0, 55.0))
    elif mood == "error":
        painter.setPen(QPen(QColor("#f7f7f2"), 1.8, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(80.0, 55.0), QPointF(80.0, 60.0))
        painter.drawPoint(QPointF(80.0, 64.0))
    elif blink:
        painter.setPen(QPen(QColor("#f7f7f2"), 1.4, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(69.0, 59.0), QPointF(77.0, 59.0))
        painter.drawLine(QPointF(88.0, 59.0), QPointF(96.0, 59.0))
    else:
        painter.setPen(QPen(QColor("#f7f7f2"), 1.5, Qt.SolidLine, Qt.RoundCap))
        painter.drawLine(QPointF(64.0, 59.0), QPointF(76.0, 59.0))
        painter.drawLine(QPointF(89.0, 59.0), QPointF(101.0, 59.0))

    # 下半脸：白瓷面具与极淡的鼻/嘴线
    jaw = QPainterPath()
    jaw.moveTo(54.0, 68.0)
    jaw.cubicTo(57.0, 85.0, 68.0, 94.0, 80.0, 94.0)
    jaw.cubicTo(92.0, 94.0, 103.0, 85.0, 106.0, 68.0)
    painter.setPen(QPen(SEAM, 1.2))
    painter.setBrush(QColor("#f7f7f3"))
    painter.drawPath(jaw)

    painter.setPen(QPen(INK, 1.2, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(QPointF(80.0, 73.0), QPointF(80.0, 78.0))
    painter.drawArc(QRectF(71.0, 80.0, 18.0, 6.0), 200 * 16, 140 * 16)


def _draw_body(painter: QPainter) -> None:
    # 颈部机械结构
    painter.setPen(QPen(SEAM, 1.1))
    painter.setBrush(QColor("#d8d8d2"))
    painter.drawRoundedRect(QRectF(72.0, 91.0, 16.0, 20.0), 4.0, 4.0)
    painter.setPen(QPen(METAL_DARK, 1.0))
    painter.drawLine(QPointF(73.0, 99.0), QPointF(87.0, 99.0))
    painter.drawLine(QPointF(73.0, 104.0), QPointF(87.0, 104.0))

    # 高领白外套
    collar = QPainterPath()
    collar.moveTo(48.0, 123.0)
    collar.cubicTo(50.0, 108.0, 64.0, 104.0, 80.0, 104.0)
    collar.cubicTo(96.0, 104.0, 110.0, 108.0, 112.0, 123.0)
    collar.cubicTo(104.0, 131.0, 56.0, 131.0, 48.0, 123.0)
    painter.setPen(QPen(SEAM, 1.3))
    painter.setBrush(QColor("#f1f1ec"))
    painter.drawPath(collar)

    # 肩部 / 胸甲
    body = QPainterPath()
    body.moveTo(20.0, 160.0)
    body.lineTo(28.0, 132.0)
    body.cubicTo(38.0, 122.0, 58.0, 119.0, 70.0, 128.0)
    body.lineTo(80.0, 140.0)
    body.lineTo(90.0, 128.0)
    body.cubicTo(102.0, 119.0, 122.0, 122.0, 132.0, 132.0)
    body.lineTo(140.0, 160.0)
    body.closeSubpath()
    gradient = QLinearGradient(20.0, 122.0, 140.0, 160.0)
    gradient.setColorAt(0.0, QColor("#ffffff"))
    gradient.setColorAt(0.65, QColor("#f5f5f0"))
    gradient.setColorAt(1.0, QColor("#e6e6df"))
    painter.setPen(QPen(SEAM, 1.7))
    painter.setBrush(gradient)
    painter.drawPath(body)

    # 衣领开口与极简胸缝
    painter.setPen(QPen(QColor("#d0d0c9"), 1.2))
    painter.drawLine(QPointF(80.0, 132.0), QPointF(80.0, 160.0))
    painter.drawLine(QPointF(63.0, 126.0), QPointF(72.0, 138.0))
    painter.drawLine(QPointF(97.0, 126.0), QPointF(88.0, 138.0))
    painter.setPen(QPen(QColor("#bfbfb8"), 1.0))
    painter.setBrush(QColor("#111111"))
    painter.drawEllipse(QPointF(80.0, 145.0), 2.1, 2.1)

    # 袖口金属扣
    for x in (32.0, 128.0):
        painter.setPen(QPen(METAL_DARK, 1.0))
        painter.setBrush(QColor("#deded8"))
        painter.drawEllipse(QPointF(x, 151.0), 2.8, 2.8)


def render_pet(size: int = 160, mood: str = "idle", blink: bool = False, phase: float = 0.0) -> QPixmap:
    dpr = 2
    pixmap = QPixmap(size * dpr, size * dpr)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    scale = size / 160.0
    painter.scale(dpr * scale, dpr * scale)

    breathe = 1.0 + 0.008 * math.sin(phase)
    painter.translate(80.0, 96.0)
    painter.scale(breathe, breathe)
    painter.translate(-80.0, -96.0)

    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(0, 0, 0, 32))
    painter.drawEllipse(QRectF(38.0, 148.0, 84.0, 9.0))

    _draw_body(painter)
    _draw_head(painter, mood, blink)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def render_pet_emoji(size: int = 40) -> QPixmap:
    return render_pet(size, mood="idle")


def render_app_icon(size: int = 256) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)

    # 黑色圆角底，白色实体头部，黑白对撞
    painter.setPen(QPen(QColor("#2a2a27"), max(2.0, size * 0.01)))
    painter.setBrush(QColor("#111111"))
    painter.drawRoundedRect(
        QRectF(1.0, 1.0, size - 2.0, size - 2.0), size * 0.24, size * 0.24
    )

    scale = size / 160.0 * 1.18
    painter.translate(size * 0.5 - 80.0 * scale, size * 0.5 - 78.0 * scale)
    painter.scale(scale, scale)
    _draw_head(painter, "idle", False)
    painter.end()
    return pixmap
