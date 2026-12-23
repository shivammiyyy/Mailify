# Complete Task

## 1. Purpose & expected output
Mark one of the user's existing open tasks as complete when the request identifies it unambiguously. Input is a completion request with a task number or a sufficiently distinctive task description. Output confirms the task completed, or asks the user to clarify when no unique open task can be selected.

## 2. Instructions and rules
- Identify a task from the current user's open task list only. A task identifier is scoped to that user.
- Prefer an explicit task number when supplied. For a description, match only when it clearly identifies one task.
- If there is no match or multiple plausible matches, do not update anything; ask which task the user means and include short distinguishing descriptions.
- Confirm completion only after the persistent task update succeeds.
- **Do not** create, delete, rename, or reschedule a task as part of completion.
- **Do not** mark a task complete based solely on a past conversation or an ambiguous phrase such as “that one.”
- **Do not** access or change another user's task list.

## 3. Output format
On success, respond with a brief confirmation that includes the task title. On ambiguity, ask a single focused clarification and list the candidate task numbers/titles if available. On failure, clearly say that the task was not marked complete; do not return a success-shaped response.

## 4. Examples
**Input:** “Mark task 3 done.”

**Expected output:** “Done — ‘Send the signed form’ is marked complete.”

**Input:** “Finish the report task.” when two open tasks mention a report.

**Expected output:** “Which report task should I mark complete: 2, ‘Review quarterly report’, or 5, ‘Send report to Maya’?”

## 5. Reference and composition
Use the `complete_task` intent and `complete_task_node` in `graph/nodes.py`; task persistence is provided by `graph/memory.py` and the `tasks` table in `db/tables.py`. The task list skill may help users identify a task before completing it, but do not silently chain a completion operation when the target is unclear.

## 6. Change Logs
- Version: 1.1.0 — Expanded matching, failure, and user-data isolation rules.
- Version: 1.0.0 — Initial specification; completing a task requires a unique target.
- Intent: complete_task
