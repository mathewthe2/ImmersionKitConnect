import json
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class _AddonManager:
    def __init__(self):
        self.config = {"profiles": {"Default": {}}, "active_profile": "Default"}
    def getConfig(self, _name):
        return self.config
    def writeConfig(self, _name, value):
        self.config = value


class SearchEnginesTest(unittest.TestCase):
    def setUp(self):
        aqt = types.ModuleType("aqt")
        self.profile_dir = tempfile.TemporaryDirectory()
        aqt.mw = types.SimpleNamespace(
            addonManager=_AddonManager(),
            pm=types.SimpleNamespace(profileFolder=lambda: self.profile_dir.name),
        )
        self.previous_aqt = sys.modules.get("aqt")
        sys.modules["aqt"] = aqt

        profiles_path = PROJECT_ROOT / "ui" / "settings" / "profiles.py"
        spec = importlib.util.spec_from_file_location("engine_profiles_test", profiles_path)
        self.profiles = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.profiles)
        sys.modules["ui.settings.profiles"] = self.profiles

        base_path = PROJECT_ROOT / "engines" / "base.py"
        spec = importlib.util.spec_from_file_location("engine_base_test", base_path)
        self.base = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.base)

    def tearDown(self):
        self.profile_dir.cleanup()
        if self.previous_aqt is None:
            sys.modules.pop("aqt", None)
        else:
            sys.modules["aqt"] = self.previous_aqt
        sys.modules.pop("ui.settings.profiles", None)

    def _load_module(self, path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_youglish_engine_uses_selected_default_language(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "youglish.py",
            "youglish_engine_test",
        )
        engine = self.base.validate_engine_module(module)
        self.assertEqual(engine.id, "youglish")
        self.assertEqual(engine.defaults()["language"], "Japanese")
        self.assertIn("English", engine.settings[0].options)
        rendered = module.render("言葉", {"language": "Korean"})
        self.assertIn('var query = "\\u8a00\\u8449";', rendered)
        self.assertIn('var language = "korean";', rendered)
        self.assertIn("widget.fetch(query, language)", rendered)
        self.assertIn("Powered by YouGlish.com", rendered)

    def test_youglish_language_falls_back_to_default_for_invalid_value(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "youglish.py",
            "youglish_invalid_language_test",
        )
        rendered = module.render("hello", {"language": "Not a language"})
        self.assertIn('var language = "japanese";', rendered)

    def test_engine_settings_are_saved_per_profile_and_engine(self):
        self.profiles.set_setting(
            "search_engine_settings",
            {"youglish": {"language": "Korean"}},
        )
        self.profiles.create_profile("Work")
        self.profiles.set_setting(
            "search_engine_settings",
            {"youglish": {"language": "English"}},
        )
        self.profiles.set_active_profile("Default")
        settings = self.profiles.get_setting("search_engine_settings")
        self.assertEqual(settings["youglish"]["language"], "Korean")
        self.profiles.set_active_profile("Work")
        settings = self.profiles.get_setting("search_engine_settings")
        self.assertEqual(settings["youglish"]["language"], "English")

    def test_select_settings_require_valid_options_and_default(self):
        valid = types.SimpleNamespace(
            ENGINE={
                "id": "select-test", "name": "Select", "description": "Select",
                "settings": [{
                    "key": "language", "type": "select", "default": "Japanese",
                    "options": ["Japanese", "English"],
                }],
            },
            render=lambda query, settings: query,
        )
        engine = self.base.validate_engine_module(valid)
        self.assertEqual(engine.settings[0].options, ["Japanese", "English"])
        invalid = types.SimpleNamespace(
            ENGINE={
                "id": "invalid-select", "name": "Invalid", "description": "Invalid",
                "settings": [{
                    "key": "language", "type": "select", "default": "French",
                    "options": ["Japanese", "English"],
                }],
            },
            render=lambda query, settings: query,
        )
        with self.assertRaises(ValueError):
            self.base.validate_engine_module(invalid)


    def test_nadeshiko_engine_uses_bearer_search_api_and_renders_media(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "nadeshiko.py",
            "nadeshiko_engine_test",
        )
        engine = self.base.validate_engine_module(module)
        self.assertEqual(engine.id, "nadeshiko")
        self.assertEqual(engine.defaults()["limit"], 10)
        self.assertEqual(engine.defaults()["api_key"], "")
        self.assertEqual(engine.settings[0].kind, "password")

        requests = []

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, *_args):
                return json.dumps({
                    "segments": [{
                        "mediaPublicId": "steins-gate",
                        "episode": 1,
                        "startTimeMs": 62340,
                        "textJa": {"content": "彼女に会いたい"},
                        "textEn": {"content": "I want to see her"},
                        "urls": {
                            "imageUrl": "https://cdn.example.com/scene.webp",
                            "audioUrl": "https://cdn.example.com/audio.mp3",
                            "videoUrl": "https://cdn.example.com/video.mp4",
                        },
                    }],
                    "pagination": {
                        "estimatedTotalHits": 12,
                        "estimatedTotalHitsRelation": "EXACT",
                        "hasMore": True,
                        "cursor": "next",
                    },
                }, ensure_ascii=False).encode("utf-8")

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            return Response()

        module.urlopen = fake_urlopen
        rendered = module.render("彼女", {"api_key": "nade_test", "limit": 7})
        self.assertIn("彼女に会いたい", rendered)
        self.assertIn("I want to see her", rendered)
        self.assertIn("scene.webp", rendered)
        self.assertIn("audio.mp3", rendered)
        self.assertIn("<audio controls", rendered)
        self.assertIn("video.mp4", rendered)
        self.assertEqual(requests[0][1], 15)
        self.assertEqual(requests[0][0].get_header("Authorization"), "Bearer nade_test")
        payload = json.loads(requests[0][0].data.decode("utf-8"))
        self.assertEqual(payload["query"]["search"], "彼女")
        self.assertEqual(payload["take"], 7)
        self.assertEqual(payload["include"], ["media"])

    def test_nadeshiko_engine_escapes_text_and_rejects_unsafe_media_urls(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "nadeshiko.py",
            "nadeshiko_escape_test",
        )
        rendered = module._render_segment({
            "textJa": {"content": "<script>alert(1)</script>"},
            "textEn": {"content": "<img src=x onerror=alert(1)>"},
            "urls": {
                "imageUrl": "javascript:alert(1)",
                "audioUrl": "data:text/html,evil",
            },
        })
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("<img", rendered)
        self.assertNotIn("javascript:", rendered)
        self.assertNotIn("data:text/html", rendered)
        self.assertNotIn("<audio controls", rendered)

    def test_nadeshiko_engine_searches_without_api_key(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "nadeshiko.py",
            "nadeshiko_anonymous_test",
        )
        requests = []

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, *_args):
                return json.dumps({
                    "segments": [{
                        "textJa": {"content": "東へ行く"},
                        "textEn": {"content": "Go east"},
                        "urls": {
                            "imageUrl": "https://cdn.example.com/east.webp",
                            "audioUrl": "https://cdn.example.com/east.mp3",
                        },
                    }],
                    "pagination": {"estimatedTotalHits": 1, "hasMore": False},
                }, ensure_ascii=False).encode("utf-8")

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            return Response()

        module.urlopen = fake_urlopen
        rendered = module.render("東", {})
        self.assertIn("東へ行く", rendered)
        self.assertIn("east.webp", rendered)
        self.assertIn("east.mp3", rendered)
        self.assertIn("<audio controls", rendered)
        self.assertEqual(requests[0][0].full_url, module.PUBLIC_SEARCH_URL)
        self.assertIsNone(requests[0][0].get_header("Authorization"))
        payload = json.loads(requests[0][0].data.decode("utf-8"))
        self.assertEqual(payload["query"]["search"], "東")
        self.assertEqual(payload["include"], ["media"])

    def test_nadeshiko_api_key_uses_authenticated_public_api(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "nadeshiko.py",
            "nadeshiko_api_key_test",
        )
        requests = []

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self, *_args):
                return json.dumps({"segments": [], "pagination": {}}).encode("utf-8")

        def fake_urlopen(request, timeout):
            requests.append(request)
            return Response()

        module.urlopen = fake_urlopen
        module.render("東", {"api_key": "nade_test"})
        self.assertEqual(requests[0].full_url, module.API_URL)
        self.assertEqual(requests[0].get_header("Authorization"), "Bearer nade_test")


    def test_massif_engine_uses_documented_json_endpoint(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "massif.py",
            "massif_engine_test",
        )
        engine = self.base.validate_engine_module(module)
        self.assertEqual(engine.id, "massif")
        self.assertEqual(engine.defaults()["limit"], 10)

        requests = []

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                payload = {
                    "results": [{
                        "text": "猫は寝る",
                        "highlighted_html": "<mark>猫</mark>は寝る",
                        "tokens": [[{"t": "猫", "b": 0, "e": 1}]],
                    }]
                }
                return json.dumps(payload, ensure_ascii=False).encode("utf-8")

        def fake_urlopen(request, timeout):
            requests.append((request, timeout))
            return Response()

        import json
        module.urlopen = fake_urlopen
        rendered = module.render("猫", {"limit": 10})
        self.assertIn("猫は寝る", rendered)
        self.assertNotIn("tokens", rendered)
        self.assertIn("fmt=json", requests[0][0].full_url)
        self.assertNotIn("toks=", requests[0][0].full_url)
        self.assertEqual(requests[0][1], 15)

    def test_massif_engine_escapes_untrusted_response_text(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "massif.py",
            "massif_escape_test",
        )

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return b'{"results":[{"text":"<script>alert(1)</script>"}]}'

        module.urlopen = lambda *_args, **_kwargs: Response()
        rendered = module.render("test", {})
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)


    def test_massif_highlights_query_and_displays_source(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "massif.py",
            "massif_highlight_source_test",
        )
        payload = {
            "hits": 42,
            "hits_limited": False,
            "results": [{
                "text": "猫は寝る",
                "highlighted_html": "<em>猫</em>は寝る",
                "sample_source": {
                    "title": "Example Book",
                    "publish_date": "2024",
                    "url": "https://example.com/book",
                },
                "source_count": 3,
            }],
        }

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return json.dumps(payload, ensure_ascii=False).encode("utf-8")

        module.urlopen = lambda *_args, **_kwargs: Response()
        rendered = module.render("猫", {"limit": 10})
        self.assertIn("<mark ", rendered)
        self.assertIn(">猫</mark>は寝る", rendered)
        self.assertIn("Example Book", rendered)
        self.assertIn("https://example.com/book", rendered)
        self.assertIn("2024", rendered)
        self.assertIn("3 occurrences", rendered)

    def test_massif_pagination_requests_more_and_shows_button(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "massif.py",
            "massif_pagination_test",
        )
        requests = []
        payload = {
            "hits": 25,
            "hits_limited": False,
            "results": [{
                "text": "猫は寝る",
                "highlighted_html": "<em>猫</em>は寝る",
                "sample_source": {"title": "Example"},
            }],
        }

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return json.dumps(payload, ensure_ascii=False).encode("utf-8")

        def fake_urlopen(request, timeout):
            requests.append(request.full_url)
            return Response()

        module.urlopen = fake_urlopen
        rendered = module.render("猫", {"limit": 1}, max_results=1)
        self.assertIn("data-massif-more='1'", rendered)
        self.assertNotIn("Show more", rendered)
        self.assertIn("maxres=1", requests[0])


    def test_massif_offset_renders_only_new_results_without_header(self):
        module = self._load_module(
            PROJECT_ROOT / "search_engines" / "massif.py",
            "massif_offset_test",
        )
        payload = {
            "hits": 2,
            "hits_limited": False,
            "results": [
                {"text": "猫は寝る", "highlighted_html": "<em>猫</em>は寝る"},
                {"text": "猫がいる", "highlighted_html": "<em>猫</em>がいる"},
            ],
        }

        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *_args):
                return False
            def read(self):
                return json.dumps(payload, ensure_ascii=False).encode("utf-8")

        module.urlopen = lambda *_args, **_kwargs: Response()
        rendered = module.render("猫", {"limit": 1}, max_results=2, offset=1)
        self.assertIn(">猫</mark>がいる", rendered)
        self.assertNotIn(">猫</mark>は寝る", rendered)
        self.assertNotIn("matching sentences", rendered)


