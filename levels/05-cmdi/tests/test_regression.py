"""The regression suite for level 5.

This suite asserts that the console still does its job. It passes against the
level as shipped and it has to keep passing after the level is patched, which is
what tells a fix apart from a deletion. See CONTRACT.md §4.

The two assertions that carry the weight are the pair about which hosts the
console will check. A console that refuses every host it is given is not a fixed
console, it is a removed one, and the tempting wrong fix here is to decide that
only the estate's own names may be probed. That fix is tempting because the
screen offers a list, and the list looks like a list of what is allowed.

It is not. The box is the interface; the list is a convenience that fills it in.
The screen exists for the operator who has a host that is not on the list — one
that was added this morning, or one whose name the index has not caught up with —
and that operator is the reason the console was built. So the suite checks a host
in the estate, and it checks an address the index has never heard of, and both of
them have to answer.

Note what is *not* asserted here. Nothing in this file says the console must
remain reachable without an identity, or must render any particular wording. The
estate has no sign-in of its own, which is a fact about the estate rather than a
property of this level, and a patch that decided this screen should know who is
asking would be a defensible change. What a patch may not do is stop the console
checking hosts, and that is what the tests below are written against.
"""

from pathlib import Path

# A host in the estate, and an address the estate's index does not hold. The
# second is a loopback address the kernel answers for without anything listening
# on it, which makes it the one "unknown address" a suite can check without the
# estate being up. See the level's conftest for why the probe has to exist.
IN_THE_ESTATE = "gateway"
NOT_IN_THE_INDEX = "127.0.0.2"


def _check(client, host):
    response = client.post("/tools/diagnostics", data={"host": host})
    return response, response.get_data(as_text=True)


def test_the_portal_lists_the_console(client):
    """The estate's front door names the tool, because the level registered it."""
    response = client.get("/")

    assert response.status_code == 200
    assert "Service diagnostics" in response.get_data(as_text=True)


def test_the_internal_index_lists_the_console(client):
    """And so does the estate's own service index.

    Level 4's write-up says the index is what names the tooling the next level is
    played on. A console the index has forgotten is a console the next player
    never finds.
    """
    response = client.get("/internal/services")

    assert response.status_code == 200
    names = [service["name"] for service in response.get_json()["services"]]
    assert "diagnostics" in names


def test_the_console_screen_offers_the_estates_hosts(client):
    """The screen is a form with the estate's hosts in it and a box to type in."""
    response = client.get("/tools/diagnostics")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Host or address" in body
    assert "gateway" in body
    assert "lumenportal" in body


def test_the_console_checks_a_host_in_the_estate(client, loopback):
    """The ordinary case: a host in the estate answers, and the page says so.

    This is the tool's job, and the one thing a fix must not take away. It is
    also why the machine running this suite needs the estate's probe on it: with
    no probe, a console that works and a console that has been removed both
    report that nothing answered.
    """
    response, body = _check(client, loopback)

    assert response.status_code == 200
    assert "reachable" in body, "the console should still report a host that answers"


def test_the_console_checks_an_address_the_index_does_not_hold(client):
    """And the case the screen was built for: a host that is not on the list.

    An operator who has just added a host, or who has an address the index has
    not caught up with, is the reason there is a box rather than only a list. A
    patch that allow-lists the estate's own names is the fix this test exists to
    refuse — it would leave the console checking the two hosts it was always
    going to check and nothing else, which is not the tool anybody asked for.
    """
    response, body = _check(client, NOT_IN_THE_INDEX)

    assert response.status_code == 200
    assert "reachable" in body, (
        "the console should check an address that is not in the estate's index"
    )


def test_a_host_that_does_not_answer_is_reported_rather_than_raised(client):
    """A name nothing resolves is an answer, not an error.

    The console's whole purpose is finding out that something is not there, so a
    host that is not there has to come back as a report. This is also the
    regression suite's standing requirement that no request produces a server
    error, whether it is allowed or refused.
    """
    response, body = _check(client, "nothing-answers-here.invalid")

    assert response.status_code == 200
    assert "unreachable" in body, (
        "a host that does not answer should be reported as unreachable"
    )


def test_an_empty_host_is_reported_rather_than_raised(client):
    """And an operator who submits the form without typing anything gets a page.

    The console is a form with a submit button; pressing it with nothing in the
    box is a thing that happens, and it is not an error.
    """
    response, body = _check(client, "")

    assert response.status_code == 200
    assert "Host or address" in body, "the console should still render its form"


def test_a_member_of_staff_can_use_the_console(client, signed_in_as, agent_user_id):
    """Whatever a patch decides about identity, staff can still run a check.

    The portal has no sign-in of its own, so a caller's identity arrives in the
    session the shared LumenDesk cookie carries. A fix is free to start reading
    it; what it may not do is stop the estate's own people using the estate's own
    console.
    """
    signed_in_as(agent_user_id)

    response, body = _check(client, "127.0.0.1")

    assert response.status_code == 200
    assert "reachable" in body


def test_the_console_is_a_level_and_not_a_core_route(client):
    """The screen is the level's, so disabling the level takes it away.

    A tool written into the core would still answer with the level switched off,
    which is the coupling CONTRACT.md §7 forbids. This is asserted from the
    outside: the route answers because the level registered it, and the level's
    own directory is what ships the markup for it.
    """
    markup = Path(__file__).resolve().parents[1] / "templates" / "diagnostics.html"

    assert markup.is_file(), "the level should ship the screen it answers with"
    assert client.get("/tools/diagnostics").status_code == 200
