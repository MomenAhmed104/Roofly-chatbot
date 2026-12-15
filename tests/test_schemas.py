import pytest
from pydantic import ValidationError

from format import ExtractedJSON, DownPayment, get_greeting, get_follow_up_message

FIELDS = list(ExtractedJSON.model_fields)


def payload(**overrides):
    data = {name: None for name in FIELDS}
    data.update(about_real_estate=True, looking_for_property=True)
    data.update(overrides)
    return data


def test_minimal_payload_validates():
    parsed = ExtractedJSON.model_validate(payload(bedrooms=[3], price=["5000000 EGP"]))
    assert parsed.bedrooms == [3]


def test_every_field_is_required_so_the_model_cannot_omit_one():
    data = payload()
    del data["bedrooms"]
    with pytest.raises(ValidationError):
        ExtractedJSON.model_validate(data)


def test_down_payment_kind_is_restricted():
    DownPayment(value=10, amount_percent="percentage")
    with pytest.raises(ValidationError):
        DownPayment(value=10, amount_percent="cash")


def test_messages_exist_in_both_languages():
    for fn in (get_greeting, get_follow_up_message):
        en, ar = fn("en"), fn("ar")
        assert en and ar and en != ar
