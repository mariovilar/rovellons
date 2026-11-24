#!/usr/bin/env bash
# Test double for the AWS CLI v2, used by test_state.sh (select it with AWS_CLI).
#
# It emulates exactly the calls scripts/cloud/state.sh makes and rejects every other
# subcommand and flag, so a typo in state.sh cannot pass silently:
#
#   s3 sync SRC DST [--delete] [--exclude PATTERN]...
#   s3 cp SRC DST [--metadata sha256=HEX]
#   s3api head-object --bucket B --key K --query Metadata.sha256 --output text
#
# plus --endpoint-url and --region on every call, which are accepted and ignored (the tests read
# them from the call log). s3://bucket/key maps to $FAKE_S3_ROOT/objects/bucket/key; the sha256
# metadata of an object sits in $FAKE_S3_ROOT/meta/bucket/key. Every call is appended to
# $FAKE_S3_LOG (default: none). Exclude patterns are shell globs matched against the path relative
# to the sync source, where * also matches / (as in the AWS CLI); with --delete, excluded
# destination files are left alone (as in the AWS CLI).
#
# Difference from the real CLI: the fake copies a file when the bytes differ (cmp), while the real
# `s3 sync` decides by size and modification time. A test that passes here therefore does not show
# that a same-size file with an older mtime is synced by the real CLI.
# Set FAKE_S3_FAIL_ON=TEXT to make every call whose arguments contain TEXT fail with exit 1.

set -euo pipefail

: "${FAKE_S3_ROOT:?FAKE_S3_ROOT is not set}"

die() {
    echo "fake_aws: $*" >&2
    exit 2
}

[ -z "${FAKE_S3_LOG:-}" ] || echo "$*" >>"$FAKE_S3_LOG"

# Failure injection: when FAKE_S3_FAIL_ON is set and the call's arguments contain it, fail
# (exit 1) before doing anything.
case "$*" in
    *"${FAKE_S3_FAIL_ON:-$'\x01'}"*)
        echo "fake_aws: injected failure (FAKE_S3_FAIL_ON)" >&2
        exit 1
        ;;
    *) ;;
esac

[ "$#" -ge 2 ] || die "usage: fake_aws.sh s3 sync|cp ... | s3api head-object ..."
service=$1
command=$2
shift 2

# ---------------------------------------------------------------- arguments

positional=()
excludes=()
delete=0
metadata=""
bucket=""
key=""
query=""
output=""
endpoint=""
region=""

need_value() { # flag count
    [ "$2" -ge 2 ] || die "$1 needs a value"
}

while [ "$#" -gt 0 ]; do
    flag=$1
    case "$service $command $flag" in
        "s3 sync --delete")
            delete=1
            shift
            ;;
        "s3 sync --exclude")
            need_value "$flag" "$#"
            excludes+=("$2")
            shift 2
            ;;
        "s3 cp --metadata")
            need_value "$flag" "$#"
            metadata=$2
            shift 2
            ;;
        "s3api head-object --bucket")
            need_value "$flag" "$#"
            bucket=$2
            shift 2
            ;;
        "s3api head-object --key")
            need_value "$flag" "$#"
            key=$2
            shift 2
            ;;
        "s3api head-object --query")
            need_value "$flag" "$#"
            query=$2
            shift 2
            ;;
        "s3api head-object --output")
            need_value "$flag" "$#"
            output=$2
            shift 2
            ;;
        *" --endpoint-url")
            need_value "$flag" "$#"
            endpoint=$2
            shift 2
            ;;
        *" --region")
            need_value "$flag" "$#"
            region=$2
            shift 2
            ;;
        --*) die "unsupported flag for $service $command: $flag" ;;
        *)
            positional+=("$flag")
            shift
            ;;
    esac
done
: "$endpoint" "$region" # accepted and ignored

# ---------------------------------------------------------------- helpers

is_s3() { case $1 in s3://*) return 0 ;; *) return 1 ;; esac }

object_path() { echo "$FAKE_S3_ROOT/objects/${1#s3://}"; }

meta_path() { echo "$FAKE_S3_ROOT/meta/${1#s3://}"; }

excluded() { # relative path
    local pattern
    for pattern in ${excludes[@]+"${excludes[@]}"}; do
        # shellcheck disable=SC2254  # the pattern is meant to be a glob
        case $1 in $pattern) return 0 ;; esac
    done
    return 1
}

