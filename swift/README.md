# OpenHalal for Swift (iOS & macOS)

Zero-dependency Swift Package for the [OpenHalal](https://github.com/sTUNTOW/openhalal) ingredient screening engine, mirroring `js/engine.js`.

## Requirements

- Swift 5.9+
- iOS 16+ / macOS 13+

## Install

Swift Package Manager only reads a `Package.swift` at the root of a repository, so this package is added from a local copy for now:

1. Clone the repository and run `python3 scripts/sync.py` at its root.
2. In Xcode, choose File > Add Package Dependencies > Add Local, then the `swift/` folder.

## Syncing rules

`rules.json` is kept in `data/rules.json` as the single source of truth. Run from the repository root before building or testing:

```bash
python3 scripts/sync.py
```

## Usage

```swift
import OpenHalal

let result = OpenHalal.check(
    "sugar, glucose syrup, gelatin",
    labels: [],
    additives: ["en:e428"]
)
print(result.verdict) // "doubtful"
for reason in result.reasons {
    print(reason.level, reason.rule, reason.found, reason.text("en"))
}
```

## Testing

```bash
python3 scripts/sync.py
cd swift
swift test
```
