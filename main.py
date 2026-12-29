"""ЛР № 4: моделирование, обработка и защищённое хранение."""

import argparse
import sqlite3
import sys
from pathlib import Path

from sensor import DURATION_S, SOURCE_RATE_HZ, generate_signal
from acquisition import receive_signal, sample_signal
from processing import quantize_signal, moving_average
from visualization import plot_signals, plot_history
from cryptography.fernet import InvalidToken
from security import load_cipher
from storage import (initialize, save_session, list_sessions, load_session,
                     inspect_encrypted, check_integrity)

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


def print_measurements(quantized, filtered):
    print(" t (s) |       raw_c |  filtered_c")
    print("-----------------------------------")
    for (t, raw), (_, smooth) in zip(quantized[:10], filtered[:10]):
        print(f"{t:6.1f} | {raw:11.4f} | {smooth:11.4f}")


def run_cli():
    parser = argparse.ArgumentParser(description="Server temperature monitor")
    parser.add_argument("--no-show", action="store_true",
                        help="Save figures without opening windows")
    parser.add_argument("--output-dir", type=Path, default=Path("plots"),
                        help="Directory for PNG figures")
    parser.add_argument("--db", type=Path, default=Path("data/temperature.sqlite3"),
                        help="Path to SQLite database")
    parser.add_argument("--key", type=Path, default=Path("secrets/fernet.key"),
                        help="Path to separate Fernet key file")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--list", action="store_true", help="List stored sessions")
    actions.add_argument("--history", type=int, metavar="ID",
                         help="Read and plot a stored session")
    actions.add_argument("--inspect", type=int, metavar="ID",
                         help="Show encrypted SQLite BLOBs without the key")
    args = parser.parse_args()
    if args.db.resolve() == args.key.resolve():
        raise ValueError("Database and key must be separate files")
    if args.list:
        print(" ID | UTC start time | Measurements | Sensor")
        for session in list_sessions(args.db):
            print(f"{session['id']:3} | {session['started_at']} | "
                  f"{session['sample_count']:12} | {session['name']}")
        return
    if args.inspect is not None:
        rows = inspect_encrypted(args.db, args.inspect)
        if not rows:
            raise ValueError("No measurements for this session")
        print(f"SQLite encrypted measurements | Session {args.inspect}")
        for row in rows:
            print(f"index={row['sample_index']}; type={row['data_type']}; "
                  f"bytes={row['size']}; token={row['encrypted_payload'].decode('ascii')}")
        if not check_integrity(args.db):
            raise ValueError("SQLite integrity check failed")
        print("SQLite integrity / foreign keys: OK")
        return
    if args.history is not None:
        cipher = load_cipher(args.key)
        session, quantized, filtered = load_session(args.db, cipher, args.history)
        print(f"Decrypted session {session['id']} | {session['started_at']}")
        print(f"Recovered measurements: {len(quantized)}")
        print_measurements(quantized, filtered)
        plot_history(quantized, filtered, session, args.output_dir, show=not args.no_show)
        return
    # Если БД уже существует, не создавать новый ключ взамен потерянного.
    cipher = load_cipher(args.key, create=not args.db.exists())
    initialize(args.db)
    buffer, sampled, quantized, filtered = run_session()
    print("SERVER TEMPERATURE MONITOR | LAB 4")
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
    session_id = save_session(args.db, cipher, quantized, filtered,
                              SAMPLE_RATE_HZ, WINDOW_SIZE, QUANTIZATION_STEP)
    _, restored_q, restored_f = load_session(args.db, cipher, session_id)
    if restored_q != quantized or restored_f != filtered:
        raise ValueError("Round-trip verification failed")
    if not check_integrity(args.db):
        raise ValueError("SQLite integrity check failed")
    print()
    print(f"Database: {args.db.resolve()}")
    print(f"Session ID: {session_id}; encrypted measurements: {len(quantized)}")
    print("Encryption / decryption round-trip: OK (all values match)")
    print("SQLite integrity / foreign keys: OK")
    print(f"Figures: {args.output_dir.resolve()}")
    plot_signals(buffer, sampled, quantized, filtered,
                 QUANTIZATION_STEP, args.output_dir, show=not args.no_show)


def main():
    try:
        run_cli()
        return 0
    except InvalidToken:
        print("ERROR: wrong key or damaged Fernet token", file=sys.stderr)
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
