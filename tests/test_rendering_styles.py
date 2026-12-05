
from immersionkitconnect.dictionaries.rendering import render_definition


def test_camel_case_styles():
    definition = {
        "type": "structured-content",
        "content": {
            "tag": "ul",
            "style": {
                "listStyleType": "circle",
            },
            "content": [
                {
                    "tag": "li",
                    "content": "she",
                },
                {
                    "tag": "li",
                    "content": "her",
                },
            ],
        },
    }

    result = render_definition(definition)

    assert "list-style-type: circle" in result
    assert "<li>she</li>" in result
    assert "<li>her</li>" in result

    print("CamelCase CSS: PASSED")


def test_yomitan_custom_list_style():
    definition = {
        "tag": "ul",
        "style": {
            "listStyleType": "'📝 '",
        },
        "content": {
            "tag": "li",
            "content": "Additional notes",
        },
    }

    result = render_definition(definition)

    assert "list-style-type:" in result
    assert "📝" in result

    print("Custom list style: PASSED")


def test_internal_reference_links():
    definition = {
        "tag": "a",
        "href": "?query=それ&wildcards=off",
        "lang": "ja",
        "content": "それ",
    }

    result = render_definition(definition)

    assert "?query=" in result
    assert "それ" in result
    assert '<a ' in result

    print("Internal reference links: PASSED")


def test_external_links():
    definition = {
        "tag": "a",
        "href": "https://example.com",
        "content": "Example",
    }

    result = render_definition(definition)

    assert "https://example.com" in result

    print("External links: PASSED")


def test_unsafe_links():
    definition = {
        "tag": "a",
        "href": "javascript:alert(1)",
        "content": "Click me",
    }

    result = render_definition(definition)

    assert "javascript:" not in result
    assert "Click me" in result

    print("Unsafe links: PASSED")


def test_unsafe_styles():
    definition = {
        "tag": "span",
        "style": {
            "color": "red",
            "backgroundColor": "url(javascript:alert(1))",
            "fontSize": "16px",
        },
        "content": "Test",
    }

    result = render_definition(definition)

    assert "color: red" in result
    assert "font-size: 16px" in result
    assert "javascript:" not in result

    print("Unsafe styles: PASSED")


if __name__ == "__main__":
    tests = [
        test_camel_case_styles,
        test_yomitan_custom_list_style,
        test_internal_reference_links,
        test_external_links,
        test_unsafe_links,
        test_unsafe_styles,
    ]

    for test in tests:
        test()

    print("\nAll rendering tests passed!")
