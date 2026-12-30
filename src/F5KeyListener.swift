import Cocoa
import Carbon.HIToolbox
import IOKit.hid

enum TriggerKeyMode: String, CaseIterable {
    case f5Dictation = "f5"
    case rightOption = "right_option"
    case optionSpace = "option_space"

    var label: String {
        switch self {
        case .f5Dictation: return "F5 / Dictation (Tap or Hold)"
        case .rightOption: return "Right Option ⌥ (Tap or Hold)"
        case .optionSpace: return "Option + Space (Tap or Hold)"
        }
    }
}

/// Captures global hold-to-talk trigger events.
/// For F5 / Dictation on Apple Silicon MacBooks, listens via:
///  1. IOHIDManager (Consumer Page 0x0C, Usage 0x00CF = Voice Command / Dictation)
///  2. CGEventTap (kVK_F5 = 96, Dictation keycode 176, and kVK_F18 = 79 when F5 is remapped via hidutil
///     to prevent Siri/Dictation from popping up).
final class F5KeyListener {
    static let f5RemapPlistURL = FileManager.default.homeDirectoryForCurrentUser
        .appendingPathComponent("Library/LaunchAgents/com.tinywhisper.app.f5map.plist")

    var mode: TriggerKeyMode {
        didSet {
            if isPressed {
                isPressed = false
            }
        }
    }

    var onPress: (() -> Void)?
    var onRelease: (() -> Void)?

    private var hidManager: IOHIDManager?
    private var eventTap: CFMachPort?
    private var runLoopSource: CFRunLoopSource?
    private var isPressed = false
    private(set) var hasHIDAccess = false
    private(set) var hasEventTapAccess = false

    init(mode: TriggerKeyMode = .f5Dictation) {
        self.mode = mode
    }

    deinit {
        stop()
    }

    static func log(_ line: String) {
        let logURL = FileManager.default.homeDirectoryForCurrentUser
            .appendingPathComponent("Library/Logs/TinyWhisper.log")
        let entry = "[\(ISO8601DateFormatter().string(from: Date()))] [keys] \(line)\n"
        if let data = entry.data(using: .utf8) {
            if FileManager.default.fileExists(atPath: logURL.path),
               let handle = try? FileHandle(forWritingTo: logURL) {
                handle.seekToEndOfFile()
                handle.write(data)
                try? handle.close()
            } else {
                try? data.write(to: logURL)
            }
        }
    }

    static func hasAccessibilityPermission(prompt: Bool = false) -> Bool {
        let options = [kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: prompt] as CFDictionary
        return AXIsProcessTrustedWithOptions(options)
    }

    /// Checks whether hidutil currently maps F5/Dictation (0xC000000CF) -> F18 (0x70000006D).
    static func isF5RemappedToF18() -> Bool {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/hidutil")
        p.arguments = ["property", "--get", "UserKeyMapping"]
        let pipe = Pipe()
        p.standardOutput = pipe
        p.standardError = Pipe()
        do {
            try p.run()
            p.waitUntilExit()
            let data = pipe.fileHandleForReading.readDataToEndOfFile()
            let out = String(data: data, encoding: .utf8) ?? ""
            // hidutil prints decimal or hex depending on macOS version
            return out.contains("51539607759") || out.lowercased().contains("c000000cf")
        } catch {
            return false
        }
    }

    /// Remaps MacBook F5 Dictation/Siri key (0xC000000CF) to F18 (0x70000006D) via hidutil
    /// so holding F5 never triggers Siri or Apple Dictation. Also writes/removes a LaunchAgent
    /// so the mapping persists across logins.
    @discardableResult
    static func setF5RemapEnabled(_ enabled: Bool) -> Bool {
        let payload = enabled
            ? #"{"UserKeyMapping":[{"HIDKeyboardModifierMappingSrc":0xC000000CF,"HIDKeyboardModifierMappingDst":0x70000006D}]}"#
            : #"{"UserKeyMapping":[]}"#

        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/hidutil")
        p.arguments = ["property", "--set", payload]
        let errPipe = Pipe()
        p.standardError = errPipe
        p.standardOutput = Pipe()
        do {
            try p.run()
            p.waitUntilExit()
            let ok = (p.terminationStatus == 0)
            if ok {
                if enabled {
                    let plist = """
                    <?xml version="1.0" encoding="UTF-8"?>
                    <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
                    <plist version="1.0">
                    <dict>
                        <key>Label</key>
                        <string>com.tinywhisper.app.f5map</string>
                        <key>ProgramArguments</key>
                        <array>
                            <string>/usr/bin/hidutil</string>
                            <string>property</string>
                            <string>--set</string>
                            <string>\(payload)</string>
                        </array>
                        <key>RunAtLoad</key>
                        <true/>
                    </dict>
                    </plist>
                    """
                    try? FileManager.default.createDirectory(
                        at: f5RemapPlistURL.deletingLastPathComponent(),
                        withIntermediateDirectories: true
                    )
                    try? plist.write(to: f5RemapPlistURL, atomically: true, encoding: .utf8)
                } else {
                    try? FileManager.default.removeItem(at: f5RemapPlistURL)
                }
            }
            log("hidutil remap enabled=\(enabled) ok=\(ok)")
            return ok
        } catch {
            log("hidutil error: \(error.localizedDescription)")
            return false
        }
    }

