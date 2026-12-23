# Finding 05 — The diagnostics console

This write up covers one weakness, which is the whole of the level. The console
the estate uses to ask whether its own hosts are up takes the host from the
operator, assembles it into the estate's reachability probe, and hands the
result to a shell — so the operator's string is read as part of the command
rather than as the name of a host.

It is worth saying plainly that there is one of these. A level of this size
usually holds two, by now, and a reader who has been working through the
assessment in order will have started to expect that. This one does not, and
looking for a second one is not the work.

---

# The console runs the operator's string

## Explanation

LumenPortal has a diagnostics console. An operator picks one of the estate's
hosts — or types in an address the index does not know about — and the portal
runs a reachability probe against it and shows the output. It is the terminal
habit the estate's own people already had, with a screen in front of it, and the
point of building it that way was fidelity: what comes back on the page is what
would have come back in the terminal.

The problem is not the probe. It is that the host the operator types is put into
the command *line*, and a command line is read by a shell. A shell reads a line
as a program and a set of instructions — where one command ends and the next
begins, what to do if the first one fails, what to feed the next one — and every
one of those instructions is spelled with punctuation. The host is expected to be
a name. Any of that punctuation, in the box, is an instruction.

So a host of `127.0.0.1` probes a host. A host of `127.0.0.1; <something>` probes
a host and then runs something. It does not matter what the something is: the
console has handed the caller the estate's own shell, running as the user the
portal runs as, inside the portal's container. This is the class the field calls
OS command injection, and this is what it looks like when it is found in the
wild: not an exotic parser bug, but a feature that wanted to behave like a
terminal and got one.

What the caller can do with it is bounded by where the portal runs and nothing
else. Read the application's own source, which is mounted into that container.
Read its configuration and its secret key. Read the database file, which in this
lab holds every customer, every ticket and every password hash — and note that
the console needs no credential to reach, so the shortest path to those hashes is
not a query at all. Read whatever the container's environment holds, which is
where credentials live when nobody has got round to a secrets store. Then use the
container as a position: the process it now controls is one the estate trusts,
which is a better position than the one level 4 borrowed.

That comparison is the lesson worth taking, because the two levels look similar
from the outside and are not. Level 4's weakness was that the estate would make a
*request* on the caller's behalf, and the fix was about where the request went.
This weakness is that the estate will run a *program* on the caller's behalf, and
there is no "where" to constrain: the answer is that it must not run one at all.
Borrowing a server's network position is a foothold. Borrowing its shell is the
machine.

---

## Root Cause

The console was written to reproduce a terminal, and a terminal's interface is a
prompt.

That sentence is the whole cause, and it is worth unpacking because it is not
carelessness. The engineer who wrote this is the estate's own — Georgi Stoyanov,
who maintains the estate's infrastructure and who is the person the migration
guide is reviewed by. The requirement was fidelity: an operator should see what
they would have seen at a shell. The cheapest way to get terminal fidelity, in
any language, is to let a shell parse the line. Every other way of running the
probe is more code for a worse copy of a thing the machine already does
perfectly. The decision was correct on its own terms, and the terms were the
problem: nobody wrote down "and the operator may put anything in the box",
because from inside the estate the operator is a colleague.

Underneath that is a category error about what the host is. The code treats it as
*text to be assembled into a command*. A host is *a value to be passed to a
program*. The difference only matters when the thing doing the assembling is an
interpreter, and that is exactly what a shell is: a language whose syntax is
punctuation, into which the caller's string has been spliced. A host name has a
shape — letters, digits, dots, dashes — and the code never asks whether the
string has that shape, because a string that came from a colleague is assumed to
be one.

The third cause is the same boundary reasoning the last finding was about, one
layer further in. The estate has no sign-in of its own; its access control is
that the network is the door. The console was therefore built on the assumption
that anybody who reaches it is already entitled to everything behind it — and on
that assumption the console is not wrong, because it is the estate's stated
design rather than a mistake inside this screen. What the assumption misses is
what "everything behind it" turns out to mean. The migration in 1.3 decided what
could reach the estate. That control governs requests arriving from outside the
network, and it has nothing to say about what a process inside the network may
do once it is running. The console is inside the network and it starts processes.

