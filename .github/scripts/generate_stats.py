import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from html import escape

API_URL = "https://api.github.com/graphql"

PROFILE_QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    contributionsCollection { totalPullRequestReviewContributions }
    repositoriesContributedTo(
      first: 1
      contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]
    ) { totalCount }
    repositories(
      first: 100
      after: $after
      ownerAffiliations: OWNER
      isFork: false
      orderBy: {field: STARGAZERS, direction: DESC}
    ) {
      nodes { stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

THEMES = {
    "github-stats.svg": {
        "background": "#f9f8fd",
        "border": "#dad3e8",
        "text": "#272c3e",
        "title": "#6842a2",
        "icon": "#22698d",
        "ring": "#794bc5",
        "track": "#e9dff6",
    },
    "github-stats-dark.svg": {
        "background": "#232633",
        "border": "#41465a",
        "text": "#e7eaf3",
        "title": "#ccb5ff",
        "icon": "#83d6f5",
        "ring": "#b594f8",
        "track": "#423651",
    },
}

ICONS = {
    "star": "M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25zm0 2.445L6.615 5.5a.75.75 0 01-.564.41l-3.097.45 2.24 2.184a.75.75 0 01.216.664l-.528 3.084 2.769-1.456a.75.75 0 01.698 0l2.77 1.456-.53-3.084a.75.75 0 01.216-.664l2.24-2.183-3.096-.45a.75.75 0 01-.564-.41L8 2.694v.001z",
    "commit": "M1.643 3.143L.427 1.927A.25.25 0 000 2.104V5.75c0 .138.112.25.25.25h3.646a.25.25 0 00.177-.427L2.715 4.215a6.5 6.5 0 11-1.18 4.458.75.75 0 10-1.493.154 8.001 8.001 0 101.6-5.684zM7.75 4a.75.75 0 01.75.75v2.992l2.028.812a.75.75 0 01-.557 1.392l-2.5-1A.75.75 0 017 8.25v-3.5A.75.75 0 017.75 4z",
    "pull-request": "M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z",
    "issue": "M8 9.5a1.5 1.5 0 100-3 1.5 1.5 0 000 3z M8 0a8 8 0 100 16A8 8 0 008 0zM1.5 8a6.5 6.5 0 1113 0 6.5 6.5 0 01-13 0z",
    "repo": "M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8zM5 12.25v3.25a.25.25 0 00.4.2l1.45-1.087a.25.25 0 01.3 0L8.6 15.7a.25.25 0 00.4-.2v-3.25a.25.25 0 00-.25-.25h-3.5a.25.25 0 00-.25.25z",
    "people": "M2 5.5a3.5 3.5 0 115.898 2.549 5.507 5.507 0 013.034 4.084.75.75 0 11-1.482.235 4 4 0 00-7.9 0 .75.75 0 01-1.482-.236A5.507 5.507 0 013.102 8.05 3.493 3.493 0 012 5.5zM11 4a3.001 3.001 0 012.22 5.018 5.01 5.01 0 012.56 3.012.749.749 0 01-.885.954.752.752 0 01-.549-.514 3.507 3.507 0 00-2.522-2.372.75.75 0 01-.574-.73v-.352a.75.75 0 01.416-.672A1.5 1.5 0 0011 5.5.75.75 0 0111 4zm-5.5-.5a2 2 0 10-.001 3.999A2 2 0 005.5 3.5z",
}

ROWS = (
    ("star", "Звёзды", "stars"),
    ("commit", "Коммиты", "commits"),
    ("pull-request", "Pull request'ы", "prs"),
    ("issue", "Issues", "issues"),
    ("repo", "Вклад в репозитории", "contributed_to"),
    ("people", "Подписчики", "followers"),
)

RANK_THRESHOLDS = (
    (1, "S"),
    (12.5, "A+"),
    (25, "A"),
    (37.5, "A-"),
    (50, "B+"),
    (62.5, "B"),
    (75, "B-"),
    (87.5, "C+"),
    (100, "C"),
)

RANK_ACTIVITY = (("commits", 1000, 2), ("prs", 50, 3), ("issues", 25, 1), ("reviews", 2, 1))
RANK_AUDIENCE = (("stars", 50, 4), ("followers", 10, 1))


def graphql(query, variables):
    request = urllib.request.Request(
        API_URL,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Content-Type": "application/json",
            "User-Agent": "profile-stats",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(f"GitHub GraphQL вернул ошибки: {payload['errors']}")
    return payload["data"]


def count_commits(login, first_year, last_year):
    fields = "\n".join(
        f'y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z", to: "{year}-12-31T23:59:59Z") '
        "{ totalCommitContributions restrictedContributionsCount }"
        for year in range(first_year, last_year + 1)
    )
    data = graphql("query($login: String!) { user(login: $login) { %s } }" % fields, {"login": login})
    return sum(
        year["totalCommitContributions"] + year["restrictedContributionsCount"]
        for year in data["user"].values()
    )


def collect_stats(login):
    stars = 0
    after = None
    while True:
        user = graphql(PROFILE_QUERY, {"login": login, "after": after})["user"]
        stars += sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"])
        page = user["repositories"]["pageInfo"]
        if not page["hasNextPage"]:
            break
        after = page["endCursor"]

    first_year = int(user["createdAt"][:4])
    last_year = datetime.now(timezone.utc).year
    return {
        "stars": stars,
        "commits": count_commits(login, first_year, last_year),
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "reviews": user["contributionsCollection"]["totalPullRequestReviewContributions"],
        "contributed_to": user["repositoriesContributedTo"]["totalCount"],
        "followers": user["followers"]["totalCount"],
    }


def format_number(value):
    return f"{value:,}".replace(",", " ")


def calculate_rank(stats):
    activity = sum(weight * (1 - 2 ** (-stats[key] / median)) for key, median, weight in RANK_ACTIVITY)
    audience = sum(weight * stats[key] / (stats[key] + median) for key, median, weight in RANK_AUDIENCE)
    total_weight = sum(weight for _, _, weight in RANK_ACTIVITY + RANK_AUDIENCE)
    fill = 100 * (activity + audience) / total_weight
    percentile = 100 - fill
    rank = next(label for threshold, label in RANK_THRESHOLDS if percentile <= threshold)
    return rank, fill


def render(stats, colors):
    width, row_height, padding = 450, 24, 24
    first_row_y = 63
    height = first_row_y + row_height * (len(ROWS) - 1) + padding
    rank, fill = calculate_rank(stats)
    ring_x = width - padding - 47
    ring_y = (first_row_y + height - padding) / 2 - 4
    ring = f'cx="{ring_x}" cy="{ring_y:g}" r="40" fill="none" stroke-width="5"'
    rank_arc = ""
    if fill > 0:
        rank_arc = (
            f'  <circle {ring} stroke="{colors["ring"]}" pathLength="100" '
            f'stroke-dasharray="{fill:.3f} 100" stroke-linecap="round" '
            f'transform="rotate(-90 {ring_x} {ring_y:g})"/>\n'
        )
    rows = []
    for index, (icon, label, key) in enumerate(ROWS):
        y = first_row_y + index * row_height
        rows.append(
            f'  <path transform="translate({padding} {y - 13})" fill-rule="evenodd" class="icon" d="{ICONS[icon]}"/>\n'
            f'  <text x="{padding + 26}" y="{y}" class="label">{escape(label)}</text>\n'
            f'  <text x="{ring_x - 75}" y="{y}" class="value" text-anchor="end">{format_number(stats[key])}</text>'
        )
    body = "\n".join(rows)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="Статистика GitHub. Ранг {rank}.">
  <style>
    text {{ font-family: 'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif; font-size: 14px; fill: {colors["text"]}; }}
    .title {{ font-size: 18px; font-weight: 700; fill: {colors["title"]}; }}
    .label {{ font-weight: 600; }}
    .value {{ font-weight: 700; font-variant-numeric: tabular-nums; }}
    .icon {{ fill: {colors["icon"]}; }}
    .rank {{ font-size: 26px; font-weight: 700; }}
  </style>
  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{colors["background"]}" stroke="{colors["border"]}"/>
  <text x="{padding}" y="32" class="title">Статистика GitHub</text>
{body}
  <circle {ring} stroke="{colors["track"]}"/>
{rank_arc}  <text x="{ring_x}" y="{ring_y:g}" class="rank" text-anchor="middle" dominant-baseline="central">{rank}</text>
</svg>
"""


def main():
    if len(sys.argv) != 2:
        sys.exit("Использование: generate_stats.py <папка для SVG>")
    out_dir = sys.argv[1]
    stats = collect_stats(os.environ["STATS_USER"])
    os.makedirs(out_dir, exist_ok=True)
    for filename, colors in THEMES.items():
        with open(os.path.join(out_dir, filename), "w", encoding="utf-8") as svg:
            svg.write(render(stats, colors))
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
