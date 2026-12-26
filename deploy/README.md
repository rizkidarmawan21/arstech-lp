# Publishing the dated articles

## Gate: push or merge only after the articles are approved

The Coolify app uses the `Dockerfile` pack (owner confirmed, 2026-12-26). Under the old `static` pack Coolify served
the whole repository root: `src/`, `build.py`, `deploy/` and `tests/` would become public, and so would the source of
articles that are not due yet. The `Dockerfile` pack copies only the built output, so that exposure is gone.

Coolify auto deploy is on for the live branch, so a push deploys it. Do NOT push this branch, and do NOT merge it into
`main`, until the articles are approved (see item 4 under "Before you install").

Nothing in this folder is installed or enabled. The files are ready; the steps below are for the owner to run,
after the decisions listed under "Before you install".

## What runs

- `publish-due.sh` clones the live branch (default `main`) into a temporary folder. The clone is
  tried 3 times, each under `timeout 300`, with 30 seconds between tries. It then runs `build.py --due --root <clone>`,
  which prints the URL of every article that is due: dated on or before today. If all of them answer 200, the script
  does nothing. Otherwise it asks Coolify for a forced rebuild (`POST /api/v1/deploy?uuid=...&force=true`, no Docker
  cache), polls the URLs for up to `ARSTECH_WAIT_SECONDS` (default 900), and exits 1 on timeout so the unit shows
  failed. The next timer run retries. Because the check covers every due article, a missed day is published by the
  next run.
- The script refuses a `COOLIFY_URL` that is not `https://`, or `http://127.0.0.1` or `http://localhost`.
- `arstech-publish.timer` starts the service at 07:00 and 13:00 Asia/Jakarta. `Persistent=true` runs a missed run
  at the next start.
- `arstech-publish.service` is a user unit and is NOT sandboxed. The unit runs as `admin` and can read and write
  whatever `admin` can, including the token file. This host has `apparmor_restrict_unprivileged_userns=1`, so the
  namespace-based directives (`ProtectHome`, `ProtectSystem`, `ReadOnlyPaths`, `PrivateTmp`) and
  `CapabilityBoundingSet=` do not work in a user unit; `CapabilityBoundingSet=` makes it fail with status 218. Only
  `NoNewPrivileges`, `RestrictSUIDSGID` and `LockPersonality` are set. For isolation a system unit with its own
  user is needed.

## Fetched code is not executed by the publisher

The clone is read as data. The script runs `build.py` from this checkout, and that code only parses the clone's
`src/schedule.txt`, the manifest and the front matter of the articles, and prints URLs. It writes nothing and runs no
hooks. Before reading, `build.py --due` refuses, with an error that names the path and never prints content: any
symlink on the way to an input, any path that resolves outside the clone, any file that is not a regular file, and
any file over 1 MB. Keep this checkout on a branch whose `build.py` you have reviewed.

Coolify's Dockerfile pack is different: its build runs the repository's `Dockerfile`, which runs `build.py` from the
branch, inside the image build. That is the normal build and is part of any deploy with that pack.

## Before you install (owner decisions, level 3)

1. Deploy access. `project.md` says `read-only`, which means no deploy. A timer that deploys needs a value set by
   you, with its conditions, in `project.md`.
2. Coolify build pack. Done: the app uses the `Dockerfile` pack (owner confirmed, 2026-12-26). Before the switch the
   `static` pack served the whole repository root, including `src/` and `build.py`, so a dated article in `src/` was
   readable on the public site before its date. The `Dockerfile` pack copies only the built output.
3. The token. Create a Coolify API token with deploy rights for this app only. The agent does not create or copy it.
4. Publication. The public repository shows every file on the live branch, including the source of unpublished
   articles. Push only when the articles are approved.
5. Coolify app settings, before the first deploy from this branch (owner): build pack `Dockerfile`; turn on
   "Disable build cache" (`disable_build_cache`, present in Coolify 4.7.13). Never set `BUILD_DATE` in Coolify: it
   fixes the day for every build. The publisher's all-due check repairs a stale image on its next run, because an
   article that is due but not yet in the image does not answer 200 and triggers a forced rebuild.

## Install (owner)

Run these as the `admin` user on the server:

```sh
# 1. Token: create the file with an editor, never on a command line, then lock it.
mkdir -p ~/.config/arstech-publish
nano ~/.config/arstech-publish/token          # paste the token, save
chmod 600 ~/.config/arstech-publish/token

# 2. Environment for the unit. Replace the host with the real Coolify URL (https, or http on 127.0.0.1 or localhost).
printf '%s\n' 'COOLIFY_URL=https://COOLIFY-HOST' > ~/.config/arstech-publish/env
chmod 600 ~/.config/arstech-publish/env

# 3. The checkout the unit runs from must exist at this path.
ls ~/agents/arstech-lp/repos/arstech-lp/deploy/publish-due.sh

# 4. Units: copy, reload, check, enable.
mkdir -p ~/.config/systemd/user
cp ~/agents/arstech-lp/repos/arstech-lp/deploy/arstech-publish.service \
   ~/agents/arstech-lp/repos/arstech-lp/deploy/arstech-publish.timer \
   ~/.config/systemd/user/
systemctl --user daemon-reload
systemd-analyze --user verify ~/.config/systemd/user/arstech-publish.service ~/.config/systemd/user/arstech-publish.timer
sudo loginctl enable-linger admin             # lets user timers run without a login
systemctl --user enable --now arstech-publish.timer
systemctl --user list-timers arstech-publish.timer
```

Dry run before the first timer run. This only reads the live branch and prints the due URLs:

```sh
T="$(mktemp -d)" && git clone --depth 1 --branch main https://github.com/rizkidarmawan21/arstech-lp.git "$T/site" \
  && python3 -I ~/agents/arstech-lp/repos/arstech-lp/build.py --due --root "$T/site"; rm -rf -- "${T:?}"
```

Logs: `journalctl --user -u arstech-publish.service -n 50`.

## Rollback

1. Stop the timer: `systemctl --user disable --now arstech-publish.timer`. Check with `systemctl --user list-timers`.
2. Coolify. To go back to the `static` pack, the deploy must roll back to a commit whose `src/pages/blog/` holds no
   article that is not yet due. Under the `static` pack, `src/` is public, so any future article in the target commit
   would be published. This counts as a deploy under `project.md`'s deploy access.
3. Revoke the token in Coolify and delete `~/.config/arstech-publish/token` if the publisher is not coming back.
4. The units can stay in `~/.config/systemd/user/` disabled. Remove them with
   `rm ~/.config/systemd/user/arstech-publish.{service,timer}` and `systemctl --user daemon-reload`.

## Notes

- Dates: `build.py` uses the day in Asia/Jakarta (UTC+7). The timer runs in Asia/Jakarta too, so the two agree.
- Docker cache: `RUN python3 build.py` is cached by Docker. With `BUILD_DATE` empty, a non-forced deploy on a later
  day can reuse the output of an earlier build, so the new article is missing. That is why go-live step 5 turns off
  the build cache in Coolify. The publisher's `force=true` request also skips the cache.
- Coolify API: `POST /api/v1/deploy` with `uuid` and `force` in the query. Checked against `routes/api.php` and
  `DeployController::deploy` of the installed Coolify 4.7.13 (container `coolify`). `GET` on that route returns 405
  "This endpoint has changed to a POST request", so the script must send `-X POST`. `force` is read with
  `$request->boolean('force')`, so the query string works.
- Token handling: the token goes to curl through a config on stdin (`curl -K -`). It is never in argv or the log, and
  the script refuses a token file that is not mode 600 or 400.
