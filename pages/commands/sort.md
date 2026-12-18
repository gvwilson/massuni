# sort

> Sort rows of a typed table by named fields.
> Replaces `sort -k` and numeric sort pipelines.

- Sort rows by a field:

`list . | sort name`

- Sort by a numeric field:

`list . | sort size --numeric`

- Sort by multiple fields:

`list . | sort type, size --numeric`

- Sort names as text:

`list . | sort name`
