import argparse
import time
from pathlib import Path

from archive_format import compress_file, decompress_file


def main():
    parser = argparse.ArgumentParser(
        description="Parallel file compression tool"
    )
    commands = parser.add_subparsers(dest="action", required=True)

    compress = commands.add_parser("compress", help="Create a .pfc archive")
    compress.add_argument("input", type=Path)
    compress.add_argument("output", type=Path)
    compress.add_argument("--workers", type=int, default=1)
    compress.add_argument("--chunk-size-mb", type=int, default=1)

    decompress = commands.add_parser(
        "decompress", help="Restore a .pfc archive"
    )
    decompress.add_argument("input", type=Path)
    decompress.add_argument("output", type=Path)
    decompress.add_argument("--workers", type=int, default=1)

    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Input file does not exist: {args.input}")
    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")
    if args.workers < 1:
        parser.error("Workers must be at least 1")

    start = time.perf_counter()

    if args.action == "compress":
        if args.chunk_size_mb < 1:
            parser.error("Chunk size must be at least 1 MB")

        original_size = args.input.stat().st_size
        chunk_size = args.chunk_size_mb * 1024 * 1024

        compress_file(args.input, args.output, chunk_size, args.workers)

        compressed_size = args.output.stat().st_size
        ratio = (
            compressed_size / original_size * 100
            if original_size > 0
            else 0
        )

        print(f"Original size:   {original_size:,} bytes")
        print(f"Archive size:    {compressed_size:,} bytes")
        print(f"Archive ratio:   {ratio:.1f}%")

    else:
        decompress_file(args.input, args.output, args.workers)
        print(f"Restored size:   {args.output.stat().st_size:,} bytes")

    elapsed = time.perf_counter() - start
    print(f"Time taken:      {elapsed:.3f} seconds")


if __name__ == "__main__":
    main()