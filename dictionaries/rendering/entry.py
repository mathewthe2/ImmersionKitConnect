import html
from collections import OrderedDict
from pathlib import Path

from .resources import DictionaryResourceManager
from .structured_content import StructuredContentRenderer


ENTRY_CSS = """
.ik-dictionary {
    font-family: sans-serif;
    line-height: 1.6;
    color: var(--ik-text, #222);
}
.ik-entry, .ik-kanji-entry {
    padding: 12px;
    margin-bottom: 16px;
    border-bottom: 1px solid var(--ik-border, #ddd);
}
.ik-entry-header, .ik-kanji-header { margin-bottom: 10px; }
.ik-term { font-size: 1.5em; font-weight: bold; }
.ik-reading {
    margin-left: 8px;
    color: var(--ik-muted, #777);
    font-size: 0.95em;
}
.ik-source {
    color: var(--ik-muted, #888);
    font-size: 0.8em;
    margin-top: 4px;
}
.ik-definitions, .ik-kanji-meanings { margin-top: 8px; }
.ik-definition, .ik-kanji-meaning { margin: 8px 0; }
.ik-definition + .ik-definition {
    padding-top: 8px;
    border-top: 1px solid var(--ik-border, #eee);
}
.ik-definition ul, .ik-definition ol { padding-left: 24px; }
.ik-definition img {
    display: block;
    max-width: 100%;
    height: auto;
    object-fit: contain;
    margin: 6px 0;
}
.ik-definition audio { display: block; margin: 6px 0; }
.ik-kanji-readings, .ik-kanji-tags { margin: 6px 0; }
.ik-kanji-label {
    color: var(--ik-muted, #777);
    font-size: 0.85em;
    margin-right: 6px;
}
.ik-kanji-tag {
    display: inline-block;
    margin: 2px 5px 2px 0;
    padding: 1px 6px;
    border: 1px solid var(--ik-tag-border, #bbb);
    border-radius: 4px;
    font-size: 0.85em;
}
.ik-kanji-tag-notes { color: var(--ik-muted, #777); margin-left: 4px; }
.ik-pitch-block { margin: 4px 0 8px; }
.ik-pitch-source {
    color: var(--ik-muted, #888);
    font-size: .75em;
    margin-bottom: 2px;
}
.ik-pitch-variants {
    display: flex;
    flex-direction: row;
    flex-wrap: nowrap;
    align-items: flex-start;
    gap: 14px;
    max-width: 100%;
    overflow-x: auto;
    overflow-y: hidden;
    padding: 3px 2px 8px;
    scrollbar-width: thin;
}
.ik-pitch-variant {
    display: flex;
    flex: 0 0 auto;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    margin: 0;
}
.ik-pitch-graph { display: inline-block; max-width: none; vertical-align: middle; }
.ik-pitch-graph svg { display: block; height: 44px; overflow: visible; }
.ik-pitch-line { fill: none; stroke: currentColor; stroke-width: 2; }
.ik-pitch-point { fill: currentColor; stroke: currentColor; stroke-width: 1; }
.ik-pitch-boundary { fill: var(--ik-background, white); }
.ik-pitch-mora-label { fill: currentColor; font-size: 14px; font-weight: 600; }
.ik-pitch-tags { font-size: .85em; text-align: center; }
.ik-pitch-tag {
    display: inline-block;
    border: 1px solid var(--ik-tag-border, #bbb);
    border-radius: 4px;
    padding: 0 5px;
    margin: 1px 3px 1px 0;
}
.ik-pitch-meta {
    font-size: .8em;
    color: var(--ik-muted, #777);
    text-align: center;
}
"""


