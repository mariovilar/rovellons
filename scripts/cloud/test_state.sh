#!/usr/bin/env bash
# Tests of scripts/cloud/state.sh against scripts/cloud/fake_aws.sh (plan 4, Task 2).
#
# No network, no credentials, no real R2: the fake maps s3://bucket/key to a temp directory.
# Run: bash scripts/cloud/test_state.sh   (exit code 0 only when every test passes)
#
# Bash 3.2 compatible (macOS); every test runs in its own subshell and temp directory.

set -u

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
STATE=$HERE/state.sh
FAKE=$HERE/fake_aws.sh
PATHS_FILE=$HERE/paths.txt

ROOT_TMP=$(mktemp -d "${TMPDIR:-/tmp}/state-test.XXXXXX")
trap 'rm -rf "$ROOT_TMP"' EXIT

SECRET_KEY_ID=AKIATESTKEYID
SECRET_KEY=SECRETTESTVALUE

# ---------------------------------------------------------------- helpers

fail() {
    echo "    FAIL: $*" >&2
    exit 1
}

assert_eq() { # actual expected message
    [ "$1" = "$2" ] || fail "$3: expected '$2', got '$1'"
}

assert_file() {
    [ -f "$1" ] || fail "missing file: $1"
}

assert_no_file() {
    [ ! -e "$1" ] || fail "unexpected path: $1"
}

assert_same() { # file file
    cmp -s "$1" "$2" || fail "files differ: $1 $2"
}

assert_contains() { # text needle message
    case $1 in
        *"$2"*) ;;
        *) fail "$3: '$2' not found in: $1" ;;
    esac
}

assert_not_contains() { # text needle message
    case $1 in
        *"$2"*) fail "$3: '$2' found in: $1" ;;
        *) ;;
    esac
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | cut -d' ' -f1
    else
        shasum -a 256 "$1" | cut -d' ' -f1
    fi
}

setup() {
    T=$(mktemp -d "$ROOT_TMP/t.XXXXXX")
    export FAKE_S3_ROOT=$T/s3
    export FAKE_S3_LOG=$T/aws.log
    export ROVELLONS_DATA=$T/data
    export AWS_CLI=$FAKE
    export R2_ACCOUNT_ID=acct123
    export R2_BUCKET=bkt
    unset R2_JURISDICTION
    export AWS_ACCESS_KEY_ID=$SECRET_KEY_ID
    export AWS_SECRET_ACCESS_KEY=$SECRET_KEY
    mkdir -p "$ROVELLONS_DATA" "$FAKE_S3_ROOT/objects/bkt"
    : >"$FAKE_S3_LOG"
}

# run_state ARGS...: sets RC, OUT, ERR
run_state() {
    RC=0
    bash "$STATE" "$@" >"$T/out" 2>"$T/err" || RC=$?
    OUT=$(cat "$T/out")
    ERR=$(cat "$T/err")
}

# put FILE CONTENT: create a file (and its directory)
put() {
    mkdir -p "$(dirname "$1")"
    printf '%s\n' "$2" >"$1"
}

# make_root DIR: one file per paths.txt entry (two files inside each directory entry) and a
# forecast tree with every sub-directory the pipeline writes.
make_root() {
    local root=$1 p
    while IFS= read -r p || [ -n "$p" ]; do
        case $p in
            '' | '#'*) continue ;;
            */)
                put "$root/${p}a.bin" "a of $p"
                put "$root/${p}sub/b.bin" "b of $p"
                ;;
            *) put "$root/$p" "file $p" ;;
        esac
    done <"$PATHS_FILE"
    put "$root/forecast/hindcast/week=2025-01-06.parquet" "hindcast"
    put "$root/forecast/model/m2_model.pkl" "model"
    put "$root/forecast/bundle/manifest.json" "{\"manifest\": 1}"
    put "$root/forecast/bundle/season=2021.json.gz" "season"
    put "$root/forecast/runs/20261101T000000Z.json" "run"
}

# mark_down [PREFIX]: the sentinel a successful `down` leaves, for tests that call `up` directly
mark_down() {
    printf '%s' "${1:-state}" >"$ROVELLONS_DATA/.state-down-ok"
}

remote() { # key -> path of the object in the fake store
    printf '%s/objects/bkt/%s' "$FAKE_S3_ROOT" "$1"
}

