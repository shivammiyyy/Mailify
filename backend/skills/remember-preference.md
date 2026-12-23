# Remember Preference

## 1. Purpose & expected output
Persist a preference that the user explicitly asks the assistant to remember, so it can inform future responses. Input is a direct remember request containing a preference, communication style, or timezone. Output confirms what was saved, or explains what detail needs clarification or validation.

## 2. Instructions and rules
- Store only information the user explicitly asks to remember. Keep the saved value faithful to the request.
- Validate timezone names against the system timezone database before storing them. If invalid, ask the user to provide a valid region/city timezone.
- Save the preference to the current user's memory and confirm only after persistence succeeds.
- If the user asks to forget or change a preference, do not claim this skill supports that operation unless a dedicated implementation is available.
- **Do not** infer or record sensitive preferences from unrelated conversation or external content.
- **Do not** store passwords, API keys, OAuth tokens, or other authentication secrets as preferences.
- **Do not** save a preference for a different user or claim it was saved if storage fails.

## 3. Output format
On success, say `Got it — I'll remember: <preference>.` For a timezone, name the validated timezone. If the request is ambiguous, ask one focused question. On validation or storage failure, state that the preference was not saved and explain the actionable issue.

## 4. Examples
**Input:** “Remember I prefer concise emails.”

**Expected output:** “Got it — I'll remember: I prefer concise emails.”

**Input:** “Remember my timezone is Mars/Olympus.”

**Expected output:** Explain that the timezone is invalid and request a valid value such as `Asia/Kolkata`; do not store the invalid value.

## 5. Reference and composition
The `remember_preference` intent is handled by `handle_remember_preference` in `graph/nodes.py`, which validates timezone values and uses `save_preference` in `graph/memory.py`. Preferences are scoped to the current user in persistent storage. This skill does not call Gmail, Calendar, or task actions.

## 6. Change Logs
- Version: 1.1.0 — Expanded validation, sensitive-data, and persistence rules.
- Version: 1.0.0 — Initial specification; saves only explicit, validated user preferences.
- Intent: remember_preference
