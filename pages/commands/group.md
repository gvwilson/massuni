# group

> Group rows of a typed table by a field and emit grouped records.
> Replaces ad hoc `awk` grouping.

- Group rows by a field:

`list . | group type`

- Group and select group counts:

`list . | group type | select type, count`

- Group rows by a user field:

`processes | group user`
