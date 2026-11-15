"""Read-only adapters for documented public employer job boards."""
import html
import json
import re
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class TextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain(value):
    parser = TextParser()
    parser.feed(html.unescape(value or ""))
    return " ".join(" ".join(parser.parts).split())


def validate_source(source):
    if not isinstance(source, dict):
        raise ValueError("Each source must be an object")
    if source.get("provider") not in ("greenhouse", "lever", "ashby"):
        raise ValueError("Provider must be greenhouse, lever, or ashby")
    if not isinstance(source.get("board"), str) or not re.fullmatch(r"[A-Za-z0-9_-]+", source["board"]):
        raise ValueError("Use the board token from the employer's careers URL")
    if not isinstance(source.get("company"), str) or not source["company"].strip():
        raise ValueError("Source requires a company name")
    if source.get("region", "global") not in ("global", "eu"):
        raise ValueError("Region must be global or eu")
    if source.get("region") == "eu" and source["provider"] != "lever":
        raise ValueError("The region option applies only to Lever")
    return source


def fetch_json(url):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "job-finding-cli/0.1"})
    try:
        with urlopen(request, timeout=25) as response:
            body = response.read(20_000_001)
        if len(body) > 20_000_000:
            raise ValueError("Job feed exceeded the 20 MB limit")
        return json.loads(body)
    except (HTTPError, URLError, TimeoutError) as exc:
        raise ValueError(f"Could not read {url}: {exc}") from exc


def normalize(source, payload):
    provider = source["provider"]
    rows = payload if provider == "lever" else payload.get("jobs") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f"Unexpected {provider} feed: expected a job list")
    jobs = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Unexpected non-object job entry")
        job = {"company": source["company"], "source": f"{provider}:{source['board']}",
               "source_id": str(row.get("id", "")), "published_at": "", "updated_at": ""}
        if provider == "greenhouse":
            if row.get("internal_job_id", 1) is None:
                continue  # General prospect forms are not open positions.
            location = (row.get("location") or {}).get("name", "")
            job.update(title=row.get("title"), url=row.get("absolute_url"), location=location,
                       description=plain(row.get("content")), updated_at=row.get("updated_at") or "",
                       remote=True if re.search(r"\bremote\b", location, re.I) else None)
        elif provider == "lever":
            categories = row.get("categories") or {}
            locations = categories.get("allLocations") or [categories.get("location", "")]
            description = [row.get("descriptionPlain") or plain(row.get("description"))]
            description += [plain(item.get("text", "") + " " + item.get("content", "")) for item in row.get("lists", [])]
            description += [row.get("additionalPlain") or plain(row.get("additional"))]
            workplace = row.get("workplaceType")
            job.update(title=row.get("text"), url=row.get("hostedUrl"), location="; ".join(locations),
                       description=" ".join(description),
                       remote=workplace == "remote" if workplace in ("remote", "on-site", "hybrid") else None)
        else:
            if row.get("isListed") is False:
                continue
            locations = [row.get("location", "")] + [x.get("location", "") for x in row.get("secondaryLocations", [])]
            job.update(title=row.get("title"), url=row.get("jobUrl"), location="; ".join(locations),
                       description=row.get("descriptionPlain") or plain(row.get("descriptionHtml")),
                       published_at=row.get("publishedAt") or "", remote=row.get("isRemote"))
        jobs.append(job)
    return jobs


def fetch_source(source, get=fetch_json):
    validate_source(source)
    provider, board = source["provider"], source["board"]
    if provider == "greenhouse":
        return normalize(source, get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"))
    if provider == "ashby":
        return normalize(source, get(f"https://api.ashbyhq.com/posting-api/job-board/{board}"))
    host = "api.eu.lever.co" if source.get("region") == "eu" else "api.lever.co"
    jobs, seen = [], set()
    for offset in range(0, 10000, 100):
        payload = get(f"https://{host}/v0/postings/{board}?mode=json&skip={offset}&limit=100")
        page = normalize(source, payload)
        for job in page:
            identity = job["source_id"] or job["url"]
            if identity in seen:
                raise ValueError("Lever returned overlapping pages; fetch aborted to avoid incomplete results")
            seen.add(identity)
        jobs.extend(page)
        if len(payload) < 100:
            return jobs
    raise ValueError("Lever pagination exceeded 10,000 jobs; fetch aborted")
