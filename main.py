"""ЛР № 3: моделирование, квантование, обработка и визуализация."""

import argparse
from pathlib import Path

from sensor import DURATION_S, SOURCE_RATE_HZ, generate_signal
from acquisition import receive_signal, sample_signal
from processing import quantize_signal, moving_average
from visualization import plot_signals

SAMPLE_RATE_HZ = 1
QUANTIZATION_STEP = 0.1
WINDOW_SIZE = 5


def run_session():
    source = generate_signal(DURATION_S, SOURCE_RATE_HZ)
    buffer = receive_signal(source)
    sampled = sample_signal(buffer, SOURCE_RATE_HZ, SAMPLE_RATE_HZ)
    quantized = quantize_signal(sampled, QUANTIZATION_STEP)
    filtered = moving_average(quantized, WINDOW_SIZE)
    return buffer, sampled, quantized, filtered


def main():
    parser = argparse.ArgumentParser(description="Server temperature monitor")
    parser.add_argument("--no-show", action="store_true",
                        help="Save figures without opening windows")
    parser.add_argument("--output-dir", type=Path, default=Path("plots"),
                        help="Directory for PNG figures")
    args = parser.parse_args()
    buffer, sampled, quantized, filtered = run_session()
    print("SERVER TEMPERATURE MONITOR | LAB 3")
    print(f"Duration: {DURATION_S} s; source: {SOURCE_RATE_HZ} Hz; "
          f"sampling: {SAMPLE_RATE_HZ} Hz")
    print(f"Quantization: {QUANTIZATION_STEP} C; SMA window: {WINDOW_SIZE}")
    print(f"Received / buffered: {len(buffer)}")
    print(f"Sampled:             {len(sampled)}")
    print(f"Quantized:           {len(quantized)}")
    print(f"Filtered:            {len(filtered)}")
    print(f"Model time: {buffer[0][0]:.1f} .. {buffer[-1][0]:.1f} s")
    print(f"Sample time: {sampled[0][0]:.1f} .. {sampled[-1][0]:.1f} s")
    max_error = max(abs(raw - q) for (_, raw), (_, q)
                    in zip(sampled, quantized))
    print(f"Max quantization error: {max_error:.6f} C")
    print()
    print(" t (s) | sampled C | quantized C |    SMA C")
    print("-------------------------------------------")
    for (t, raw), (_, q), (_, smooth) in zip(
            sampled[:10], quantized[:10], filtered[:10]):
        print(f"{t:6.1f} | {raw:9.4f} | {q:11.4f} | {smooth:8.4f}")
    print(f"Figures: {args.output_dir.resolve()}")
    plot_signals(buffer, sampled, quantized, filtered,
                 QUANTIZATION_STEP, args.output_dir, show=not args.no_show)


if __name__ == "__main__":
    main()