There is a detail in the estate's history here that is worth more than the
abstraction, and it runs in the opposite direction to the last one. Level 4's
weakness was written by the engineer who looks after the support screens, who had
no reason to be thinking about the proxy at all. This one was written by the
engineer who *drew* the boundary. He knows better than anyone what the proxy
refuses and what the estate cannot reach — and none of that knowledge is relevant
here, because the console does not cross the boundary. It is already inside it.
A perimeter's author is not protected by having authored it, and the control they
drew is not the control this needs. Understanding the perimeter well is not the
same as having a perimeter for the thing you are building.

---

## Secure Implementation

The shape of the fix is to stop building a command and start calling a program.

The distinction is the whole of it. A shell exists to turn a line of text into a
program and its arguments; if the program and its arguments are supplied
separately, in a form the language passes to the operating system directly, the
shell is never invoked, nothing parses the string, and no punctuation the caller
types means anything. The check to make in review is not "is this string clean"
but "is there an interpreter between this input and the program". If there is,
the input is code. Remove the interpreter, and the question disappears rather
than being answered.

So the smallest correct change is to invoke the probe as a program with the host
as one of its arguments, through the standard library's list form, with the shell
deliberately not involved. That is a small edit and it is the right one. Everything
below is what a reader should think about *after* making it.

The first thing after it is that a hand-shaped value deserves a check even when
nothing parses it. The input to this feature is a host name, and a host name has
a shape: labels of letters, digits and dashes, joined by dots, with nothing
leading a label that a program might read as an option. That check is not the fix
— with no shell there is nothing to inject — but it is the difference between a
value that is merely carried to the program and a value the program agrees to
interpret. It is also the only thing that stands between this feature and the
nearby class the references call argument injection, where a program that is
called correctly is still handed a string it reads as a flag. A fix that removes
the shell and stops there is correct for this weakness; a fix that also asks
whether the string is a host is the one that survives the next feature.

It is worth saying, because the temptation is strong and the code is short, that
stripping the punctuation is not this fix. Rejecting or removing semicolons,
pipes, ampersands, backticks, dollar signs and the rest is a denylist: it is a
list of the shell's syntax as the author remembered it, written against a parser
whose rules vary between shells and whose quoting and encoding rules are more
numerous than the list. It gets this screen and it does not get the next one, and
it trains the team to think the class is about characters rather than about
interpretation.

There is a broader version of the same change, and it is worth naming even though
it is a change to the tool rather than a fix to its weakness. The console does not
need a terminal's output in order to answer the question it exists to answer — is
this host answering — and that question can be asked from inside the process, by
opening a connection to the host and closing it. That removes the shell, the
binary and the class together. It is a larger change than this level asks for: it
changes what the screen promises, from a probe's output to a verdict, and the
check that grades this level expects the console to go on checking the hosts it
was already checking. The reason to name it at all is that it shows what the
shorter fix rests on. The feature never needed a command line, and the fidelity
to a terminal that the requirement asked for was a comfort to the operator rather
than a capability of the tool.

Finally, the two obligations that belong to any feature that runs something. The
invocation should be bounded — a deadline, and a cap on how much output the
screen will render — so that a console cannot be used to make the portal sit and
wait or to pull arbitrarily much text through a page. And the output should be
treated as untrusted content on its way to a browser, even though it came from a
program the estate chose to run: it is text produced by a command whose arguments
the caller supplied, and rendering it is a decision about the page rather than an
automatic consequence of the probe.

**A note on what this level's check does and does not establish.** The check asks
two things. It asks that the console no longer runs anything the caller put in
the box, across every syntax the suite spells out. And it asks that the console
still does its job — still probes a host in the estate, still accepts the
estate's own names, still reports a host that does not answer.

Those two together rule out the habitual answer. A console that refuses every
host it is given is not a fixed console, it is a removed one.

