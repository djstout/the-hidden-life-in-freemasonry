import Foundation
import Vision
import AppKit
// usage: vision_boxes <png>...  -> prints "== file width height", then one line per text line: x0 y0 x1 y1 (pixels, top left origin), tab, text
for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print("== \(path) FAILED"); continue }
    let req = VNRecognizeTextRequest(); req.recognitionLevel = .accurate; req.usesLanguageCorrection = false; req.recognitionLanguages = ["en-US"]
    try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
    print("== \(path) \(cg.width) \(cg.height)")
    for o in (req.results ?? []) { if let t = o.topCandidates(1).first {
        let b = o.boundingBox
        print(String(format: "%.0f\t%.0f\t%.0f\t%.0f\t", b.minX*Double(cg.width), (1-b.maxY)*Double(cg.height), b.maxX*Double(cg.width), (1-b.minY)*Double(cg.height)) + t.string) } }
}
