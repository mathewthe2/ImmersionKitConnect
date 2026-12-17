import html
import json
import re

from typing import Any, Optional
from urllib.parse import urlparse


ALLOWED_TAGS = {
    "div", "span", "p",
    "ul", "ol", "li",
    "table", "thead", "tbody", "tfoot",
    "tr", "td", "th",
    "ruby", "rt", "rp",
    "b", "strong", "i", "em",
    "u", "s", "small", "sub", "sup",
    "br", "hr",
    "a", "img",
    "audio", "source",
}

VOID_TAGS = {"br", "hr", "img", "source"}

BLOCKED_TAGS = {
    "script", "style", "iframe",
    "object", "embed", "form",
    "input", "button", "textarea",
    "select", "option",
}

ALLOWED_STYLES = {
    "color",
    "background-color",
    "font-size",
    "font-weight",
    "font-style",
    "text-decoration",
    "text-align",
    "vertical-align",
    "list-style-type",
    "display",
    "margin",
    "margin-left",
    "margin-right",
    "padding",
    "border",
    "border-radius",
    "width",
    "height",
    "max-width",
    "max-height",
    "white-space",
}

SAFE_URL_SCHEMES = {"http", "https"}


def escape_text(value: Any) -> str:
    return html.escape(str(value), quote=True)


def normalize_css_property(name: str) -> str:
    """Convert camelCase CSS properties to kebab-case."""
    return re.sub(r"(?<!^)(?=[A-Z])", "-", name).lower()


def sanitize_style(style: Any) -> str:
    if not isinstance(style, dict):
        return ""

    declarations = []
    for key, value in style.items():
        if not isinstance(key, str):
            continue

        key = normalize_css_property(key)
        value = str(value).strip()
        if key not in ALLOWED_STYLES or not value:
            continue

        # Reject CSS injection and external resource loading.
        if re.search(
            r"url\s*\(|expression\s*\(|javascript:|@import|[;{}<>]",
            value,
            re.IGNORECASE,
        ):
            continue

        declarations.append(f"{key}: {escape_text(value)}")

    return "; ".join(declarations)


def sanitize_url(value: Any, allow_data=False) -> Optional[str]:
    if not isinstance(value, str):
        return None

    value = value.strip()
    if not value or re.search(r"[\x00-\x20\x7f]", value):
        return None

    parsed = urlparse(value)
    if parsed.scheme:
        if parsed.scheme not in SAFE_URL_SCHEMES:
            if not (allow_data and parsed.scheme == "data"):
                return None

        if parsed.scheme == "data":
            if not allow_data or not value.lower().startswith((
                "data:image/png;",
                "data:image/jpeg;",
                "data:image/gif;",
                "data:image/webp;",
            )):
                return None

    # Reject protocol-relative URLs such as //example.com.
    if parsed.netloc and not parsed.scheme:
        return None

    return escape_text(value)


class StructuredContentRenderer:

    def __init__(self, resource_resolver=None):
        self.resource_resolver = resource_resolver

    def render(self, definition: Any) -> str:
        if isinstance(definition, str):
            try:
                definition = json.loads(definition)
            except json.JSONDecodeError:
                return f"<span>{escape_text(definition)}</span>"

        if not isinstance(definition, dict):
            return escape_text(definition)

        if definition.get("type") == "structured-content":
            definition = definition.get("content")

        return self._render_node(definition)

    def _resolve_media(self, value, allow_data=False):
        if not isinstance(value, str):
            return None

        parsed = urlparse(value)
        if self.resource_resolver is not None:
            if not parsed.scheme and not value.startswith("/"):
                resolved = self.resource_resolver.resolve_url(value)
                return escape_text(resolved) if resolved else None

        return sanitize_url(value, allow_data=allow_data)

    def _render_node(self, node: Any) -> str:
        if node is None:
            return ""
        if isinstance(node, (str, int, float)):
            return escape_text(node)
        if isinstance(node, list):
            return "".join(self._render_node(child) for child in node)
        if not isinstance(node, dict):
            return ""

        tag = node.get("tag")
        if not isinstance(tag, str):
            return self._render_node(node.get("content"))

        tag = tag.lower()
        if tag in BLOCKED_TAGS:
            return ""
        if tag not in ALLOWED_TAGS:
            return self._render_node(node.get("content"))

        attributes = []

        lang = node.get("lang")
        if isinstance(lang, str) and re.fullmatch(r"[a-zA-Z0-9-]+", lang):
            attributes.append(f'lang="{escape_text(lang)}"')

        style = sanitize_style(node.get("style"))
        if style:
            attributes.append(f'style="{style}"')

        data = node.get("data")
        if isinstance(data, dict):
            data_content = data.get("content")
            if isinstance(data_content, str):
                attributes.append(f'data-content="{escape_text(data_content)}"')

        if tag == "a":
            href = sanitize_url(node.get("href"))
            if href:
                attributes.append(f'href="{href}"')

        if tag == "img":
            # Yomitan structured-content images use "path". Older/imported
            # definitions may use "src", so accept both with path taking
            # precedence and resolve either through the dictionary archive.
            image_path = node.get("path") or node.get("src")
            src = self._resolve_media(image_path, allow_data=True)
            if src:
                attributes.append(f'src="{src}"')

            alt = node.get("alt")
            if isinstance(alt, str):
                attributes.append(f'alt="{escape_text(alt)}"')

            # Keep optional dimensions supported by Yomitan dictionaries.
            units = str(node.get("sizeUnits") or "").lower()
            styles = []
            for key in ("width", "height"):
                dimension = node.get(key)
                if isinstance(dimension, (int, float)) and not isinstance(dimension, bool):
                    if 0 < dimension <= 4096:
                        suffix = "em" if units == "em" else "px"
                        styles.append(f"{key}:{dimension}{suffix}")
            if styles:
                existing_style = style
                extra_style = "; ".join(styles)
                combined = "; ".join(part for part in (existing_style, extra_style) if part)
                # Replace style attribute emitted above with the combined value.
                attributes = [
                    item for item in attributes
                    if not item.startswith('style="')
                ]
                attributes.append(f'style="{escape_text(combined)}"')

            attributes.append('loading="lazy"')

        if tag == "audio":
            attributes.append("controls")
            src = self._resolve_media(node.get("src"))
            if src:
                attributes.append(f'src="{src}"')

        if tag == "source":
            src = self._resolve_media(node.get("src"))
            if src:
                attributes.append(f'src="{src}"')

            media_type = node.get("type")
            if isinstance(media_type, str) and re.fullmatch(r"audio/[a-zA-Z0-9.+-]+", media_type):
                attributes.append(f'type="{escape_text(media_type)}"')

        content = self._render_node(node.get("content"))
        attr_string = " " + " ".join(attributes) if attributes else ""
        if tag in VOID_TAGS:
            return f"<{tag}{attr_string}>"

        return f"<{tag}{attr_string}>{content}</{tag}>"


def render_definition(definition: Any, resource_resolver=None) -> str:
    renderer = StructuredContentRenderer(resource_resolver=resource_resolver)
    return renderer.render(definition)
