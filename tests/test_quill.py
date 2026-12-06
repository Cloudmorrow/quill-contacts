"""Contacts's tests: the real record store and gate, and quill.py, on this machine.

`cm quill test` runs them; `cm quill test --sandbox` runs the same tests
with quill.py in the sandbox, as a server runs it.
"""

import pytest

from cloudmorrow.quill.testing import Harness

VCARDS = """BEGIN:VCARD
VERSION:3.0
FN:Sara Lindholm
N:Lindholm;Sara;;;
NICKNAME:Sassa
ORG:Fjordline Freight;Logistics
TITLE:Planner
EMAIL;TYPE=INTERNET,HOME:sara@example.org
EMAIL;TYPE=INTERNET,WORK:sara.lindholm@fjordline.example
TEL;TYPE=CELL:+45 11 22 33 44
TEL;TYPE=WORK,VOICE:+45 70 00 00 00
ADR;TYPE=HOME:;;Havnegade 4;Aarhus;;8000;Denmark
BDAY:1990-05-17
NOTE:Met at the harbour\\, in May.\\nLikes sailing.
END:VCARD
BEGIN:VCARD
VERSION:2.1
N;CHARSET=UTF-8;ENCODING=QUOTED-PRINTABLE:M=C3=B8ller;Ole;;;
TEL;CELL:12345678
TEL;HOME:87654321
TEL;WORK:55555555
TEL;VOICE:99999999
END:VCARD
BEGIN:VCARD
VERSION:4.0
FN:Folded
 Name
EMAIL:folded@example.org
BDAY:--0517
END:VCARD
"""


@pytest.fixture()
def q():
    with Harness(".") as harness:
        yield harness


def shared_book(q):
    return next(b for b in q.list("book") if b["name"] == "Shared contacts")


def test_the_server_has_a_shared_address_book_everybody_sees(q):
    book = shared_book(q)
    assert book.scope == "public"
    q.seed("contact", name="Ole Møller", book=book.id, email="ole@example.org")
    sam = q.as_user("sam")
    assert [c["name"] for c in sam.list("contact")] == ["Ole Møller"]
    assert "Ole Møller" in sam.view("contacts").text()


def test_a_contact_of_your_own_is_seen_by_nobody_else(q):
    q.seed("contact", name="My dentist", phone="+45 12 34 56 78")
    assert "My dentist" in q.view("contacts", book="mine").text()
    sam = q.as_user("sam")
    assert sam.list("contact") == []
    assert "My dentist" not in sam.view("contacts").text()


def test_new_contact_goes_where_it_is_told(q):
    book = shared_book(q)
    done = q.act("new", name="Anna Berg", book=book.id, email="anna@example.org", company="Lindholm & Co")
    assert done.ok and done.toast == "Added Anna Berg"
    anna = next(c for c in q.list("contact") if c["name"] == "Anna Berg")
    assert anna["book"] == book.id and anna["company"] == "Lindholm & Co"
    mine = q.act("new", name="Just mine")
    assert mine.ok
    assert next(c for c in q.list("contact") if c["name"] == "Just mine").get("book") in (None, "")


def test_the_card_shows_what_is_filled_and_where_it_is(q):
    book = shared_book(q)
    sara = q.seed(
        "contact",
        name="Sara Lindholm",
        book=book.id,
        nickname="Sassa",
        role="Planner",
        company="Fjordline",
        work_email="sara@fjordline.example",
        mobile="+45 11 22 33 44",
        notes="Likes sailing",
    )
    text = q.view("contacts", contact=sara.id).text()
    assert "Sara Lindholm" in text
    assert "Planner at Fjordline" in text
    assert "sara@fjordline.example" in text
    assert "Likes sailing" in text
    assert "everybody on the server sees it" in text
    assert "Anniversary" not in text


def test_favourites(q):
    ole = q.seed("contact", name="Ole")
    q.seed("contact", name="Bo")
    assert q.act("favourite", ole).toast == "Ole is a favourite"
    text = q.view("contacts", book="favourites").text()
    assert "Ole" in text and "Bo" not in text
    assert q.act("favourite", q.get("contact", ole.id)).toast == "Ole is no longer a favourite"


def test_moving_a_contact_between_books(q):
    book = shared_book(q)
    ole = q.seed("contact", name="Ole")
    assert q.act("move", ole, book=book.id).toast == "Moved to Shared contacts"
    assert q.get("contact", ole.id)["book"] == book.id
    assert q.act("move", q.get("contact", ole.id)).toast == "Ole is yours alone now"
    assert not q.get("contact", ole.id).get("book")


def test_a_book_shared_with_a_team(q):
    q.as_user("sam")
    q.as_user("kim")
    assert q.act("new-book", name="Football club", people="sam").ok
    club = next(b for b in q.list("book") if b["name"] == "Football club")
    assert club.scope == "shared" and "sam" in club.members
    q.seed("contact", name="The coach", book=club.id)
    assert [c["name"] for c in q.as_user("sam").list("contact")] == ["The coach"]
    assert q.as_user("kim").list("contact") == []
    assert q.act("new-book", name="Nope", people="nobody").error == "nobody is nobody on this server"


def test_importing_vcards(q):
    done = q.act("import", vcards=VCARDS)
    assert done.ok and done.toast == "Imported 3 contacts"
    found = {c["name"]: c for c in q.list("contact")}
    sara = found["Sara Lindholm"]
    assert sara["nickname"] == "Sassa"
    assert sara["company"] == "Fjordline Freight" and sara["department"] == "Logistics"
    assert sara["role"] == "Planner"
    assert sara["email"] == "sara@example.org"
    assert sara["work_email"] == "sara.lindholm@fjordline.example"
    assert sara["mobile"] == "+45 11 22 33 44" and sara["work_phone"] == "+45 70 00 00 00"
    assert sara["address"] == "Havnegade 4\n8000 Aarhus\nDenmark"
    assert sara["birthday"] == "1990-05-17"
    assert sara["notes"] == "Met at the harbour, in May.\nLikes sailing."
    ole = found["Ole Møller"]
    assert ole["mobile"] == "12345678" and ole["phone"] == "87654321" and ole["work_phone"] == "55555555"
    assert "99999999" in ole["notes"]
    folded = found["FoldedName"]
    assert folded["email"] == "folded@example.org" and not folded.get("birthday")
    again = q.act("import", vcards=VCARDS)
    assert again.toast == "Imported 0 contacts; 3 were there already"


def test_importing_nothing_says_so(q):
    assert q.act("import", vcards="hello").error.startswith("No vCard in that")


def test_birthdays_coming_up(q):
    today = q.view("contacts")  # nothing yet
    assert "Choose a contact" in today.text()
    import datetime as dt

    soon = dt.date.today() + dt.timedelta(days=3)
    q.seed("contact", name="Birthday Person", birthday=soon.replace(year=soon.year - 40).isoformat())
    text = q.view("contacts").text()
    assert "Coming up" in text and "Birthday, 40 years" in text
