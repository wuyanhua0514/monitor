"""Native Superset measures. All denominators use the currently filtered call set."""

DIALED = "COUNT(DISTINCT contact_id)"
REACHED = "COUNT(DISTINCT CASE WHEN is_connected THEN contact_id END)"
CONNECTED = "COUNT(CASE WHEN is_connected THEN 1 END)"
NON_VM = "COUNT(CASE WHEN is_connected AND intention <> 'G' THEN 1 END)"
VM = "COUNT(CASE WHEN is_connected AND intention = 'G' THEN 1 END)"
# 开口率和短通话率在图表 Filters 中统一排除 G，分子只保留额外条件。
SPEECH = "COUNT(CASE WHEN is_connected AND intention <> 'F' THEN 1 END)"
COUNT_FILTERS = {
    "Voicemail Call Count": ("IN", ["G"]),
    "Non-voicemail Connected Call Count": ("NOT IN", ["G"]),
    "Calls with User Speech": ("NOT IN", ["F", "G"]),
}
EXCLUDE_G = {
    "User Speech Rate (Excluding F/G)",
    "Short Call Rate (≤ 5 s)",
    "Short Call Rate (≤ 10 s)",
    "Average Call Duration (s)",
    "Average Valid Conversation Turns",
    "Call Duration Distribution",
}
SAMPLES = "flatten(list(CAST(e2e_latency_samples_ms AS DOUBLE[])))"


def ratio(top: str, bottom: str) -> str:
    return f"({top}) / NULLIF(({bottom}), 0)"


def short(seconds: int) -> str:
    return ratio(
        f"COUNT(CASE WHEN is_connected AND bill_sec <= {seconds} THEN 1 END)", CONNECTED
    )


METRICS = {
    "Contacts Dialed": DIALED,
    "Contacts Reached": REACHED,
    "Contacts Not Reached": f"{DIALED} - {REACHED}",
    "Connected Call Count": CONNECTED,
    "Label Count": "COUNT(intention)",
    "Average Call Duration (s)": "AVG(bill_sec)",
    "Total Call Duration (s)": "SUM(bill_sec)",
    "Call Duration Count": "COUNT(duration_bucket)",
    "Average Valid Conversation Turns": "AVG(valid_talk_round)",
    "Total Valid Conversation Turns": "SUM(valid_talk_round)",
    "Average E2E Latency (ms)": f"list_avg({SAMPLES})",
    **{
        f"E2E Latency P{p} (ms)": f"list_aggregate({SAMPLES}, 'quantile_cont', {p / 100})"
        for p in (50, 90, 95)
    },
    "Average LLM TTFT (ms)": ratio(
        "SUM(llm_ttft_samples_ms)", "SUM(llm_ttft_sample_count)"
    ),
    "Average TTS TTFA (ms)": ratio(
        "SUM(tts_ttfa_samples_ms)", "SUM(tts_ttfa_sample_count)"
    ),
    "Input Token Count": "SUM(input_token_total)",
    "Cached Input Token Count": "SUM(cached_input_token_total)",
    "TTS Cache Hit Turns": "SUM(tts_cache_hit_turn_count)",
    "TTS Cache Valid Turns": "SUM(tts_cache_valid_turn_count)",
    "Contact Reach Rate": ratio(REACHED, DIALED),
    "Voicemail Rate": ratio(VM, CONNECTED),
    "Non-voicemail Call Percentage": ratio(NON_VM, CONNECTED),
    "User Speech Rate (Excluding F/G)": ratio(SPEECH, CONNECTED),
    "Short Call Rate (≤ 5 s)": short(5),
    "Short Call Rate (≤ 10 s)": short(10),
    "LLM Cached Input Token Percentage": ratio(
        "SUM(cached_input_token_total)", "SUM(input_token_total)"
    ),
    "TTS First Audio Cache Hit Rate": ratio(
        "SUM(tts_cache_hit_turn_count)", "SUM(tts_cache_valid_turn_count)"
    ),
}

ATOMIC = (
    "Contacts Dialed",
    "Contacts Reached",
    "Contacts Not Reached",
    "Connected Call Count",
    "Label Count",
    "Average Call Duration (s)",
    "Average Valid Conversation Turns",
    "Average E2E Latency (ms)",
    "Average LLM TTFT (ms)",
    "Average TTS TTFA (ms)",
    "Input Token Count",
    "Cached Input Token Count",
    "TTS Cache Hit Turns",
    "TTS Cache Valid Turns",
)


def chart_metric(name: str) -> str | dict:
    if name in ATOMIC:
        return name
    return {
        "expressionType": "SQL",
        "label": name,
        "hasCustomLabel": True,
        "sqlExpression": METRICS[name],
    }


COLUMNS = {
    "call_date": "Call Date",
    "robot_id": "Bot ID",
    "version_code": "Version",
    "intention": "Label",
    "bill_sec": "Call Duration (s)",
    "valid_talk_round": "Valid Conversation Turns",
    "duration_bucket": "Call Duration Bucket",
}


def number_format(name: str) -> str:
    if "Rate" in name or "Percentage" in name:
        return ".1%"
    if name.startswith(("Average", "E2E")):
        return ",.1f"
    return ",d"


ROWS = [
    ["Contacts Dialed", "Contacts Reached", "Contacts Not Reached"],
    ["Contact Reach Rate", "Voicemail Call Count", "Voicemail Rate"],
    ["Non-voicemail Connected Call Count", "Non-voicemail Call Percentage"],
    ["Calls with User Speech", "User Speech Rate (Excluding F/G)"],
    ["Short Call Rate (≤ 5 s)", "Short Call Rate (≤ 10 s)"],
    ["Average Call Duration (s)", "Average Valid Conversation Turns"],
    ["Call Duration Distribution", "Label Distribution"],
    ["Average E2E Latency (ms)", "Average LLM TTFT (ms)", "Average TTS TTFA (ms)"],
    ["LLM Cached Input Token Percentage", "TTS First Audio Cache Hit Rate"],
]
