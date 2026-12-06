
from immersionkitconnect.dictionaries.rendering import (
    DictionaryEntryRenderer,
)


def test_group_multiple_definitions():
    results = [
        (
            "彼女",
            "かのじょ",
            '"she"',
            "JMdict",
        ),
        (
            "彼女",
            "かのじょ",
            '"her"',
            "JMdict",
        ),
        (
            "彼女",
            "かのじょ",
            '"girlfriend"',
            "JMdict",
        ),
    ]

    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(results)

    assert result.count('class="ik-entry"') == 1
    assert result.count('class="ik-definition"') == 3

    assert "彼女" in result
    assert "かのじょ" in result
    assert "girlfriend" in result

    print("Multiple definitions grouping: PASSED")


def test_different_dictionaries():
    results = [
        ("日本", "にほん", '"Japan"', "JMdict"),
        ("日本", "にほん", '"Japan"', "Other Dictionary"),
    ]

    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(results, show_dictionary_names=True)

    assert result.count('class="ik-entry"') == 2
    assert "JMdict" in result
    assert "Other Dictionary" in result

    print("Dictionary separation: PASSED")


def test_structured_content():
    results = [
        (
            "食べる",
            "たべる",
            {
                "type": "structured-content",
                "content": {
                    "tag": "ul",
                    "style": {
                        "listStyleType": "circle",
                    },
                    "content": [
                        {
                            "tag": "li",
                            "content": "to eat",
                        },
                        {
                            "tag": "li",
                            "content": "to consume",
                        },
                    ],
                },
            },
            "JMdict",
        ),
    ]

    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(results)

    assert "食べる" in result
    assert "たべる" in result
    assert "to eat" in result
    assert "to consume" in result
    assert "list-style-type: circle" in result

    print("Structured content rendering: PASSED")


def test_html_escaping():
    results = [
        (
            "<script>alert(1)</script>",
            "test",
            '"definition"',
            "JMdict",
        ),
    ]

    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(results)

    assert "<script>" not in result
    assert "&lt;script&gt;" in result

    print("HTML escaping: PASSED")


def test_empty_results():
    renderer = DictionaryEntryRenderer()

    result = renderer.render_lookup_results([])

    assert 'class="ik-dictionary"' in result
    assert 'class="ik-entry"' not in result

    print("Empty results: PASSED")



def test_kanji_entry_and_tag_metadata_rendering():
    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(
        [],
        kanji_results=[{
            "character": "日",
            "onyomi": ["ニチ", "ジツ"],
            "kunyomi": ["ひ"],
            "tags": ["grade:1"],
            "tag_metadata": [{
                "name": "grade:1",
                "category": "index",
                "notes": "常用漢字の学年",
            }],
            "meanings": ["day", "sun"],
            "source": "Test Kanji",
        }],
        show_dictionary_names=True,
    )
    assert 'class="ik-kanji-entry"' in result
    assert "日" in result
    assert "ニチ" in result
    assert "ひ" in result
    assert "grade:1" in result
    assert "常用漢字の学年" in result
    assert "day" in result
    assert "Test Kanji" in result


def test_kanji_rendering_escapes_untrusted_text():
    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(
        [],
        kanji_results=[{
            "character": "<script>",
            "onyomi": [],
            "kunyomi": [],
            "tags": ["<img>"],
            "tag_metadata": [],
            "meanings": ["<script>alert(1)</script>"],
            "source": "Untrusted <source>",
        }],
        show_dictionary_names=True,
    )
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert "&lt;img&gt;" in result
    assert "Untrusted &lt;source&gt;" in result


def test_pitch_accent_rendering_and_tag_resolution():
    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(
        [("日本", "にほん", '"Japan"', "JMdict")],
        pitch_results=[{
            "term": "日本",
            "reading": "にほん",
            "source": "Kanjium",
            "pitches": [
                {"position": 2, "tags": ["noun"], "nasal": [1]},
                {"position": "LHH", "tags": ["common"]},
            ],
            "tag_metadata": {
                "noun": {"name": "noun", "notes": "名詞"},
                "common": {"name": "common", "notes": "一般"},
            },
        }],
    )
    assert result.count('class="ik-entry"') == 1
    assert 'class="ik-pitch-entry"' not in result
    assert 'class="ik-pitch-block"' in result
    assert "Kanjium" not in result
    assert "JMdict" not in result
    assert "日本" in result
    assert "にほん" in result
    assert 'class="ik-pitch-svg"' in result
    assert result.count('class="ik-pitch-variant"') == 2
    assert 'class="ik-pitch-variants"' in result
    assert "overflow-x: auto" in result
    assert "flex-wrap: nowrap" in result
    assert "font-size: 14px" in result
    assert 'height="44"' in result
    assert "<polyline" in result
    assert 'aria-label="にほん [2]"' in result
    assert 'aria-label="にほん [LHH]"' in result
    assert "名詞" in result
    assert "一般" in result
    assert "鼻音: [1]" in result
    assert result.index('class="ik-pitch-block"') < result.index('class="ik-definitions"')
    assert "Japan" in result
    assert "[2] 平板" not in result
    assert ">LHHLL<" not in result


def test_dictionary_names_can_be_enabled_for_pitch_and_term_entries():
    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(
        [("日本", "にほん", '"Japan"', "JMdict")],
        pitch_results=[{
            "term": "日本",
            "reading": "にほん",
            "source": "Kanjium",
            "pitches": [{"position": 2}],
            "tag_metadata": {},
        }],
        show_dictionary_names=True,
    )
    assert "JMdict" in result
    assert "Kanjium" in result


def test_pitch_accent_rendering_escapes_untrusted_metadata():
    renderer = DictionaryEntryRenderer()
    result = renderer.render_lookup_results(
        [("<script>", "あ", '"unsafe meaning"', "Kanjium dictionary")],
        pitch_results=[{
            "term": "<script>",
            "reading": "あ",
            "source": "Kanjium <source>",
            "pitches": [{"position": 0, "tags": ["<img>", "unsafe-notes"]}],
            "tag_metadata": {
                "unsafe-notes": {"notes": "<script>alert(1)</script>"}
            },
        }],
    )
    assert "<script>" not in result
    assert "&lt;script&gt;" in result
    assert "&lt;img&gt;" in result


if __name__ == "__main__":
    tests = [
        test_group_multiple_definitions,
        test_different_dictionaries,
        test_structured_content,
        test_html_escaping,
        test_empty_results,
        test_kanji_entry_and_tag_metadata_rendering,
        test_kanji_rendering_escapes_untrusted_text,
        test_pitch_accent_rendering_and_tag_resolution,
        test_dictionary_names_can_be_enabled_for_pitch_and_term_entries,
        test_pitch_accent_rendering_escapes_untrusted_metadata,
    ]

    for test in tests:
        test()

    print("\nAll entry rendering tests passed!")
