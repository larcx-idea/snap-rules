from datetime import date

import pytest

from snap_rules import evaluate
from snap_rules.build import dedupe, load_sample
from snap_rules.upc import canonical

TODAY = date(2026, 11, 27)

# Sample barcodes (see src/snap_rules/data/sample_upcs.txt)
SNICKERS = "0040000424314"
KITKAT = "03424607"
TWIX = "0040000004356"
TWIZZLERS = "0034000560028"
REESES = "03444009"
TRIDENT = "0073390055165"
BUTTERFINGER = "0099900100873"
PRETZEL_MMS = "0040000580331"
RXBAR = "0857777004232"
NATURE_VALLEY = "0016000289291"
QUEST = "0888849000418"
COKE = "04963406"
DIET_COKE = "04965802"
MOUNTAIN_DEW = "01208500"
RED_BULL = "90162602"
MONSTER = "0070847811169"
MONSTER_ULTRA = "0070847037965"
FIVE_HOUR = "0719410500016"
GATORADE = "0052000135176"
GATORADE_ZERO = "0052000043587"
PEDIALYTE = "0070074676081"
LIQUID_IV = "0810125970542"
ARIZONA = "0613008724818"
SNAPPLE = "0076183003282"
CAPRI_SUN = "0087684011898"
TROPICANA = "0048500202753"
OCEAN_SPRAY = "0031200200266"
FRAPPUCCINO = "0012000004520"
YOOHOO = "0072350020502"
LACROIX = "0012993441111"
KOMBUCHA = "0850057003024"
OREO = "0044000060237"
POPTARTS = "0038000222719"
KLONDIKE = "0075856024098"
DORITOS = "0028400516464"
BUD_LIGHT = "01811524"
WHITE_CLAW = "0635985801566"
VITAMIN = "0031604010799"


@pytest.fixture(scope="session")
def products():
    return dedupe(load_sample())


@pytest.fixture(scope="session")
def product(products):
    def get(code):
        return products[canonical(code)]

    return get


@pytest.fixture(scope="session")
def status(product):
    def get(code, state, on=TODAY):
        return evaluate(product(code), state, on).status

    return get
