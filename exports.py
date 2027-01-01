import csv

from io import StringIO
from flask import Blueprint, Response

import database
from auth import current_user_id


exports_bp = Blueprint("exports", __name__)


@exports_bp.route("/results/export", methods=["GET"])
def export_results():

    results = database.get_results(current_user_id())

    output = StringIO(newline="")
    writer = csv.writer(output)

    writer.writerow([
        "ID",
        "Date (UTC)",
        "Listening",
        "Reading",
        "Writing",
        "Speaking",
        "Overall"
    ])

    for result in results:

        writer.writerow([
            result["id"],
            result["date"],
            result["listening"],
            result["reading"],
            result["writing"],
            result["speaking"],
            result["overall"]
        ])

    return Response(
        output.getvalue(),
        content_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                'attachment; filename="studytrack_results.csv"',
            "Cache-Control": "no-store"
        }
    )