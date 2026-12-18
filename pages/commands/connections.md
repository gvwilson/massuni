# connections

> List active network connections as typed protocol, address, and state records.
> Replaces `netstat` and `ss`.

- List active network connections:

`connections`

- List the current connections as a table:

`connections | to-table`

- Select the local addresses and states:

`connections | select protocol, local, state`
