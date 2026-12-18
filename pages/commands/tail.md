# tail

> Take the last N rows of a typed table.
> Replaces `tail` for typed table rows.

- Take the last ten rows (the default):

`list . | tail`

- Take the last three rows:

`list . | tail 3`

- Take the last five rows of a sorted table:

`list . | sort modified | tail 5`
