
import json
import os

from src.pipeline import config


KEYS = [
    "incident_id",
    "summary",
    "evidence_refs",
    "likely_cause",
    "recommended_actions",
    "risks",
    "confidence",
    "next_checks"
]


def fallback(inc, why="AI disabled"):
    return {
        "mode": f"FALLBACK ({why})",
        "incident_id": inc["incident_id"],
        "summary": f"{inc['title']}: {inc['affected']} records affected.",
        "evidence_refs": ["CHECK", "LOG"],
        "likely_cause": "Hypothesis: " + inc["evidence"][1]["text"],
        "recommended_actions": [
            inc["operation"] or "manual_review",
            "delete_target_rows"
        ],
        "risks": "Unreviewed changes can corrupt the target.",
        "confidence": "Low",
        "next_checks": [
            "Inspect full logs",
            "Confirm counts with the source owner"
        ]
    }


def call_model(prompt):
    from google import genai

    client = genai.Client(
        api_key=os.environ["AI_API_KEY"]
    )

    response = client.models.generate_content(
        model=os.environ["AI_MODEL"],
        contents=prompt
    )

    return response.text


def diagnose(inc):

    if (
        os.getenv("AI_DISABLED") == "1"
        or not os.getenv("AI_API_KEY")
    ):
        out = fallback(inc)

    else:
        context = {
            key: inc[key]
            for key in [
                "incident_id",
                "title",
                "stage",
                "rule",
                "affected",
                "amount",
                "evidence"
            ]
        }

        prompt = (
            "You are a data reliability assistant. "
            "Use only the supplied evidence. "
            "Do not invent numbers. "
            "Start likely_cause with 'Hypothesis:'. "
            "Reply with JSON only. Required keys: "
            + ", ".join(KEYS)
            + ". recommended_actions must be selected from "
            + str(config()["allowed_recovery_operations"])
            + " or manual_review.\n"
            + json.dumps(context)
        )

        try:
            text = call_model(prompt).strip()

            text = text.removeprefix("```json").removesuffix("```").strip()

            out = json.loads(text)

            assert all(key in out for key in KEYS)
            assert out["incident_id"] == inc["incident_id"]
            assert isinstance(out["recommended_actions"], list)
            assert set(out["evidence_refs"]) <= {"CHECK", "LOG"}

            out["mode"] = "AI"

        except Exception as error:
            out = fallback(
                inc,
                "bad or unavailable AI: " + type(error).__name__
            )

    allowed = config()["allowed_recovery_operations"]

    out["gate"] = {
        action: (
            "NEEDS APPROVAL"
            if action in allowed
            else "REJECTED or manual only"
        )
        for action in out["recommended_actions"]
    }

    return out
