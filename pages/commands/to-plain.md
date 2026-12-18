# to-plain

> Serialize typed data as one field value per line.
> Replaces simple `cut`/`awk` text extraction.

- Write a single-field table as plain lines:

`list . | select name | to-plain`

- Select the field to print with `--field`:

`list . | to-plain --field name`

- Emit one plain line per record:

`echo hello | to-plain`