    func start() {
        stop()
        startHIDManager()
        startEventTap()
        let ax = Self.hasAccessibilityPermission(prompt: false)
        Self.log("started listener mode=\(mode.rawValue) ax=\(ax) hid=\(hasHIDAccess) tap=\(hasEventTapAccess) f5Remap=\(Self.isF5RemappedToF18())")
    }

    func stop() {
        if let manager = hidManager {
            IOHIDManagerUnscheduleFromRunLoop(manager, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)
            IOHIDManagerClose(manager, IOOptionBits(kIOHIDOptionsTypeNone))
            hidManager = nil
        }
        if let source = runLoopSource {
            CFRunLoopRemoveSource(CFRunLoopGetMain(), source, .commonModes)
            runLoopSource = nil
        }
        if let tap = eventTap {
            CGEvent.tapEnable(tap: tap, enable: false)
            CFMachPortInvalidate(tap)
            eventTap = nil
        }
        isPressed = false
        hasHIDAccess = false
        hasEventTapAccess = false
    }

    fileprivate func emitPress(_ source: String) {
        guard !isPressed else { return }
        isPressed = true
        Self.log("press (\(source))")
        DispatchQueue.main.async { [weak self] in
            self?.onPress?()
        }
    }

    fileprivate func emitRelease(_ source: String) {
        guard isPressed else { return }
        isPressed = false
        Self.log("release (\(source))")
        DispatchQueue.main.async { [weak self] in
            self?.onRelease?()
        }
    }

    private func startHIDManager() {
        let manager = IOHIDManagerCreate(kCFAllocatorDefault, IOOptionBits(kIOHIDOptionsTypeNone))
        let dictCriteria: [String: Any] = [
            kIOHIDDeviceUsagePageKey as String: 0x0C,
            kIOHIDDeviceUsageKey as String: 0x00CF
        ]
        let consumerKeyboard: [String: Any] = [
            kIOHIDDeviceUsagePageKey as String: kHIDPage_GenericDesktop,
            kIOHIDDeviceUsageKey as String: kHIDUsage_GD_Keyboard
        ]
        let consumerDevice: [String: Any] = [
            kIOHIDDeviceUsagePageKey as String: kHIDPage_Consumer,
            kIOHIDDeviceUsageKey as String: kHIDUsage_Csmr_ConsumerControl
        ]
        IOHIDManagerSetDeviceMatchingMultiple(manager, [dictCriteria, consumerKeyboard, consumerDevice] as CFArray)

        let valueCallback: IOHIDValueCallback = { context, _, _, value in
            guard let context = context else { return }
            let listener = Unmanaged<F5KeyListener>.fromOpaque(context).takeUnretainedValue()
            guard listener.mode == .f5Dictation else { return }

            let element = IOHIDValueGetElement(value)
            let usagePage = IOHIDElementGetUsagePage(element)
            let usage = IOHIDElementGetUsage(element)

            // Consumer Page 0x0C, Usage 0x00CF = Voice Command (unremapped F5)
            // Keyboard Page 0x07, Usage 0x6D = F18 (remapped F5)
            let isDictationUsage = (usagePage == 0x0C && usage == 0x00CF)
            let isF18Usage = (usagePage == 0x07 && usage == 0x6D)
            if isDictationUsage || isF18Usage {
                let pressed = IOHIDValueGetIntegerValue(value) != 0
                let tag = isF18Usage ? "hid-f18" : "hid-dictation"
                if pressed {
                    listener.emitPress(tag)
                } else {
                    listener.emitRelease(tag)
                }
            }
        }

        let context = Unmanaged.passUnretained(self).toOpaque()
        IOHIDManagerRegisterInputValueCallback(manager, valueCallback, context)
        IOHIDManagerScheduleWithRunLoop(manager, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)

        let status = IOHIDManagerOpen(manager, IOOptionBits(kIOHIDOptionsTypeNone))
        if status == kIOReturnSuccess {
            hidManager = manager
            hasHIDAccess = true
        } else {
            hasHIDAccess = false
        }
    }

