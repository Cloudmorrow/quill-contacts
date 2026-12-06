"""Contacts: the code behind quill.toml's view and actions.

A contact is the foundational `contact`, kept in a `book` — a space: the
server's Shared contacts everybody sees, a team's shared with its people,
or one of a person's own — or in no book, when it is its writer's alone.
Everything here runs as the person looking, so `ctx.records` gives them the
contacts they may see and no others.
"""

import datetime as dt
import quopri
import re

from cloudmorrow.quill import action, error, go, toast, ui, view

CONTACT = "contact"
BOOK = "book"
ORGANISATION = "organisation"

# The books down the side before the books themselves.
ALL, FAVOURITES, MINE = "all", "favourites", "mine"

# What the card shows, in this order, under the name; each when it is filled.
CARD = [
    ("Email", ["email", "work_email", "other_email"]),
    ("Phone", ["mobile", "phone", "work_phone"]),
    ("Address", ["address", "work_address"]),
    ("More", ["website", "birthday", "anniversary"]),
]

SPLIT = re.compile(r"[,;\s]+")


# -- reading a contact -------------------------------------------------------------
def text_of(record, name):
    value = record.get(name) if hasattr(record, "get") else None
    return str(value).strip() if value not in (None, "") else ""


def works_at(record, organisations):
    """Where they work, as one line: the organisation kept here, else as written."""
    org = organisations.get(text_of(record, "organisation"), "") or text_of(record, "company")
    role = text_of(record, "role")
    department = text_of(record, "department")
    job = ", ".join(p for p in (role, department) if p)
    if job and org:
        return f"{job} at {org}"
    return job or org


def subtitle_of(record, organisations):
    """The line under a name in the list: where they work, else how to reach them."""
    return (
        works_at(record, organisations)
        or text_of(record, "email")
        or text_of(record, "work_email")
        or text_of(record, "mobile")
        or text_of(record, "phone")
        or text_of(record, "work_phone")
    )


def sort_key(record):
    return text_of(record, "name").casefold()


def book_of(record):
    return text_of(record, "book")


def book_said(book):
    """Who sees what is in a book, said plainly."""
    if book is None:
        return "Yours alone: nobody else sees this contact."
    if book.scope == "public":
        return f"In {book['name']}: everybody on the server sees it and can change it."
    if book.scope == "shared":
        members = [m for m in book.members]
        if members:
            return f"In {book['name']}, shared with {', '.join(members)}."
        return f"In {book['name']}, shared."
    return f"In {book['name']}, your own book."


def date_of(value):
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def next_day(day, today):
    """The next time a date's day comes round, from *today*: a birthday."""
    try:
        this_year = day.replace(year=today.year)
    except ValueError:  # 29 February, in a year without one
        this_year = dt.date(today.year, 3, 1)
    if this_year < today:
        try:
            return day.replace(year=today.year + 1)
        except ValueError:
            return dt.date(today.year + 1, 3, 1)
    return this_year


# -- the screen --------------------------------------------------------------------
@view("contacts")
def contacts(ctx):
    """The books and the contacts in the chosen one on the left, with a
    search; the open contact on the right. On a phone, the list, then the
    contact once one is chosen."""
    chosen = str(ctx.params.get("book") or ALL)
    opened = str(ctx.params.get("contact") or "")
    books = sorted(ctx.records.list(BOOK), key=lambda b: (b.scope != "public", text_of(b, "name").casefold()))
    by_id = {b.id: b for b in books}
    if chosen not in (ALL, FAVOURITES, MINE) and chosen not in by_id:
        chosen = ALL
    people = ctx.records.list(CONTACT)
    organisations = {o.id: text_of(o, "name") for o in ctx.records.list(ORGANISATION)}
    side = listed(ctx, chosen, opened, books, by_id, people, organisations)
    found = next((p for p in people if p.id == opened), None) if opened else None
    if opened:
        main = card(found, by_id, organisations) if found is not None else ui.stack(
            ui.empty("That contact is gone, or was never yours to see."),
            ui.button("Back", go="contacts", params={"book": chosen}),
        )
    else:
        main = coming_up(ctx, people)
    return ui.split(
        side,
        main,
        show="main" if opened else "side",
        back={"book": chosen} if opened else None,
    )


def in_book(chosen, record):
    if chosen == ALL:
        return True
    if chosen == FAVOURITES:
        return bool(record.get("favourite"))
    if chosen == MINE:
        return not book_of(record)
    return book_of(record) == chosen


