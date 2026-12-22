"""Small opt-in cross-team payload. No implicit publishing."""

import json
from . import workflow as wf


def snapshot(item):
    return json.dumps(
        dict(
            case_id=item["id"],
            trip=item["trip"],
            demo=item["demo"],
            version=wf.ANALYSIS_VERSION,
            finding=item["category"],
            flags=item["flags"],
            peak=item["peak"],
            forecast=item["forecast"],
            analysed=item["analysed"],
        ),
        indent=2,
        ensure_ascii=False,
    )
