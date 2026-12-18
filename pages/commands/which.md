# which

> Locate executables on PATH and emit name and path records.
> Replaces `which`, `whereis`, and `type`.

- Locate an executable:

`which python3`

- Locate several executables:

`which python3 git`

- Find executables matching a name:

`which sh | filter path != null`