class DictionaryEntryRenderer:
    def __init__(self, resource_resolver=None):
        self.content_renderer = StructuredContentRenderer(
            resource_resolver=resource_resolver
        )

    def render_entry(
        self, term, reading, source, definitions, pitch_entries=None,
        show_dictionary_names=False,
    ):
        term_html = html.escape(str(term or ""))
        reading_html = html.escape(str(reading or ""))
        source_html = html.escape(str(source or ""))
        source_html = (
            '<div class="ik-source">{}</div>'.format(source_html)
            if show_dictionary_names and source_html else ""
        )
        pitch_html = self.render_pitch_block(
            pitch_entries or [], show_dictionary_names=show_dictionary_names
        )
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
                {source_html}
            </header>
            {pitch_html}
            <div class="ik-definitions">{definition_html}</div>
        </article>
        """

    @staticmethod
    def _split_mora(reading):
        small_kana = set("ゃゅょぁぃぅぇぉゎゕゖャュョァィゥェォヮヵヶ")
        morae = []
        for char in str(reading or ""):
            if char in small_kana and morae:
                morae[-1] += char
            else:
                morae.append(char)
        return morae

    def _pitch_levels(self, reading, position):
        morae = self._split_mora(reading)
        count = len(morae)
        if not count or count > 64 or isinstance(position, bool):
            return [], False

        if isinstance(position, int):
            if not 0 <= position <= count:
                return [], False
            if position == 1:
                levels = ["H"] + ["L"] * count
            else:
                levels = ["L"] + [
                    "H" if index > 0 and (position == 0 or index < position)
                    else "L"
                    for index in range(1, count + 1)
                ]
            return levels, True

        if isinstance(position, str):
            levels = list(position)
            if (
                not levels
                or any(level not in ("H", "L") for level in levels)
                or len(levels) not in (count, count + 1)
            ):
                return [], False
            return levels, len(levels) == count + 1
        return [], False

    def _render_pitch_graph(self, reading, position):
        morae = self._split_mora(reading)
        levels, has_boundary = self._pitch_levels(reading, position)
        if not levels:
            return ""

        points = [
            (12 + index * 24, 7 if level == "H" else 20)
            for index, level in enumerate(levels)
        ]
        width = max(36, len(points) * 24)
        height = 44
        coordinates = " ".join(
            "{},{}".format(x, y) for x, y in points
        )
        label = html.escape("{} [{}]".format(reading, position), quote=True)
        parts = [
            '<svg class="ik-pitch-svg" role="img" aria-label="{}" '
            'viewBox="0 0 {} {}" width="{}" height="{}">'.format(
                label, width, height, width, height
            ),
            '<polyline class="ik-pitch-line" points="{}"/>'.format(coordinates),
        ]
        for index, (x, y) in enumerate(points):
            is_boundary = has_boundary and index == len(morae)
            parts.append(
                '<circle class="ik-pitch-point{}" cx="{}" cy="{}" r="3"/>'.format(
                    " ik-pitch-boundary" if is_boundary else "", x, y
                )
            )
            if not is_boundary and index < len(morae):
                parts.append(
                    '<text class="ik-pitch-mora-label" x="{}" y="41" '
                    'text-anchor="middle">{}</text>'.format(
                        x, html.escape(morae[index])
                    )
                )
        return "".join(parts) + "</svg>"

    def render_pitch_block(self, entries, show_dictionary_names=False):
        parts = []
        for entry in entries:
            metadata = entry.get("tag_metadata") or {}
            variants = []
            for pitch in entry.get("pitches", []):
                if not isinstance(pitch, dict):
                    continue
                graph = self._render_pitch_graph(
                    str(entry.get("reading") or ""), pitch.get("position")
                )
                if not graph:
                    continue

                tag_html = "".join(
                    '<span class="ik-pitch-tag">{}</span>'.format(
                        html.escape(
                            metadata.get(name, {}).get("notes")
                            or metadata.get(name, {}).get("name")
                            or name
                        )
                    )
                    for name in pitch.get("tags", [])
                    if isinstance(name, str)
                )
                meta_parts = []
                if pitch.get("nasal") is not None:
                    meta_parts.append("鼻音: {}".format(pitch["nasal"]))
                if pitch.get("devoice") is not None:
                    meta_parts.append("無声化: {}".format(pitch["devoice"]))
                meta_html = (
                    '<span class="ik-pitch-meta">{}</span>'.format(
                        html.escape(" / ".join(meta_parts))
                    ) if meta_parts else ""
                )
                variants.append(
                    '<div class="ik-pitch-variant"><span class="ik-pitch-graph">'
                    + graph + '</span>'
                    + ('<span class="ik-pitch-tags">' + tag_html + '</span>' if tag_html else "")
                    + meta_html + '</div>'
                )

            if variants:
                source = html.escape(str(entry.get("source") or ""))
                source_html = (
                    '<div class="ik-pitch-source">{}</div>'.format(source)
                    if show_dictionary_names and source else ""
                )
                parts.append(
                    '<div class="ik-pitch-block">'
                    + source_html
                    + '<div class="ik-pitch-variants">' + "".join(variants) + '</div>'
                    + '</div>'
                )
        return "".join(parts)

    def render_kanji_entry(self, entry, show_dictionary_names=False):
        character = html.escape(str(entry.get("character") or ""))
        source = html.escape(str(entry.get("source") or ""))
        source_html = (
            '<div class="ik-source">{}</div>'.format(source)
            if show_dictionary_names and source else ""
        )
        onyomi = "、".join(str(value) for value in entry.get("onyomi", []))
        kunyomi = "、".join(str(value) for value in entry.get("kunyomi", []))
        readings_html = (
            '<div class="ik-kanji-readings"><span class="ik-kanji-label">音読み</span>'
            + html.escape(onyomi)
            + '<br><span class="ik-kanji-label">訓読み</span>'
            + html.escape(kunyomi) + "</div>"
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
                + ('<span class="ik-kanji-tag-notes">' + detail + "</span>" if detail else "")
                + "</span>"
            )
        tags_html = (
            '<div class="ik-kanji-tags">' + "".join(tag_parts) + "</div>"
            if tag_parts else ""
        )
        meanings_html = "".join(
            '<div class="ik-kanji-meaning">'
            + self.content_renderer.render(meaning) + "</div>"
            for meaning in entry.get("meanings", [])
        )
        return f"""
        <article class="ik-kanji-entry">
            <header class="ik-kanji-header">
                <span class="ik-term">{character}</span>
                {source_html}
            </header>
            {readings_html}
            {tags_html}
            <div class="ik-kanji-meanings">{meanings_html}</div>
        </article>
        """

    def render_lookup_results(
        self, results, kanji_results=None, pitch_results=None,
        show_dictionary_names=False,
    ):
        grouped = OrderedDict()
        for term, reading, definition, source in results or []:
            grouped.setdefault((term, reading, source), []).append(definition)

        pitches_by_term_reading = {}
        for pitch_entry in pitch_results or []:
            key = (pitch_entry.get("term"), pitch_entry.get("reading"))
            pitches_by_term_reading.setdefault(key, []).append(pitch_entry)

        rendered_entries = []
        attached_pitch_keys = set()
        for (term, reading, source), definitions in grouped.items():
            key = (term, reading)
            pitch_entries = []
            if key not in attached_pitch_keys:
                pitch_entries = pitches_by_term_reading.get(key, [])
                if pitch_entries:
                    attached_pitch_keys.add(key)
            rendered_entries.append(
                self.render_entry(
                    term, reading, source, definitions,
                    pitch_entries=pitch_entries,
                    show_dictionary_names=show_dictionary_names,
                )
            )
        entries_html = "".join(rendered_entries)
        kanji_html = "".join(
            self.render_kanji_entry(entry, show_dictionary_names=show_dictionary_names)
            for entry in (kanji_results or [])
        )
        return (
            "<style>" + ENTRY_CSS + "</style>"
            '<div class="ik-dictionary">'
            + entries_html + kanji_html
            + "</div>"
        )


def render_lookup_results(
    results, resource_resolver=None, kanji_results=None, pitch_results=None,
    show_dictionary_names=False,
):
    renderer = DictionaryEntryRenderer(resource_resolver=resource_resolver)
    return renderer.render_lookup_results(
        results, kanji_results=kanji_results, pitch_results=pitch_results,
        show_dictionary_names=show_dictionary_names,
    )


def render_lookup_results_by_source(
    results, source_paths, cache_dir, resource_resolvers=None,
    kanji_results=None, pitch_results=None, show_dictionary_names=False,
):
    """Render results while resolving each definition against its own ZIP.

    This matters when multiple dictionaries contain files with the same
    resource path, such as images/0001.png.
    """
    grouped = OrderedDict()
    for term, reading, definition, source in results or []:
        grouped.setdefault((term, reading, source), []).append(definition)

    pitches_by_term_reading = {}
    for pitch_entry in pitch_results or []:
        key = (pitch_entry.get("term"), pitch_entry.get("reading"))
        pitches_by_term_reading.setdefault(key, []).append(pitch_entry)

    resolvers = resource_resolvers if resource_resolvers is not None else {}
    rendered_entries = []
    attached_pitch_keys = set()

    for (term, reading, source), definitions in grouped.items():
        resolver = resolvers.get(source)
        if resolver is None:
            dictionary_path = source_paths.get(source)
            if dictionary_path:
                try:
                    resolver = DictionaryResourceManager(
                        dictionary_path,
                        Path(cache_dir) / str(abs(hash(source))),
                    )
                    resolvers[source] = resolver
                except (OSError, ValueError):
                    resolver = None

        renderer = DictionaryEntryRenderer(resource_resolver=resolver)
        key = (term, reading)
        pitch_entries = []
        if key not in attached_pitch_keys:
            pitch_entries = pitches_by_term_reading.get(key, [])
            if pitch_entries:
                attached_pitch_keys.add(key)

        rendered_entries.append(
            renderer.render_entry(
                term, reading, source, definitions,
                pitch_entries=pitch_entries,
                show_dictionary_names=show_dictionary_names,
            )
        )

    kanji_html = "".join(
        DictionaryEntryRenderer().render_kanji_entry(
            entry, show_dictionary_names=show_dictionary_names
        )
        for entry in (kanji_results or [])
    )
    return (
        "<style>" + ENTRY_CSS + "</style>"
        '<div class="ik-dictionary">'
        + "".join(rendered_entries) + kanji_html
        + "</div>"
    )
