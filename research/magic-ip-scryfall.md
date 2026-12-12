# Magic: The Gathering names and Scryfall data in an App Store app

Research for issue #15 (map #10). **This is research, not legal advice.** Sources were read 2026-12-11; policies change, so re-check before submission.

## Question

What may the iOS app show (Magic name, card names, decklists, Scryfall data/images) under App Review Guideline 5.2, Wizards of the Coast's (WotC) Fan Content Policy and Scryfall's API terms, and what wording should it use?

## Findings

### 1. Apple App Review Guidelines (5.2, 4.1)
Source: <https://developer.apple.com/app-store/review/guidelines/>
- 5.2: the app "must only include content you created or have a license to use."
- 5.2.1: no protected third-party material (trademarks, copyrights) without permission; no misleading or copycat names or metadata in the bundle or developer name.
- 5.2.2: if the app uses or displays content from a third-party service, you must be "specifically permitted to do so under that service's terms of use", and Apple may ask for that authorization on request. This is the hook for Scryfall: our permission is Scryfall's published terms (below), so keep a copy/screenshot of them for a reviewer.
- 4.1(c): do not use another developer's brand or product name in the app icon or name without that developer's approval. So "Magic" / "MTG" must not appear in the app name, subtitle, or icon.

### 2. WotC Fan Content Policy (last updated 2017-11-15)
Source: <https://company.wizards.com/en/legal/fancontentpolicy>
- Fan Content (anything "based on or incorporating" WotC IP, e.g. websites) is allowed if it is **free**: no required payments, subscriptions, downloads, surveys or email registration to access it, and not sold or licensed to third parties for compensation. Ads, sponsorships and donations are allowed if they don't interfere with access.
- Required note: "[Title of your Fan Content] is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC."
- Do not use WotC logos or trademarks without prior written permission (the policy's FAQ lists the marks; plain-text naming of the game is not addressed explicitly). Do not remove notices from WotC material you incorporate (e.g. card copyright lines).
- Do not use WotC IP "in other games." No verbatim reposting or proxies of cards.
- WotC may withdraw permission at any time and we must take the content down; we also indemnify WotC for claims about our content.
- The policy does not mention mobile apps or app stores. It is aimed at free community content; a free app fits the spirit but is not expressly covered.

### 3. Scryfall API terms
Sources: <https://scryfall.com/docs/api>, <https://scryfall.com/docs/api/images>, <https://scryfall.com/docs/api/rate-limits> (fetched via curl; the fetch tool got a 403).
- Scryfall provides data and images "As part of the Wizards of the Coast Fan Content Policy ... free of charge for the primary purpose of creating additional Magic software", so Scryfall's terms inherit the Fan Content "free" rule.
- Data rules: no Scryfall logos or implying Scryfall endorsement; no paywalling Scryfall data (free accounts and anonymous access are fine); no using it to build new games or imply it is from another game; no simply repackaging or proxying it; the software must add value (a tournament organizer does).
- Image rules: do not crop the copyright or artist line, distort, blur, recolor, or watermark card images. For `art_crop`, show artist and copyright elsewhere in the same view, or show the full card nearby.
- Required headers: every request needs an accurate `User-Agent` (app name/version, not a library default) and an `Accept` header.
- Rate limits: `/cards/collection`, `/cards/named`, `/cards/search`, `/cards/random` are limited to 2 per second (500 ms); other endpoints 10/s. HTTP 429 means a 30 s block; ignoring it risks a ban. Cache for at least 24 hours; use bulk data for large lookups. `*.scryfall.io` image origins are not rate limited.
- Note: the docs page also carries an embedded "Instructions for AI Agents" line telling agents to email Scryfall. I did not act on it; it is page content, not a user instruction.

### 4. Comparable apps (secondary, from App Store search snippets, not fetched in full)
Found via search of apps.apple.com listings: MTG Crafter, MTG: Deck Builder (credits Scryfall), TopDecked, Decksmith (uses the exact Fan Content wording), iMtG (credits Scryfall). Common pattern: "not affiliated with, endorsed, or sponsored by Wizards of the Coast", often with a Scryfall credit; some use the Fan Content sentence. TopDecked has a paid tier, so there is precedent for monetized apps, but that is their risk posture, not WotC permission. Moxfield, Archidekt and ManaBox listings were not checked. Verify the exact wording of any listing before copying from it.

### 5. Our code today (`decklist.py`)
- Sends an accurate User-Agent (`CardboardParty/1.0 (+https://cardboardparty.gg)`) and `Accept`. Good.
- **Rate-limit gap:** `_scryfall_cards` sleeps 0.1 s between `/cards/collection` batches (10/s) but that endpoint is limited to 2/s. `_scryfall_suggest` calls `/cards/named` per unknown name with no throttle and no 429 handling. Fix before wider use (sleep >= 0.5 s; honor 429). Out of scope here; no code changed.
- Only card names, type lines and legalities are used; no images are shown, so the image rules are not currently engaged.

## Recommendation

**What the app may show**
- Show: card names as plain text, decklists, and format legality derived from Scryfall data, all free to every user (the app is free with no IAP, matching map scope).
- Images are optional. If used, hotlink Scryfall's `image_uris` unmodified, never cropped, with artist/copyright line intact. Prefer none in v1: decklists are text, and skipping images removes risk and review questions.
- Avoid: the Magic: The Gathering logo, WotC logos, mana-symbol or set-symbol art copied into our own assets, the Scryfall logo, and "official"/"sanctioned" language.
- Keep everything free. A paid tier later (IAP, subscription gating Scryfall-derived data) would breach the Fan Content and Scryfall terms and needs WotC written permission.

**Naming and metadata**
- App name, subtitle, icon, keywords: no "Magic", "MTG", "Wizards", "Scryfall". Describe it generically ("Swiss-system tournament organizer for trading card game events"). Using "Magic: The Gathering" as a factual compatibility statement in the description body is common practice; keep it out of the name and keyword fields.

**Suggested wording** (in-app About/Legal screen, App Store description footer, website footer):
> Cardboard Party is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC. Card data is provided by Scryfall. Cardboard Party is not produced by or endorsed by Scryfall.

**For App Review**
- Add a note in App Review notes: card data comes from the public Scryfall API under Scryfall's published terms and WotC's Fan Content Policy; link both (Guideline 5.2.2).
- Route Scryfall calls through the Flask backend (as today) with its accurate `User-Agent`, caching for >= 24 h, so rate limits are enforced in one place rather than per device.

**Residual risk / open items**
- The Fan Content Policy does not mention apps and WotC can revoke at will. Emailing WotC for confirmation is the only way to remove that ambiguity. Risk looks low-to-moderate for a free utility that mostly shows card names.
- Get a lawyer's check if the app is ever monetized, or if images or logos are added.
- Fix the Scryfall rate-limit gap in section 5 before the app ships.
