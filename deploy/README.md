# Publishing the dated articles

Nothing in this folder is installed or enabled. The files are ready; the steps below are for the owner to run,
after the decisions listed under "Before you install".

## What runs

- `publish-due.sh` clones the live branch (default `redesign/arstech-studio`) into a temporary folder and runs
  `build.py --due --root <clone>`. That prints the URL of each article dated today. If all of them answer 200, the
  script does nothing. Otherwise it asks Coolify for a forced rebuild (`POST /api/v1/deploy?uuid=...&force=true`, no
  Docker cache), polls the URLs for up to `ARSTECH_WAIT_SECONDS` (default 900), and exits 1 on timeout so the unit
  shows failed. The next timer run retries.
- `arstech-publish.timer` starts the service at 07:00 and 13:00 Asia/Jakarta. `Persistent=true` runs a missed run
  at the next start.
- `arstech-publish.service` is a user unit with hardening: no capabilities, no new privileges, read-only system and
  home, a private `/tmp`, and read access only to the token folder.

## Fetched code is not executed by the publisher

The clone is read as data. The script runs `build.py` from this checkout, and that code only parses the clone's
`src/schedule.txt` and front matter and prints URLs. It writes nothing and runs no hooks. Keep this checkout on a
branch whose `build.py` you have reviewed.

Coolify's Dockerfile pack is different: its build runs the repository's `Dockerfile`, which runs `build.py` from the
branch, inside the image build. That is the normal build and is part of any deploy with that pack.

## Before you install (owner decisions, level 3)

1. Deploy access. `project.md` says `read-only`, which means no deploy. A timer that deploys needs a value set by
   you, with its conditions, in `project.md`.
2. Coolify build pack. The app uses the `static` pack, which serves the whole repository root, including
   `src/` and `build.py`. A dated article in `src/` is therefore readable on the public site before its date. The
   Dockerfile pack copies only the built output, so the switch removes that exposure. It is a production change:
   decide it in `decisions.md` first.
3. The token. Create a Coolify API token with deploy rights for this app only. The agent does not create or copy it.
4. Publication. The public repository shows every file on the live branch, including the source of unpublished
   articles. Push only when the articles are approved.

## Install (owner)

Run these as the `admin` user on the server:

```sh
# 1. Token: create the file with an editor, never on a command line, then lock it.
mkdir -p ~/.config/arstech-publish
nano ~/.config/arstech-publish/token          # paste the token, save
chmod 600 ~/.config/arstech-publish/token

# 2. Environment for the unit. Replace the host with the real Coolify URL.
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

Dry run before the first timer run. This only reads the live branch and prints today's URLs:

```sh
T="$(mktemp -d)" && git clone --depth 1 --branch redesign/arstech-studio https://github.com/rizkidarmawan21/arstech-lp.git "$T/site" \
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
- Docker cache: the image build caches `RUN python3 build.py`. A forced rebuild (`force=true`) skips the cache, so
  the build sees the new day. `ARG BUILD_DATE` in the Dockerfile lets a build pass an explicit date instead, which
  also changes the cache key.
- Coolify API: `POST /api/v1/deploy` with `uuid` and `force` in the query. Checked against `routes/api.php` and
  `DeployController::deploy` of the installed Coolify 4.7.13 (container `coolify`). `GET` on that route returns 405
  "This endpoint has changed to a POST request", so the script must send `-X POST`. `force` is read with
  `$request->boolean('force')`, so the query string works.
- Token handling: the token goes to curl through a config on stdin (`curl -K -`). It is never in argv or the log, and
  the script refuses a token file that is not mode 600 or 400.
