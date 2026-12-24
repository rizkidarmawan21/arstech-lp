#!/usr/bin/env bash
# Publish the blog articles whose date has come. Run by arstech-publish.service.
#
# 1. Fetch the live branch into a temporary folder.
# 2. Ask build.py --due which articles are dated today. The build.py used is
#    the one in this checkout. It reads the fetched files as data (schedule
#    and front matter), so no fetched code runs here.
# 3. If every such URL answers 200, do nothing.
# 4. Otherwise ask Coolify for a forced (no-cache) rebuild and poll until the
#    URLs answer 200. On timeout, exit 1 so the unit shows failed. The next
#    timer run retries.
set -euo pipefail

REPO_URL="${ARSTECH_REPO_URL:-https://github.com/rizkidarmawan21/arstech-lp.git}"
BRANCH="${ARSTECH_BRANCH:-redesign/arstech-studio}"
APP_UUID="${COOLIFY_APP_UUID:-ecird72pz4djkpdmg0vfise2}"
COOLIFY_URL="${COOLIFY_URL:?COOLIFY_URL is not set, see deploy/README.md}"
TOKEN_FILE="${ARSTECH_TOKEN_FILE:-$HOME/.config/arstech-publish/token}"
WAIT_SECONDS="${ARSTECH_WAIT_SECONDS:-900}"

here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
build_py="$here/../build.py"
export GIT_TERMINAL_PROMPT=0

log() {
    printf '%s %s\n' "$(date -Is)" "$*"
}

all_live() {
    local url code
    for url in "$@"; do
        code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 "$url" || true)"
        if [ "$code" != 200 ]; then
            log "not live yet (HTTP $code): $url"
            return 1
        fi
    done
    return 0
}

check_token() {
    if [ ! -f "$TOKEN_FILE" ]; then
        log "token file is missing: $TOKEN_FILE"
        exit 1
    fi
    case "$(stat -c %a "$TOKEN_FILE")" in
        600|400) ;;
        *) log "token file must have mode 600: $TOKEN_FILE"; exit 1 ;;
    esac
}

coolify_deploy() {
    # The token reaches curl through a config on stdin. It is never in argv,
    # the environment or the log.
    {
        printf 'header = "Authorization: Bearer '
        tr -d '\r\n' < "$TOKEN_FILE"
        printf '"\n'
    } | curl -fsS --max-time 60 -X POST -K - -o /dev/null \
        "$COOLIFY_URL/api/v1/deploy?uuid=$APP_UUID&force=true"
}

main() {
    T="$(mktemp -d)"
    trap 'rm -rf -- "${T:?}"' EXIT

    git clone --quiet --depth 1 --branch "$BRANCH" -- "$REPO_URL" "$T/site"

    due="$(env -u BUILD_DATE python3 -I "$build_py" --due --root "$T/site")"
    if [ -z "$due" ]; then
        log "no article is dated today on $BRANCH"
        exit 0
    fi
    mapfile -t urls <<< "$due"

    if all_live "${urls[@]}"; then
        log "all live: ${#urls[@]} article(s)"
        exit 0
    fi

    check_token
    log "requesting a forced rebuild of Coolify app $APP_UUID"
    coolify_deploy

    deadline=$(( $(date +%s) + WAIT_SECONDS ))
    until all_live "${urls[@]}"; do
        if [ "$(date +%s)" -ge "$deadline" ]; then
            log "not live after ${WAIT_SECONDS}s, the next timer run retries"
            exit 1
        fi
        sleep 30
    done
    log "live: ${urls[*]}"
}

main "$@"
