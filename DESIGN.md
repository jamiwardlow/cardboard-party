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
  matcha: "#A1CA76"
  yellow: "#F2E52E"
  violet: "#9C57E7"
  violet-text: "#D2B0FF"
  keyline-ring: "#8A72AD"
  on-fill: "#0D0B10"
  danger: "#FF8A5C"
typography:
  display:
    fontFamily: "'Grenze Gotisch', Georgia, serif"
    fontWeight: 800
  label:
    fontFamily: "'Space Grotesk', system-ui, sans-serif"
    fontWeight: 700
    textTransform: uppercase
    letterSpacing: "0.03em"
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontWeight: 400
    lineHeight: 1.6
  mono:
    fontFamily: "ui-monospace, monospace"
rounded:
  structural: "0px"
  chip: "3px"
  pill: "999px"
spacing:
  page-pad: "1.5rem"
components:
  button-hero:
    backgroundColor: "{colors.yellow}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.structural}"
    padding: "0.4rem 0.85rem"
  button-default:
    backgroundColor: "{colors.keyline-ring}"
    textColor: "{colors.on-fill}"
    rounded: "{rounded.structural}"
    padding: "0.4rem 0.85rem"
  card:
    backgroundColor: "{colors.bg2}"
    textColor: "{colors.text}"
    rounded: "{rounded.structural}"
    padding: "1.1rem 1.25rem"
  chip-status-open:
    backgroundColor: "rgba(242,229,46,.12)"
    textColor: "{colors.yellow}"
    rounded: "{rounded.pill}"
  chip-status-done:
    backgroundColor: "rgba(156,87,231,.16)"
    textColor: "{colors.violet-text}"
    rounded: "{rounded.pill}"
---

# Design System: Cardboard Party

> **Status: Adopted (issue 19).** "Gig Poster" replaces "Cartridge Confetti" (8-bit cartridge). The
> Chrome-vs-Content rule and square structure carry over unchanged. The material changes: pixels become
> screen print, and the 8-bit offset shadow and hover lift give way to a flat keyline ring that echoes
> the emblem's heart.

## Overview

**Creative North Star: "Gig Poster"**

Cardboard Party looks like the screen-printed poster for game night, taped up at the local game store.
It is a black sheet printed in three flat inks: matcha, yellow and violet. Titles are in blackletter. Labels
are in wide, heavy caps. Every panel has a hard 2px black outline with a thin violet ring printed just
inside it, then a black band: the same fill → black → violet → black rings as the emblem's heart.
Nothing floats or lifts; the sheet is flat. There are no gradients, no blur and no rounded panels.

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
- Surfaces are flat: a violet keyline ring inside the black outline, never a shadow or a lift.
- Square structure; pills (999px) for read-only labels only. Frames hold, ink acts: a frame is structure; a solid fill, an underline or a matcha glyph marks what you can press.
- Sparkles as the ambient texture, showing only between panels. Confetti is still earned.

## Colors

Three inks on a near-black ground. Every ink is light, so **text on any ink fill is always dark
(`--on-fill`), never white.**

| Token | Hex | Role |
|---|---|---|
| `--bg` | #0D0B10 | Page ground; dense lists (standings, players, pairings) sit on it solid |
| `--bg2` | #17141C | Panels, cards, header |
| `--bg3` | #221E29 | Raised / hover surface, table headers |
| `--ink` | #000000 | 2px outline on every structural element |
| `--border` | #2C2734 | 1px hairline inside lists and tables |
| `--text` | #F4F9E4 | Primary text (a warm off-white, like poster stock); also section labels and card titles |
| `--muted` | #B8B2C6 | Meta, placeholders, secondary text |
| `--accent` (matcha) | #A1CA76 | Primary ink: links, focus, button hover, in-progress/success. A highlight only: never headings, meta (game name, notes), tags, table numbers or avatar initials, which take `--text` or `--muted` |
| `--yellow` | #F2E52E | Attention ink: emblem heart, the hero button, the event-page round clock, waitlist, in-progress chips. Standings numerals are not yellow: positions are matcha, done states lilac |
| `--violet` | #9C57E7 | "Done/completed" fills. **Never text**, except large text on cream (see Don'ts). |
| `--violet-text` | #D2B0FF | Lilac: violet ink as text on a dark ground (done chips, round-rail Done) |
| `--keyline-ring` | #8A72AD | The keyline ring: a dusty, desaturated violet, because full `--violet` read as neon on panel edges. |
| `--on-fill` | #0D0B10 | Text and icons on any ink fill |
| `--danger` | #FF8A5C | Destructive text and borders (an orange, so it never reads as a fourth party ink) |

