import SwiftUI

/// Collie's pixel wordmark, drawn from its cell grid so it stays crisp at any
/// size, shaded from cream through Collie's orange. No image file is involved.
struct OmarchyWordmark: View {
  @Environment(\.colorScheme) private var colorScheme

  /// 31 × 10 cells, the grid of Collie's logo.svg.
  static let grid: [String] = [
    "..............##..##..##.......",
    "..............##..##..##.......",
    "..............##..##...........",
    ".####...####..##..##..##..####.",
    "######.######.##..##..##.######",
    "##.....##..##.##..##..##.##..##",
    "##.....##..##.##..##..##.######",
    "##.....##..##.##..##..##.##....",
    "######.######.###.###.##.######",
    ".####...####...##..##.##..####.",
  ]

  /// One colour per cell row, top to bottom.
  static let rowColors: [Color] = [
    0xFF_F1E8, 0xFC_DBCD, 0xFA_C5B3, 0xF7_AE98, 0xF4_987D, 0xEE_876F, 0xE3_7B6E,
    0xD8_6E6D, 0xCD_626C, 0xC2_566B,
  ].map(rgb)

  /// The ramp for light mode, without the cream top, which vanishes on the
  /// light window.
  static let lightRowColors: [Color] = [
    0xF3_8D70, 0xEA_846D, 0xE0_7B6A, 0xD7_7168, 0xCD_6865, 0xC4_5F62, 0xBA_565F,
    0xB1_4C5D, 0xA7_435A, 0x9E_3A57,
  ].map(rgb)

  static let columns = grid[0].count
  static let rows = grid.count

  var body: some View {
    let colors = colorScheme == .dark ? Self.rowColors : Self.lightRowColors
    Canvas { context, size in
      let columns = CGFloat(Self.columns)
      let rows = CGFloat(Self.rows)
      let cell = min(size.width / columns, size.height / rows)
      let originX = (size.width - cell * columns) / 2
      let originY = (size.height - cell * rows) / 2
      for (row, line) in Self.grid.enumerated() {
        let colour = colors[row]
        for (column, character) in line.enumerated() where character == "#" {
          let rect = CGRect(
            x: originX + CGFloat(column) * cell,
            y: originY + CGFloat(row) * cell,
            width: cell + 0.4,
            height: cell + 0.4
          )
          context.fill(Path(rect), with: .color(colour))
        }
      }
    }
    .aspectRatio(CGFloat(Self.columns) / CGFloat(Self.rows), contentMode: .fit)
    .accessibilityLabel("Collie")
  }

  nonisolated private static func rgb(_ hex: Int) -> Color {
    Color(
      red: Double((hex >> 16) & 0xFF) / 255,
      green: Double((hex >> 8) & 0xFF) / 255,
      blue: Double(hex & 0xFF) / 255
    )
  }
}
