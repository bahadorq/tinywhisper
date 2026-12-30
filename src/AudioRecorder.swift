import Foundation
import AVFoundation

/// Captures microphone audio and converts it on the fly to 16 kHz mono Float32 PCM
/// for TinyASR streaming recognition.
final class AudioRecorder {
    private let engine = AVAudioEngine()
    private let targetFormat = AVAudioFormat(
        commonFormat: .pcmFormatFloat32,
        sampleRate: 16_000,
        channels: 1,
        interleaved: false
    )!

    private var converter: AVAudioConverter?
    private var isRecording = false
    private let queue = DispatchQueue(label: "com.tinywhisper.app.audio", qos: .userInteractive)

    var onChunk: ((Data) -> Void)?
    var onLevel: ((Float) -> Void)?
    var onError: ((String) -> Void)?

    static func authorizationStatus() -> AVAuthorizationStatus {
        AVCaptureDevice.authorizationStatus(for: .audio)
    }

    static func requestPermission(completion: @escaping (Bool) -> Void) {
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized:
            completion(true)
        case .notDetermined:
            AVCaptureDevice.requestAccess(for: .audio) { granted in
                DispatchQueue.main.async { completion(granted) }
            }
        default:
            completion(false)
        }
    }

    func start() -> Bool {
        guard !isRecording else { return true }

        let inputNode = engine.inputNode
        let inputFormat = inputNode.outputFormat(forBus: 0)
        guard inputFormat.sampleRate > 0, inputFormat.channelCount > 0 else {
            onError?("No active microphone input found.")
            return false
        }

        converter = AVAudioConverter(from: inputFormat, to: targetFormat)
        guard let converter = converter else {
            onError?("Could not initialize audio converter.")
            return false
        }

        // Remove any lingering tap before installing a new one.
        inputNode.removeTap(onBus: 0)

        var pendingSamples: [Float] = []
        let chunkSize = 1280 // 80 ms at 16 kHz

        inputNode.installTap(onBus: 0, bufferSize: 1024, format: inputFormat) { [weak self] buffer, _ in
            guard let self = self, self.isRecording else { return }

            let ratio = self.targetFormat.sampleRate / inputFormat.sampleRate
            let outCapacity = max(1, AVAudioFrameCount(ceil(Double(buffer.frameLength) * ratio)) + 32)
            guard let outBuffer = AVAudioPCMBuffer(pcmFormat: self.targetFormat, frameCapacity: outCapacity) else {
                return
            }

            var provided = false
            var error: NSError?
            let status = converter.convert(to: outBuffer, error: &error) { _, outStatus in
                if provided {
                    outStatus.pointee = .noDataNow
                    return nil
                }
                provided = true
                outStatus.pointee = .haveData
                return buffer
            }

            guard status != .error, error == nil, let channelData = outBuffer.floatChannelData?[0] else {
                return
            }

            let count = Int(outBuffer.frameLength)
            if count == 0 { return }

            var sumSq: Float = 0
            for i in 0..<count {
                let s = channelData[i]
                sumSq += s * s
            }
            let rms = sqrt(sumSq / Float(count))
            // Map roughly -55 dBFS .. -10 dBFS to 0 .. 1
            let db = 20.0 * log10(max(rms, 1e-6))
            let normalized = max(0, min(1, (db + 55.0) / 45.0))
            DispatchQueue.main.async {
                self.onLevel?(normalized)
            }

            self.queue.async {
                guard self.isRecording else { return }
                let ptr = UnsafeBufferPointer(start: channelData, count: count)
                pendingSamples.append(contentsOf: ptr)
                while pendingSamples.count >= chunkSize {
                    let slice = Array(pendingSamples.prefix(chunkSize))
                    pendingSamples.removeFirst(chunkSize)
                    let data = slice.withUnsafeBufferPointer { Data(buffer: $0) }
                    self.onChunk?(data)
                }
            }
        }

        do {
            engine.prepare()
            try engine.start()
            isRecording = true
            return true
        } catch {
            inputNode.removeTap(onBus: 0)
            self.converter = nil
            onError?("Mic start failed: \(error.localizedDescription)")
            return false
        }
    }

    func stop() {
        guard isRecording else { return }
        isRecording = false
        engine.inputNode.removeTap(onBus: 0)
        engine.stop()
        converter = nil
        DispatchQueue.main.async {
            self.onLevel?(0)
        }
    }
}
