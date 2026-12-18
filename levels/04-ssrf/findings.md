# Finding 04 — The integration tester

This write up covers two weaknesses, in the order the exploit suite attacks
them. The first is the tester: a feature that fetches an address a caller
supplied, and the estate that is reachable because of it. The second is the
record the tester keeps of what it fetched, which anybody who can reach the
portal can read.

They are not the same mistake and they do not have the same fix, but they are
in the same screen, which is how both of them were found.

---

# First — the tester fetches whatever it is given

## Explanation

LumenPortal has an integration tester. An agent pastes in the address a customer
has configured for their notifications, the portal goes and looks at it, and the
result is shown back: whether it answered, how it answered, and what it said.

The feature is a reasonable one. Nobody at LumenSoft can see a customer's own
endpoint from the outside, and support had been answering the question by hand
with a terminal for years. What the tester does is ask the question from
LumenSoft's side of the network, which is the only place the answer is available.

The problem is whose position that request is made from. The address is a
caller's string. The request is made by the server. The caller therefore borrows
everything the server can reach, and the server can reach a great deal that the
caller cannot.

The portal is reached through a reverse proxy, and the proxy is a real boundary.
It publishes the portal and refuses every path under `/internal/`, the API the
estate's own services call each other on. Ask the proxy for one of those paths
from a browser and it answers 404 without the application ever seeing the
request. Paste the same path into the tester and the estate's own service index
comes back, because the request is now made from inside, where no proxy is
involved.

That is the whole of the class, and this is its name: Server-Side Request
Forgery. What the caller cannot open, the caller can ask the server to open, and
the answer comes back rendered as an ordinary result on an ordinary screen.

What was reached in the case examined is the estate describing itself: the
services it runs, what each of them is for, the routing rules its proxy is
configured with, and whatever else its own API answers. None of that was written
for a browser, and none of it was ever meant to be read by anyone who is not a
part of the estate. The same technique aimed at a cloud deployment reaches
instance metadata endpoints, which is the payoff this class is usually known
for; the estate here has no route off its own network, which is a property of
this lab rather than of the class, and the section below on where the fix goes
says why that matters.

Nothing here needs tooling. It is a form field, an address, and a courtesy the
feature extends to whoever is filling in the form.

This is also the first weakness in the assessment where the attacker's position
is not the attack position. Every screen so far was reachable by the player
directly. This one is not, and the request that matters is one the player cannot
make and the server makes for them.

---

## Root Cause

The feature answers a question about somebody else's problem from its own side
of the connection, and never considers what its own side of the connection
contains.

Every part of it was written correctly for the question support asked. Take an
address, fetch it, show what came back. Nobody wrote the sentence "and it may
fetch anything the estate itself can reach", because nobody was thinking about
the estate at the time — and that missing sentence is the vulnerability.

The deeper cause is a category error about addresses. The code treats a URL as
data, and a URL is not data: it is a destination. Filtering the string is not the
same as controlling where the request goes, because the string is a name, and a
name is resolved by the machine that makes the request, at the moment it makes
it. `http://127.0.0.1:8000/`, `http://2130706433:8000/`, `http://[::1]:8000/`
and a hostname that resolves to any of them are four different strings and one
destination. A check written against the text is a check written against
spelling.

The systemic cause is where the estate's boundary lives. `/internal/` is not
routable from outside, and that is a correct and deliberate control, enforced by
a real proxy rather than by a story. But it answers one question — what may an
outside caller reach? — and the fetcher is not an outside caller. The proxy
decides what enters the network; it has no opinion about what a program inside
the network does once it is running. A control drawn at the perimeter of a
network does not survive a component that can originate requests from within it.
In the language of the field this is a confused deputy: the caller does not have
the authority to read the estate's internal API, and the server, which does, is
persuaded to exercise it on the caller's behalf.

There is a detail in the estate's history that makes this more than an
abstraction. The proxy arrived in one release and the tester in the next, written
by different people for completely different reasons — one is an infrastructure
change, the other is a support tool — and neither had any reason to be aware of
the other. The tester landed inside the boundary that the proxy had just drawn,
which is precisely the direction of travel that a perimeter control cannot see.
It is the ordinary way this bug is created: not by removing a control, but by
adding a component on the wrong side of one.

A smaller, sustaining cause is the mental model underneath the feature. It feels
safe because it is a read. It is a `GET`; it changes nothing; it returns a status
code and a body. But read-only describes what the request does to the target. It
says nothing about what the request reveals to the caller, and the reveal here is
the whole of the target's answer, delivered to somebody who was not entitled to
ask the question.

