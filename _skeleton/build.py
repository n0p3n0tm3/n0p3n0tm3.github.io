#!/usr/bin/env python3
"""Build the site's pages from the skeleton.

    python3 _skeleton/build.py            write the pages
    python3 _skeleton/build.py --check    write nothing; say whether the pages on disk match

Reads site.json, icons.json, templates/ and every games/<slug>/ folder next to this
file (folders whose name starts with "_" are skipped). Writes, in the site folder:

    index.html                      the listing of all games
    <slug>/index.html               each game's home page
    <slug>/privacy/index.html       each game's policy page

It only ever writes those files. It never deletes anything, and it refuses to write
outside the site folder. Running it twice gives exactly the same files.
Needs Python 3 and nothing else. See README.md for how to add a game.
"""
import json
import re
import struct
import sys
from pathlib import Path

SKELETON = Path(__file__).resolve().parent
SITE_ROOT = SKELETON.parent
RESERVED = {"assets", "privacy"}
PLACEHOLDER = "REPLACE-ME"
SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
GAME_FIELDS = {
    "name", "page_title", "meta_description", "pitch", "description", "bullets", "bullets_in_two_columns",
    "stats", "coming_line", "logo", "logo_alt", "logo_alt_beside_name", "round_logo_corners_on_listing",
    "card_blurb", "big_picture", "policy",
}


class Problem(Exception):
    """Something in the skeleton needs fixing. The message says what and where."""


# ---------------------------------------------------------------- reading files

def rel(path):
    try:
        return path.relative_to(SITE_ROOT).as_posix()
    except ValueError:
        return path.name


def read_text(path):
    if not path.is_file():
        raise Problem("Missing file: %s" % rel(path))
    return path.read_text(encoding="utf-8")


def read_json(path):
    try:
        data = json.loads(read_text(path))
    except json.JSONDecodeError as err:
        raise Problem("%s is not valid JSON (line %d: %s). A missing comma or quote is the usual cause."
                      % (rel(path), err.lineno, err.msg))
    if not isinstance(data, dict):
        raise Problem("%s must start with { and end with }." % rel(path))
    return data


def png_size(path):
    """Width and height of a PNG, read from its first bytes."""
    if not path.is_file():
        raise Problem("Missing picture: %s" % rel(path))
    with path.open("rb") as handle:
        head = handle.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise Problem("%s is not a PNG picture. Save it as a .png file." % rel(path))
    return struct.unpack(">II", head[16:24])


# ---------------------------------------------------------------- tiny templates
#
#   {{key}}                    the value, made safe for HTML
#   {{{key}}}                  the value as it is (for HTML kept in the skeleton)
#   {{#if key}}..{{else}}..{{/if}}     a part that appears only when the value is there
#   {{#each key}}..{{/each}}   repeat for every item; {{this}} is the item itself
#   {{> file.html}}            drop in another template file
#   key may have dots: site.contact_email, policy.date

TAG = re.compile(r"\{\{\{\s*(?P<raw>[^{}]+?)\s*\}\}\}|\{\{\s*(?P<tag>[^{}]+?)\s*\}\}")
OWN_LINE = re.compile(r"^[ \t]*(\{\{\s*(?:[#/>][^{}]*|else)\s*\}\})[ \t]*\n", re.M)


def escape(value):
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def load_template(name, seen=()):
    if name in seen:
        raise Problem("Template %s includes itself." % name)
    text = read_text(SKELETON / "templates" / name)
    text = OWN_LINE.sub(lambda m: m.group(1), text)

    def include(match):
        tag = match.group("tag")
        if tag and tag.startswith(">"):
            return load_template(tag[1:].strip(), seen + (name,))
        return match.group(0)

    return TAG.sub(include, text)


def parse(text, name):
    """Turn template text into a tree of ('text'|'var'|'raw'|'if'|'each', ...) nodes."""
    root = []
    stack = [("root", None, root, None)]  # kind, key, current list, node
    pos = 0
    for match in TAG.finditer(text):
        if match.start() > pos:
            stack[-1][2].append(("text", text[pos:match.start()]))
        pos = match.end()
        raw, tag = match.group("raw"), match.group("tag")
        if raw is not None:
            stack[-1][2].append(("raw", raw))
        elif tag.startswith("#"):
            parts = tag[1:].split()
            if len(parts) != 2 or parts[0] not in ("if", "each"):
                raise Problem("Template %s: cannot read {{%s}}." % (name, tag))
            node = [parts[0], parts[1], [], []]
            stack[-1][2].append(node)
            stack.append((parts[0], parts[1], node[2], node))
        elif tag == "else":
            kind, key, _, node = stack[-1]
            if kind != "if":
                raise Problem("Template %s: {{else}} outside {{#if}}." % name)
            stack[-1] = (kind, key, node[3], node)
        elif tag.startswith("/"):
            kind = stack[-1][0]
            if kind == "root" or tag[1:].strip() != kind:
                raise Problem("Template %s: {{%s}} does not close anything." % (name, tag))
            stack.pop()
        else:
            stack[-1][2].append(("var", tag))
    if len(stack) != 1:
        raise Problem("Template %s: {{#%s %s}} is never closed." % (name, stack[-1][0], stack[-1][1]))
    root.append(("text", text[pos:]))
    return root


