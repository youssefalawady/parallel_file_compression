# Parallel File Compression Demonstration

## Five-minute presentation

1. **Problem (30 seconds).** A single compression stream handles one section at a time. We divide a file into independent chunks so several CPU processes can work concurrently.
2. **Architecture (60 seconds).** Show the coordinator-worker diagram in `REPORT.md`. Explain chunk IDs, ordered output, the bounded task queue, and SHA-256 verification.
3. **Archive format (45 seconds).** Explain `PFC1`, the header, and the per-chunk ID, lengths, and gzip data. The `.pfc` file needs this program to restore it.
4. **Live demonstration (90 seconds).** Use an input file already present in the folder, or create a new test file. Run the commands below with output names that do not already exist.
5. **Results and trade-off (75 seconds).** Show `benchmark_chart.svg` and the median table in `REPORT.md`. State the 2.00× compression speedup at eight workers and the slower parallel decompression on the measured 32 MB input.

## Live commands

Replace the filenames with your chosen input and unused output paths:

```powershell
python main.py compress input.txt demo.pfc --workers 4 --chunk-size-mb 1
python main.py decompress demo.pfc restored_demo.txt --workers 4
(Get-FileHash input.txt -Algorithm SHA256).Hash
(Get-FileHash restored_demo.txt -Algorithm SHA256).Hash
python -m unittest -v test
```

The two hashes should match. Explain that output files are not overwritten, so delete or rename earlier demo outputs before repeating the commands.

## Likely questions

**Why processes instead of threads?** Independent processes can run CPU-heavy compression tasks concurrently on multiple cores in Python. The process pool also makes the coordinator-worker relationship explicit.

**Why number the chunks?** Worker completion order is unpredictable. Chunk IDs allow restoration in the original file order.

**Why is decompression slower with more workers?** For the measured 32 MB input, the work per chunk was small enough that starting processes and transferring data cost more than the parallel execution saved.

**Why is `.pfc` not opened by a standard gzip program?** It contains project-specific metadata and separate gzip-compressed chunks. Each chunk uses gzip, but the container is not a single standard gzip stream.

**How do you know decompression is lossless?** The program checks sizes and SHA-256, the benchmark verifies every restoration, and the test suite compares restored bytes with original bytes.

**What is the main limitation?** The program works on one computer and does not recover from a worker process crash. It also supports only gzip at present.
