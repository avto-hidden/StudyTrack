RECOMMENDATIONS = {
    "Listening": (
        "Practise listening exercises and review "
        "your mistakes using transcripts."
    ),
    "Reading": (
        "Practise timed Matching Headings and "
        "True/False/Not Given questions."
    ),
    "Writing": (
        "Practise Writing Task 1 and Task 2. "
        "Review grammar, vocabulary and essay structure."
    ),
    "Speaking": (
        "Record your Speaking Part 2 answers "
        "and review fluency and grammar."
    )
}


def analyze_results(results):

    if not results:
        return None

    recent = results[:10]

    skills = [
        "Listening",
        "Reading",
        "Writing",
        "Speaking"
    ]

    averages = {}

    for skill in skills:
        averages[skill] = sum(
            result[skill.lower()]
            for result in recent
        ) / len(recent)

    highest = max(averages.values())
    lowest = min(averages.values())

    strongest = [
        skill for skill in skills
        if averages[skill] == highest
    ]

    weakest = [
        skill for skill in skills
        if averages[skill] == lowest
    ]

    balanced = highest == lowest

    average_overall = sum(
        result["overall"]
        for result in recent
    ) / len(recent)

    best_overall = max(
        result["overall"]
        for result in results
    )

    if balanced:
        recommendations = [
            "Your skills are balanced. "
            "Continue practising all four skills."
        ]
        weakest = []
    else:
        recommendations = [
            RECOMMENDATIONS[skill]
            for skill in weakest
        ]

    return {
        "count": len(recent),
        "averages": averages,
        "strongest": strongest,
        "weakest": weakest,
        "strongest_score": highest,
        "weakest_score": lowest,
        "average_overall": average_overall,
        "best_overall": best_overall,
        "balanced": balanced,
        "recommendations": recommendations
    }