    private func startEventTap() {
        let mask: CGEventMask =
            (1 << CGEventType.keyDown.rawValue) |
            (1 << CGEventType.keyUp.rawValue) |
            (1 << CGEventType.flagsChanged.rawValue) |
            (1 << 14) // NX_SYSDEFINED

        let callback: CGEventTapCallBack = { _, type, event, refcon in
            guard let refcon = refcon else {
                return Unmanaged.passUnretained(event)
            }
            let listener = Unmanaged<F5KeyListener>.fromOpaque(refcon).takeUnretainedValue()

            if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {
                if let tap = listener.eventTap {
                    CGEvent.tapEnable(tap: tap, enable: true)
                }
                return Unmanaged.passUnretained(event)
            }

            switch listener.mode {
            case .f5Dictation:
                if type == .keyDown || type == .keyUp {
                    let keyCode = event.getIntegerValueField(.keyboardEventKeycode)
                    // kVK_F5 = 96, Dictation = 176, kVK_F18 = 79 (when F5 is remapped via hidutil)
                    if keyCode == Int64(kVK_F5) || keyCode == 176 || keyCode == Int64(kVK_F18) {
                        let isRepeat = event.getIntegerValueField(.keyboardEventAutorepeat) != 0
                        if type == .keyDown {
                            if !isRepeat {
                                listener.emitPress("tap-\(keyCode)")
                            }
                        } else {
                            listener.emitRelease("tap-\(keyCode)")
                        }
                        return nil // Suppress default F5 / F18 / Dictation
                    }
                } else if type.rawValue == 14 {
                    if let nsEvent = NSEvent(cgEvent: event), nsEvent.subtype.rawValue == 8 {
                        let data1 = nsEvent.data1
                        let keyCode = (data1 & 0xFFFF0000) >> 16
                        let keyFlags = data1 & 0x0000FFFF
                        let keyState = (keyFlags & 0xFF00) >> 8
                        if keyCode == 176 || keyCode == 0xCF {
                            if keyState == 0x0A {
                                listener.emitPress("sys-\(keyCode)")
                            } else if keyState == 0x0B {
                                listener.emitRelease("sys-\(keyCode)")
                            }
                            return nil
                        }
                    }
                }

            case .rightOption:
                if type == .flagsChanged {
                    let keyCode = event.getIntegerValueField(.keyboardEventKeycode)
                    if keyCode == Int64(kVK_RightOption) {
                        if event.flags.contains(.maskAlternate) {
                            listener.emitPress("right-opt")
                        } else {
                            listener.emitRelease("right-opt")
                        }
                    }
                }

            case .optionSpace:
                if type == .keyDown || type == .keyUp {
                    let keyCode = event.getIntegerValueField(.keyboardEventKeycode)
                    if keyCode == Int64(kVK_Space) {
                        if type == .keyDown && event.flags.contains(.maskAlternate) {
                            let isRepeat = event.getIntegerValueField(.keyboardEventAutorepeat) != 0
                            if !isRepeat {
                                listener.emitPress("opt-space")
                            }
                            return nil
                        } else if type == .keyUp && listener.isPressed {
                            listener.emitRelease("opt-space")
                            return nil
                        }
                    }
                } else if type == .flagsChanged && listener.isPressed && !event.flags.contains(.maskAlternate) {
                    listener.emitRelease("opt-space-mod")
                }
            }

            return Unmanaged.passUnretained(event)
        }

        let context = Unmanaged.passUnretained(self).toOpaque()
        guard let tap = CGEvent.tapCreate(
            tap: .cgSessionEventTap,
            place: .headInsertEventTap,
            options: .defaultTap,
            eventsOfInterest: mask,
            callback: callback,
            userInfo: context
        ) else {
            hasEventTapAccess = false
            Self.log("CGEvent.tapCreate returned nil (Accessibility needed)")
            return
        }

        let source = CFMachPortCreateRunLoopSource(kCFAllocatorDefault, tap, 0)
        CFRunLoopAddSource(CFRunLoopGetMain(), source, .commonModes)
        CGEvent.tapEnable(tap: tap, enable: true)
        eventTap = tap
        runLoopSource = source
        hasEventTapAccess = true
    }
}
