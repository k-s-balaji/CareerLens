import logging
import time

import requests

log = logging.getLogger(__name__)

SEARCH_URL = "https://himalayas.app/jobs/api/search"


def get_page(keyword, page):
    for attempt in range(5):
        reply = requests.get(
            SEARCH_URL,
            params={"q": keyword, "page": page, "sort": "recent"},
            timeout=30,
        )
        if reply.status_code == 429:
            try:
                wait = int(reply.headers.get("Retry-After", ""))
            except ValueError:
                wait = 5 * (attempt + 1)
            time.sleep(wait)
            continue
        if reply.status_code == 404:
            return []
        reply.raise_for_status()
        return reply.json().get("jobs", [])
    raise requests.HTTPError("The job site kept asking us to slow down (too many requests)")


def first_value(job, *names):
    for name in names:
        value = job.get(name)
        if value:
            return value
    return ""


def join_tags(job):
    tags = job.get("categories") or []
    if isinstance(tags, str):
        tags = [tags]
    return "|".join(str(tag) for tag in tags if tag)


def simplify_job(job):
    title = first_value(job, "title")
    company = first_value(job, "companyName", "company_name")
    return {
        "id": first_value(job, "guid", "id", "applicationLink") or title + "-" + company,
        "title": title,
        "company": company,
        "description": first_value(job, "description", "fullDescription", "descriptionHtml", "excerpt"),
        "link": first_value(job, "applicationLink", "url"),
        "tags": join_tags(job),
    }


def fetch_jobs(role, max_pages=60):
    """Returns (jobs, complete). complete is False when a page failed after some jobs were already loaded.

    If the very first page fails there is nothing to show, so the error is raised.
    """
    found = []
    complete = True
    for page in range(1, max_pages + 1):
        try:
            batch = get_page(role, page)
        except (requests.RequestException, ValueError) as error:
            if not found:
                if isinstance(error, requests.RequestException):
                    raise
                raise requests.RequestException("The job site sent a reply that could not be read") from error
            log.warning("Stopped at page %d for %r: %s", page, role, error)
            complete = False
            break
        if not batch:
            break
        found += [simplify_job(job) for job in batch]
        time.sleep(1)
    return [job for job in found if job["title"]], complete
