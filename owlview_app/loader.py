"""미리 읽기 — 지금 그림을 먼저, 넘기는 방향의 앞쪽 그림을 뒤이어 읽어 둔다.

결과는 작업 스레드에서 on_ready(번호, Picture 또는 예외)로 알린다. 화면은 Qt 신호로 받아 쓴다.
"""
from __future__ import annotations

import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QSize

from .decode import Picture, decode

BUDGET = 512 << 20


class Loader:
    def __init__(self, source, on_ready, workers: int = 3, budget: int = BUDGET):
        self.source, self.on_ready, self.budget = source, on_ready, budget
        self._pool = ThreadPoolExecutor(workers, thread_name_prefix="decode")
        self._lock = threading.Lock()
        self._done: OrderedDict[tuple, Picture] = OrderedDict()
        self._bytes = 0
        self._pending: dict[tuple, object] = {}
        self._closed = False

    @staticmethod
    def _key(i: int, box: QSize | None):
        return i, (box.width(), box.height()) if box else None

    def get(self, i: int, box: QSize | None) -> Picture | None:
        with self._lock:
            pic = self._done.get(self._key(i, box))
            if pic:
                self._done.move_to_end(self._key(i, box))
            return pic

    def request(self, current: list[int], box: QSize | None, direction: int = 1, ahead: int = 3, behind: int = 1):
        """current(두 쪽 보기면 둘)를 먼저, 이어서 앞뒤를 읽는다. 이제 필요 없는 대기 작업은 버린다."""
        d = 1 if direction >= 0 else -1
        edge, back = (max(current), min(current)) if d > 0 else (min(current), max(current))
        want = list(current) + [edge + d * k for k in range(1, ahead + 1)] + [back - d * k for k in range(1, behind + 1)]
        keys = [self._key(i, box) for i in want if 0 <= i < len(self.source.names)]
        with self._lock:
            if self._closed:
                return
            for k in [k for k in self._pending if k not in keys]:
                if self._pending[k].cancel():
                    del self._pending[k]
            # 아직 시작하지 않은 작업은 새 우선순위로 다시 줄 세운다
            for k in keys:
                f = self._pending.get(k)
                if f is not None and f.cancel():
                    del self._pending[k]
            for k in keys:
                if k not in self._done and k not in self._pending:
                    self._pending[k] = self._pool.submit(self._work, k, box)

    def _work(self, key, box):
        try:
            result = decode(self.source.read(key[0]), box)
        except Exception as ex:
            result = ex
        with self._lock:
            self._pending.pop(key, None)
            if self._closed:
                return
            if isinstance(result, Picture):
                self._done[key] = result
                self._bytes += result.image.sizeInBytes()
                while self._bytes > self.budget and len(self._done) > 1:
                    _, old = self._done.popitem(last=False)
                    self._bytes -= old.image.sizeInBytes()
        self.on_ready(key[0], result)

    def close(self):
        with self._lock:
            self._closed = True
            self._pending.clear()
            self._done.clear()
        self._pool.shutdown(wait=True, cancel_futures=True)
