import os
import time

from scripts.prune_recovery_archives import prune


def test_retention_preview_and_apply_preserve_other_files(tmp_path):
    expired = tmp_path / "point-20260101T000000Z-fixture.lc-recovery.gpg"
    recent = tmp_path / "point-20261204T000000Z-fixture.lc-recovery.gpg"
    unrelated = tmp_path / "other.gpg"
    for path in (expired, recent, unrelated):
        path.write_bytes(b"synthetic encrypted archive fixture")
    old = time.time() - 90 * 86400
    os.utime(expired, (old, old))
    os.utime(unrelated, (old, old))
    assert prune(tmp_path, 30) == 1
    assert expired.exists()
    assert prune(tmp_path, 30, apply=True) == 1
    assert not expired.exists()
    assert recent.exists() and unrelated.exists()
    assert prune(tmp_path, 30, apply=True) == 0
