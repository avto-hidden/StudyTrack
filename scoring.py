"""One shared IELTS practice band calculation for HTML and JSON inputs."""

from math import floor


def calculate_overall(scores):
    if len(scores) != 4 or any(
        not 0 <= score <= 9 or score * 2 % 1 != 0
        for score in scores
    ):
        raise ValueError("Each score must be between 0 and 9 in half-band steps.")
    return floor(sum(scores) / 4 * 2 + 0.5) / 2