LIVE_A=week=2026-01-05.parquet
LIVE_B=week=2026-01-12.parquet

# ---------------------------------------------------------------- tests

test_down_up_round_trip() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "up exit code ($ERR)"
    assert_file "$(remote state/raw/era5land/edh_t2m_daily.nc)"
    assert_file "$(remote state/raw/boundary/a.bin)"
    assert_file "$(remote state/raw/boundary/sub/b.bin)"
    assert_file "$(remote state/forecast/bundle/manifest.json)"

    # a live file pushed with push-live comes back with down
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a"
    run_state push-live
    assert_eq "$RC" 0 "push-live ($ERR)"

    # a second data root gets the same files back, live files included
    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down
    assert_eq "$RC" 0 "down exit code ($ERR)"
    assert_same "$copy/forecast/live/$LIVE_A" "$ROVELLONS_DATA/forecast/live/$LIVE_A"
    diff -r -x .state-down-ok "$ROVELLONS_DATA" "$copy" >"$T/diff" ||
        fail "down did not reproduce the root: $(cat "$T/diff")"

    # every call carries the endpoint and the region
    [ -s "$FAKE_S3_LOG" ] || fail "the fake logged no call"
    while IFS= read -r line; do
        assert_contains "$line" "--endpoint-url https://acct123.r2.cloudflarestorage.com" "endpoint in: $line"
        assert_contains "$line" "--region auto" "region in: $line"
    done <"$FAKE_S3_LOG"

    # up deletes a remote file whose local copy is gone
    rm "$ROVELLONS_DATA/forecast/runs/20261101T000000Z.json"
    run_state up
    assert_eq "$RC" 0 "second up exit code ($ERR)"
    assert_no_file "$(remote state/forecast/runs/20261101T000000Z.json)"
    assert_file "$(remote state/forecast/model/m2_model.pkl)"
}

test_up_skips_live() {
    setup
    make_root "$ROVELLONS_DATA"
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a"
    mark_down
    run_state up
    assert_eq "$RC" 0 "up exit code ($ERR)"
    assert_no_file "$(remote state/forecast/live/$LIVE_A)"
    assert_file "$(remote state/forecast/hindcast/week=2025-01-06.parquet)"

    # a live key already in the bucket survives an up whose local live directory lacks it
    put "$(remote state/forecast/live/$LIVE_B)" "live b remote"
    run_state up
    assert_eq "$RC" 0 "up exit code ($ERR)"
    assert_file "$(remote state/forecast/live/$LIVE_B)"
}

test_push_live_refuses_overwrite() {
    setup
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a v1"
    run_state push-live
    assert_eq "$RC" 0 "first push-live ($ERR)"
    assert_file "$(remote state/forecast/live/$LIVE_A)"

    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a v2"
    put "$ROVELLONS_DATA/forecast/live/$LIVE_B" "live b"
    run_state push-live
    assert_eq "$RC" 3 "exit code on a differing live file"
    assert_contains "$ERR" "live file differs: state/forecast/live/$LIVE_A" "message"
    assert_eq "$(cat "$(remote state/forecast/live/$LIVE_A)")" "live a v1" "remote bytes kept"
    assert_no_file "$(remote state/forecast/live/$LIVE_B)"
}

test_push_live_refuses_remote_without_hash() {
    setup
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a"
    # same bytes, but uploaded without the sha256 metadata
    put "$(remote state/forecast/live/$LIVE_A)" "live a"
    run_state push-live
    assert_eq "$RC" 3 "exit code on a remote key without the hash"
    assert_contains "$ERR" "live file differs: state/forecast/live/$LIVE_A" "message"
}

test_push_live_skips_identical() {
    setup
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a"
    run_state push-live
    assert_eq "$RC" 0 "first push-live ($ERR)"
    local meta="$FAKE_S3_ROOT/meta/bkt/state/forecast/live/$LIVE_A"
    assert_eq "$(cat "$meta")" "$(sha256_of "$ROVELLONS_DATA/forecast/live/$LIVE_A")" "stored sha256"

    : >"$FAKE_S3_LOG"
    run_state push-live
    assert_eq "$RC" 0 "second push-live ($ERR)"
    assert_not_contains "$(cat "$FAKE_S3_LOG")" "s3 cp" "no upload of an identical file"

    # a new week next to the identical one is uploaded
    put "$ROVELLONS_DATA/forecast/live/$LIVE_B" "live b"
    run_state push-live
    assert_eq "$RC" 0 "third push-live ($ERR)"
    assert_file "$(remote state/forecast/live/$LIVE_B)"
}

