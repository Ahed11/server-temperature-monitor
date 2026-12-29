import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from acquisition import receive_signal, sample_signal
from main import run_session
from processing import quantize_signal, moving_average
from sensor import generate_signal, temperature


class PipelineTests(unittest.TestCase):
    def test_model_value(self):
        self.assertAlmostEqual(temperature(0), 24.0)
        self.assertAlmostEqual(temperature(50), 24.0)

    def test_generator_time(self):
        points = list(generate_signal())
        self.assertEqual(len(points), 1200)
        for i, (t, _) in enumerate(points):
            self.assertAlmostEqual(t, i / 10)
        self.assertAlmostEqual(points[-1][0], 119.9)

    def test_receive(self):
        self.assertEqual(receive_signal(iter([(0, 24), (1, 25)])),
                         [(0, 24), (1, 25)])
        self.assertEqual(receive_signal(iter([])), [])

    def test_sampling(self):
        buffer = receive_signal(generate_signal())
        sampled = sample_signal(buffer, 10, 1)
        self.assertEqual(len(sampled), 120)
        self.assertEqual(sampled, [buffer[i] for i in range(0, 1200, 10)])
        self.assertEqual([t for t, _ in sampled], list(range(120)))

    def test_moving_average(self):
        points = list(enumerate([1, 2, 3, 4, 5, 6]))
        self.assertEqual(moving_average(points, 5),
                         list(enumerate([1, 1.5, 2, 2.5, 3, 4])))
        self.assertEqual(moving_average([], 5), [])
        self.assertEqual(moving_average(points, 1), points)

    def test_quantization(self):
        points = [(0, 24.04), (1, 24.06), (2, 24.94), (3, 25.0)]
        result = quantize_signal(points, 0.1)
        self.assertEqual([t for t, _ in result], [0, 1, 2, 3])
        for (_, value), expected in zip(result, [24.0, 24.1, 24.9, 25.0]):
            self.assertAlmostEqual(value, expected)
        self.assertEqual(quantize_signal([], 0.1), [])

    def test_pipeline(self):
        buffer, sampled, quantized, filtered = run_session()
        self.assertEqual((len(buffer), len(sampled), len(quantized), len(filtered)),
                         (1200, 120, 120, 120))
        for i, (t, y) in enumerate(filtered):
            self.assertEqual(t, sampled[i][0])
            self.assertEqual(t, quantized[i][0])
            self.assertAlmostEqual(quantized[i][1] / 0.1,
                                   round(quantized[i][1] / 0.1))
            self.assertLessEqual(abs(sampled[i][1] - quantized[i][1]),
                                 0.05 + 1e-10)
            values = [v for _, v in quantized[max(0, i - 4):i + 1]]
            self.assertAlmostEqual(y, sum(values) / len(values))

    def test_plot_export(self):
        project_dir = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as output:
            result = subprocess.run(
                [sys.executable, str(project_dir / "main.py"),
                 "--no-show", "--output-dir", output,
                 "--db", str(Path(output) / "test.sqlite3"),
                 "--key", str(Path(output) / "test.key")],
                cwd=project_dir, check=True, capture_output=True, text=True)
            self.assertIn("Quantized:           120", result.stdout)
            for name in ("signal_overview.png", "quantization_detail.png"):
                data = (Path(output) / name).read_bytes()
                self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
                self.assertGreater(len(data), 1000)

    def test_invalid_parameters(self):
        for duration, rate in [(0, 10), (120, 0), (-1, 10), (120, 0.5)]:
            with self.assertRaises(ValueError):
                list(generate_signal(duration, rate))
        for src, dst in [(10, 0), (10, 3), (10, 20), (0, 1), (10, 1.5)]:
            with self.assertRaises(ValueError):
                sample_signal([], src, dst)
        for step in (0, -0.1, float("inf"), float("nan"), True, "0.1"):
            with self.assertRaises(ValueError):
                quantize_signal([], step)
        for window in (0, -1, 2.5):
            with self.assertRaises(ValueError):
                moving_average([], window)


if __name__ == "__main__":
    unittest.main()
