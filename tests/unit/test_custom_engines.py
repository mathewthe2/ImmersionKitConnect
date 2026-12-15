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


class CustomEnginesTest(unittest.TestCase):
    def setUp(self):
        aqt = types.ModuleType("aqt")
        aqt.mw = types.SimpleNamespace(
            addonManager=_AddonManager(),
            pm=types.SimpleNamespace(profileFolder=lambda: self.profile_dir),
        )
        self.profile_dir = tempfile.TemporaryDirectory()
        self.previous_aqt = sys.modules.get("aqt")
        sys.modules["aqt"] = aqt

        profiles_path = PROJECT_ROOT / "ui" / "settings" / "profiles.py"
        spec = importlib.util.spec_from_file_location("engine_profiles_test", profiles_path)
        self.profiles = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.profiles)
        sys.modules["ui.settings.profiles"] = self.profiles

        # Load engine modules without importing the Anki UI.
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

    def test_bundled_immersion_kit_engine_has_optional_api_key(self):
        module = self._load_module(
            PROJECT_ROOT / "custom_engines" / "immersion_kit.py",
            "immersion_kit_engine_test",
        )
        engine = self.base.validate_engine_module(module)
        self.assertEqual(engine.id, "immersion-kit")
        self.assertEqual(engine.defaults()["api_key"], "")
        self.assertEqual(engine.defaults()["limit"], 10)

    def test_immersion_kit_does_not_guess_legacy_media_filenames(self):
        module = self._load_module(
            PROJECT_ROOT / "custom_engines" / "immersion_kit.py",
            "immersion_kit_media_test",
        )
        # The active Rust API is responsible for resolving filenames into
        # complete object-storage URLs when show_url_in_media=true. The addon
        # must not recreate paths using stale FastAPI metadata conventions.
        image, sound = module._media_fields({
            "title": "howl_s_moving_castle",
            "image": "frame 01.jpg",
            "sound": "sentence.mp3",
        })
        self.assertEqual(image, "")
        self.assertEqual(sound, "")

    def test_immersion_kit_renders_api_image_and_audio_urls(self):
        from unittest.mock import patch
        import io
        import json

        module = self._load_module(
            PROJECT_ROOT / "custom_engines" / "immersion_kit.py",
            "immersion_kit_render_media_test",
        )
        image_url = "https://immersionkit.s3.bhs.io.cloud.ovh.net/media/anime/Kill%20la%20Kill/media/A_Kill_la_Kill_23_0.04.41.135.jpg"
        sound_url = "https://immersionkit.s3.bhs.io.cloud.ovh.net/media/anime/Kill%20la%20Kill/media/A_Kill_la_Kill_23_0.04.38.778-0.04.43.491.mp3"
        payload = {
            "category_count": {"anime": 1},
            "examples": [{
                "id": "anime_kill_la_kill_000005984",
                "image": image_url,
                "sound": sound_url,
                "sentence": "17歳の乙女の言葉遣いではないな",
                "title": "kill_la_kill",
                "translation": "That is not how a seventeen-year-old girl should be talking.",
            }],
        }
        response = io.BytesIO(json.dumps(payload).encode("utf-8"))
        with patch.object(module, "urlopen", return_value=response):
            rendered = module.render("言葉", {"limit": 10})

        self.assertIn(image_url, rendered)
        self.assertIn('<img class="ik-media-image"', rendered)
        self.assertIn(sound_url, rendered)
        self.assertIn('<audio class="ik-media-audio" controls', rendered)
        self.assertNotIn("HARDCODED MEDIA TEST", rendered)

    def test_immersion_kit_preserves_absolute_media_urls(self):
        module = self._load_module(
            PROJECT_ROOT / "custom_engines" / "immersion_kit.py",
            "immersion_kit_absolute_media_test",
        )
        image, sound = module._media_fields({
            "title": "howl_s_moving_castle",
            "image": "https://cdn.example/image.jpg",
            "sound": "https://cdn.example/audio.mp3",
        })
        self.assertEqual(image, "https://cdn.example/image.jpg")
        self.assertEqual(sound, "https://cdn.example/audio.mp3")

    def test_engine_contract_rejects_duplicate_setting_keys(self):
        module = types.SimpleNamespace(
            ENGINE={
                "id": "test-engine", "name": "Test", "description": "Test engine",
                "settings": [
                    {"key": "token", "type": "password"},
                    {"key": "token", "type": "text"},
                ],
            },
            render=lambda query, settings: query,
        )
        with self.assertRaises(ValueError):
            self.base.validate_engine_module(module)

    def test_engine_contract_requires_render_function(self):
        module = types.SimpleNamespace(
            ENGINE={"id": "test-engine", "name": "Test", "description": "Test engine"}
        )
        with self.assertRaises(ValueError):
            self.base.validate_engine_module(module)

    def test_engine_settings_are_saved_per_profile_and_engine(self):
        engines_path = PROJECT_ROOT / "ui" / "settings" / "engines.py"
        source = engines_path.read_text(encoding="utf-8")
        # Exercise settings persistence via the same profile helper API. The
        # GUI module is intentionally not imported because it requires Qt.
        self.profiles.set_setting(
            "custom_engine_settings",
            {"immersion-kit": {"api_key": "secret", "limit": 7}},
        )
        self.profiles.create_profile("Work")
        self.profiles.set_setting(
            "custom_engine_settings",
            {"immersion-kit": {"api_key": "", "limit": 3}},
        )
        self.profiles.set_active_profile("Default")
        settings = self.profiles.get_setting("custom_engine_settings")
        self.assertEqual(settings["immersion-kit"]["api_key"], "secret")
        self.assertEqual(settings["immersion-kit"]["limit"], 7)
        self.assertIn("get_engine_settings", source)


if __name__ == "__main__":
    unittest.main()
