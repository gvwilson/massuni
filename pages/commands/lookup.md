# lookup

> Resolve a host name into DNS records as typed name, type, and value rows.
> Replaces `dig`, `nslookup`, and `host`.

- Resolve default A and AAAA addresses:

`lookup example.com`

- Look up MX records:

`lookup example.com --type MX`

- Look up TXT records:

`lookup example.com --type TXT`

- Look up CNAME or PTR records:

`lookup example.com --type CNAME`
