# to-table

> Render typed data as an aligned human-readable table.
> Replaces `column` and terminal formatting scripts.

- Render a typed table:

`list . | to-table`

- Render a scalar:

`calc "2 + 2" | to-table`

- Display a filtered table:

`processes | filter user == 'alice' | to-table`
