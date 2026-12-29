"""Предварительная обработка температурного сигнала."""

from math import isfinite


def quantize_signal(samples, step):
    """Округлить температуру до ближайшего уровня с шагом step."""
    if (isinstance(step, bool) or not isinstance(step, (int, float))
            or not isfinite(step) or step <= 0):
        raise ValueError("Шаг квантования должен быть конечным положительным числом.")
    return [(t, round(value / step) * step) for t, value in samples]


def moving_average(samples, window_size):
    """Причинное скользящее среднее; в начале окно короче."""
    if type(window_size) is not int or window_size <= 0:
        raise ValueError("Размер окна должен быть целым положительным числом.")
    filtered = []
    for i, (t, _) in enumerate(samples):
        window = samples[max(0, i - window_size + 1):i + 1]
        mean = sum(value for _, value in window) / len(window)
        filtered.append((t, mean))
    return filtered
