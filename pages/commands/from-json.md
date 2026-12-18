# from-json

> Parse JSON text into typed table or scalar data.
> Replaces manual JSON decoding in shell pipelines.

- Parse a JSON array of objects from stdin:

`from-json < data.json`

- Parse a JSON scalar from stdin:

`echo '"hello"' | from-json`

- Parse JSON from a file argument:

`from-json path/to/data.json`
