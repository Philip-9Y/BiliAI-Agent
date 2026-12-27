"""记忆整理与记忆卡片操作。"""

from __future__ import annotations


class MemoryFlowMixin:
    def consolidate_memories(self) -> None:
        if self._consolidating:
            self.toast.emit("正在整理记忆，请稍候")
            return
        if not self.config.api_key:
            self.open_settings()
            if not self.config.api_key:
                return
        session_ids = self.store.get_session_ids(20)
        if not session_ids:
            self.toast.emit("还没有问答记录，先聊几句再整理")
            return
        self._consolidating = True
        self.memory_status.emit("正在整理最近的对话…")

        def work() -> None:
            result = self.memory.consolidate(session_ids)
            self._consolidation_done.emit(result)

        import threading

        threading.Thread(target=work, daemon=True, name="memory-consolidate").start()

    def _on_consolidation_done(self, result) -> None:
        self._consolidating = False
        error = result.get("error")
        if error:
            self.memory_status.emit(f"整理失败：{error}")
            self.toast.emit(f"记忆整理失败：{error}")
            return
        added = result.get("added", 0)
        merged = result.get("merged", 0)
        self.memory_status.emit(f"已整理：新增 {added} 条，合并 {merged} 条")
        self.memory_changed.emit()
        self.toast.emit(f"记忆已更新：新增 {added} 条，合并 {merged} 条")

    def toggle_memory(self, memory_id: str, enabled: bool) -> None:
        self.store.update_memory(memory_id, enabled=enabled)
        self.memory_changed.emit()

    def delete_memory(self, memory_id: str) -> None:
        self.store.delete_memory(memory_id)
        self.memory_changed.emit()

    def update_memory(self, memory_id: str, content: str, tags: str) -> None:
        if content.strip():
            self.store.update_memory(memory_id, content=content.strip(), tags=tags.strip())
            self.memory_changed.emit()

    def create_note_from_message(self, title: str, content: str) -> None:
        if not content.strip():
            return
        note_id = self.store.add_note(title or "学习笔记", content, tags="")
        self.main.show_notes(select=note_id)
        self.toast.emit("已保存到笔记")
