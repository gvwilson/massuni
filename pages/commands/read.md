# read

> Read a file as typed line records or as one string scalar.
> Replaces `cat`, `head`, `tail`, `tac`, `less`, and `zcat`.

- Read a file as line records:

`read path/to/notes.txt`

- Emit the whole file as one string scalar:

`read path/to/notes.txt --string`

- Keep the first N lines:

`read path/to/notes.txt --first 20`

- Keep the last N lines:

`read path/to/notes.txt --last 5`