test_push_live_without_live_dir() {
    setup
    run_state push-live
    assert_eq "$RC" 0 "push-live with no live directory ($ERR)"
}

test_pull_archive_layout() {
    setup
    make_root "$ROVELLONS_DATA"
    put "$ROVELLONS_DATA/forecast/live/$LIVE_A" "live a"
    put "$ROVELLONS_DATA/forecast/live/$LIVE_B" "live b"
    mark_down
    run_state up
    assert_eq "$RC" 0 "up ($ERR)"
    run_state push-live
    assert_eq "$RC" 0 "push-live ($ERR)"
    # stray dot files in the bucket
    put "$(remote state/forecast/live/.tmp-week)" "stray"
    put "$(remote state/forecast/live/.hidden/x.parquet)" "stray"

    run_state pull-archive "$T/archive"
    assert_eq "$RC" 0 "pull-archive ($ERR)"
    assert_same "$T/archive/live/$LIVE_A" "$ROVELLONS_DATA/forecast/live/$LIVE_A"
    assert_same "$T/archive/live/$LIVE_B" "$ROVELLONS_DATA/forecast/live/$LIVE_B"
    assert_same "$T/archive/manifest.json" "$ROVELLONS_DATA/forecast/bundle/manifest.json"
    local dots
    dots=$(find "$T/archive" -name '.*')
    assert_eq "$dots" "" "dot files in the archive"
    local listing
    listing=$(cd "$T/archive" && find . -type f | sort | tr '\n' ' ')
    assert_eq "$listing" "./live/$LIVE_A ./live/$LIVE_B ./manifest.json " "archive files"
}

test_sync_excludes_dot_files() {
    setup
    make_root "$ROVELLONS_DATA"
    put "$ROVELLONS_DATA/forecast/hindcast/.tmp-abc" "tmp"
    put "$ROVELLONS_DATA/forecast/bundle/.bundle.tmp-1/x.json" "tmp"
    put "$ROVELLONS_DATA/forecast/model/.hidden" "tmp"
    put "$ROVELLONS_DATA/forecast/model/aoa.npz.part" "part"
    put "$ROVELLONS_DATA/raw/xema/.cache/y" "tmp"
    mark_down
    run_state up
    assert_eq "$RC" 0 "up ($ERR)"
    local stray
    stray=$(find "$FAKE_S3_ROOT/objects" -name '.*' -o -name '*.part')
    assert_eq "$stray" "" "dot or .part files uploaded"

    # and on the way down
    put "$(remote state/forecast/hindcast/.tmp-zzz)" "stray"
    put "$(remote state/forecast/.d/f)" "stray"
    put "$(remote state/forecast/model/m2_model.pkl.part)" "stray"
    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down
    assert_eq "$RC" 0 "down ($ERR)"
    stray=$(find "$copy" \( -name '.*' -o -name '*.part' \) ! -name .state-down-ok)
    assert_eq "$stray" "" "dot or .part files downloaded"
    assert_file "$copy/forecast/hindcast/week=2025-01-06.parquet"
}

test_missing_environment() {
    local var
    for var in R2_ACCOUNT_ID R2_BUCKET AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY; do
        setup
        make_root "$ROVELLONS_DATA"
        unset "$var"
        run_state up
        [ "$RC" -ne 0 ] || fail "up succeeded with $var unset"
        assert_contains "$ERR" "$var" "message names the variable"
        assert_not_contains "$ERR$OUT" "$SECRET_KEY" "secret in output"
        assert_not_contains "$ERR$OUT" "$SECRET_KEY_ID" "key id in output"
        assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made with $var unset"
    done
}

test_eu_jurisdiction_endpoint() {
    setup
    make_root "$ROVELLONS_DATA"
    R2_JURISDICTION=eu run_state up --prefix rebuild/eu1
    assert_eq "$RC" 0 "up with R2_JURISDICTION=eu ($ERR)"
    [ -s "$FAKE_S3_LOG" ] || fail "the fake logged no call"
    while IFS= read -r line; do
        assert_contains "$line" "--endpoint-url https://acct123.eu.r2.cloudflarestorage.com" "eu endpoint in: $line"
    done <"$FAKE_S3_LOG"
}

