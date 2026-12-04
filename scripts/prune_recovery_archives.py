"""Preview or apply an owner-approved retention period to local encrypted archives."""

import argparse
import os
import re
import stat
import time
from pathlib import Path

ARCHIVE = re.compile(r"point-\d{8}T\d{6}Z-[A-Za-z0-9]+\.lc-recovery\.gpg")


def prune(directory: Path, retention_days: int, *, apply: bool = False) -> int:
    if retention_days < 1:
        raise ValueError("Retention must be at least one day")
    info = directory.lstat()
    if (
        directory.is_symlink()
        or not directory.is_dir()
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ):
        raise ValueError("Use a protected archive directory")
    cutoff = time.time() - retention_days * 86400
    count = 0
    for path in directory.iterdir():
        if not ARCHIVE.fullmatch(path.name):
            continue
        before = path.lstat()
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or getattr(before, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or before.st_mtime >= cutoff
        ):
            continue
        if apply:
            current = path.lstat()
            if not os.path.samestat(before, current) or current.st_mtime != before.st_mtime:
                raise RuntimeError("Archive changed during retention processing")
            path.unlink()
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--retention-days", type=int, required=True)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    count = prune(args.directory, args.retention_days, apply=args.apply)
    print(f"Encrypted archives {'removed' if args.apply else 'eligible'}: {count}")


if __name__ == "__main__":
    main()
