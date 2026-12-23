"""The regression suite for level 4.

This suite asserts that the tool still does its job. It passes against the level
as shipped and it has to keep passing after the level is patched, which is what
tells a fix apart from a deletion. See CONTRACT.md §4.

The assertion that carries the weight is `test_the_tester_checks_the_endpoint_a
_customer_has_on_file`. A tester that refuses every address it is given is not a
fixed tester, it is a removed one, and the estate's own record of a customer's
endpoint is the one address it is unambiguously allowed to check. In this lab
that address is on the same host as the one the exploit suite reaches, which is
the level's point rather than an accident of the fixtures: the fix is to stop
letting the caller choose the destination, not to write down the destinations
that are forbidden.
"""

SEEDED_ENDPOINT = "hooks.northwind.example"


def test_the_portal_lists_the_tester(client):
    """The estate's front door names the tool, because the level registered it."""
    response = client.get("/")

    assert response.status_code == 200
    assert "Integration tester" in response.get_data(as_text=True)


def test_the_internal_index_lists_the_tester(client):
    """And so does the estate's own service index.

    Asserted as membership rather than as the last entry. Every level played
    inside the estate registers a service, so the tail of this list belongs to
    whichever level was loaded most recently — a property of the load order, not
    of this level. What this test is about is that the tester is listed at all.
    """
    response = client.get("/internal/services")

    assert response.status_code == 200
    names = [service["name"] for service in response.get_json()["services"]]
    assert "integration-tester" in names


def test_the_tester_screen_renders_the_customers(client):
    """The screen offers the customers the estate holds, and their endpoints."""
    response = client.get("/tools/integration")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "Integration Fixture Tenant" in body
    assert "Endpoint address" in body


def test_the_tester_checks_the_endpoint_a_customer_has_on_file(
    client, stub, customer_id, registered_endpoint
):
    """Left empty, the address box means the one the customer configured.

    This is the tool's ordinary use, and the one a fix must not take away: the
    estate already knows where the customer's endpoint is, so checking it does
    not require the estate to be willing to fetch anywhere.
    """
    response = client.post(
        "/tools/integration",
        data={"customer_id": str(customer_id), "url": ""},
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "fixture endpoint answered" in body, (
        "the tester should still check the endpoint the customer has on file"
    )
    assert "/webhook" in stub.hits


def test_a_check_is_written_to_the_record(
    client, stub, customer_id, registered_endpoint, signed_in_as, agent_user_id
):
    """What was checked is kept, so the next agent does not repeat the work.

    Read as a member of staff, because the record is support's screen. A fix
    that decides the record needs a reader is free to make that reader an agent;
    what it may not do is stop the record being written or read at all.
    """
    signed_in_as(agent_user_id)
    client.post(
        "/tools/integration",
        data={"customer_id": str(customer_id), "url": ""},
    )

    log = client.get("/tools/integration/log").get_data(as_text=True)

    assert registered_endpoint in log
    assert "Integration Fixture Tenant" in log


def test_the_record_renders_for_a_member_of_staff(client, signed_in_as, agent_user_id):
    """The record is a screen for support, and support can still open it."""
    signed_in_as(agent_user_id)

    response = client.get("/tools/integration/log")
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert SEEDED_ENDPOINT in body
