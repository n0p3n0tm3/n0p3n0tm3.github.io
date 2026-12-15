# The site skeleton

Every page of this site is written by one small program from the files in this folder.
Nobody edits `index.html` files by hand any more: change the files here, run the command, and the pages are rewritten.

The command, run from the site folder (the one that holds `_skeleton/`):

```
python3 _skeleton/build.py
```

It prints one line per page (`wrote` or `unchanged`). It writes only the listing page, and each game's home page and policy page. It never deletes anything.

To see whether the pages on disk are up to date without changing them:

```
python3 _skeleton/build.py --check
```

## What is in this folder

| File | What it holds |
|---|---|
| `site.json` | Facts used on every page: publisher name, publisher line, contact email, the listing page's title and description, and the order of the games. |
| `games/<game>/game.json` | One game's words and facts. |
| `games/<game>/privacy-body.html` | That game's policy text. The frame around it (logo, heading, date, back link, footer) is added for you. |
| `games/<game>/art.html` | Only if the game has its own drawing as the big picture (Out of Frame has one). |
| `templates/` | The three page layouts: `listing.html`, `game-home.html`, `policy.html`, and the footer they share. |
| `icons.json` | The small line icons. |
| `build.py` | The program. |

The look (colours, font, spacing) lives in one file outside this folder: `assets/site.css`.

## Add a new game

Pick a short folder name in small letters with dashes, for example `my-new-game`. It becomes the web address.

1. **Make the folder.** Copy `_skeleton/games/_example` to `_skeleton/games/my-new-game`.
2. **Fill in `game.json`.** Replace every `REPLACE-ME`. The fields are explained below.
3. **Add the logo.** Make a folder `my-new-game` in the site folder (next to `twangles`) and put `logo.png` in it. A square PNG, 512 by 512, is best.
4. **Write the policy text** in `privacy-body.html`. Keep the pattern of the example: headings, paragraphs, lists.
5. **Add the game to `site.json`.** Put `"my-new-game"` in the `games` list, where it should appear on the listing. The listing's description sentence in `site.json` names the games, so add the new name there too.
6. **Run the command** above. Then look at the three pages before publishing.

The program stops with a plain message, and writes nothing, if something is missing, misspelled, or still says `REPLACE-ME`.

## The fields in `game.json`

| Field | What it does |
|---|---|
| `name` | The game's name. Shown as the heading, on the listing card ("See …"), in the policy title and in "Back to …". |
| `page_title` | The browser tab title of the game's home page. |
| `meta_description` | The sentence search results show for the home page. Not visible on the page. |
| `pitch` | The one big sentence at the top of the home page. |
| `description` | The paragraph under it. |
| `bullets` | The list of points. One line each. |
| `bullets_in_two_columns` | Optional. `true` puts the points in two columns on wider screens, with the first point across the full width. Good for a long list. Leave it out for one column. |
| `stats` | Optional. The block of two or three facts beside the pitch. Each has `icon` (a name from `icons.json`: `grid`, `layers`, `offline`, `shield`, `mail`, `home`, `arrow-right`, `arrow-left`, `frame`), `big` (the bold words) and `small` (the small words under them). Leave `stats` out to have no block. |
| `coming_line` | Optional. The line in italics about the stores, for example "Coming to iOS and Android." Leave it out to show nothing. |
| `logo` | The logo's file name. The file sits in the game's own folder in the site, for example `my-new-game/logo.png`. |
| `logo_alt` | A short description of the logo for people who cannot see it. Used on the listing card. |
| `logo_alt_beside_name` | Optional. The description for the small logo next to the game's name on the home and policy pages. Leave it out to use `logo_alt`. Set it to `""` when the small logo is only decoration. |
| `round_logo_corners_on_listing` | Optional. `true` rounds the logo's corners on the listing card. Use it when the logo fills its whole square. |
| `card_blurb` | The sentence on the game's card on the listing page. |
| `big_picture` | The large picture on the home page. Either `{ "image": "logo.png", "alt": "what it shows" }` for a picture file in the game's site folder, or `{ "art": "art.html" }` for a drawing kept in this skeleton. |
| `policy` | The policy page's heading facts: `date_label` (for example "Effective date" or "Last updated"), `date`, optional `back_link_at_top` (`true` adds "· Back to …" after the date), and optional `note` (lines for whoever maintains the policy; hidden in the page's code, not shown to readers). |

## Good to know

- Folders in `games/` whose name starts with `_` are skipped. That is why `_example` never becomes a page.
- Everything in this folder is public on the website. Put nothing private in it.
- The policy text is used exactly as written. The publisher line and email inside it are not filled in for you.
- Pictures used by a game (logo, anything `art.html` shows) live in the game's own site folder, not here.
- No scripts, no outside fonts or files, light colours only. The program refuses to write a page that contains a script.
