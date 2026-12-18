# from-csv

> Parse CSV text into a typed table of string records.
> Replaces ad hoc CSV splitting.

- Parse CSV from stdin:

`from-csv < data.csv`

- Parse CSV from a path argument:

`from-csv path/to/data.csv`

- Pipe a table into CSV and back:

`from-json < rows.json | to-csv | from-csv`
