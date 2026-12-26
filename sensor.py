"""Математическая модель виртуального датчика температуры."""

from math import sin, tau

DURATION_S = 120
SOURCE_RATE_HZ = 10
BASE_C = 24.0
HARMONICS = ((1.5, 0.01), (0.7, 0.05), (0.2, 0.2))


def temperature(t):
    """Температура, °C, в момент модельного времени t, с."""
    return BASE_C + sum(a * sin(tau * f * t) for a, f in HARMONICS)


def generate_signal(duration_s=DURATION_S, rate_hz=SOURCE_RATE_HZ):
    """Генератор пар (время в секундах, температура в °C)."""
    if type(duration_s) is not int or duration_s <= 0:
        raise ValueError("Длительность должна быть целым положительным числом.")
    if type(rate_hz) is not int or rate_hz <= 0:
        raise ValueError("Частота генератора должна быть целым положительным числом.")
    for i in range(duration_s * rate_hz):
        t = i / rate_hz
        yield t, temperature(t)