def listed(ctx, chosen, opened, books, by_id, people, organisations):
    """A row of the books, then the contacts in the chosen one, by name."""
    bar = [
        ui.button("All", go="contacts", params={"book": ALL}, current=chosen == ALL),
        ui.button("Favourites", go="contacts", params={"book": FAVOURITES}, current=chosen == FAVOURITES),
        ui.button("Yours", go="contacts", params={"book": MINE}, current=chosen == MINE),
    ]
    for book in books:
        bar.append(ui.button(text_of(book, "name") or "A book", go="contacts", params={"book": book.id}, current=chosen == book.id))
    rows = []
    for person in sorted((p for p in people if in_book(chosen, p)), key=sort_key):
        book = by_id.get(book_of(person))
        rows.append(
            {
                "id": person.id,
                "model": CONTACT,
                "fields": {
                    "name": ("★ " if person.get("favourite") else "") + (text_of(person, "name") or "Nameless"),
                    "line": subtitle_of(person, organisations),
                    # Which book, when the list is more than one.
                    "where": (text_of(book, "name") if book else "Yours") if chosen in (ALL, FAVOURITES) else "",
                },
            }
        )
    empty = {
        ALL: "No contacts yet. Add one with the pen, or import vCards from your phone.",
        FAVOURITES: "No favourites yet. Open a contact and press Favourite.",
        MINE: "None of your own yet: a contact in no book is yours alone.",
    }.get(chosen, "Nobody in this book yet.")
    tools = [
        ui.button("New address book", action="new-book"),
        ui.button("Import vCards", action="import"),
    ]
    return ui.stack(
        ui.row(*bar),
        ui.rows(
            rows,
            title="name",
            subtitle="line",
            badge="where",
            go="contacts",
            param="contact",
            params={"book": chosen},
            current=opened,
            search="Search contacts",
            empty=empty,
        ),
        ui.row(*tools),
    )


def card(person, by_id, organisations):
    """One contact: who they are, every way to reach them, and what to do."""
    parts = [ui.text(text_of(person, "name") or "Nameless", style="title")]
    nickname = text_of(person, "nickname")
    work = works_at(person, organisations)
    said = " · ".join(p for p in (f"“{nickname}”" if nickname else "", work) if p)
    if said:
        parts.append(ui.text(said, style="subtitle"))
    if person.get("favourite"):
        parts.append(ui.badge("★ Favourite", tone="good"))
    for _heading, names in CARD:
        filled = [n for n in names if text_of(person, n)]
        if not filled:
            continue
        parts.append(ui.divider())
        for name in filled:
            parts.append(ui.field(person, name))
    notes = text_of(person, "notes")
    if notes:
        parts.append(ui.divider())
        parts.append(ui.text("Notes", style="small"))
        parts.append(ui.markdown(notes))
    parts.append(ui.divider())
    parts.append(ui.text(book_said(by_id.get(book_of(person))), style="small"))
    parts.append(
        ui.row(
            ui.button("Edit", open=person, tone="primary"),
            ui.button(
                "No longer a favourite" if person.get("favourite") else "Favourite",
                action="favourite",
                record=person,
            ),
            ui.button("Move to another book", action="move", record=person),
        )
    )
    return ui.stack(*parts)


def coming_up(ctx, people):
    """With nobody open: the birthdays and anniversaries of the next month."""
    today = ctx.now().date()
    soon = []
    for person in people:
        for name, what in (("birthday", "Birthday"), ("anniversary", "Anniversary")):
            day = date_of(person.get(name))
            if day is None:
                continue
            when = next_day(day, today)
            if (when - today).days <= 30:
                years = when.year - day.year
                turning = f", {years} years" if 0 < years < 150 else ""
                soon.append((when, f"{what}{turning}", person))
    if not soon:
        return ui.empty("Choose a contact on the left, or add one with the pen.")
    soon.sort(key=lambda item: (item[0], sort_key(item[2])))
    rows = []
    for when, what, person in soon:
        days = (when - today).days
        said = "today" if days == 0 else "tomorrow" if days == 1 else f"{when.strftime('%A')} {when.day} {when.strftime('%B')}"
        rows.append(
            {
                "id": person.id,
                "model": CONTACT,
                "fields": {"name": text_of(person, "name"), "line": f"{what}, {said}"},
            }
        )
    return ui.stack(
        ui.text("Coming up", style="subtitle"),
        ui.rows(rows, title="name", subtitle="line", go="contacts", param="contact"),
    )


