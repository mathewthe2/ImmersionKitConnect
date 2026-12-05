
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
    result = renderer.render_lookup_results(results)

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


if __name__ == "__main__":
    tests = [
        test_group_multiple_definitions,
        test_different_dictionaries,
        test_structured_content,
        test_html_escaping,
        test_empty_results,
    ]

    for test in tests:
        test()

    print("\nAll entry rendering tests passed!")
