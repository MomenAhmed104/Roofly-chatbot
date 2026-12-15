from services import DictFilter


def raw(**overrides):
    data = {
        "about_real_estate": True,
        "looking_for_property": True,
        "property_type": None,
        "location": None,
        "bedrooms": None,
        "listing_type": None,
        "price": None,
    }
    data.update(overrides)
    return {"success": True, "error": None, "data": data}


def specs(**overrides):
    return DictFilter(raw(**overrides)).filter_dict()["data"]["property_specs"]


def test_unrelated_query_yields_no_specs():
    out = DictFilter(raw(about_real_estate=False, looking_for_property=False)).filter_dict()
    assert out["data"]["about_real_estate"] is False
    assert out["data"]["property_specs"] == {}


def test_none_values_are_dropped():
    assert specs(bedrooms=[3]) == {"bedrooms": [3]}


def test_property_type_flags_become_a_list_of_selected_types():
    result = specs(property_type={"apartment": True, "villa": False, "studio": True})
    assert result["property_type"] == ["apartment", "studio"]


def test_property_type_with_nothing_selected_is_removed():
    assert "property_type" not in specs(bedrooms=[2], property_type={"apartment": False})


def test_listing_type_alone_is_not_a_search_criterion():
    assert specs(listing_type={"primary_sale": True, "resale": False}) == {}


def test_listing_type_is_kept_alongside_other_criteria():
    result = specs(bedrooms=[3], listing_type={"primary_sale": False, "resale": True})
    assert result["listing_type"] == [{"resale": True}]


def test_success_and_error_are_passed_through():
    out = DictFilter(raw()).filter_dict()
    assert out["success"] is True and out["error"] is None
