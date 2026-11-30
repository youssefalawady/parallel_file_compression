# Parallel File Compression Project Report

## Abstract

This project implements a Python file compression tool that splits input into independent chunks and uses multiple worker processes to compress or decompress them. A custom `.pfc` archive records the chunk order, original size, algorithm, and SHA-256 checksum. Automated round-trip tests verify byte-for-byte restoration. In a 32 MB benchmark on the development machine, the median compression time fell from 1.604 seconds with one worker to 0.804 seconds with eight workers, a 2.00× speedup. Decompression was fastest with one worker because process and data-transfer overhead exceeded the parallel benefit for this input.

## Problem and objective

The course brief asks for a file compression tool that uses parallel processing to speed up compression and decompression tasks with an algorithm such as gzip or bzip2. A normal gzip stream processes input as one sequence. This tool instead divides the input into independently compressed gzip chunks. It supports both one-process execution as a baseline and multiple worker processes for comparison.

The implementation runs on one computer using Python's `ProcessPoolExecutor`. It demonstrates process-level parallelism and coordinator-worker communication through the process pool. It does not require a network or MPI because the project brief does not specify multiple machines.

## Architecture

```text
Input file
    |
    v
Main process: checksum, split into numbered chunks, schedule tasks
    |
    +----> Worker 1: gzip chunk ----+
    +----> Worker 2: gzip chunk ----+----> Main process: ordered .pfc archive
    +----> Worker N: gzip chunk ----+

.pfc archive -> main process -> workers decompress chunks
                              -> main process writes in order and verifies SHA-256
```

The main process keeps at most `2 × workers` submitted tasks in a queue. It writes completed results in chunk-ID order, even if workers finish at different times. This preserves the original byte sequence and bounds the amount of data waiting in memory. A slow early chunk can delay writing later completed chunks, so this simple ordered queue may reduce throughput for inputs with very uneven chunk costs.

## Archive format

The archive starts with a 53-byte big-endian header (`>4sBIIQ32s`):

| Field | Bytes | Meaning |
| --- | ---: | --- |
| Magic | 4 | `PFC1` identifies this format version |
| Algorithm | 1 | `1` means gzip |
| Chunk size | 4 | Maximum original bytes per chunk |
| Chunk count | 4 | Number of chunk records |
| Original size | 8 | Original file length |
| SHA-256 | 32 | Digest of the original file |

Each chunk record has a 12-byte big-endian prefix (`>III`) containing its ID, original length, and compressed length, followed by the gzip-compressed bytes. The archive is a project-specific container rather than a standard `.gz` file.

## Algorithms and correctness

Compression first computes the SHA-256 digest of the source. It then reads chunks, assigns each chunk an ID, and sends it to the selected worker count. Each worker calls `gzip.compress`. The coordinator writes the returned chunks in ID order. With one worker, compression runs directly in the main process, giving a sequential baseline.

Decompression validates the header and each chunk record, sends gzip data to worker processes when requested, and writes restored chunks in order. It checks each chunk's uncompressed length, the total file length, and the final SHA-256 digest. If extraction fails after opening an output file, it removes that incomplete file. Existing output paths are rejected instead of overwritten.

The automated tests cover empty input, a small text input, binary input spanning several chunks, 1/2/4 worker round trips, pre-existing output protection, invalid archives, corrupted gzip data, and an incorrect stored checksum. All five test methods passed on the development machine.

## Performance method

`benchmark.py` generated a deterministic 32 MB binary input with values limited to 0–15, giving moderately compressible data. It measured complete command executions, including Python startup, checksum prepass, file I/O, worker startup, and process communication. Worker counts 1, 2, 4, and 8 were each run three times in varied order. Every decompressed output was checked against the source SHA-256 digest. The table reports median wall-clock time. Speedup is the one-worker median divided by the selected worker-count median.

## Performance results

| Workers | Compression median (s) | Compression speedup | Decompression median (s) | Decompression speedup |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 1.604 | 1.00× | 0.394 | 1.00× |
| 2 | 1.160 | 1.38× | 0.528 | 0.75× |
| 4 | 0.841 | 1.91× | 0.528 | 0.75× |
| 8 | 0.804 | 2.00× | 0.626 | 0.63× |

![Measured compression and decompression speedup](benchmark_chart.svg)

Compression improved substantially through four workers and improved only slightly from four to eight. Decompression became slower with multiple workers on this input. A likely explanation is that decompression itself is quick while worker startup and transfer of compressed and restored chunks add overhead; the benchmark measures the combined effect rather than isolating each cost. Results may differ with file content, size, storage, and hardware.

## Limitations and future work

- The format currently supports gzip only. The one-byte algorithm field reserves space for adding bzip2 or another codec in a later version.
- The coordinator reads and hashes the source before compression, so compression reads the file twice.
- Workers run on one computer. A multi-machine MPI version would require explicit network scheduling and fault handling.
- The archive does not include an index for random access to individual chunks.
- The process pool provides parallel execution, but the application does not recover from a worker crash or a partially written compression archive.

## Conclusion

The tool meets the brief by compressing and decompressing files with configurable parallel worker processes, using gzip and an ordered chunk archive. Tests establish lossless restoration and detect damaged archives. The benchmark shows that parallelism helped compression for the measured 32 MB input, while overhead made parallel decompression slower. The worker count is therefore configurable rather than assumed to be universally faster.
