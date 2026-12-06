# Contacts

Everybody you keep in touch with. The server has an address book everybody
on it shares, you have contacts of your own that nobody else sees, and a
team can have a book of its own. Mail offers your contacts as you type.

A [Quill](https://github.com/Cloudmorrow/cloudmorrow/blob/main/docs/QUILLS.md)
for Cloudmorrow: install it from the Quill Catalog, or from this repository
with `cm quill add --source https://github.com/Cloudmorrow/quill-contacts --ref v1.0.0`.

<p>
<img src="screenshots/contacts-desktop.webp" width="560" alt="Contacts in a browser: the books as buttons over a search field and the list of contacts, each with the book it is in; Sara Lindholm open on the right with her nickname, job, emails, mobile, address, birthday and notes, and the buttons Edit, No longer a favourite and Move to another book">
<img src="screenshots/contacts-phone.webp" width="140" alt="The list on a phone">
</p>

(A throwaway cloud made for the pictures, named after nobody real.)

- **Shared contacts.** One address book everybody on the server sees and
  keeps up to date, there from the moment Contacts is installed. Anybody
  may add to it and change it.
- **Your own.** A contact in no book is yours alone: nobody else sees it,
  administrators' screens included.
- **A book for a team.** *New address book* makes one, shared with the
  people you name, or yours alone when you name nobody. *Move to another
  book* moves a contact between them.
- **Everything a contact has.** Name and nickname; company, job title and
  department; email, work email and another; phone, mobile and work phone;
  home and work address; website; birthday and anniversary; notes. The card
  shows what is filled in; *Edit* opens every field.
- **Favourites, search, and what is coming up.** Star the people you
  reach for; search names and companies; with nobody open, the birthdays
  and anniversaries of the next month.
- **In Mail.** Typing a name in To, Cc or Bcc offers your contacts with an
  address after the people on the server; the one you pick goes in as their
  address, their name on the chip. (The web app; the terminal and the
  command line take the address typed.)
- **Bring them in.** *Import vCards* takes the text of a `.vcf` file, as a
  phone, Google or Outlook export it — vCard 2.1, 3.0 and 4.0 — into a book
  or as your own. Emails, phones and addresses land in their fields; any
  beyond three of a kind go to the notes. A contact already in that book,
  same name and email, is skipped.

## Contacts and the CRM

A contact is the foundational [`contact`](https://cloudmorrow.com/datamodels),
kept in a `book`, the same as the [CRM](https://github.com/Cloudmorrow/quill-crm)'s
People. Install both and a customer is a contact: the CRM's *Customers* book
shows up here, and *Shared contacts* there.

## What it adds to your Cloudmorrow

`cm quill check` prints this for you; keep it here for the catalog page.

| | |
| --- | --- |
| Datamodels | uses `book`, `contact` (v3) and `organisation`; one public book, *Shared contacts*, seeded once |
| Screens | Contacts, on the phone, the web app, the terminal, `cm contacts`, and to your assistant |
| Actions | New contact; Favourite; Move to another book; New address book; Import vCards |
| Code | `quill.py`, in the sandbox, as whoever uses it; reaches nothing outside |

Needs Cloudmorrow with the `contacts` icon and contacts in Mail's To box
(the release after v0.104), and the datamodels release with `contact` v3.

## Working on it

```
uv sync                  # .venv with Cloudmorrow and pytest
cm quill check           # the manifest, as a server would install it
cm quill test            # tests/, against the real record store and gate
cm quill test --sandbox  # the same, with quill.py in the sandbox
cm quill dev --local     # a throwaway server here, reinstalled as you save
```
