"""Which part of the world a study is about, as far as its title and abstract say.

A guess that the researcher can change. Where the authors work is no sign of it."""

import re
from typing import Literal

Region = Literal["global", "africa", "east_africa", "tanzania"]

_TANZANIA = """tanzania|tanzanian|zanzibar|pemba|unguja|dar es salaam|dodoma|arusha|mwanza|
mbeya|morogoro|tanga|kilimanjaro|kagera|kigoma|iringa|ruvuma|mtwara|lindi|tabora|shinyanga|singida|manyara|rukwa|
katavi|njombe|songwe|simiyu|geita|ifakara|bagamoyo|muhimbili"""
_EAST = """kenya|kenyan|uganda|ugandan|rwanda|rwandan|burundi|burundian|south sudan|
democratic republic of the congo|dr congo|somalia|ethiopia|ethiopian|nairobi|kampala|kigali|
mombasa|kisumu|addis ababa|east africa|east african|eastern africa"""
_AFRICA = """africa|african|sub-saharan|algeria|angola|benin|botswana|burkina faso|cameroon|
cape verde|central african republic|chad|comoros|cote d'ivoire|côte d'ivoire|ivory coast|djibouti|
egypt|egyptian|eritrea|eswatini|swaziland|gabon|gambia|ghana|ghanaian|guinea-bissau|lesotho|
liberia|libya|madagascar|malawi|malawian|mali|mauritania|mauritius|morocco|moroccan|mozambique|
namibia|niger|nigeria|nigerian|senegal|senegalese|seychelles|sierra leone|sudan|sudanese|togo|
tunisia|tunisian|zambia|zambian|zimbabwe|zimbabwean"""


def _any(words: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{re.sub(r'\s*\n\s*', '', words)})\b", re.I)


PLACES: list[tuple[Region, re.Pattern[str]]] = [
    ("tanzania", _any(_TANZANIA)),
    ("east_africa", _any(_EAST)),
    ("africa", _any(_AFRICA)),
]


def guess(title: str, abstract: str | None) -> Region | None:
    """The title decides if it names a place. Nothing found is left for the researcher to say."""
    for text in (title, abstract or ""):
        text = re.sub(r"african[- ]americans?", " ", text, flags=re.I)
        for region, places in PLACES:
            if places.search(text):
                return region
    return None
