# count

> Count rows in a typed table or count distinct values of a field.
> Replaces `wc -l` and `uniq -c` for typed data.

- Count the rows on stdin:

`list . | count`

- Count occurrences of each value in a field:

`list . | count type`

- Count values from a file of records:

`read data.json --string | from-json | count name`
