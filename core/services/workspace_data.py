"""UI 与 SQLite Store 之间的数据服务边界。

界面只通过这里读写当前账号的工作区，不再直接调用 Store。
未来可以在这里替换成 ViewModel、缓存或远程实现。
"""

from __future__ import annotations

from core.store import Store


class WorkspaceData:
    def __init__(self, store: Store) -> None:
        self._store = store

    @property
    def data_dir(self):
        return self._store.data_dir

    # ---------------------------------------------------------------- 会话
    def list_sessions(self, search: str = ""):
        return self._store.list_sessions(search)

    def get_session(self, sid: str):
        return self._store.get_session(sid)

    def get_messages(self, sid: str):
        return self._store.get_messages(sid)

    def image_abspath(self, image_path: str):
        return self._store.image_abspath(image_path)

    # ---------------------------------------------------------------- 笔记
    def list_notes(self, search: str = ""):
        return self._store.list_notes(search)

    def get_note(self, note_id: str):
        return self._store.get_note(note_id)

    def add_note(self, title: str, content: str, tags: str = ""):
        return self._store.add_note(title, content, tags)

    def update_note(self, note_id: str, **values):
        return self._store.update_note(note_id, **values)

    def delete_note(self, note_id: str) -> None:
        self._store.delete_note(note_id)

    # ---------------------------------------------------------------- 记忆
    def list_memories(self, search: str = ""):
        return self._store.list_memories(search)

    def add_memory(self, content: str, tags: str = "", source: str = "") -> None:
        self._store.add_memory(content, tags, source)

    # ---------------------------------------------------------------- 统计
    def stats(self) -> dict:
        return {
            "sessions": len(self._store.list_sessions("")),
            "notes": len(self._store.list_notes("")),
            "memories": len(self._store.list_memories("")),
        }
