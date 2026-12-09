import json

from vef.label.llm_client import LLMTeacher


def test_llm_teacher_parses_structured_output(ctx, dev):
    v = dev["videos"][0]
    ms = ctx.mentions(v)
    cand = sorted({c for m in ms for c in m.candidates})
    seen = {}

    def transport(url, headers, body):
        seen.update(url=url, body=body)
        return {"choices": [{"message": {"content": json.dumps({"entities": cand[:1], "suitability": "kids"})}}],
                "usage": {"prompt_tokens": 900, "completion_tokens": 40}}

    t = LLMTeacher(ctx.kg, "http://gw/v1/", "gemini-flash", "k", transport)
    lab = t.label(v, ms)
    assert lab.entities == cand[:1] and lab.suitability == "kids" and lab.tokens_in == 900
    assert seen["url"] == "http://gw/v1/chat/completions"
    assert seen["body"]["response_format"]["json_schema"]["strict"] is True
    assert cand[0] in seen["body"]["messages"][1]["content"]


def test_llm_teacher_survives_bad_answers(ctx, dev):
    v = dev["videos"][0]
    t = LLMTeacher(ctx.kg, "http://gw", "m", transport=lambda *a: {"choices": [{"message": {"content": "not json"}}]})
    lab = t.label(v, ctx.mentions(v))
    assert lab.entities == [] and lab.confidence == 0.0 and lab.rejected == [("*", "unparseable_answer")]