---

## Secure Implementation

The shape of the fix is to stop asking which destinations are forbidden and start
deciding which ones are allowed — and to make that decision in the component that
opens the connection, at the moment it opens it.

Begin with the feature's own question, which is much narrower than the form
suggests. Support does not need to fetch any address on the internet. Support
needs to check the endpoint a particular customer has configured for
notifications, and the estate already knows what that endpoint is, because the
customer stored it. So the input does not have to be an address at all: it can be
the customer or the configuration record, resolved server-side to the endpoint
held in the database for that account. An address chosen from data the caller is
already entitled to see is not a filter applied to a dangerous input; it is the
feature, and the dangerous input never exists. This is the smallest correct
change and it is worth trying before anything cleverer.

There are cases where an address genuinely must be arbitrary — a tester for an
endpoint that has not been saved yet, an integration that follows a customer's
redirect. Where that is true, the control belongs at connect time and it must
judge the address the connection is about to be made to, not the string that was
typed. That means: resolve the host, decide about the address that came back, and
connect to that same address without resolving again. Resolving twice is the
opening for DNS rebinding, where a name answers with a permitted address while
the check runs and an interesting one when the connection is made. It means
following redirects no further than necessary and judging each hop the same way,
or not following them at all. And it means denying by default: nothing fetches
anything until something in the code has said it may.

String matching is not that control, and it is worth being blunt about why.
Decimal, octal and shortened forms of IPv4 addresses, IPv6 and IPv4-mapped IPv6
forms, bracketed and unbracketed spellings, a trailing dot, a name that resolves
to loopback: this is not an exotic list, it is the ordinary set of ways to write
"the same machine". Every denylist is a list of the addresses its author happened
to remember, and the gap between the list and the destination is exactly the
space this vulnerability lives in.

The architectural half of the fix is the more durable one, and it is the reason
this lab is built the way it is. A fetcher's blast radius is decided by where the
fetcher sits. If the component that makes outbound requests has no interface that
can reach the estate, then no amount of cleverness in the address it is given
will get it there — including a redirect, including a name that resolves
internally, including a bug nobody has thought of yet. This lab applies that
reasoning in reverse and for a different reason: the portal sits on a network
with no route out, so a feature that will fetch any address can be shipped in a
teaching environment without becoming a scanner aimed at the machine the player
is sitting at. The same reasoning, applied to what the fetcher may reach, is the
fix.

Alongside it, the internal API should stop assuming that reachability is
identity. An API whose callers are services on a network should authenticate them
as services — a credential every service holds, checked at the endpoint — rather
than inferring trust from the fact that the request arrived. Not being routed and
not being reachable are different properties, and the entire distance between
them is this level. An internal API that answered only callers holding a service
credential would have turned this finding into a 401.

Two smaller obligations belong to the same fix. The request should be bounded:
a timeout, a size limit, and a restriction on where it may go, so that an
interactive screen cannot be used to make the server sit and wait or to pull an
arbitrarily large body through it. And the answer should not be handed to the
browser unfiltered. A response body from an arbitrary origin is untrusted content
being rendered in the portal's own page, and on the way there the outbound
request should carry none of the caller's session, none of the estate's internal
headers, and nothing else the target has no business receiving.

**A note on what this level's check does and does not establish.** The check asks
two things of a patch, and the second one is the interesting half. It asks that
the tester no longer fetches an address its caller chose. It also asks that the
tester still checks the endpoint the estate has on file for a customer — because
a tester that refuses every address it is given is not a fixed tester, it is a
removed one.

Those two together rule out the answer this class usually attracts. A patch that
refuses `127.0.0.1` by name, and nothing else, does not pass: the endpoint the
estate holds for a customer is on the same host in this lab, so a denylist of
loopback addresses refuses the estate's own work along with the attack. That is
the level's point rather than an accident of the fixtures. The fix is to stop
letting the caller choose the destination, not to write down the destinations
that are forbidden, and a check that let the second pass would be a check that
rewarded the wrong habit.

What the check does not establish is address-awareness, and it does not try to. A
patch that removes the caller's choice passes without ever having to know that
`2130706433` is `127.0.0.1`, which is the whole of the argument above: the fix is
not to recognise the address, it is to stop asking the caller for one. Where an
address genuinely must be arbitrary — a tester for an endpoint that has not been
saved yet, an integration that follows a customer's redirect — the reader is back
in the territory this section opened with, and the remainder is theirs.

---

## References

