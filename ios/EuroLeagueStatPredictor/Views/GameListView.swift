import SwiftUI

struct GameListView: View {
    @Environment(PredictionStore.self) private var store
    @State private var showSettings = false

    private var rounds: [(key: Int?, value: [Game])] {
        let all = store.file?.games ?? []
        return Dictionary(grouping: all, by: { $0.round })
            .sorted { ($0.key ?? Int.max) < ($1.key ?? Int.max) }
    }

    var body: some View {
        NavigationStack {
            Group {
                if store.file == nil {
                    ContentUnavailableView(
                        "No projections yet",
                        systemImage: "sportscourt",
                        description: Text("Run `python -m src.export_json` and rebuild the app, or set an update URL in Settings.")
                    )
                } else if rounds.isEmpty {
                    ContentUnavailableView(
                        "No upcoming games",
                        systemImage: "calendar",
                        description: Text("There are no games to project right now. Pull down to refresh.")
                    )
                } else {
                    List {
                        ForEach(rounds, id: \.key) { round in
                            Section(round.key.map { "Round \($0)" } ?? "Games") {
                                ForEach(round.value) { game in
                                    NavigationLink(value: game) { GameRow(game: game) }
                                }
                            }
                        }
                    }
                }
            }
            .navigationTitle("EuroLeague")
            .navigationDestination(for: Game.self) { GameDetailView(game: $0) }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button { showSettings = true } label: {
                        Label("Settings", systemImage: "gearshape")
                    }
                }
            }
            .sheet(isPresented: $showSettings) {
                SettingsView().environment(store)
            }
            .refreshable { await store.refresh() }
            .overlay(alignment: .top) {
                if store.isRefreshing { ProgressView().padding(.top, 8) }
            }
        }
    }
}

private struct GameRow: View {
    let game: Game

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(game.title).font(.headline)
            Text([game.shortDate, game.venue?.capitalized].compactMap { $0 }.joined(separator: " · "))
                .font(.caption)
                .foregroundStyle(.secondary)
        }
    }
}
