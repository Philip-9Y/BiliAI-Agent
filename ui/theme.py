"""黑白生命体主题：白瓷表面、黑色面罩、极细边框、统一字体。"""

from __future__ import annotations

from PySide6.QtGui import QIcon

from ui.pet_art import render_app_icon

COLORS = {
    "bg": "#f5f5f2",
    "panel": "#ffffff",
    "card": "#ffffff",
    "border": "#e5e5df",
    "text": "#111111",
    "muted": "#767670",
    "accent": "#111111",
}

QSS = """
* {
    font-family: "Segoe UI Variable Text", "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
    color: #111111;
}
QWidget#Root { background: #f5f5f2; }
QWidget#ChatPage {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #fafaf7, stop:1 #f3f3ef);
}
QFrame#NavRail {
    background: #f7f7f4;
    border-right: 1px solid #e9e9e3;
}
QFrame#Sidebar {
    background: #ffffff;
    border-right: 1px solid #ecece6;
}
QFrame#Content { background: transparent; }

QFrame#TitleBar {
    background: #ffffff;
    border-bottom: 1px solid #e9e9e3;
}
QLabel#TitleBarTitle {
    color: #111111;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#TitleButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #777770;
    padding: 0;
    font-size: 13px;
}
QPushButton#TitleButton:hover { background: #f0f0eb; color: #111111; }
QPushButton#TitleCloseButton {
    background: transparent;
    border: none;
    border-radius: 6px;
    color: #777770;
    padding: 0;
    font-size: 15px;
}
QPushButton#TitleCloseButton:hover { background: #111111; color: #ffffff; }

QToolButton#RailButton {
    background: transparent;
    border: none;
    border-radius: 12px;
    color: #777770;
    font-size: 10px;
    font-weight: 600;
    padding: 7px 0 5px 0;
}
QToolButton#RailButton:hover { background: #efefea; color: #111111; }
QToolButton#RailButton:checked {
    background: #111111;
    color: #ffffff;
}
QToolButton#RailAction {
    background: transparent;
    border: none;
    border-radius: 12px;
    color: #8a8a84;
    font-size: 10px;
    padding: 6px 0 4px 0;
}
QToolButton#RailAction:hover { background: #efefea; color: #111111; }

QLabel#AppTitle {
    font-size: 20px;
    font-weight: 600;
    color: #111111;
}
QLabel#AppSubtitle { color: #8a8a84; font-size: 11px; }
QLabel#SidebarSection {
    color: #9a9a94;
    font-size: 10px;
    font-weight: 600;
    padding: 10px 4px 2px 4px;
}
QLabel#HistoryEmpty {
    color: #9a9a94;
    font-size: 11px;
    padding: 18px 8px;
}

QLineEdit, QTextEdit {
    background: #ffffff;
    border: 1px solid #e2e2dc;
    border-radius: 10px;
    padding: 7px 10px;
    selection-background-color: #dcdcd6;
}
QLineEdit:focus, QTextEdit:focus { border: 1px solid #111111; }
QLineEdit#Search {
    padding: 7px 10px;
    font-size: 12px;
    background: #fafaf7;
    border-color: #e9e9e3;
}
QLineEdit#Search:focus { background: #ffffff; border-color: #111111; }

QPushButton {
    background: #f0f0eb;
    border: 1px solid #e4e4de;
    border-radius: 10px;
    padding: 7px 14px;
    color: #222222;
}
QPushButton:hover { background: #e9e9e3; border-color: #d8d8d1; }
QPushButton:pressed { background: #dfdfd8; }
QPushButton:disabled { color: #adada6; background: #f4f4f0; border-color: #ecece6; }
QPushButton#Primary {
    background: #111111;
    border: 1px solid #111111;
    color: #ffffff;
    font-weight: 600;
    padding: 8px 16px;
}
QPushButton#Primary:hover { background: #2d2d2a; border-color: #2d2d2a; }
QPushButton#Primary:disabled { background: #c9c9c3; border-color: #c9c9c3; color: #f7f7f3; }
QPushButton#Ghost {
    background: transparent;
    border: none;
    color: #666660;
    padding: 5px 8px;
}
QPushButton#Ghost:hover { background: #f0f0eb; color: #111111; }
QPushButton#DangerGhost {
    background: transparent;
    border: none;
    color: #555550;
    padding: 5px 8px;
}
QPushButton#DangerGhost:hover { background: #111111; color: #ffffff; }
QPushButton#Segment {
    background: transparent;
    border: none;
    border-radius: 8px;
    padding: 6px 14px;
    color: #777770;
}
QPushButton#Segment:hover { color: #111111; }
QPushButton#Segment:checked { background: #111111; color: #ffffff; font-weight: 600; }
QPushButton#Suggestion {
    background: #f7f7f3;
    border: 1px solid #e6e6df;
    border-radius: 14px;
    color: #555550;
    font-size: 11px;
    padding: 6px 12px;
}
QPushButton#Suggestion:hover { background: #111111; border-color: #111111; color: #ffffff; }
QPushButton#ActionTile {
    background: #ffffff;
    border: 1px solid #e6e6df;
    border-radius: 14px;
    color: #111111;
    font-size: 12px;
    font-weight: 600;
    padding: 10px 13px;
    text-align: left;
}
QPushButton#ActionTile:hover { background: #111111; border-color: #111111; color: #ffffff; }
QPushButton#SendButton {
    background: #111111;
    border: 1px solid #111111;
    border-radius: 15px;
    color: #ffffff;
    font-size: 11px;
    font-weight: 600;
    padding: 0 16px;
}
QPushButton#SendButton:hover { background: #2d2d2a; }
QPushButton#SendButton:disabled { background: #c9c9c3; border-color: #c9c9c3; }

QFrame#WelcomeCard {
    background: #ffffff;
    border: 1px solid #e7e7e0;
    border-radius: 20px;
}
QFrame#EntityStage {
    background: #ecece7;
    border: 1px solid #deded7;
    border-radius: 24px;
}
QFrame#ProfileHero {
    background: #f7f7f3;
    border: 1px solid #e5e5df;
    border-radius: 18px;
}
QLabel#ProfileAvatar {
    background: #ecece7;
    border: 1px solid #deded7;
    border-radius: 18px;
}
QLabel#ProfileName { font-size: 22px; font-weight: 600; color: #111111; }
QLabel#ProfileMeta { color: #777770; font-size: 11px; }
QFrame#StatCard {
    background: #ffffff;
    border: 1px solid #e7e7e0;
    border-radius: 14px;
}
QLabel#StatNumber { font-size: 24px; font-weight: 600; color: #111111; }
QLabel#StatLabel { color: #8a8a84; font-size: 10px; }
QFrame#ProfileInfo {
    background: #fafaf7;
    border: 1px solid #e8e8e1;
    border-radius: 14px;
}
QFrame#CultivationCard {
    background: #ffffff;
    border: 1px solid #e7e7e0;
    border-radius: 16px;
}
QLabel#AdminBadge {
    background: #111111;
    color: #ffffff;
    border-radius: 7px;
    padding: 4px 9px;
    font-size: 9px;
    font-weight: 600;
}
QLabel#EntityQuote {
    color: #777770;
    font-size: 11px;
    font-style: italic;
}
QLabel#MetricValue { font-size: 22px; font-weight: 600; color: #111111; }
QLabel#MetricName { color: #8a8a84; font-size: 10px; }
QPushButton#PermButton {
    background: #f7f7f3;
    border: 1px solid #e6e6df;
    border-radius: 9px;
    padding: 7px 10px;
    color: #666660;
    font-size: 10px;
}
QPushButton#PermButton:hover { border-color: #c9c9c2; color: #111111; }
QPushButton#PermButton:checked {
    background: #111111;
    border-color: #111111;
    color: #ffffff;
}
QTextEdit#SummaryBox {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 10px;
    padding: 8px;
    font-size: 12px;
}
QLineEdit#ConstitutionInput {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 9px;
    padding: 7px 9px;
    font-size: 12px;
}
QLineEdit#ConstitutionInput:focus { border-color: #111111; background: #ffffff; }
QListWidget#LearningList {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 10px;
    outline: none;
}
QListWidget#AccountList {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 10px;
    outline: none;
    font-size: 11px;
}
QListWidget#AccountList::item { padding: 7px; border-bottom: 1px solid #eeeeE8; }
QListWidget#AccountList::item:selected { background: #f0f0ea; color: #111111; }
QListWidget#LearningList::item { padding: 7px; border-bottom: 1px solid #eeeeE8; }
QListWidget#LearningList::item:selected { background: #f0f0ea; color: #111111; }
QLabel#DataPath {
    color: #555550;
    font-size: 10px;
    font-family: "Cascadia Mono", Consolas, monospace;
}
QLabel#Crumb {
    color: #9a9a94;
    font-size: 10px;
    font-weight: 600;
}
QLabel#ComposerHint { color: #9a9a94; font-size: 10px; padding: 0 4px; }
QLabel#EmptyTitle {
    font-size: 24px;
    font-weight: 600;
    color: #111111;
}
QLabel#EmptyText { color: #777770; font-size: 13px; }
QLabel#HintKey {
    color: #666660;
    background: #f3f3ee;
    border: 1px solid #e2e2dc;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 10px;
}

QFrame#UserBubble {
    background: #111111;
    border: 1px solid #111111;
    border-radius: 16px;
}
QFrame#UserBubble QLabel { color: #ffffff; }
QFrame#UserBubble QLabel#BubbleRole { color: #b9b9b2; }
QFrame#AssistantBubble {
    background: #ffffff;
    border: 1px solid #e8e8e1;
    border-radius: 16px;
}
QFrame#ErrorBubble {
    background: #fafaf7;
    border: 1px dashed #111111;
    border-radius: 16px;
}
QFrame#PanelCard, QFrame#InputCard {
    background: #ffffff;
    border: 1px solid #e6e6df;
    border-radius: 16px;
}
QLabel#BubbleRole { color: #9a9a94; font-size: 10px; }
QLabel#Status { color: #9a9a94; font-size: 10px; }
QLabel#Muted { color: #9a9a94; font-size: 11px; }
QLabel#SessionTitle {
    font-size: 18px;
    font-weight: 600;
    color: #111111;
}
QLabel#SectionTitle { font-size: 13px; font-weight: 600; color: #111111; }

QLabel#AvatarUser, QLabel#AvatarBot {
    min-width: 28px; max-width: 28px;
    min-height: 28px; max-height: 28px;
    border-radius: 14px;
    font-size: 10px;
    font-weight: 600;
}
QLabel#AvatarUser { background: #e7e7e1; color: #111111; border: 1px solid #dcdcd5; }
QLabel#AvatarBot {
    background: #111111;
    color: #ffffff;
    border: 1px solid #111111;
}

QListWidget#HistoryList, QListWidget#MemoryList, QListWidget#NotesList, QListWidget#PluginList {
    background: transparent;
    border: none;
    outline: none;
}
QListWidget#HistoryList::item { border-radius: 10px; margin: 2px 2px; }
QListWidget#HistoryList::item:hover { background: #f4f4ef; }
QListWidget#HistoryList::item:selected {
    background: #f0f0ea;
    border-left: 2px solid #111111;
}

QWidget#MemoryCard, QFrame#MemoryCard {
    background: #ffffff;
    border: 1px solid #e9e9e2;
    border-radius: 12px;
}
QWidget#MemoryCard:hover, QFrame#MemoryCard:hover { border-color: #cfcfc8; }
QLabel#MemoryContent { color: #111111; font-size: 12px; }
QLabel#MemoryMeta { color: #9a9a94; font-size: 10px; }
QCheckBox#MemCheck::indicator,
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 1px solid #c9c9c2;
    background: #ffffff;
}
QCheckBox#MemCheck::indicator:checked,
QCheckBox::indicator:checked {
    background: #111111;
    border: 1px solid #111111;
}

QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 2px; }
QScrollBar::handle:vertical { background: #d2d2cb; border-radius: 4px; min-height: 28px; }
QScrollBar::handle:vertical:hover { background: #a9a9a2; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 9px; }
QScrollBar::handle:horizontal { background: #d2d2cb; border-radius: 4px; min-width: 28px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QTextBrowser#AnswerBody {
    background: transparent;
    border: none;
    selection-background-color: #dcdcd6;
    font-size: 13px;
}
QTextBrowser#AnswerBody a { color: #111111; text-decoration: underline; }
QTextBrowser#AgentLog {
    background: #fafaf7;
    border: 1px solid #e8e8e1;
    border-radius: 12px;
    padding: 10px;
}
QTextEdit#AgentTask {
    background: #ffffff;
    border: 1px solid #e2e2dc;
    border-radius: 10px;
    padding: 8px;
    selection-background-color: #dcdcd6;
}
QTextEdit#AgentTask:focus { border: 1px solid #111111; }

QFrame#Composer {
    background: #ffffff;
    border: 1px solid #e0e0d9;
    border-radius: 20px;
}
QTextEdit#ComposerEdit {
    background: transparent;
    border: none;
    padding: 4px 6px;
    font-size: 13px;
    selection-background-color: #dcdcd6;
}
QFrame#ToolCard {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-left: 3px solid #111111;
    border-radius: 10px;
}
QFrame#ToolResult {
    background: #f7f7f3;
    border: 1px solid #e9e9e2;
    border-radius: 10px;
}
QLabel#ToolTitle { color: #333333; font-size: 11px; }
QLabel#RunStatus {
    color: #666660;
    background: #f7f7f3;
    border: 1px solid #e8e8e1;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 10px;
}
QLabel#ToolDetail {
    color: #777770;
    font-size: 11px;
    font-family: "Cascadia Mono", Consolas, monospace;
}

QLabel#ContextChip {
    color: #666660;
    background: #f4f4ef;
    border: 1px solid #e7e7e0;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 10px;
}
QLabel#ModelChip, QPushButton#ModelChip {
    color: #111111;
    background: #ffffff;
    border: 1px solid #dcdcd5;
    border-radius: 7px;
    padding: 2px 8px;
    font-size: 10px;
    text-align: left;
}
QPushButton#ModelChip:hover { background: #111111; border-color: #111111; color: #ffffff; }
QPushButton#ModelChip:pressed { background: #2d2d2a; }

QLabel#PetBubble {
    background: #ffffff;
    border: 1px solid #e2e2dc;
    border-radius: 12px;
    color: #111111;
    font-size: 11px;
    padding: 6px 8px;
}

QFrame#NotesListPanel {
    background: #ffffff;
    border-right: 1px solid #ecece6;
}
QFrame#NotesEditorPanel { background: #ffffff; }
QLineEdit#NoteTitle {
    font-size: 18px;
    font-weight: 600;
    padding: 8px 10px;
    border-color: #e7e7e0;
}
QTextEdit#NoteContent {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 10px;
    padding: 10px;
    font-size: 13px;
    selection-background-color: #dcdcd6;
}
QListWidget#NotesList::item {
    border-radius: 9px;
    padding: 8px 10px;
    color: #444440;
}
QListWidget#NotesList::item:selected { background: #f0f0ea; color: #111111; }
QListWidget#NotesList::item:hover { background: #f7f7f3; }

QTabWidget#NoteTabs::pane { border: none; background: transparent; }
QTabWidget#NoteTabs QTabBar::tab {
    background: transparent;
    color: #8a8a84;
    padding: 5px 14px;
    border: none;
    border-bottom: 2px solid transparent;
}
QTabWidget#NoteTabs QTabBar::tab:selected {
    color: #111111;
    border-bottom: 2px solid #111111;
    font-weight: 600;
}
QTextBrowser#NotePreview {
    background: #fafaf7;
    border: 1px solid #e7e7e0;
    border-radius: 10px;
    padding: 12px;
    selection-background-color: #dcdcd6;
}

QWidget#PluginCard {
    background: #ffffff;
    border: 1px solid #e9e9e2;
    border-radius: 12px;
}
QLabel#PluginName { font-weight: 600; color: #111111; font-size: 13px; }

QMenu {
    background: #ffffff;
    border: 1px solid #e4e4dd;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item { padding: 7px 22px; border-radius: 7px; }
QMenu::item:selected { background: #f0f0ea; }
QMenu::separator { height: 1px; background: #edede7; margin: 4px 8px; }

QComboBox, QSpinBox, QDoubleSpinBox {
    background: #ffffff;
    border: 1px solid #e2e2dc;
    border-radius: 9px;
    padding: 6px 8px;
}
QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus { border: 1px solid #111111; }
QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid #e4e4dd;
    selection-background-color: #f0f0ea;
}
QCheckBox { spacing: 8px; }

QDialog { background: #ffffff; }
QDialog#LoginDialog { background: #f5f5f2; }
QFrame#LoginCard {
    background: #ffffff;
    border: 1px solid #e5e5df;
    border-radius: 24px;
}
QLabel#LoginTitle { font-size: 24px; font-weight: 600; color: #111111; }
QLabel#LoginSubtitle { color: #8a8a84; font-size: 11px; }
QLabel#LoginError { color: #111111; font-size: 11px; min-height: 18px; }
QPushButton#LinkButton {
    background: transparent;
    border: none;
    color: #777770;
    font-size: 11px;
    padding: 6px;
}
QPushButton#LinkButton:hover { color: #111111; text-decoration: underline; }
QToolTip {
    background: #111111;
    color: #ffffff;
    border: 1px solid #111111;
    padding: 4px 8px;
}

QPushButton#NavButton {
    background: transparent;
    border: none;
    color: #777770;
    padding: 7px 4px;
    border-radius: 8px;
    font-size: 11px;
}
QPushButton#NavButton:hover { background: #f0f0eb; color: #111111; }
"""


def apply_theme(app) -> None:
    app.setStyleSheet(QSS)


def make_icon(size: int = 64) -> QIcon:
    return QIcon(render_app_icon(size))
