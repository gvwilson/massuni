# interfaces

> List network interfaces and their addresses as typed records.
> Replaces `ifconfig` and `ip addr`.

- List network interfaces:

`interfaces`

- Filter interfaces by state:

`interfaces | filter state == 'up'`

- Select interface names and addresses:

`interfaces | select name, address`
