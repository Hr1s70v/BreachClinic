# Getting started

## 1. Start the lab

```sh
docker compose up
```

The application comes up on <http://localhost:8000>.

You will land on a sign in page. You do not have an account.

---

## 2. Read the engagement

```sh
./lab status
```

That prints the engagement — who the client is, what they have asked for, what
you are not allowed to touch — and then the brief for the level you are on. It
takes a minute, and it explains why the next step is the next step.

Each level opens with one of those briefs. It tells you what the client is asking
you to establish, not where the weakness is or how to fix it. Read it: it is the
only thing that tells you what you are meant to be looking at.

To read one again, or to read ahead to a level you have not reached:

```sh
./lab brief        # the level you are on
./lab brief 2      # any level by number
```

---

## 3. Find your way in

The client has not issued you credentials, on purpose. They want to know what a
stranger could work out from what they publish.

So work it out. A company that has been running since 2018 leaves a trail:
documentation, onboarding material, sample code, an account convention they are
a bit too fond of writing down.

The application itself is a reasonable place to start looking. So is the
company's public footprint, if you can find it.

When you have a working account, sign in.

---

## 4. Do the work

Once you are in, look around the way a customer would. Then look around the way
someone who is not supposed to be there would.

When you can demonstrate impact, you will know, because the brief stops being
hypothetical.

---

## 5. Patch it

The code is on your machine. Edit it.

The application runs with the reloader on, so a change to the source takes effect
without restarting anything.

Patch the weakness properly. Not by disabling the feature, and not by making the
endpoint refuse everyone, because the check will catch that.

---

## 6. Verify

```sh
./lab check 1
```

Four outcomes:

- **STILL PRESENT** — the weakness is reachable. Keep working.
- **PARTIAL** — some of the ways in are closed and the rest still work. A level
  is finished when every one of them is refused, so this is not a fix yet.
- **BLOCKED, but regression FAILED** — you broke something. Blocking an exploit
  by breaking the product is not a fix.
- **Passed** — blocked and still working. Progress is recorded.

The exit code says the same thing: `0` fixed, `1` checked and not fixed, `2`
refused to check. A refusal is the level chain — each level is built on the
foothold the one before it establishes, so `check` will not record a level whose
prerequisites you have not finished. `./lab check 3 --force` checks it anyway,
and reading ahead with `./lab brief` is always fine.

---

## 7. Read the write up

A level that passes prints its write up in the terminal, straight after the
verdict. You can also read it at your own pace:

```sh
cat levels/01-idor/findings.md
```

Explanation, root cause, how to implement it securely, references, and practices
worth carrying to the next one.

The write up tells you the shape of a correct fix. It deliberately does not give
you the patch.

---

## If you get stuck

```sh
./lab reset          # rebuild the database, keep your patch
./lab reset --hard   # revert the source to the last commit as well
./lab status         # reminder of where you are
./lab doctor         # check the level directories themselves
```

`reset` never asks you to reclone anything, and it never throws away a patch you
are part way through writing.

---

## Writing a level

See `docs/design/levels.md` in the workspace. It defines what a level owns and
what it must ship, and `docs/design/level-template/` beside it is a skeleton to
copy.

The short version: a level directory holds its routes, its seed data, its
exploit suite, its regression suite, its story, and its write up. The
application registers the routes only while the level is enabled, and it is
`./lab doctor` that tells you whether you got the directory right.
