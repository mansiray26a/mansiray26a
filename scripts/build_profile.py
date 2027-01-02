#!/usr/bin/env python3
"""Generate a self-contained animated GitHub profile from CONFIG and public API data."""

from __future__ import annotations

import base64
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import Image, ImageFont


# Edit this block, then run: python scripts/build_profile.py
CONFIG = {
    "name": "Mansi Ray",
    "username": "mansiray26a",
    "role": "Software Engineer",
    "location": "",
    "pitch": "Software engineer building practical web products, security tools, and digital-forensics apps.",
    "roles": ["Software Engineer"],
    "build_items": [
        "Campus Q&A platforms",
        "College library tools",
        "Image forensics and similarity",
        "Phishing and study apps",
    ],
    "interests": ["Hackathons", "Research", "Sketching"],
    "main_field": "Software Engineering",
    "stack_override": [],
    "project_repos": ["Threatlens", "PIXELTRACE", "campusquery", "BookFlow", "Wooddyyy"],
    "project_summaries": {
        "Threatlens": "Phishing URL, domain, and message-risk analysis with transparent scoring.",
        "PIXELTRACE": "React and FastAPI digital forensics for exact-duplicate and visually similar image review.",
        "campusquery": "College-specific Q&A and knowledge sharing with answers, votes, reputation, and moderation.",
        "BookFlow": "Full-stack college library management for catalogs, circulation, waitlists, and analytics.",
        "Wooddyyy": "Study planning and quizzes with branching plans, timetables, and progress tracking.",
    },
    "achievements": [],
    "linkedin": "",
    "email": "",
    "portfolio": "",
    "theme": {
        "background": "#fff7fa",
        "surface": "#ffffff",
        "raised": "#fff0f4",
        "line": "#f0ccd7",
        "text": "#3a1522",
        "muted": "#845c6b",
        "primary": "#d94678",
        "secondary": "#e11d48",
    },
    "portrait_path": "id.png",
}

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
VENDOR = ASSETS / "profile-vendor"
LICENSES = ROOT / "LICENSES"
THEME = CONFIG["theme"]
PRIMARY = THEME["primary"]
SECONDARY = THEME["secondary"]
TEXT_COLOR = THEME["text"]
MUTED = THEME["muted"]
LINE = THEME["line"]
SURFACE = THEME["surface"]
RAISED = THEME["raised"]
SVG_WIDTH = 1000
ICON_SLUGS = {
    "C": "c",
    "CSS": "css3",
    "HTML": "html5",
    "JavaScript": "javascript",
    "Python": "python",
    "TypeScript": "typescript",
}
FONT_URLS = {
    "space": "https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/SpaceGrotesk%5Bwght%5D.ttf",
    "mono": "https://raw.githubusercontent.com/google/fonts/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
}
LICENSE_URLS = {
    "SPACE-GROTESK-OFL.txt": "https://raw.githubusercontent.com/google/fonts/main/ofl/spacegrotesk/OFL.txt",
    "JETBRAINS-MONO-OFL.txt": "https://raw.githubusercontent.com/google/fonts/main/ofl/jetbrainsmono/OFL.txt",
    "SIMPLE-ICONS-LICENSE.md": "https://raw.githubusercontent.com/simple-icons/simple-icons/develop/LICENSE.md",
}
NS = "{http://www.w3.org/2000/svg}"


def fetch(url: str, accept: str = "*/*") -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "profile-readme-generator", "Accept": accept},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not fetch required profile data from {url}: {exc}") from exc


def ensure_vendor_files() -> tuple[Path, Path]:
    VENDOR.mkdir(parents=True, exist_ok=True)
    LICENSES.mkdir(parents=True, exist_ok=True)
    font_paths = []
    for key, url in FONT_URLS.items():
        path = VENDOR / f"{key}.ttf"
        if not path.exists():
            path.write_bytes(fetch(url))
        font_paths.append(path)
    for filename, url in LICENSE_URLS.items():
        path = LICENSES / filename
        if not path.exists():
            path.write_bytes(fetch(url))
    return font_paths[0], font_paths[1]


def api_snapshot() -> tuple[dict, list[dict], str]:
    username = urllib.parse.quote(CONFIG["username"], safe="")
    headers = "application/vnd.github+json"
    profile = json.loads(
        fetch(f"https://api.github.com/users/{username}", headers).decode("utf-8")
    )
    repos = json.loads(
        fetch(
            f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed",
            headers,
        ).decode("utf-8")
    )
    if profile.get("login", "").casefold() != CONFIG["username"].casefold():
        raise RuntimeError("The GitHub API response did not match CONFIG['username'].")
    read_date = datetime.now(timezone.utc).date().isoformat()
    return profile, repos, read_date


