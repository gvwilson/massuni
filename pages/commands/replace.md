# replace

> Substitute regular-expression matches in string fields of a typed table.
> Replaces `sed` substitutions on table values and `tr`-style rewrites.

- Replace in every string field:

`from-json < rows.json | replace a z`

- Limit replacement to one field:

`from-json < rows.json | replace "\.py$" .ipynb --field name`

- Use a capture group in the replacement:

`from-json < rows.json | replace "(a)" '\1\1'`
