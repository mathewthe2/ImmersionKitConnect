import html
from collections import OrderedDict

from .structured_content import StructuredContentRenderer


ENTRY_CSS = """
.ik-dictionary { font-family: sans-serif; line-height: 1.6; color: #222; }
.ik-entry, .ik-kanji-entry {
    padding: 12px; margin-bottom: 16px; border-bottom: 1px solid #ddd;
}
.ik-entry-header, .ik-kanji-header { margin-bottom: 10px; }
.ik-term { font-size: 1.5em; font-weight: bold; }
.ik-reading { margin-left: 8px; color: #777; font-size: 0.95em; }
.ik-source { color: #888; font-size: 0.8em; margin-top: 4px; }
.ik-definitions, .ik-kanji-meanings { margin-top: 8px; }
.ik-definition, .ik-kanji-meaning { margin: 8px 0; }
.ik-definition + .ik-definition { padding-top: 8px; border-top: 1px solid #eee; }
.ik-definition ul, .ik-definition ol { padding-left: 24px; }
.ik-definition img { max-width: 100%; height: auto; }
.ik-definition audio { display: block; margin: 6px 0; }
.ik-kanji-readings, .ik-kanji-tags { margin: 6px 0; }
.ik-kanji-label { color: #777; font-size: 0.85em; margin-right: 6px; }
.ik-kanji-tag { display: inline-block; margin: 2px 5px 2px 0; padding: 1px 6px;
    border: 1px solid #bbb; border-radius: 4px; font-size: 0.85em; }
.ik-kanji-tag-notes { color: #777; margin-left: 4px; }
"""


class DictionaryEntryRenderer:
    def __init__(self, resource_resolver=None):
        self.content_renderer = StructuredContentRenderer(
            resource_resolver=resource_resolver
        )

    def render_entry(self, term, reading, source, definitions):
        term_html = html.escape(str(term or ""))
        reading_html = html.escape(str(reading or ""))
        source_html = html.escape(str(source or ""))
        definition_html = "".join(
            '<div class="ik-definition">'
            + self.content_renderer.render(definition)
            + "</div>"
            for definition in definitions
        )
        return f"""
        <article class="ik-entry">
            <header class="ik-entry-header">
                <span class="ik-term">{term_html}</span>
                <span class="ik-reading">{reading_html}</span>
                <div class="ik-source">{source_html}</div>
            </header>
            <div class="ik-definitions">{definition_html}</div>
        </article>
        """

    def render_kanji_entry(self, entry):
        character = html.escape(str(entry.get("character") or ""))
        source = html.escape(str(entry.get("source") or ""))
        onyomi = "、".join(str(value) for value in entry.get("onyomi", []))
        kunyomi = "、".join(str(value) for value in entry.get("kunyomi", []))
        readings_html = (
            '<div class="ik-kanji-readings"><span class="ik-kanji-label">音読み</span>'
            + html.escape(onyomi)
            + '<br><span class="ik-kanji-label">訓読み</span>'
            + html.escape(kunyomi)
            + "</div>"
        )

        metadata = {
            item.get("name"): item
            for item in entry.get("tag_metadata", [])
            if isinstance(item, dict)
        }
        tag_parts = []
        for name in entry.get("tags", []):
            safe_name = html.escape(str(name))
            item = metadata.get(name, {})
            notes = item.get("notes") or ""
            category = item.get("category") or ""
            detail = " — ".join(
                html.escape(str(value)) for value in (category, notes) if value
            )
            tag_parts.append(
                '<span class="ik-kanji-tag">' + safe_name
                + (
                    '<span class="ik-kanji-tag-notes">' + detail + "</span>"
                    if detail else ""
                )
                + "</span>"
            )
        tags_html = (
            '<div class="ik-kanji-tags">' + "".join(tag_parts) + "</div>"
            if tag_parts else ""
        )

        meanings_html = "".join(
            '<div class="ik-kanji-meaning">'
            + self.content_renderer.render(meaning)
            + "</div>"
            for meaning in entry.get("meanings", [])
        )
        return f"""
        <article class="ik-kanji-entry">
            <header class="ik-kanji-header">
                <span class="ik-term">{character}</span>
                <div class="ik-source">{source}</div>
            </header>
            {readings_html}
            {tags_html}
            <div class="ik-kanji-meanings">{meanings_html}</div>
        </article>
        """

    def render_lookup_results(self, results, kanji_results=None):
        grouped = OrderedDict()
        for term, reading, definition, source in results or []:
            key = (term, reading, source)
            grouped.setdefault(key, []).append(definition)

        entries_html = "".join(
            self.render_entry(term, reading, source, definitions)
            for (term, reading, source), definitions in grouped.items()
        )
        kanji_html = "".join(
            self.render_kanji_entry(entry) for entry in (kanji_results or [])
        )
        return (
            "<style>" + ENTRY_CSS + "</style>"
            '<div class="ik-dictionary">'
            + entries_html + kanji_html
            + "</div>"
        )


def render_lookup_results(results, resource_resolver=None, kanji_results=None):
    renderer = DictionaryEntryRenderer(resource_resolver=resource_resolver)
    return renderer.render_lookup_results(results, kanji_results=kanji_results)
