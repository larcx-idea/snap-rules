from snap_rules.upc import candidates, canonical, check_digit, describe, expand_upce, has_valid_check


def test_check_digit_known_upc():
    assert check_digit("03600029145") == 2  # 036000291452, the textbook UPC-A example
    assert has_valid_check("036000291452")
    assert not has_valid_check("036000291453")


def test_upce_expansion_all_branches():
    assert expand_upce("03424607") == "034000002467"  # Kit Kat (d6 = 0)
    assert expand_upce("04963406") == "049000006346"  # Coca-Cola 12 oz can
    assert expand_upce("01201303") == "012000000133"  # Pepsi 12 oz can
    assert expand_upce("01234531") == "012300000451"  # d6 = 3
    assert expand_upce("01234543") == "012340000053"  # d6 = 4
    assert expand_upce("01234572") == "012345000072"  # d6 = 5..9
    assert expand_upce("01234570") is None  # wrong check digit
    assert expand_upce("90162602") is None  # starts with 9: EAN-8, not UPC-E


def test_canonical_forms_agree():
    assert canonical("040000424314") == "0040000424314"
    assert canonical("0040000424314") == "0040000424314"
    assert canonical("00040000424314") == "0040000424314"
    assert canonical("0 40000 42431 4") == "0040000424314"
    assert canonical("04000042431") == "0040000424314"  # typed without check digit
    assert canonical("03424607") == "0034000002467"
    assert canonical("90162602") == "90162602"
    assert canonical("12") is None
    assert canonical("811293704623761214161") is None


def test_candidates_and_describe():
    assert candidates("03424607") == ["0034000002467"]
    d = describe("03424607")
    assert d["format"] == "UPC-E" and d["check_ok"]
    assert describe("040000424315")["check_ok"] is False
    assert describe("90162602")["format"] == "EAN-8"
