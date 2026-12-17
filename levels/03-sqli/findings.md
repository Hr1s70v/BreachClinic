# Finding 03 — Ticket search

## Explanation

LumenDesk's ticket list offers a search box. A signed in customer types some
text, chooses a status if they want to, and the platform returns the tickets
that match.

The customer's own tickets. That is the promise the feature was specified with,
and it is the promise the interface repeats: the results on the search screen
are described as drawn from the tickets on your account.

The implementation does not keep that promise, because the text the customer
types is not treated as text. It is pasted into the statement that runs against
the ticket store, inside the pattern that the search matches on, and whatever
the customer types is therefore parsed as part of that statement.

The consequence is that the search box is an input to the query rather than an
input to the search. A term can be ended early, and the rest of the expression
— the part that limits the results to the caller's account — can be rewritten
by the caller. In the case examined, one short suffix turned the search into a
listing of every ticket in the instance, across every customer, with the
owning company named beside each row. The same suffix, phrased without a
comment, also neutralised the status filter, so a customer could ask for open
tickets and be handed closed ones.

The search box also reaches past the ticket table entirely. Because the
injected text becomes part of the statement, the statement can be extended with
a second result set drawn from another table, and the rows come back rendered
as ordinary search results. The `users` table is the interesting one: it holds
usernames, roles and password hashes, and its contents are not something any
customer has ever been entitled to read.

Nothing here requires tooling. It is a browser, a search box, and a string that
a developer would not have expected a customer to type.

---

## Root Cause

The immediate cause is a query assembled by string concatenation: a search
predicate built by pasting a user-supplied value into the middle of a pattern,
in the same string that carries the rest of the statement.

The revealing part is how the same function treats the caller's identity.
The condition that limits results to the caller's account *is* bound as a
parameter. Whoever wrote the function knew the correct idiom, used it for the
value that mattered most, and then interpolated the value that felt harmless.
A search term feels like a search term. The identity of the person searching
feels like a security decision. Only one of the two was treated as one.

The deeper cause is a category error about what a query string is. A statement
sent to the database is not a document that happens to contain the user's text;
it is a program, and the driver parses all of it. There is no boundary in
between where the caller's data stops and the developer's code starts, unless
one is created. Parameter binding creates it. Concatenation does not.

That is also why the account condition failed, and this is worth sitting with.
Binding the account identifier is not protection for the rest of the statement,
because the interpolated fragment is not confined to the pattern it was pasted
into — it is parsed as part of the whole expression that contains it, and that
expression is the one the account filter lives in. A correctly bound clause
next to a concatenated clause is a locked door in a wall with a hole in it.

Finally, the placement. Search, filter, sort and report endpoints are where
hand-built SQL accumulates in real codebases, because each of them needs a
clause that the previous one did not, and concatenation is the shortest path to
"only add the condition if the user asked for it". This feature was added last,
on top of a filter, by the newest developer on the team, and it shows in a way
that has nothing to do with competence and everything to do with the shape of
the problem it was solved with.

---

## Secure Implementation

Every value that reaches a statement must arrive as a bound value. Not the
search term, all of it: the pattern itself is data, and the wildcards the
search adds around the term belong to the value, added where the value is
assembled, rather than to the statement where they look convenient.

The right generalisation is to make concatenation impossible rather than
forbidden. The statement should be a fixed string that does not vary with what
the user asked for; what varies is the list of bound values. If a clause is
conditional, bind the values and let the condition decide which values are
passed, rather than which fragments are pasted.

The one case that genuinely cannot be bound is the name of a thing — a column
to sort by, a table to search, the direction of an order. Those must come from
an allow-list of known-good identifiers held in code, mapped from whatever the
user asked for, and never from the user's string itself. A filter whose values
are a fixed set, like this screen's status dropdown, should be validated against
that same set on the server, for the same reason the parameter is bound at all:
the dropdown is a user interface, not a control.

Then keep the two considerations in one place. The authorization predicate and
the search predicate belong to the same statement, assembled by the same
function, because the weakness here was created by their proximity: one was
bound, one was not, and only a reader comparing the two lines would notice.
Centralize ticket reads behind a single path, so that a new endpoint inherits
the constraint rather than repeating it.

Two defences are worth adding behind that, on the assumption that the first one
will eventually be forgotten somewhere:

- **Least privilege at the database.** The account the application connects
  with should hold only the permissions the application needs. A read path that
  cannot write, and an application user that cannot read the `users` table
  except where authentication requires it, converts a successful injection into
  a much smaller incident. This is not a substitute for binding, and it is the
  reason a well-run incident postmortem often reports a smaller blast radius
  than the vulnerability suggested.
- **Errors that say nothing.** A statement that fails should produce a generic
  failure and a log entry, never the statement and never the driver's message.
  The message that reveals the shape of a query is the first thing an attacker
  with an injection point asks for.

A bound pattern also fixes a correctness problem worth noticing on the way past.
The `%` and `_` characters are wildcards in a pattern match, so a customer
searching for a literal underscore currently searches for any character. The
term should be escaped for the pattern after it has been bound, not before, and
the escape character declared explicitly.

---

## References

- OWASP Top 10 — A03:2021 Injection
- OWASP SQL Injection Prevention Cheat Sheet
- OWASP Query Parameterization Cheat Sheet
- OWASP Input Validation Cheat Sheet — validation is not a substitute for
  parameterization
- CWE-89 — Improper Neutralization of Special Elements used in an SQL Command
- CWE-943 — Improper Neutralization of Special Elements in Data Query Logic
- CWE-20 — Improper Input Validation
- SQLite — binding values to prepared statements (the driver's own
  documentation for the API this application uses)

---

## Best Practices

- Treat any statement assembled from more than one string as a defect. Not a
  style problem, not a code smell: a defect, at the point it is written.
- Parameterize the pattern, the values, and everything else that carries user
  data. The placeholder is the only part of a statement the user may influence.
- Never assume a value is safe because it looks harmless. Search terms, page
  numbers, sort keys and filters are all inputs.
- Allow-list identifiers. Names cannot be bound, so they must be chosen from a
  set the code holds, and an unrecognised one must be refused rather than passed
  through.
- Bind the wildcards with the value. Escaping a term into the statement and
  binding the statement's shape is the weaker version of the same mistake.
- Keep the authorization predicate welded to the query it protects, in the same
  function, so that neither can be edited without the other.
- Run the application's database account with the least privilege that works,
  and give read paths read-only access.
- Log failures, not statements. An injection attempt usually announces itself
  as a query the application never meant to run.
- Write tests with metacharacters in them: a quote, a parenthesis, a comment
  sequence, a percent sign, a semicolon, and something that is not ASCII at all
  in the encoding you never thought about. Assert that each is handled as
  ordinary text, and that none of them produces a server error.
- Review search, filter, export and reporting endpoints specifically. They are
  where a codebase's hand-built SQL collects, and where a code review that only
  looks at the newest diff will never find it.
- When an ORM is in use, do not drop to raw SQL for the convenience of one
  awkward clause. If you must, bind it — and read that one line twice.
