#!/usr/bin/env python3
"""replace — substitute text in a field of a typed table.

Reads a table on stdin and replaces matches of a regular expression in
string values. By default every string field is changed; --field limits
the change to one field. Example: list . | replace '[.]py$' .ipynb --field name
"""

from __future__ import annotations

import re
from . import utils


def _main() -> int:
    parser = utils.parser(__doc__)
    utils.add_schema_flag(parser)
    parser.add_argument(
        "--field", help="only replace in this field (default: all string fields)"
    )
    parser.add_argument("pattern", help="regular expression to match")
    parser.add_argument("replacement", help="replacement text (backreferences allowed)")
    args = parser.parse_args()
    try:
        flags = re.IGNORECASE if args.ignore_case else 0
        regex = re.compile(args.pattern, flags)
    except re.error as exc:
        raise utils.DataError(f"invalid pattern: {exc}") from exc
    rows = utils.as_rows(utils.read_stdin())
    if rows and args.field is not None and args.field not in utils.columns_of(rows):
        raise utils.DataError(f"no such field: {args.field}")
    out = []
    for row in rows:
        result = dict(row)
        if args.field is not None:
            value = result.get(args.field)
            if isinstance(value, str):
                result[args.field] = regex.sub(args.replacement, value)
        else:
            for key, value in result.items():
                if isinstance(value, str):
                    result[key] = regex.sub(args.replacement, value)
        out.append(result)
    out = utils.maybe_reverse(out, args.reverse)
    if args.schema:
        utils.emit_schema(out, quiet=args.quiet, human=args.human)
        return utils.EXIT_SUCCESS
    utils.emit(out, quiet=args.quiet, human=args.human)
    return utils.EXIT_SUCCESS


def main() -> None:
    utils.run_tool(_main)


if __name__ == "__main__":
    main()
