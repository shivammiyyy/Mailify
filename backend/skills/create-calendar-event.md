# Create Calendar Event

## What it will do
Prepare a Google Calendar event from the user's scheduling request.

## Input
An event request with a title, start and end times, and optional attendees or Google Meet preference.

## Output
A proposed event, conflict information, or a clarification request.

## How it will do
Extracts event details, checks for conflicts, applies the action policy, and creates the event only after approval.

## Versioning
Version: 1.0.0
Intent: draft_calendar_event
