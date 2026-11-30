"""Reproducible end-to-end benchmark for the parallel compressor."""

import argparse
import csv
import hashlib
import random
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WORKER_COUNTS = (1, 2, 4, 8)
FIELDS = (
    "run", "workers", "input_bytes", "archive_bytes",
    "compress_seconds", "decompress_seconds",
)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
    return digest.digest()


def run_tool(*arguments):
    start = time.perf_counter()
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *map(str, arguments)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    elapsed = time.perf_counter() - start
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return elapsed


def create_input(path, size_mb):
    # Values 0-15 yield moderately compressible binary data. A fixed seed
    # makes all worker counts operate on identical input.
    rng = random.Random(42)
    block = bytes(value & 15 for value in rng.randbytes(1024 * 1024))
    with path.open("xb") as stream:
        for _ in range(size_mb):
            stream.write(block)


def draw_chart(summary, path):
    width, height = 760, 470
    left, right, top, bottom = 72, 38, 48, 76
    plot_w, plot_h = width - left - right, height - top - bottom
    max_y = max(max(WORKER_COUNTS), *(row["compress_speedup"] for row in summary),
                *(row["decompress_speedup"] for row in summary))
    max_y = max(2, int(max_y + 0.99))

    def x_pos(worker):
        return left + (WORKER_COUNTS.index(worker) / (len(WORKER_COUNTS) - 1)) * plot_w

    def y_pos(value):
        return top + plot_h - (value / max_y) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="380" y="28" text-anchor="middle" font-size="19" font-family="Arial">Parallel file compression speedup</text>',
    ]
    for tick in range(max_y + 1):
        y = y_pos(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-size="12" font-family="Arial">{tick}×</text>')
    for worker in WORKER_COUNTS:
        x = x_pos(worker)
        parts.append(f'<text x="{x:.1f}" y="{height-bottom+25}" text-anchor="middle" font-size="13" font-family="Arial">{worker}</text>')
    parts.append(f'<text x="{width/2}" y="{height-18}" text-anchor="middle" font-size="14" font-family="Arial">Worker processes</text>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#111827"/>')
    parts.append(f'<line x1="{left}" y1="{top+plot_h}" x2="{width-right}" y2="{top+plot_h}" stroke="#111827"/>')

    lines = [
        ("Ideal", "#9ca3af", [(w, w) for w in WORKER_COUNTS]),
        ("Compression", "#2563eb", [(r["workers"], r["compress_speedup"]) for r in summary]),
        ("Decompression", "#dc2626", [(r["workers"], r["decompress_speedup"]) for r in summary]),
    ]
    for label, color, points in lines:
        coordinates = " ".join(f"{x_pos(w):.1f},{y_pos(v):.1f}" for w, v in points)
        parts.append(f'<polyline points="{coordinates}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        for worker, value in points:
            parts.append(f'<circle cx="{x_pos(worker):.1f}" cy="{y_pos(value):.1f}" r="4" fill="{color}"/>')
    for index, (label, color, _) in enumerate(lines):
        x = 190 + index * 165
        parts.append(f'<line x1="{x}" y1="{height-48}" x2="{x+22}" y2="{height-48}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{x+28}" y="{height-44}" font-size="12" font-family="Arial">{label}</text>')
    parts.append('</svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size-mb", type=int, default=32)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.size_mb < 1 or args.repeats < 1:
        parser.error("Size and repeats must be positive")

    rows = []
    with tempfile.TemporaryDirectory(prefix="pfc-benchmark-") as folder:
        folder = Path(folder)
        source = folder / "benchmark_input.bin"
        create_input(source, args.size_mb)
        expected_hash = sha256(source)
        order_rng = random.Random(2026)

        for repetition in range(1, args.repeats + 1):
            order = list(WORKER_COUNTS)
            order_rng.shuffle(order)
            for workers in order:
                archive = folder / f"archive_{repetition}_{workers}.pfc"
                restored = folder / f"restored_{repetition}_{workers}.bin"
                compress_time = run_tool("compress", source, archive,
                                         "--workers", workers, "--chunk-size-mb", 1)
                decompress_time = run_tool("decompress", archive, restored,
                                           "--workers", workers)
                if sha256(restored) != expected_hash:
                    raise RuntimeError(f"Integrity check failed: run {repetition}, workers {workers}")
                rows.append({
                    "run": repetition,
                    "workers": workers,
                    "input_bytes": source.stat().st_size,
                    "archive_bytes": archive.stat().st_size,
                    "compress_seconds": round(compress_time, 6),
                    "decompress_seconds": round(decompress_time, 6),
                })
                print(f"Run {repetition}, {workers} worker(s): "
                      f"compress {compress_time:.3f}s, decompress {decompress_time:.3f}s, verified")

    with (ROOT / "benchmark_results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda r: (r["workers"], r["run"])))

    baseline_compress = statistics.median(r["compress_seconds"] for r in rows if r["workers"] == 1)
    baseline_decompress = statistics.median(r["decompress_seconds"] for r in rows if r["workers"] == 1)
    summary = []
    for workers in WORKER_COUNTS:
        subset = [r for r in rows if r["workers"] == workers]
        compress_time = statistics.median(r["compress_seconds"] for r in subset)
        decompress_time = statistics.median(r["decompress_seconds"] for r in subset)
        summary.append({
            "workers": workers,
            "compress_median_seconds": round(compress_time, 6),
            "decompress_median_seconds": round(decompress_time, 6),
            "compress_speedup": round(baseline_compress / compress_time, 3),
            "decompress_speedup": round(baseline_decompress / decompress_time, 3),
        })
    with (ROOT / "benchmark_summary.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=summary[0].keys())
        writer.writeheader()
        writer.writerows(summary)
    draw_chart(summary, ROOT / "benchmark_chart.svg")
    print("Saved benchmark_results.csv, benchmark_summary.csv, benchmark_chart.svg")


if __name__ == "__main__":
    main()
