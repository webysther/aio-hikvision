#!/usr/bin/env bash
# Publish a release of aiohikvision: a GitHub release whose notes are the first sentence
# of each change of the version's section of CHANGELOG.md, with a link to the whole
# section. Publishing it runs .github/workflows/release.yml, which tests, builds and
# uploads the package to PyPI.
#
# Usage: ./publish.sh VERSION [--dry-run] | list | next
#
#   ./publish.sh 0.2.0            publish v0.2.0
#   ./publish.sh 0.2.0b1          publish v0.2.0b1 as a pre-release
#   ./publish.sh 0.1.0            v0.1.0 exists: only update its notes
#   ./publish.sh 0.2.0 --dry-run  show the notes and run the checks, change nothing
#   ./publish.sh list             the releases on GitHub, from the newest
#   ./publish.sh next             the next patch, minor and major version, and the
#                                 next beta
#
# The notes come from CHANGELOG.md (scripts/release_notes.py): the "## [VERSION]" section,
# or "## [Unreleased]" when there is none, grouped by its headings, each change cut to its
# first sentence, and a link to the section in the changelog of the tag. The release commit
# ("Release VERSION") sets __version__ in src/aiohikvision/__init__.py to VERSION and, for
# a stable release, names and dates that section "## [VERSION] - YYYY-MM-DD"; a beta leaves
# the changelog as it is.
#
# The commit being released must be on GitHub and the Tests and Parity workflows must
# have passed on it. Parity runs only on demand: the release starts it on the commit when
# it has not run there. While they run, the release waits for them, and nothing (commit,
# tag, release) is made before they pass.
set -euo pipefail

readonly CHANGELOG=CHANGELOG.md
readonly VERSION_FILE=src/aiohikvision/__init__.py
readonly NOTES_SCRIPT=scripts/release_notes.py
readonly BRANCH=main
readonly REQUIRED_WORKFLOWS=(Tests Parity)
# Of those, the ones that run only on demand: started on the commit when they have not run there
readonly ON_DEMAND_WORKFLOWS=(Parity)
# How many releases "list" shows
readonly LIST_LIMIT=20
# How often to ask GitHub about the running workflows, how long to wait for them, and
# how long one may take to start after a push (seconds)
readonly WORKFLOW_POLL=10
readonly WORKFLOW_WAIT=1800
readonly WORKFLOW_START=120

usage() {
  awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
  exit "${1:-0}"
}
die() {
  echo "error: $*" >&2
  exit 1
}
step() { printf '\n==> %s\n' "$*"; }

# In a dry run, report what would stop the release and go on.
problems=0
check() {
  if $dry_run; then
    echo "[dry-run] would stop: $*" >&2
    problems=$((problems + 1))
  else
    die "$*"
  fi
}
# In a dry run, print the commands that change something instead of running them.
run() {
  if $dry_run; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

version=""
dry_run=false
for arg in "$@"; do
  case $arg in
    -n | --dry-run) dry_run=true ;;
    -h | --help) usage ;;
    -*)
      echo "Unknown option: $arg" >&2
      usage 2
      ;;
    *)
      [[ -z $version ]] || usage 2
      version=${arg#v}
      ;;
  esac
done
[[ -n $version ]] || usage 2

# The stable versions of the tags on GitHub, from the newest.
published_versions() {
  git ls-remote --tags --refs origin 'v*' |
    awk '{ sub(/^refs\/tags\/v/, "", $2); print $2 }' |
    { grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' || true; } |
    sort -t . -k1,1nr -k2,2nr -k3,3nr
}

# The number of the last beta of $1 on GitHub, 0 when it has none.
last_beta() {
  git ls-remote --tags --refs origin "v$1b*" |
    awk -v prefix="refs/tags/v$1b" '
      index($2, prefix) == 1 { n = substr($2, length(prefix) + 1); if (n ~ /^[0-9]+$/ && n + 0 > last) last = n + 0 }
      END { print last + 0 }
    '
}

# The next patch, minor and major version after the latest stable one on GitHub, the
# one that __version__ (a beta of it too: 0.3.0b9 marks 0.3.0) or a
# "## [X.Y.Z] - Unreleased" section already holds marked, and the next beta: of the
# marked version, else of the patch.
next_versions() {
  local latest major minor patch code_version pending kind next marks target=""
  latest=$(published_versions | head -n 1)
  IFS=. read -r major minor patch <<<"${latest:-0.0.0}"
  code_version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$VERSION_FILE")
  code_version=${code_version%%b*}
  pending=$(sed -n 's/^## \[\([0-9][0-9.]*\)\] - Unreleased$/\1/p' "$CHANGELOG" | head -n 1)
  for kind in patch minor major; do
    case $kind in
      patch) next=$major.$minor.$((patch + 1)) ;;
      minor) next=$major.$((minor + 1)).0 ;;
      major) next=$((major + 1)).0.0 ;;
    esac
    marks=""
    [[ $next == "$code_version" ]] && marks=$VERSION_FILE
    [[ $next == "$pending" ]] && marks=${marks:+$marks, }$CHANGELOG
    if [[ -n $marks ]]; then
      [[ -n $target ]] || target=$next
      printf '%s %s   (%s)\n' "$kind:" "$next" "$marks"
    else
      printf '%s %s\n' "$kind:" "$next"
    fi
  done
  target=${target:-$major.$minor.$((patch + 1))}
  printf 'beta:  %sb%s\n' "$target" "$(($(last_beta "$target") + 1))"
}

