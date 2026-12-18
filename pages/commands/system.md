# system

> Report basic system information as one typed record.
> Replaces `uname` and `hostname`.

- Show OS, kernel, hostname, architecture, and uptime:

`system`

- Select the hostname and operating system:

`system | select os, hostname`

- View the system record as a table:

`system | to-table`
