# schema

> Report the fields and inferred types of typed data from stdin.
> Useful after transformers whose columns depend on their input.

- Inspect the schema of a table:

`list . | schema`

- Inspect the schema after sorting:

`list . | sort size --numeric | schema`

- Inspect a scalar's inferred type:

`echo hello | schema`
