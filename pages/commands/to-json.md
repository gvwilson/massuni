# to-json

> Serialize typed data from stdin as a JSON document.
> Replaces `jq`-style JSON output.

- Convert a typed table to JSON:

`list . | to-json`

- Save typed data as a JSON file:

`seq 5 | to-json > numbers.json`

- Inspect a schema as JSON:

`list . | schema | to-json`
