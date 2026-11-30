import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from archive_format import HEADER


PROJECT_DIR = Path(__file__).resolve().parent
MAIN = PROJECT_DIR / "main.py"


class CompressionTests(unittest.TestCase):
    def run_program(self, *arguments):
        return subprocess.run(
            [sys.executable, str(MAIN), *map(str, arguments)],
            capture_output=True,
            text=True,
            cwd=PROJECT_DIR,
        )

    def test_round_trip_with_different_files_and_workers(self):
        cases = [
            ("empty", b"", 1),
            ("small", b"Hello, parallel compression!", 2),
            ("binary_multiple_chunks", os.urandom(2 * 1024 * 1024 + 17), 4),
        ]

        for name, original_data, workers in cases:
            with self.subTest(name=name, workers=workers):
                with tempfile.TemporaryDirectory() as folder:
                    folder = Path(folder)
                    original = folder / "input.bin"
                    archive = folder / "output.pfc"
                    restored = folder / "restored.bin"
                    original.write_bytes(original_data)

                    result = self.run_program(
                        "compress", original, archive,
                        "--workers", workers,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)

                    result = self.run_program(
                        "decompress", archive, restored,
                        "--workers", workers,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(restored.read_bytes(), original_data)

    def test_existing_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            original = folder / "input.txt"
            archive = folder / "existing.pfc"
            original.write_bytes(b"test")
            archive.write_bytes(b"keep this")

            result = self.run_program("compress", original, archive)

            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(archive.read_bytes(), b"keep this")

    def test_invalid_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            invalid = folder / "invalid.pfc"
            restored = folder / "restored.txt"
            invalid.write_bytes(b"not a PFC archive")

            result = self.run_program("decompress", invalid, restored)

            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(restored.exists())

    def test_corrupted_chunk_is_detected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            original = folder / "input.txt"
            archive = folder / "output.pfc"
            restored = folder / "restored.txt"
            original.write_bytes(b"Important data " * 100)

            result = self.run_program("compress", original, archive)
            self.assertEqual(result.returncode, 0, result.stderr)

            damaged = bytearray(archive.read_bytes())
            damaged[-1] ^= 1
            archive.write_bytes(damaged)

            result = self.run_program("decompress", archive, restored)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(restored.exists())
    def test_wrong_checksum_removes_output(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            original = folder / "input.txt"
            archive = folder / "output.pfc"
            restored = folder / "restored.txt"
            original.write_bytes(b"Checksum test data" * 100)

            result = self.run_program("compress", original, archive)
            self.assertEqual(result.returncode, 0, result.stderr)

            damaged = bytearray(archive.read_bytes())
            damaged[HEADER.size - 32] ^= 1
            archive.write_bytes(damaged)

            result = self.run_program("decompress", archive, restored)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(restored.exists())

if __name__ == "__main__":
    unittest.main()