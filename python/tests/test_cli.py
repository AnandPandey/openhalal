import csv
import io
from pathlib import Path

import pytest

from openhalal.__main__ import main


BOM_CATALOGUE = Path(__file__).with_name("catalogue_bom.csv")


def test_csv_verdicts_and_original_columns(tmp_path, capsys):
    source = tmp_path / "products.csv"
    source.write_text('product,ingredients\n"one, two",pork gelatin\nthree,wine vinegar\nfour,\n', encoding="utf-8")
    main(["--csv", str(source)])
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert list(rows[0]) == ["product", "ingredients", "verdict", "found", "rules"]
    assert rows[0] == {"product": "one, two", "ingredients": "pork gelatin", "verdict": "haram",
                       "found": "pork gelatin", "rules": "pork-gelatin"}
    assert [row["verdict"] for row in rows] == ["haram", "no_forbidden", "unknown"]
    assert rows[1]["found"] == rows[1]["rules"] == ""


def test_csv_bom_and_custom_column(capsys):
    assert BOM_CATALOGUE.read_bytes().startswith(b"\xef\xbb\xbf")
    main(["--csv", str(BOM_CATALOGUE), "--column", "contents"])
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out)))
    assert rows[0]["product"] == "sample"
    assert rows[0]["contents"] == "pork gelatin"
    assert rows[0]["verdict"] == "haram"


def test_csv_missing_column(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--csv", str(BOM_CATALOGUE)])
    assert error.value.code != 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "missing column 'ingredients'" in captured.err


def test_csv_tags_named_output_and_offline(tmp_path, capsys, monkeypatch):
    def forbid_network(*args, **kwargs):
        pytest.fail("CSV processing must not call the barcode network API")

    monkeypatch.setattr("openhalal.__main__.urllib.request.urlopen", forbid_network)
    source, output = tmp_path / "source.csv", tmp_path / "results.csv"
    source.write_text('ingredients,labels,additives\nsugar,," en:e120, "\nsalt," , en:halal ",\n', encoding="utf-8")
    output.write_text("previous content\n" * 30, encoding="utf-8")
    main(["--csv", str(source), "--labels-column", "labels", "--additives-column", "additives",
          "--output", str(output)])
    assert capsys.readouterr().out == ""
    with output.open(encoding="utf-8", newline="") as result:
        rows = list(csv.DictReader(result))
    assert [row["verdict"] for row in rows] == ["doubtful", "halal_certified"]
    assert rows[0]["additives"] == " en:e120, "
    assert rows[0]["found"] == "e120"


@pytest.mark.parametrize("alias_type", ["same", "hardlink", "symlink"])
def test_csv_refuses_to_overwrite_source(tmp_path, capsys, alias_type):
    source = tmp_path / "products.csv"
    original = b"ingredients\nsugar\n"
    source.write_bytes(original)
    if alias_type == "same":
        output = source
    elif alias_type == "hardlink":
        output = tmp_path / "hard-link.csv"
        output.hardlink_to(source)
    else:
        output = tmp_path / "symbolic-link.csv"
        output.symlink_to(source)
    with pytest.raises(SystemExit) as error:
        main(["--csv", str(source), "--output", str(output)])
    assert error.value.code != 0
    assert "must not overwrite the input file" in capsys.readouterr().err
    assert source.read_bytes() == output.read_bytes() == original


def test_csv_and_barcode_are_mutually_exclusive(capsys):
    with pytest.raises(SystemExit) as error:
        main(["--csv", str(BOM_CATALOGUE), "--barcode", "3103220009208"])
    assert error.value.code != 0
    assert "not allowed with argument" in capsys.readouterr().err


def test_csv_preserves_embedded_carriage_return_and_newline(tmp_path, capsys):
    source = tmp_path / "products.csv"
    source.write_bytes(b'product,ingredients\r\n"line1\rline2\nline3",salt\r\n')
    main(["--csv", str(source)])
    rows = list(csv.DictReader(io.StringIO(capsys.readouterr().out, newline="")))
    assert len(rows) == 1
    assert rows[0]["product"] == "line1\rline2\nline3"
