# Assessment Note 02

LumenDesk is not only a web application.

Everything a customer can do in the browser is also reachable over an HTTP API,
and that is how LumenSoft's larger customers integrate with it. The API does not
use a session cookie. It trusts a signed token. A token says who you are and
what you may do, and the service believes what it says.

Establish whether it should.

---

You will want a token of your own before you can look at anything. The client is
not providing credentials for this piece of work either, and that has not
stopped you before.

The API will tell you what it offers if you ask it. Start there.
