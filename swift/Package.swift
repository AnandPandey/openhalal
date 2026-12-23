// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "OpenHalal",
    platforms: [
        .iOS(.v16),
        .macOS(.v13),
    ],
    products: [
        .library(
            name: "OpenHalal",
            targets: ["OpenHalal"]
        ),
    ],
    targets: [
        .target(
            name: "OpenHalal",
            resources: [
                .process("Resources/rules.json"),
            ]
        ),
        .testTarget(
            name: "OpenHalalTests",
            dependencies: ["OpenHalal"]
        ),
    ]
)
