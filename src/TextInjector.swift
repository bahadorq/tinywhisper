import Cocoa
import Carbon.HIToolbox

/// Injects transcribed text into the currently focused application by temporarily
/// placing it on the clipboard, sending Cmd+V, and restoring the previous clipboard.
final class TextInjector {
    private struct SavedItem {
        let entries: [(NSPasteboard.PasteboardType, Data)]
    }

    /// Returns true if Cmd+V was posted, false if left on clipboard (Accessibility missing).
    @discardableResult
    static func insertText(_ text: String) -> Bool {
        let pasteboard = NSPasteboard.general
        let savedItems = snapshotPasteboard(pasteboard)

        pasteboard.clearContents()
        pasteboard.setString(text, forType: .string)
        let injectedChangeCount = pasteboard.changeCount

        guard F5KeyListener.hasAccessibilityPermission(prompt: false) else {
            return false
        }

        // Brief pause so the target app observes the updated pasteboard.
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.03) {
            postCommandV()
            // Restore original clipboard once the paste has settled, unless user copied something new.
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) {
                guard pasteboard.changeCount == injectedChangeCount else { return }
                restorePasteboard(pasteboard, items: savedItems)
            }
        }
        return true
    }

    private static func postCommandV() {
        let source = CGEventSource(stateID: .hidSystemState)
        let keyV = CGKeyCode(kVK_ANSI_V)
        guard let keyDown = CGEvent(keyboardEventSource: source, virtualKey: keyV, keyDown: true),
              let keyUp = CGEvent(keyboardEventSource: source, virtualKey: keyV, keyDown: false) else {
            return
        }
        keyDown.flags = .maskCommand
        keyUp.flags = .maskCommand
        keyDown.post(tap: .cgAnnotatedSessionEventTap)
        keyUp.post(tap: .cgAnnotatedSessionEventTap)
    }

    private static func snapshotPasteboard(_ pasteboard: NSPasteboard) -> [SavedItem] {
        guard let items = pasteboard.pasteboardItems else { return [] }
        return items.map { item in
            let entries: [(NSPasteboard.PasteboardType, Data)] = item.types.compactMap { type in
                guard let data = item.data(forType: type), data.count < 16 * 1024 * 1024 else {
                    return nil
                }
                return (type, data)
            }
            return SavedItem(entries: entries)
        }
    }

    private static func restorePasteboard(_ pasteboard: NSPasteboard, items: [SavedItem]) {
        pasteboard.clearContents()
        guard !items.isEmpty else { return }
        let pbItems: [NSPasteboardItem] = items.compactMap { saved in
            guard !saved.entries.isEmpty else { return nil }
            let item = NSPasteboardItem()
            for (type, data) in saved.entries {
                item.setData(data, forType: type)
            }
            return item
        }
        if !pbItems.isEmpty {
            pasteboard.writeObjects(pbItems)
        }
    }
}
