# flatten

> Unnest list or dictionary fields from a table into rows or dotted columns.
> Replaces `jq` flattening for typed tables.

- Expand every list or dictionary field:

`read data.json --string | from-json | flatten`

- Unnest a named list field into rows:

`from-json < rows.json | flatten tags`

- Expand a named dictionary field into dotted columns:

`from-json < rows.json | flatten metadata`
