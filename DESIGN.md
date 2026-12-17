---
name: Cardboard Party
description: A screen-printed gig poster for game night: blackletter titles, three flat inks on a black sheet, a heart-and-swords emblem, and a sky of sparkles.
colors:
  bg: "#0D0B10"
  bg2: "#17141C"
  bg3: "#221E29"
  ink: "#000000"
  border: "#2C2734"
  text: "#F4F9E4"
  muted: "#B8B2C6"
  lime: "#E3F7A8"
  yellow: "#F2E52E"
  violet: "#A64DFF"
  on-fill: "#0D0B10"
  danger: "#FF8A5C"
typography:
  display:
    fontFamily: "'Grenze Gotisch', Georgia, serif"
    fontWeight: 800
  label:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontWeight: 800
    fontStretch: "118%"
    textTransform: uppercase
    letterSpacing: "0.06em"
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontWeight: 400
    lineHeight: 1.6
  mono:
    fontFamily: "ui-monospace, monospace"
rounded:
  structural: "0px"
  chip: "3px"
spacing:
  page-pad: "1.5rem"
components:
  button-primary:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.structural}"
    padding: "0.5rem 1rem"
  button-default:
    backgroundColor: "{colors.bg2}"
    textColor: "{colors.text}"
    rounded: "{rounded.structural}"
    padding: "0.5rem 1rem"
  card:
    backgroundColor: "{colors.bg2}"
    textColor: "{colors.text}"
    rounded: "{rounded.structural}"
    padding: "1.1rem 1.25rem"
  chip-status-open:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.chip}"
  chip-status-done:
    backgroundColor: "{colors.violet}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.chip}"
---

# Design System: Cardboard Party

> **Status: Adopted (issue 19).** "Gig Poster" replaces "Cartridge Confetti" (8-bit cartridge). The
> Chrome-vs-Content rule, square structure and hard offset shadows carry over unchanged. Only the
> material changes: pixels become screen print.

## Overview

**Creative North Star: "Gig Poster"**

Cardboard Party looks like the screen-printed poster for game night, taped up at the local game store.
It is a black sheet printed in three flat inks: lime, yellow and violet. Titles are in blackletter. Labels
are in wide, heavy caps. Every panel has a hard 2px black outline and a violet shadow that sits slightly
off, like a second ink layer printed out of register. There are no gradients, no blur and no rounded
panels.

Two things make the world: the **emblem** (a heart shield with crossed swords behind it) and the
**sparkle field** (four-point sparkles mixed with five-point stars, small diamonds and hearts). The emblem says
"we're on your side" and "it's a fight" at once, which is what a friendly tournament is.

**Off-limits:** card frames, mana-like symbols, Beleren or any trading-card-game house face,
"planeswalker" and other game-publisher vocabulary. The emblem is a generic heraldic heart and swords,
not a game symbol. The poster that inspired the direction is not copied: none of its figures, layout or
lettering appear here.

**Key characteristics:**
- A flat black sheet, three inks, zero gradients, zero blur.
- Blackletter for titles, expanded caps for labels, a plain sans for everything a person typed.
- Depth is a violet offset shadow, never a dark drop shadow.
- Square structure; a 3px radius on chips only.
- Sparkles as the ambient texture, showing only between panels. Confetti is still earned.

## Colors

Three inks on a near-black ground. Every ink is light, so **text on any ink fill is always dark
(`--on-fill`), never white.**

| Token | Hex | Role |
|---|---|---|
| `--bg` | #0D0B10 | Page ground; dense lists (standings, players, pairings) sit on it solid |
| `--bg2` | #17141C | Panels, cards, header, default buttons |
| `--bg3` | #221E29 | Raised / hover surface, table headers |
| `--ink` | #000000 | 2px outline on every structural element |
| `--border` | #2C2734 | 1px hairline inside lists and tables |
| `--text` | #F4F9E4 | Primary text (a warm off-white, like poster stock) |
| `--muted` | #B8B2C6 | Meta, placeholders, secondary text |
| `--accent` (lime) | #E3F7A8 | Primary ink: links, primary buttons, focus, open/success, section labels |
| `--yellow` | #F2E52E | Attention ink: emblem heart, rank and stat numerals, waitlist, in-progress chips |
| `--violet` | #A64DFF | Shadow ink and "done/completed" fills. **Never text**, except large text on lime. |
| `--on-fill` | #0D0B10 | Text and icons on any ink fill |
| `--danger` | #FF8A5C | Destructive text and borders (an orange, so it never reads as a fourth party ink) |

