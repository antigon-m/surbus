"""Небольшой TTL-кэш для результатов расчёта статистики движения.

Расчёт статистики по истории GPS-наблюдений — самая тяжёлая операция сервиса:
каждый запрос читает десятки тысяч меток, определяет прибытия по геозонам и
считает отклонения от медианного интервала. Коллектор обновляет историю раз в
несколько секунд, поэтому повторные запросы (смена фильтров, повторное
открытие панели, детализация ячейки матрицы) могут переиспользовать уже
посчитанные посещения и готовые ответы.

Кэш живёт в памяти процесса: он не разделяется между воркерами, но этого
достаточно, чтобы убрать повторные расчёты в пределах одного процесса. Время
жизни настраивается ``SURBUS_ANALYTICS__CACHE_TTL_S``; значение ``0``
отключает кэширование.
"""

import time


class TTLCache[K, V]:
    """Кэш с временем жизни записей и ограничением числа элементов."""

    def __init__(self, max_items: int) -> None:
        self._max_items = max(1, max_items)
        self._data: dict[K, tuple[float, V]] = {}

    def get(self, key: K) -> V | None:
        """Вернуть значение, если запись ещё жива, иначе ``None``."""

        item = self._data.get(key)
        if item is None:
            return None
        expires_at, value = item
        if expires_at <= time.monotonic():
            del self._data[key]
            return None
        return value

    def put(self, key: K, value: V, ttl_s: float) -> None:
        """Сохранить значение на ``ttl_s`` секунд (``<= 0`` — не сохранять)."""

        if ttl_s <= 0:
            return
        now = time.monotonic()
        self._data[key] = (now + ttl_s, value)
        if len(self._data) > self._max_items:
            self._prune(now)

    def clear(self) -> None:
        """Удалить все записи."""

        self._data.clear()

    def _prune(self, now: float) -> None:
        expired = [key for key, (expires_at, _) in self._data.items() if expires_at <= now]
        for key in expired:
            del self._data[key]
        while len(self._data) > self._max_items:
            del self._data[next(iter(self._data))]
