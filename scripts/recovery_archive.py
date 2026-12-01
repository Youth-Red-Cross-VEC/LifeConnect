"""Seal or open a paired LifeConnect recovery bundle using a dedicated GnuPG keyring."""

import argparse
import hashlib
import hmac
import os
import re
import shutil
import subprocess
import tarfile
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from recovery_bundle import (
    CERTIFICATE_PATTERN,
    RecoveryError,
    digest,
    disjoint,
    private_file,
    verify_bundle,
)


def gpg(*args):
    return [
        "gpg",
        "--no-options",
        "--homedir",
        ".",
        "--batch",
        "--no-tty",
        "--no-auto-key-retrieve",
        "--no-auto-key-locate",
        *args,
    ]


def write_tar(bundle, stream):
    files = [bundle / "manifest.json", bundle / "database.dump"]
    files.extend(
        sorted(
            path
            for path in (bundle / "certificates").iterdir()
            if re.fullmatch(CERTIFICATE_PATTERN, path.name)
        )
    )
    with tarfile.open(fileobj=stream, mode="w|", format=tarfile.PAX_FORMAT) as archive:
        for path in files:
            info = private_file(path)
            member = tarfile.TarInfo(path.relative_to(bundle).as_posix())
            member.mode = 0o600
            member.size = info.st_size
            member.pax_headers["mtime"] = format(Decimal(info.st_mtime_ns).scaleb(-9), "f")
            with path.open("rb") as source:
                archive.addfile(member, source)


def seal(args):
    if not re.fullmatch(r"(?:[0-9A-F]{40}|[0-9A-F]{64})", args.recipient):
        raise RecoveryError(
            "Use the independently verified full recipient fingerprint in uppercase."
        )
    disjoint(args.bundle, args.output)
    verify_bundle(args.bundle)
    pending = args.output.with_name(f".{args.output.name}.{uuid4().hex}.partial")
    encrypted = pending.open("xb")
    try:
        with encrypted:
            command = gpg("--trust-model", "always", "--recipient", args.recipient, "--encrypt")
            with subprocess.Popen(
                command,
                cwd=args.gpg_home,
                stdin=subprocess.PIPE,
                stdout=encrypted,
                stderr=subprocess.DEVNULL,
            ) as process:
                try:
                    with process.stdin as plaintext:
                        write_tar(args.bundle, plaintext)
                finally:
                    if process.wait() != 0:
                        raise RecoveryError(
                            "Archive encryption failed. Check the approved recipient key."
                        )
            encrypted.flush()
            os.fsync(encrypted.fileno())
        archive_digest = digest(pending)
        # Publish without replacing any existing artifact, including on a concurrent run.
        os.link(pending, args.output)
    finally:
        pending.unlink()
    print(f"Encrypted archive SHA-256 {archive_digest}")


def extract_tar(stream, destination):
    (destination / "certificates").mkdir(mode=0o700)
    required = {"manifest.json", "database.dump"}
    seen = set()
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for member in archive:
            name = member.name
            if (
                member.type != tarfile.REGTYPE
                or name in seen
                or member.size < 0
                or not (
                    name in required or re.fullmatch(r"certificates/" + CERTIFICATE_PATTERN, name)
                )
                or (name == "manifest.json" and member.size > 4096)
            ):
                raise RecoveryError("Unexpected member in the recovery archive.")
            seen.add(name)
            target = destination / ("manifest.pending" if name == "manifest.json" else name)
            with archive.extractfile(member) as data, target.open("xb") as output:
                shutil.copyfileobj(data, output)
            mtime = member.pax_headers.get("mtime", str(member.mtime))
            if not re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,9})?", mtime):
                raise RecoveryError("Invalid timestamp in the recovery archive.")
            mtime_ns = int(Decimal(mtime).scaleb(9))
            os.utime(target, ns=(mtime_ns, mtime_ns))
    if not required <= seen:
        raise RecoveryError("Incomplete recovery archive.")


def unseal(args):
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        raise RecoveryError(
            "Provide the lowercase SHA-256 from the independently authenticated backup catalog."
        )
    disjoint(args.archive, args.output)
    private_file(args.archive)
    with args.archive.open("rb") as encrypted:
        if not hmac.compare_digest(
            hashlib.file_digest(encrypted, "sha256").hexdigest(), args.sha256
        ):
            raise RecoveryError("Encrypted archive does not match the trusted catalog digest.")
        encrypted.seek(0)
        args.output.mkdir(mode=0o700)
        with subprocess.Popen(
            gpg("--decrypt"),
            cwd=args.gpg_home,
            stdin=encrypted,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:
            with process.stdout as plaintext:
                extract_tar(plaintext, args.output)
                while plaintext.read(65536):
                    pass  # Wait for GnuPG to verify the entire encrypted stream.
            if process.wait() != 0:
                raise RecoveryError("Archive decryption or authentication failed.")
    verify_bundle(args.output, manifest_name="manifest.pending")
    (args.output / "manifest.pending").rename(args.output / "manifest.json")
    print("Decrypted recovery bundle verified. Keep it on private recovery storage.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("seal")
    create.add_argument("--bundle", type=Path, required=True)
    create.add_argument("--recipient", required=True)
    recover = commands.add_parser("unseal")
    recover.add_argument("--archive", type=Path, required=True)
    recover.add_argument("--sha256", required=True)
    for command in (create, recover):
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--gpg-home", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        (seal if args.command == "seal" else unseal)(args)
    except RecoveryError as exc:
        parser.exit(1, f"{exc}\n")
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(
            1,
            f"Archive operation failed ({type(exc).__name__}). Keep any partial attempt isolated.\n",
        )


if __name__ == "__main__":
    main()