def readme_summary(repo: dict) -> str:
    url = f"https://api.github.com/repos/{CONFIG['username']}/{urllib.parse.quote(repo['name'], safe='')}/readme"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "profile-readme-generator",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return ""
        raise RuntimeError(f"Could not read the public README for {repo['name']}: {exc}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError(f"Could not read the public README for {repo['name']}: {exc}") from exc
    if data.get("encoding") != "base64":
        raise RuntimeError(f"Unexpected README encoding for {repo['name']}.")
    markdown = base64.b64decode(data["content"]).decode("utf-8", errors="replace")
    markdown = re.sub(r"```[\s\S]*?```", " ", markdown)
    markdown = re.sub(r"<!--[\s\S]*?-->", " ", markdown)
    markdown = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", markdown)
    markdown = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", markdown)
    markdown = re.sub(r"<[^>]+>", " ", markdown)
    markdown = re.sub(r"(?m)^\s*(?:[-*_]{3,}|#+|>\s*|[-*]\s*)", " ", markdown)
    markdown = re.sub(r"[`*_#>|]", " ", markdown)
    markdown = re.sub(r"\s+", " ", markdown).strip()
    if not markdown:
        return ""
    sentence = re.search(r".{120,}?[.!?](?:\s|$)", markdown)
    if sentence:
        return sentence.group(0).strip()[:420]
    return markdown[:420].rstrip()


def xml_text(value: object) -> str:
    return html.escape(str(value), quote=True)


def download_icon(language: str) -> str | None:
    slug = ICON_SLUGS.get(language)
    if not slug:
        return None
    path = VENDOR / f"simpleicon-{slug}.svg"
    if not path.exists():
        path.write_bytes(fetch(f"https://cdn.jsdelivr.net/npm/simple-icons@14.15.0/icons/{slug}.svg"))
    root = ET.fromstring(path.read_bytes())
    paths = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] == "path" and node.get("d"):
            paths.append(node.get("d"))
    return " ".join(paths) if paths else None


def subset_font(path: Path, characters: set[int]) -> str:
    font = TTFont(path)
    options = subset.Options()
    options.name_IDs = [1, 2, 4, 6]
    options.name_legacy = True
    options.name_languages = ["*"]
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=characters)
    subsetter.subset(font)
    buffer = BytesIO()
    font.save(buffer)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def svg_start(
    name: str,
    description: str,
    height: int,
    font_space: str,
    font_mono: str,
) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}" role="img" aria-labelledby="title desc">
<title id="title">{xml_text(name)}</title>
<desc id="desc">{xml_text(description)}</desc>
<defs>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{THEME['primary']}"/><stop offset="1" stop-color="{THEME['secondary']}"/></linearGradient>
  <linearGradient id="stripFadeGradient" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="black"/><stop offset=".08" stop-color="white"/><stop offset=".92" stop-color="white"/><stop offset="1" stop-color="black"/></linearGradient>
  <radialGradient id="blueglow"><stop stop-color="{THEME['primary']}" stop-opacity=".13"/><stop offset="1" stop-color="{THEME['primary']}" stop-opacity="0"/></radialGradient>
  <radialGradient id="skyglow"><stop stop-color="{THEME['secondary']}" stop-opacity=".12"/><stop offset="1" stop-color="{THEME['secondary']}" stop-opacity="0"/></radialGradient>
  <pattern id="grid" width="36" height="36" patternUnits="userSpaceOnUse"><path d="M36 0H0V36" fill="none" stroke="{THEME['line']}" stroke-opacity=".22" stroke-width="1"/></pattern>
  <style>
    @font-face{{font-family:Space;src:url(data:font/ttf;base64,{font_space}) format('truetype');font-weight:100 900}}
    @font-face{{font-family:JetBrains;src:url(data:font/ttf;base64,{font_mono}) format('truetype');font-weight:100 900}}
    .bg{{fill:{THEME['background']}}} .ink{{fill:{THEME['text']}}} .muted{{fill:{THEME['muted']}}}
    .head{{font-family:Space, sans-serif;font-weight:700}} .body{{font-family:Space, sans-serif;font-weight:450}}
    .mono{{font-family:JetBrains, monospace;letter-spacing:1px}} .edge{{stroke:url(#edge);stroke-width:2;fill:{THEME['background']}}}
    .glow{{animation:breathe 7s ease-in-out infinite alternate}} .drift{{animation:drift 18s linear infinite}}
    .marquee{{animation:marquee 20s linear infinite}}
    .orbit-motion{{display:inline}}
    .interest-dot{{opacity:1;animation:cycle 9s ease-in-out infinite}}
    .swing{{transform-box:fill-box;transform-origin:top center;animation:swing 6s ease-in-out infinite}}
    .pulse{{stroke-dasharray:12 20;animation:pulse 2.4s linear infinite}}
    .spark{{animation:spark 3s ease-in-out infinite alternate}}
    @keyframes breathe{{to{{opacity:.45;transform:scale(1.12)}}}}
    @keyframes drift{{to{{transform:rotate(360deg)}}}}
    @keyframes marquee{{from{{transform:translate(205px,425px)}}to{{transform:translate(-515px,425px)}}}}
    @keyframes cycle{{0%,100%{{opacity:.35}}35%{{opacity:1}}}}
    @keyframes swing{{0%,100%{{transform:rotate(-2deg)}}50%{{transform:rotate(2deg)}}}}
    @keyframes pulse{{to{{stroke-dashoffset:-64}}}}
    @keyframes spark{{to{{opacity:.3}}}}
    @media(prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;scroll-behavior:auto!important}} .orbit-motion{{display:none}}}}
  </style>
  <clipPath id="portraitClip" clipPathUnits="objectBoundingBox"><rect x="0" y="0" width="1" height="1" rx=".08"/></clipPath>
  <clipPath id="stripClip" clipPathUnits="userSpaceOnUse"><rect x="205" y="385" width="741" height="62" rx="12"/></clipPath>
  <mask id="stripFade" maskUnits="userSpaceOnUse" x="205" y="385" width="741" height="62"><rect x="205" y="385" width="741" height="62" fill="url(#stripFadeGradient)"/></mask>
