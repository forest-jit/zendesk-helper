// Read one bounded raster image from stdin and print unverified Apple Vision text.
import Foundation
import ImageIO
import Vision

enum ImageError: Error { case unsupported }
let maxBytes = 10 * 1024 * 1024
let bytes = try FileHandle.standardInput.read(upToCount: maxBytes + 1) ?? Data()
guard bytes.count <= maxBytes,
      let image = CGImageSourceCreateWithData(bytes as CFData, nil),
      let properties = CGImageSourceCopyPropertiesAtIndex(image, 0, nil) as? [CFString: Any],
      let width = properties[kCGImagePropertyPixelWidth] as? Int,
      let height = properties[kCGImagePropertyPixelHeight] as? Int,
      (1...8192).contains(width), (1...8192).contains(height), width * height <= 16_000_000
else { throw ImageError.unsupported }
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["en-US"]
request.usesLanguageCorrection = false
try VNImageRequestHandler(data: bytes).perform([request])
let text = (request.results ?? []).prefix(80)
    .compactMap { $0.topCandidates(1).first?.string }
    .joined(separator: "\n")
print(String(text.prefix(1800)))
