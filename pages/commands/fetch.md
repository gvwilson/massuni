# fetch

> Fetch a URL and emit its response as a scalar or metadata table.
> Replaces `curl` and `wget`.

- Fetch a URL and emit the response body:

`fetch https://example.com`

- Write the response body to a file:

`fetch https://example.com --output path/to/download.html`

- Emit response metadata as a table:

`fetch https://example.com --metadata`

- Send a POST request with headers and a body:

`fetch https://example.com --method POST --header 'Content-Type: application/json' --data '{"name":"bob"}' --timeout 5`
