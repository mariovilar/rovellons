#!/usr/bin/env bash
# Sync the pipeline's state between the data root and a private Cloudflare R2 bucket (S3 API).
#
# Usage:
#   scripts/cloud/state.sh <command> [DIR] [--prefix state|rebuild/<id>] [--only P1,P2]
#
#   --only P1,P2    (down and up) sync only these paths of paths.txt, not forecast/; an entry is a
#                   line of paths.txt (a directory may omit its trailing slash), else exit 2
#
#   down            bucket -> data root: every path of paths.txt, plus forecast/
#   up              data root -> bucket, with --delete: paths.txt and forecast/, except
#                   forecast/live/ (write-once: see push-live)
#   push-live       upload each forecast/live/*.parquet that is not in the bucket yet, with its
#                   SHA-256 as object metadata; a key that holds other bytes (or no hash) stops
#                   the run with exit code 3 and "live file differs: <key>", overwriting nothing
#   pull-archive D  the published live archive in the layout `rovellons rebuild --live-from` reads
#                   (ADR-0023, decision 12): D/live/week=*.parquet and D/manifest.json
#   pull-deployed   state/deployed.json -> $ROVELLONS_DATA/deployed.json (no file remote: exit 0
#                   and no local file, so the first deploy works)
#   put-deployed    $ROVELLONS_DATA/deployed.json -> state/deployed.json
#
# Environment:
#   R2_ACCOUNT_ID, R2_BUCKET   Cloudflare account and bucket (endpoint https://<id>.r2.cloudflarestorage.com)
#   R2_JURISDICTION            optional; "eu" for a bucket in the EU jurisdiction (endpoint
#                              https://<id>.eu.r2.cloudflarestorage.com); empty or unset for none
#   AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY   the R2 key pair (read by the AWS CLI; never printed)
#   ROVELLONS_DATA             data root, default "data"
#   AWS_CLI                    the AWS CLI executable, default "aws" (tests: fake_aws.sh)
#
# `down` leaves the sentinel $ROVELLONS_DATA/.state-down-ok (the prefix) as its last action, and
# removes it when it starts. `up --prefix state` refuses (exit 4) without it, so a partial `down`
# can never be followed by an `up --delete` that wipes the bucket. Workflows must call `up` to
# `state` only after `down` and `update` have succeeded. On a `rebuild/<id>` prefix `up` needs no
# `down` (a rebuild starts from a fresh root), because there `--delete` can only remove regenerable
# rebuild outputs; if a sentinel is present, it must name the same prefix (else exit 4).
# The sentinel is a dot file at the data root, never uploaded.
# With --only, `down` writes "<prefix> only=<sorted comma list of paths.txt lines>" instead of
# "<prefix>". `up` without --only then refuses (exit 4): a partial down never allows a full
# `--delete` sync. `up --only L` needs a full-down sentinel, or a partial one whose list contains
# every entry of L (exit 4 otherwise); on a rebuild prefix the sentinel stays optional, but if
# present it obeys the same rules. `up --only` leaves every other remote path, forecast/ too,
# untouched.
#
# Every sync excludes dot files and dot directories and *.part files, in both directions: the store
# and the bundle write their temporary files under dot names, and the model writes *.part files.
# A stray copy in the bucket could not be removed under the lock of the live prefix
# (ADR-0022, decision 2). Exit codes: 2 usage or environment error (ROVELLONS_DATA must not
# contain [, ? or *), 3 live file differs, 4 `up` without a successful `down`.
#
# See ADR-0022 (cloud hosting, decisions 2 and 7) and ADR-0023 (live operation, decisions 10, 12).
# The state paths are in paths.txt next to this script.

set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PATHS_FILE=$HERE/paths.txt

die() { # message [exit code]
    echo "state.sh: $1" >&2
    exit "${2:-1}"
}

usage() {
    sed -n '2,/^$/p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
    exit 2
}

# ---------------------------------------------------------------- arguments

[ "$#" -ge 1 ] || usage
COMMAND=$1
shift

PREFIX=state
ARG_DIR=""
ONLY=""
HAVE_ONLY=0
while [ "$#" -gt 0 ]; do
    case $1 in
        --prefix)
            [ "$#" -ge 2 ] || die "--prefix needs a value" 2
            PREFIX=$2
            shift 2
            ;;
        --only)
            [ "$#" -ge 2 ] || die "--only needs a value" 2
            ONLY=$2
            HAVE_ONLY=1
            shift 2
            ;;
        -*) die "unknown option: $1" 2 ;;
        *)
            [ -z "$ARG_DIR" ] || die "unexpected argument: $1" 2
            ARG_DIR=$1
            shift
            ;;
    esac
done

case $COMMAND in
    down | up | push-live | pull-deployed | put-deployed)
        [ -z "$ARG_DIR" ] || die "$COMMAND takes no argument" 2
        ;;
    pull-archive)
        [ -n "$ARG_DIR" ] || die "pull-archive needs a target directory" 2
        ;;
    *) usage ;;
