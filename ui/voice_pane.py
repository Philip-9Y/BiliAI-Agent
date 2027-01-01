"""语音控制页：启动/停止、手动听、模型/阈值/语音设置与审计预览。"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from voice.nlu import ALLOWED_COMMANDS


class VoicePane(QWidget):
    def __init__(self, service, parent=None) -> None:
        super().__init__(parent)
        self.service = service
        self._seen_result = None
        self._notice = ""
        self._poller = QTimer(self)
        self._poller.setInterval(200)
        self._poller.timeout.connect(self._refresh_status)
        self._build_ui()
        self._load_fields()
        self.service.set_confirm(self._confirm_on_ui_thread)
        self._refresh_status()
        self._poller.start()

    def _card(self) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("PanelCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(18, 14, 18, 14)
        layout.setSpacing(8)
        return frame, layout

    def _row(self, grid: QGridLayout, row: int, label: str, widget) -> None:
        name = QLabel(label)
        name.setObjectName("Muted")
        grid.addWidget(name, row, 0)
        grid.addWidget(widget, row, 1)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)
        content = QWidget()
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 18, 28, 24)
        layout.setSpacing(12)

        crumb = QLabel("学习工作台  /  语音控制")
        crumb.setObjectName("Crumb")
        title = QLabel("语音控制")
        title.setObjectName("SessionTitle")
        hint = QLabel(
            "可选语音助手：本地优先，敏感命令确认，操作写审计日志。"
            "没有安装音频依赖或自定义唤醒模型时，真实唤醒会明确报错，不会假装已启动。"
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(crumb)
        layout.addWidget(title)
        layout.addWidget(hint)

        status_card, status_layout = self._card()
        self.status_label = QLabel("状态：未启动")
        self.status_label.setObjectName("SectionTitle")
        self.error_label = QLabel("")
        self.error_label.setObjectName("Muted")
        self.error_label.setWordWrap(True)
        self.last_label = QLabel("")
        self.last_label.setObjectName("Muted")
        self.last_label.setWordWrap(True)
        self.mic_level_label = QLabel("麦克风电平：未检测")
        self.mic_level_label.setObjectName("Muted")
        self.transcript_label = QLabel("最近识别：尚未识别")
        self.transcript_label.setObjectName("Muted")
        self.transcript_label.setWordWrap(True)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.error_label)
        status_layout.addWidget(self.last_label)
        status_layout.addWidget(self.mic_level_label)
        status_layout.addWidget(self.transcript_label)

        buttons = QHBoxLayout()
        self.start_btn = QPushButton("开始唤醒")
        self.start_btn.setObjectName("Primary")
        self.start_btn.clicked.connect(self.start_wake)
        self.stop_btn = QPushButton("停止")
        self.stop_btn.setObjectName("Ghost")
        self.stop_btn.clicked.connect(self.stop_voice)
        self.manual_btn = QPushButton("手动听一次")
        self.manual_btn.setObjectName("Ghost")
        self.manual_btn.clicked.connect(self.manual_once)
        self.tts_btn = QPushButton("测试语音反馈")
        self.tts_btn.setObjectName("Ghost")
        self.tts_btn.clicked.connect(self.test_tts)
        self.mic_test_btn = QPushButton("测试麦克风")
        self.mic_test_btn.setObjectName("Ghost")
        self.mic_test_btn.clicked.connect(self.test_microphone)
        for button in (self.start_btn, self.stop_btn, self.manual_btn, self.tts_btn, self.mic_test_btn):
            buttons.addWidget(button)
        buttons.addStretch(1)
        status_layout.addLayout(buttons)
        layout.addWidget(status_card)

        wake_card, wake_layout = self._card()
        wake_title = QLabel("唤醒与 VAD")
        wake_title.setObjectName("SectionTitle")
        wake_layout.addWidget(wake_title)
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        self.engine_combo = QComboBox()
        self.engine_combo.addItems(["openwakeword", "porcupine"])
        self.wake_word_edit = QLineEdit()
        self.wake_model_edit = QLineEdit()
        self.wake_model_edit.setPlaceholderText("OpenWakeWord 自定义“你好助手”模型 .onnx 路径")
        self.porcupine_key_edit = QLineEdit()
        self.porcupine_key_edit.setEchoMode(QLineEdit.Password)
        self.porcupine_keyword_edit = QLineEdit()
        self.porcupine_keyword_edit.setPlaceholderText("Porcupine 自定义中文关键词 .ppn 路径")
        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(0.1, 0.99)
        self.threshold_spin.setSingleStep(0.05)
        self.vad_spin = QDoubleSpinBox()
        self.vad_spin.setRange(0.005, 0.2)
        self.vad_spin.setSingleStep(0.005)
        self.vad_spin.setDecimals(3)
        self.silence_spin = QSpinBox()
        self.silence_spin.setRange(200, 3000)
        self.silence_spin.setSingleStep(100)
        self.silence_spin.setSuffix(" ms")
        self._row(grid, 0, "唤醒引擎", self.engine_combo)
        self._row(grid, 1, "唤醒词", self.wake_word_edit)
        self._row(grid, 2, "OpenWakeWord 模型", self.wake_model_edit)
        self._row(grid, 3, "Porcupine AccessKey", self.porcupine_key_edit)
        self._row(grid, 4, "Porcupine 关键词", self.porcupine_keyword_edit)
        self._row(grid, 5, "唤醒阈值（高=少误唤醒）", self.threshold_spin)
        self._row(grid, 6, "VAD 能量阈值", self.vad_spin)
        self._row(grid, 7, "静音结束", self.silence_spin)
        wake_layout.addLayout(grid)
        layout.addWidget(wake_card)

        asr_card, asr_layout = self._card()
        asr_title = QLabel("识别与语音反馈")
        asr_title.setObjectName("SectionTitle")
        asr_layout.addWidget(asr_title)
        asr_grid = QGridLayout()
        asr_grid.setColumnStretch(1, 1)
        self.asr_combo = QComboBox()
        self.asr_combo.addItems(["local", "cloud", "hybrid"])
        self.local_model_edit = QLineEdit()
        self.cloud_url_edit = QLineEdit()
        self.cloud_url_edit.setPlaceholderText("可选，OpenAI 兼容 ASR 地址")
        self.cloud_key_edit = QLineEdit()
        self.cloud_key_edit.setEchoMode(QLineEdit.Password)
        self.tts_check = QCheckBox("启用 TTS 语音反馈")
        self.tts_rate_spin = QSpinBox()
        self.tts_rate_spin.setRange(80, 320)
        self._row(asr_grid, 0, "ASR 来源", self.asr_combo)
        self._row(asr_grid, 1, "本地模型", self.local_model_edit)
        self._row(asr_grid, 2, "云端 ASR 地址", self.cloud_url_edit)
        self._row(asr_grid, 3, "云端 ASR Key", self.cloud_key_edit)
        self._row(asr_grid, 4, "TTS", self.tts_check)
        self._row(asr_grid, 5, "TTS 语速", self.tts_rate_spin)
        asr_layout.addLayout(asr_grid)
        layout.addWidget(asr_card)

        device_card, device_layout = self._card()
        dev_title = QLabel("设备与保存")
        dev_title.setObjectName("SectionTitle")
        device_layout.addWidget(dev_title)
        dev_row = QHBoxLayout()
        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(280)
        self.device_refresh_btn = QPushButton("刷新设备")
        self.device_refresh_btn.setObjectName("Ghost")
        self.device_refresh_btn.clicked.connect(self.refresh_devices)
        self.save_btn = QPushButton("保存设置")
        self.save_btn.setObjectName("Primary")
        self.save_btn.clicked.connect(self.save_settings)
        self.open_data_btn = QPushButton("打开语音数据目录")
        self.open_data_btn.setObjectName("Ghost")
        self.open_data_btn.clicked.connect(self.open_data_dir)
        for widget in (self.device_combo, self.device_refresh_btn, self.save_btn, self.open_data_btn):
            dev_row.addWidget(widget)
        device_layout.addLayout(dev_row)
        self.whitelist_label = QLabel("命令白名单：" + " / ".join(sorted(ALLOWED_COMMANDS)))
        self.whitelist_label.setObjectName("Muted")
        self.whitelist_label.setWordWrap(True)
        device_layout.addWidget(self.whitelist_label)
        layout.addWidget(device_card)

        audit_card, audit_layout = self._card()
        audit_header = QHBoxLayout()
        audit_title = QLabel("最近语音审计")
        audit_title.setObjectName("SectionTitle")
        self.audit_refresh_btn = QPushButton("刷新")
        self.audit_refresh_btn.setObjectName("Ghost")
        self.audit_refresh_btn.clicked.connect(self.refresh_audit)
        audit_header.addWidget(audit_title)
        audit_header.addStretch(1)
        audit_header.addWidget(self.audit_refresh_btn)
        audit_layout.addLayout(audit_header)
        self.audit_text = QTextEdit()
        self.audit_text.setReadOnly(True)
        self.audit_text.setMaximumHeight(200)
        self.audit_text.setPlaceholderText("还没有语音操作记录。")
        audit_layout.addWidget(self.audit_text)
        layout.addWidget(audit_card)
        layout.addStretch(1)

    def refresh(self) -> None:
        self._refresh_status()
        self.refresh_audit()

    def _load_fields(self) -> None:
        cfg = self.service.config
        self.engine_combo.setCurrentText(cfg.wake_engine)
        self.wake_word_edit.setText(cfg.wake_word)
        self.wake_model_edit.setText(cfg.wake_model_path)
        self.porcupine_key_edit.setText(cfg.porcupine_access_key)
        self.porcupine_keyword_edit.setText(cfg.porcupine_keyword_path)
        self.threshold_spin.setValue(float(cfg.wake_threshold))
        self.vad_spin.setValue(float(cfg.vad_threshold))
        self.silence_spin.setValue(int(cfg.vad_silence_ms))
        self.asr_combo.setCurrentText(cfg.asr_provider)
        self.local_model_edit.setText(cfg.local_asr_model)
        self.cloud_url_edit.setText(cfg.cloud_asr_url)
        self.cloud_key_edit.setText(cfg.cloud_asr_key)
        self.tts_check.setChecked(bool(cfg.tts_enabled))
        self.tts_rate_spin.setValue(int(cfg.tts_rate))
        self.refresh_devices()

    def _save_fields(self) -> None:
        cfg = self.service.config
        cfg.wake_engine = self.engine_combo.currentText()
        cfg.wake_word = self.wake_word_edit.text().strip() or "你好助手"
        cfg.wake_model_path = self.wake_model_edit.text().strip()
        cfg.porcupine_access_key = self.porcupine_key_edit.text().strip()
        cfg.porcupine_keyword_path = self.porcupine_keyword_edit.text().strip()
        cfg.wake_threshold = float(self.threshold_spin.value())
        cfg.vad_threshold = float(self.vad_spin.value())
        cfg.vad_silence_ms = int(self.silence_spin.value())
        cfg.asr_provider = self.asr_combo.currentText()
        cfg.local_asr_model = self.local_model_edit.text().strip() or "small"
        cfg.cloud_asr_url = self.cloud_url_edit.text().strip()
        cfg.cloud_asr_key = self.cloud_key_edit.text().strip()
        cfg.tts_enabled = self.tts_check.isChecked()
        cfg.tts_rate = int(self.tts_rate_spin.value())
        selected_device = self.device_combo.currentData()
        cfg.input_device = str(selected_device or "")
        cfg.save()

    def save_settings(self) -> None:
        self._save_fields()
        self.last_label.setText("设置已保存。")
        self._refresh_status()

    def refresh_devices(self) -> None:
        self.device_combo.clear()
        self.device_combo.addItem("系统默认", "")
        choices = self.service.list_input_device_choices()
        for index, label in choices:
            self.device_combo.addItem(label, str(index))
        if not choices:
            self.device_combo.addItem("未检测到输入设备（点击刷新）", "")
        wanted = str(self.service.config.input_device or "").strip()
        if wanted:
            index = self.device_combo.findData(wanted)
            if index < 0 and not wanted.isdigit():
                # Migrate old configs that stored an ambiguous device name.
                for i in range(self.device_combo.count()):
                    if wanted in self.device_combo.itemText(i):
                        index = i
                        break
            if index >= 0:
                self.device_combo.setCurrentIndex(index)

    def start_wake(self) -> None:
        self._save_fields()
        cfg = self.service.config
        if cfg.wake_engine == "porcupine":
            if not cfg.porcupine_access_key or not cfg.porcupine_keyword_path:
                self._notice = (
                    "无法开始唤醒：Porcupine 需要 AccessKey 和自定义中文 .ppn 关键词。"
                    "没有模型时请点「手动听一次」。"
                )
                self.error_label.setText(self._notice)
                return
        elif not cfg.wake_model_path:
            self._notice = (
                "无法开始唤醒：请先填写自定义“你好助手”的 OpenWakeWord 模型路径。"
                "没有模型时请点「手动听一次」。"
            )
            self.error_label.setText(self._notice)
            return
        self._notice = ""
        cfg.enabled = True
        cfg.save()
        self.service.start_wake()
        self._refresh_status()

    def stop_voice(self) -> None:
        self.service.config.enabled = False
        try:
            self.service.config.save()
        except OSError:
            pass
        self.service.stop()
        self._refresh_status()

    def manual_once(self) -> None:
        self._save_fields()
        self.service.start_manual_once()
        self._refresh_status()

    def test_tts(self) -> None:
        self._save_fields()
        try:
            self.service.test_tts("语音控制测试")
            self._notice = "TTS 调用完成。"
            self.last_label.setText(self._notice)
        except Exception as exc:  # noqa: BLE001
            self._notice = f"TTS 失败：{exc}"
            self.error_label.setText(self._notice)

    def test_microphone(self) -> None:
        try:
            info = self.service.probe_microphone(1.0)
            self.mic_level_label.setText(
                f"麦克风电平：{info['percent']:.1f}% / RMS {info['rms']:.4f} / "
                f"峰值 {info['peak']:.3f}（{info['device']}，{info['seconds']:.1f}s）"
            )
            self.error_label.setText("")
            self._notice = "麦克风测试完成：说话时电平应明显升高；一直为 0 或报错请换输入设备或检查系统麦克风权限。"
            self.last_label.setText(self._notice)
        except Exception as exc:  # noqa: BLE001
            self.mic_level_label.setText("麦克风电平：测试失败")
            self._notice = f"麦克风失败：{exc}"
            self.error_label.setText(self._notice)

    def refresh_audit(self) -> None:
        rows = self.service.audit_tail(20)
        lines = []
        for row in rows:
            command = row.get("command") or ""
            args = row.get("args")
            arg_text = ""
            if isinstance(args, dict) and args:
                arg_text = json.dumps(args, ensure_ascii=False)[:180]
            lines.append(f"{row.get('ts', '')}  {row.get('event', '')}  {command} {arg_text}".strip())
        self.audit_text.setPlainText("\n".join(lines) or "暂无语音审计记录。")

    def open_data_dir(self) -> None:
        path = Path(self.service.config.data_dir)
        path.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _refresh_status(self) -> None:
        state = self.service.state
        labels = {
            "idle": "未启动", "wake": "待命（等待唤醒）", "listening": "请说话",
            "recognizing": "识别中", "executing": "执行中", "starting": "启动中",
            "error": "启动失败",
        }
        self.status_label.setText("状态：" + labels.get(state, state))
        self.error_label.setText(f"错误：{self.service.error}" if self.service.error else self._notice)
        self.mic_level_label.setText(
            f"麦克风实时电平：{min(100.0, self.service.mic_rms / 0.15 * 100):.0f}% "
            f"(RMS {self.service.mic_rms:.4f})"
        )
        transcript = getattr(self.service, "last_transcript", "")
        self.transcript_label.setText("最近识别：" + (transcript or "尚未识别"))
        result = self.service.last_result
        if result is not None and result is not self._seen_result:
            self._seen_result = result
            self.last_label.setText(("成功：" if result.ok else "失败：") + result.message)
            self.refresh_audit()
        if state in {"idle", "error"} and self.service.config.enabled and state == "idle":
            pass

    def _confirm_on_ui_thread(self, intent) -> bool:
        from PySide6.QtWidgets import QMessageBox

        event = threading.Event()
        result = {"allow": False}

        def ask() -> None:
            answer = QMessageBox.question(
                None,
                "语音命令确认",
                f"确认执行：{intent.name}\n参数：{intent.public()['args']}",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            result["allow"] = answer == QMessageBox.Yes
            event.set()

        QTimer.singleShot(0, ask)
        event.wait(timeout=30)
        return result["allow"]
