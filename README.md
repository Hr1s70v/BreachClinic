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
./lab reset               # rebuild the database, keep your patch
./lab reset --hard        # also revert the source to the last commit
```

`check` runs two suites against the running code:

- an **exploit suite**, which asserts the weakness still works. Once you patch
  it, this suite fails, and `./lab check` reports that as **BLOCKED**.
- a **regression suite**, which asserts the application still works. A patch
  that blocks the exploit by breaking the product fails here.

A failing exploit suite is a good outcome. A failing regression suite is not,
and neither is an exploit suite that passes.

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
lab               the command above
docs/             the engagement brief and how to play
docker-compose.yml
```

Each level owns its own routes, seed data, tests, story and write up. Removing a
level directory, or setting its `enabled` flag to false, removes it cleanly
without touching anything else.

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