test_unknown_jurisdiction_is_refused() {
    local bad
    for bad in EU fedramp "eu " x.eu; do
        setup
        make_root "$ROVELLONS_DATA"
        R2_JURISDICTION=$bad run_state up --prefix rebuild/j1
        assert_eq "$RC" 2 "exit code for R2_JURISDICTION='$bad'"
        assert_contains "$ERR" "R2_JURISDICTION" "message names the variable"
        assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made with R2_JURISDICTION='$bad'"
    done
}

test_prefix_validation() {
    local bad
    for bad in foo state/x rebuild rebuild/ rebuild/a/b rebuild/.. ../state /state "state "; do
        setup
        make_root "$ROVELLONS_DATA"
        run_state up --prefix "$bad"
        assert_eq "$RC" 2 "exit code for prefix '$bad'"
        assert_contains "$ERR" "prefix" "message for prefix '$bad'"
        assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made for prefix '$bad'"
    done

    setup
    make_root "$ROVELLONS_DATA"
    mark_down rebuild/20261120T010203Z
    run_state up --prefix rebuild/20261120T010203Z
    assert_eq "$RC" 0 "up under a rebuild prefix ($ERR)"
    assert_file "$(remote rebuild/20261120T010203Z/raw/boundary/a.bin)"
    assert_no_file "$(remote state/raw/boundary/a.bin)"
    mark_down state
    run_state up --prefix state
    assert_eq "$RC" 0 "up under the state prefix ($ERR)"
    assert_file "$(remote state/raw/boundary/a.bin)"
}

test_up_requires_a_successful_down() {
    setup
    make_root "$ROVELLONS_DATA"

    # no prior down
    run_state up
    assert_eq "$RC" 4 "up without a prior down"
    assert_contains "$ERR" "down" "message"
    assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made"

    # a down whose last sync failed leaves no sentinel, and removes an older one
    mark_down
    FAKE_S3_FAIL_ON="/forecast/" run_state down
    [ "$RC" -ne 0 ] || fail "down succeeded although a sync failed"
    assert_no_file "$ROVELLONS_DATA/.state-down-ok"
    run_state up
    assert_eq "$RC" 4 "up after a failed down"

    # the sentinel names the prefix: a down of state does not allow an up of a rebuild
    mark_down state
    run_state up --prefix rebuild/abc
    assert_eq "$RC" 4 "up under another prefix than the down"

    # a normal down then up; the sentinel itself never reaches the bucket
    run_state up
    assert_eq "$RC" 0 "up after a down of the same prefix ($ERR)"
    local stray
    stray=$(find "$FAKE_S3_ROOT/objects" -name '.state-down-ok')
    assert_eq "$stray" "" "sentinel uploaded"
}

test_up_to_a_rebuild_prefix_needs_no_down() {
    setup
    make_root "$ROVELLONS_DATA"
    # a fresh rebuild root: no sentinel, no prior down
    run_state up --prefix rebuild/20261120T010203Z
    assert_eq "$RC" 0 "up to a rebuild prefix without a down ($ERR)"
    assert_file "$(remote rebuild/20261120T010203Z/raw/boundary/a.bin)"
    assert_eq "$(find "$FAKE_S3_ROOT/objects/bkt/state" 2>/dev/null)" "" "state/ touched"
    assert_not_contains "$(cat "$FAKE_S3_LOG")" "bkt/state" "a call under state/"

    # a sentinel that names another prefix still refuses
    mark_down state
    run_state up --prefix rebuild/20261120T010203Z
    assert_eq "$RC" 4 "up to a rebuild prefix with a sentinel naming state"
}

test_down_then_up() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "seed up ($ERR)"
    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down
    assert_eq "$RC" 0 "down ($ERR)"
    assert_eq "$(cat "$copy/.state-down-ok")" "state" "sentinel content"
    ROVELLONS_DATA=$copy run_state up
    assert_eq "$RC" 0 "up after down ($ERR)"
    local stray
    stray=$(find "$FAKE_S3_ROOT/objects" -name '.state-down-ok')
    assert_eq "$stray" "" "sentinel uploaded"
}

