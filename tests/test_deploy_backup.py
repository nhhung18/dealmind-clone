import os
import shutil
import subprocess
from pathlib import Path

import pytest


@pytest.mark.parametrize("failure", ["none", "dump", "empty", "restore", "archive"])
def test_backup_publishes_only_valid_files_and_keeps_previous_backups(tmp_path, failure):
    bash = shutil.which("bash")
    if os.name == "nt":
        candidate = Path(shutil.which("git")).parents[1] / "bin/bash.exe"
        bash = str(candidate) if candidate.exists() else bash
    if not bash:
        pytest.skip("Bash is required for deployment script checks")
    root, stubs = tmp_path / "stack with spaces", tmp_path / "bin"
    (root / "backups").mkdir(parents=True)
    stubs.mkdir()
    (root / ".env").write_text("TAG=qa\n", encoding="utf-8")
    previous = root / "backups/db-20260101-010101-qa.dump"
    previous.write_bytes(b"previous verified backup")
    scripts = {
        "df": "printf 'Available\\n9000000\\n'\n",
        "flock": "exit 0\n",
        "docker": r'''
case "$*" in
  *"compose ps"*) printf 'db\n';;
  *pg_dump*)
    [[ "$QA_FAILURE" == empty ]] && exit 0
    printf 'PGDMP test backup\n'
    [[ "$QA_FAILURE" == dump ]] && exit 7
    exit 0;;
  *pg_restore*) cat >/dev/null; [[ "$QA_FAILURE" != restore ]];;
  *"volume inspect"*) exit 0;;
  *"tar czf"*)
    for arg in "$@"; do
      if [[ "$arg" == /backup/*.partial ]]; then
        printf 'test archive\n' >"$DEALMIND_ROOT/backups/${arg##*/}"
      fi
    done
    [[ "$QA_FAILURE" != archive ]];;
  *"tar tzf"*) exit 0;;
  *) printf 'Unexpected docker invocation\n' >&2; exit 99;;
esac
''',
    }
    for name, script in scripts.items():
        target = stubs / name
        target.write_text("#!/usr/bin/env bash\n" + script, encoding="utf-8", newline="\n")
        target.chmod(0o755)
    env = {**os.environ, "PATH": str(stubs) + os.pathsep + os.environ["PATH"],
           "DEALMIND_ROOT": root.as_posix(), "QA_FAILURE": failure}
    script = Path(__file__).resolve().parents[1] / "deploy/vm/deploy-git.sh"
    result = subprocess.run([bash, script.as_posix(), "--backup-only"], env=env, capture_output=True,
                            encoding="utf-8", errors="replace", timeout=30)
    assert (result.returncode == 0) == (failure == "none"), result.stdout + result.stderr
    assert previous.read_bytes() == b"previous verified backup"
    assert not list((root / "backups").glob("*.partial"))
    dumps = [p for p in (root / "backups").glob("*.dump") if p != previous]
    if failure in ("dump", "empty", "restore"):
        assert not dumps
    if failure == "none":
        assert len(dumps) == 1 and len(list((root / "backups").glob("*.tgz"))) == 2
