import Foundation

/// Overall screening outcome for a product's ingredient list.
public enum Verdict: String, CaseIterable, Sendable, Codable {
    case halalCertified = "halal_certified"
    case noForbidden = "no_forbidden"
    case doubtful = "doubtful"
    case haram = "haram"
    case unknown = "unknown"
}

/// One finding in an ingredient list.
public struct Reason: Equatable, Sendable, Codable {
    /// `haram` or `doubtful`.
    public let level: String
    /// The matched text from the ingredient list.
    public let found: String
    /// Rule identifier in `rules.json`.
    public let rule: String
    /// Localised explanations keyed by language code (`en`, `fr`, ...).
    public let explanation: [String: String]

    public init(level: String, found: String, rule: String, explanation: [String: String]) {
        self.level = level
        self.found = found
        self.rule = rule
        self.explanation = explanation
    }

    /// Explanation in `lang`, falling back to English.
    public func text(_ lang: String = "en") -> String {
        explanation[lang] ?? explanation["en"] ?? ""
    }
}

/// Outcome of ``OpenHalal/check(_:labels:additives:tags:)``.
public struct CheckResult: Equatable, Sendable, Codable {
    /// Verdict string (`halal_certified`, `no_forbidden`, `doubtful`, `haram`, `unknown`).
    public let verdict: String
    /// Whether a recognised halal certification label was present.
    public let certified: Bool
    /// Findings, `haram` first, then `doubtful`.
    public let reasons: [Reason]

    public init(verdict: String, certified: Bool, reasons: [Reason]) {
        self.verdict = verdict
        self.certified = certified
        self.reasons = reasons
    }

    /// Unique `found` strings, in first-seen order.
    public var found: [String] {
        var seen = Set<String>()
        var out: [String] = []
        for reason in reasons where seen.insert(reason.found).inserted {
            out.append(reason.found)
        }
        return out
    }
}

public struct RuleEntry: Sendable, Codable {
    public let id: String
    public let level: String
    public let pattern: String
    public let explanation: [String: String]
}

public struct ExceptionEntry: Sendable, Codable {
    public let id: String?
    public let pattern: String
}

public struct RewriteEntry: Sendable, Codable {
    public let id: String?
    public let pattern: String
    public let keep: Int?
    public let replace: String?
}

public struct FlavouringEntry: Sendable, Codable {
    public let pattern: String
    public let groups: [Int]

    private enum CodingKeys: String, CodingKey {
        case pattern
        case group
    }

    public init(pattern: String, groups: [Int]) {
        self.pattern = pattern
        self.groups = groups
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        self.pattern = try container.decode(String.self, forKey: .pattern)
        if let single = try? container.decode(Int.self, forKey: .group) {
            self.groups = [single]
        } else {
            self.groups = try container.decode([Int].self, forKey: .group)
        }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.container(keyedBy: CodingKeys.self)
        try container.encode(pattern, forKey: .pattern)
        if groups.count == 1 {
            try container.encode(groups[0], forKey: .group)
        } else {
            try container.encode(groups, forKey: .group)
        }
    }
}

/// Decoded contents of `data/rules.json`.
public struct RulesData: Sendable, Codable {
    public let version: String?
    public let rules: [RuleEntry]
    public let exceptions: [ExceptionEntry]
    public let rewrites: [RewriteEntry]?
    public let flavourings: [FlavouringEntry]
    public let halalLabels: [String]
    public let accents: [String: String]

    private enum CodingKeys: String, CodingKey {
        case version
        case rules
        case exceptions
        case rewrites
        case flavourings
        case halalLabels = "halal_labels"
        case accents
    }
}

public enum OpenHalalError: Error, LocalizedError {
    case bundledRulesNotFound
    case invalidPattern(String, String)

    public var errorDescription: String? {
        switch self {
        case .bundledRulesNotFound:
            return "Bundled OpenHalal rules.json resource was not found."
        case let .invalidPattern(pattern, detail):
            return "Invalid regular expression pattern '\(pattern)': \(detail)"
        }
    }
}