test_down_only_syncs_selected_paths() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "seed up ($ERR)"

    local copy=$T/data2
    : >"$FAKE_S3_LOG"
    ROVELLONS_DATA=$copy run_state down --only raw/gbif,raw/boundary
    assert_eq "$RC" 0 "down --only ($ERR)"
    assert_file "$copy/raw/gbif/a.bin"
    assert_file "$copy/raw/boundary/sub/b.bin"
    assert_no_file "$copy/raw/xema"
    assert_no_file "$copy/raw/era5land"
    assert_no_file "$copy/forecast"
    assert_not_contains "$(cat "$FAKE_S3_LOG")" "forecast" "a call for forecast/"
    assert_eq "$(cat "$copy/.state-down-ok")" "state only=raw/boundary/,raw/gbif/" "sentinel"

    # an entry with or without the trailing slash, in any order, gives the same sentinel
    ROVELLONS_DATA=$copy run_state down --only raw/gbif/,raw/boundary
    assert_eq "$RC" 0 "down --only with a slash ($ERR)"
    assert_eq "$(cat "$copy/.state-down-ok")" "state only=raw/boundary/,raw/gbif/" "sentinel"
}

test_only_rejects_unknown_entries() {
    local bad
    for bad in raw/nope raw/gbif,forecast/ forecast raw/gbif/sub "" raw/gbif,,raw/boundary; do
        setup
        make_root "$ROVELLONS_DATA"
        run_state down --only "$bad"
        assert_eq "$RC" 2 "down --only '$bad'"
        mark_down
        run_state up --only "$bad"
        assert_eq "$RC" 2 "up --only '$bad'"
        assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made for '$bad'"
    done
    setup
    run_state push-live --only raw/gbif
    assert_eq "$RC" 2 "--only on push-live"
}

test_up_only_after_a_partial_down() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "seed up ($ERR)"

    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down --only raw/gbif,raw/boundary
    assert_eq "$RC" 0 "down --only ($ERR)"
    put "$copy/raw/gbif/new.bin" "new download"
    rm "$copy/raw/gbif/a.bin"
    rm -rf "$copy/raw/xema"
    : >"$FAKE_S3_LOG"
    ROVELLONS_DATA=$copy run_state up --only raw/gbif
    assert_eq "$RC" 0 "up --only of a subset ($ERR)"
    assert_file "$(remote state/raw/gbif/new.bin)"
    assert_no_file "$(remote state/raw/gbif/a.bin)"

    # every other remote path, forecast/ included, is untouched
    assert_file "$(remote state/raw/xema/a.bin)"
    assert_file "$(remote state/raw/boundary/a.bin)"
    assert_file "$(remote state/raw/era5land/cds_tail.nc)"
    assert_file "$(remote state/forecast/model/m2_model.pkl)"
    assert_file "$(remote state/forecast/runs/20261101T000000Z.json)"
    assert_not_contains "$(cat "$FAKE_S3_LOG")" "forecast" "a call for forecast/"
    assert_not_contains "$(cat "$FAKE_S3_LOG")" "xema" "a call for xema"

    # the same list as the down also passes
    ROVELLONS_DATA=$copy run_state up --only raw/boundary,raw/gbif
    assert_eq "$RC" 0 "up --only of the same list ($ERR)"
}

test_up_after_a_partial_down_is_refused() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "seed up ($ERR)"

    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down --only raw/gbif
    assert_eq "$RC" 0 "down --only ($ERR)"
    : >"$FAKE_S3_LOG"
    ROVELLONS_DATA=$copy run_state up
    assert_eq "$RC" 4 "full up after a partial down"
    assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made"
    assert_file "$(remote state/raw/xema/a.bin)"
}

