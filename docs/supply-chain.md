# Dependency management

`requirements.txt` and `requirements-redis.txt` are the pinned runtime inputs installed by the API Dockerfile. Development and test
packages are pinned separately in `requirements-dev.txt`; install that file locally to run the suite.
`pip-audit -r requirements.txt -r requirements-redis.txt` audits the production set. The frontend uses `package-lock.json`, `npm ci`,
and `npm audit`.

To upgrade a Python dependency, update its exact pin in `requirements.txt`, keep `pyproject.toml` in sync,
regenerate `uv.lock` using `uv lock`, update any affected tests, and run the backend test suite and dependency audit. Update the
Docker image and CI in the same change. Do not add broad unpinned package lists to the runtime image.

The Dockerfile tracks Python 3.11 Alpine patches and runs the app as `appuser`. CI checks both built images with
Trivy and fails on high or critical results, including findings with no published fix. CI also checks Git
history and the current checkout with Gitleaks. Both scanner binaries are verified by SHA-256 before use.
Update the version and the reviewed checksum together. GitHub Actions use full commit pins and read-only
repository access. Inspect the [Trivy release](https://github.com/aquasecurity/trivy/releases/tag/v0.76.2)
and [Gitleaks release](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1) when updating those pins.

## Container image references

Development tracks Python 3.11 Alpine, Node 24 Alpine, Nginx stable Alpine, PostgreSQL 16 Alpine and Redis 7.4 Alpine. For a release candidate, set `LIFECONNECT_PYTHON_IMAGE`, `LIFECONNECT_NODE_IMAGE`, `LIFECONNECT_NGINX_IMAGE`, `LIFECONNECT_POSTGRES_IMAGE` and `LIFECONNECT_REDIS_IMAGE` to reviewed image references with `@sha256:` digests for the target platform. Keep the supported Python and PostgreSQL major/minor lines. The same Python reference supplies the dependency builder and runtime. The frontend uses the package lock and the Dockerfile's exact npm version. Python direct runtime requirements are pinned. Package indexes and Alpine updates can still change a rebuild. Capture the resolved packages and platform with the release evidence and build once, scan the resulting images, then promote those exact artifacts by digest. Restart a rollback from the previous verified artifacts and matching deployment inputs. [Linux verification procedure](setup.md#container-runtime-and-linux-verification)

The production release overlay removes build instructions and uses the reviewed API artifact for API, scheduler and migrations. The edge uses the reviewed frontend artifact built with the approved production public reCAPTCHA site key. Audit and preload the production artifacts before the release operator starts services. [Release checklist](RELEASE_CHECKLIST.md#approved-promotion-and-startup)
