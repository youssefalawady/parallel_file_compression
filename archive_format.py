import argparse
import gzip
import hashlib
import struct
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


def compress_file(source, destination, chunk_size):
    if chunk_size < 1:
        raise ValueError("Chunk size must be at least 1 byte")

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

            for chunk_id in range(chunk_count):
                chunk = input_file.read(chunk_size)
                compressed = gzip.compress(chunk)

                output_file.write(
                    CHUNK_RECORD.pack(
                        chunk_id,
                        len(chunk),
                        len(compressed),
                    )
                )
                output_file.write(compressed)

    print(f"Created {destination.name} with {chunk_count} chunks")


def decompress_file(source, destination):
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

        with destination.open("xb") as output_file:
            for expected_id in range(chunk_count):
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

                chunk = gzip.decompress(compressed)
                if len(chunk) != original_length:
                    raise ValueError("Chunk size does not match archive record")

                output_file.write(chunk)
                actual_hash.update(chunk)
                restored_size += len(chunk)

        if restored_size != original_size or actual_hash.digest() != expected_hash:
            raise ValueError("Restored file failed integrity check")

    print(f"Restored {destination.name}; SHA-256 integrity check passed")


def main():
    parser = argparse.ArgumentParser(description="Chunked PFC archive experiment")
    parser.add_argument("action", choices=["compress", "decompress"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--chunk-size", type=int, default=1024 * 1024)
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Input file does not exist: {args.input}")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    if args.action == "compress":
        compress_file(args.input, args.output, args.chunk_size)
    else:
        decompress_file(args.input, args.output)


if __name__ == "__main__":
    main()

