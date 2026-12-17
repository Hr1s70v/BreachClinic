"""The level 3 regression suite.

These tests describe how ticket search is supposed to behave. They must pass
both before and after the level is patched, so they only ever assert things that
are true of a scoped search: a customer reaches their own tickets, an agent
reaches every tenant's, the status dropdown narrows what comes back, and nothing
a customer can type into the box produces a server error.

Their job is to separate a patched search from a broken one. A player who blocks
the injection by rejecting every term with a quote in it, by refusing to search
at all, or by returning a 500 to anyone who asks an awkward question, produces a
failing exploit suite and believes they are finished. This suite is what catches
them.

The refusal assertions below are written as "not a server error" rather than as
an expected status code, and deliberately so. Before the patch an unrecognised
status is ignored; after it, it may be refused. Only "it is never a 500" holds
in both states, which is what a regression suite requires.
"""

import pytest

# Terms a customer could plausibly type, and which are inert inside a pattern:
# the wildcards, the escape character, the quote characters that are not the
# string delimiter, comment separators, punctuation and something that is not
# ASCII. None of them may produce a server error, before or after the patch.
#
# An apostrophe is deliberately absent from this list, which is an odd thing to
# have to write down about a search box.
#
# In the unpatched state an apostrophe is not inert: it ends the pattern literal
# the term was pasted into, and what follows it is read as part of the statement.
# "O'Brien" is enough. The statement stops parsing, and the screen answers with a
# server error — which is true only of the broken code, so an assertion that an
# apostrophe is handled as text cannot live in a suite that has to pass before the
# patch as well as after it. The exploit suite is where it belongs, and
# findings.md asks the player to write that assertion themselves, against their
# own patch.
ORDINARY_TERMS = [
    "",
    "fixture",
    "Search fixture alpha",
    "%",
    "_",
    "%%",
    "_%_",
    "\\",
    "\\%",
    '"',
    "`",
    "100%",
    "a_b%c",
    "#",
    "&",
    "<script>",
    "ticket #1",
    "  spaced  ",
    "-",
    "--",
    ";",
    "null",
    "0",
    "Ünïcödé ✓",
    "α",
]

UNRECOGNISED_STATUSES = ["", "open", "pending", "closed", "OPEN", "open' --", "*", "none", "1"]


def search(client, term="", status=""):
    return client.get("/tickets/search", query_string={"q": term, "status": status})


# ------------------------------------------------------------------ signing in


def test_sign_in_succeeds_with_the_correct_password(client, owner_credentials):
    response = client.post("/login", data=owner_credentials)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/tickets")


def test_sign_in_is_rejected_with_the_wrong_password(client, owner_credentials):
    response = client.post(
        "/login",
        data={"username": owner_credentials["username"], "password": "not-the-password"},
    )

    assert response.status_code == 200
    assert b"Incorrect username or password." in response.data


def test_anonymous_visitors_are_sent_to_the_login_page(client):
    for path in ("/tickets", "/tickets/search", "/tickets/search?q=fixture"):
        response = client.get(path)

        assert response.status_code == 302, f"{path} should require a session"
        assert "/login" in response.headers["Location"]


# --------------------------------------------------------------- the search screen


def test_the_search_screen_renders(signed_in):
    response = search(signed_in)

    assert response.status_code == 200
    assert b"Search tickets" in response.data
    assert b'name="q"' in response.data, "the search box should still be a search box"


def test_a_customer_can_still_find_their_own_tickets(signed_in):
    """The behaviour a correct patch must preserve."""
    response = search(signed_in, "alpha")

    assert response.status_code == 200, (
        "binding the search term must not stop customers searching their own tickets"
    )
    assert b"Search fixture alpha" in response.data


def test_a_customer_can_search_the_body_of_a_ticket(signed_in):
    """The box is meant to match the message text as well as the subject."""
    response = search(signed_in, "Opened against the first")

    assert response.status_code == 200
    assert b"Search fixture alpha" in response.data


