(function () {
    "use strict";

    // The review card's #qa node is populated and replaced dynamically.
    // Listen at document level so the script can load before #qa exists.
    const MAX_SELECTION_LENGTH = 80;

    function getCardElement(node) {
        if (!node) {
            return null;
        }

        const element = node.nodeType === Node.ELEMENT_NODE
            ? node
            : node.parentElement;

        return element && element.closest
            ? element.closest("#qa")
            : null;
    }

    function isIgnoredTarget(target) {
        return !!(
            target &&
            target.closest &&
            target.closest("a, button, input, textarea, select, audio, video")
        );
    }

    function onMouseUp(event) {
        if (event.button !== 0 || isIgnoredTarget(event.target)) {
            return;
        }

        window.setTimeout(function () {
            const selection = window.getSelection();
            if (!selection || !selection.rangeCount) {
                return;
            }

            const range = selection.getRangeAt(0);
            const card = getCardElement(range.commonAncestorContainer);

            if (!card) {
                return;
            }

            const word = String(selection.toString() || "")
                .replace(/\\s+/g, " ")
                .trim()
                .slice(0, MAX_SELECTION_LENGTH);

            if (!word) {
                return;
            }

            const rect = range.getBoundingClientRect();
            if (!rect || (!rect.width && !rect.height)) {
                return;
            }

            if (typeof pycmd === "function") {
                pycmd(
                    "immersionkitconnect:lookup:"
                    + encodeURIComponent(word)
                    + ":"
                    + Math.round(rect.left)
                    + ":"
                    + Math.round(rect.bottom)
                );
            }
        }, 0);
    }

    // Idempotent even if Anki initializes the reviewer WebView more than once.
    if (!window.__immersionKitConnectSelectionInstalled) {
        window.__immersionKitConnectSelectionInstalled = true;
        document.addEventListener("mouseup", onMouseUp, true);
    }
})();