# copy_file SRC DST: DST is a local path or an s3:// URI; SRC likewise
copy_file() {
    local src=$1 dst=$2 from to
    if is_s3 "$src"; then from=$(object_path "$src"); else from=$src; fi
    if is_s3 "$dst"; then to=$(object_path "$dst"); else to=$dst; fi
    mkdir -p "$(dirname "$to")"
    cp "$from" "$to"
    if is_s3 "$dst"; then
        rm -f "$(meta_path "$dst")" # an upload replaces the metadata
        if [ -n "$metadata" ]; then
            mkdir -p "$(dirname "$(meta_path "$dst")")"
            printf '%s' "${metadata#sha256=}" >"$(meta_path "$dst")"
        fi
    fi
}

# ---------------------------------------------------------------- s3 sync

do_sync() {
    [ "${#positional[@]}" -eq 2 ] || die "s3 sync needs SRC and DST"
    [ -z "$metadata" ] || die "--metadata is not supported by s3 sync"
    local src=${positional[0]} dst=${positional[1]} src_dir dst_dir f rel
    src=${src%/}
    dst=${dst%/}
    if is_s3 "$src"; then src_dir=$(object_path "$src"); else src_dir=$src; fi
    if is_s3 "$dst"; then dst_dir=$(object_path "$dst"); else dst_dir=$dst; fi
    if [ ! -d "$src_dir" ]; then
        # an absent local directory is an error; an absent prefix is an empty listing
        if is_s3 "$src"; then src_dir=""; else
            echo "The user-provided path $src does not exist." >&2
            exit 255
        fi
    fi
    if [ -n "$src_dir" ]; then
        while IFS= read -r f; do
            rel=${f#"$src_dir"/}
            if excluded "$rel"; then continue; fi
            if [ -f "$dst_dir/$rel" ] && cmp -s "$f" "$dst_dir/$rel"; then continue; fi
            copy_file "$src/$rel" "$dst/$rel"
        done < <(find "$src_dir" -type f | sort)
    fi
    if [ "$delete" -eq 1 ] && [ -d "$dst_dir" ]; then
        while IFS= read -r f; do
            rel=${f#"$dst_dir"/}
            if excluded "$rel"; then continue; fi
            if [ -n "$src_dir" ] && [ -f "$src_dir/$rel" ]; then continue; fi
            rm -f "$f"
            if is_s3 "$dst"; then rm -f "$(meta_path "$dst/$rel")"; fi
        done < <(find "$dst_dir" -type f | sort)
    fi
}

# ---------------------------------------------------------------- s3 cp

do_cp() {
    [ "${#positional[@]}" -eq 2 ] || die "s3 cp needs SRC and DST"
    local src=${positional[0]} dst=${positional[1]} from
    case $metadata in
        "" | sha256=*) ;;
        *) die "only --metadata sha256=VALUE is emulated" ;;
    esac
    [ -z "$metadata" ] || is_s3 "$dst" || die "--metadata needs an s3:// destination"
    if is_s3 "$src"; then from=$(object_path "$src"); else from=$src; fi
    if [ ! -f "$from" ]; then
        echo "fatal error: An error occurred (404) when calling the HeadObject operation: Key \"$src\" does not exist" >&2
        exit 1
    fi
    is_s3 "$src" || is_s3 "$dst" || die "s3 cp needs one s3:// side"
    copy_file "$src" "$dst"
}

# ---------------------------------------------------------------- s3api head-object

do_head_object() {
    [ "${#positional[@]}" -eq 0 ] || die "head-object takes no positional argument"
    [ -n "$bucket" ] && [ -n "$key" ] || die "head-object needs --bucket and --key"
    [ "$query" = "Metadata.sha256" ] && [ "$output" = "text" ] ||
        die "only --query Metadata.sha256 --output text is emulated"
    local uri="s3://$bucket/$key"
    if [ ! -f "$(object_path "$uri")" ]; then
        echo "An error occurred (404) when calling the HeadObject operation: Not Found" >&2
        exit 254
    fi
    if [ -f "$(meta_path "$uri")" ]; then cat "$(meta_path "$uri")"; else printf 'None'; fi
    printf '\n'
}

case "$service $command" in
    "s3 sync") do_sync ;;
    "s3 cp") do_cp ;;
    "s3api head-object") do_head_object ;;
    *) die "unsupported command: $service $command" ;;
esac
