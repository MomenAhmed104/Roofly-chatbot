from services import build_entity_map_and_sorted_names, highlight_entities


def entities():
    return build_entity_map_and_sorted_names("all_compounds.csv")


def test_catalogue_has_all_three_entity_types():
    types = {t for _, t in entities()}
    assert types == {"Project", "Location", "Developer"}


def test_catalogue_sorted_longest_first():
    lengths = [len(name) for name, _ in entities()]
    assert lengths == sorted(lengths, reverse=True)


def test_exact_match_is_tagged_with_canonical_name():
    assert "[Project: Badya]" in highlight_entities("I want Badya", entities())


def test_location_is_tagged():
    assert "[Location: New Cairo]" in highlight_entities("somewhere in New Cairo", entities())


def test_exact_match_ignores_case():
    assert "[Project: Badya]" in highlight_entities("i want BADYA please", entities())


def test_typo_is_resolved_by_fuzzy_match():
    out = highlight_entities("I like Badyaa", entities())
    assert "[Project: Badya]" in out


def test_generic_words_are_not_tagged():
    out = highlight_entities("a villa near a park", entities())
    assert "[" not in out


def test_text_without_entities_is_unchanged():
    text = "xyzzy plugh frobnicate"
    assert highlight_entities(text, entities()) == text
