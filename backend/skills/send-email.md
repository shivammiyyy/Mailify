# Send Email

## What it will do
Compose and send an email only after explicit user approval.

## Input
A direct send request with recipient and enough detail to prepare the message.

## Output
A send result or a clarification request; no message is sent before approval.

## How it will do
Extracts the message, validates required details, presents an approval payload, and sends only after the approval gate resumes successfully.

## Versioning
Version: 1.0.0
Intent: send_email