esac

if [ "$HAVE_ONLY" -eq 1 ]; then
    case $COMMAND in
        down | up) ;;
        *) die "--only is only for down and up" 2 ;;
    esac
fi

if [ "$PREFIX" != state ]; then
    case $PREFIX in
        rebuild/[A-Za-z0-9_]*) ;;
        *) die "invalid prefix: must be state or rebuild/<id>" 2 ;;
    esac
    case ${PREFIX#rebuild/} in
        *[!A-Za-z0-9_.-]*) die "invalid prefix: must be state or rebuild/<id>" 2 ;;
        *) ;;
    esac
fi

for var in R2_ACCOUNT_ID R2_BUCKET AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY; do
    [ -n "${!var:-}" ] || die "$var is not set" 2
done

DATA=${ROVELLONS_DATA:-data}
case $DATA in
    *[\[\?\*]*) die "ROVELLONS_DATA must not contain [, ? or *" 2 ;;
    *) ;;
esac
SENTINEL=$DATA/.state-down-ok
case ${R2_JURISDICTION:-} in
    '') ENDPOINT=https://$R2_ACCOUNT_ID.r2.cloudflarestorage.com ;;
    eu) ENDPOINT=https://$R2_ACCOUNT_ID.eu.r2.cloudflarestorage.com ;;
    *) die "R2_JURISDICTION must be empty or eu" 2 ;;
esac
BASE=s3://$R2_BUCKET/$PREFIX
EXCLUDE_DOT=(--exclude '.*' --exclude '*/.*' --exclude '*.part')

# ---------------------------------------------------------------- helpers

r2() { # AWS CLI arguments
    "${AWS_CLI:-aws}" "$@" --endpoint-url "$ENDPOINT" --region auto
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d' ' -f1
    else
        shasum -a 256 "$1" | cut -d' ' -f1
    fi
}

# head_object KEY: returns 0 when the key exists (its sha256 metadata, or "None", in HEAD_SHA256)
# and 1 when it does not; any other failure ends the script.
HEAD_SHA256=""
head_object() {
    local err rc=0
    err=$(mktemp)
    HEAD_SHA256=$(r2 s3api head-object --bucket "$R2_BUCKET" --key "$1" \
        --query Metadata.sha256 --output text 2>"$err") || rc=$?
    if [ "$rc" -eq 0 ]; then
        rm -f "$err"
        return 0
    fi
    if grep -q -e '(404)' -e 'Not Found' "$err"; then
        rm -f "$err"
        return 1
    fi
    cat "$err" >&2
    rm -f "$err"
    die "head-object failed for $1 (exit code $rc)"
}

PATHS=()
read_paths() {
    local line
    [ -f "$PATHS_FILE" ] || die "missing $PATHS_FILE"
    while IFS= read -r line || [ -n "$line" ]; do
        case $line in
            '' | '#'*) ;;
            *) PATHS+=("$line") ;;
        esac
    done <"$PATHS_FILE"
}

# select_paths: with --only, SELECTED is the sorted list of the named paths.txt lines (an entry
# may omit the trailing slash of a directory) and ONLY_LIST is "a,b"; without it, SELECTED is all
# of PATHS, ONLY_LIST is empty and FULL is 1. Any entry not in paths.txt ends the script (exit 2).
SELECTED=()
ONLY_LIST=""
FULL=1
select_paths() {
    local entry p found sorted
    read_paths
    if [ "$HAVE_ONLY" -eq 0 ]; then
        SELECTED=("${PATHS[@]}")
        return
    fi
    FULL=0
    [ -n "$ONLY" ] || die "--only needs at least one path" 2
    case ,$ONLY, in
        *,,*) die "--only has an empty entry" 2 ;;
        *) ;;
    esac
    local entries=() chosen=""
    IFS=, read -r -a entries <<<"$ONLY"
    for entry in "${entries[@]}"; do
        found=""
        for p in "${PATHS[@]}"; do
            if [ "$entry" = "$p" ] || [ "$entry/" = "$p" ]; then found=$p; fi
        done
        [ -n "$found" ] || die "--only entry is not a line of paths.txt: $entry" 2
        chosen="$chosen$found"$'\n'
    done
    sorted=$(printf '%s' "$chosen" | LC_ALL=C sort -u)
    while IFS= read -r p; do
        SELECTED+=("$p")
        ONLY_LIST=${ONLY_LIST:+$ONLY_LIST,}$p
    done <<<"$sorted"
}