class EngineSettingsLabelSourceTest(unittest.TestCase):
    def test_engine_name_uses_fixed_height_plain_text_label(self):
        source = (PROJECT_ROOT / "ui" / "settings" / "engines.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("name = QLabel(entry)", source)
        self.assertIn("name.setTextFormat(Qt.TextFormat.PlainText)", source)
        self.assertIn("name.setWordWrap(False)", source)
        self.assertIn("name.setMinimumHeight(26)", source)
        self.assertIn("name.setMaximumHeight(26)", source)
        self.assertIn("QSizePolicy.Policy.Fixed", source)
        self.assertIn('name.setStyleSheet("font-size: 14px; font-weight: 600;")', source)
        self.assertNotIn('QLabel("<b>{}</b>".format(engine.name)', source)

    def test_refresh_hides_and_detaches_old_rows_before_deferred_delete(self):
        source = (PROJECT_ROOT / "ui" / "settings" / "engines.py").read_text(
            encoding="utf-8"
        )
        self.assertIn("widget.hide()", source)
        self.assertIn("widget.setParent(None)", source)
        self.assertIn("widget.deleteLater()", source)

    def test_settings_dialog_does_not_refresh_engines_tab_twice(self):
        source = (PROJECT_ROOT / "ui" / "settings" / "dialog.py").read_text(
            encoding="utf-8"
        )
        init_body = source.split("    def _refresh_profiles", 1)[0]
        self.assertIn("self.engines_tab = EnginesTab(self)", init_body)
        self.assertNotIn("self.engines_tab.refresh()", init_body)


if __name__ == "__main__":
    unittest.main()
