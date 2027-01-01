// Generates the TeleDrive app icon (1024px PNG) and the monochrome menu-bar
// template icon (36px PNG). Run from the repository root:
//
//   swift packaging/macos/generate_icon.swift
//
// The PNGs are committed to the repo, so this only needs to run when the
// artwork changes.

import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

func color(_ hex: UInt32, _ alpha: CGFloat = 1.0) -> CGColor {
    let r = CGFloat((hex >> 16) & 0xFF) / 255.0
    let g = CGFloat((hex >> 8) & 0xFF) / 255.0
    let b = CGFloat(hex & 0xFF) / 255.0
    return CGColor(colorSpace: CGColorSpaceCreateDeviceRGB(), components: [r, g, b, alpha])!
}

func makeContext(_ size: Int) -> CGContext {
    let ctx = CGContext(
        data: nil,
        width: size,
        height: size,
        bitsPerComponent: 8,
        bytesPerRow: 0,
        space: CGColorSpaceCreateDeviceRGB(),
        bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    )!
    ctx.interpolationQuality = .high
    ctx.setAllowsAntialiasing(true)
    ctx.setShouldAntialias(true)
    return ctx
}

func writePNG(_ image: CGImage, to path: String) {
    let url = URL(fileURLWithPath: path)
    try? FileManager.default.createDirectory(
        at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
    guard let dest = CGImageDestinationCreateWithURL(
        url as CFURL, UTType.png.identifier as CFString, 1, nil
    ) else {
        fatalError("cannot create \(path)")
    }
    CGImageDestinationAddImage(dest, image, nil)
    if !CGImageDestinationFinalize(dest) {
        fatalError("cannot write \(path)")
    }
}

/// Cloud silhouette centred in a 1024x1024 design space.
func cloudPath(scale: CGFloat = 1.0, offset: CGPoint = .zero) -> CGPath {
    let path = CGMutablePath()
    func rect(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat, _ r: CGFloat) {
        let frame = CGRect(
            x: offset.x + x * scale, y: offset.y + y * scale,
            width: w * scale, height: h * scale)
        path.addRoundedRect(in: frame, cornerWidth: r * scale, cornerHeight: r * scale)
    }
    func circle(_ cx: CGFloat, _ cy: CGFloat, _ r: CGFloat) {
        let frame = CGRect(
            x: offset.x + (cx - r) * scale, y: offset.y + (cy - r) * scale,
            width: 2 * r * scale, height: 2 * r * scale)
        path.addEllipse(in: frame)
    }
    rect(205, 470, 614, 220, 110)
    circle(338, 485, 114)
    circle(505, 402, 162)
    circle(692, 482, 120)
    return path
}

func arrowStrokedPath(scale: CGFloat = 1.0, offset: CGPoint = .zero) -> CGPath {
    let raw = CGMutablePath()
    func pt(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
        CGPoint(x: offset.x + x * scale, y: offset.y + y * scale)
    }
    raw.move(to: pt(512, 646))
    raw.addLine(to: pt(512, 500))
    raw.move(to: pt(442, 562))
    raw.addLine(to: pt(512, 492))
    raw.addLine(to: pt(582, 562))
    return raw.copy(
        strokingWithWidth: 58 * scale,
        lineCap: .round,
        lineJoin: .round,
        miterLimit: 10
    )
}

func starPath(cx: CGFloat, cy: CGFloat, outer: CGFloat, inner: CGFloat) -> CGPath {
    let path = CGMutablePath()
    for i in 0..<8 {
        let radius = i % 2 == 0 ? outer : inner
        let angle = CGFloat(i) * .pi / 4 - .pi / 2
        let p = CGPoint(x: cx + cos(angle) * radius, y: cy + sin(angle) * radius)
        if i == 0 { path.move(to: p) } else { path.addLine(to: p) }
    }
    path.closeSubpath()
    return path
}

func drawAppIcon() -> CGImage {
    let size = 1024
    let ctx = makeContext(size)
    // Work in a top-left origin coordinate system (like CSS/SVG).
    ctx.translateBy(x: 0, y: CGFloat(size))
    ctx.scaleBy(x: 1, y: -1)

    let space = CGColorSpaceCreateDeviceRGB()

    // ---- Squircle background -------------------------------------------
    let inset: CGFloat = 72
    let bgRect = CGRect(x: inset, y: inset, width: 1024 - inset * 2, height: 1024 - inset * 2)
    let bgRadius: CGFloat = 196
    let bgPath = CGPath(
        roundedRect: bgRect, cornerWidth: bgRadius, cornerHeight: bgRadius, transform: nil)

    ctx.saveGState()
    ctx.addPath(bgPath)
    ctx.clip()

    let bgGradient = CGGradient(
        colorsSpace: space,
        colors: [
            color(0x63B8FF), color(0x2F7BF6), color(0x4338CA),
        ] as CFArray,
        locations: [0.0, 0.52, 1.0]
    )!
    ctx.drawLinearGradient(
        bgGradient,
        start: CGPoint(x: 120, y: 90),
        end: CGPoint(x: 930, y: 960),
        options: [.drawsBeforeStartLocation, .drawsAfterEndLocation]
    )

    // Soft top-left light beam
    let glow = CGGradient(
        colorsSpace: space,
        colors: [color(0xFFFFFF, 0.34), color(0xFFFFFF, 0.0)] as CFArray,
        locations: [0.0, 1.0]
    )!
    ctx.drawRadialGradient(
        glow,
        startCenter: CGPoint(x: 300, y: 190), startRadius: 10,
        endCenter: CGPoint(x: 300, y: 190), endRadius: 560,
        options: []
    )

    // Decorative translucent circles
    ctx.setFillColor(color(0xFFFFFF, 0.07))
    ctx.fillEllipse(in: CGRect(x: 630, y: 610, width: 430, height: 430))
    ctx.setFillColor(color(0xFFFFFF, 0.055))
    ctx.fillEllipse(in: CGRect(x: -90, y: 560, width: 360, height: 360))

    // Bottom-right depth
    let shade = CGGradient(
        colorsSpace: space,
        colors: [color(0x1E1B4B, 0.0), color(0x1E1B4B, 0.32)] as CFArray,
        locations: [0.45, 1.0]
    )!
    ctx.drawLinearGradient(
        shade,
        start: CGPoint(x: 512, y: 512),
        end: CGPoint(x: 900, y: 980),
        options: [.drawsAfterEndLocation]
    )
    ctx.restoreGState()

    // Glassy inner border
    ctx.saveGState()
    let borderPath = CGPath(
        roundedRect: bgRect.insetBy(dx: 4, dy: 4),
        cornerWidth: bgRadius - 4, cornerHeight: bgRadius - 4, transform: nil)
    ctx.addPath(borderPath)
    ctx.setStrokeColor(color(0xFFFFFF, 0.30))
    ctx.setLineWidth(5)
    ctx.strokePath()
    ctx.restoreGState()

    // ---- Cloud ----------------------------------------------------------
    let cloud = cloudPath()
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: 30), blur: 42, color: color(0x101A5C, 0.38))
    ctx.beginTransparencyLayer(auxiliaryInfo: nil)
    ctx.saveGState()
    ctx.addPath(cloud)
    ctx.clip()
    let cloudGradient = CGGradient(
        colorsSpace: space,
        colors: [color(0xFFFFFF), color(0xE3EEFF)] as CFArray,
        locations: [0.0, 1.0]
    )!
    ctx.drawLinearGradient(
        cloudGradient,
        start: CGPoint(x: 512, y: 260),
        end: CGPoint(x: 512, y: 700),
        options: [.drawsBeforeStartLocation, .drawsAfterEndLocation]
    )
    ctx.restoreGState()
    ctx.endTransparencyLayer()
    ctx.restoreGState()

    // ---- Upload arrow inside the cloud ---------------------------------
    let arrow = arrowStrokedPath()
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: 8), blur: 12, color: color(0x1E3A8A, 0.28))
    ctx.beginTransparencyLayer(auxiliaryInfo: nil)
    ctx.saveGState()
    ctx.addPath(arrow)
    ctx.clip()
    let arrowGradient = CGGradient(
        colorsSpace: space,
        colors: [color(0x3B82F6), color(0x2733B8)] as CFArray,
        locations: [0.0, 1.0]
    )!
    ctx.drawLinearGradient(
        arrowGradient,
        start: CGPoint(x: 512, y: 470),
        end: CGPoint(x: 512, y: 660),
        options: [.drawsBeforeStartLocation, .drawsAfterEndLocation]
    )
    ctx.restoreGState()
    ctx.endTransparencyLayer()
    ctx.restoreGState()

    // ---- Sparkles -------------------------------------------------------
    ctx.saveGState()
    ctx.setFillColor(color(0xFFFFFF, 0.95))
    ctx.addPath(starPath(cx: 792, cy: 262, outer: 44, inner: 12))
    ctx.fillPath()
    ctx.setFillColor(color(0xFFFFFF, 0.72))
    ctx.fillEllipse(in: CGRect(x: 842, y: 330, width: 20, height: 20))
    ctx.restoreGState()

    return ctx.makeImage()!
}

