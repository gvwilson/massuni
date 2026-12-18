# to-csv

> Serialize typed data from stdin as CSV text.
> Replaces `ConvertTo-Csv`-style serialization.

- Convert a typed table to CSV:

`from-json < data.json | to-csv`

- Save a table as a CSV file:

`list . | to-csv > files.csv`

- Combine with CSV parsing:

`from-json < rows.json | to-csv | from-csv`