# -- actions -----------------------------------------------------------------------
@action("new")
def new(ctx, name, book="", email="", mobile="", phone="", company="", role=""):
    fields = {"name": name.strip()}
    for key, value in (("email", email), ("mobile", mobile), ("phone", phone), ("company", company), ("role", role)):
        if value and str(value).strip():
            fields[key] = str(value).strip()
    if book:
        fields["book"] = book
    made = ctx.records.create(CONTACT, fields)
    return [toast(f"Added {fields['name']}"), go("contacts", book=book or MINE, contact=made.id)]


@action
def favourite(ctx, record):
    now = not bool(record.get("favourite"))
    ctx.records.patch(CONTACT, record.id, {"favourite": now})
    name = text_of(record, "name")
    return toast(f"{name} is a favourite" if now else f"{name} is no longer a favourite")


@action
def move(ctx, record, book=""):
    if (book or "") == book_of(record):
        return toast("It is in that book already")
    ctx.records.patch(CONTACT, record.id, {"book": book or None})
    if not book:
        return toast(f"{text_of(record, 'name')} is yours alone now")
    target = ctx.records.get(BOOK, book)
    return toast(f"Moved to {text_of(target, 'name')}")


@action("new_book")
def new_book(ctx, name, people=""):
    names = [n.strip().lower() for n in SPLIT.split(str(people or "")) if n.strip()]
    known = {p.lower(): p for p in ctx.people()}
    me = ctx.user.username
    members = []
    for n in names:
        if n == me.lower():
            continue
        if n not in known:
            return error(f"{n} is nobody on this server")
        if known[n] not in members:
            members.append(known[n])
    if members:
        made = ctx.records.create(BOOK, {"name": name.strip()}, scope="shared", members=[me, *members])
    else:
        made = ctx.records.create(BOOK, {"name": name.strip()}, scope="personal")
    return [toast(f"Made {name.strip()}"), go("contacts", book=made.id)]


@action("import")
def import_vcards(ctx, vcards, book=""):
    cards = parse_vcards(vcards)
    if not cards:
        return error("No vCard in that: a vCard starts with BEGIN:VCARD and ends with END:VCARD")
    there = {
        (text_of(p, "name").casefold(), text_of(p, "email").casefold())
        for p in ctx.records.list(CONTACT)
        if book_of(p) == (book or "")
    }
    made = skipped = 0
    for fields in cards:
        key = (fields["name"].casefold(), fields.get("email", "").casefold())
        if key in there:
            skipped += 1
            continue
        there.add(key)
        if book:
            fields["book"] = book
        ctx.records.create(CONTACT, fields)
        made += 1
    said = f"Imported {made} contact{'' if made == 1 else 's'}"
    if skipped:
        said += f"; {skipped} {'was' if skipped == 1 else 'were'} there already"
    return [toast(said), go("contacts", book=book or MINE)]


# -- vCards ------------------------------------------------------------------------
# vCard 2.1, 3.0 and 4.0, as phones, Google and Outlook write them: folded
# lines, quoted-printable in the old ones, TYPE= or bare types, escapes.
def unfold(text):
    out = []
    for line in re.split(r"\r\n|\r|\n", str(text or "")):
        if out and line[:1] in (" ", "\t"):
            out[-1] += line[1:]
        elif out and out[-1].endswith("=") and "QUOTED-PRINTABLE" in out[-1].split(":", 1)[0].upper():
            out[-1] = out[-1][:-1] + line
        else:
            out.append(line)
    return out


def unescape(value):
    out, i = [], 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append("\n" if nxt in "nN" else nxt)
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def split_unescaped(value, sep):
    parts, current, i = [], [], 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            current.append(value[i : i + 2])
            i += 2
            continue
        if ch == sep:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
        i += 1
    parts.append("".join(current))
    return parts


def property_of(line):
    """One line: its name, its types and other parameters, its raw value."""
    head, _, value = line.partition(":")
    pieces = head.split(";")
    name = pieces[0].split(".")[-1].upper()  # item1.EMAIL → EMAIL
    types, params = set(), {}
    for piece in pieces[1:]:
        key, eq, val = piece.partition("=")
        if not eq:
            types.add(key.strip().lower())  # vCard 2.1: TEL;WORK;VOICE
            continue
        key = key.strip().upper()
        val = val.strip().strip('"')
        if key == "TYPE":
            types.update(t.strip().lower() for t in val.split(",") if t.strip())
        else:
            params[key] = val
    if params.get("ENCODING", "").upper() == "QUOTED-PRINTABLE":
        charset = params.get("CHARSET", "utf-8")
        try:
            value = quopri.decodestring(value.encode("latin-1", "replace")).decode(charset, "replace")
        except LookupError:
            value = quopri.decodestring(value.encode("latin-1", "replace")).decode("utf-8", "replace")
    return name, types, value


