"""CodeMind workbench, hosted on a Hugging Face Space.

The Space is linked to github.com/Tuhin-SnapD/codemind, so this launcher runs
from a checkout of that repository: every push to ``main`` rebuilds the Space.
It copies the checkout to a writable directory, runs the project's own Alembic
migrations against a SQLite database, starts the project's own FastAPI
application with uvicorn on the port the Space expects, and registers plus
ingests the repository so the workbench opens on a real indexed codebase.

Nothing here reimplements CodeMind: the API, the ingestion pipeline, the
tree-sitter parsers and the workbench UI are the repository's own files.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent  # the repository checkout this Space is linked to
REPO = Path(os.environ.get("CODEMIND_REPO", "/tmp/codemind-repo"))
DATA = Path(os.environ.get("CODEMIND_DATA_DIR", "/tmp/codemind-data"))
PORT = int(os.environ.get("PORT") or os.environ.get("GRADIO_SERVER_PORT") or 7860)

# Popular public repositories seeded on every start so a visitor lands on a
# workbench with real data instead of an empty index. They are small, permissive
# and between them cover the languages the tree-sitter layer parses: Python,
# JavaScript, Go and Java. Keep the list short so a cold start stays quick.
DEMO_REPOSITORIES = (
    ("flask", "https://github.com/pallets/flask"),
    ("express", "https://github.com/expressjs/express"),
    ("gin", "https://github.com/gin-gonic/gin"),
    ("spring-petclinic", "https://github.com/spring-projects/spring-petclinic"),
)

# A free Hugging Face account can only host a Gradio Space on ZeroGPU hardware, and
# ZeroGPU refuses to start a Space with no @spaces.GPU function, even when the app
# never wants a GPU. CodeMind is pure CPU Python, so this probe exists only to satisfy
# that check. ZeroGPU claims a GPU (and spends quota) only when a decorated function is
# actually called, and this one never is.
try:
    import spaces
except ImportError:  # plain CPU host, e.g. running this launcher locally
    spaces = None

if spaces is not None:

    @spaces.GPU
    def _zerogpu_probe(*args, **kwargs):
        """Never called. Exists only to satisfy ZeroGPU's startup detection."""
        raise RuntimeError("_zerogpu_probe is a never-called startup probe")


