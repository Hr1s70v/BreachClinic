# BreachClinic

A cybersecurity learning platform that runs entirely on your machine.

You play an authorised security consultant assessing a real-ish company. For
each weakness you find, you have to do four things, and only the first one is
the interesting part:

1. **Discover** it, the way an outsider would: from public information.
2. **Understand** why it exists, and what it costs.
3. **Exploit** it, locally, against a system you own.
4. **Patch** it, and prove the fix holds without breaking the product.

Most vulnerable-app exercises stop at step three. This one does not treat a
successful exploit as the finish line. A level is complete when the weakness is
blocked, normal functionality is intact, and an automated check agrees with you.

There are no flags. There is nothing to collect. Correcting the software is the
point.

---

## Quick start

The official method is Docker Compose:

```sh
docker compose up
```

Three services start. LumenDesk is then on <http://localhost:8000>, and
LumenPortal is on <http://localhost:8001>.

A local Python environment also works, and is what the test suites use:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

`run.py` builds LumenDesk unless `LAB_APP=portal` is set, which builds
LumenPortal instead. `PORT` sets the port and defaults to `8000`. Compose sets
both per service; on the host they are how you run either application by hand.

One level runs a program rather than only serving a page: level 5's diagnostics
console runs `ping`, and those suites run it too. The image installs it in
`Dockerfile`. On a host, install `iputils-ping` (or the equivalent package) before
running the level 5 suites — without it they cannot tell a fixed console from a
removed one, and they say so rather than reporting a verdict.

---

## The two applications

```
lumendesk      LumenDesk, the customer support platform    published 8000
lumenportal    LumenPortal, LumenSoft's internal estate    not published
gateway        the reverse proxy in front of the portal    published 8001
```

Two applications are built from this one codebase, and `docker compose up` runs
both.

**LumenDesk** is the product the company sells. Levels 1 to 3 are played against
it, and it is published directly on port 8000.

**LumenPortal** is the estate LumenSoft runs for itself. Levels 4 and 5 are
played here. It is not published, and it has no host port of its own.

**The gateway** is a stock `nginx:alpine` container. It holds no project code.
It publishes port 8001 and forwards inbound requests to the portal.

The portal is behind a gateway rather than published directly because of the
network it sits on. `lumenportal` is attached to an `internal` network, and
Docker gives such a network no gateway, so the portal has no route off the
compose network. A container on an internal network cannot have a published port
either, so the gateway — which sits on both networks — is what carries requests
in from your browser. The estate is reachable without being able to reach
anything itself.

`create_app()` in `app/__init__.py` builds LumenDesk, and `create_portal_app()`
builds LumenPortal. The two share everything except their screens: `db.py`,
`auth.py`, `nav.py`, `portal.py`, the level loader and `levelmeta.py` are common
to both, and the factories differ only in which blueprints they register.

A level's `level.json` names the application it attaches to with an optional
`"app"` field, `"core"` (the default) or `"portal"`. Levels 1 to 3 omit it.
Levels 4 and 5 declare `"app": "portal"`.

`./lab status` and `./lab brief <N>` print which application a level is played
against, and where to reach it, when it is not the usual one. `./lab doctor`
prints an `application` column beside every level.

---

## The lab command

```sh
./lab status              # the engagement, your progress, and this level's brief
./lab brief 2             # re-read a level's brief on its own
./lab check 1             # verify that you have fixed level 1 correctly
./lab check 2             # and level 2, when you get there
./lab check 3             # and level 3, after that
./lab check 4             # and level 4
./lab check 5             # and level 5 — the level this repository currently ends at
./lab doctor              # check the level directories themselves
./lab reset               # rebuild the database, keep your patch
./lab reset --hard        # also revert the source to the last commit
```

The same commands run inside the containers, which is where the applications are:

```sh
docker compose exec lumendesk ./lab status
docker compose exec lumendesk ./lab check 3
docker compose exec lumenportal ./lab check 4
docker compose exec lumenportal ./lab check 5
docker compose exec lumendesk ./lab reset
```

Both containers run the same image over the same mounted tree, so `./lab` works
in either. The examples use the container the level belongs to.

Everything the command needs is already in there. `Dockerfile` installs
`requirements.txt`, and `docker-compose.yml` mounts this directory at `/lab`, so
the tree the container reads is the tree you are editing.

The image ships no `.venv`. `lab` looks for `.venv/bin/python` first and
otherwise falls back to the interpreter running it, which inside the container
is the image's Python — the one with Flask and pytest on it. On the host the
same fallback applies if you have not made a virtualenv. Pick one side and stay
there: the source tree is mounted rather than copied, so a `.venv` created on
the host is visible inside the container too, and the container cannot run it.

`check` runs two suites against the running code:

- an **exploit suite**, which asserts the weakness still works. Once you patch
  it, this suite fails, and `./lab check` reports that as **BLOCKED**.
- a **regression suite**, which asserts the application still works. A patch
  that blocks the exploit by breaking the product fails here.

A failing exploit suite is a good outcome. A failing regression suite is not,
and neither is an exploit suite that passes.

`check` exits `0` when the level is fixed, `1` when it is not, and `2` when it
will not check at all. That last one is the level chain: each level is built on
the foothold the one before it establishes, so `check` refuses a level whose
prerequisites you have not finished rather than record a pass you did not earn.
`--force` checks it anyway. Reading ahead is fine — `./lab brief 4` will always
print — but only the levels you have reached count.

Nothing is ever compared against a stored solution, because there is no stored
solution anywhere in this repository. That is enforced deliberately: see
`docs/design/levels.md` in the workspace.

---

## Finding your way in

There are no accounts in the box that are meant for you.

The client has published a great deal about itself, in the places companies
normally publish things, and has made several ordinary mistakes while doing so.
That is the intended way in, and it is the whole lesson of the first level.

Read the engagement brief before you start:

```sh
cat docs/engagement.md
```

---

## What is in here

```
app/                    the core both applications are built from
app/portal.py           LumenPortal's routes and the estate's service index
app/templates/portal/   LumenPortal's markup
gateway/nginx.conf      the reverse proxy that publishes the portal
levels/                 one directory per level
testsupport/            fixtures the level suites are built from
tests/                  the check that the level framework itself still works
lab                     the command above
docs/                   the engagement brief and how to play
docker-compose.yml
```

Each level owns its own routes, seed data, tests, story and write up. Removing a
level directory, or setting its `enabled` flag to false, removes it cleanly
without touching anything else — including a screen the level added, and the
link to it.

`levels/` is read by both the application and the `lab` command, from the same
code, so there is one answer to what a level is. `./lab doctor` checks the
directories against it and reports anything malformed.

---

## Scope

Every technique here targets a lab on your own machine.

LumenSoft is fictional. Its employees are fictional. Its systems run on
localhost. Nothing in this repository authorises you to point any of it at
infrastructure you do not own, and doing so is a criminal offence in most
jurisdictions.

The credentials you will find are scoped to a reserved domain that cannot
resolve. They open nothing outside this container.

---

## License

MIT. See `LICENSE`.
