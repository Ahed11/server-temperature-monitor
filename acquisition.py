"""Приём виртуального сигнала, буферизация и синхронизация выборки."""


def receive_signal(source):
    """Принять последовательность пар (t, T) в буфер текущего сеанса."""
    buffer = []
    for point in source:
        buffer.append(point)
    return buffer


def sample_signal(buffer, source_rate_hz, sample_rate_hz):
    """Взять каждый k-й отсчёт, начиная с нулевого; k = f_gen / f_sample."""
    if (type(source_rate_hz) is not int or type(sample_rate_hz) is not int
            or source_rate_hz <= 0 or sample_rate_hz <= 0
            or source_rate_hz % sample_rate_hz != 0):
        raise ValueError("Частота выборки должна быть положительным целым "
                         "делителем частоты генератора.")
    step = source_rate_hz // sample_rate_hz
    return buffer[::step]
