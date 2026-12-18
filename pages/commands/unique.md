# unique

> Drop duplicate rows from a typed table while keeping first occurrences.
> Replaces `uniq` and `sort -u`.

- Remove duplicate rows across all fields:

`from-json < rows.json | unique`

- Deduplicate by a field:

`list . | unique type`

- Deduplicate by several fields:

`from-json < rows.json | unique name, team`