def test_a_search_does_not_return_another_tenants_tickets(signed_in):
    """The promise the feature was specified with, and the point of the level."""
    response = search(signed_in, "fixture")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture alpha" in page
    assert "Search fixture beta" not in page, "a tenant's tickets must stay its own"
    assert "Search Fixture Tenant B" not in page, "another customer's name must not be disclosed"


def test_an_empty_search_lists_the_callers_own_tickets(signed_in):
    response = search(signed_in, "")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture alpha" in page
    assert "Search fixture gamma" in page
    assert "Search fixture beta" not in page


def test_the_status_dropdown_narrows_the_results(signed_in):
    """An open-only search must not hand back a closed ticket."""
    response = search(signed_in, "fixture", status="open")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture alpha" in page
    assert "Search fixture gamma" not in page, "the status filter must still filter"


def test_a_closed_only_search_returns_only_closed_tickets(signed_in):
    response = search(signed_in, "fixture", status="closed")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture gamma" in page
    assert "Search fixture alpha" not in page


def test_a_term_that_matches_nothing_is_an_empty_result_not_an_error(signed_in):
    response = search(signed_in, "no fixture ticket says this")

    assert response.status_code == 200
    assert b"Search fixture alpha" not in response.data
    assert b"Nothing matched" in response.data


def test_an_agent_can_search_every_tenants_tickets(agent_signed_in):
    """Support staff are supposed to see everything. That must keep working."""
    response = search(agent_signed_in, "fixture")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture alpha" in page
    assert "Search fixture beta" in page
    assert "Search fixture gamma" in page


def test_a_customer_is_shown_the_search_screen_the_interface_links_to(signed_in):
    """The ticket list links to the search screen by URL, not by endpoint name."""
    listing = signed_in.get("/tickets")

    assert listing.status_code == 200
    assert b"/tickets/search" in listing.data

    response = search(signed_in)

    assert response.status_code == 200, "the screen the listing links to must answer"


# ------------------------------------------------------------------- odd inputs


@pytest.mark.parametrize("term", ORDINARY_TERMS)
def test_ordinary_punctuation_is_handled_as_text(signed_in, term):
    response = search(signed_in, term)

    assert response.status_code == 200, f"{term!r} produced {response.status_code}"


@pytest.mark.parametrize("status", UNRECOGNISED_STATUSES)
def test_a_status_the_form_cannot_send_is_ignored_or_refused(signed_in, status):
    """The dropdown is a user interface, not a control.

    Whatever the application decides to do with a status it does not offer, it
    must decide it deliberately.
    """
    response = search(signed_in, "fixture", status=status)

    assert response.status_code < 500, f"status={status!r} produced a server error"

    if response.status_code == 200:
        # An unrecognised status must not be pasted into the statement either.
        # Whatever comes back, it is the caller's own tickets.
        page = response.data.decode()
        assert "Search fixture beta" not in page


def test_no_search_produces_a_server_error(signed_in):
    """Refusal, not breakage.

    Every combination a legitimate caller can produce has to come back with a
    deliberate answer. A 500 means an unhandled failure, which is not a fix.
    """
    for term in ORDINARY_TERMS:
        for status in UNRECOGNISED_STATUSES:
            response = search(signed_in, term, status)
            assert response.status_code < 500, (
                f"q={term!r} status={status!r} produced {response.status_code}"
            )


# ------------------------------------------------------------ the rest of the app


def test_the_ticket_list_still_renders(signed_in):
    """Search was added on top of the list, and must not disturb it."""
    response = signed_in.get("/tickets")
    page = response.data.decode()

    assert response.status_code == 200
    assert "Search fixture alpha" in page
    assert "Search fixture beta" not in page


def test_a_missing_ticket_is_a_clean_not_found(signed_in):
    response = signed_in.get("/tickets/999999")

    assert response.status_code == 404, (
        "a ticket that does not exist should be a 404, not a server error"
    )


def test_the_login_page_still_renders(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert b"LumenDesk" in response.data