def date_from(value):
    value = value.strip()
    if value.startswith("--"):
        return ""  # a day without its year: nothing the date field can hold
    digits = value[:10].replace("-", "")
    if len(digits) >= 8 and digits[:8].isdigit():
        try:
            return dt.date(int(digits[:4]), int(digits[4:6]), int(digits[6:8])).isoformat()
        except ValueError:
            return ""
    return ""


def address_from(value):
    parts = [unescape(p).strip() for p in split_unescaped(value, ";")] + [""] * 7
    box, extended, street, city, region, code, country = parts[:7]
    lines = [
        ", ".join(p for p in (street, extended) if p),
        box,
        " ".join(p for p in (code, city) if p),
        region,
        country,
    ]
    return "\n".join(line for line in lines if line)


def place(fields, slots, value, extra):
    """Into the first free slot of *slots*, else into what goes to the notes."""
    for slot in slots:
        if not fields.get(slot):
            fields[slot] = value
            return
    if value not in fields.values():
        extra.append(value)


def card_fields(lines):
    fields, extra, names = {}, [], {}
    for line in lines:
        if ":" not in line:
            continue
        name, types, raw = property_of(line)
        value = unescape(raw).strip()
        if name == "FN" and value:
            names["fn"] = value
        elif name == "N":
            parts = [unescape(p).strip() for p in split_unescaped(raw, ";")] + [""] * 5
            family, given, middle, prefix, suffix = parts[:5]
            names["n"] = " ".join(p for p in (prefix, given, middle, family, suffix) if p)
        elif name == "NICKNAME" and value:
            fields.setdefault("nickname", value.split(",")[0].strip())
        elif name == "ORG":
            parts = [unescape(p).strip() for p in split_unescaped(raw, ";")]
            if parts and parts[0]:
                fields.setdefault("company", parts[0])
            if len(parts) > 1 and parts[1]:
                fields.setdefault("department", parts[1])
        elif name == "TITLE" and value:
            fields.setdefault("role", value)
        elif name == "EMAIL" and value:
            value = value.removeprefix("mailto:")
            slots = ["work_email", "email", "other_email"] if "work" in types else ["email", "other_email", "work_email"]
            place(fields, slots, value, extra)
        elif name == "TEL" and value:
            value = value.removeprefix("tel:")
            if types & {"cell", "mobile", "iphone"}:
                slots = ["mobile", "phone", "work_phone"]
            elif "work" in types:
                slots = ["work_phone", "phone", "mobile"]
            else:
                slots = ["phone", "mobile", "work_phone"]
            place(fields, slots, value, extra)
        elif name == "ADR":
            said = address_from(raw)
            if said:
                slots = ["work_address", "address"] if "work" in types else ["address", "work_address"]
                place(fields, slots, said, extra)
        elif name == "URL" and value:
            place(fields, ["website"], value, extra)
        elif name == "BDAY":
            day = date_from(value)
            if day:
                fields["birthday"] = day
        elif name in ("ANNIVERSARY", "X-ANNIVERSARY", "X-MS-ANNIVERSARY", "X-EVOLUTION-ANNIVERSARY"):
            day = date_from(value)
            if day:
                fields["anniversary"] = day
        elif name == "NOTE" and value:
            fields["notes"] = value
    name = names.get("fn") or names.get("n") or fields.get("email") or fields.get("company") or ""
    if not name:
        return None
    fields["name"] = name
    if extra:
        also = "Also: " + ", ".join(extra)
        fields["notes"] = f"{fields['notes']}\n\n{also}" if fields.get("notes") else also
    return fields


def parse_vcards(text):
    """Every contact in a .vcf file's text, as the fields of a contact."""
    out, current = [], None
    for line in unfold(text):
        upper = line.strip().upper()
        if upper == "BEGIN:VCARD":
            current = []
        elif upper == "END:VCARD":
            if current is not None:
                fields = card_fields(current)
                if fields:
                    out.append(fields)
            current = None
        elif current is not None and line.strip():
            current.append(line)
    return out
