# trace

> Trace the network route to a host and emit one record per hop.
> Replaces `traceroute`.

- Trace a route to a host:

`trace example.com`

- Select hop hosts and addresses:

`trace example.com | select hop, host, address`

- Take the first ten hops:

`trace example.com | head 10`
