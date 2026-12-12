// Read one local frame with Apple's on-device Vision framework.
import Foundation
import Vision
guard CommandLine.arguments.count == 2 else {
    FileHandle.standardError.write(Data("Usage: swift ocr.swift FRAME\n".utf8))
    exit(2)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
let supported = try request.supportedRecognitionLanguages()
request.recognitionLanguages = ["zh-Hans", "zh-Hant", "en-US"].filter(supported.contains)
try VNImageRequestHandler(url: URL(fileURLWithPath: CommandLine.arguments[1])).perform([request])
let lines = (request.results ?? []).compactMap { $0.topCandidates(1).first?.string }
FileHandle.standardOutput.write(try JSONEncoder().encode(lines))
