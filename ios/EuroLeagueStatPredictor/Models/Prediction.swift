import Foundation

/// The stats the model predicts. Raw values match the keys in predictions.json.
enum Stat: String, CaseIterable, Identifiable {
    case pts = "PTS"
    case reb = "REB"
    case ast = "AST"

    var id: String { rawValue }

    var title: String {
        switch self {
        case .pts: return "Points"
        case .reb: return "Rebounds"
        case .ast: return "Assists"
        }
    }

    var short: String { rawValue }
}

/// Predicted quantiles for one stat. p10...p90 is the 80% interval.
struct QuantileSet: Codable, Hashable {
    let p10: Double
    let p25: Double
    let p50: Double
    let p75: Double
    let p90: Double
}

struct GameLine: Codable, Identifiable, Hashable {
    let date: String          // "2026-11-18"
    let opp: String?
    let home: Bool
    let wl: String?
    let min: Double?
    let stats: [String: Double]

    var id: String { date + (opp ?? "") }

    func value(_ stat: Stat) -> Double? { stats[stat.rawValue] }

    var opponentLabel: String {
        guard let opp else { return "—" }
        return home ? "vs \(opp)" : "@ \(opp)"
    }

    var shortDate: String {
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withFullDate]
        guard let d = parser.date(from: date) else { return date }
        return d.formatted(.dateTime.month(.abbreviated).day())
    }
}

/// The team's next scheduled game, as listed in the EuroLeague schedule.
struct NextGame: Codable, Hashable {
    let date: String          // "2026-12-03"
    let opp: String
    let home: Bool
    let venue: String?
    let round: Int?

    var shortDate: String {
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withFullDate]
        guard let d = parser.date(from: date) else { return date }
        return d.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
    }

    var label: String { "\(home ? "vs" : "@") \(opp) · \(shortDate)" }
}

struct Player: Codable, Identifiable, Hashable {
    let id: Int
    let name: String
    let team: String
    let nextGame: NextGame?
    let projection: [String: QuantileSet]
    let recent: [GameLine]          // most recent first

    func quantiles(_ stat: Stat) -> QuantileSet? { projection[stat.rawValue] }
    func median(_ stat: Stat) -> Double { projection[stat.rawValue]?.p50 ?? 0 }

    func recentAverage(_ stat: Stat) -> Double? {
        let values = recent.compactMap { $0.value(stat) }
        guard !values.isEmpty else { return nil }
        return values.reduce(0, +) / Double(values.count)
    }
}

struct PredictionFile: Codable {
    let generatedAt: Date
    let asOf: String
    let trainedThrough: String?
    let dataThrough: String?
    let assumptions: String?
    let stats: [String]
    let players: [Player]
}

/// One scheduled game, built from the players' next_game entries.
struct Game: Identifiable, Hashable {
    let id: String
    let round: Int?
    let date: String
    let home: String
    let away: String
    let venue: String?
    let players: [Player]

    static func == (lhs: Game, rhs: Game) -> Bool { lhs.id == rhs.id }
    func hash(into hasher: inout Hasher) { hasher.combine(id) }

    var title: String { "\(home) vs \(away)" }

    var shortDate: String {
        let parser = ISO8601DateFormatter()
        parser.formatOptions = [.withFullDate]
        guard let d = parser.date(from: date) else { return date }
        return d.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
    }

    func players(for team: String) -> [Player] {
        players.filter { $0.team == team }
    }
}

extension PredictionFile {
    /// Games in date order, each with the players projected for it.
    var games: [Game] {
        func teams(_ player: Player, _ next: NextGame) -> (home: String, away: String) {
            next.home ? (player.team, next.opp) : (next.opp, player.team)
        }
        var grouped: [String: [Player]] = [:]
        for player in players {
            guard let next = player.nextGame else { continue }
            let t = teams(player, next)
            grouped["\(next.date)|\(t.home)|\(t.away)", default: []].append(player)
        }
        var result: [Game] = []
        for (key, group) in grouped {
            guard let next = group[0].nextGame else { continue }
            let t = teams(group[0], next)
            result.append(Game(id: key, round: next.round, date: next.date,
                               home: t.home, away: t.away, venue: next.venue, players: group))
        }
        return result.sorted { ($0.date, $0.id) < ($1.date, $1.id) }
    }
}

func formatStat(_ value: Double) -> String {
    String(format: "%.1f", value)
}
