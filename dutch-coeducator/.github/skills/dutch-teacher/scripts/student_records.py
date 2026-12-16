"""Store alias-separated learning snapshots and append-only session history."""

import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import uuid


REPORT = Path(__file__).resolve().parents[4] / "report"
FIELDS = {
    "goals", "explanation_language", "practice_minutes", "provisional_level",
    "skills", "topics", "vocabulary", "evidence", "recurring_errors",
    "review_items", "next_task",
}
RESERVED = {"con", "prn", "aux", "nul"} | {
    f"{prefix}{n}" for prefix in ("com", "lpt") for n in range(1, 10)
}


def now():
    return datetime.now(timezone.utc).isoformat()


def student_folder(root, alias):
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,39}", alias) or alias in RESERVED:
        raise ValueError("Use a non-identifying alias of 3-40 lowercase letters, digits, or hyphens, starting with a letter; reserved filenames are not allowed.")
    root = Path(root).absolute()
    for folder in (root, root / "students", root / "students" / alias):
        if folder.is_symlink() or folder.resolve() != folder.absolute():
            raise ValueError("Student storage must not traverse symbolic links or junctions.")
    return root / "students" / alias


@contextmanager
def locked(folder):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ".write.lock"
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as error:
        raise ValueError("Student record is busy. Retry later; do not remove an unverified lock.") from error
    try:
        os.close(descriptor)
        yield
    finally:
        path.unlink()


def validate_profile(profile, alias):
    if not isinstance(profile, dict) or profile.get("schema_version") != 1:
        raise ValueError("Unsupported or malformed student profile.")
    if profile.get("student_alias") != alias:
        raise ValueError("Profile alias does not match its folder.")
    if type(profile.get("revision")) is not int or profile["revision"] < 1:
        raise ValueError("Invalid profile revision.")
    if not isinstance(profile.get("learning"), dict) or set(profile["learning"]) - FIELDS:
        raise ValueError("Invalid learning snapshot.")
    return profile


def read_profile(folder):
    path = folder / "profile.json"
    if not path.exists():
        if (folder / "history.jsonl").exists():
            raise ValueError("Profile is missing but history exists; restore the profile before continuing.")
        return None
    return validate_profile(json.loads(path.read_text(encoding="utf-8")), folder.name)


def read_history(folder):
    path = folder / "history.jsonl"
    raw = path.read_text(encoding="utf-8") if path.exists() else ""
    records = [json.loads(line) for line in raw.splitlines() if line.strip()]
    ids = set()
    for record in records:
        if not isinstance(record, dict) or record.get("schema_version") != 1:
            raise ValueError("Unsupported or malformed session history.")
        if record.get("student_alias") != folder.name:
            raise ValueError("History contains a different student alias.")
        session = record.get("session_id")
        if not isinstance(session, str) or session in ids:
            raise ValueError("Invalid or duplicate history session ID.")
        snapshot = validate_profile(record.get("profile"), folder.name)
        if snapshot.get("last_session_id") != session or snapshot.get("active_session_id") is not None:
            raise ValueError("Invalid completed-session snapshot.")
        ids.add(session)
    return raw, records


def atomic_write(path, text):
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def write_profile(folder, profile):
    atomic_write(folder / "profile.json", json.dumps(profile, ensure_ascii=False, indent=2) + "\n")


def recover_completion(folder, profile, history):
    if profile and profile.get("active_session_id"):
        completed = next((row for row in history if row["session_id"] == profile["active_session_id"]), None)
        if completed:
            # History is committed first; finish an interrupted profile replacement.
            profile = completed["profile"]
            write_profile(folder, profile)
    return profile


def begin(root, alias):
    folder = student_folder(root, alias)
    with locked(folder):
        _, history = read_history(folder)
        profile = recover_completion(folder, read_profile(folder), history)
        if profile is None:
            profile = {
                "schema_version": 1, "student_alias": alias, "revision": 0,
                "created_at": now(), "learning": {},
            }
        if not profile.get("active_session_id"):
            profile["active_session_id"] = str(uuid.uuid4())
            profile["revision"] += 1
            profile["updated_at"] = now()
            write_profile(folder, profile)
        return profile


def save(root, alias, session_id, revision, learning, completed=False):
    if not isinstance(learning, dict) or set(learning) - FIELDS:
        raise ValueError("Learning data must be an object using only the documented learning fields.")
    folder = student_folder(root, alias)
    with locked(folder):
        raw, history = read_history(folder)
        profile = recover_completion(folder, read_profile(folder), history)
        if profile is None:
            raise ValueError("Select the student with begin before saving.")
        if completed and profile.get("last_session_id") == session_id:
            if profile["learning"] != learning:
                raise ValueError("Completed session retry has different learning data.")
            return profile
        if profile.get("active_session_id") != session_id or profile["revision"] != revision:
            raise ValueError("Stale student/session/revision; reload before saving. Do not overwrite newer progress.")
        updated = dict(profile)
        updated.update(learning=learning, revision=revision + 1, updated_at=now())
        if completed:
            updated.update(active_session_id=None, last_session_id=session_id)
            record = {
                "schema_version": 1, "student_alias": alias, "session_id": session_id,
                "ended_at": updated["updated_at"], "profile": updated,
            }
            separator = "\n" if raw and not raw.endswith("\n") else ""
            atomic_write(folder / "history.jsonl", raw + separator + json.dumps(record, ensure_ascii=False) + "\n")
        write_profile(folder, updated)
        return updated


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("begin", "save"))
    parser.add_argument("--student", required=True)
    parser.add_argument("--session")
    parser.add_argument("--revision", type=int)
    parser.add_argument("--completed", action="store_true")
    args = parser.parse_args()
    try:
        if args.operation == "begin":
            if args.session is not None or args.revision is not None or args.completed:
                raise ValueError("Session, revision, and completed options apply only to save.")
            result = begin(REPORT, args.student)
        else:
            if not args.session or args.revision is None:
                raise ValueError("Save requires --session and --revision from the latest profile.")
            result = save(REPORT, args.student, args.session, args.revision, json.load(sys.stdin), args.completed)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Student record error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
