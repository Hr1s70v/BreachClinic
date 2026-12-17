# Finding 01 — Ticket access control

Unlocked once you demonstrated impact.

---

## Explanation

LumenDesk lets a signed in customer read the detail page of a support ticket
using nothing more than the ticket's identifier.

The page checks that you are signed in. It never checks that the ticket is
yours. Any customer who changes the identifier in the address reaches any other
customer's ticket, including its full conversation history, and the name of the
business it belongs to.

This class of weakness is an Insecure Direct Object Reference, and in API
parlance, Broken Object Level Authorization.

It needs no tooling. It needs no exploit code. It is a browser address bar and a
number that counts upward from one.

---

## Root Cause

The application treats authentication as if it were authorization.

Those are two different questions. Authentication asks who you are.
Authorization asks what you, specifically, are allowed to touch. The ticket
endpoint answers the first and skips the second.

The deeper cause is where the authorization decision was placed. Ownership is a
property of the row being fetched, but the code fetches the row using only the
identifier from the request. The session, which is the only trustworthy source
of who is asking, never enters the query.

There is a revealing inconsistency in the same codebase. The ticket list scopes
its query to the signed in customer. The ticket detail does not. Both were
written by people who understood the requirement, and the requirement was
applied endpoint by endpoint rather than in one place. That is how this bug
class usually arrives: not from ignorance, but from authorization being a
decision each endpoint makes for itself, and one endpoint forgetting.

---

## Secure Implementation

The shape of the fix is to make the ownership constraint impossible to omit,
rather than to remember it.

Rather than fetching a ticket by identifier and then comparing the result
against the session, derive the constraint from the session and make it part of
the query. A read that cannot be expressed without an owner is a read that
cannot accidentally be executed without one.

Then put it in one place. Every path that reads a ticket should go through a
single function that takes the acting user and the identifier and returns only
what that user may see. Endpoints then cannot forget, because there is no other
way to read a ticket.

Decide deliberately what a refused read should look like. Returning "not found"
for a ticket that exists but is not yours avoids confirming that the record is
there at all, which is itself information. Returning "forbidden" is more honest
to the user and easier to debug, and it does confirm existence. Pick one, apply
it consistently, and do not let the choice differ between endpoints.

Finally, apply the same reasoning to every sibling endpoint, not just this one.
A weakness of this kind is rarely alone.

---

## References

- OWASP Top 10 — A01:2021 Broken Access Control
- OWASP API Security Top 10 — API1:2023 Broken Object Level Authorization
- CWE-639 — Authorization Bypass Through User-Controlled Key
- CWE-284 — Improper Access Control
- OWASP Authorization Cheat Sheet

---

## Best Practices

- Treat every identifier that arrives from a client as untrusted input.
- Never use a client supplied identifier as the sole selector for a record.
- Authorize at the data layer, in one reusable place, not per endpoint.
- Deny by default, and make the refusal explicit rather than incidental.
- Write negative tests: assert that a second tenant cannot reach the first
  tenant's data, and keep asserting it.
- Give every object that a user can name an owner, and check it.
- Review endpoints by asking "whose data does this return", not "is this
  authenticated".
- Log authorization refusals. A pattern of them is an attack in progress.
