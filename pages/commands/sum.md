# sum

> Total the numeric values of a field as a scalar.
> Replaces `awk` summing expressions.

- Sum a numeric field:

`list . | sum size`

- Sum generated values:

`seq 10 | sum value`

- Sum CPU usage across processes:

`processes | sum cpu`
