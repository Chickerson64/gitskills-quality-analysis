"""Acquire and validate only the pinned official GitSkills sample."""

import argparse
import hashlib
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

REVISION = "fff3df93beeee51a5444450891751f143e38da3e"
ARCHIVE = "agent_skills_sample.zip"
DATABASE = "agent_skills_sample.db"
ARCHIVE_BYTES = 86_721_947
DATABASE_BYTES = 290_955_264
ARCHIVE_SHA256 = "28a83ce750abde8fb904bc23191cb877a3645a1600eb326069fb2c18e7246fe8"
DATABASE_SHA256 = "683888c923a51952fb66f83f21351ed5bf1127ddddf380e517592ae27c367658"
URL = (
    "https://raw.githubusercontent.com/giuseppedestefanis/gitskills-sample/"
    f"{REVISION}/{ARCHIVE}"
)


def git_blob_sha(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode("ascii") + content).hexdigest()


def verify_file(path, size, sha256):
    if path.stat().st_size != size:
        raise ValueError(f"{path}: expected {size} bytes")
    with path.open("rb") as source:
        observed = hashlib.file_digest(source, "sha256").hexdigest()
    if observed != sha256:
        raise ValueError(f"{path}: SHA-256 {observed}, expected {sha256}")
    return observed


def extract_database(archive, target, expected_size):
    with ZipFile(archive) as source:
        members = source.infolist()
        if [(item.filename, item.file_size) for item in members] != [
            (DATABASE, expected_size)
        ]:
            raise ValueError("Archive does not contain exactly the expected database")
        # Open the exact member and write to a caller-owned temporary path.
        with source.open(members[0]) as data, target.open("wb") as output:
            shutil.copyfileobj(data, output)


def open_database(path):
    connection = sqlite3.connect(
        f"{path.resolve().as_uri()}?mode=ro&immutable=1", uri=True
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA trusted_schema = OFF")
    return connection


def validate_database(path):
    digest = verify_file(path, DATABASE_BYTES, DATABASE_SHA256)
    with closing(open_database(path)) as connection:
        if [row[0] for row in connection.execute("PRAGMA integrity_check")] != ["ok"]:
            raise ValueError("SQLite integrity_check failed")
    return digest


def acquire(directory, validate_only=False):
    archive, database = directory / ARCHIVE, directory / DATABASE
    if not validate_only:
        directory.mkdir(parents=True, exist_ok=True)
        # Verify before publishing. A concurrent run can only publish identical bytes.
        with tempfile.TemporaryDirectory(dir=directory) as scratch:
            temporary = Path(scratch)
            if not archive.exists():
                download = temporary / ARCHIVE
                with (
                    urlopen(URL, timeout=60) as response,
                    download.open("wb") as output,
                ):
                    remaining = ARCHIVE_BYTES
                    while chunk := response.read(min(1024 * 1024, remaining + 1)):
                        remaining -= len(chunk)
                        if remaining < 0:
                            raise ValueError("Download exceeds the pinned archive size")
                        output.write(chunk)
                verify_file(download, ARCHIVE_BYTES, ARCHIVE_SHA256)
                download.replace(archive)
            verify_file(archive, ARCHIVE_BYTES, ARCHIVE_SHA256)
            if not database.exists():
                extracted = temporary / DATABASE
                extract_database(archive, extracted, DATABASE_BYTES)
                validate_database(extracted)
                extracted.replace(database)
                return ARCHIVE_SHA256, DATABASE_SHA256
    return verify_file(archive, ARCHIVE_BYTES, ARCHIVE_SHA256), validate_database(
        database
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    try:
        archive, database = acquire(args.data_dir, args.validate_only)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Revision {REVISION}\n{archive}  {ARCHIVE}\n{database}  {DATABASE}\nSQLite integrity_check: ok"
    )


if __name__ == "__main__":
    main()