- OWASP Top 10 — A10:2021 Server-Side Request Forgery (SSRF)
- OWASP Server-Side Request Forgery Prevention Cheat Sheet
- CWE-918 — Server-Side Request Forgery (SSRF)
- CWE-441 — Unintended Proxy or Intermediary (Confused Deputy)
- CWE-610 — Externally Controlled Reference to a Resource in Another Sphere
- RFC 6890 — Special-Purpose IP Address Registries (the ranges a reader should
  recognise: loopback, link-local, private use)
- AWS EC2 Instance Metadata Service and the GCP metadata server — the
  conventional payoff of this class, and unreachable from this lab by design
- OWASP Unvalidated Redirects and Forwards Cheat Sheet — the same trust in a
  caller's string, one hop later

---

## Best Practices

- Decide the destination, not the string. A check that runs on the text before
  the request is made is a check on something other than where the request goes.
- Prefer removing the input to filtering it. "Fetch the endpoint stored on this
  account" is a smaller feature and an unhackable one; "fetch whatever the form
  says" is an open door with a guard posted at it.
- Resolve once, judge, then connect to that address. Two resolutions are one
  rebinding.
- Deny by default, and allow-list. A denylist is an inventory of what the author
  remembered, and the destination is chosen by whoever is filling in the form.
- Expect the shapes you did not think of: decimal, octal, shortened,
  IPv4-mapped, bracketed, trailing dot, existing-localhost name. Learn them once,
  and treat the list as a warning about the approach rather than as a fix.
- Treat "it is only a GET", "it is only JSON", "it is an internal address" and
  "the address was validated" as no defence at all. The question is not what the
  request does, it is who is making it.
- Give the component that talks to other people's systems the smallest network
  position that works. A fetcher that cannot reach the estate cannot be talked
  into reaching the estate.
- Authenticate internal callers. Being on the network is not an identity.
- Do not let the proxy be the only control. Anything that runs inside the
  perimeter has already crossed it.
- Bound the outbound request: timeout, maximum size, no credentials attached to
  it, and no internal headers.
- Never render a fetched body into your own page untested. It is
  attacker-influenced content arriving inside your origin, and showing it is a
  different decision from fetching it.
- Write a record of every fetch — who asked for it, where it went, what came
  back. Then read the next section, because a record like that is its own
  problem.

---

# Second — the record the tester keeps

## Explanation

The tester keeps a record of what it has checked: the address, the customer the
address belongs to, when it was checked, and what came back. It is shown on the
tool, one link from the portal's front door, and it is a completely sensible
thing for support to want. An agent about to spend ten minutes on a customer's
webhook would very much like to know that a colleague checked the same address
an hour ago and it answered fine.

The record is not scoped to anybody. Whoever opens the screen sees every entry,
which is to say every address support has tested on behalf of every customer,
with the customer's name beside it and the outcome. Nothing is hidden behind a
role, and nothing is hidden behind an account, because the estate never asks for
one: the portal's assumption is that the network is the door, and anyone who
walks through it is staff.

That assumption is worth stating precisely, because it is easy to read as "the
estate has no way of knowing who is calling" and that is not what is true. The
estate is reached through the same browser as everything else in this
assessment, and the browser sends the same session cookie it sends to LumenDesk.
The identity is in the request. The portal does not read it, and no screen in the
estate has ever needed it to, because every screen was written on the assumption
that the only people who arrive are people who were already allowed to.

The entries are not neutral. A customer's notification endpoint is frequently
secret in its own right — an unguessable path is often the only thing protecting
a webhook from strangers, which is exactly why the guidance everywhere is to
treat a webhook URL as a credential. The record collects them, attributes them
to named customers, and confirms which of them are live. It also records what
support has checked on the estate's own side, and an address that support tested
and got an answer from is an address worth testing.

This is the same class of weakness as the very first finding in the assessment —
the ticket that rendered for anybody who changed the number in the address bar —
on a different screen, in a different application, three levels later. Nothing
about it is specific to the estate or to the tester. A list that belongs to
somebody was rendered to everybody, which is all that the class has ever been.

It is worth being precise about how it is found, because that is the part that
makes it a level rather than a trick. There is no clue for it and none is needed.
The screen is in the application the player is already inside, it is one link
away from the front door, and the brief asks them to look at the whole of the
tool rather than the part of it they were sent for. A weakness that can only be
found by guessing is a weakness that teaches nothing; the point of this one is
that a thorough look at the screen already in front of you is enough.

---

## Root Cause

The read is not constrained by the identity of the reader.

