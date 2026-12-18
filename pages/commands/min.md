# min

> Emit the smallest numeric value of a field as a scalar.
> Replaces `awk` minimum calculations.

- Find the smallest numeric value:

`list . | min size`

- Find the smallest CPU value from processes:

`processes | min cpu`

- Find the minimum generated value:

`seq 10 | min value`
