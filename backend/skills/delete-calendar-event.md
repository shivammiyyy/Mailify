# Delete Calendar Event

## What it will do
Identify a calendar event and delete it only after the user approves the action.

## Input
A request to cancel or delete an identifiable event.

## Output
A confirmation prompt with the matched event, or a clarification when the match is ambiguous.

## How it will do
Fetches upcoming events, matches the requested event, applies the high-risk policy, and performs deletion only after approval.

## Versioning
Version: 1.0.0
Intent: delete_calendar_event