def zerogpu_startup_report() -> None:
    """Report startup to the ZeroGPU supervisor, which a Gradio app does for us.

    The ``spaces`` package sends that report from inside ``Blocks.launch``. This
    launcher serves the app with uvicorn instead of calling ``launch()``, so the
    report has to be sent here; without it the Space is stopped with
    "No @spaces.GPU function detected during startup" even though the probe is
    registered. On a non-ZeroGPU host this does nothing.
    """
    if spaces is None:
        return
    try:
        from spaces.zero import startup as zero_startup
    except ImportError:
        return
    try:
        zero_startup()
        print("ZeroGPU startup report sent", flush=True)
    except Exception as exc:  # never take the process down over the report
        print(f"ZeroGPU startup report failed: {exc!r}", flush=True)


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run git against the staged copy, with no user or system config to inherit."""
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        check=check,
        capture_output=True,
        text=True,
        env={
            **os.environ,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        },
    )


def pin_staged_commit() -> None:
    """Give the staged copy a real commit so local ingestion can pin to one.

    The copy is made without ``.git``, but ingestion validates that a local
    source is a Git repository root and records the commit hash it indexed. The
    staged tree therefore gets one commit of its own: the exact code this Space
    serves, with a hash that matches it, and no upstream history to trust.
    """
    if git("rev-parse", "--verify", "HEAD^{commit}", check=False).returncode == 0:
        if git("rev-parse", "--verify", "refs/heads/main", check=False).returncode != 0:
            git("branch", "-f", "main", "HEAD")
        head = git("rev-parse", "HEAD").stdout.strip()
        print(f"staged repository already committed at {head[:12]}", flush=True)
        return
    git("init", "-b", "main", check=False)
    git("symbolic-ref", "HEAD", "refs/heads/main")
    git("add", "-A")
    commit = git(
        "-c",
        "user.name=CodeMind Space",
        "-c",
        "user.email=space@codemind.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--no-gpg-sign",
        "-m",
        "CodeMind Space snapshot",
        check=False,
    )
    if commit.returncode != 0:
        raise SystemExit(f"could not commit the staged snapshot: {commit.stderr.strip()}")
    head = git("rev-parse", "HEAD").stdout.strip()
    print(f"staged repository committed as {head}", flush=True)


def stage_repo() -> None:
    """Copy the repository checkout into a writable directory.

    The Space serves the code from the checkout itself; the copy exists because
    the app writes migrations, its SQLite database and the indexed workspace at
    runtime, and the checkout should stay pristine.
    """
    if not (REPO / "src" / "codemind" / "main.py").is_file():
        if not (SOURCE / "src" / "codemind" / "main.py").is_file():
            raise SystemExit(f"no CodeMind source found at {SOURCE}")
        REPO.mkdir(parents=True, exist_ok=True)
        shutil.copytree(
            SOURCE,
            REPO,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".git", "space", "__pycache__", "*.pyc"),
        )
        print(f"staged repository from {SOURCE} into {REPO}", flush=True)
    pin_staged_commit()


def service_env() -> dict[str, str]:
    env = dict(os.environ)
    env.update(
        {
            "PYTHONPATH": str(REPO / "src"),
            "CODEMIND_DATABASE_URL": f"sqlite:///{DATA}/codemind.db",
            "CODEMIND_AUTH_MODE": "local_dev",
            "CODEMIND_WORKER_INLINE_FALLBACK": "true",
            "CODEMIND_ALLOWED_LOCAL_ROOTS": json.dumps([str(REPO), str(REPO.parent)]),
            "PYTHONUNBUFFERED": "1",
        }
    )
    return env


def migrate(env: dict[str, str]) -> None:
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    print(result.stdout[-4000:], flush=True)
    if result.returncode != 0:
        print(result.stderr[-4000:], flush=True)
        raise SystemExit(f"alembic upgrade failed with exit code {result.returncode}")
    print("migrations applied", flush=True)


def wait_for_health(timeout: float = 180.0) -> None:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{PORT}/api/v1/health/ready"
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                if response.status == 200:
                    print("service is ready", flush=True)
                    return
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError):
            pass
        time.sleep(2)
    print("service did not report ready in time; leaving it running", flush=True)


def api(method: str, path: str, payload: dict | None = None) -> tuple[int, dict | list | None]:
    url = f"http://127.0.0.1:{PORT}{path}"
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=body, method=method)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read().decode()
            return response.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode()
        return exc.code, (json.loads(raw) if raw else None)


def ensure_repository(name: str, source_type: str, source: str) -> str | None:
    """Register the repository if it is missing, and return its id."""
    status, repositories = api("GET", "/api/v1/repositories")
    if status != 200 or not isinstance(repositories, list):
        print(f"could not list repositories ({status}); skipping {name}", flush=True)
        return None
    existing = next((r for r in repositories if r.get("name") == name), None)
    if existing is not None:
        print(f"repository already registered: {name} ({existing.get('id')})", flush=True)
        return existing["id"]
    status, repository = api(
        "POST",
        "/api/v1/repositories",
        {"name": name, "source_type": source_type, "source": source},
    )
    if status not in (200, 201) or not isinstance(repository, dict):
        print(f"repository registration failed for {name} ({status}): {repository}", flush=True)
        return None
    print(f"registered repository {name} ({repository['id']})", flush=True)
    return repository["id"]


def ingest_and_wait(
    repository_id: str, name: str, ref: str | None, timeout: float = 300.0
) -> str | None:
    """Start an ingestion and wait for it to reach a terminal state."""
    status, ingestion = api(
        "POST", f"/api/v1/repositories/{repository_id}/ingestions", {"ref": ref}
    )
    if status not in (200, 201, 202) or not isinstance(ingestion, dict):
        print(f"ingestion start failed for {name} ({status}): {ingestion}", flush=True)
        return None
    ingestion_id = ingestion.get("id")
    print(f"ingestion {ingestion_id} started for {name}", flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline and ingestion_id:
        status, detail = api("GET", f"/api/v1/ingestions/{ingestion_id}")
        detail = detail if isinstance(detail, dict) else {}
        state = detail.get("state") or detail.get("status")
        if state in {"succeeded", "failed"}:
            print(f"ingestion for {name} finished: {state}", flush=True)
            print(json.dumps(detail)[:2000], flush=True)
            return state
        time.sleep(5)
    print(f"ingestion for {name} did not finish within the wait window", flush=True)
    return None


def seed_demo_repository() -> None:
    """Register and ingest the bundled repository and the public demo repositories.

    A restart can find a repository registered by a start whose ingestion never
    succeeded, which leaves the workbench with an empty index. So every start
    makes sure each repository exists and that an ingestion of it has succeeded.
    Re-ingesting a commit that is already indexed is deduplicated by the API,
    which returns the existing record. One failing repository must not stop the
    others, so each is seeded inside its own try.
    """
    specs = [("codemind", "local", str(REPO), "main")]
    specs += [(name, "github", url, None) for name, url in DEMO_REPOSITORIES]
    for name, source_type, source, ref in specs:
        try:
            repository_id = ensure_repository(name, source_type, source)
            if repository_id:
                ingest_and_wait(repository_id, name, ref)
        except Exception as exc:  # seeding must never take the app down
            print(f"seeding {name} failed: {exc!r}", flush=True)


def main() -> None:
    global REPO
    zerogpu_startup_report()
    DATA.mkdir(parents=True, exist_ok=True)
    stage_repo()
    env = service_env()
    migrate(env)
    service = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "codemind.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            str(PORT),
            "--log-level",
            "info",
        ],
        cwd=REPO,
        env=env,
    )
    wait_for_health()
    seed_demo_repository()
    print(f"serving CodeMind on port {PORT}", flush=True)
    raise SystemExit(service.wait())


if __name__ == "__main__":
    main()
