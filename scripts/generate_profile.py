import base64
import hashlib
import html
import math
import os
import random
import re
import textwrap
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
USERNAME = os.getenv("GITHUB_USERNAME", "pvaswindas")
REPO_NAME = os.getenv("GITHUB_REPO", "pvaswindas")
TOKEN = os.getenv("GH_PAT") or os.getenv("GITHUB_TOKEN")

DISPLAY_NAME = "ASWIN DAS P V"
LOCATION = "Kozhikode"
BIO_TEXT = (
    "Full Stack builder who loves turning messy problems into reliable backends, "
    "automated cloud pipelines, and practical AI apps—always learning."
)

FEATURED_REPOS = [
    "django-aws-deployment-guide",
    "petsphere",
    "ticket-management-system-backend",
    "fastapi-crud",
]

# Map GitHub repo slug -> preview filename stem (without extension)
PREVIEW_OVERRIDES: dict[str, str] = {
    "ticket-management-system-backend": "ticsol",
    "django-aws-deployment-guide": "webhosting",
}

# Repos to hide from the Project Map bubble graph without making them private
EXCLUDED_FROM_MAP = {
    "sneakerheads",
}

# Infer topics from repo names so docs/guide repos connect to related code repos
NAME_TOPIC_HINTS: dict[str, set[str]] = {
    "django": {"django", "python"},
    "fastapi": {"fastapi", "python"},
    "python": {"python"},
    "react": {"react", "javascript"},
    "aws": {"aws", "devops"},
    "docker": {"devops"},
    "ticket": {"ticket-management"},
}

# Shown until you create your first `built` / `exploring` GitHub Issues
DEFAULT_BUILT = [
    "Fault-tolerant APIs -> Failure-first backend architecture",
    "Async worker queues -> Consistent state under concurrency",
    "AI extraction -> Autonomous task-execution pipelines",
]

DEFAULT_EXPLORING = [
    "Reliable state recovery in multi-step agentic workflows",
    "Failure modes & database consistency at high concurrency",
    "Event-driven architectures & localized automation",
]

ASSETS_DIR = Path("assets")
PREVIEWS_DIR = ASSETS_DIR / "previews"
README_PATH = Path("README.md")

LANG_COLORS = {
    "Python": "#3572A5",
    "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6",
    "CSS": "#663399",
    "HTML": "#E34C26",
    "Shell": "#89E051",
    "Dockerfile": "#384D54",
    "Vue": "#41B883",
}

CARD_TINTS = {
    "django-aws-deployment-guide": ("#2B313A", "#1C2128"),
    "petsphere": ("#2C3531", "#1B211F"),
    "ticket-management-system-backend": ("#2F2D3A", "#1D1B24"),
    "ticket-management-system-frontend": ("#2F2D3A", "#1D1B24"),
    "fastapi-crud": ("#243242", "#18212C"),
}


# ---------------------------------------------------------------------------
# GitHub GraphQL API
# ---------------------------------------------------------------------------
GRAPHQL_QUERY = """
query($login: String!, $repo: String!) {
  user(login: $login) {
    name
    location
    avatarUrl(size: 240)
    followers {
      totalCount
    }
    repositories(first: 100, privacy: PUBLIC, isFork: false, ownerAffiliations: OWNER, orderBy: {field: STARGAZERS, direction: DESC}) {
      totalCount
      nodes {
        name
        stargazerCount
        pushedAt
        url
        primaryLanguage {
          name
          color
        }
        repositoryTopics(first: 10) {
          nodes {
            topic {
              name
            }
          }
        }
        defaultBranchRef {
          target {
            ... on Commit {
              messageHeadline
              committedDate
            }
          }
        }
      }
    }
  }
  repository(owner: $login, name: $repo) {
    builtIssues: issues(first: 3, labels: ["built"], orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        title
      }
    }
    exploringIssues: issues(first: 3, states: [OPEN], labels: ["exploring"], orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes {
        title
      }
    }
  }
}
"""


def fetch_github_data() -> dict[str, Any]:
    if not TOKEN:
        raise RuntimeError("Missing GITHUB_TOKEN or GH_PAT environment variable.")

    resp = requests.post(
        "https://api.github.com/graphql",
        json={
            "query": GRAPHQL_QUERY,
            "variables": {"login": USERNAME, "repo": REPO_NAME},
        },
        headers={"Authorization": f"Bearer {TOKEN}"},
        timeout=30,
    )
    resp.raise_for_status()
    payload = resp.json()
    if "errors" in payload:
        raise RuntimeError(f"GitHub GraphQL errors: {payload['errors']}")
    return payload["data"]


