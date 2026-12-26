"""ЛР № 2: запуск сеанса моделирования и обработка сигнала."""

from sensor import DURATION_S, SOURCE_RATE_HZ, generate_signal
from acquisition import receive_signal, sample_signal
from processing import moving_average

SAMPLE_RATE_HZ = 1
WINDOW_SIZE = 5


def run_session():
    source = generate_signal(DURATION_S, SOURCE_RATE_HZ)
    buffer = receive_signal(source)
    sampled = sample_signal(buffer, SOURCE_RATE_HZ, SAMPLE_RATE_HZ)
    filtered = moving_average(sampled, WINDOW_SIZE)
    return buffer, sampled, filtered


def main():
    buffer, sampled, filtered = run_session()
    print("SERVER TEMPERATURE MONITOR | LAB 2")
    print(f"Duration: {DURATION_S} s; source: {SOURCE_RATE_HZ} Hz; "
          f"sampling: {SAMPLE_RATE_HZ} Hz; SMA window: {WINDOW_SIZE}")
    print(f"Received / buffered: {len(buffer)}")
    print(f"Sampled:             {len(sampled)}")
    print(f"Filtered:            {len(filtered)}")
    print(f"Model time: {buffer[0][0]:.1f} .. {buffer[-1][0]:.1f} s")
    print(f"Sample time: {sampled[0][0]:.1f} .. {sampled[-1][0]:.1f} s")
    print()
    print(" t (s) |    raw C |    SMA C")
    print("----------------------------")
    for (t, raw), (_, smooth) in zip(sampled[:10], filtered[:10]):
        print(f"{t:6.1f} | {raw:8.4f} | {smooth:8.4f}")


if __name__ == "__main__":
    main()
