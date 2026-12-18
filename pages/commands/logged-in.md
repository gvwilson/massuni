# logged-in

> List users and sessions currently logged in as typed records.
> Replaces `who`, `w`, and `last`.

- List logged-in users:

`logged-in`

- Filter sessions for a user:

`logged-in | filter user == 'alice'`

- Select users, terminals, and login times:

`logged-in | select user, tty, since`