</defs>
<rect x="1" y="1" width="998" height="{height - 2}" rx="18" class="edge"/>
<rect x="4" y="4" width="992" height="{height - 8}" rx="15" class="bg"/>
<rect x="4" y="4" width="992" height="{height - 8}" rx="15" fill="url(#grid)" opacity=".42"/>
<path d="M26 5H238" stroke="{THEME['primary']}" stroke-width="3"/><path d="M238 5H286" stroke="{THEME['secondary']}" stroke-width="3"/>
<ellipse cx="72" cy="8" rx="270" ry="145" fill="url(#blueglow)" class="glow"/>
<ellipse cx="960" cy="{height - 8}" rx="290" ry="190" fill="url(#skyglow)" class="glow"/>
"""


def svg_end() -> str:
    return "</svg>\n"


def text(
    x: float,
    y: float,
    value: object,
    size: int = 32,
    color: str | None = None,
    font: str = "body",
    weight: int | None = None,
    extra: str = "",
) -> str:
    color = color or THEME["text"]
    weight_attr = f' font-weight="{weight}"' if weight else ""
    return (
        f'<text x="{x}" y="{y}" class="{font}" fill="{color}" '
        f'font-size="{size}"{weight_attr} {extra}>{xml_text(value)}</text>'
    )


def wrap_text(value: str, font_path: Path, font_size: int, max_width: float) -> list[str]:
    font = ImageFont.truetype(str(font_path), font_size)
    lines: list[str] = []
    current = ""
    for word in value.split():
        candidate = f"{current} {word}".strip()
        if current and font.getlength(candidate) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def rounded_card(x: int, y: int, width: int, height: int, radius: int = 18) -> str:
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" '
        f'fill="{THEME["surface"]}" stroke="{THEME["line"]}" stroke-width="1.5"/>'
    )


def image_data(path: Path) -> str:
    if not path.is_file():
        raise FileNotFoundError(f"Portrait not found: {path}")
    with Image.open(path) as source:
        image = source.convert("RGBA")
        image.thumbnail((330, 370), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="PNG", optimize=True)
    return base64.b64encode(output.getvalue()).decode("ascii")


def icon(language: str, x: int, y: int, size: int, paths: dict[str, str]) -> str:
    path = paths.get(language)
    if not path:
        return (
            f'<circle cx="{x + size // 2}" cy="{y + size // 2}" r="{size // 2}" '
            f'fill="{THEME["raised"]}" stroke="{THEME["line"]}"/>'
        )
    return (
        f'<svg x="{x}" y="{y}" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'aria-hidden="true"><path fill="{THEME["text"]}" d="' + xml_text(path) + '"/></svg>'
    )


def create_panels(
    profile: dict,
    repos: list[dict],
    read_date: str,
    fonts: tuple[Path, Path],
    icon_paths: dict[str, str],
    portrait: str,
) -> dict[str, str]:
    all_strings = [json.dumps(CONFIG, ensure_ascii=False), json.dumps(profile, ensure_ascii=False)]
    all_strings.extend(json.dumps(repo, ensure_ascii=False) for repo in repos)
    chars = set(range(32, 127)) | {ord(char) for value in all_strings for char in value}
    chars.update(ord(char) for char in "—·→×…")
    font_space = subset_font(fonts[0], chars)
    font_mono = subset_font(fonts[1], chars)
    output: dict[str, str] = {}
    first, *last_parts = CONFIG["name"].strip().split()
    last = " ".join(last_parts)
    last = last or first
    location = f" · {CONFIG['location']}" if CONFIG["location"].strip() else ""
    roles = [role for role in CONFIG["roles"] if role]
    role_spans = "".join(
        f'<tspan x="66" class="role-cycle role-{index}">{xml_text(role)}</tspan>'
        for index, role in enumerate(roles)
    )
    if len(roles) == 1:
        role_css = ".role-0{opacity:1}"
        role_keyframes = ""
    else:
        role_css = "".join(
            f".role-{index}{{opacity:{1 if index == 0 else 0};animation:role{index} 9s infinite}}"
            for index in range(len(roles))
        )
        role_keyframes = "".join(
            f"@keyframes role{index}{{0%,{index * 100 // len(roles)}%{{opacity:0}}"
            f"{index * 100 // len(roles) + 2}%,{(index + 1) * 100 // len(roles) - 2}%{{opacity:1}}"
            f"{(index + 1) * 100 // len(roles)}%,100%{{opacity:0}}}}"
            for index in range(len(roles))
        )
    pitch_size = 22
    pitch_lines = wrap_text(CONFIG["pitch"], fonts[0], pitch_size, 555)
    extra_pitch_lines = max(0, len(pitch_lines) - 2)
    chip_y = 413 + extra_pitch_lines * 27
    hero = svg_start(
        "Introduction",
        f"{CONFIG['name']}, {CONFIG['role']}. {CONFIG['pitch']}",
        470 + extra_pitch_lines * 27,
        font_space,
        font_mono,
    )
    hero = hero.replace("</style>", f"{role_css}{role_keyframes}</style>")
    hero += f'<circle cx="805" cy="228" r="205" fill="none" stroke="{LINE}" stroke-width="2" stroke-dasharray="2 12" class="drift"/>'
    hero += '<circle cx="805" cy="228" r="178" fill="url(#blueglow)" class="glow"/>'
    hero += text(64, 43, "01 — INTRO", 22, PRIMARY, "mono")
    hero += text(64, 82, "hi there, I'm", 39, MUTED, "mono")
    first_size = 95 if len(first) < 8 else max(60, int(95 * 7 / len(first)))
    last_size = 90 if len(last) < 8 else max(57, int(90 * 7 / len(last)))
    hero += text(60, 184, first, first_size, TEXT_COLOR, "head")
    hero += text(60, 275, last, last_size, PRIMARY, "head")
    dot_x = min(535, 65 + len(last) * last_size * 0.57)
    hero += f'<circle cx="{dot_x}" cy="246" r="9" fill="{SECONDARY}"/>'
    hero += f'<text x="66" y="326" class="body ink" font-size="35">{role_spans}</text>'
    for index, line in enumerate(pitch_lines):
        hero += text(66, 358 + index * 27, line, pitch_size, MUTED, "body")
    hero += rounded_card(64, chip_y, 265, 44, 20)
    hero += text(83, chip_y + 31, CONFIG["role"], 21, TEXT_COLOR, "mono")
    hero += rounded_card(344, chip_y, 270, 44, 20)
    hero += text(363, chip_y + 31, f"@{CONFIG['username']}{location}", 23, TEXT_COLOR, "mono")
    hero += (
        f'<g transform="translate(646 42)"><image href="data:image/png;base64,{portrait}" '
        'x="0" y="0" width="330" height="370" preserveAspectRatio="xMidYMid meet" '
        'clip-path="url(#portraitClip)"/></g>'
    )
    hero += svg_end()
    output["hero.svg"] = hero

    about = svg_start(
        "About and interests",
        "Four editable things to build, three editable interests, and a keyword strip.",
        475,
        font_space,
        font_mono,
    )
    about += text(54, 74, "02 — ABOUT / LIFE", 25, PRIMARY, "mono")
    about += text(54, 134, "What I build", 55, TEXT_COLOR, "head")
    for index, item in enumerate(CONFIG["build_items"][:4]):
        y = 198 + index * 56
        about += text(58, y, f"{index + 1:02d}", 25, SECONDARY, "mono")
        about += text(114, y, item, 30, TEXT_COLOR, "body")
    about += rounded_card(625, 103, 322, 267, 24)
    about += text(657, 146, "INTERESTS", 23, PRIMARY, "mono")
    for index, item in enumerate(CONFIG["interests"][:3]):
        y = 210 + index * 60
        about += (
            f'<circle cx="666" cy="{y - 10}" r="5" fill="{SECONDARY}" '
            f'class="interest-dot" style="animation-delay:{-index * 3}s"/>'
        )
        about += text(688, y, item, 29, TEXT_COLOR, "body")
    about += text(55, 425, "KEYWORDS", 20, MUTED, "mono")
    about += '<g clip-path="url(#stripClip)" mask="url(#stripFade)"><g class="marquee" transform="translate(205 425)">'
    keywords = ["SOFTWARE", "ENGINEERING", "CLEAN CODE", "OPEN SOURCE"]
    for repeat in range(2):
        for index, keyword in enumerate(keywords):
            x = repeat * 720 + index * 180
            about += text(x, 0, keyword, 22, PRIMARY if index % 2 == 0 else MUTED, "mono")
    about += "</g></g>" + svg_end()
    output["about-life.svg"] = about

    languages = CONFIG["stack_override"] or sorted(
        {repo.get("language") for repo in repos if repo.get("language")}
    )
    stack_language_counts = Counter(repo.get("language") for repo in repos if repo.get("language"))
    logo_languages = [
        language
        for language in sorted(languages, key=lambda item: (-stack_language_counts[item], item.casefold()))
        if icon_paths.get(language)
    ][:6]
    stack = svg_start(
        "Software engineering stack",
        "A three-orbit software engineering diagram and GitHub API-reported repository language chips.",
        640,
        font_space,
        font_mono,
    )
    stack += text(54, 72, "03 — STACK", 25, PRIMARY, "mono")
    stack += text(54, 127, "Tools in the orbit", 52, TEXT_COLOR, "head")
    for rx, ry in [(125, 68), (205, 112), (290, 160)]:
        stack += f'<ellipse cx="500" cy="310" rx="{rx}" ry="{ry}" fill="none" stroke="{LINE}" stroke-width="2"/>'
    stack += rounded_card(403, 269, 194, 82, 40)
    stack += text(429, 303, "SOFTWARE", 23, TEXT_COLOR, "mono")
    stack += text(435, 332, "ENGINEERING", 20, PRIMARY, "mono")
    orbit_specs = [
        (483, 225, 18, "M 0 0 A 125 68 0 1 1 0 136 A 125 68 0 1 1 0 0"),
        (483, 225, 18, "M 0 0 A 125 68 0 1 1 0 136 A 125 68 0 1 1 0 0"),
        (688, 293, 28, "M 0 0 A 205 112 0 1 1 -410 0 A 205 112 0 1 1 0 0"),
        (688, 293, 28, "M 0 0 A 205 112 0 1 1 -410 0 A 205 112 0 1 1 0 0"),
        (773, 293, 40, "M 0 0 A 290 160 0 1 1 -580 0 A 290 160 0 1 1 0 0"),
        (773, 293, 40, "M 0 0 A 290 160 0 1 1 -580 0 A 290 160 0 1 1 0 0"),
    ]
    for index, (language, (x, y, duration, path)) in enumerate(zip(logo_languages, orbit_specs)):
        phase = -duration // 2 if index % 2 else 0
        stack += (
            f'<g transform="translate({x} {y})">{icon(language, 0, 0, 34, icon_paths)}'
            f'<animateMotion class="orbit-motion" dur="{duration}s" begin="{phase}s" '
            f'repeatCount="indefinite" rotate="0" path="{path}"/></g>'
        )
    stack += text(56, 489, "API-REPORTED PRIMARY LANGUAGES", 22, MUTED, "mono")
    groups = {
        "Languages": [lang for lang in languages if lang in ("C", "JavaScript", "Python", "TypeScript")],
        "Web": [lang for lang in languages if lang in ("CSS", "HTML")],
        "Templates / other": [lang for lang in languages if lang not in ("C", "JavaScript", "Python", "TypeScript", "CSS", "HTML")],
    }
    row_y = [536, 580, 624]
    for (category, items), y in zip(groups.items(), row_y):
        stack += text(56, y, category.upper(), 19, SECONDARY, "mono")
        x = 330
        for item in items or ["No API data"]:
            chip_width = max(92, int(len(item) * 13 + 34))
            stack += rounded_card(x, y - 28, chip_width, 36, 16)
            stack += text(x + 13, y - 4, item, 20, TEXT_COLOR, "body")
            x += chip_width + 10
    output["stack.svg"] = stack + svg_end()

    repos_active = sorted(
        [repo for repo in repos if not repo.get("fork") and repo.get("name") != CONFIG["username"]],
        key=lambda repo: repo.get("pushed_at") or "",
        reverse=True,
    )
    project_names = CONFIG["project_repos"]
    projects = (
        [repo for name in project_names for repo in repos_active if repo["name"].casefold() == name.casefold()]
        if project_names
        else repos_active[:5]
    )
    if project_names and len(projects) < 3:
        raise RuntimeError("CONFIG['project_repos'] must match at least 3 public repository names.")
    if len(projects) > 5:
        projects = projects[:5]
    six_active = repos_active[:6]
    primary_languages = Counter(repo.get("language") for repo in repos if repo.get("language"))
    total_stars = sum(repo.get("stargazers_count", 0) for repo in repos)
    language_total = len(primary_languages)

    dashboard = svg_start(
        "ID card and dated GitHub metrics",
        "Four dated public GitHub metrics above a full-width animated portrait ID card.",
        600,
        font_space,
        font_mono,
    )
    dashboard += text(54, 70, "04 — VERIFIED SNAPSHOT", 24, PRIMARY, "mono")
    dashboard += text(54, 122, "By the numbers", 51, TEXT_COLOR, "head")
    metrics = [
        (55, 150, str(profile.get("public_repos", len(repos))), "PUBLIC REPOSITORIES"),
        (520, 150, str(total_stars), "PUBLIC STARS"),
        (55, 265, str(language_total), "PRIMARY LANGUAGES"),
        (520, 265, read_date, "API READ DATE"),
    ]
    for x, y, value, label in metrics:
        dashboard += rounded_card(x, y, 425, 94)
        value_size = 34 if label == "API READ DATE" else 43
        dashboard += text(x + 23, y + 47, value, value_size, PRIMARY, "head")
        dashboard += text(x + 23, y + 76, label, 24, MUTED, "mono")
    dashboard += text(55, 389, "Source: GitHub public API", 22, MUTED, "mono")
    dashboard += f'<line x1="365" y1="389" x2="365" y2="415" stroke="{LINE}" stroke-width="3"/>'
    dashboard += f'<line x1="635" y1="389" x2="635" y2="415" stroke="{LINE}" stroke-width="3"/>'
    dashboard += (
        f'<g class="swing"><rect x="55" y="415" width="890" height="150" rx="22" '
        'fill="' + SURFACE + '" stroke="url(#edge)" stroke-width="2"/>'
    )
    dashboard += f'<rect x="76" y="430" width="150" height="120" rx="14" fill="{RAISED}"/>'
    dashboard += (
        f'<image href="data:image/png;base64,{portrait}" x="76" y="430" width="150" height="120" '
        'preserveAspectRatio="xMidYMid meet" clip-path="url(#portraitClip)"/>'
    )
    dashboard += text(254, 466, CONFIG["name"], 36, TEXT_COLOR, "head")
    dashboard += text(254, 504, CONFIG["role"], 28, PRIMARY, "body")
    dashboard += text(254, 538, f"@{CONFIG['username']}", 22, MUTED, "mono")
    dashboard += f'<line x1="705" y1="437" x2="705" y2="543" stroke="{LINE}" stroke-width="2"/>'
    dashboard += text(745, 481, "SOFTWARE", 23, SECONDARY, "mono")
    dashboard += text(745, 515, "ENGINEER", 23, PRIMARY, "mono")
    dashboard += "</g>"
    output["id-dashboard.svg"] = dashboard + svg_end()

    build = svg_start(
        "Recent public repository build log",
        "Six most recently pushed public repositories, their primary languages, dates, and a chart of primary languages.",
        480,
        font_space,
        font_mono,
    )
    build += text(54, 70, "06 — BUILD LOG", 24, PRIMARY, "mono")
    build += text(54, 122, "Recently active", 50, TEXT_COLOR, "head")
    for index, repo in enumerate(six_active):
        y = 176 + index * 46
        repo_name = repo["name"]
        if len(repo_name) > 19:
            repo_name = repo_name[:17] + "…"
        lang = repo.get("language") or "Not detected"
        pushed = (repo.get("pushed_at") or "")[:10] or "No push date"
        build += text(60, y, f"{index + 1:02d}", 18, SECONDARY, "mono")
        build += text(105, y, repo_name, 25, TEXT_COLOR, "body")
        build += text(348, y, lang, 21, PRIMARY, "body")
        build += text(490, y, pushed, 19, MUTED, "mono")
    build += text(680, 122, "PRIMARY LANGUAGES", 19, SECONDARY, "mono")
    top_languages = primary_languages.most_common(7)
    max_count = max((count for _, count in top_languages), default=1)
    for index, (lang, count) in enumerate(top_languages):
        y = 166 + index * 39
        build += text(680, y, lang, 17, TEXT_COLOR, "body")
        width = max(14, int(190 * count / max_count))
        build += f'<rect x="680" y="{y + 10}" width="190" height="11" rx="5" fill="{RAISED}"/>'
        build += f'<rect x="680" y="{y + 10}" width="{width}" height="11" rx="5" fill="{PRIMARY}"/>'
        build += text(889, y + 18, count, 17, MUTED, "mono")
    build += text(680, 458, f"API snapshot · {read_date}", 15, MUTED, "mono")
    output["build-log.svg"] = build + svg_end()

    workflow = svg_start(
        "Software engineering workflow",
        "A moving pulse follows the software engineering sequence: Plan, Design, Implement, Test, Ship.",
        310,
        font_space,
        font_mono,
    )
    workflow += text(54, 70, "07 — WORKFLOW", 24, PRIMARY, "mono")
    workflow += text(54, 126, "From idea to shipped software", 46, TEXT_COLOR, "head")
    steps = ["Plan", "Design", "Implement", "Test", "Ship"]
    centers = [112, 305, 500, 695, 888]
    workflow += f'<path d="M112 216 H888" fill="none" stroke="{LINE}" stroke-width="4"/>'
    workflow += f'<path d="M112 216 H888" fill="none" stroke="{PRIMARY}" stroke-width="4" class="pulse"/>'
    for index, (step, x) in enumerate(zip(steps, centers), 1):
        workflow += f'<circle cx="{x}" cy="216" r="30" fill="{SURFACE}" stroke="url(#edge)" stroke-width="2"/>'
        workflow += text(x - 9, 224, f"{index:02d}", 19, SECONDARY, "mono")
        workflow += text(x - (len(step) * 7), 280, step, 26, TEXT_COLOR, "body")
    output["workflow.svg"] = workflow + svg_end()

    activity = svg_start(
        "GitHub activity",
        "Contribution activity section. The README includes GitHub streak statistics and the generated space-shooter GIF.",
        225,
        font_space,
        font_mono,
    )
    activity += text(54, 72, "08 — ACTIVITY", 24, PRIMARY, "mono")
    activity += text(54, 138, "Consistency, one contribution at a time.", 42, TEXT_COLOR, "head")
    activity += text(55, 190, "GITHUB STREAK  ·  SPACE SHOOTER", 20, MUTED, "mono")
    for index in range(18):
        x = 660 + (index % 9) * 29
        y = 75 + (index // 9) * 37
        alpha = (index % 4) + 1
        activity += f'<rect x="{x}" y="{y}" width="18" height="18" rx="4" fill="{PRIMARY}" opacity="{alpha * 0.16}" class="spark"/>'
    output["activity.svg"] = activity + svg_end()

    connect = svg_start(
        "Contact",
        f"Contact {CONFIG['name']} through their GitHub profile.",
        330,
        font_space,
        font_mono,
    )
    connect += text(54, 72, "09 — CONNECT", 24, PRIMARY, "mono")
    connect += text(54, 152, "Let's build", 64, TEXT_COLOR, "head")
    connect += text(54, 224, "something.", 64, PRIMARY, "head")
    connect += rounded_card(610, 94, 330, 155, 22)
    connect += text(644, 145, "GITHUB", 22, SECONDARY, "mono")
    connect += text(644, 200, f"@{CONFIG['username']}", 32, TEXT_COLOR, "body")
    connect += text(55, 292, "Open to thoughtful software engineering conversations.", 24, MUTED, "body")
    output["connect.svg"] = connect + svg_end()
    return output


def project_table(projects: list[dict], read_date: str) -> str:
    rows = [
        "| Project | About | Stack | GitHub | Live |",
        "|---|---|---|---|---|",
    ]
    for repo in projects:
        name = repo["name"]
        description = repo.get("description")
        about = html.escape(
            description
            or repo.get("readme_summary")
            or f"No repository description or readable README provided via GitHub API (read {read_date})."
        )
        about = about.replace("|", "&#124;").replace("\n", " ")
        details = f"<details><summary>Read more</summary>{about}</details>"
        language = repo.get("language") or "Not reported"
        github = f"[GitHub]({repo['html_url']})"
        live = f"[Live]({repo['homepage']})" if repo.get("homepage") else "—"
        rows.append(f"| **{name}** | {details} | {language} | {github} | {live} |")
    return "\n".join(rows)


def readme_text(
    profile: dict,
    repos: list[dict],
    read_date: str,
    projects: list[dict],
    recent: list[dict],
    have_gif: bool,
    build_id: str,
) -> str:
    username = CONFIG["username"]
    panel = lambda filename, alt: f'![{alt}](assets/{filename}?v={build_id})'
    nav = " · ".join(
        f"[{title}](#{anchor})"
        for title, anchor in [
            ("About", "about"),
            ("Stack", "stack"),
            ("ID", "by-the-numbers"),
            ("Projects", "projects"),
            ("Build log", "build-log"),
            ("Workflow", "workflow"),
            ("Activity", "activity"),
            ("Connect", "connect"),
        ]
    )
    lines = [
        f"# {CONFIG['name']}",
        "",
        panel("hero.svg", f"Introduction — {CONFIG['name']}, {CONFIG['role']}"),
        "",
        nav,
        "",
        "## About",
        "",
        panel("about-life.svg", "What I build and my interests; editable starter content"),
        "",
        "## Stack",
        "",
        panel("stack.svg", "Software engineering orbit and repository languages observed from the GitHub API"),
        "",
        "## By the numbers",
        "",
        panel("id-dashboard.svg", f"{CONFIG['name']} profile card and dated GitHub API metrics"),
        "",
        "_GitHub API data read on " + read_date + " (UTC date)._",
        "",
        '<a id="projects"></a>',
        "",
        "## 05 — Projects",
        "",
        project_table(projects, read_date),
        "",
        "_Project summaries reflect the selected repositories' public READMEs; repository metadata and primary languages come from the GitHub API._",
        "",
        "## Build log",
        "",
        panel("build-log.svg", "Six most recently active public repositories and primary language chart"),
        "",
        "Repository links (primary language and pushed date read from the GitHub API on "
        + read_date
        + "):",
        "",
    ]
    for repo in recent:
        date = (repo.get("pushed_at") or "")[:10] or "No push date"
        language = repo.get("language") or "Not detected"
        lines.append(f"- [{repo['name']}]({repo['html_url']}) — {language} · pushed {date}")
    lines.extend(
        [
            "",
            "## Workflow",
            "",
            panel("workflow.svg", "Software engineering workflow from plan to shipped product"),
            "",
            "## Activity",
            "",
            panel("activity.svg", "GitHub activity section"),
            "",
            f'[![GitHub streak stats](https://streak-stats.demolab.com?user={urllib.parse.quote(username)}&theme=default&background={THEME["background"].lstrip("#")}&border={PRIMARY.lstrip("#")}&ring={SECONDARY.lstrip("#")}&fire={SECONDARY.lstrip("#")}&currStreakLabel={TEXT_COLOR.lstrip("#")}&sideLabels={MUTED.lstrip("#")}&dates={MUTED.lstrip("#")})](https://github.com/{username})',
            "",
        ]
    )
    if have_gif:
        lines.extend(
            [
                f'![Space shooter generated from the contribution graph](assets/space-shooter.gif)',
                "",
            ]
        )
    else:
        lines.extend(
            [
                "_Run the `Update Space Shooter GIF` workflow once to generate `assets/space-shooter.gif`; it is not shown until the file exists._",
                "",
            ]
        )
    lines.extend(
        [
            "## Connect",
            "",
            panel("connect.svg", "Let's build something — contact panel"),
            "",
            f"[GitHub: @{username}](https://github.com/{username})",
        ]
    )
    if CONFIG["linkedin"]:
        lines.append(f"[LinkedIn]({CONFIG['linkedin']})")
    if CONFIG["email"]:
        lines.append(f"[Email](mailto:{CONFIG['email']})")
    if CONFIG["portfolio"]:
        lines.append(f"[Portfolio]({CONFIG['portfolio']})")
    lines.extend(["", "_Starter profile: replace bracketed text in `scripts/build_profile.py`, then rebuild._", ""])
    return "\n".join(lines)


def preview_html(
    svg_names: list[str],
    projects: list[dict],
    recent: list[dict],
    read_date: str,
    have_gif: bool,
    build_id: str,
) -> str:
    panels = [
        '<header><h1>Profile README preview</h1><p>Responsive preview for wide and mobile layouts.</p></header>',
        '<nav><a href="#about">About</a><a href="#stack">Stack</a><a href="#projects">Projects</a><a href="#activity">Activity</a><a href="#connect">Connect</a></nav>',
    ]
    ids = {
        "hero.svg": "top",
        "about-life.svg": "about",
        "stack.svg": "stack",
        "id-dashboard.svg": "by-the-numbers",
        "build-log.svg": "build-log",
        "workflow.svg": "workflow",
        "activity.svg": "activity",
        "connect.svg": "connect",
    }
    for filename in svg_names:
        panels.append(f'<section id="{ids[filename]}"><img src="assets/{filename}?v={build_id}" alt="{xml_text(filename[:-4])} panel"></section>')
        if filename == "build-log.svg":
            table_rows = []
            for repo in projects:
                description = html.escape(
                    repo.get("description")
                    or repo.get("readme_summary")
                    or f"No repository description or readable README provided via GitHub API (read {read_date})."
                )
                homepage = (
                    f'<a href="{xml_text(repo["homepage"])}">Live</a>'
                    if repo.get("homepage")
                    else "—"
                )
                table_rows.append(
                    "<tr>"
                    f'<td><strong>{xml_text(repo["name"])}</strong></td>'
                    f'<td><details><summary>Read more</summary>{description}</details></td>'
                    f'<td>{xml_text(repo.get("language") or "Not reported")}</td>'
                    f'<td><a href="{xml_text(repo["html_url"])}">GitHub</a></td>'
                    f"<td>{homepage}</td></tr>"
                )
            links = "".join(
                f'<li><a href="{xml_text(repo["html_url"])}">{xml_text(repo["name"])}</a> — '
                f'{xml_text(repo.get("language") or "Not detected")} · '
                f'pushed {xml_text((repo.get("pushed_at") or "")[:10] or "No push date")}</li>'
                for repo in recent
            )
            panels.append(
                '<section id="projects"><h2>Projects</h2><div class="table-wrap"><table>'
                '<thead><tr><th>Project</th><th>About</th><th>Stack</th><th>GitHub</th><th>Live</th></tr></thead>'
                f'<tbody>{"".join(table_rows)}</tbody></table></div>'
                '<h3>Repository links from the public GitHub API</h3><ul>'
                f'{links}</ul></section>'
            )
        if filename == "activity.svg":
            panels.append(
                '<section class="activity">' +
                f'<img src="https://streak-stats.demolab.com?user={urllib.parse.quote(CONFIG["username"])}&theme=dark&background={THEME["background"].lstrip("#")}&border={PRIMARY.lstrip("#")}" alt="GitHub streak stats">' +
                ('<img src="assets/space-shooter.gif" alt="Contribution graph space shooter">' if have_gif else "") +
                '</section>'
            )
        if filename == "connect.svg":
            panels.append(
                f'<p><a href="https://github.com/{xml_text(CONFIG["username"])}">'
                f'GitHub: @{xml_text(CONFIG["username"])}</a></p>'
            )
    document = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GitHub Profile README Preview</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:24px;max-width:1048px;background:__BG__;color:__TEXT__;font-family:Arial,sans-serif}
header,nav,section{margin:0 0 22px}header p{color:__MUTED__}nav{display:flex;gap:14px;flex-wrap:wrap}
a{color:__PRIMARY__}section img{display:block;width:100%;height:auto;border-radius:14px}
.activity{display:flex;gap:12px;flex-wrap:wrap}.activity img{max-width:100%;width:auto;max-height:180px;object-fit:contain}
#projects{padding:14px;border:1px solid __LINE__;border-radius:12px}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;border-bottom:1px solid __LINE__}td{vertical-align:top}
@media(max-width:500px){body{padding:10px}header,nav,section{margin-bottom:12px}.activity{display:block}.activity img{width:100%;height:auto;margin:8px 0}#projects{padding:8px}table{font-size:12px}th,td{padding:5px}}
</style></head><body>"""
    for token, value in {
        "__BG__": THEME["background"],
        "__TEXT__": TEXT_COLOR,
        "__MUTED__": MUTED,
        "__PRIMARY__": PRIMARY,
        "__LINE__": LINE,
    }.items():
        document = document.replace(token, value)
    return document + "\n".join(panels) + "</body></html>"


