"""Command line: openhalal "sugar, pork gelatin"  or  openhalal --barcode 3103220009208"""
import argparse
import csv
import json
import os
import sys
import urllib.request
from contextlib import nullcontext
from pathlib import Path

from . import check

ICONS = {"halal_certified": "HALAL CERTIFIED", "no_forbidden": "NO FORBIDDEN INGREDIENT (not certified)",
         "doubtful": "DOUBTFUL", "haram": "HARAM", "unknown": "UNKNOWN (no ingredient list)"}


def from_barcode(code: str) -> dict:
    url = f"https://world.openfoodfacts.org/api/v2/product/{code}.json?fields=product_name,ingredients_text,labels_tags,additives_tags,ingredients_tags"
    req = urllib.request.Request(url, headers={"User-Agent": "openhalal-cli/0.3"})
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    if data.get("status") != 1:
        sys.exit(f"Product {code} not found on Open Food Facts.")
    return data["product"]


_RESULT_COLUMNS = ("verdict", "found", "rules")


def _reconfigure(stream, **options):
    """Change a standard stream when it supports it (a real text stream, not a test double)."""
    reconfigure = getattr(stream, "reconfigure", None)
    if reconfigure is not None:
        stream.flush()
        reconfigure(**options)
    return stream


def _utf8(stream, **options):
    """Write a standard stream in UTF-8.

    Redirected to a file or a pipe on Windows, stdout uses the ANSI code page, which cannot encode
    Arabic, Japanese, Russian or Greek ingredients: the output would stop at the first such word.
    """
    return _reconfigure(stream, encoding="utf-8", **options)


def _split_tags(cell):
    return [tag.strip() for tag in cell.split(",") if tag.strip()]


def _check_csv(source, output, column, labels_column, additives_column):
    with source.open(encoding="utf-8-sig", newline="") as input_file:
        reader = csv.reader(input_file, strict=True)
        header = next(reader, None)
        if not header:
            raise ValueError("CSV input is missing a header row.")
        if len(set(header)) != len(header):
            raise ValueError("CSV input has duplicate column names.")
        for name in (column, labels_column, additives_column):
            if name is not None and name not in header:
                raise ValueError(f"CSV input is missing column {name!r}.")
        for name in _RESULT_COLUMNS:
            if name in header:
                raise ValueError(f"CSV input already has a result column named {name!r}.")

        ingredient_index = header.index(column)
        label_index = header.index(labels_column) if labels_column is not None else None
        additive_index = header.index(additives_column) if additives_column is not None else None

        # Open without truncation, and compare file identities before writing.
        # Checking the open files also catches symlinks and hard links to the input.
        # csv.writer ends rows with \r\n itself: stdout must not translate newlines (it would write \r\r\n on
        # Windows, a blank row after every row) and must be UTF-8 like the --output file.
        target = output.open("a", encoding="utf-8", newline="") if output else nullcontext(_utf8(sys.stdout, newline=""))
        with target as output_file:
            if output is not None:
                if os.path.samestat(os.fstat(input_file.fileno()), os.fstat(output_file.fileno())):
                    raise ValueError("CSV output must not overwrite the input file.")
                output_file.truncate(0)
            writer = csv.writer(output_file)
            writer.writerow([*header, *_RESULT_COLUMNS])
            for row in reader:
                if not row:
                    continue
                if len(row) != len(header):
                    raise ValueError(f"CSV row ending on line {reader.line_num} has {len(row)} columns; expected {len(header)}.")
                result = check(
                    row[ingredient_index],
                    labels=_split_tags(row[label_index]) if label_index is not None else (),
                    additives=_split_tags(row[additive_index]) if additive_index is not None else (),
                )
                rules = dict.fromkeys(reason.rule for reason in result.reasons)
                writer.writerow([*row, result.verdict, " | ".join(result.found), " | ".join(rules)])


def main(argv=None):
    p = argparse.ArgumentParser(prog="openhalal", description="Screen an ingredient list for haram or doubtful ingredients.")
    p.add_argument("ingredients", nargs="?", help="ingredient list, any supported language")
    source = p.add_mutually_exclusive_group()
    source.add_argument("--barcode", help="look the product up on Open Food Facts")
    source.add_argument("--csv", type=Path, metavar="FILE", help="screen an offline CSV catalogue")
    p.add_argument("--column", metavar="NAME", help="CSV ingredient column (default: ingredients)")
    p.add_argument("--labels-column", metavar="NAME", help="CSV column with comma-separated label tags")
    p.add_argument("--additives-column", metavar="NAME", help="CSV column with comma-separated additive tags")
    p.add_argument("--output", type=Path, metavar="FILE", help="write CSV results to a file instead of stdout")
    p.add_argument("--lang", default="en", help="language of the explanations (en, fr)")
    p.add_argument("--json", action="store_true", help="print JSON")
    # Error messages may quote a column name or a file name in any script: never fail to print them.
    _reconfigure(sys.stderr, errors="backslashreplace")
    a = p.parse_args(argv)

    if a.csv is not None:
        if a.ingredients is not None or a.json:
            p.error("--csv cannot be used with a single ingredient list or --json.")
        try:
            _check_csv(a.csv, a.output, a.column if a.column is not None else "ingredients", a.labels_column, a.additives_column)
        except (OSError, ValueError, csv.Error) as error:
            p.error(str(error))
        return
    if any(option is not None for option in (a.column, a.labels_column, a.additives_column, a.output)):
        p.error("--column, --labels-column, --additives-column and --output require --csv.")

    if a.barcode:
        prod = from_barcode(a.barcode)
        r = check(prod.get("ingredients_text", ""), prod.get("labels_tags", []), prod.get("additives_tags", []), prod.get("ingredients_tags", []))
        name = prod.get("product_name", a.barcode)
    else:
        r = check(a.ingredients or "")
        name = None

    _utf8(sys.stdout)
    if a.json:
        print(json.dumps(r.to_dict(a.lang), ensure_ascii=False, indent=2))
        return
    if name:
        print(name)
    print(ICONS[r.verdict])
    for x in r.reasons:
        print(f"  - [{x.level}] {x.found}: {x.text(a.lang)}")


if __name__ == "__main__":
    main()