The old `--pink*` tokens are renamed `--yellow*`. `--green*` aliases lime, so success and primary share
one ink.

### Contrast (WCAG 2.x, computed)

| Pair | Ratio | Verdict |
|---|---|---|
| text on bg / bg2 | 18.2 / 16.9 | AAA |
| muted on bg / bg2 / bg3 | 9.5 / 8.9 / 8.0 | AAA |
| lime on bg / bg2 | 16.9 / 15.7 | AAA |
| yellow on bg / bg2 | 14.9 / 13.9 | AAA |
| danger on bg / bg2 | 8.4 / 7.8 | AAA |
| on-fill on lime / yellow | 16.9 / 14.9 | AAA |
| on-fill on violet | 4.8 | AA |
| on-fill on danger | 8.4 | AAA |
| violet on bg / bg2 | 4.8 / 4.4 | AA on bg only; **so violet is never used as body text** |
| violet on lime | 3.5 | AA **large text only** (≥24px, or ≥18.66px bold); see the exception below |
| ~~white on violet~~ | 4.1 | **Fails AA** for normal text. The original direction-B note was wrong; use `--on-fill` |

### Light theme: not needed

Every pair above clears AA, and the poster idea depends on a dark sheet. The app has always been
dark-only (`color-scheme: dark`), and nobody has asked for light. Revisit only if a printed or
projected surface needs it. The print stylesheet already handles paper.

### Named Rules
**The Dark-on-Ink Rule.** Fills carry `--on-fill` text. If a new ink would need white text, it is too
dark to be an ink here.

**The Hue-Not-Luminance Rule (kept).** A black shadow vanishes on a black sheet, so depth is shown with
violet, never a darker tone.

**The Solid-Surfaces-Only Rule.** Text never sits directly on the sparkle field. Every word (headings,
meta, empty states, the footer) sits on an opaque surface: `--bg`, `--bg2`, `--bg3` or an ink fill.
Translucent scrims don't count, and the field stays at 0.45 opacity rather than being dimmed to make
text legible. In practice: the event page has one header panel (title, Share, Add to Calendar, meta,
facts, and the brand image as a rail on desktop); "Organizer:" and empty states live inside their
section panels; each `.page-header` and the home filter row is a strip panel; text pages wrap their body
in `.text-panel`; the footer is a solid `--bg2` band. Opaque buttons between panels are fine.

## Typography

**Display:** Grenze Gotisch 800 (a blackletter). **Labels:** Archivo 800, `font-stretch: 118%`,
uppercase, tracked out. **Body:** Archivo 400–700. **Mono:** the system monospace. Archivo is one variable
family (`wdth 62..125`), so labels and body share a single download. Both families are loaded from
Google Fonts in `base.html`.

### Hierarchy
- **Display** (Grenze Gotisch): the logo wordmark (1.65rem, lime with a 2px violet text-shadow); the hero
  title; app-authored page `<h1>`s ("Events"); modal titles ("Enter result"); the "Champion" word on the
  champion ribbon; the confetti toast.
- **Label** (Archivo Expanded caps, 0.72–0.9rem): section headings (STANDINGS, ROUNDS, PLAYERS), round
  labels, status chips, table headers, primary-button text, the "vs" separator, score numerals, rank and
  stat values.
- **Body** (Archivo): everything a user typed (event names, player names, descriptions, form fields),
  plus ordinary UI copy (default buttons, meta, banners).

### Named Rules
**The Chrome-vs-Content Rule (kept, load-bearing).** Blackletter and expanded caps are only for fixed
strings the app writes. Anything a user typed stays in the body face, even right beside chrome: an
event's own `<h1>` is bold Archivo, not blackletter. The champion ribbon shows the rule at small scale:
"**Champion**" is blackletter, and the player's name next to it is body type. Blackletter is
especially fragile on long, unpredictable strings, so this rule matters more now than it did with pixel
fonts.

