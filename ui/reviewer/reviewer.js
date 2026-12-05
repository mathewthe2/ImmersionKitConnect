(function () {
    "use strict";

    // Anki resets card content between question/answer renders. Reinstall
    // the listener idempotently, and scope lookups to the current card (#qa).
    const qa = document.getElementById("qa");
    if (!qa || qa.__ikSelectionLookupInstalled) {
        return;
    }
    qa.__ikSelectionLookupInstalled = true;

    const MAX_SELECTION_LENGTH = 80;
    const MIN_WORD_LENGTH = 1;

    function isInsideCard(node) {
        if (!node) {
            return false;
        }
        const element = node.nodeType === Node.ELEMENT_NODE
            ? node
            : node.parentElement;
        return !!element && qa.contains(element);
    }

    function isIgnoredTarget(target) {
        return !!(
            target &&
            target.closest &&
            target.closest("a, button, input, textarea, select, audio, video")
        );
    }

    function selectionRect(selection) {
        try {
            const range = selection.getRangeAt(0);
            const rect = range.getBoundingClientRect();
            if (!rect || (!rect.width && !rect.height)) {
                return null;
            }
            return {
                x: Math.round(rect.left),
                y: Math.round(rect.bottom)
            };
        } catch (_) {
            return null;
        }
    }

    function normalizeSelection(text) {
        return String(text || "")
            .replace(/\s+/g, " ")
            .trim()
            .slice(0, MAX_SELECTION_LENGTH);
    }

    function onMouseUp(event) {
        if (event.button !== 0 || isIgnoredTarget(event.target)) {
            return;
        }

        // Wait a tick for the browser selection to settle after mouseup.
        window.setTimeout(function () {
            const selection = window.getSelection();
            if (!selection || !selection.rangeCount) {
                return;
            }

            const range = selection.getRangeAt(0);
            if (!isInsideCard(range.commonAncestorContainer)) {
                return;
            }

            const word = normalizeSelection(selection.toString());
            if (!word || word.length < MIN_WORD_LENGTH) {
                return;
            }

            const rect = selectionRect(selection);
            if (!rect) {
                return;
            }

            // pycmd messages are handled by the Python add-on hook.
            if (typeof pycmd === "function") {
                pycmd(
                    "immersionkitconnect:lookup:"
                    + encodeURIComponent(word)
                    + ":"
                    + rect.x
                    + ":"
                    + rect.y
                );
            }
        }, 0);
    }

    qa.addEventListener("mouseup", onMouseUp, true);

    // Clear the old handler marker when the reviewer card node is replaced.
    // This is deliberately local to the card; no global document handlers.
})();