# check_sentinel: the rules of `up` (see the header)
check_sentinel() {
    local content s_prefix s_only="" p covered
    if [ ! -f "$SENTINEL" ]; then
        [ "$PREFIX" != state ] ||
            die "refusing to upload: no successful 'down' of prefix state since the data root was last used" 4
        return
    fi
    content=$(cat "$SENTINEL")
    s_prefix=${content%% only=*}
    case $content in
        *" only="*) s_only=${content#* only=} ;;
        *) ;;
    esac
    [ "$s_prefix" = "$PREFIX" ] ||
        die "refusing to upload: the last 'down' was of another prefix than $PREFIX" 4
    [ -n "$s_only" ] || return 0 # the last down was a full one
    [ "$FULL" -eq 0 ] ||
        die "refusing to upload: the last 'down' was partial (only=$s_only); use --only" 4
    for p in "${SELECTED[@]}"; do
        case ",$s_only," in
            *",$p,"*) covered=1 ;;
            *) covered=0 ;;
        esac
        [ "$covered" -eq 1 ] ||
            die "refusing to upload: $p was not fetched by the last 'down' (only=$s_only)" 4
    done
}

# ---------------------------------------------------------------- commands

cmd_down() {
    local p
    select_paths
    rm -f "$SENTINEL"
    for p in "${SELECTED[@]}"; do
        mkdir -p "$(dirname "$DATA/$p")"
        case $p in
            */)
                r2 s3 sync "$BASE/$p" "$DATA/$p" "${EXCLUDE_DOT[@]}" || die "sync down failed: $p"
                ;;
            *) r2 s3 cp "$BASE/$p" "$DATA/$p" || die "download failed: $p" ;;
        esac
    done
    if [ "$FULL" -eq 1 ]; then
        mkdir -p "$DATA/forecast"
        r2 s3 sync "$BASE/forecast/" "$DATA/forecast/" "${EXCLUDE_DOT[@]}" ||
            die "sync down failed: forecast/"
        printf '%s' "$PREFIX" >"$SENTINEL"
    else
        printf '%s only=%s' "$PREFIX" "$ONLY_LIST" >"$SENTINEL"
    fi
}

cmd_up() {
    local p
    select_paths
    check_sentinel
    for p in "${SELECTED[@]}"; do
        case $p in
            */)
                [ -d "$DATA/$p" ] || die "missing local directory: $DATA/$p"
                r2 s3 sync "$DATA/$p" "$BASE/$p" --delete "${EXCLUDE_DOT[@]}" ||
                    die "sync up failed: $p"
                ;;
            *)
                [ -f "$DATA/$p" ] || die "missing local file: $DATA/$p"
                r2 s3 cp "$DATA/$p" "$BASE/$p" || die "upload failed: $p"
                ;;
        esac
    done
    [ "$FULL" -eq 1 ] || return 0
    [ -d "$DATA/forecast" ] || die "missing local directory: $DATA/forecast"
    r2 s3 sync "$DATA/forecast/" "$BASE/forecast/" --delete --exclude 'live/*' \
        "${EXCLUDE_DOT[@]}" || die "sync up failed: forecast/"
}

cmd_push_live() {
    local f key sha uploaded=0 skipped=0
    for f in "$DATA"/forecast/live/*.parquet; do
        [ -e "$f" ] || continue
        key=$PREFIX/forecast/live/$(basename "$f")
        sha=$(sha256_of "$f")
        if head_object "$key"; then
            if [ "$HEAD_SHA256" = "$sha" ]; then
                skipped=$((skipped + 1))
                continue
            fi
            die "live file differs: $key" 3
        fi
        r2 s3 cp "$f" "s3://$R2_BUCKET/$key" --metadata "sha256=$sha" || die "upload failed: $key"
        uploaded=$((uploaded + 1))
    done
    echo "push-live: $uploaded uploaded, $skipped unchanged"
}

cmd_pull_archive() {
    mkdir -p "$ARG_DIR/live"
    r2 s3 sync "$BASE/forecast/live/" "$ARG_DIR/live" "${EXCLUDE_DOT[@]}" ||
        die "sync down failed: forecast/live/"
    r2 s3 cp "$BASE/forecast/bundle/manifest.json" "$ARG_DIR/manifest.json" ||
        die "download failed: forecast/bundle/manifest.json"
}

cmd_pull_deployed() {
    if head_object "$PREFIX/deployed.json"; then
        mkdir -p "$DATA"
        r2 s3 cp "$BASE/deployed.json" "$DATA/deployed.json" || die "download failed: deployed.json"
    else
        rm -f "$DATA/deployed.json"
        echo "pull-deployed: no deployed.json in the bucket"
    fi
}

cmd_put_deployed() {
    [ -f "$DATA/deployed.json" ] || die "missing local file: $DATA/deployed.json"
    r2 s3 cp "$DATA/deployed.json" "$BASE/deployed.json" || die "upload failed: deployed.json"
}

case $COMMAND in
    down) cmd_down ;;
    up) cmd_up ;;
    push-live) cmd_push_live ;;
    pull-archive) cmd_pull_archive ;;
    pull-deployed) cmd_pull_deployed ;;
    put-deployed) cmd_put_deployed ;;
esac