The specific mechanism is that the record is a table with no owner in the sense
the application checks, and the screen that renders it selects every row. Nobody
forgot a comparison that was supposed to be there. There was never a comparison
to forget: the object was not designed with a reader in mind.

That is the immediate cause, and the deeper one is the same assumption that runs
under the whole estate. Authorization asks two separate questions — who is this,
and what may they touch — and the estate has never answered the first one inside
this application. It answers the question at the network's edge instead: is this
request from inside? That is a statement about reachability, and it is being used
as if it were a statement about entitlement. The result is an application in
which every screen is entitled to every row, and the only thing keeping a
customer's data away from anybody is that nobody untrusted has got that far.

The third cause is about what kind of object the record is. It was written as
operational history: it exists so that the next agent does not repeat the last
agent's work. Objects like that accumulate, because they are useful, and their
row is naturally about the actor who created it — which address I checked, and
what happened. Then the same object is rendered as a shared screen, and the
question "who is this page for?" stops having an answer. It was for support,
which is a team and not a reader, and every member of a team is a different
person with a different entitlement.

---

## Secure Implementation

The shape of the fix is the same as it was for the ticket read, and it holds for
the same reason: make the constraint part of the read rather than a decision each
screen makes for itself. A record is fetched for a reader, by the reader, and a
read that cannot be expressed without a reader is a read that cannot accidentally
run without one.

That will immediately raise a real question, and the question is worth answering
deliberately rather than by default. Support may genuinely want the list shared:
two agents working the same customer should not duplicate each other's work. If
the history is meant to be shared, then it is a permission, and the permission
belongs in the code as an explicit thing that is checked — a role on the account,
a claim on the request, a group the reader is a member of — with a refusal path
and a test. What is not acceptable is the version that exists now, where the
shared view is produced by the absence of any check at all. Those two
implementations look identical to every user and completely different to an
auditor.

The estate's larger gap has to be closed for any of this to mean anything.
An application that cannot tell one caller from another cannot make an
authorization decision, so the portal needs to know who is using it — and the
fact that the network was supposed to guarantee that is exactly the assumption
this level falsifies. Once the portal knows who is reading, the record has a
reader, and the read has something to check against.

Beyond that, separate the two objects that are currently one. What support needs
is a short working history, per customer, that helps the next agent — and the
narrowest version of that is scoped to the caller, or to the customer being
looked at, rather than to the estate. What an incident needs is a record of who
did what and when, which is a different thing with a different audience and a
different retention period. Building the first out of the second is how an audit
trail ends up on a screen in the lobby.

Two habits are worth carrying from this one regardless of how the record is
reshaped. Whatever else is on the record, the answer body from an arbitrary
address is not needed after the check it was fetched for, and a record that keeps
it is keeping a copy of somebody else's system. And the addresses themselves
deserve a second thought even for an entitled reader: a list of what somebody has
tested, including the internal ones, is a map of where to look next, which is the
argument this very write up makes in its own first section.

---

## References

- OWASP Top 10 — A01:2021 Broken Access Control
- OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization
- OWASP Authorization Cheat Sheet
- OWASP Logging Cheat Sheet — logging is a security control, and what is written
  down is a different decision from what is displayed
- CWE-862 — Missing Authorization
- CWE-284 — Improper Access Control
- CWE-639 — Authorization Bypass Through User-Controlled Key
- CWE-532 — Insertion of Sensitive Information into Log File
- CWE-200 — Exposure of Sensitive Information to an Unauthorized Actor

---

## Best Practices

- Give every row a reader, at the moment the row is designed. If you cannot say
  who is entitled to it, you are not ready to store it.
- "Inside the perimeter" is a statement about reachability. It is never an
  authorization decision, and the perimeter moves.
- Authorize at the data layer, in one path, so that a new screen inherits the
  constraint instead of repeating the mistake.
- Make a shared view an explicit permission with a name, not a consequence of
  nobody having written a check.
- Ask what a record is for before deciding who may see it. A working history, an
  audit trail and a product feature are three objects, and building one out of
  another is how a screen appears in the wrong place.
- Treat the record's contents as data in their own right. Addresses, hostnames,
  endpoint paths and customer identifiers are reconnaissance when they are
  collected in one place.
- Keep addresses and outcomes; do not keep the response body. The bug report you
  needed it for is closed.
- Test with two actors. One writes, the other reads, and the second one sees
  nothing. Where the application cannot tell them apart, that is the finding
  rather than the test.
- Log the refusal as well as the read. A list of entries that were not allowed is
  usually the earliest evidence that somebody is working through the screen.
