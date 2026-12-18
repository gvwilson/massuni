# max

> Emit the largest numeric value of a field as a scalar.
> Replaces `awk` maximum calculations.

- Find the largest numeric value:

`list . | max size`

- Find the largest CPU value from processes:

`processes | max cpu`

- Find the maximum generated value:

`seq 10 | max value`
