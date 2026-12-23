# Create Task

## 1. Purpose & expected output
Create a personal task/reminder from the user's explicit request. Input is a task description and optional due date or source context. Output confirms the saved task and its due date when one was supplied; when the description or due date cannot be interpreted safely, ask for clarification before saving.

## 2. Instructions and rules
- Capture the user's intended action as a concise task title. Preserve meaningful names, dates, and context.
- Parse a due date only when the message gives enough information to interpret it. Use the user's configured timezone where relevant.
- Create the task for the authenticated user and confirm only after persistence succeeds.
- If the request includes several independent tasks, capture each only when the intended list is clear; otherwise ask whether to split them.
- **Do not** invent a due date, owner, priority, or task details.
- **Do not** mark a new task complete or create a calendar event as a side effect.
- **Do not** store sensitive credentials or unrelated private data in a task title.
- **Do not** claim a task was saved when persistence fails.

## 3. Output format
Confirm in one sentence, quoting the task title and including the due date when available. If there is no due date, omit it rather than implying one. If details need clarification, ask one concise question and do not create a partial task.

## 4. Examples
**Input:** “Remind me to submit the travel form by Friday.”

**Expected output:** “Added task: ‘Submit the travel form’, due Friday [date].”

**Input:** “Remind me to follow up with Priya.”

**Expected output:** “Added task: ‘Follow up with Priya’.” No due date is invented.

## 5. Reference and composition
The `create_task` intent uses `prepare_task_from_message` followed by `create_task_node` in `graph/nodes.py`. Task storage and open-task retrieval are in `graph/memory.py` and `db/tables.py`. For a task-list request, use List Tasks; for marking an existing task complete, use Complete Task.

## 6. Change Logs
- Version: 1.1.0 — Expanded task extraction, due-date, and persistence rules.
- Version: 1.0.0 — Initial specification; new tasks are saved only from explicit requests.
- Intent: create_task
