import html
from collections import OrderedDict

from .structured_content import StructuredContentRenderer


ENTRY_CSS = """
.ik-dictionary { font-family: sans-serif; line-height: 1.6; color: #222; }
.ik-entry, .ik-kanji-entry, .ik-pitch-entry {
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
.ik-pitch-heading { font-weight: 600; margin: 8px 0 4px; }
.ik-pitch-variant { margin: 7px 0; }
.ik-pitch-mora { display: inline-block; min-width: 1.25em; text-align: center;
    padding: 2px 3px; margin-right: 2px; border-bottom: 2px solid; }
.ik-pitch-high { border-color: #d97706; }
.ik-pitch-low { border-color: #2563eb; }
.ik-pitch-notation { font-size: .85em; margin-left: 6px; color: #777; }
.ik-pitch-tags { margin-left: 6px; font-size: .85em; }
.ik-pitch-tag { display: inline-block; border: 1px solid #bbb; border-radius: 4px;
    padding: 0 5px; margin: 1px 3px 1px 0; }
.ik-pitch-meta { font-size: .8em; color: #777; margin-left: 6px; }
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

    def _pitch_pattern(self, reading, position):
        if isinstance(position, str):
            return list(position)
        morae = self._split_mora(reading)
        if not morae:
            return []
        if position == 0:
            return ["L"] + ["H"] * (len(morae) - 1)
        return [
            "H" if (index == 0 and position == 1)
            or (0 < index < position)
            else "L"
            for index in range(len(morae))
        ]

    def render_pitch_entry(self, entry):
        term = html.escape(str(entry.get("term") or ""))
        reading = html.escape(str(entry.get("reading") or ""))
        source = html.escape(str(entry.get("source") or ""))
        metadata = entry.get("tag_metadata") or {}
        variants = []
        for pitch in entry.get("pitches", []):
            position = pitch.get("position")
            pattern = self._pitch_pattern(entry.get("reading"), position)
            morae = self._split_mora(entry.get("reading"))
            if isinstance(position, str):
                morae = morae[:len(pattern)]
            graph = "".join(
                '<span class="ik-pitch-mora ik-pitch-{}">{}</span>'.format(
                    "high" if level == "H" else "low",
                    html.escape(morae[index] if index < len(morae) else level),
                )
                for index, level in enumerate(pattern)
            )
            notation = (
                "[{}]".format(position)
                if isinstance(position, int)
                else html.escape(str(position))
            )
            if isinstance(position, int) and position == 0:
                notation += " 平板"
            tag_html = "".join(
                '<span class="ik-pitch-tag">{}</span>'.format(
                    html.escape(
                        metadata.get(name, {}).get("notes")
                        or metadata.get(name, {}).get("name")
                        or name
                    )
                )
                for name in pitch.get("tags", [])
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
                + graph + '</span><span class="ik-pitch-notation">'
                + html.escape(notation) + '</span>'
                + ('<span class="ik-pitch-tags">' + tag_html + '</span>' if tag_html else "")
                + meta_html + '</div>'
            )
        return (
            '<article class="ik-pitch-entry"><div class="ik-pitch-heading">'
            + term + ' <span class="ik-reading">' + reading + '</span>'
            + '</div><div class="ik-source">' + source + '</div>'
            + "".join(variants) + '</article>'
        )

    def render_kanji_entry(self, entry):
        character = html.escape(str(entry.get("character") or ""))
        source = html.escape(str(entry.get("source") or ""))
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
                <div class="ik-source">{source}</div>
            </header>
            {readings_html}
            {tags_html}
            <div class="ik-kanji-meanings">{meanings_html}</div>
        </article>
        """

    def render_lookup_results(self, results, kanji_results=None, pitch_results=None):
        grouped = OrderedDict()
        for term, reading, definition, source in results or []:
            grouped.setdefault((term, reading, source), []).append(definition)
        entries_html = "".join(
            self.render_entry(term, reading, source, definitions)
            for (term, reading, source), definitions in grouped.items()
        )
        pitch_html = "".join(
            self.render_pitch_entry(entry) for entry in (pitch_results or [])
        )
        kanji_html = "".join(
            self.render_kanji_entry(entry) for entry in (kanji_results or [])
        )
        return (
            "<style>" + ENTRY_CSS + "</style>"
            '<div class="ik-dictionary">'
            + entries_html + pitch_html + kanji_html
            + "</div>"
        )


def render_lookup_results(
    results, resource_resolver=None, kanji_results=None, pitch_results=None
):
    renderer = DictionaryEntryRenderer(resource_resolver=resource_resolver)
    return renderer.render_lookup_results(
        results, kanji_results=kanji_results, pitch_results=pitch_results
    )
