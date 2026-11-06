// Apple-Vision-Backend des Spikes: vision_ocr <bild> <sprache> → JSON-Zeilen auf stdout.
import Foundation
import Vision
import ImageIO

let args = CommandLine.arguments
guard args.count >= 3,
      let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: args[1]) as CFURL, nil),
      let image = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
    FileHandle.standardError.write(Data("Bild nicht lesbar\n".utf8))
    exit(1)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = true
request.recognitionLanguages = [args[2]]
try VNImageRequestHandler(cgImage: image).perform([request])
let lines: [[String: Any]] = (request.results ?? []).compactMap { obs in
    guard let c = obs.topCandidates(1).first else { return nil }
    let b = obs.boundingBox
    return ["text": c.string, "x": b.minX, "y": 1 - b.maxY, "w": b.width, "h": b.height, "conf": c.confidence]
}
print(String(data: try JSONSerialization.data(withJSONObject: lines), encoding: .utf8)!)
