# Move Issue 3 acquisition to another Mac

The final scope is the frozen **3,743-repository** frame. The manifest SHA-256
must be `771d02b03760aed27e73a47c33131e1d9fd9a021cc65638c804f2b4d3af748ba`.
Prepare the destination before stopping the source. The lock is local to one
state directory on one machine, so the order of cutover prevents a second
writer across Macs.

## 1. Prepare the older Mac

Check the installed macOS and architecture with `sw_vers` and `uname -m`.
Use a macOS installation that supports the locked Python 3.13 environment.
Current uv supports macOS 13 and later. Do the environment sync and imports
before cutover to detect older-system wheel or interpreter issues. Keep the
Mac on power with its lid open during acquisition.

Install Git using `xcode-select --install` if needed. With Homebrew available:

```sh
brew install uv gh
uv python install 3.13
gh auth login --hostname github.com --web --git-protocol https
gh auth status --hostname github.com
gh api rate_limit --jq '.resources.core'
```

If Homebrew cannot supply the tools for this macOS version, use the official
[uv installer](https://docs.astral.sh/uv/getting-started/installation/) and
[GitHub CLI releases](https://github.com/cli/cli/releases). Authenticate on
the destination instead of copying GitHub or Codex credentials.

After the migration implementation is committed and pushed, check it out:

```sh
mkdir -p "$HOME/Projects"
cd "$HOME/Projects"
gh repo clone Chickerson64/gitskills-quality-analysis
cd gitskills-quality-analysis
git switch --track origin/issue-3-source-code-comparison
uv sync --locked --python 3.13
uv run --locked python --version
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full --help
```

Allow several GiB for dependencies and growing caches. Use a private
encrypted transfer volume. The cache contains retrieved API material.

## 2. Stop the writer and copy the final state

On the current Mac, let the existing single-session Codex process finish its
current quota or budget window and exit. To cut over earlier, interrupt that
legacy invocation with Ctrl-C in its owning terminal or through its Codex
session. It predates the STOP marker and will not honor it. If using the
new unattended runner on either Mac, request a graceful stop with:

```sh
touch data/issue3-full/STOP
```

The new runner drains the current request group, saves outcomes, and exits.
During a quota sleep it checks the marker within ten seconds. Confirm the
source is idle before the final copy and keep it idle after cutover:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full --status
```

Transfer these ignored paths from the source repository root. Use the actual
mount name if your volume is not named `ISSUE3-TRANSFER`.

```sh
transfer="/Volumes/ISSUE3-TRANSFER/issue3-migration"
mkdir -p "$transfer/data" "$transfer/outputs"
rsync -a data/agent_skills_sample.db data/agent_skills_sample.zip "$transfer/data/"
rsync -a --exclude=run.lock --exclude=STOP --exclude='*.tmp' \
  data/issue3-full data/issue3-cache data/issue3-expanded-cache "$transfer/data/"
rsync -a outputs/issue3-full "$transfer/outputs/"
```

The DB is required to reproduce the selected content, and the ZIP preserves
the ability to run both checksum checks. `data/issue3-full/` holds the frozen
manifest, batch manifests, completed checkpoints, deferred results, progress,
session statistics, and current REST cache. The two pilot caches avoid
repeated reads. The reports under `outputs/issue3-full/` preserve milestones
and the pinned-sample reuse table. Previous pilot outputs may also be copied
for archival purposes and are not required to resume. Keep the old Mac's
data until the destination verifies the copy. There is no need to transfer
the virtual environment, dependency cache, credentials, or lock file.

On the destination, from the checked-out repository root:

```sh
transfer="/Volumes/ISSUE3-TRANSFER/issue3-migration"
mkdir -p data outputs
rsync -a "$transfer/data/" data/
rsync -a "$transfer/outputs/" outputs/
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample --validate-only
shasum -a 256 data/issue3-full/manifest.json
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full --status
```

Compare the SHA-256 and the completed count to the source. The destination
should report idle before startup.

## 3. Start, monitor, and stop

From the destination repository root, with the source idle:

```sh
rm -f data/issue3-full/STOP
nohup /usr/bin/caffeinate -i env PYTHONPATH=src \
  uv run --locked python -m gitskills_quality.comparison_full --unattended \
  --state data/issue3-full --output outputs/issue3-full --budget 1500 \
  >> data/issue3-full/unattended.log 2>&1 < /dev/null &
```

The idle sleep assertion lasts while the command runs. The display may sleep.
The runner holds the same lock through quota waits and resumes at the saved
reset or Retry-After deadline. It loops through session budgets, backs off
when requests remain deferred, and exits at completion, authentication
failure, an unexpected error, or five consecutive retry sessions without
progress. Inspect the log before restarting after an error. Keep the original
state and output paths on restart.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full --status
tail -f data/issue3-full/unattended.log
```

The status command uses local files only. Its quota value is from the last
saved session. To stop safely, create the STOP marker and wait for idle.
To resume on the same Mac, remove the marker and repeat the startup command.
For another migration, repeat the stop, copy, verify, then start sequence.

## Remote transfer through existing Drive

For a remote cutover, generate an age identity on the destination and give
the source only the public recipient. Keep the private identity local on the
destination. Once the source is idle, use the same allowlist as the external
volume transfer and stream the tar directly into age:

```sh
set -o pipefail
umask 077
archive="/private/tmp/CS440-issue3-$(date -u +%Y%m%dT%H%M%SZ).tar.gz.age"
COPYFILE_DISABLE=1 tar --exclude='run.lock' --exclude='STOP' --exclude='*.tmp' \
  -czf - data/agent_skills_sample.db data/agent_skills_sample.zip \
  data/issue3-full data/issue3-cache data/issue3-expanded-cache outputs/issue3-full |
  age -r "$CS440_AGE_RECIPIENT" -o "$archive"
shasum -a 256 "$archive"
```

Upload only the encrypted archive into the verified existing Courtside
folder and compare the remote checksum and size with the source. On the
destination, verify the encrypted checksum, decrypt to a local staging
directory, and verify the dataset and manifest before moving the state into
the checkout. Only the destination starts the runner after cutover.
