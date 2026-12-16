#!/usr/bin/env python3
"""fetch — download a URL and emit its response.

Replaces curl and wget. Makes an HTTP request with the standard library;
by default emits the response body as a scalar string. --output PATH
writes the body bytes to a file, and --metadata emits a table with url,
status, content_type, size, and path. Example: fetch https://example.com
"""

from __future__ import annotations

import os
import urllib.error
import urllib.request
from typing import Any
from . import utils

SCHEMA = [
    ("url", "string", "final URL"),
    ("status", "integer", "HTTP status code"),
    ("content_type", "string", "response content type"),
    ("size", "bytes", "response body size in bytes"),
    ("path", "path", "written file path, or null"),
]


def _header_dict(headers: Any) -> dict[str, str]:
    if headers is None:
        return {}
    try:
        items = headers.items()
    except AttributeError:
        return {}
    return {str(key).lower(): str(value) for key, value in items}


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument("--output", metavar="PATH", help="write response bytes to PATH")
    parser.add_argument(
        "--metadata",
        action="store_true",
        help="emit response metadata as a table instead of the body",
    )
    parser.add_argument(
        "--method", help="HTTP method (default GET, or POST with --data)"
    )
    parser.add_argument(
        "--header",
        action="append",
        default=[],
        metavar="'Name: Value'",
        help="request header (repeatable)",
    )
    parser.add_argument("--data", help="request body text")
    parser.add_argument(
        "--timeout", type=float, default=30.0, help="timeout in seconds (default 30)"
    )
    parser.add_argument("url", nargs="?", help="URL to fetch")
    args = parser.parse_args()
    if args.schema:
        if args.metadata:
            rows = utils.schema_rows(SCHEMA)
        else:
            rows = utils.scalar_schema("string", "response body text or output path")
        utils.emit(rows, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if args.url is None:
        raise utils.DataError("missing URL")
    if args.timeout <= 0:
        raise utils.DataError("--timeout must be positive")
    headers: dict[str, str] = {}
    for item in args.header:
        if ":" not in item:
            raise utils.DataError(f"invalid header (expected 'Name: Value'): {item}")
        key, value = item.split(":", 1)
        headers[key.strip()] = value.strip()
    body = args.data.encode("utf-8") if args.data is not None else None
    request = urllib.request.Request(
        args.url, data=body, headers=headers, method=args.method
    )
    status: int | None = None
    final_url = args.url
    response_headers: dict[str, str] = {}
    raw = b""
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            status = response.status
            final_url = response.geturl()
            response_headers = _header_dict(response.headers)
            raw = response.read()
    except urllib.error.HTTPError as exc:
        status = exc.code
        final_url = getattr(exc, "url", None) or args.url
        response_headers = _header_dict(exc.headers)
        raw = exc.read()
    except urllib.error.URLError as exc:
        raise utils.ToolError(f"fetch failed: {exc.reason}") from exc
    content_type = response_headers.get("content-type", "")
    charset = None
    if "charset=" in content_type:
        charset = (
            content_type.split("charset=", 1)[1].split(";", 1)[0].strip().strip('"')
        )
    written: str | None = None
    if args.output:
        if os.path.lexists(args.output):
            if args.interactive:
                if not utils.confirm(f"overwrite {args.output}?"):
                    return utils.EXIT_SUCCESS
            elif not args.force:
                raise utils.ToolError(
                    f"destination exists: {args.output} (use --force)"
                )
        with open(args.output, "wb") as handle:
            handle.write(raw)
        written = args.output
    if args.metadata:
        row = {
            "url": final_url,
            "status": status,
            "content_type": content_type,
            "size": len(raw),
            "path": written,
        }
        utils.emit([row], quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    if written is not None:
        utils.emit(written, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    text = raw.decode(charset or "utf-8", errors="replace")
    utils.emit(text, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
