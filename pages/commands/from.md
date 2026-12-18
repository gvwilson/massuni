# from

> Dispatch `from <format>` to the matching parser and emit typed data.
> Supports `json` and `csv` input formats.

- Parse JSON from stdin:

`from json < data.json`

- Parse CSV from stdin:

`from csv < data.csv`

- Parse a file and select fields:

`from json data.json | select name, score`
