# to

> Dispatch `to <format>` to a serializer such as JSON, CSV, table, or plain text.
> Supports `table`, `json`, `csv`, and `plain` output formats.

- Serialize typed data as JSON:

`list . | to json`

- Serialize typed data as CSV:

`list . | to csv`

- Render typed data as an aligned table:

`list . | to table`

- Serialize one-field rows as plain lines:

`list . | select name | to plain`
