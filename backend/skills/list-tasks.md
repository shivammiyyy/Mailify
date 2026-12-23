# List Tasks

## 1. Purpose & expected output
Show the authenticated user's currently open tasks in a useful, readable order. Input is a request to list, view, or show outstanding tasks. Output is a numbered list of stored task titles and due dates when available, or a clear empty-state response.

## 2. Instructions and rules
- Read tasks from the current user's persistent task list only.
- Preserve the stored title and due date. Order due tasks first when their dates are known; do not infer missing dates.
- If a task list cannot be loaded, report the failure rather than presenting an empty list.
- Keep the response focused on open tasks; only include completed tasks if explicitly supported and requested.
- **Do not** create, edit, complete, or delete tasks while listing them.
- **Do not** claim a task exists unless it was returned from storage.
- **Do not** reveal task data belonging to another user.

## 3. Output format
Use a numbered list. Include a due date next to a task only when one is stored. If there are no open tasks, say: `You have no open tasks.` Keep extra commentary to a minimum.

## 4. Examples
**Input:** “Show my tasks.”

**Expected output:**
```text
Open tasks
1. Submit the travel form — due Friday
2. Follow up with Priya
```

**Input:** The user has no open tasks.

**Expected output:** “You have no open tasks.”

## 5. Reference and composition
The `list_tasks` intent is handled by `list_tasks_node` in `graph/nodes.py`; persistent reads are in `graph/memory.py` backed by the `tasks` table in `db/tables.py`. Use Create Task to add a reminder and Complete Task to update a selected open item; do not chain either operation into a listing request.

## 6. Change Logs
- Version: 1.1.0 — Expanded read scope, ordering, and failure handling.
- Version: 1.0.0 — Initial specification; task listing is read-only.
- Intent: list_tasks