**A patch that strips shell punctuation out of the host passes this check**, and
that is deliberate rather than an oversight — the same decision this project made
about level 3's escaping and level 2's key rotation, for the same reason.
Verification here is behavioural, and CONTRACT.md §4 forbids grading the player's
source, so a patch that blocks every payload while the feature keeps working is
indistinguishable from the fix above and is accepted. It is a real remediation
for this input, in the narrow sense: the payloads it defuses are dead.

What it leaves open is worth understanding before stopping there. A denylist is
an inventory of one parser's syntax, written from memory, applied at one call
site, and it has to be right every time somebody adds a flag, a second probe, or
a second host field. The list above depends on which shell is on the other end —
the container's `/bin/sh` is not the developer's `bash` — and on quoting and
encoding rules that no list of characters captures. The moment the same string is
passed to a second program, or the same program is reached from a second screen,
the inventory is out of date and nothing says so. Removing the interpreter is not
a longer version of the same habit; it is the absence of the thing the habit was
managing.

What the check also does not establish is argument injection, and it does not try
to. A patch that removes the shell and passes the host straight to the program
still accepts a host that the program reads as a flag, and the suite does not
punish that, because the fix for it is a shape check on the value rather than the
removal of an interpreter. It is named here so that the reader leaves knowing the
two are different, and so that the shape check above is understood as part of the
answer rather than a bonus.

---

## References

- OWASP Top 10 — A03:2021 Injection
- OWASP OS Command Injection Defense Cheat Sheet
- OWASP Command Injection — the same class, with the shell's syntax listed in full
- CWE-78 — Improper Neutralization of Special Elements used in an OS Command
  ("OS Command Injection")
- CWE-77 — Improper Neutralization of Special Elements used in a Command
- CWE-88 — Improper Neutralization of Argument Delimiters in a Command
  ("Argument Injection") — what remains once the shell is gone
- CWE-20 — Improper Input Validation — why the shape check is a different control
  from the removal of the interpreter, and not a substitute for it
- POSIX.1 Shell Command Language — the specification of what a command line
  means, and the reason a list of forbidden characters is never complete
- Python standard library — the security considerations in the `subprocess`
  documentation, which state the difference between a command line and an
  argument list in as few words as it can be said
- OWASP Secure Coding Practices — input validation, and the treatment of output
  as untrusted content on its way to a browser

---

## Best Practices

- Ask where the interpreter is. If a caller's string reaches a shell, a template,
  an evaluator or a query parser, the string is code, whatever it was called.
- Pass values as values. A program and its arguments supplied separately cannot
  be re-parsed, and there is nothing left for the caller's punctuation to mean.
- Prefer not running a program at all — as a change to what a feature promises
  rather than as a fix to this weakness. Most things that shell out are asking a
  question the language can answer itself, and the one a console asks — is this
  host answering — is the standard example.
- Validate the shape of a value even when nothing parses it. A host name is not
  any string, and the check that says so is what keeps a correct invocation from
  becoming argument injection.
- Never reach for a denylist of characters. It is a list of one parser's syntax
  as its author remembered it, and the parser is not the one you think it is.
- Bound everything a user can make the process do: a deadline, a cap on output,
  and a limit on how much of the machine the feature is allowed to touch.
- Keep the running surface small. The portal's container needs the estate's
  reachability probe and does not need a compiler, a package manager or a
  network client; the image is part of the answer, and the level that added the
  probe added it to the image deliberately.
- Treat output from a command you ran as untrusted on the way to the page. Where
  it goes is a decision, not a default.
- Know what a screen that runs programs is exposed to. This estate's access
  control is its network, which means this console's only control is the shape of
  what it will run, and a control that has to hold on its own is worth getting
  right the first time.
- Test with the syntax rather than the payload. A suite that tries one separator
  tests one character; the fix is about the presence of a parser, so the suite
  should try the punctuation the parser knows.
- Record why the invocation looks the way it does. The next engineer will
  reasonably want terminal fidelity too, and the comment is where they find out
  what it cost the last time.
