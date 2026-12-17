"""Regression suite for level 1.

These assertions hold both before and after a correct patch.

Their job is to separate a patched application from a broken one. A player who
blocks the weakness by breaking the ticket view, by refusing every request, or
by returning a server error to everyone, fails here. Blocking the exploit is
only half of the requirement in CONTRACT.md section 4; the other half is that
normal functionality still works.
"""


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
    response = client.get("/tickets")

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_a_customer_can_still_read_their_own_ticket(signed_in, own_ticket_id):
    """The behaviour a correct patch must preserve."""
    response = signed_in.get(f"/tickets/{own_ticket_id}")

    assert response.status_code == 200, (
        "blocking the weakness must not stop customers reaching their own tickets"
    )
    assert b"Fixture ticket A" in response.data


def test_the_ticket_list_still_renders(signed_in):
    response = signed_in.get("/tickets")

    assert response.status_code == 200
    assert b"Fixture ticket A" in response.data
    assert b"Fixture ticket B" not in response.data


def test_a_missing_ticket_is_a_clean_not_found(signed_in):
    response = signed_in.get("/tickets/999999")

    assert response.status_code == 404, (
        "a ticket that does not exist should be a 404, not a server error"
    )


def test_the_application_never_returns_a_server_error(signed_in, own_ticket_id, foreign_ticket_id):
    """Refusal, not breakage.

    Whatever the application decides to do with another customer's ticket, it
    must decide it deliberately. A 500 means an unhandled failure, which is not
    a fix.
    """
    for ticket_id in (own_ticket_id, foreign_ticket_id, 999999):
        response = signed_in.get(f"/tickets/{ticket_id}")
        assert response.status_code < 500, (
            f"/tickets/{ticket_id} produced a server error"
        )
