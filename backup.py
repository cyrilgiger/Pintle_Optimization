#!/usr/bin/env python3
"""
FAT32-Safe Recursive Directory Copier
Copies large directory trees to FAT32 drives (4 GiB - 1 byte file size limit),
automatically splitting oversized files into chunks and supporting resume.
"""

import os
import shutil
import sys
import time
from pathlib import Path

# FAT32 exact limit is 4,294,967,295 bytes (4 GiB - 1 byte)
FAT32_MAX_BYTES = (4 * 1024**3) - 1
# Split chunks slightly below the limit (3.9 GiB) for safety
CHUNK_SPLIT_SIZE = int(3.9 * 1024**3)
# 16 MB read/write buffer for fast sequential I/O
BUFFER_SIZE = 16 * 1024 * 1024


def format_bytes(num_bytes: int) -> str:
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(num_bytes) < 1024.0:
            return f"{num_bytes:.2f} {unit}"
        num_bytes /= 1024.0
    return f"{num_bytes:.2f} PiB"


def copy_regular_file(src: Path, dst: Path, total_copied: list[int], start_time: float) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_size = src.stat().st_size

    # Resume check: skip if destination exists with exact same size
    if dst.exists() and dst.stat().st_size == src_size:
        return

    with open(src, "rb") as fsrc, open(dst, "wb") as fdst:
        while True:
            buf = fsrc.read(BUFFER_SIZE)
            if not buf:
                break
            fdst.write(buf)
            total_copied[0] += len(buf)
            print_progress(src.name, total_copied[0], start_time)

    # Preserve timestamps (shutil.copystat ignores permission errors on FAT32)
    try:
        shutil.copystat(src, dst)
    except OSError:
        pass


def copy_split_file(src: Path, dst: Path, total_copied: list[int], start_time: float) -> int:
    """Splits a >4 GiB file into dst.part001, dst.part002, etc. Returns part count."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_size = src.stat().st_size
    num_parts = (src_size + CHUNK_SPLIT_SIZE - 1) // CHUNK_SPLIT_SIZE

    with open(src, "rb") as fsrc:
        for part_idx in range(1, num_parts + 1):
            part_path = dst.with_name(f"{dst.name}.part{part_idx:03d}")
            expected_size = min(CHUNK_SPLIT_SIZE, src_size - (part_idx - 1) * CHUNK_SPLIT_SIZE)

            # Resume check for individual chunks
            if part_path.exists() and part_path.stat().st_size == expected_size:
                fsrc.seek(expected_size, os.SEEK_CUR)
                continue

            bytes_written_part = 0
            with open(part_path, "wb") as fdst:
                while bytes_written_part < expected_size:
                    to_read = min(BUFFER_SIZE, expected_size - bytes_written_part)
                    buf = fsrc.read(to_read)
                    if not buf:
                        break
                    fdst.write(buf)
                    bytes_written_part += len(buf)
                    total_copied[0] += len(buf)
                    print_progress(f"{src.name} [part {part_idx}/{num_parts}]", total_copied[0], start_time)

    return num_parts


def print_progress(current_name: str, copied_bytes: int, start_time: float) -> None:
    elapsed = max(time.time() - start_time, 1e-6)
    speed = copied_bytes / elapsed
    msg = f"\rCopied: {format_bytes(copied_bytes)} ({format_bytes(speed)}/s) | {current_name[:40]:<40}"
    sys.stdout.write(msg)
    sys.stdout.flush()


def copy_directory(src_dir: Path, dst_dir: Path, skip_large: bool = False) -> None:
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Source directory not found: {src_dir}")

    dst_dir.mkdir(parents=True, exist_ok=True)
    start_time = time.time()
    total_copied = [0]
    split_files = []
    skipped_files = []
    errors = []

    print(f"Scanning and copying:\n  From: {src_dir}\n  To:   {dst_dir}\n")

    for root, _, files in os.walk(src_dir):
        rel_root = Path(root).relative_to(src_dir)
        target_root = dst_dir / rel_root

        for fname in sorted(files):
            src_file = Path(root) / fname
            dst_file = target_root / fname

            try:
                file_size = src_file.stat().st_size
                if file_size > FAT32_MAX_BYTES:
                    if skip_large:
                        skipped_files.append((src_file, file_size))
                        continue
                    parts = copy_split_file(src_file, dst_file, total_copied, start_time)
                    split_files.append((dst_file, parts))
                else:
                    copy_regular_file(src_file, dst_file, total_copied, start_time)
            except Exception as exc:
                errors.append((src_file, str(exc)))

    elapsed = time.time() - start_time
    print(f"\n\nDone in {elapsed:.1f}s | Newly written: {format_bytes(total_copied[0])}")

    if split_files:
        print(f"\nSplit {len(split_files)} oversized file(s) into chunks:")
        for path, parts in split_files:
            print(f"  - {path} ({parts} parts)")

    if skipped_files:
        print(f"\nSkipped {len(skipped_files)} file(s) > 4 GiB:")
        for path, size in skipped_files:
            print(f"  - {path} ({format_bytes(size)})")

    if errors:
        print(f"\nErrors ({len(errors)}):")
        for path, err in errors:
            print(f"  - {path}: {err}")


def reassemble_directory(target_dir: Path, delete_parts: bool = False) -> None:
    """Finds all *.part001 sequences in target_dir and merges them back into original files."""
    part1_files = sorted(target_dir.rglob("*.part001"))
    if not part1_files:
        print("No .part001 files found to reassemble.")
        return

    for p1 in part1_files:
        original_path = p1.with_name(p1.name[:-len(".part001")])
        parts = sorted(p1.parent.glob(f"{original_path.name}.part[0-9][0-9][0-9]"))
        print(f"Reassembling {original_path.name} from {len(parts)} parts...")

        with open(original_path, "wb") as fout:
            for part in parts:
                with open(part, "rb") as fin:
                    while True:
                        buf = fin.read(BUFFER_SIZE)
                        if not buf:
                            break
                        fout.write(buf)

        if delete_parts:
            for part in parts:
                part.unlink()

    print("Reassembly complete.")


if __name__ == "__main__":
    SRC_DIR = Path(r"/home/cyrillyxj/Projects/Pintle_Optimization/Sensitivity_Analysis/test_run_new_geom_03_11_2026")
    DST_DIR = Path(r"/mnt/d/Pintle/Manual_Backup/test_run_new_geom_03_11_2026")

    SKIP_LARGE = False    # True = skip files > 4 GiB, False = split into .partXXX chunks
    REASSEMBLE = False    # True = stitch .partXXX chunks back together inside SRC_DIR
    DELETE_PARTS = False  # True = delete .partXXX chunks after reassembling

    if REASSEMBLE:
        reassemble_directory(SRC_DIR.resolve(), delete_parts=DELETE_PARTS)
    else:
        copy_directory(SRC_DIR.resolve(), DST_DIR.resolve(), skip_large=SKIP_LARGE)