cd "$(dirname "$0")"
command -v gh >/dev/null || die "the GitHub CLI (gh) is required"
gh auth status >/dev/null 2>&1 || die "gh is not logged in: run 'gh auth login'"

case $version in
  list | next)
    case $version in
      list) gh release list --limit "$LIST_LIMIT" ;;
      next) next_versions ;;
    esac
    exit 0
    ;;
esac

[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+(b[0-9]+)?$ ]] ||
  die "invalid version '$version', expected X.Y.Z or X.Y.ZbN (e.g. 0.2.0 or 0.2.0b1)"
readonly tag="v$version"
beta=false
[[ $version == *b* ]] && beta=true
release_version=${version%%b*}
readonly heading="## [$release_version]"
readonly unreleased="## [Unreleased]"

# The heading of the version's section, or the unreleased one when it has none yet (the
# script stops, saying so, when neither has notes), and the notes. Their link points at the
# heading as the release commit below leaves it: a stable release dates the section today.
today=$(date +%F)
section=$(python3 "$NOTES_SCRIPT" "$version" --section)
notes_file=$(mktemp)
trap 'rm -f "$notes_file"' EXIT
python3 "$NOTES_SCRIPT" "$version" --date "$today" >"$notes_file"

step "Notes of $tag"
cat "$notes_file"

# An existing release only gets its notes updated.
if gh release view "$tag" >/dev/null 2>&1; then
  step "$tag is already published: updating its notes"
  run gh release edit "$tag" --notes-file "$notes_file"
  $dry_run || echo "Done: $(gh release view "$tag" --json url --jq .url)"
  exit 0
fi

step "Checking the repository"
[[ $(git branch --show-current) == "$BRANCH" ]] ||
  check "not on the $BRANCH branch"
[[ -z $(git status --porcelain) ]] ||
  check "uncommitted changes: commit or stash them first"
git fetch --quiet origin "$BRANCH"
if ! git merge-base --is-ancestor "origin/$BRANCH" HEAD; then
  check "$BRANCH is behind origin/$BRANCH: pull first"
elif [[ $(git rev-parse HEAD) != $(git rev-parse "origin/$BRANCH") ]]; then
  check "$BRANCH has commits not on GitHub: push them and wait for the tests"
fi
code_version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$VERSION_FILE")
[[ -n $code_version ]] || check "$VERSION_FILE has no __version__"
git ls-remote --exit-code --tags origin "refs/tags/$tag" >/dev/null &&
  check "the tag $tag already exists on GitHub"

# Not the tests: the Tests workflow, checked next, ran them on this very commit
step "Running the checks"
bin=""
[[ -x .venv/bin/python ]] && bin=.venv/bin/
"${bin}ruff" format --check .
"${bin}ruff" check .
"${bin}mypy"

step "Checking the workflows of $(git rev-parse --short HEAD)"
# The state of each required workflow on HEAD: passed, failed (conclusion), running,
# or missing (not started yet: it can take a while after a push).
workflow_states() {
  local runs
  runs=$(gh run list --commit "$(git rev-parse HEAD)" \
    --json workflowName,status,conclusion \
    --jq '.[] | "\(.workflowName)\t\(.status)\t\(.conclusion)"')
  for workflow in "${REQUIRED_WORKFLOWS[@]}"; do
    awk -F '\t' -v name="$workflow" '
      $1 == name { print name "\t" ($2 == "completed" ? ($3 == "success" ? "passed" : "failed " $3) : "running"); found = 1; exit }
      END { if (!found) print name "\tmissing" }
    ' <<<"$runs"
  done
}
# A workflow that runs only on demand is started on this commit (the tip of BRANCH on
# GitHub, checked above) when it has not run there; a dry run only says so.
started_here=()
for workflow in "${ON_DEMAND_WORKFLOWS[@]}"; do
  if workflow_states | grep -qx "$workflow"$'\tmissing'; then
    run gh workflow run "$workflow" --ref "$BRANCH"
    started_here+=("$workflow")
  fi
