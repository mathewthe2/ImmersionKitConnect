
from immersionkitconnect.dictionaries.rendering import render_definition


definition = {
    "type": "structured-content",
    "content": {
        "tag": "ul",
        "lang": "en",
        "style": {
            "listStyleType": "circle",
        },
        "data": {
            "content": "glossary",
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

html = render_definition(definition)

print(html)

assert "<ul" in html
assert "<li>she</li>" in html
assert "<li>her</li>" in html
assert 'data-content="glossary"' in html

# Test unsafe HTML
unsafe = {
    "tag": "script",
    "content": "alert('hello')",
}

assert "script" not in render_definition(unsafe)
assert "alert" not in render_definition(unsafe)

# Test escaping
escaped = render_definition("<script>alert(1)</script>")

assert "&lt;script&gt;" in escaped

print("\nAll tests passed!")
