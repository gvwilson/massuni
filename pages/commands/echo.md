# echo

> Join arguments into one typed string scalar.
> Replaces `echo` for pipeline data.

- Emit a string scalar:

`echo hello world`

- Feed words into a pipeline:

`echo one two three | to-plain`

- Inspect the scalar's schema:

`echo hello | schema`
