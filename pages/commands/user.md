# user

> Report the current user's identity and group memberships.
> Replaces `whoami`, `id`, and `groups`.

- Show user, uid, gid, and groups:

`user`

- Select the username and groups:

`user | select name, groups`

- Render the user record as a table:

`user | to-table`
