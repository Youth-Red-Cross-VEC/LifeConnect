"""Exercise the operator CLI with two clusters created solely for this test."""
import asyncio
from contextlib import asynccontextmanager, contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.core.database import Database, get_db
from app.core.request_status import AdminRole
from app.main import app
from app.models.audit import AdminAuditLog
from app.models.privacy import ErasureFile
from app.services.certificate_service import CertificateService, get_certificate_service
from app.tasks.scheduled_jobs import purge_old_certificates
from scripts import recovery_bundle
from tests.helpers import insert_admin, insert_donor, insert_request, refresh_cookie
from tests.test_migrations import _run_alembic

ROOT = Path(__file__).resolve().parents[1]
CLI = [sys.executable, str(ROOT / "scripts/recovery_bundle.py")]
ARCHIVE = [sys.executable, str(ROOT / "scripts/recovery_archive.py")]


def invoke(argv, env, success=True):
    result = subprocess.run(argv, env=env, cwd=ROOT, capture_output=True, text=True, timeout=120)
    if success:
        assert result.returncode == 0, f"Isolated {Path(argv[0]).name} failed (exit {result.returncode})"
    else:
        assert result.returncode != 0
    return result.stdout


@contextmanager
def cluster(folder):
    if not shutil.which("initdb"):
        pytest.skip("PostgreSQL server and client tools are required on PATH")
    folder.mkdir()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
    env.update(PGHOST="127.0.0.1", PGPORT=str(port), PGUSER="dr_test", PGPASSWORD=secrets.token_hex(24))
    pwfile = folder / "init.key"
    pwfile.write_text(env["PGPASSWORD"], encoding="ascii")
    data = str(folder / "pgdata")
    try:
        invoke(["initdb", "-D", data, "-U", env["PGUSER"], "--auth=scram-sha-256",
                "--encoding=UTF8", "--locale=C", "--pwfile", str(pwfile)], env)
    finally:
        pwfile.unlink()
    # A Windows postmaster can inherit pg_ctl's capture pipes and keep the test blocked.
    subprocess.run(["pg_ctl", "-D", data, "-l", str(folder / "server.log"), "-o",
                    f"-h 127.0.0.1 -p {port}", "-w", "start"], env=env, check=True,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
    try:
        yield env
    finally:
        invoke(["pg_ctl", "-D", data, "-m", "fast", "-w", "stop"], env)


def sql(env, database, statement, success=True):
    return invoke(["psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", statement], env, success).strip()


def database_url(env, name):
    return f"postgresql+asyncpg://dr_test:{env['PGPASSWORD']}@127.0.0.1:{env['PGPORT']}/{name}"


@asynccontextmanager
async def recovery_client(url, files):
    db = Database(url, pool_size=1, max_overflow=0)
    service = CertificateService(output_dir=str(files))

    async def session():
        async with db.session() as active:
            yield active

    try:
        with patch.dict(app.dependency_overrides, {get_db: session, get_certificate_service: lambda: service}):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                yield client, db, service
    finally:
        await db.close()


async def login(client, role, number):
    result = await client.post(f"/api/v1/auth/{role}/login", json={
        "email": f"{role}{number}@example.com", "password": "Secret123",
    })
    assert result.status_code == 200
    token = refresh_cookie(result)
    client.cookies.clear()
    return {"Authorization": "Bearer " + result.json()["access_token"]}, token


async def review_erasure(client, receipt, admin):
    return await client.patch(f"/api/v1/privacy/erasure-requests/{receipt}", headers=admin,
                              json={"decision": "approve"})


@pytest.fixture(scope="module")
def archive_keyrings(tmp_path_factory):
    if not shutil.which("gpg"):
        yield None
        return
    folder = tmp_path_factory.mktemp("dr-gpg")
    private, public = folder / "private", folder / "public"
    private.mkdir(mode=0o700)
    public.mkdir(mode=0o700)
    try:
        command = ["gpg", "--no-options", "--batch", "--no-tty", "--homedir", "."]
        subprocess.run([*command, "--pinentry-mode", "loopback", "--passphrase", "", "--quick-generate-key",
                        "Synthetic Recovery <recovery@example.test>", "default", "default", "1d"],
                       cwd=private, check=True, timeout=45, capture_output=True)
        listing = subprocess.check_output([*command, "--with-colons", "--list-keys"], cwd=private, text=True, timeout=20)
        fingerprint = next(row.split(":")[9] for row in listing.splitlines() if row.startswith("fpr:"))
        key = subprocess.check_output([*command, "--export", fingerprint], cwd=private, timeout=20)
        subprocess.run([*command, "--import"], cwd=public, input=key, check=True, timeout=20, capture_output=True)
        yield private, public, fingerprint
    finally:
        if shutil.which("gpgconf"):
            for home in (private, public):
                subprocess.run(["gpgconf", "--homedir", ".", "--kill", "gpg-agent"],
                               cwd=home, check=False, capture_output=True, timeout=10)


def seal_bundle(bundle, archive, keyrings):
    _, public, fingerprint = keyrings
    command = [*ARCHIVE, "seal", "--bundle", str(bundle), "--output", str(archive),
               "--gpg-home", str(public), "--recipient", fingerprint]
    digest_output = invoke(command, os.environ)
    assert recovery_bundle.digest(archive) in digest_output
    return command


def unseal_command(archive, destination, digest, keyring):
    return [*ARCHIVE, "unseal", "--archive", str(archive), "--output", str(destination),
            "--sha256", digest, "--gpg-home", str(keyring)]


def test_encrypted_bundle_integrity_and_key_separation(tmp_path, archive_keyrings):
    if archive_keyrings is None:
        pytest.skip("GnuPG is required for the encrypted recovery archive drill")
    private, public, _ = archive_keyrings
    bundle = tmp_path / "bundle"
    files = bundle / "certificates"
    files.mkdir(parents=True)
    name = "synthetic_20261126_120000_certificate.txt"
    certificate = files / name
    marker = b"Synthetic sensitive recovery material"
    certificate.write_bytes(marker)
    timestamp = 1750000000000000100
    os.utime(certificate, ns=(timestamp, timestamp))
    dump = bundle / "database.dump"
    dump.write_bytes(b"Synthetic archive")
    manifest = {"format": 1, "revision": "0015", "database_defaults": ["UTF8", "C", "C", "c", None, None, None],
                "database_sha256": recovery_bundle.digest(dump), "certificates": recovery_bundle.certificates(files)}
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    archive = tmp_path / "point.lc-recovery.gpg"
    command = seal_bundle(bundle, archive, archive_keyrings)
    original = archive.read_bytes()
    assert marker not in original
    invoke(command, os.environ, success=False)
    assert archive.read_bytes() == original
    trusted_sha = recovery_bundle.digest(archive)

    unavailable = tmp_path / "unavailable"
    invoke(unseal_command(archive, unavailable, trusted_sha, public), os.environ, success=False)
    assert not (unavailable / "manifest.json").exists()

    damaged = tmp_path / "damaged.gpg"
    damaged.write_bytes(original[:-8])
    rejected = tmp_path / "rejected"
    invoke(unseal_command(damaged, rejected, trusted_sha, private), os.environ, success=False)
    assert not rejected.exists()
    # A matching catalog digest alone cannot make a truncated OpenPGP stream authentic.
    invoke(unseal_command(damaged, rejected, recovery_bundle.digest(damaged), private), os.environ, success=False)
    assert not (rejected / "manifest.json").exists()

    recovered = tmp_path / "recovered"
    invoke(unseal_command(archive, recovered, trusted_sha, private), os.environ)
    assert recovery_bundle.verify_bundle(recovered) == manifest
    restored_file = recovered / "certificates" / name
    assert restored_file.read_bytes() == marker
    assert restored_file.stat().st_mtime_ns == certificate.stat().st_mtime_ns


@pytest.mark.parametrize("field", ["revision", "database_defaults"])
def test_incomplete_manifest_is_rejected_before_any_restore_allocation(tmp_path, monkeypatch, field):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    files = bundle / "certificates"
    files.mkdir()
    dump = bundle / "database.dump"
    dump.write_bytes(b"Synthetic archive")
    manifest = {
        "format": 1, "revision": "0015", "database_defaults": ["UTF8", "C", "C", "c", None, None, None],
        "database_sha256": recovery_bundle.digest(dump), "certificates": recovery_bundle.certificates(files),
    }
    del manifest[field]
    (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    target = tmp_path / "restore"

    def unexpected_database_call(*_args):
        pytest.fail("A malformed manifest reached PostgreSQL")

    monkeypatch.setattr(recovery_bundle, "pg", unexpected_database_call)
    with pytest.raises(recovery_bundle.RecoveryError, match="Invalid recovery manifest"):
        recovery_bundle.restore(SimpleNamespace(bundle=bundle, output=target))
    assert not target.exists()


def test_paired_backup_and_restore(tmp_path, archive_keyrings):
    files = tmp_path / "source-files"
    files.mkdir()
    name = f"lc-{uuid4().hex}_20261126_120000_certificate.txt"
    retained = f"lc-{uuid4().hex}_20261126_120001_{uuid4().hex[:8]}_certificate.txt"
    (files / name).write_bytes(b"Synthetic certificate")
    (files / retained).write_bytes(b"Retained synthetic certificate")
    (files / ".lc-cert-unused.tmp").write_bytes(b"unfinished")
    os.utime(files / name, (1750000000, 1750000000))
    bundle = tmp_path / "bundle"
    target = tmp_path / "recovered"
    backup = [*CLI, "backup", "--writers-stopped", "--database", "source", "--certificates", str(files),
              "--output", str(bundle)]
    restore = [*CLI, "restore", "--isolated-cluster", "--bundle", str(bundle), "--output", str(target)]

    with cluster(tmp_path / "source-cluster") as source, cluster(tmp_path / "target-cluster") as dest:
        invoke(["createdb", "source"], source)
        url = database_url(source, "source")
        migration = _run_alembic(url, "upgrade", "head")
        assert migration.returncode == 0, "Disposable source migration failed"

        async def seed():
            engine = create_async_engine(url)
            try:
                async with async_sessionmaker(engine, expire_on_commit=False)() as session:
                    await insert_admin(session, role=AdminRole.SUPER_ADMIN)
                    await insert_donor(session)
                    await insert_donor(session, 2)
                    await insert_request(session)
                    session.add(AdminAuditLog(admin_id="ADM-1", action="certificate.generate",
                                              entity_type="certificate", entity_id=name, detail="donor_id=DON-1"))
                    session.add(AdminAuditLog(admin_id="ADM-1", action="certificate.generate",
                                              entity_type="certificate", entity_id=retained, detail="donor_id=DON-2"))
                    session.add(ErasureFile(filename=name))
                    await session.commit()
            finally:
                await engine.dispose()
        asyncio.run(seed())

        async def capture_credentials():
            async with recovery_client(url, files) as (client, _, _):
                erased_auth, erased_refresh = await login(client, "donor", 1)
                retained_auth, retained_refresh = await login(client, "donor", 2)
                admin_auth, _ = await login(client, "admin", 1)
                submission = await client.post("/api/v1/privacy/erasure-requests", headers=erased_auth,
                                               json={"current_password": "Secret123"})
                assert submission.status_code == 202
                return submission.json()["id"], admin_auth, erased_auth, erased_refresh, retained_auth, retained_refresh

        receipt, admin, erased_auth, erased_refresh, retained_auth, retained_refresh = asyncio.run(capture_credentials())
        started = perf_counter()
        invoke(backup, source)
        backup_seconds = perf_counter() - started
        bundle_bytes = sum(path.stat().st_size for path in bundle.rglob("*") if path.is_file())
        invoke(backup, source, success=False)

        async def advance_source():
            async with recovery_client(url, files) as (client, db, _):
                approval = await review_erasure(client, receipt, admin)
                assert approval.status_code == 200 and approval.json()["status"] == "completed"
                async with db.session() as session:
                    await insert_request(session, 2)

        asyncio.run(advance_source())

        corrupt = tmp_path / "corrupt-archive"
        shutil.copytree(bundle, corrupt)
        invalid_dump = corrupt / "database.dump"
        invalid_dump.write_bytes(b"Incomplete synthetic PostgreSQL archive")
        manifest = corrupt / "manifest.json"
        metadata = json.loads(manifest.read_text(encoding="utf-8"))
        metadata["database_sha256"] = recovery_bundle.digest(invalid_dump)
        manifest.write_text(json.dumps(metadata), encoding="utf-8")
        quarantine = tmp_path / "quarantine"
        failed_output = invoke([*CLI, "restore", "--isolated-cluster", "--bundle", str(corrupt),
                                "--output", str(quarantine)], dest, success=False)
        failed_database = re.search(r"lc_recovery_[0-9a-f]{32}", failed_output).group()
        assert "Paired restore verified" not in failed_output
        assert sql(dest, failed_database, "SELECT to_regclass('public.alembic_version') IS NULL") == "t"
        assert (quarantine / "certificates" / name).is_file()

        sealed_seconds = None
        if archive_keyrings is not None:
            sealing_started = perf_counter()
            archive = tmp_path / "paired.lc-recovery.gpg"
            seal_bundle(bundle, archive, archive_keyrings)
            decrypted = tmp_path / "decrypted"
            invoke(unseal_command(archive, decrypted, recovery_bundle.digest(archive), archive_keyrings[0]), os.environ)
            restore[restore.index("--bundle") + 1] = str(decrypted)
            sealed_seconds = perf_counter() - sealing_started

        started = perf_counter()
        output = invoke(restore, dest)
        restore_seconds = perf_counter() - started
        check_started = perf_counter()
        database = re.search(r"lc_recovery_[0-9a-f]{32}", output).group()
        assert database != failed_database and "Paired restore verified" in output
        assert sql(dest, database, "SELECT version_num FROM alembic_version") == sql(source, "source", "SELECT version_num FROM alembic_version")
        restored_url = database_url(dest, database)
        assert _run_alembic(restored_url, "check").returncode == 0, "Restored schema differs from migrations"
        assert sql(dest, database, """SELECT count(*) FROM blood_request_details b
            JOIN hospital_details h ON b.hospital_id=h.id JOIN response_details r ON b.response_id=r.id""") == "1"
        assert sql(dest, database, """SELECT count(*) FROM admin_audit_log a JOIN admin_details u ON a.admin_id=u.id
            JOIN erasure_files e ON e.filename=a.entity_id JOIN donor_details d ON a.detail='donor_id=' || d.id""") == "1"
        sql(dest, database, "UPDATE blood_request_details SET hospital_id='absent'", success=False)
        assert sql(dest, database, "SELECT count(*) FROM blood_request_details WHERE hospital_id='HOSP-1'") == "1"
        recovered = target / "certificates" / name
        assert recovered.read_bytes() == (files / name).read_bytes()
        assert recovered.stat().st_mtime_ns == (files / name).stat().st_mtime_ns
        assert sorted(path.name for path in recovered.parent.iterdir()) == sorted([name, retained])
        invoke(restore, dest, success=False)

        def refresh_headers(token):
            return {"Content-Type": "application/json", "Cookie": f"lc_refresh_token={token}"}

        async def verify_restored_application():
            async with recovery_client(restored_url, recovered.parent) as (client, db, service):
                assert (await client.get("/api/v1/donors/DON-1", headers=erased_auth)).status_code == 200
                assert (await client.get("/api/v1/donors/DON-2", headers=retained_auth)).status_code == 200
                request = await client.get("/api/v1/blood-requests/REQ-1", headers=admin)
                assert request.status_code == 200 and request.json()["hospital"]["id"] == "HOSP-1"
                download = f"/api/v1/certificates/download/{retained}"
                assert (await client.get(download)).status_code == 401
                assert (await client.get(download, headers=retained_auth)).status_code == 403
                attachment = await client.get(download, headers=admin)
                assert attachment.status_code == 200 and attachment.content == (files / retained).read_bytes()
                assert (await client.get(f"/api/v1/certificates/download/{name}", headers=admin)).status_code == 404

                replay = await review_erasure(client, receipt, admin)
                assert replay.status_code == 200 and replay.json()["status"] == "completed"
                assert (await review_erasure(client, receipt, admin)).status_code == 409
                assert (await client.get("/api/v1/donors/DON-1", headers=erased_auth)).status_code == 401
                assert (await client.post("/api/v1/auth/refresh", headers=refresh_headers(erased_refresh))).status_code == 401
                client.cookies.clear()
                with patch("app.tasks.scheduled_jobs.get_certificate_service", return_value=service):
                    await purge_old_certificates(db)
                assert not recovered.exists() and (recovered.parent / retained).is_file()

                revoked = await client.post("/api/v1/auth/logout-all",
                                            headers={**retained_auth, "Content-Type": "application/json"})
                assert revoked.status_code == 200
                assert (await client.get("/api/v1/donors/DON-2", headers=retained_auth)).status_code == 401
                assert (await client.post("/api/v1/auth/refresh", headers=refresh_headers(retained_refresh))).status_code == 401
                new_auth, new_refresh = await login(client, "donor", 2)
                assert (await client.get("/api/v1/donors/DON-2", headers=new_auth)).status_code == 200
                return new_auth, new_refresh

        assert sql(dest, database, "SELECT count(*) FROM refresh_tokens WHERE user_id='DON-2' AND revoked_at IS NULL") == "1"
        new_auth, new_refresh = asyncio.run(verify_restored_application())
        assert sql(dest, database, "SELECT count(*) FROM erasure_files") == "0"
        revocation = ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-f", str(ROOT / "scripts/revoke_restored_sessions.sql"), "-d"]
        invoke([*revocation, "source"], source, success=False)
        sql(dest, database, """INSERT INTO otp_codes (purpose, email, code_hmac, expires_at, attempts, created_at)
            VALUES ('signup', 'synthetic@example.test', repeat('a', 64), now(), 0, now())""")
        invoke([*revocation, database], dest)
        assert sql(dest, database, "SELECT count(*) FROM otp_codes") == "0"
        assert sql(dest, database, "SELECT count(*) FROM refresh_tokens WHERE revoked_at IS NULL") == "0"

        async def verify_bulk_revocation():
            async with recovery_client(restored_url, recovered.parent) as (client, _, _):
                assert (await client.get("/api/v1/donors/DON-2", headers=new_auth)).status_code == 401
                request = await client.get("/api/v1/blood-requests/REQ-1", headers=admin)
                assert request.status_code == 401
                assert (await client.post("/api/v1/auth/refresh", headers=refresh_headers(new_refresh))).status_code == 401
                fresh, _ = await login(client, "donor", 2)
                assert (await client.get("/api/v1/donors/DON-2", headers=fresh)).status_code == 200

        asyncio.run(verify_bulk_revocation())
        source_count = int(sql(source, "source", "SELECT count(*) FROM blood_request_details"))
        restored_count = int(sql(dest, database, "SELECT count(*) FROM blood_request_details"))
        assert (source_count, restored_count) == (2, 1)
        verification_seconds = perf_counter() - check_started

        # Tampered content is refused before a destination is allocated.
        restore[restore.index("--bundle") + 1] = str(bundle)
        restore[-1] = str(tmp_path / "rejected")
        (bundle / "certificates" / name).write_bytes(b"tampered")
        invoke(restore, dest, success=False)
        assert not Path(restore[-1]).exists()
        assert sql(dest, "postgres", "SELECT count(*) FROM pg_database WHERE datname LIKE 'lc_recovery_%'") == "2"
        print("DR_METRICS " + json.dumps({
            "backup_seconds": round(backup_seconds, 3), "restore_seconds": round(restore_seconds, 3),
            "verification_seconds": round(verification_seconds, 3), "bundle_bytes": bundle_bytes,
            "encrypt_decrypt_seconds": round(sealed_seconds, 3) if sealed_seconds is not None else None,
            "source_after_backup_requests": source_count, "restored_requests": restored_count,
        }))
