"""Предварительная обработка температурного сигнала."""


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
