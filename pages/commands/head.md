# head

> Take the first N rows of a typed table.
> Replaces `head` for typed table rows.

- Take the first ten rows (the default):

`list . | head`

- Take the first five rows:

`list . | head 5`

- Take the first row of a sorted table:

`list . | sort modified | head 1`
