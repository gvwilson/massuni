# map

> Compute a new field for each row of a typed table.
> Replaces `awk` expressions that add computed columns.

- Add a computed field using `field = expression`:

`seq 5 | map "square = value * value"`

- Choose the output field name with `--as`:

`seq 5 | map --as doubled "value * 2"`

- Add a boolean field:

`list . | map "large = size > 1024"`
