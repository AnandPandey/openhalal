import XCTest
@testable import OpenHalal

private struct TestCase: Decodable {
    let name: String
    let ingredients: String?
    let labels: [String]?
    let additives: [String]?
    let tags: [String]?
    let expect: String
    let found: [String]?
    let rules: [String]?
    let reasons: Int?
}

final class OpenHalalTests: XCTestCase {
    private static func loadCases() throws -> [TestCase] {
        let testFile = URL(fileURLWithPath: #filePath)
        let repoRoot = testFile
            .deletingLastPathComponent() // OpenHalalTests
            .deletingLastPathComponent() // Tests
            .deletingLastPathComponent() // swift
            .deletingLastPathComponent() // repo root
        let casesURL = repoRoot.appendingPathComponent("tests/cases.json")
        let data = try Data(contentsOf: casesURL)
        return try JSONDecoder().decode([TestCase].self, from: data)
    }

    func testAllSharedCases() throws {
        let cases = try Self.loadCases()
        XCTAssertFalse(cases.isEmpty, "tests/cases.json should not be empty")

        var failures: [String] = []
        for testCase in cases {
            let result = OpenHalal.check(
                testCase.ingredients ?? "",
                labels: testCase.labels ?? [],
                additives: testCase.additives ?? [],
                tags: testCase.tags ?? []
            )
            if result.verdict != testCase.expect {
                failures.append("[\(testCase.name)] verdict: expected \(testCase.expect), got \(result.verdict) (reasons: \(result.reasons.map { "\($0.level):\($0.rule):\($0.found)" }))")
                continue
            }
            if let expectedCount = testCase.reasons, result.reasons.count != expectedCount {
                failures.append("[\(testCase.name)] reasons count: expected \(expectedCount), got \(result.reasons.count) (\(result.reasons.map { "\($0.rule):\($0.found)" }))")
            }
            if let expectedFound = testCase.found {
                let actualFound = result.reasons.map(\.found).sorted()
                if actualFound != expectedFound.sorted() {
                    failures.append("[\(testCase.name)] found: expected \(expectedFound.sorted()), got \(actualFound)")
                }
            }
            if let expectedRules = testCase.rules {
                let actualRules = result.reasons.map(\.rule).sorted()
                if actualRules != expectedRules.sorted() {
                    failures.append("[\(testCase.name)] rules: expected \(expectedRules.sorted()), got \(actualRules)")
                }
            }
        }

        XCTAssertTrue(
            failures.isEmpty,
            "\(failures.count)/\(cases.count) shared cases failed:\n" + failures.prefix(30).joined(separator: "\n")
        )
    }

    func testNormalizeBasics() {
        XCTAssertEqual(OpenHalal.normalize("G&eacute;latine_de_porc"), "gelatine de porc")
        XCTAssertEqual(OpenHalal.normalize("p\u{043e}rk"), "pork") // Cyrillic о normalized to Latin o
        XCTAssertEqual(OpenHalal.normalize("إي 471"), "e471")
        XCTAssertEqual(OpenHalal.normalize("İNGREDIENTS"), "ingredients")
    }

    func testReasonTextFallback() {
        let result = OpenHalal.check("pork gelatin")
        XCTAssertEqual(result.verdict, "haram")
        guard let first = result.reasons.first else {
            return XCTFail("Expected at least one reason")
        }
        XCTAssertFalse(first.text("en").isEmpty)
        XCTAssertEqual(first.text("xx"), first.text("en"))
        XCTAssertEqual(result.found.first, first.found)
    }
}
