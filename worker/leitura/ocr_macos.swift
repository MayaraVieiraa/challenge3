import Foundation
import ImageIO
import Vision

struct BlocoOCR: Codable {
    let texto: String
    let conf: Double
    let caixa: [[Double]]
}

guard CommandLine.arguments.count >= 2 else {
    fputs("Uso: ocr_macos.swift <caminho_imagem>\n", stderr)
    exit(2)
}

let caminho = CommandLine.arguments[1]
let url = URL(fileURLWithPath: caminho)
guard let fonte = CGImageSourceCreateWithURL(url as CFURL, nil),
      let imagem = CGImageSourceCreateImageAtIndex(fonte, 0, nil) else {
    fputs("Nao foi possivel carregar a imagem.\n", stderr)
    exit(1)
}

let largura = Double(imagem.width)
let altura = Double(imagem.height)
var resultados: [BlocoOCR] = []
var erroVision: Error?

let request = VNRecognizeTextRequest { req, err in
    if let err = err {
        erroVision = err
        return
    }
    guard let observacoes = req.results as? [VNRecognizedTextObservation] else {
        return
    }
    for obs in observacoes {
        guard let melhor = obs.topCandidates(1).first else { continue }
        let texto = melhor.string.trimmingCharacters(in: .whitespacesAndNewlines)
        if texto.isEmpty { continue }
        let bb = obs.boundingBox
        let x0 = bb.origin.x * largura
        let x1 = (bb.origin.x + bb.size.width) * largura
        let y0 = (1.0 - (bb.origin.y + bb.size.height)) * altura
        let y1 = (1.0 - bb.origin.y) * altura
        let caixa = [
            [x0, y0],
            [x1, y0],
            [x1, y1],
            [x0, y1],
        ]
        resultados.append(BlocoOCR(texto: texto, conf: Double(melhor.confidence), caixa: caixa))
    }
}
request.recognitionLevel = .accurate
request.recognitionLanguages = ["pt-BR", "en-US"]
request.usesLanguageCorrection = true

let handler = VNImageRequestHandler(cgImage: imagem, options: [:])
do {
    try handler.perform([request])
    if let err = erroVision {
        throw err
    }
    resultados.sort { a, b in
        let ya = a.caixa[0][1]
        let yb = b.caixa[0][1]
        if abs(ya - yb) > 8.0 {
            return ya < yb
        }
        return a.caixa[0][0] < b.caixa[0][0]
    }
    let json = try JSONEncoder().encode(resultados)
    if let textoJson = String(data: json, encoding: .utf8) {
        print(textoJson)
    }
} catch {
    fputs("Erro Vision OCR: \(error)\n", stderr)
    exit(1)
}
