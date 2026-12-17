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

The application is then on <http://localhost:8000>.

A local Python environment also works, and is what the test suites use:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py
```

---

## The lab command

```sh
./lab status              # the engagement, your progress, and this level's brief
./lab brief 2             # re-read a level's brief on its own
./lab check 1             # verify that you have fixed level 1 correctly
./lab check 2             # and level 2, when you get there
./lab check 3             # and level 3, after that
./lab doctor              # check the level directories themselves
./lab reset               # rebuild the database, keep your patch
./lab reset --hard        # also revert the source to the last commit
```

The same commands run inside the container, which is where the application is:

```sh
docker compose exec lumendesk ./lab status
docker compose exec lumendesk ./lab check 3
docker compose exec lumendesk ./lab reset
```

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
app/              the LumenDesk application
levels/           one directory per level
testsupport/      fixtures the level suites are built from
tests/            the check that the level framework itself still works
lab               the command above
docs/             the engagement brief and how to play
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