test_up_only_not_covered_by_the_down_is_refused() {
    setup
    make_root "$ROVELLONS_DATA"
    mark_down
    run_state up
    assert_eq "$RC" 0 "seed up ($ERR)"

    local copy=$T/data2
    ROVELLONS_DATA=$copy run_state down --only raw/gbif
    assert_eq "$RC" 0 "down --only ($ERR)"
    : >"$FAKE_S3_LOG"
    ROVELLONS_DATA=$copy run_state up --only raw/gbif,raw/xema
    assert_eq "$RC" 4 "up --only with an entry the down did not fetch"
    ROVELLONS_DATA=$copy run_state up --only raw/xema
    assert_eq "$RC" 4 "up --only of another path"
    assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made"

    # a full down covers any list; no down at all covers none
    ROVELLONS_DATA=$copy run_state down
    ROVELLONS_DATA=$copy run_state up --only raw/xema
    assert_eq "$RC" 0 "up --only after a full down ($ERR)"
    rm -f "$copy/.state-down-ok"
    ROVELLONS_DATA=$copy run_state up --only raw/xema
    assert_eq "$RC" 4 "up --only without a down"
}

test_data_root_with_glob_characters() {
    local bad
    for bad in 'a[b' 'a?b' 'a*b'; do
        setup
        ROVELLONS_DATA=$T/$bad run_state down
        assert_eq "$RC" 2 "exit code for ROVELLONS_DATA '$bad'"
        assert_contains "$ERR" "ROVELLONS_DATA" "message for '$bad'"
        assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made for '$bad'"
    done
}

test_usage_errors() {
    setup
    run_state
    assert_eq "$RC" 2 "no command"
    run_state frobnicate
    assert_eq "$RC" 2 "unknown command"
    run_state pull-archive
    assert_eq "$RC" 2 "pull-archive without DIR"
    run_state up --bogus
    assert_eq "$RC" 2 "unknown option"
    assert_eq "$(cat "$FAKE_S3_LOG")" "" "no call made"
}

test_deployed_round_trip() {
    setup
    run_state pull-deployed
    assert_eq "$RC" 0 "pull-deployed with nothing remote ($ERR)"
    assert_no_file "$ROVELLONS_DATA/deployed.json"

    run_state put-deployed
    [ "$RC" -ne 0 ] || fail "put-deployed succeeded without a local file"

    put "$ROVELLONS_DATA/deployed.json" '{"bundle_hash": "abc", "run_id": "1"}'
    run_state put-deployed
    assert_eq "$RC" 0 "put-deployed ($ERR)"
    assert_file "$(remote state/deployed.json)"

    cp "$ROVELLONS_DATA/deployed.json" "$T/expected.json"
    rm "$ROVELLONS_DATA/deployed.json"
    run_state pull-deployed
    assert_eq "$RC" 0 "pull-deployed ($ERR)"
    assert_same "$ROVELLONS_DATA/deployed.json" "$T/expected.json"

    # a stale local file does not survive a pull that finds nothing remote
    rm "$(remote state/deployed.json)"
    run_state pull-deployed
    assert_eq "$RC" 0 "pull-deployed with nothing remote ($ERR)"
    assert_no_file "$ROVELLONS_DATA/deployed.json"
}

test_fake_rejects_unknown_flags() {
    setup
    put "$T/src/a" "a"
    local rc=0
    bash "$FAKE" s3 sync "$T/src" "$T/dst" --bogus >/dev/null 2>&1 || rc=$?
    [ "$rc" -ne 0 ] || fail "fake accepted an unknown sync flag"
    rc=0
    bash "$FAKE" s3 cp "$T/src/a" "$T/dst" --acl public-read >/dev/null 2>&1 || rc=$?
    [ "$rc" -ne 0 ] || fail "fake accepted an unknown cp flag"
    rc=0
    bash "$FAKE" s3api head-object --bucket bkt --key k --bogus x >/dev/null 2>&1 || rc=$?
    [ "$rc" -ne 0 ] || fail "fake accepted an unknown head-object flag"
    rc=0
    bash "$FAKE" s3 mv "$T/src/a" "$T/dst" >/dev/null 2>&1 || rc=$?
    [ "$rc" -ne 0 ] || fail "fake accepted an unknown subcommand"
}

# ---------------------------------------------------------------- runner

TOTAL=0
FAILED=0
for fn in $(declare -F | awk '{print $3}' | grep '^test_'); do
    TOTAL=$((TOTAL + 1))
    if (
        "$fn"
    ); then
        echo "ok   $fn"
    else
        echo "FAIL $fn"
        FAILED=$((FAILED + 1))
    fi
done

echo "$((TOTAL - FAILED))/$TOTAL tests passed"
[ "$FAILED" -eq 0 ]