def main() -> None:
    if not CONFIG["username"] or not CONFIG["name"]:
        raise RuntimeError("CONFIG must include a full name and GitHub username.")
    if (
        len(CONFIG["build_items"]) != 4
        or len(CONFIG["interests"]) != 3
        or not 1 <= len(CONFIG["roles"]) <= 4
    ):
        raise RuntimeError("CONFIG needs four build items, three interests, and one to four role titles.")
    portrait_path = ROOT / CONFIG["portrait_path"]
    if not portrait_path.is_file():
        raise FileNotFoundError(
            f"Portrait not found: {portrait_path}. Add the approved portrait as id.png before rebuilding."
        )
    profile, repos, read_date = api_snapshot()
    build_id = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    fonts = ensure_vendor_files()
    languages = sorted({repo.get("language") for repo in repos if repo.get("language")})
    icon_paths = {language: path for language in languages if (path := download_icon(language))}
    portrait = image_data(portrait_path)
    panels = create_panels(profile, repos, read_date, fonts, icon_paths, portrait)
    active = sorted(
        [repo for repo in repos if not repo.get("fork") and repo.get("name") != CONFIG["username"]],
        key=lambda repo: repo.get("pushed_at") or "",
        reverse=True,
    )
    project_names = CONFIG["project_repos"]
    projects = (
        [repo for name in project_names for repo in active if repo["name"].casefold() == name.casefold()]
        if project_names
        else active[:5]
    )
    if len(projects) < 3:
        raise RuntimeError("At least three matching public project repositories are required.")
    projects = projects[:5]
    summary_by_name = {
        name.casefold(): summary
        for name, summary in CONFIG["project_summaries"].items()
    }
    for repo in projects:
        repo["readme_summary"] = (
            summary_by_name.get(repo["name"].casefold()) or readme_summary(repo)
        )
    have_gif = (ASSETS / "space-shooter.gif").is_file() and (ASSETS / "space-shooter.gif").stat().st_size > 0
    ASSETS.mkdir(parents=True, exist_ok=True)
    for filename, svg in panels.items():
        (ASSETS / filename).write_text(svg, encoding="utf-8")
    readme = readme_text(
        profile,
        repos,
        read_date,
        projects,
        active[:6],
        have_gif,
        build_id,
    )
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    (ROOT / "preview.html").write_text(
        preview_html(list(panels), projects, active[:6], read_date, have_gif, build_id),
        encoding="utf-8",
    )
    print(f"Generated {len(panels)} SVG panels, README.md, and preview.html.")
    print(f"GitHub API snapshot date: {read_date}; repos read: {len(repos)}.")
    print(f"Space shooter GIF present: {have_gif}.")


if __name__ == "__main__":
    main()