The old `--pink*` tokens are renamed `--yellow*`. `--green*` aliases matcha, so success and primary share
one ink.
Matcha replaced Grass lime (#9EEB4E): the lime was as saturated as yellow and fought the hero ink.
Matcha keeps a yellow-green hue at far lower chroma, so it sits beside yellow without competing.
Mint (#95E6BB) read too soft and Jade (#64D6AF) too cool before it.

### Contrast (WCAG 2.x, computed)

| Pair | Ratio | Verdict |
|---|---|---|
| text on bg / bg2 | 18.2 / 16.9 | AAA |
| muted on bg / bg2 / bg3 | 9.5 / 8.9 / 8.0 | AAA |
| matcha on bg / bg2 | 10.5 / 9.7 | AAA |
| yellow on bg / bg2 | 14.9 / 13.9 | AAA |
| danger on bg / bg2 | 8.4 / 7.8 | AAA |
| on-fill on matcha / yellow | 10.5 / 14.9 | AAA |
| on-fill on violet / dusty violet | 4.6 / 4.7 | AA |
| on-fill on danger | 8.4 | AAA |
| violet on bg / bg2 | 4.6 / 4.3 | AA on bg only; **so violet is never used as body text** |
| violet on matcha | 2.3 | **Fails** AA, even large text; never violet text on matcha |
| on-fill on cream | 18.2 | AAA (hero ribbon) |
| violet on cream | 4.0 | AA **large text only** (≥24px, or ≥18.66px bold); see the exception below |
| ~~white on violet~~ | 4.3 | **Fails AA** for normal text. The original direction-B note was wrong; use `--on-fill` |

### Light theme: not needed

Every pair above clears AA, and the poster idea depends on a dark sheet. The app has always been
dark-only (`color-scheme: dark`), and nobody has asked for light. Revisit only if a printed or
projected surface needs it. The print stylesheet already handles paper.

### Named Rules
**The Dark-on-Ink Rule.** Fills carry `--on-fill` text. If a new ink would need white text, it is too
dark to be an ink here.

**The Hue-Not-Luminance Rule (kept).** A dark tone vanishes on a black sheet, so a panel's edge is
marked with violet (the keyline ring), never a darker tone.

**The Solid-Surfaces-Only Rule.** Text never sits directly on the sparkle field. Every word (headings,
meta, empty states, the footer) sits on an opaque surface: `--bg`, `--bg2`, `--bg3` or an ink fill.
Translucent scrims don't count, and the field stays at 0.45 opacity rather than being dimmed to make
text legible. In practice: the event page has one masthead panel (kicker, title, facts, Share, Add to calendar, the
yellow round clock beside it while a round is live, and the brand image on desktop); "Organizer:" and empty states live inside their
section panels; each `.page-header` and the home filter row is a strip panel; text pages wrap their body
in `.text-panel`; the footer is a solid `--bg2` band. Opaque buttons between panels are fine.

## Typography

**Display:** Grenze Gotisch 800 (a blackletter). **Labels:** Space Grotesk 700 at normal width,
uppercase, lightly tracked (~0.03em). It replaced expanded Archivo caps, which shouted next to the
blackletter; Space Grotesk gives quieter contrast. **Body:** Archivo 400–700. **Mono:** the system monospace.
All three families are loaded from Google Fonts in `base.html`.

**Root size is 18px** (`:root { font-size: 18px }` in `style.css`), on purpose: players read pairings
and standings on a phone mid-event. So 1rem = 18px, not 16. Write fixed physical targets in px (the 44px
button `min-height`), not rem; changing the root rescales every rem in the sheet.

### Hierarchy
- **Display** (Grenze Gotisch): the logo wordmark (1.65rem, cream (`--text`) with a 1.5px black outline, no violet); the hero
  title; app-authored page `<h1>`s ("Events"); modal titles ("Enter result"); all text on ribbons (the
  hero kicker, and the whole champion line including the player's name); the confetti toast.
  **Never in all caps:** no `text-transform: uppercase` and no capitals-only strings in Grenze Gotisch,
  anywhere in the system. Blackletter caps are unreadable.
- **Label** (Space Grotesk 700 caps, 0.72–0.9rem): section headings (STANDINGS, ROUNDS, PLAYERS), round
  labels, status chips, table headers, primary-button text, the "vs" separator, score numerals, rank and
  stat values. Standings positions are matcha and done states lilac (`--violet-text`); yellow stays
  for the hero button and the round clock. The clock is a surface, not a button, so it does not count
  against the one-hero rule. On the event page, section titles (`h2.sec`), the clock's round label and
  standings positions are Display, per Mockup B.
- **Body** (Archivo): everything a user typed (event names, player names, descriptions, form fields),
  plus ordinary UI copy (default buttons, meta, banners).

### Named Rules
**The Chrome-vs-Content Rule (kept, load-bearing).** Blackletter and expanded caps are only for fixed
strings the app writes. Anything a user typed stays in the body face, even right beside chrome: an
event's own `<h1>` is bold Archivo, not blackletter. Blackletter is especially fragile on long,
unpredictable strings, so this rule matters more now than it did with pixel fonts. **Exception:
ribbons and the event masthead.** The event page's masthead `<h1>` is Grenze Gotisch (Mockup B, #34),
sentence case as typed. Every string on a ribbon is Grenze Gotisch, user-typed or not, so the champion ribbon sets
the player's name in blackletter alongside "Champion:".

## Layout

Unchanged: a centred column (`max-width: 1100px`) with `--page-pad` gutters (1.5rem, then 1rem, then
0.75rem), `card-grid` at `minmax(240px, 1fr)`, and breakpoints at
700, 480 and 380px.

**Event page (Mockup B, #34).** Top to bottom: your-match card (players, mid-round), masthead + clock,
round rail (Done lilac, Live matcha with an underline, Next / After, a cut stop), banners, tabs
(Live / Standings / Players / Info; hidden when fewer than two apply), then one flow: the live board
(Table N / Bye tiles, the viewer's tile marked "You", a Standings fold beside it with a "Top N cut"
line), rounds, players, waitlist, info panels, activity. Not started puts players first; completed puts
standings first.

**Landing hero** (signed-out `/` only): a panel with the cream ribbon ("Tournament software for
everyone"), the blackletter title, a one-line pitch that names `/cparty`, a primary "Create an event"
button, and a secondary "Run it on Discord" button to `/discord-bot`. No artwork.

**The Ribbon Rule.** Every ribbon/banner cut with `--ribbon` (the hero kicker, the champion banner) is
filled with cream (`--text`), never matcha: violet on the matcha fails AA. Text on it is dark
`--on-fill` and always Grenze Gotisch (never caps). Violet may highlight a word on a ribbon (the hero's
"everyone"), under the large-text exception below. No sparkles, no underline.

## Elevation & Depth

There is no elevation. Every panel is flat, framed by its 2px `--ink` border with two inset rings
inside it (zero blur, zero offset): dusty violet (`--keyline-ring`), then black. Together they repeat the emblem heart's
fill → black → violet → black. Nothing moves on hover or press.

- **sm** `--keyline-sm` (2px violet / 3.5px ink): stat cards, round cards, banners, page
  headers, chip-sized things.
- **md** `--keyline-md` (3px violet / 5px ink): cards, panels, popovers, modals, the hero.

States:
- **Rest:** the violet ring.
- **Hover** (clickable surfaces only): the ring turns matcha (`--keyline-*-hover`) and the fill goes to
  `--bg3`. Buttons are the exception: they carry no violet ring (see Buttons) and fill matcha on hover.
  A surface you can't click has no hover state.
- **Press:** the band thickens in place (`--keyline-sm-active` 5px / 6.5px, `--keyline-md-active`
  6px / 8px). No translate.
- **Disabled:** the rest ring at reduced opacity. **Focus:** the 2px matcha `:focus-visible` outline.

**The Keyline Rule.** Violet is the ring ink; black is the outline. Every structural edge is a black
border with a violet keyline inside it, never an offset shadow, a drop shadow or a lift. Buttons are
the one exception (see Buttons).

**The Frame Rule: frames hold, ink acts.** A frame (black outline, violet keyline) means "this is a
surface", never "click me": panels, modals, banners and stat cards are framed and inert. What you can
press carries one of three signs, all visible without hover:
- **Solid fill** is a button (yellow hero, dusty violet everything else).
- **Underline** is a link.
- **A matcha glyph** makes a whole surface a target: **→** goes somewhere (event cards, mode cards),
  a **caret** opens and closes (section toggles, round headers, disclosures), a **checkbox square**
  toggles (filter chips).

Hover only confirms; it is never the sole sign. Status chips, tags and badges are soft pills with no
border and no glyph.

## Shapes

- `--radius: 0` for all structure; `--radius-pill: 999px` for status chips, tags and badges (`--radius-chip: 3px` survives only in minor spots). Avatars stay round.
- Borders: 2px `--ink` on structure, 1px `--border` inside lists.
- Clip-path tokens (in `style.css`) are the poster's cut shapes:
  - `--ribbon`: a notched banner for the hero kicker and the champion banner.
  - `--star4`, `--star5`, `--burst`, `--diamond`, `--heart`: the sparkle family, used by confetti
    (and `--star4` by the ribbon sparkles).

## Components

### Buttons
Three tiers, sentence case, Space Grotesk 700, always square.
- **Hero:** `--yellow` fill, `--on-fill` text. At most one per view (Register, Create, Save).
- **Button:** dusty violet fill (`--keyline-ring`, #8A72AD), `--on-fill` text, for every other action.
  Quiet on purpose: an event page carries many of them, and bright fills there were tiring.
- **Link:** underlined text, no frame (2px `--keyline-ring` underline, 4px offset, matcha on hover), for
  navigation-like actions (Cancel, Back, Close, Share) and the organizer's table-number chip on a pairing.
  `.text-link` is the same cream text and underline in the body font, for names inside content (event
  names in profile history, player names on /users).
- **Frame:** a plain 2px ink border around the `--fill` background; no inner line.
- **Hover:** matcha (`--accent`) fill, black text, on every tier (hero, button, danger, Discord) and on the result buttons in the Enter result modal, which rest dusty violet like `.btn`. **Press:** the border thickens inward (`inset 0 0 0 1.5px var(--ink)`). **Focus:** 2px
  `--text` outline. No lifts, no offset shadows.
- **Danger** is not a tier: a `--bg2` button with `--danger` text (dark red is unreadable on violet).
- **Discord** keeps its brand fill.

### Chips
- **Status** (`.reg-*`): soft tinted pills, no border, ~14% tint with coloured text: open / waitlist = yellow,
  in progress = matcha, done = violet (#D2B0FF text), closed = muted on `--bg3`.
- **Tags and badges:** muted text on `--bg3`, pill, no border.
- **Filter chips** (`.chip-options .chip`): the only framed chips. 2px ring border and a checkbox
  square, matcha when checked.

### Cards, inputs, navigation
These keep their structure. Cards get a `--bg2` fill with the md keyline (matcha ring and `--bg3` fill
on hover, thicker band on press, no lift), inputs a
`--bg` fill with a matcha focus, and a `--bg2` sticky header. The logo is the emblem icon followed by the
blackletter wordmark.

### Signature: the emblem
A yellow heart shield (2px black stroke inside a violet outline, black-edged) over two
cream swords (center fuller line) crossed blades-up, hilts-down
behind it, on the black ground. Source: `static/favicon.svg`. The 180px `apple-touch-icon.png` and the
multi-size `favicon.ico` are rendered from it. Keep the emblem simple enough to read at
16px: no lettering on the shield, and no more than two swords.

### Signature: sparkles
- **Ambient field.** The body background is a 260px SVG tile (opacity 0.45) of mixed four-point
  sparkles, five-point stars, diamonds and hearts in matcha, violet, yellow and white, each tilted like
  scattered confetti. It is static: no motion, no twinkle. It shows only between panels: under the
  Solid-Surfaces-Only Rule every piece of text sits on an opaque surface, so a sparkle never sits under
  a word, a name or a number.
- **Earned confetti (kept).** `burstConfetti()` fires only at the three milestones: self-registration,
  a new round with your own match in it, and a new champion. Each piece is randomly a four-point, a
  five-point, a burst, a diamond or a heart (equal odds), in the three inks plus off-white. `prefers-reduced-motion` gets the
  smaller static burst.

### Discord embed accent
Embed stripes in `discord_api.py` follow the status chips: `COLOR_OPEN` 0xF2E52E (yellow: registration open,
waitlist, a changed pairing), `COLOR_LIVE` 0xA1CA76 (matcha: registration confirmations, pairings, pairing DMs, byes), `COLOR_DONE` 0x9C57E7
(violet: reported results, finished events). A closed event card is matcha while rounds run, violet once complete.

### Transactional email (for when Resend is wired up)
Email clients drop web fonts and clip-paths, so:
- Use a table layout on `#0D0B10`, with a `#17141C` panel and a 2px black border.
- Draw the keyline as a nested cell: a 2px black border, then a 2px `#8A72AD` border, then a 2px black
  border around the content.
- Show the emblem as a hosted PNG.
- Put the title in blackletter as a hosted image, with Georgia as the live-text fallback.
- Set body text in Arial, `#F4F9E4`.
- Make the button a yellow cell (the hero tier) with `#0D0B10` bold sentence-case text.
- Leave sparkles out of email.

## Native mapping (Expo, `mobile/`)

**Decided.** This is how Gig Poster maps to native. Do not create `mobile/lib/theme.ts` yet: add it, as
below, with the first real screen that needs it.

```ts
// mobile/lib/theme.ts: mirrors DESIGN.md "Gig Poster". Keep in step with static/css/style.css :root.
export const colors = {
  bg: '#0D0B10', bg2: '#17141C', bg3: '#221E29', ink: '#000000', border: '#2C2734',
  text: '#F4F9E4', muted: '#B8B2C6',
  matcha: '#A1CA76', yellow: '#F2E52E', violet: '#9C57E7', violetText: '#D2B0FF', keylineRing: '#8A72AD',
  onFill: '#0D0B10', danger: '#FF8A5C',
} as const;

// Loaded with expo-font (useFonts) from @expo-google-fonts/grenze-gotisch, @expo-google-fonts/space-grotesk
// and @expo-google-fonts/archivo.
export const fonts = {
  display: 'GrenzeGotisch_800ExtraBold',
  label: 'SpaceGrotesk_700Bold',      // + textTransform: 'uppercase', letterSpacing: 0.5
  body: 'Archivo_400Regular',
  bodyBold: 'Archivo_700Bold',
} as const;

// Buttons: hero = colors.yellow fill, every other action = colors.keylineRing fill, both with
// colors.onFill text and a 2px ink border; pressed/hover = colors.matcha fill. Danger = bg2 fill, danger text.
export const radius = { structural: 0, pill: 999 } as const;

// The keyline is borders, not shadows (RN shadows blur and are iOS-only).
// <PosterBox> nests three Views: outer borderWidth 2 ink, then borderWidth `violet` in keylineRing (or matcha
// when pressed/hovered), then borderWidth `ink` in ink around the content. Nothing translates.
export const keyline = {
  sm: { violet: 2, ink: 1.5 },        // 2px violet / 3.5px ink total in CSS
  md: { violet: 3, ink: 2 },          // 3px violet / 5px ink
  smActive: { violet: 5, ink: 1.5 },
  mdActive: { violet: 6, ink: 2 },
} as const;

export const type = {
  title: { fontFamily: fonts.display, fontSize: 32, color: colors.text },
  section: { fontFamily: fonts.label, fontSize: 13, letterSpacing: 1.2,
             textTransform: 'uppercase' as const, color: colors.text },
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
  user string, except that ribbon text is always `fonts.display`. Never apply `textTransform: 'uppercase'`
  to `fonts.display`; ribbons are cream with `colors.onFill` text.

## Do's and Don'ts

### Do
- Put dark `--on-fill` text on every ink fill.
- Buttons follow the same three tiers (hero yellow, dusty violet button, underlined link); status chips are soft pills; frames are structure, and pressable surfaces carry a fill, an underline or a matcha glyph.
- Keep structure square and flat, with 2px black outlines and a violet keyline inside.
- Use blackletter and label caps only on app-written strings (and blackletter for all ribbon text).
- Put every piece of text on an opaque surface (Solid-Surfaces-Only Rule).
- Gate any celebration to a real, one-time milestone, and scale it down for reduced motion.

### Don't
- Don't put white text on violet (4.3:1), and don't use violet as a text colour. **Exception:** violet
  on cream is allowed for large text only (≥24px, or ≥18.66px bold; 4.0:1 meets AA large), e.g. the hero
  ribbon's "everyone" (any ribbon may use violet this way). Violet on matcha (2.3:1) is never allowed. Never for body text, labels or anything smaller.
- Don't use blur, glow, gradients, offset shadows, hover lifts or rounded panels.
- Don't use trading-card-game visual language: card frames, mana-like pips, Beleren, game-publisher terms.
- Don't animate the ambient sparkle field.
- Don't put user-typed text in Grenze Gotisch or the expanded caps (ribbons excepted: see the Ribbon Rule).
- Don't set Grenze Gotisch in all caps, ever.