done
# A real release waits for the running workflows, asking again every WORKFLOW_POLL
# seconds; a dry run only reports them.
started=$SECONDS
last=""
while :; do
  states=$(workflow_states)
  pending=$(awk -F '\t' '$2 == "running" || $2 == "missing"' <<<"$states")
  waited=$((SECONDS - started))
  if [[ -z $pending ]] || $dry_run || ((waited >= WORKFLOW_WAIT)); then
    break
  fi
  # One failed already: the release would stop anyway
  grep -q $'\tfailed' <<<"$states" && break
  # A workflow that has not started after WORKFLOW_START seconds will not
  if ! grep -q $'\trunning$' <<<"$pending" && ((waited >= WORKFLOW_START)); then
    break
  fi
  waiting=$(cut -f1 <<<"$pending" | paste -sd, - | sed 's/,/, /g')
  if [[ $waiting != "$last" ]]; then
    echo "Waiting for $waiting (asking every ${WORKFLOW_POLL} s, Ctrl-C to stop)"
    last=$waiting
  fi
  sleep "$WORKFLOW_POLL"
done
while IFS=$'\t' read -r workflow state; do
  case $state in
    passed) echo "$workflow: passed" ;;
    missing)
      if $dry_run && [[ " ${started_here[*]} " == *" $workflow "* ]]; then
        echo "$workflow: would be started on this commit"
      else
        check "the $workflow workflow did not run on this commit"
      fi
      ;;
    failed*) check "the $workflow workflow failed (${state#failed }): fix it first" ;;
    running)
      if $dry_run; then
        check "the $workflow workflow is still running (a release waits for it)"
      else
        check "the $workflow workflow is still running after $((WORKFLOW_WAIT / 60)) min: try again later"
      fi
      ;;
  esac
done <<<"$states"

if ((problems)); then
  echo >&2
  die "dry run: $problems problem(s) would stop the release"
fi

# The release commit: the version in the code and, for a stable release, its section
# named and dated (from "## [Unreleased]" or "## [X.Y.Z] - Unreleased").
step "The release commit"
if $dry_run; then
  echo "[dry-run] __version__ $code_version -> $version"
  if ! $beta && { [[ $section == "$unreleased" ]] || grep -qxF "$heading - Unreleased" "$CHANGELOG"; }; then
    echo "[dry-run] '$section...' -> '$heading - $today'"
  fi
  echo "[dry-run] git commit -m 'Release $version'"
else
  sed -i.bak "s/^__version__ = \".*\"$/__version__ = \"$version\"/" "$VERSION_FILE" && rm -f "$VERSION_FILE.bak"
  if ! $beta; then
    dated=$(mktemp)
    awk -v unreleased="$unreleased" -v pending="$heading - Unreleased" -v section="$section" \
      -v to="$heading - $today" '
      !done && (($0 == unreleased && section == unreleased) || $0 == pending) { $0 = to; done = 1 }
      { print }
    ' "$CHANGELOG" >"$dated"
    mv "$dated" "$CHANGELOG"
  fi
  if git diff --quiet -- "$VERSION_FILE" "$CHANGELOG"; then
    echo "Nothing to change: $version is already in the code and the changelog"
  else
    git commit --quiet -m "Release $version" -- "$VERSION_FILE" "$CHANGELOG"
    echo "Release $version: $(git rev-parse --short HEAD)"
  fi
fi

step "Publishing $tag"
release_flags=()
$beta && release_flags+=(--prerelease)
run git push --quiet origin "$BRANCH"
run gh release create "$tag" --title "$tag" --notes-file "$notes_file" \
  --target "$(git rev-parse HEAD)" "${release_flags[@]}"
if $dry_run; then
  echo
  echo "Dry run: nothing was changed."
  exit 0
fi

step "Waiting for the PyPI publication"
run_id=""
for _ in {1..20}; do
  run_id=$(gh run list --workflow release.yml --branch "$tag" --limit 1 \
    --json databaseId --jq '.[0].databaseId // empty')
  [[ -n $run_id ]] && break
  sleep 3
done
[[ -n $run_id ]] || die "the Release workflow did not start: check GitHub Actions"
gh run watch "$run_id" --exit-status ||
  die "the Release workflow failed: fix it, then 'gh run rerun $run_id --failed'"
echo
echo "Published: https://pypi.org/project/aiohikvision/$version/"
