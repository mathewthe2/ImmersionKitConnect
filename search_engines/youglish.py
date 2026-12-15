"""YouGlish pronunciation search engine."""
import html
import json


LANGUAGES = [
    "Arabic", "Chinese", "Czech", "Dutch", "English", "French", "German",
    "Greek", "Hebrew", "Hindi", "Indonesian", "Italian", "Japanese",
    "Korean", "Persian", "Polish", "Portuguese", "Romanian", "Russian",
    "Spanish", "Swedish", "Thai", "Turkish", "Ukrainian", "Vietnamese",
    "Sign Languages",
]

ENGINE = {
    "id": "youglish",
    "name": "YouGlish",
    "description": "Find real-world pronunciation examples in YouTube videos.",
    "enabled_by_default": True,
    "settings": [
        {
            "key": "language",
            "label": "Default search language",
            "type": "select",
            "default": "Japanese",
            "options": LANGUAGES,
            "description": "Language passed to the YouGlish widget for each search.",
        },
    ],
}


def render(query, settings):
    """Build an embedded YouGlish widget for the requested word or phrase."""
    query = str(query or "").strip()
    if not query:
        return "<p>Enter a word or phrase to search YouGlish.</p>"

    values = dict(settings or {})
    language = str(values.get("language") or "Japanese")
    if language not in LANGUAGES:
        language = "Japanese"

    widget_query = json.dumps(query, ensure_ascii=True)
    widget_language = json.dumps(language.lower(), ensure_ascii=True)

    return (
        '<div id="youglish-widget" style="width:100%;min-height:420px"></div>'
        '<p style="text-align:center"><a href="https://youglish.com" '
        'target="_blank" rel="noopener">Powered by YouGlish.com</a></p>'
        '<script>'
        '(function () {'
        'var query = ' + widget_query + ';'
        'var language = ' + widget_language + ';'
        'var createWidget = function () {'
        '  if (!window.YG || !window.YG.Widget) return;'
        '  var widget = new YG.Widget("youglish-widget", {'
        '    width: 460, height: 420, components: 9'
        '  });'
        '  widget.fetch(query, language);'
        '};'
        'window.onYouglishAPIReady = createWidget;'
        'var script = document.createElement("script");'
        'script.src = "https://youglish.com/public/emb/widget.js";'
        'script.async = true;'
        'document.head.appendChild(script);'
        '})();'
        '</script>'
    )
