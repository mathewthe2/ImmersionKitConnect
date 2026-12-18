"""Language-specific tokenization adapters for the full-text index.

The index stores pre-tokenized text and uses SQLite's unicode61 tokenizer as
its portable fallback. Language adapters can be added without changing schema.
"""
import re


class TokenizerUnavailable(RuntimeError):
    pass


class WhitespaceTokenizer:
    """Simple tokenizer used for Korean prototype data and fallback languages."""

    def tokenize(self, text):
        return [token for token in re.findall(r"[^\\W_]+", str(text or "").casefold(), re.UNICODE) if token]


class MecabTokenizer:
    """Tokenize Japanese text through the add-on's managed MeCab plugin API."""

    def __init__(self, controller_factory=None):
        self._controller_factory = controller_factory
        self._controller = None

    def _get_controller(self):
        if self._controller is None:
            if self._controller_factory is None:
                try:
                    from ..plugins.mecab_runtime import get_mecab_controller
                except ImportError:
                    from plugins.mecab_runtime import get_mecab_controller
                factory = get_mecab_controller
            else:
                factory = self._controller_factory
            controller = factory()
            # ensureOpen() calls setup(), which verifies install + enabled state.
            controller.ensureOpen()
            self._controller = controller
        return self._controller

    def tokenize(self, text):
        value = str(text or "").strip()
        if not value:
            return []
        controller = self._get_controller()
        process = controller.ensureOpen()
        if process.poll() is not None:
            controller.close()
            process = controller.ensureOpen()
        try:
            process.stdin.write((value + "\\n").encode("utf-8"))
            process.stdin.flush()
            output = process.stdout.readline().decode("utf-8").strip()
        except (OSError, AttributeError) as error:
            controller.close()
            raise TokenizerUnavailable("Could not communicate with the MeCab plugin.") from error
        if not output:
            raise TokenizerUnavailable("MeCab returned no tokens. Check the managed MeCab plugin installation.")
        # mecab_runtime emits each token as surface[feature10], followed by a newline.
        return [match.group(1) for match in re.finditer(r"([^\\s\\[]+)\\[[^\\]]*\\]", output) if match.group(1)]

    def close(self):
        if self._controller is not None:
            self._controller.close()
            self._controller = None


class TokenizerRegistry:
    """Resolve language adapters. Extend this map when adding languages."""

    def __init__(self, adapters=None):
        self._adapters = dict(adapters or {})
        self._adapters.setdefault("ko", WhitespaceTokenizer())

    def register(self, language, adapter):
        code = str(language or "").strip().lower()
        if not code or not hasattr(adapter, "tokenize"):
            raise ValueError("A language code and tokenizer adapter are required.")
        self._adapters[code] = adapter

    def get(self, language):
        code = str(language or "").strip().lower()
        if code not in self._adapters:
            if code == "ja":
                self._adapters[code] = MecabTokenizer()
            else:
                self._adapters[code] = WhitespaceTokenizer()
        return self._adapters[code]

    def tokenize(self, language, text):
        return self.get(language).tokenize(text)

    def close(self):
        for adapter in self._adapters.values():
            close = getattr(adapter, "close", None)
            if callable(close):
                close()