func drawMenuBarIcon() -> CGImage {
    let size = 36
    let ctx = makeContext(size)
    ctx.translateBy(x: 0, y: CGFloat(size))
    ctx.scaleBy(x: 1, y: -1)
    ctx.setAllowsAntialiasing(true)
    ctx.setShouldAntialias(true)

    // Map the 1024 design space (cloud bounding box roughly 176..834 x,
    // 240..690 y) onto the 36px canvas with a small margin.
    let scale: CGFloat = 0.042
    let cloud = cloudPath(scale: scale, offset: CGPoint(x: 1.4, y: 3.4))
    ctx.setFillColor(CGColor(gray: 0, alpha: 1))
    ctx.addPath(cloud)
    ctx.fillPath()

    // Cut the arrow out of the cloud so the template icon stays crisp.
    ctx.setBlendMode(.clear)
    ctx.addPath(arrowStrokedPath(scale: scale, offset: CGPoint(x: 1.4, y: 3.4)))
    ctx.fillPath()
    ctx.setBlendMode(.normal)

    return ctx.makeImage()!
}

let appIcon = drawAppIcon()
writePNG(appIcon, to: "zzodrive/web/static/images/icon-1024.png")
let menuIcon = drawMenuBarIcon()
writePNG(menuIcon, to: "packaging/macos/MenuBarIcon.png")
print("icon generated")
