# Logo

The app icon is **concept A, "week ring"**: 52 dots for the 52 weeks of the first year, a peach arc showing progress, and a sleeping baby at the centre.

| File | Use |
|---|---|
| `concept-a-week-ring.svg` | Master logo (rounded tile) |
| `app-icon-fullbleed.svg`, `app-icon-512.png` | Store listing and iOS source (the OS applies the mask) |
| `concept-b…e-*.svg` | Alternative concepts: moon sprout, footprint heart, nest heart, sunrise |
| `logo-concepts.png` | Side-by-side preview of all five |

Generated platform assets:
- Android: `kmp-app/androidApp/src/main/res/{drawable,mipmap-anydpi-v26}/ic_launcher*` (adaptive and themed icon)
- iOS: `kmp-app/iosApp/iosApp/Assets.xcassets/AppIcon.appiconset/AppIcon-1024.png`
- In app: `AppLogo` composable (`ui/common/AppLogo.kt`), animated on the splash and welcome screens

Palette: cream `#FFF4E8`, peach `#F4A98A`, light peach `#F9CDB8`, honey `#F2CF8C`, rose `#E8A0A8`, cocoa `#6B4E45`.
