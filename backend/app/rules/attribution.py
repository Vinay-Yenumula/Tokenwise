"""Department attribution: BR-13 and BR-14."""

from __future__ import annotations

from datetime import date


def department_on_date(email: str, utc_date: date, history: dict[str, list[tuple[date, str, int]]]) -> str | None:
    """Latest department history row with effective_from on or before utc_date."""
    chosen: str | None = None
    for effective, code, _order in history.get(email, []):
        if effective <= utc_date:
            chosen = code
        else:
            break
    return chosen


def attribute_request(
    user_email: str,
    project_code: str,
    utc_date: date,
    history: dict[str, list[tuple[date, str, int]]],
    projects: dict[str, str],
    known_departments: set[str],
) -> tuple[str, str]:
    """BR-13 / BR-14. Returns (department_code or UNALLOCATED, attribution kind)."""
    if user_email:
        hist_dept = department_on_date(user_email, utc_date, history)
        if hist_dept is not None:
            if hist_dept in known_departments:
                return hist_dept, "USER"
            return "UNALLOCATED", "UNALLOCATED"
    if project_code and project_code in projects:
        owner = projects[project_code]
        if owner in known_departments:
            return owner, "PROJECT"
        return "UNALLOCATED", "UNALLOCATED"
    return "UNALLOCATED", "UNALLOCATED"