## Layout

Unchanged: a centred column (`max-width: 1100px`) with `--page-pad` gutters (1.5rem, then 1rem, then
0.75rem), the event page's masonry `#event-flow`, `card-grid` at `minmax(240px, 1fr)`, and breakpoints at
700, 480 and 380px.

**Landing hero** (signed-out `/` only): a panel with the lime ribbon ("Tournament software for
everyone"), the blackletter title, a one-line pitch that names `/cparty`, a primary "Create an event"
button, and a secondary "Run it on Discord" button to `/discord-bot`. No artwork.

**Ribbon emphasis.** The ribbon's text is `--on-fill`, except the word "everyone", which is `--violet`
(the large-text exception below). No sparkles, no underline.

## Elevation & Depth

Hard, zero-blur violet offsets, a misregistered second ink layer. Hovering lifts an element (moves it
up-left and grows the shadow). Pressing pushes it in (moves it down-right and removes the shadow).

- **sm** `2px 2px 0 var(--violet)`: buttons, round cards, banners, stat cards.
- **md** `3px 3px 0 var(--violet)`: shelf cards, popovers, button hover.
- **lg** `5px 5px 0 var(--violet)`: modals, the hero, card hover.

**The Hue-Shadow Rule (kept).** Every structural shadow is violet. Black is for outlines; violet is for
depth.

## Shapes

- `--radius: 0` for all structure; `--radius-chip: 3px` for status and tag chips only. Avatars stay round.
- Borders: 2px `--ink` on structure, 1px `--border` inside lists.
- Clip-path tokens (in `style.css`) are the poster's cut shapes:
  - `--ribbon`: a notched banner for the hero kicker and the champion banner.
  - `--star4`, `--star5`, `--burst`, `--diamond`, `--heart`: the sparkle family, used by confetti
    (and `--star4` by the ribbon sparkles).

## Components

### Buttons
- **Primary:** lime fill, `--on-fill` text in label caps, 2px ink border, sm shadow.
- **Default:** `--bg2`, `--text`, body face 600.
- **Danger:** `--bg2` fill (solid, so sparkles never show through), `--danger` text; hover adds a danger tint.
- **Press / hover / focus:** as in Elevation. `:focus-visible` is a 2px lime outline everywhere.

### Chips
Filled "printed label" chips in label caps: open = lime, in progress / waitlist = yellow,
done/completed = violet, all with `--on-fill` text. `.reg-closed` stays the one outline-only "empty"
chip.

### Cards, inputs, navigation
These keep their structure. The palette swap gives cards a `--bg2` fill with violet md shadows, inputs a
`--bg` fill with a lime focus, and a `--bg2` sticky header. The logo is the emblem icon followed by the
blackletter wordmark.

### Signature: the emblem
A yellow heart shield (2px black stroke inside a violet outline, black-edged) over two
lime swords (center fuller line) crossed blades-up, hilts-down
behind it, on the black ground. Source: `static/favicon.svg`. The 180px `apple-touch-icon.png` and the
multi-size `favicon.ico` are rendered from it. Keep the emblem simple enough to read at
16px: no lettering on the shield, and no more than two swords.

### Signature: sparkles
- **Ambient field.** The body background is a 260px SVG tile (opacity 0.45) of mixed four-point
  sparkles, five-point stars, diamonds and hearts in lime, violet, yellow and white, each tilted like
  scattered confetti. It is static: no motion, no twinkle. It shows only between panels: under the
  Solid-Surfaces-Only Rule every piece of text sits on an opaque surface, so a sparkle never sits under
  a word, a name or a number.
- **Earned confetti (kept).** `burstConfetti()` fires only at the three milestones: self-registration,
  a new round with your own match in it, and a new champion. Each piece is randomly a four-point, a
  five-point, a burst, a diamond or a heart (equal odds), in the three inks plus off-white. `prefers-reduced-motion` gets the
  smaller static burst.

### Discord embed accent
`discord_api.py` keeps its constant names with new values: `BRAND_PURPLE` 0xA64DFF (violet), `BRAND_PINK`
0xF2E52E (yellow, for "event full"), `BRAND_GREEN` 0xE3F7A8 (lime, for open and success).

### Transactional email (for when Resend is wired up)
Email clients drop web fonts and clip-paths, so:
- Use a table layout on `#0D0B10`, with a `#17141C` panel and a 2px black border.
- Draw the violet "shadow" as a solid 4px right and bottom border.
- Show the emblem as a hosted PNG.
- Put the title in blackletter as a hosted image, with Georgia as the live-text fallback.
- Set body text in Arial, `#F4F9E4`.
- Make the button a lime cell with `#0D0B10` label-caps text.
- Leave sparkles out of email.

## Native mapping (Expo, `mobile/`)

**Decided.** This is how Gig Poster maps to native. Do not create `mobile/src/theme.ts` yet: add it, as
below, with the first real screen that needs it.

```ts
// mobile/src/theme.ts: mirrors DESIGN.md "Gig Poster". Keep in step with static/css/style.css :root.
export const colors = {
  bg: '#0D0B10', bg2: '#17141C', bg3: '#221E29', ink: '#000000', border: '#2C2734',
  text: '#F4F9E4', muted: '#B8B2C6',
  lime: '#E3F7A8', yellow: '#F2E52E', violet: '#A64DFF',
  onFill: '#0D0B10', danger: '#FF8A5C',
} as const;

// Loaded with expo-font (useFonts) from @expo-google-fonts/grenze-gotisch and @expo-google-fonts/archivo.
// Native fonts have no font-stretch axis: load the Archivo Expanded static cut
// (Archivo_800ExtraBold is the closest bundled weight; swap in "Archivo Expanded" ExtraBold when available).
export const fonts = {
  display: 'GrenzeGotisch_800ExtraBold',
  label: 'Archivo_800ExtraBold',      // + textTransform: 'uppercase', letterSpacing: 1.2
  body: 'Archivo_400Regular',
  bodyBold: 'Archivo_700Bold',
} as const;

export const radius = { structural: 0, chip: 3 } as const;

// RN shadows blur and are iOS-only; a hard offset needs a second view.
// <PosterBox> renders a violet View at {top: d, left: d} behind the content View (borderWidth 2, ink).
export const offset = { sm: 2, md: 3, lg: 5 } as const;

export const type = {
  title: { fontFamily: fonts.display, fontSize: 32, color: colors.text },
  section: { fontFamily: fonts.label, fontSize: 13, letterSpacing: 1.2,
             textTransform: 'uppercase' as const, color: colors.lime },
  body: { fontFamily: fonts.body, fontSize: 16, lineHeight: 24, color: colors.text },
};
```

- **Ribbon:** a `react-native-svg` `<Polygon>` using the same points as `--ribbon` (0,0 100,0 96,50 100,100
  0,100 4,50, scaled to the view), with the text laid over it.
- **Sparkles:** the same SVG tile as an `<SvgXml>` background on the empty-state and hero screens only, not
  behind lists. Star confetti uses Reanimated and must respect `AccessibilityInfo.isReduceMotionEnabled`.
- **App icon:** export the emblem at 1024² on `#0D0B10` with no transparency (iOS rejects alpha). The
  home-screen name stays `Cparty`.
- The Chrome-vs-Content rule applies the same way: `fonts.display` and `fonts.label` are never used on a
  user string.

## Do's and Don'ts

### Do
- Put dark `--on-fill` text on every ink fill.
- Keep structure square, with 2px black outlines and violet hard shadows.
- Use blackletter and label caps only on app-written strings.
- Put every piece of text on an opaque surface (Solid-Surfaces-Only Rule).
- Gate any celebration to a real, one-time milestone, and scale it down for reduced motion.

### Don't
- Don't put white text on violet (4.1:1), and don't use violet as a text colour. **Exception:** violet
  on lime is allowed for large text only (≥24px, or ≥18.66px bold; 3.5:1 meets AA large), e.g. the hero
  ribbon's "everyone". Never for body text, labels or anything smaller.
- Don't use blur, glow, gradients or rounded panels.
- Don't use trading-card-game visual language: card frames, mana-like pips, Beleren, game-publisher terms.
- Don't animate the ambient sparkle field.
- Don't put user-typed text in Grenze Gotisch or the expanded caps.
