"""浅色主题：白色界面、蓝色强调，接近 DSH 的简洁风格。"""

from __future__ import annotations

from PySide6.QtGui import QIcon

from ui.pet_art import render_app_icon

COLORS = {
    "bg": "#f6f7fb",
    "panel": "#ffffff",
    "card": "#ffffff",
    "border": "#e3e7ef",
    "text": "#1f2329",
    "muted": "#6b7280",
    "accent": "#2563eb",
}

QSS = """
* {
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #1f2329;
}
QWidget#Root { background: #f2f5fb; }
QWidget#ChatPage {
    background: qradialgradient(cx:0.82, cy:0.08, radius:1.25, fx:0.82, fy:0.08,
        stop:0 #eaf2ff, stop:0.42 #f6f8fd, stop:1 #f1f4fa);
}
QFrame#NavRail {
    background: #0b1220;
    border-right: 1px solid #1e293b;
}
QFrame#Sidebar {
    background: #fbfcff;
    border-right: 1px solid #e8ebf1;
}
QFrame#Content { background: transparent; }
QToolButton#RailButton {
    background: transparent;
    border: none;
    border-left: 3px solid transparent;
    border-radius: 10px;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 600;
    padding: 7px 0 5px 0;
}
QToolButton#RailButton:hover { background: #162033; color: #e2e8f0; }
QToolButton#RailButton:checked {
    background: #172554;
    border-left: 3px solid #60a5fa;
    color: #dbeafe;
}
QToolButton#RailAction {
    background: transparent;
    border: none;
    border-radius: 10px;
    color: #64748b;
    font-size: 10px;
    padding: 6px 0 4px 0;
}
QToolButton#RailAction:hover { background: #162033; color: #cbd5e1; }
QLabel#SidebarSection {
    color: #9aa3b2;
    font-size: 10px;
    font-weight: 600;
    padding: 8px 4px 2px 4px;
}
QLabel#HistoryEmpty {
    color: #9aa3b2;
    font-size: 11px;
    line-height: 1.7;
    padding: 18px 8px;
}
QFrame#WelcomeCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #ffffff, stop:1 #f7faff);
    border: 1px solid #e3e9f4;
    border-radius: 18px;
}
QLabel#Crumb { color: #9aa3b2; font-size: 10px; font-weight: 600; }
QLabel#ComposerHint { color: #9aa3b2; font-size: 10px; padding: 0 4px; }
QPushButton#Suggestion {
    background: #f6f8fc;
    border: 1px solid #e4eaf4;
    border-radius: 14px;
    color: #4b5563;
    font-size: 11px;
    padding: 6px 12px;
}
QPushButton#Suggestion:hover { background: #eaf1ff; border-color: #cdddf8; color: #1d4ed8; }
QPushButton#ActionTile {
    background: #ffffff;
    border: 1px solid #e3e9f4;
    border-radius: 13px;
    color: #1f2937;
    font-size: 12px;
    font-weight: 600;
    padding: 9px 12px;
    text-align: left;
}
QPushButton#ActionTile:hover {
    background: #eef5ff;
    border-color: #bcd4fb;
    color: #1d4ed8;
}
QPushButton#SendButton {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #3b82f6, stop:1 #2563eb);
    border: none;
    border-radius: 15px;
    color: #ffffff;
    font-size: 11px;
    font-weight: 600;
    padding: 0 16px;
}
QPushButton#SendButton:hover { background: #1d4ed8; }
QPushButton#SendButton:disabled { background: #c7d7f8; color: #f5f8ff; }

QLabel#AppTitle { font-size: 18px; font-weight: 700; color: #111827; }
QLabel#AppSubtitle { color: #8a94a6; font-size: 11px; }
QLabel#SectionTitle { font-size: 13px; font-weight: 600; color: #111827; }
QLabel#SessionTitle { font-size: 16px; font-weight: 600; color: #111827; }
QLabel#Status { color: #8a94a6; font-size: 11px; }
QLabel#Muted { color: #8a94a6; font-size: 11px; }
QLabel#BubbleRole { color: #8a94a6; font-size: 11px; }
QLabel#EmptyTitle { font-size: 22px; font-weight: 700; color: #111827; }
QLabel#EmptyText { color: #6b7280; font-size: 13px; }
QLabel#HintKey {
    color: #4b5563;
    background: #f1f4f9;
    border: 1px solid #e3e7ef;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 11px;
}

QFrame#UserBubble {
    background: #eaf1ff;
    border: 1px solid #d5e2ff;
    border-radius: 12px;
}
QFrame#AssistantBubble {
    background: #ffffff;
    border: 1px solid #e6eaf2;
    border-radius: 12px;
}
QFrame#ErrorBubble {
    background: #fff1f2;
    border: 1px solid #ffd6d9;
    border-radius: 12px;
}
QFrame#PanelCard {
    background: #ffffff;
    border: 1px solid #e3e7ef;
    border-radius: 14px;
}
QFrame#InputCard {
    background: #ffffff;
    border: 1px solid #e3e7ef;
    border-radius: 14px;
}
QLineEdit#InputEdit {
    background: transparent;
    border: none;
    padding: 6px 4px;
    font-size: 13px;
}
QLineEdit#InputEdit:focus { border: none; }

QLabel#AvatarUser, QLabel#AvatarBot {
    min-width: 28px; max-width: 28px;
    min-height: 28px; max-height: 28px;
    border-radius: 14px;
    font-weight: 700;
    font-size: 11px;
}
QLabel#AvatarUser { background: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
QLabel#AvatarBot {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #4f8cff, stop:1 #2563eb);
    color: #ffffff;
}

QLineEdit {
    background: #ffffff;
    border: 1px solid #dfe4ec;
    border-radius: 9px;
    padding: 8px 12px;
    selection-background-color: #bfdbfe;
}
QLineEdit:focus { border: 1px solid #2563eb; }
QLineEdit#Search { padding: 7px 10px; font-size: 12px; }

QPushButton {
    background: #f3f5f9;
    border: 1px solid #e3e7ef;
    border-radius: 9px;
    padding: 7px 14px;
    color: #374151;
}
QPushButton:hover { background: #e9eef7; border-color: #d5dce8; }
QPushButton:pressed { background: #dde5f2; }
QPushButton:disabled { color: #a3aab8; background: #f2f4f8; border-color: #e8ebf1; }
QPushButton#Primary {
    background: #2563eb;
    border: none;
    color: #ffffff;
    font-weight: 600;
    padding: 8px 16px;
}
QPushButton#Primary:hover { background: #1d4ed8; }
QPushButton#Primary:disabled { background: #c7d7f8; color: #f5f8ff; }
QPushButton#Ghost { background: transparent; border: none; color: #4b5563; padding: 5px 8px; }
QPushButton#Ghost:hover { background: #eef2f9; color: #111827; }
QPushButton#DangerGhost { background: transparent; border: none; color: #b91c1c; padding: 5px 8px; }
QPushButton#DangerGhost:hover { background: #fef2f2; color: #991b1b; }
QPushButton#Segment {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
    color: #6b7280;
}
QPushButton#Segment:hover { color: #111827; }
QPushButton#Segment:checked { background: #eaf1ff; color: #1d4ed8; font-weight: 600; }

QListWidget#HistoryList, QListWidget#MemoryList {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget#HistoryList::item { border-radius: 9px; margin: 2px 2px; }
QListWidget#HistoryList::item:selected {
    background: #eaf1ff;
    border-left: 2px solid #2563eb;
}
QListWidget#HistoryList::item:hover { background: #f4f6fa; }

QWidget#MemoryCard {
    background: #ffffff;
    border: 1px solid #e6eaf2;
    border-radius: 10px;
}
QWidget#MemoryCard:hover { border-color: #cdd8ea; }
QLabel#MemoryContent { color: #1f2329; font-size: 12px; }
QLabel#MemoryMeta { color: #8a94a6; font-size: 10px; }
QCheckBox#MemCheck::indicator {
    width: 16px; height: 16px; border-radius: 4px;
    border: 1px solid #cbd5e1; background: #ffffff;
}
QCheckBox#MemCheck::indicator:checked {
    background: #2563eb;
    border: 1px solid #2563eb;
}

QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #cbd5e1; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #94a3b8; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }

QTextBrowser#AnswerBody {
    background: transparent;
    border: none;
    selection-background-color: #bfdbfe;
    font-size: 13px;
}
QTextBrowser#AnswerBody a { color: #2563eb; }

QLabel#PetBubble {
    background: #ffffff;
    border: 1px solid #e3e7ef;
    border-radius: 12px;
    color: #1f2329;
    font-size: 11px;
    padding: 6px 8px;
}
QLabel#ContextChip {
    color: #1d4ed8;
    background: #eaf1ff;
    border: 1px solid #d5e2ff;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
}
QLabel#ModelChip, QPushButton#ModelChip {
    color: #1d4ed8;
    background: #eaf1ff;
    border: 1px solid #d5e2ff;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
    text-align: left;
}
QPushButton#ModelChip:hover {
    background: #dbe8ff;
    border-color: #b8cdfb;
}
QPushButton#ModelChip:pressed {
    background: #cddfff;
}
QTextBrowser#AgentLog {
    background: #ffffff;
    border: 1px solid #e6eaf2;
    border-radius: 12px;
    padding: 10px;
}
QTextEdit#AgentTask {
    background: #ffffff;
    border: 1px solid #dfe4ec;
    border-radius: 10px;
    padding: 8px;
    selection-background-color: #bfdbfe;
}
QTextEdit#AgentTask:focus { border: 1px solid #2563eb; }

QFrame#Composer {
    background: #ffffff;
    border: 1px solid #dbe3ef;
    border-radius: 18px;
}
QTextEdit#ComposerEdit {
    background: transparent;
    border: none;
    padding: 4px 5px;
    font-size: 13px;
    selection-background-color: #bfdbfe;
}
QFrame#ToolCard {
    background: #f8faff;
    border: 1px solid #dbe6ff;
    border-left: 3px solid #2563eb;
    border-radius: 8px;
}
QFrame#ToolResult {
    background: #f8f9fb;
    border: 1px solid #e8ebf1;
    border-radius: 8px;
}
QLabel#ToolTitle { color: #374151; font-size: 11px; }
QLabel#RunStatus {
    color: #4b5563;
    background: #f3f6fb;
    border: 1px solid #e2e8f3;
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 10px;
}
QLabel#ToolDetail {
    color: #6b7280;
    font-size: 11px;
    font-family: Consolas, "Cascadia Mono", monospace;
}

QFrame#NotesListPanel {
    background: #ffffff;
    border-right: 1px solid #e8ebf1;
}
QFrame#NotesEditorPanel { background: #ffffff; }
QLineEdit#NoteTitle {
    font-size: 17px;
    font-weight: 600;
    padding: 8px 10px;
}
QTextEdit#NoteContent {
    background: #fbfcfe;
    border: 1px solid #e6eaf2;
    border-radius: 10px;
    padding: 10px;
    font-size: 13px;
    selection-background-color: #bfdbfe;
}
QListWidget#NotesList { background: transparent; border: none; outline: none; }
QListWidget#NotesList::item {
    border-radius: 8px;
    padding: 8px 10px;
    color: #374151;
}
QListWidget#NotesList::item:selected { background: #eaf1ff; color: #1d4ed8; }
QListWidget#NotesList::item:hover { background: #f4f6fa; }

QTabWidget#NoteTabs::pane { border: none; background: transparent; }
QTabWidget#NoteTabs QTabBar::tab {
    background: transparent;
    color: #6b7280;
    padding: 5px 14px;
    border: none;
    border-bottom: 2px solid transparent;
}
QTabWidget#NoteTabs QTabBar::tab:selected {
    color: #1d4ed8;
    border-bottom: 2px solid #2563eb;
    font-weight: 600;
}
QTextBrowser#NotePreview {
    background: #fbfcfe;
    border: 1px solid #e6eaf2;
    border-radius: 10px;
    padding: 12px;
    selection-background-color: #bfdbfe;
}

QListWidget#PluginList { background: transparent; border: none; outline: none; }
QWidget#PluginCard {
    background: #ffffff;
    border: 1px solid #e6eaf2;
    border-radius: 10px;
}
QLabel#PluginName { font-weight: 600; color: #111827; font-size: 13px; }

QMenu { background: #ffffff; border: 1px solid #e3e7ef; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 7px 22px; border-radius: 7px; }
QMenu::item:selected { background: #eef2f9; }
QMenu::separator { height: 1px; background: #eef1f6; margin: 4px 8px; }

QComboBox, QSpinBox, QDoubleSpinBox {
    background: #ffffff; border: 1px solid #dfe4ec; border-radius: 9px; padding: 6px 8px;
}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid #2563eb; }
QComboBox QAbstractItemView { background: #ffffff; border: 1px solid #e3e7ef; selection-background-color: #eef2f9; }
QCheckBox { spacing: 8px; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #cbd5e1; background: #ffffff; }
QCheckBox::indicator:checked { background: #2563eb; border: 1px solid #2563eb; }

QDialog { background: #ffffff; }
QToolTip { background: #ffffff; color: #1f2329; border: 1px solid #e3e7ef; padding: 4px 8px; }

QPushButton#NavButton {
    background: transparent;
    border: none;
    color: #6b7280;
    padding: 7px 4px;
    border-radius: 7px;
    font-size: 12px;
}
QPushButton#NavButton:hover { background: #eef2f9; color: #111827; }

QFrame#TitleBar {
    background: #0b1220;
    border-bottom: 1px solid #1e293b;
}
QLabel#TitleBarTitle { color: #e2e8f0; font-size: 12px; font-weight: 600; }
QPushButton#TitleButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #94a3b8;
    padding: 0;
    font-size: 13px;
}
QPushButton#TitleButton:hover { background: #1e293b; color: #f8fafc; }
QPushButton#TitleCloseButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #94a3b8;
    padding: 0;
    font-size: 15px;
}
QPushButton#TitleCloseButton:hover { background: #dc2626; color: #ffffff; }

QTextEdit {
    background: #ffffff;
    border: 1px solid #dfe4ec;
    border-radius: 9px;
    selection-background-color: #bfdbfe;
}
"""


def apply_theme(app) -> None:
    app.setStyleSheet(QSS)


def make_icon(size: int = 64) -> QIcon:
    return QIcon(render_app_icon(size))
