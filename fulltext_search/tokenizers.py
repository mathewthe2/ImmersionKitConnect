"""Language-specific tokenization adapters for the full-text index.

Japanese uses the managed MeCab UniDic executable from plugins.mecab_runtime.
Korean starts with whitespace tokenization; other languages can register their
own adapter without changing the storage layer.
"""
import re


class TokenizerUnavailable(RuntimeError):
    pass


class WhitespaceTokenizer:
    def tokenize(self, text):
        return re.findall(r"[^\W_]+", str(text or "").casefold(), re.UNICODE)


class MecabTokenizer:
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
            process.stdin.write((value + "\n").encode("utf-8"))
            process.stdin.flush()
            output = process.stdout.readline().decode("utf-8").strip()
        except (OSError, AttributeError) as error:
            controller.close()
            raise TokenizerUnavailable("Could not communicate with the MeCab plugin.") from error
        if not output:
            raise TokenizerUnavailable("MeCab returned no tokens. Check that MeCab UniDic is installed and enabled.")
        # mecab_runtime emits each node as surface[reading], separated by spaces.
        return [match.group(1) for match in re.finditer(r"([^\s\[]+)\[[^\]]*\]", output)]

    def close(self):
        if self._controller is not None:
            self._controller.close()
            self._controller = None


class TokenizerRegistry:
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
            self._adapters[code] = MecabTokenizer() if code == "ja" else WhitespaceTokenizer()
        return self._adapters[code]

    def tokenize(self, language, text):
        return self.get(language).tokenize(text)

    def close(self):
        for adapter in self._adapters.values():
            close = getattr(adapter, "close", None)
            if callable(close):
                close()
