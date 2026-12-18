# mean

> Emit the average numeric value of a field as a scalar.
> Replaces `awk` average calculations.

- Compute the mean of a numeric field:

`list . | mean size`

- Compute the mean CPU usage:

`processes | mean cpu`

- Compute the mean of generated values:

`seq 10 | mean value`