MISSING = object()


def lookup(key, scopes):
    first, _, rest = key.partition(".")
    for scope in reversed(scopes):
        if isinstance(scope, dict) and first in scope:
            value = scope[first]
            for part in rest.split(".") if rest else ():
                if not isinstance(value, dict) or part not in value:
                    return MISSING
                value = value[part]
            return value
    return MISSING


def render(nodes, scopes, name):
    out = []
    for node in nodes:
        kind = node[0]
        if kind == "text":
            out.append(node[1])
        elif kind in ("var", "raw"):
            value = lookup(node[1], scopes)
            if value is MISSING or value is None or isinstance(value, (dict, list)):
                raise Problem("Template %s asks for '%s', which is not filled in." % (name, node[1]))
            out.append(escape(value) if kind == "var" else str(value))
        elif kind == "if":
            value = lookup(node[1], scopes)
            there = value is not MISSING and bool(value)
            out.append(render(node[2] if there else node[3], scopes, name))
        elif kind == "each":
            value = lookup(node[1], scopes)
            if value is MISSING:
                continue
            for item in value:
                out.append(render(node[2], scopes + [{"this": item}] + ([item] if isinstance(item, dict) else []), name))
    return "".join(out)


def fill(template_name, data):
    return render(parse(load_template(template_name), template_name), [data], template_name)


# ---------------------------------------------------------------- the games

def need_text(game, key, where, allow_empty=False):
    value = game.get(key)
    if not isinstance(value, str) or (not value.strip() and not allow_empty):
        raise Problem("%s: \"%s\" is missing or empty." % (where, key))
    return value


def plain_file_name(value, where, key):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", value):
        raise Problem("%s: \"%s\" must be a plain file name such as logo.png (no folders)." % (where, key))
    return value


def load_game(slug, icons):
    folder = SKELETON / "games" / slug
    where = rel(folder / "game.json")
    game = read_json(folder / "game.json")
    unknown = sorted(set(game) - GAME_FIELDS)
    if unknown:
        raise Problem("%s: unknown field \"%s\". Check the spelling against the README." % (where, unknown[0]))
    game["slug"] = slug

    for key in ("name", "page_title", "meta_description", "pitch", "description", "logo_alt", "card_blurb"):
        need_text(game, key, where)
    if "coming_line" in game:
        need_text(game, "coming_line", where)
    game.setdefault("logo_alt_beside_name", game["logo_alt"])
    need_text(game, "logo_alt_beside_name", where, allow_empty=True)

    bullets = game.get("bullets")
    if not isinstance(bullets, list) or not bullets or not all(isinstance(b, str) and b.strip() for b in bullets):
        raise Problem("%s: \"bullets\" must be a list of at least one line of text." % where)

    stats = game.get("stats", [])
    if not isinstance(stats, list):
        raise Problem("%s: \"stats\" must be a list (or leave it out)." % where)
    for stat in stats:
        if not isinstance(stat, dict) or not all(isinstance(stat.get(k), str) and stat[k] for k in ("icon", "big", "small")):
            raise Problem("%s: every item in \"stats\" needs \"icon\", \"big\" and \"small\"." % where)
        if stat["icon"] not in icons:
            raise Problem("%s: there is no icon called \"%s\". The icons are: %s."
                          % (where, stat["icon"], ", ".join(sorted(icons))))
        stat["icon_shapes"] = icons[stat["icon"]]

    logo = plain_file_name(game.get("logo"), where, "logo")
    game["logo_width"], game["logo_height"] = png_size(SITE_ROOT / slug / logo)

    picture = game.get("big_picture")
    if not isinstance(picture, dict) or ("image" in picture) == ("art" in picture):
        raise Problem("%s: \"big_picture\" needs either \"image\" (with \"alt\") or \"art\", not both." % where)
    if "image" in picture:
        image = plain_file_name(picture["image"], where, "big_picture.image")
        if not isinstance(picture.get("alt"), str) or not picture["alt"].strip():
            raise Problem("%s: \"big_picture\" needs \"alt\", a short description of the picture." % where)
        game["big_picture_width"], game["big_picture_height"] = png_size(SITE_ROOT / slug / image)
    else:
        art = read_text(folder / plain_file_name(picture["art"], where, "big_picture.art"))
        styles = re.findall(r"<style>\n?(.*?)\n?</style>\n?", art, re.S)
        game["art_style"] = "\n".join(styles)
        game["art"] = re.sub(r"<style>.*?</style>\n?", "", art, flags=re.S).rstrip("\n")
        if not game["art"].strip():
            raise Problem("%s is empty." % rel(folder / picture["art"]))

    policy = game.get("policy")
    if not isinstance(policy, dict):
        raise Problem("%s: \"policy\" is missing." % where)
    for key in ("date_label", "date"):
        need_text(policy, key, where + " (policy)")
    note = policy.get("note", [])
    if not isinstance(note, list) or not all(isinstance(line, str) and "--" not in line for line in note):
        raise Problem("%s: policy \"note\" must be a list of lines, without \"--\" in them." % where)
    game["privacy_body"] = read_text(folder / "privacy-body.html").rstrip("\n")
    if not game["privacy_body"].strip():
        raise Problem("%s is empty. Write the policy text first." % rel(folder / "privacy-body.html"))
    return game