def fetch_image_as_data_uri(url: str) -> str:
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    mime = resp.headers.get("Content-Type", "image/png").split(";")[0]
    b64 = base64.b64encode(resp.content).decode("ascii")
    return f"data:{mime};base64,{b64}"


def load_local_image_data_uri(path: Path) -> str | None:
    if not path.exists():
        return None
    ext = path.suffix.lower().lstrip(".")
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def find_preview_uri(repo_name: str) -> str | None:
    stem = PREVIEW_OVERRIDES.get(repo_name, repo_name)
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        candidate = PREVIEWS_DIR / f"{stem}{ext}"
        if candidate.exists():
            return load_local_image_data_uri(candidate)
    return None


def time_ago(iso_timestamp: str) -> str:
    dt = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
    seconds = max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))
    if seconds < 3600:
        mins = max(1, seconds // 60)
        return f"{mins}m ago"
    if seconds < 86400:
        return f"{seconds // 3600}h ago"
    days = seconds // 86400
    return f"{days}d ago"


# ---------------------------------------------------------------------------
# Shared SVG Primitives
# ---------------------------------------------------------------------------
def compass_svg(cx: int, cy: int, dark_theme: bool = False) -> str:
    ring = "#30363D" if dark_theme else "#C8BBA2"
    muted = "#8B949E" if dark_theme else "#8C7E6A"
    accent = "#E85D3F" if dark_theme else "#D94E34"
    center_fill = "#161B22" if dark_theme else "#F5EBD8"
    return f"""
    <g transform="translate({cx}, {cy})">
      <circle cx="0" cy="0" r="17" fill="none" stroke="{ring}" stroke-width="1" />
      <text x="0" y="-20" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
            font-size="8" font-weight="700" fill="{muted}">N</text>
      <polygon points="0,-13 3.5,0 0,-2 -3.5,0" fill="{accent}" />
      <polygon points="0,13 3.5,0 0,2 -3.5,0" fill="{muted}" />
      <circle cx="0" cy="0" r="2" fill="{center_fill}" stroke="{muted}" stroke-width="0.8" />
    </g>
    """


def blueprint_grid_defs(pattern_id: str, stroke_color: str) -> str:
    return f"""
    <pattern id="{pattern_id}" width="22" height="22" patternUnits="userSpaceOnUse">
      <path d="M 22 0 L 0 0 0 22" fill="none" stroke="{stroke_color}" stroke-width="0.9" />
    </pattern>
    """


def developer_motif_svg(dark_theme: bool = False) -> str:
    """Subtle low-opacity </> + {} + connected-nodes geometric graphic."""
    neutral = "#8B949E" if dark_theme else "#6E665A"
    opacity = "0.26" if dark_theme else "0.22"
    return f"""
    <g transform="translate(615, 28) scale(0.92)" opacity="{opacity}" stroke-linecap="round" stroke-linejoin="round">
      <line x1="22" y1="30" x2="62" y2="54" stroke="#E85D3F" stroke-width="8" />
      <circle cx="22" cy="30" r="12" fill="#E89A8A" />
      <circle cx="62" cy="54" r="9" fill="#E89A8A" />
      <line x1="36" y1="32" x2="28" y2="96" stroke="#4D9E8A" stroke-width="12" />
      <circle cx="14" cy="76" r="10" fill="#E85D3F" />
      <circle cx="30" cy="68" r="8" fill="#E85D3F" />

      <path d="M 94 74 L 54 92 L 94 110" fill="none" stroke="#E85D3F" stroke-width="16" />
      <line x1="126" y1="58" x2="112" y2="132" stroke="#4D9E8A" stroke-width="16" />
      <path d="M 148 74 L 188 92 L 148 110" fill="none" stroke="#58A6FF" stroke-width="16" />

      <path d="M 196 24 C 222 24, 218 54, 232 66 C 218 78, 222 108, 196 108"
            fill="none" stroke="{neutral}" stroke-width="14" />

      <path d="M 98 20 L 82 54 L 106 38 Z" fill="#D99B26" />
      <circle cx="116" cy="64" r="12" fill="#D99B26" />
      <line x1="146" y1="42" x2="190" y2="48" stroke="#8957E5" stroke-width="8" />
      <circle cx="146" cy="42" r="11" fill="#8957E5" />
      <circle cx="190" cy="48" r="9" fill="#8957E5" />
      <circle cx="222" cy="30" r="7" fill="#8957E5" />
      <circle cx="192" cy="68" r="7" fill="#E85D3F" />

      <circle cx="54" cy="126" r="12" fill="#D99B26" />
      <path d="M 30 144 L 64 166 L 54 148 Z" fill="{neutral}" />
      <circle cx="72" cy="154" r="10" fill="#4D9E8A" />
      <circle cx="104" cy="164" r="6" fill="#E89A8A" />
      <circle cx="132" cy="150" r="7" fill="#8957E5" />
      <line x1="158" y1="158" x2="178" y2="136" stroke="#4D9E8A" stroke-width="7" />
      <circle cx="158" cy="158" r="10" fill="#4D9E8A" />
      <circle cx="178" cy="136" r="12" fill="#4D9E8A" />
      <line x1="204" y1="104" x2="226" y2="128" stroke="#E89A8A" stroke-width="12" />
      <circle cx="198" cy="158" r="10" fill="#58A6FF" />
      <circle cx="218" cy="148" r="6" fill="{neutral}" />
    </g>
    """


# ---------------------------------------------------------------------------
# 1. Profile Header Card ("THE BUILDER")
# ---------------------------------------------------------------------------
def build_header_svg(user: dict[str, Any], dark_theme: bool) -> str:
    repos = user["repositories"]["nodes"]
    followers = user["followers"]["totalCount"]
    repo_count = user["repositories"]["totalCount"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    location = html.escape(user.get("location") or LOCATION)

    card_bg = "#161B22" if dark_theme else "#F5EBD8"
    grid_col = "#1F2630" if dark_theme else "#E6DAC3"
    outer_border = "#30363D" if dark_theme else "#D8CCB6"
    accent = "#E85D3F" if dark_theme else "#D94E34"
    name_col = "#F0F6FC" if dark_theme else "#1F2328"
    bio_col = "#C9D1D9" if dark_theme else "#4A463F"
    meta_col = "#8B949E" if dark_theme else "#6E665A"

    bio_lines = textwrap.wrap(BIO_TEXT, width=66)[:3]
    bio_tspans = "".join(
        f'<tspan x="34" dy="{0 if i == 0 else 22}">{html.escape(line)}</tspan>'
        for i, line in enumerate(bio_lines)
    )
    meta_text = f"{location}  ·  {followers} followers  ·  {repo_count} repositories  ·  ★ {total_stars} stars"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="220" viewBox="0 0 900 220" role="img" aria-label="{DISPLAY_NAME} profile card">
  <defs>
    {blueprint_grid_defs("header-grid", grid_col)}
    <clipPath id="header-card-clip">
      <rect x="2" y="2" width="896" height="216" rx="14" />
    </clipPath>
  </defs>

  <rect x="2" y="2" width="896" height="216" rx="14" fill="{card_bg}" stroke="{outer_border}" stroke-width="1.5" />
  <rect x="2" y="2" width="896" height="216" rx="14" fill="url(#header-grid)" />

  <g clip-path="url(#header-card-clip)">
    {developer_motif_svg(dark_theme)}
  </g>

  <circle cx="38" cy="40" r="3" fill="{accent}" />
  <text x="50" y="44" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="11.5" font-weight="700" letter-spacing="2.2" fill="{accent}">THE BUILDER</text>

  <text x="34" y="86" font-family="Georgia, 'Times New Roman', serif"
        font-size="31" font-weight="700" letter-spacing="0.6" fill="{name_col}">{html.escape(DISPLAY_NAME)}</text>

  <text x="34" y="118" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
        font-size="14.5" fill="{bio_col}">{bio_tspans}</text>

  <text x="34" y="186" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="12" fill="{meta_col}">{html.escape(meta_text)}</text>

  {compass_svg(846, 44, dark_theme)}
</svg>"""


# ---------------------------------------------------------------------------
# 2. Project Map (Force-Directed Bubble Graph)
# ---------------------------------------------------------------------------
def infer_topics_from_name(repo_name: str) -> set[str]:
    lowered = repo_name.lower()
    inferred: set[str] = set()
    for keyword, tags in NAME_TOPIC_HINTS.items():
        if keyword in lowered:
            inferred.update(tags)
    return inferred


def compute_force_layout(
    repos: list[dict[str, Any]], width: int, height: int
) -> tuple[list[dict[str, Any]], list[tuple[int, int]]]:
    rng = random.Random(42)
    cx, cy = width / 2, height / 2 + 12

    nodes = []
    for idx, r in enumerate(repos):
        stars = r["stargazerCount"]
        lang = (r.get("primaryLanguage") or {}).get("name") or "Other"
        color = (r.get("primaryLanguage") or {}).get("color") or LANG_COLORS.get(lang, "#8B949E")
        topics = {t["topic"]["name"].lower() for t in r.get("repositoryTopics", {}).get("nodes", [])}
        topics |= infer_topics_from_name(r["name"])
        if lang != "Other":
            topics.add(lang.lower())

        radius = 10 + min(stars * 3.0, 24)
        angle = (2 * math.pi * idx) / max(len(repos), 1)
        dist = 115 + rng.uniform(10, 75)
        nodes.append(
            {
                "name": r["name"],
                "stars": stars,
                "lang": lang,
                "color": color,
                "topics": topics,
                "r": radius,
                "x": cx + math.cos(angle) * dist,
                "y": cy + math.sin(angle) * dist * 0.72,
                "vx": 0.0,
                "vy": 0.0,
            }
        )

    edges: list[tuple[int, int]] = []
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            same_lang = nodes[i]["lang"] != "Other" and nodes[i]["lang"] == nodes[j]["lang"]
            shared_topic = bool(nodes[i]["topics"] & nodes[j]["topics"])
            if same_lang or shared_topic:
                edges.append((i, j))

    for _ in range(140):
        for i in range(len(nodes)):
            for j in range(i + 1, len(nodes)):
                dx = nodes[i]["x"] - nodes[j]["x"]
                dy = nodes[i]["y"] - nodes[j]["y"]
                dist = math.hypot(dx, dy) + 0.01
                min_gap = nodes[i]["r"] + nodes[j]["r"] + 34
                force = (3200.0 / (dist * dist)) + (6.0 if dist < min_gap else 0.0)
                fx, fy = (dx / dist) * force, (dy / dist) * force
                nodes[i]["vx"] += fx
                nodes[i]["vy"] += fy
                nodes[j]["vx"] -= fx
                nodes[j]["vy"] -= fy

        for i, j in edges:
            dx = nodes[j]["x"] - nodes[i]["x"]
            dy = nodes[j]["y"] - nodes[i]["y"]
            dist = math.hypot(dx, dy) + 0.01
            force = (dist - 125.0) * 0.012
            fx, fy = (dx / dist) * force, (dy / dist) * force
            nodes[i]["vx"] += fx
            nodes[i]["vy"] += fy
            nodes[j]["vx"] -= fx
            nodes[j]["vy"] -= fy

        for n in nodes:
            dx, dy = n["x"] - cx, n["y"] - cy
            dist = math.hypot(dx, dy) + 0.01
            n["vx"] -= dx * 0.014
            n["vy"] -= dy * 0.020
            avatar_clearance = 62 + n["r"]
            if dist < avatar_clearance:
                push = (avatar_clearance - dist) * 0.35
                n["vx"] += (dx / dist) * push
                n["vy"] += (dy / dist) * push

            n["x"] = max(95.0, min(width - 95.0, n["x"] + n["vx"] * 0.45))
            n["y"] = max(105.0, min(height - 85.0, n["y"] + n["vy"] * 0.45))
            n["vx"] *= 0.65
            n["vy"] *= 0.65

    return nodes, edges


def build_project_map_svg(
    user: dict[str, Any], avatar_uri: str, dark_theme: bool
) -> str:
    width, height = 900, 490
    visible_repos = [
        r for r in user["repositories"]["nodes"]
        if r["name"].lower() not in EXCLUDED_FROM_MAP
    ]
    repos = visible_repos[:20]
    nodes, edges = compute_force_layout(repos, width, height)

    bg = "#0D1117" if dark_theme else "#FFFFFF"
    border = "#21262D" if dark_theme else "#E5E7EB"
    title_col = "#F0F6FC" if dark_theme else "#1F2328"
    sub_col = "#8B949E" if dark_theme else "#57606A"
    label_col = "#E6EDF3" if dark_theme else "#24292F"
    edge_col = "#58A6FF" if dark_theme else "#6E7781"
    green_accent = "#3FB950" if dark_theme else "#1A7F37"

    cx, cy = width / 2, height / 2 + 12

    edges_svg_parts = []
    for edge_idx, (i, j) in enumerate(edges):
        x1, y1 = nodes[i]["x"], nodes[i]["y"]
        x2, y2 = nodes[j]["x"], nodes[j]["y"]
        pulse_dur = 2.4 + (edge_idx % 5) * 0.45
        pulse_begin = -((edge_idx * 0.53) % pulse_dur)
        edges_svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{edge_col}" stroke-opacity="0.22" stroke-width="1" />'
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{edge_col}" stroke-opacity="0.42" stroke-width="1.2" '
            f'stroke-dasharray="4 18" stroke-linecap="round">'
            f'<animate attributeName="stroke-dashoffset" from="22" to="0" '
            f'dur="{pulse_dur:.2f}s" begin="{pulse_begin:.2f}s" repeatCount="indefinite" />'
            f"</line>"
        )
    edges_svg = "".join(edges_svg_parts)

    tethers_svg = "".join(
        f'<line x1="{cx:.1f}" y1="{cy:.1f}" x2="{n["x"]:.1f}" y2="{n["y"]:.1f}" '
        f'stroke="{sub_col}" stroke-opacity="0.12" stroke-width="1" />'
        for n in nodes
    )

    bubbles_svg = []
    for idx, n in enumerate(nodes):
        short_name = n["name"] if len(n["name"]) <= 22 else n["name"][:20] + "…"
        drift = 1.6 + (idx % 5) * 0.45
        angle = idx * 2.39996
        dx = math.cos(angle) * drift
        dy = math.sin(angle) * drift
        float_dur = 5.4 + ((idx * 7) % 12) * 0.3
        float_begin = -((idx * 1.37) % float_dur)

        star_ring_svg = ""
        if n["stars"] >= 5:
            ring_begin = -((idx * 0.71) % 3.4)
            star_ring_svg = f"""
              <circle cx="{n['x']:.1f}" cy="{n['y']:.1f}" r="{n['r'] + 3.0:.1f}"
                      fill="none" stroke="{n['color']}" stroke-width="1.2" stroke-opacity="0.35">
                <animate attributeName="r" values="{n['r'] + 2.5:.1f};{n['r'] + 6.5:.1f};{n['r'] + 2.5:.1f}"
                         dur="3.4s" begin="{ring_begin:.2f}s" repeatCount="indefinite" />
                <animate attributeName="stroke-opacity" values="0.45;0.12;0.45"
                         dur="3.4s" begin="{ring_begin:.2f}s" repeatCount="indefinite" />
              </circle>"""

        bubbles_svg.append(
            f"""
            <g>
              <animateTransform attributeName="transform" type="translate"
                                values="0 0; {dx:.2f} {dy:.2f}; 0 0"
                                keyTimes="0;0.5;1"
                                keySplines="0.45 0.05 0.55 0.95;0.45 0.05 0.55 0.95"
                                calcMode="spline"
                                dur="{float_dur:.2f}s" begin="{float_begin:.2f}s"
                                repeatCount="indefinite" />{star_ring_svg}
              <circle cx="{n['x']:.1f}" cy="{n['y']:.1f}" r="{n['r']:.1f}"
                      fill="{n['color']}" fill-opacity="0.88" stroke="{bg}" stroke-width="2" />
              <text x="{n['x']:.1f}" y="{n['y'] + n['r'] + 13:.1f}" text-anchor="middle"
                    font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
                    font-size="10.5" font-weight="600" fill="{label_col}">{html.escape(short_name)}</text>
              <text x="{n['x']:.1f}" y="{n['y'] + n['r'] + 24:.1f}" text-anchor="middle"
                    font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
                    font-size="9.5" fill="{sub_col}">★ {n['stars']}</text>
            </g>
            """
        )

    lang_counts = Counter(
        (r.get("primaryLanguage") or {}).get("name")
        for r in visible_repos
        if r.get("primaryLanguage")
    )
    legend_items = []
    lx = 24
    for lang, count in lang_counts.most_common(6):
        col = LANG_COLORS.get(lang, "#8B949E")
        legend_items.append(
            f"""
            <g transform="translate({lx}, {height - 24})">
              <rect x="0" y="-9" width="10" height="10" rx="2.5" fill="{col}" />
              <text x="16" y="0" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
                    font-size="11.5" fill="{sub_col}">{html.escape(lang)} · {count}</text>
            </g>
            """
        )
        lx += len(lang) * 7.5 + 58

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Project Map">
  <defs>
    <clipPath id="map-avatar-clip">
      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="26" />
    </clipPath>
  </defs>

  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="{bg}" stroke="{border}" stroke-width="1" />

  <text x="24" y="32" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="11" font-weight="700" letter-spacing="2" fill="{green_accent}">PROJECT MAP</text>
  <text x="24" y="58" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
        font-size="22" font-weight="700" fill="{title_col}">Everything I build, and how it connects</text>
  <text x="24" y="78" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
        font-size="12.5" fill="{sub_col}">Size is stars. Lines join projects that share a language or topic.</text>

  {tethers_svg}
  {edges_svg}
  {"".join(bubbles_svg)}

  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="29" fill="none" stroke="#E85D3F" stroke-width="1.5" stroke-opacity="0">
    <animate attributeName="r" from="29" to="64" dur="3.6s" repeatCount="indefinite" />
    <animate attributeName="stroke-opacity" values="0.65;0.25;0" keyTimes="0;0.5;1" dur="3.6s" repeatCount="indefinite" />
  </circle>
  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="29" fill="{bg}" stroke="#D94E34" stroke-width="2.5" />
  <image href="{avatar_uri}" x="{cx - 26:.1f}" y="{cy - 26:.1f}" width="52" height="52" clip-path="url(#map-avatar-clip)" preserveAspectRatio="xMidYMid slice" />

  {"".join(legend_items)}
  <text x="{width - 24}" y="{height - 24}" text-anchor="end"
        font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="10.5" fill="{sub_col}" opacity="0.75">github.com</text>
</svg>"""


# ---------------------------------------------------------------------------
# 3. Contact Link Pill Buttons
# ---------------------------------------------------------------------------
def build_link_pill_svg(label: str, sublabel: str, accent: str, icon_svg: str, width: int) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="32" viewBox="0 0 {width} 32" role="img" aria-label="{html.escape(label)}">
  <rect x="1" y="1" width="{width - 2}" height="30" rx="8" fill="#161B22" stroke="#30363D" stroke-width="1.2" />
  <rect x="1" y="1" width="32" height="30" rx="8" fill="#1F2630" />
  <rect x="25" y="1" width="8" height="30" fill="#1F2630" />
  <line x1="33" y1="1" x2="33" y2="31" stroke="#30363D" stroke-width="1" />
  <g transform="translate(9, 8)" fill="none" stroke="{accent}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">
    {icon_svg}
  </g>
  <text x="44" y="20" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="11.5" font-weight="600" fill="#E6EDF3">{html.escape(label)}</text>
  <text x="{width - 12}" y="20" text-anchor="end" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="10.5" fill="#8B949E">{html.escape(sublabel)}</text>
</svg>"""


# ---------------------------------------------------------------------------
# 4. "Up Close" Featured Repo Cards (2x2 Grid)
# ---------------------------------------------------------------------------
def build_repo_card_svg(repo_name: str, repo_data: dict[str, Any] | None) -> str:
    width, height = 430, 230
    stars = repo_data["stargazerCount"] if repo_data else 0
    lang = ((repo_data or {}).get("primaryLanguage") or {}).get("name") or "Code"
    lang_color = ((repo_data or {}).get("primaryLanguage") or {}).get("color") or LANG_COLORS.get(lang, "#8B949E")

    top_bg, bot_bg = CARD_TINTS.get(repo_name, ("#262C36", "#161B22"))
    preview_uri = find_preview_uri(repo_name)

    if preview_uri:
        hero_block = f"""
        <clipPath id="preview-clip">
          <rect x="1" y="1" width="{width - 2}" height="176" rx="11" />
        </clipPath>
        <image href="{preview_uri}" x="1" y="1" width="{width - 2}" height="176"
               clip-path="url(#preview-clip)" preserveAspectRatio="xMidYMin slice" />
        """
    else:
        pretty_title = repo_name.replace("-", " ")
        lines = textwrap.wrap(pretty_title, width=18)[:3]
        tspans = "".join(
            f'<tspan x="26" dy="{0 if i == 0 else 36}">{html.escape(line)}</tspan>'
            for i, line in enumerate(lines)
        )
        hero_block = f"""
        <rect x="1" y="1" width="{width - 2}" height="176" rx="11" fill="{top_bg}" />
        <text x="26" y="64" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
              font-size="30" font-weight="700" fill="#E6EDF3">{tspans}</text>
        """

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(repo_name)}">
  <rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="12" fill="{bot_bg}" stroke="#30363D" stroke-width="1.5" />
  {hero_block}

  <rect x="1" y="176" width="{width - 2}" height="53" fill="{bot_bg}" />
  <line x1="1" y1="176" x2="{width - 1}" y2="176" stroke="#30363D" stroke-width="1" />

  <circle cx="24" cy="203" r="6" fill="{lang_color}" />
  <text x="38" y="208" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
        font-size="13.5" font-weight="600" fill="#E6EDF3">{html.escape(repo_name)}</text>
  <text x="{width - 22}" y="208" text-anchor="end"
        font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="13" fill="#8B949E">★ {stars}</text>
</svg>"""


# ---------------------------------------------------------------------------
# 5. The Lab Notebook (GitHub Issues CMS + Live Last-Push Strip)
# ---------------------------------------------------------------------------
def extract_latest_push(repos: list[dict[str, Any]]) -> str:
    latest_repo = None
    latest_commit = None
    latest_date = ""

    for r in repos:
        ref = r.get("defaultBranchRef") or {}
        target = ref.get("target") or {}
        committed = target.get("committedDate") or ""
        if committed > latest_date:
            latest_date = committed
            latest_repo = r["name"]
            latest_commit = target.get("messageHeadline") or "update"

    if not latest_repo or not latest_commit:
        return "LAST PUSH  ·  monitoring public repositories"

    msg = latest_commit if len(latest_commit) <= 52 else latest_commit[:49] + "…"
    return f"LAST PUSH  ·  {latest_repo}  ·  {msg}  ·  {time_ago(latest_date)}"


def render_notebook_column(
    items: list[str], x: int, y_start: int, marker_char: str, marker_col: str, text_col: str
) -> str:
    blocks = []
    for idx, raw_item in enumerate(items[:3]):
        y = y_start + idx * 42
        wrapped = textwrap.wrap(raw_item.strip(), width=47)[:2]
        tspans = "".join(
            f'<tspan x="{x + 20}" dy="{0 if li == 0 else 17}">{html.escape(line)}</tspan>'
            for li, line in enumerate(wrapped)
        )
        blocks.append(
            f"""
            <text x="{x}" y="{y}" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
                  font-size="12.5" font-weight="700" fill="{marker_col}">{marker_char}</text>
            <text x="{x + 20}" y="{y}" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
                  font-size="13" fill="{text_col}">{tspans}</text>
            """
        )
    return "".join(blocks)


def build_lab_notebook_svg(data: dict[str, Any], dark_theme: bool) -> str:
    user = data["user"]
    repo_meta = data.get("repository") or {}

    built_nodes = (repo_meta.get("builtIssues") or {}).get("nodes") or []
    exploring_nodes = (repo_meta.get("exploringIssues") or {}).get("nodes") or []

    built_items = [n["title"] for n in built_nodes] or DEFAULT_BUILT
    exploring_items = [n["title"] for n in exploring_nodes] or DEFAULT_EXPLORING
    footer_line = extract_latest_push(user["repositories"]["nodes"])

    card_bg = "#161B22" if dark_theme else "#F5EBD8"
    footer_bg = "#12171E" if dark_theme else "#EDE1CA"
    grid_col = "#1F2630" if dark_theme else "#E6DAC3"
    outer_border = "#30363D" if dark_theme else "#D8CCB6"
    accent = "#E85D3F" if dark_theme else "#D94E34"
    green_col = "#3FB950" if dark_theme else "#1A7F37"
    blue_col = "#58A6FF" if dark_theme else "#0969DA"
    head_col = "#8B949E" if dark_theme else "#7A7060"
    text_col = "#E6EDF3" if dark_theme else "#1F2328"

    left_col_svg = render_notebook_column(built_items, 34, 96, "✓", green_col, text_col)
    right_col_svg = render_notebook_column(exploring_items, 474, 96, "?", blue_col, text_col)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="256" viewBox="0 0 900 256" role="img" aria-label="The Lab Notebook">
  <defs>
    {blueprint_grid_defs("lab-grid", grid_col)}
    <clipPath id="lab-card-clip">
      <rect x="2" y="2" width="896" height="252" rx="14" />
    </clipPath>
  </defs>

  <g clip-path="url(#lab-card-clip)">
    <rect x="2" y="2" width="896" height="252" fill="{card_bg}" />
    <rect x="2" y="2" width="896" height="252" fill="url(#lab-grid)" />

    <!-- Bottom Live Telemetry Strip -->
    <rect x="2" y="220" width="896" height="34" fill="{footer_bg}" />
    <line x1="2" y1="220" x2="898" y2="220" stroke="{outer_border}" stroke-width="1" />
    <circle cx="38" cy="237" r="3.5" fill="{green_col}" />
    <text x="50" y="241" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
          font-size="11" fill="{head_col}">{html.escape(footer_line)}</text>
  </g>

  <rect x="2" y="2" width="896" height="252" rx="14" fill="none" stroke="{outer_border}" stroke-width="1.5" />

  <!-- Section Label -->
  <circle cx="38" cy="36" r="3" fill="{accent}" />
  <text x="50" y="40" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="11.5" font-weight="700" letter-spacing="2.2" fill="{accent}">THE LAB NOTEBOOK</text>

  <!-- Column Headers & Divider -->
  <text x="34" y="70" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="10.5" font-weight="700" letter-spacing="1.6" fill="{head_col}">BUILT · PROBLEM → SYSTEM</text>
  <line x1="452" y1="58" x2="452" y2="206" stroke="{outer_border}" stroke-width="1" />
  <text x="474" y="70" font-family="ui-monospace, SFMono-Regular, Menlo, monospace"
        font-size="10.5" font-weight="700" letter-spacing="1.6" fill="{head_col}">EXPLORING · OPEN QUESTIONS</text>

  <!-- Notes -->
  {left_col_svg}
  {right_col_svg}

  <!-- Compass Top-Right -->
  {compass_svg(846, 42, dark_theme)}
</svg>"""


# ---------------------------------------------------------------------------
# Cache-Busting README Updater
# ---------------------------------------------------------------------------
def sync_readme_cache_tags() -> None:
    if not README_PATH.exists():
        return

    hasher = hashlib.sha256()
    for svg_file in sorted(ASSETS_DIR.glob("*.svg")):
        hasher.update(svg_file.read_bytes())
    digest = hasher.hexdigest()[:8]

    content = README_PATH.read_text(encoding="utf-8")
    updated = re.sub(
        r"(assets/[a-zA-Z0-9._-]+\.svg)(\?v=[a-zA-Z0-9]+)?",
        rf"\1?v={digest}",
        content,
    )
    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    data = fetch_github_data()
    user = data["user"]
    avatar_uri = fetch_image_as_data_uri(user["avatarUrl"])

    # 1. Header cards
    (ASSETS_DIR / "header-dark.svg").write_text(build_header_svg(user, True), encoding="utf-8")
    (ASSETS_DIR / "header-light.svg").write_text(build_header_svg(user, False), encoding="utf-8")

    # 2. Project Map
    (ASSETS_DIR / "project-map-dark.svg").write_text(build_project_map_svg(user, avatar_uri, True), encoding="utf-8")
    (ASSETS_DIR / "project-map-light.svg").write_text(build_project_map_svg(user, avatar_uri, False), encoding="utf-8")

    # 3. Contact Link Pills
    linkedin_icon = '<rect x="1" y="1" width="14" height="14" rx="2.5" /><line x1="5" y1="6.5" x2="5" y2="11.5" /><circle cx="5" cy="4.2" r="0.6" fill="#58A6FF" /><path d="M8 11.5V6.5m0 1.8c.5-1.2 3-1.5 3 .8v2.4" />'
    email_icon = '<rect x="1" y="3" width="14" height="10" rx="2" /><path d="M1.5 4l6.5 4.5L14.5 4" />'
    (ASSETS_DIR / "link-linkedin.svg").write_text(
        build_link_pill_svg("LinkedIn", "/in/pvaswindas", "#58A6FF", linkedin_icon, 210),
        encoding="utf-8",
    )
    (ASSETS_DIR / "link-email.svg").write_text(
        build_link_pill_svg("Email", "pvaswindas@gmail.com", "#D94E34", email_icon, 232),
        encoding="utf-8",
    )

    # 4. Featured Repo Cards
    repo_lookup = {r["name"].lower(): r for r in user["repositories"]["nodes"]}
    for name in FEATURED_REPOS:
        svg = build_repo_card_svg(name, repo_lookup.get(name.lower()))
        (ASSETS_DIR / f"card-{name}.svg").write_text(svg, encoding="utf-8")

    # 5. The Lab Notebook
    (ASSETS_DIR / "lab-notebook-dark.svg").write_text(build_lab_notebook_svg(data, True), encoding="utf-8")
    (ASSETS_DIR / "lab-notebook-light.svg").write_text(build_lab_notebook_svg(data, False), encoding="utf-8")

    sync_readme_cache_tags()
    print(f"Generated all profile SVGs for {USERNAME} in {ASSETS_DIR}/")


if __name__ == "__main__":
    main()
