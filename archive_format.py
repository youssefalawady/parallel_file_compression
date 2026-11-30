import argparse
import gzip
import hashlib
import struct
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path


MAGIC = b"PFC1"
GZIP = 1
HEADER = struct.Struct(">4sBIIQ32s")
CHUNK_RECORD = struct.Struct(">III")


def file_checksum(path):
    checksum = hashlib.sha256()

    with path.open("rb") as file:
        while data := file.read(1024 * 1024):
            checksum.update(data)

    return checksum.digest()


def compress_chunk(chunk_id, chunk):
    """This function runs in a worker process."""
    compressed = gzip.compress(chunk)
    return chunk_id, len(chunk), compressed


def write_chunk(output_file, result):
    chunk_id, original_length, compressed = result
    output_file.write(
        CHUNK_RECORD.pack(chunk_id, original_length, len(compressed))
    )
    output_file.write(compressed)


def compress_file(source, destination, chunk_size, workers):
    if chunk_size < 1:
        raise ValueError("Chunk size must be at least 1 byte")
    if workers < 1:
        raise ValueError("Workers must be at least 1")

    original_size = source.stat().st_size
    chunk_count = (original_size + chunk_size - 1) // chunk_size
    checksum = file_checksum(source)

    with source.open("rb") as input_file:
        with destination.open("xb") as output_file:
            output_file.write(
                HEADER.pack(
                    MAGIC,
                    GZIP,
                    chunk_size,
                    chunk_count,
                    original_size,
                    checksum,
                )
            )

            if workers == 1:
                for chunk_id in range(chunk_count):
                    chunk = input_file.read(chunk_size)
                    write_chunk(
                        output_file,
                        compress_chunk(chunk_id, chunk),
                    )
            else:
                with ProcessPoolExecutor(max_workers=workers) as pool:
                    pending = deque()

                    for chunk_id in range(chunk_count):
                        chunk = input_file.read(chunk_size)
                        future = pool.submit(compress_chunk, chunk_id, chunk)
                        pending.append(future)

                        # Keep memory use bounded for large files.
                        if len(pending) >= workers * 2:
                            write_chunk(output_file, pending.popleft().result())

                    while pending:
                        write_chunk(output_file, pending.popleft().result())

    print(
        f"Created {destination.name} with "
        f"{chunk_count} chunks using {workers} worker(s)"
    )
def decompress_file(source, destination, workers):
    if workers < 1:
        raise ValueError("Workers must be at least 1")

    with source.open("rb") as input_file:
        header_data = input_file.read(HEADER.size)
        if len(header_data) != HEADER.size:
            raise ValueError("Incomplete archive header")

        magic, algorithm, chunk_size, chunk_count, original_size, expected_hash = (
            HEADER.unpack(header_data)
        )

        if magic != MAGIC or algorithm != GZIP:
            raise ValueError("This is not a supported .pfc archive")
        if chunk_size < 1:
            raise ValueError("Invalid chunk size in archive")

        actual_hash = hashlib.sha256()
        restored_size = 0

        def read_next_chunk(expected_id):
            record_data = input_file.read(CHUNK_RECORD.size)
            if len(record_data) != CHUNK_RECORD.size:
                raise ValueError("Incomplete chunk record")

            chunk_id, original_length, compressed_length = (
                CHUNK_RECORD.unpack(record_data)
            )
            if chunk_id != expected_id:
                raise ValueError("Chunks are out of order")

            compressed = input_file.read(compressed_length)
            if len(compressed) != compressed_length:
                raise ValueError("Incomplete compressed chunk")

            return original_length, compressed

        def save_chunk(expected_length, chunk, output_file):
            if len(chunk) != expected_length:
                raise ValueError("Chunk size does not match archive record")

            output_file.write(chunk)
            actual_hash.update(chunk)
            return len(chunk)

        output_created = False

        try:
            with destination.open("xb") as output_file:
                output_created = True

                if workers == 1:
                    for chunk_id in range(chunk_count):
                        expected_length, compressed = read_next_chunk(chunk_id)
                        chunk = gzip.decompress(compressed)
                        restored_size += save_chunk(
                            expected_length, chunk, output_file
                        )
                else:
                    with ProcessPoolExecutor(max_workers=workers) as pool:
                        pending = deque()

                        for chunk_id in range(chunk_count):
                            expected_length, compressed = read_next_chunk(chunk_id)
                            future = pool.submit(gzip.decompress, compressed)
                            pending.append((expected_length, future))

                            if len(pending) >= workers * 2:
                                length, ready_future = pending.popleft()
                                restored_size += save_chunk(
                                    length, ready_future.result(), output_file
                                )

                        while pending:
                            length, ready_future = pending.popleft()
                            restored_size += save_chunk(
                                length, ready_future.result(), output_file
                            )

            if input_file.read(1):
                raise ValueError("Unexpected data after final chunk")

            if (
                restored_size != original_size
                or actual_hash.digest() != expected_hash
            ):
                raise ValueError("Restored file failed integrity check")

        except BaseException:
            if output_created:
                destination.unlink(missing_ok=True)
            raise

    print(
        f"Restored {destination.name} using {workers} worker(s); "
        "SHA-256 integrity check passed"
    )

def main():
    parser = argparse.ArgumentParser(description="Parallel PFC archive tool")
    parser.add_argument("action", choices=["compress", "decompress"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--chunk-size", type=int, default=1024 * 1024)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Input file does not exist: {args.input}")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    if args.action == "compress":
        compress_file(args.input, args.output, args.chunk_size, args.workers)
    else:
        decompress_file(args.input, args.output, args.workers)


if __name__ == "__main__":
    main()