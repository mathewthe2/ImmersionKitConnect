
import html
from collections import OrderedDict

from .structured_content import StructuredContentRenderer


ENTRY_CSS = """
.ik-dictionary {
    font-family: sans-serif;
    line-height: 1.6;
    color: #222;
}

.ik-entry {
    padding: 12px;
    margin-bottom: 16px;
    border-bottom: 1px solid #ddd;
}

.ik-entry-header {
    margin-bottom: 10px;
}

.ik-term {
    font-size: 1.5em;
    font-weight: bold;
}

.ik-reading {
    margin-left: 8px;
    color: #777;
    font-size: 0.95em;
}

.ik-source {
    color: #888;
    font-size: 0.8em;
    margin-top: 4px;
}

.ik-definitions {
    margin-top: 8px;
}

.ik-definition {
    margin: 8px 0;
}

.ik-definition + .ik-definition {
    padding-top: 8px;
    border-top: 1px solid #eee;
}

.ik-definition ul,
.ik-definition ol {
    padding-left: 24px;
}

.ik-definition img {
    max-width: 100%;
    height: auto;
}

.ik-definition audio {
    display: block;
    margin: 6px 0;
}
"""


class DictionaryEntryRenderer:

    def __init__(self, resource_resolver=None):
        self.content_renderer = StructuredContentRenderer(
            resource_resolver=resource_resolver
        )

    def render_entry(
        self,
        term,
        reading,
        source,
        definitions,
    ):
        """
        Render one complete dictionary entry.

        definitions can contain JSON strings or Python objects.
        """

        term_html = html.escape(str(term or ""))
        reading_html = html.escape(str(reading or ""))
        source_html = html.escape(str(source or ""))

        definition_html = "".join(
            (
                '<div class="ik-definition">'
                + self.content_renderer.render(definition)
                + '</div>'
            )
            for definition in definitions
        )

        return f"""
        <article class="ik-entry">
            <header class="ik-entry-header">
                <span class="ik-term">{term_html}</span>
                <span class="ik-reading">{reading_html}</span>
                <div class="ik-source">{source_html}</div>
            </header>

            <div class="ik-definitions">
                {definition_html}
            </div>
        </article>
        """

    def render_lookup_results(self, results):
        """
        Group repository lookup results into complete entries.

        Expected row format:
            (term, reading, definition_json, source)
        """

        grouped = OrderedDict()

        for term, reading, definition, source in results:
            key = (
                term,
                reading,
                source,
            )

            if key not in grouped:
                grouped[key] = []

            grouped[key].append(definition)

        entries_html = "".join(
            self.render_entry(
                term=term,
                reading=reading,
                source=source,
                definitions=definitions,
            )
            for (term, reading, source), definitions
            in grouped.items()
        )

        return (
            "<style>"
            + ENTRY_CSS
            + "</style>"
            '<div class="ik-dictionary">'
            + entries_html
            + '</div>'
        )


def render_lookup_results(results, resource_resolver=None):
    renderer = DictionaryEntryRenderer(
        resource_resolver=resource_resolver
    )

    return renderer.render_lookup_results(results)
