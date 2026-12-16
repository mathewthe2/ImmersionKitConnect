"""Offline Kanji Map frontend, installed separately as a managed package."""

ENGINE = {
    "id": "kanji-map",
    "name": "Kanji Map",
    "description": "Offline kanji details, radical, examples, and interactive graph.",
    "enabled_by_default": True,
    "settings": [
        {
            "key": "graph_style",
            "label": "Graph visualization",
            "type": "select",
            "options": ["2D", "3D"],
            "default": "3D",
            "description": "Choose the graph renderer used by the popup.",
        },
        {
            "key": "arrow_particles",
            "label": "Show arrow particles",
            "type": "checkbox",
            "default": True,
            "description": "Show animated particles along graph connections.",
        },
    ],
}


_http_server = None
_http_server_thread = None
_http_server_root = None


def _serve_package(root):
    """Serve the static export over loopback so Qt WebEngine can load its assets.

    Next.js static exports use root-relative /_next URLs. Those do not resolve
    correctly from file:// URLs, and Qt WebEngine restricts nested local files.
    A loopback HTTP origin preserves the site's normal URL and routing behavior.
    """
    global _http_server, _http_server_thread, _http_server_root

    root = root.resolve()
    if _http_server is not None and _http_server_root == root:
        return _http_server.server_address[1]

    from functools import partial
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread

    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, _format, *_args):
            pass

    handler = partial(QuietHandler, directory=str(root))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.daemon_threads = True
    thread = Thread(
        target=server.serve_forever,
        name="ImmersionKitConnect-KanjiMap",
        daemon=True,
    )
    thread.start()

    # Keep the server alive for the lifetime of the add-on module. Close an
    # older server only after the replacement is accepting requests.
    previous = _http_server
    _http_server = server
    _http_server_thread = thread
    _http_server_root = root
    if previous is not None:
        previous.shutdown()
        previous.server_close()

    return server.server_address[1]


def render(query, settings):
    """Return the four-view shell around the locally installed static app."""
    import html
    from urllib.parse import quote
    from pathlib import Path
    from aqt import mw
    import json

    root = (
        Path(mw.pm.profileFolder())
        / "immersionkitconnect"
        / "plugins"
        / "kanji-map"
    )
    try:
        state = json.loads((root / "install.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "<p>Kanji Map is not installed. Install it from Search Engines settings.</p>"
    if not state.get("enabled", True):
        return "<p>Kanji Map is disabled. Enable it in Search Engines settings.</p>"
    if not (root / "index.html").is_file():
        return "<p>Kanji Map package is incomplete. Reinstall it from Plugins settings.</p>"

    kanji = str(query or "").strip()
    if not kanji:
        return "<p>Select a kanji to open Kanji Map.</p>"
    route = root / kanji / "index.html"
    if not route.is_file():
        return "<p>Kanji Map has no offline page for <strong>{}</strong>.</p>".format(
            html.escape(kanji, quote=True)
        )

    values = settings or {}
    graph_style = str(values.get("graph_style", "3D")).upper()
    if graph_style not in ("2D", "3D"):
        graph_style = "3D"
    particles = "1" if values.get("arrow_particles", True) else "0"

    try:
        port = _serve_package(root)
    except OSError as error:
        return "<p>Could not start the local Kanji Map server: {}</p>".format(
            html.escape(str(error))
        )

    src = "http://127.0.0.1:{}/{}/?ik_embed=1&tab=kanji&graph_style={}&arrow_particles={}".format(
        port, quote(kanji, safe=""), graph_style.lower(), particles
    )
    escaped_src = html.escape(src, quote=True)
    return (
        "<div class='ik-kanji-map'>"
        "<nav style='display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px'>"
        "<button data-tab='kanji'>Kanji</button>"
        "<button data-tab='radical'>Radical</button>"
        "<button data-tab='examples'>Examples</button>"
        "<button data-tab='graph'>Graph</button>"
        "</nav>"
        "<iframe id='ik-kanji-map-frame' title='Kanji Map' src='{}' "
        "style='display:block;width:100%;height:700px;border:0'></iframe>"
        "</div>"
        "<script>(function(){{const frame=document.getElementById('ik-kanji-map-frame');"
        "document.querySelectorAll('.ik-kanji-map [data-tab]').forEach(button=>{{"
        "button.addEventListener('click',()=>{{const url=new URL(frame.src);"
        "url.searchParams.set('tab',button.dataset.tab);frame.src=url.href;"
        "}});}});}})();</script>"
    ).format(escaped_src)
