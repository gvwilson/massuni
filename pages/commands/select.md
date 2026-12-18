# select

> Keep named columns from a typed table in the requested order.
> Replaces `cut` for typed tables.

- Select one field:

`list . | select name`

- Select several fields:

`list . | select name, size`

- Reorder selected fields:

`list . | select size, name | to-table`
