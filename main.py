import argparse
import gzip
import shutil
from pathlib import Path


def compress_file(source: Path, destination: Path):
    with source.open("rb") as input_file:
        with gzip.open(destination, "wb") as output_file:
            shutil.copyfileobj(input_file, output_file)

    print(f"Compressed {source.name} into {destination.name}")


def decompress_file(source: Path, destination: Path):
    with gzip.open(source, "rb") as input_file:
        with destination.open("wb") as output_file:
            shutil.copyfileobj(input_file, output_file)

    print(f"Decompressed {source.name} into {destination.name}")


def main():
    parser = argparse.ArgumentParser(description="File compression tool")
    parser.add_argument("action", choices=["compress", "decompress"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"Input file does not exist: {args.input}")

    if args.output.exists():
        parser.error(f"Output already exists: {args.output}")

    if args.action == "compress":
        compress_file(args.input, args.output)
    else:
        decompress_file(args.input, args.output)


if __name__ == "__main__":
    main()