def load_everything():
    site = read_json(SKELETON / "site.json")
    for key in ("publisher_name", "publisher_line", "contact_email", "listing_title", "listing_description"):
        need_text(site, key, "_skeleton/site.json")
    order = site.get("games")
    if not isinstance(order, list) or not order or not all(isinstance(s, str) for s in order):
        raise Problem("_skeleton/site.json: \"games\" must list the game folders, in the order to show them.")
    if len(set(order)) != len(order):
        raise Problem("_skeleton/site.json: \"games\" names the same game twice.")
    for slug in order:
        if not SLUG.fullmatch(slug) or slug in RESERVED:
            raise Problem("_skeleton/site.json: \"%s\" in \"games\" is not a usable folder name. Use small letters, "
                          "numbers and dashes, for example my-new-game." % slug)

    games_dir = SKELETON / "games"
    found = sorted(p.name for p in games_dir.iterdir()
                   if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "game.json").is_file())
    for slug in found:
        if not SLUG.fullmatch(slug) or slug in RESERVED:
            raise Problem("The folder name games/%s cannot be used. Use small letters, numbers and dashes, "
                          "for example my-new-game." % slug)
        if slug not in order:
            raise Problem("The game \"%s\" has a folder but is not in the \"games\" list in _skeleton/site.json. "
                          "Add it there, where it should appear on the listing." % slug)
    for slug in order:
        if slug not in found:
            raise Problem("_skeleton/site.json lists \"%s\", but there is no _skeleton/games/%s/game.json." % (slug, slug))

    icons = read_json(SKELETON / "icons.json")
    games = {slug: load_game(slug, icons) for slug in found}
    return site, icons, games, order


def build_pages():
    """Return {path inside the site: page text}, in a fixed order."""
    site, icons, games, order = load_everything()
    shared = {"site": site, "icons": icons}
    pages = {}
    pages["index.html"] = fill("listing.html", dict(shared, games=[games[slug] for slug in order]))
    for slug in order:
        data = dict(games[slug], **shared)
        pages["%s/index.html" % slug] = fill("game-home.html", data)
        pages["%s/privacy/index.html" % slug] = fill("policy.html", data)
    for path, text in pages.items():
        if PLACEHOLDER in text:
            raise Problem("%s would still contain the placeholder %s. Replace every %s in that game's "
                          "game.json and privacy-body.html first." % (path, PLACEHOLDER, PLACEHOLDER))
        lowered = text.lower()
        if "<script" in lowered or "@import" in lowered:
            raise Problem("%s would contain a script or an @import. The site allows neither." % path)
    return pages


# ---------------------------------------------------------------- writing

def safe_target(path_in_site):
    """The full path to write, or a Problem if it would land outside the site folder."""
    target = SITE_ROOT / path_in_site
    resolved = target.resolve()
    try:
        inside = resolved.relative_to(SITE_ROOT)
    except ValueError:
        raise Problem("Refusing to write %s: it is outside the site folder." % path_in_site)
    if inside.parts[0].startswith((".", "_")) or inside.parts[0] in RESERVED or inside.name != "index.html":
        raise Problem("Refusing to write %s: only the pages themselves are written." % path_in_site)
    if resolved.exists() and not resolved.is_file():
        raise Problem("Refusing to write %s: something that is not a file is in the way." % path_in_site)
    return resolved


def on_disk(target):
    return target.read_bytes() if target.is_file() else None


def main(argv):
    args = argv[1:]
    if args not in ([], ["--check"]):
        print("Usage: python3 _skeleton/build.py [--check]")
        return 2
    check = bool(args)
    try:
        pages = build_pages()
        targets = [(path, safe_target(path), text.encode("utf-8")) for path, text in pages.items()]
    except Problem as problem:
        print("STOPPED. Nothing was written.")
        print(str(problem))
        return 1

    if check:
        different = 0
        for path, target, wanted in targets:
            current = on_disk(target)
            if current == wanted:
                print("matches    %s" % path)
            else:
                different += 1
                print("%s  %s" % ("MISSING  " if current is None else "DIFFERENT", path))
        if different:
            print("CHECK FAILED: %d of %d pages do not match the skeleton. Nothing was written." % (different, len(targets)))
            return 1
        print("CHECK PASSED: all %d pages match the skeleton. Nothing was written." % len(targets))
        return 0

    for path, target, wanted in targets:
        if on_disk(target) == wanted:
            print("unchanged  %s" % path)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(wanted)
            print("wrote      %s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
