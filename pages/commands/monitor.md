# monitor

> Take a snapshot of running processes ordered by CPU usage.
> Replaces a single `top` snapshot.

- Show the process table ordered by CPU:

`monitor`

- Take the top ten busiest processes:

`monitor | head 10`

- Select process IDs and CPU usage:

`monitor | select pid, user, cpu`
