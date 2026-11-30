# Parallel File Compression

A Python command line tool that compresses and decompresses a file in independent chunks. Multiple worker processes can handle chunks concurrently. The resulting `.pfc` archive stores chunk order and a SHA-256 checksum so the original file can be restored exactly.

## Requirements

- Python 3.12 or newer
- No third-party packages

## Quick start

Open PowerShell in this folder. To compress a file with four workers and 1 MB chunks:

```powershell
python main.py compress input.txt output.pfc --workers 4 --chunk-size-mb 1
```

To restore it:

```powershell
python main.py decompress output.pfc restored.txt --workers 4
```

The output path must not already exist. `--workers` defaults to 1. Compression chunk size defaults to 1 MB. Use `python main.py --help`, `python main.py compress --help`, or `python main.py decompress --help` for command details.

The `.pfc` format is specific to this project. It uses gzip for each chunk, but an ordinary gzip utility cannot open the complete `.pfc` archive. Use this program's `decompress` command.

## Verify and benchmark

Run the automated tests:

```powershell
python -m unittest -v test
```

Run the reproducible 32 MB benchmark, with three repeats at 1, 2, 4, and 8 workers:

```powershell
python benchmark.py --size-mb 32 --repeats 3
```

The benchmark creates temporary input and archive files, verifies every restored file, then saves `benchmark_results.csv`, `benchmark_summary.csv`, and `benchmark_chart.svg` in this folder. It overwrites those three results files when run again.

## Project files

| File | Purpose |
| --- | --- |
| `main.py` | User-facing commands, arguments, and basic size and time statistics |
| `archive_format.py` | Archive header, chunk records, worker pools, compression, decompression, and integrity checks |
| `test.py` | Automated correctness and error-handling tests |
| `benchmark.py` | Repeatable performance experiment and result generation |
| `REPORT.md` | Architecture, method, measured results, and limitations |
| `DEMO.md` | Short presentation and live demonstration plan |

## How it works

The main process computes the input checksum, reads the file in chunks, and sends compression tasks to a process pool. Workers return compressed chunks. The main process writes those results in chunk-ID order into the archive. Decompression reverses the process and checks both restored size and SHA-256. At most twice the selected worker count is queued at a time, which limits memory use.

The number of workers may not improve every operation. Small files and decompression can spend more time starting processes and transferring chunks than they save through concurrency. See [the measured results](REPORT.md#performance-results).
