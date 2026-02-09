# Linear Test Plan Automation

Automated workflow for generating test plans and test cases when issues are assigned to Cursor agent in Linear.

## Overview

This automation:
1. Detects when an issue is assigned to the Cursor agent
2. Automatically creates a "Test plan" sub-issue
3. When the test plan is marked "Done", creates a "Implement test cases" sub-issue
4. Cursor agent generates test cases based on the test plan

## Architecture

- **Webhook Server**: FastAPI server that receives Linear webhook events
- **Linear Client**: GraphQL client for interacting with Linear API
- **Event Handler**: Processes webhook events and creates sub-issues

## Prerequisites

- Python 3.9+
- Linear API key with write permissions
- Cursor agent user ID in Linear
- Public HTTPS endpoint for webhook (use ngrok for local testing)

## Setup

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

Required variables:
- `LINEAR_API_KEY`: Your Linear API key (get from Settings > API)
- `CURSOR_AGENT_USER_ID`: The user ID of your Cursor agent in Linear

**Note:** The team ID is automatically retrieved from the issue data, so you don't need to configure it.

Optional variables:
- `DONE_STATUS_NAME`: Status name for "Done" (default: "Done")
- `TODO_STATUS_NAME`: Status name for "Todo" (default: "Todo")
- `WEBHOOK_SECRET`: Secret for webhook verification (recommended for production)

### 3. Find Your Cursor Agent User ID

You can find the Cursor agent's user ID by:
1. Going to Linear Settings > Agents
2. Finding the Cursor agent
3. The user ID is in the URL or API response

Alternatively, use the Linear API:
```graphql
query {
  users {
    nodes {
      id
      name
      email
    }
  }
}
```

### 4. Run the Server

```bash
python main.py
```

Or with uvicorn directly:
```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 5. Set Up Webhook in Linear

**Important:** Linear sends webhooks TO your app. Your app listens for webhooks FROM Linear.

**Registration Process:**
1. **Start your app** (the FastAPI server we built) - it listens on `/webhook` endpoint
2. **Make your app publicly accessible** (deploy it or use ngrok for local testing)
3. **Register the webhook URL in Linear:**
   - Go to Linear Settings > Administration > API
   - Click "Create webhook"
   - Set the URL to your public endpoint: `https://your-domain.com/webhook`
   - Select event: `Issue.updated`
   - Save the webhook

**For local testing**, use ngrok to expose your local server:
```bash
# Terminal 1: Start your app
python main.py

# Terminal 2: Expose it publicly
ngrok http 8000
```
Then use the ngrok HTTPS URL (e.g., `https://abc123.ngrok.io/webhook`) in Linear webhook configuration.

**Flow:**
```
Linear Issue Updated → Linear sends webhook → Your app receives at /webhook → Processes event → Creates sub-issues
```

## Usage

### Automatic Flow

1. Create an issue in Linear
2. Assign the issue to the Cursor agent
3. The webhook detects the assignment
4. A "Test plan: [ISSUE-KEY]" sub-issue is automatically created
5. Cursor generates the test plan and marks it "Done"
6. A "Implement test cases: [ISSUE-KEY]" sub-issue is automatically created
7. Cursor generates test cases based on the test plan

### Manual Testing

You can test the webhook handler manually:

```python
from webhook_handler import WebhookHandler

handler = WebhookHandler()

# Simulate an issue assignment event
event = {
    "type": "Issue",
    "action": "update",
    "data": {
        "id": "your-issue-id",
        "assigneeId": "cursor-agent-user-id",
        "teamId": "your-team-id",
        "parentId": None
    },
    "updatedFrom": {
        "assigneeId": None
    }
}

result = handler.process_event(event)
print(result)
```

## Configuration

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `LINEAR_API_KEY` | Yes | Linear API key |
| `CURSOR_AGENT_USER_ID` | Yes | Cursor agent's user ID |
| `DONE_STATUS_NAME` | No | Status name for "Done" (default: "Done") |
| `TODO_STATUS_NAME` | No | Status name for "Todo" (default: "Todo") |
| `WEBHOOK_SECRET` | No | Webhook verification secret |
| `PORT` | No | Server port (default: 8000) |
| `HOST` | No | Server host (default: 0.0.0.0) |

## API Endpoints

### `GET /`
Health check endpoint.

### `GET /health`
Health check with configuration validation.

### `POST /webhook`
Webhook endpoint for Linear events. Requires `linear-signature` header if `WEBHOOK_SECRET` is configured.

## Error Handling

The webhook handler includes:
- **Idempotency**: Checks for existing sub-issues before creating
- **Error logging**: All errors are logged with full stack traces
- **Graceful failures**: Returns 200 status even on errors to prevent Linear retries

## Monitoring

Check logs for:
- Webhook events received
- Sub-issue creation success/failure
- Errors and exceptions

## Troubleshooting

### Webhook not receiving events
- Verify webhook URL is publicly accessible
- Check Linear webhook configuration
- Verify webhook is enabled in Linear settings

### Sub-issues not created
- Check logs for errors
- Verify API key has write permissions
- Verify Cursor agent user ID is correct
- Check that issue is not already a sub-issue

### Status detection not working
- Verify status names match your Linear workflow
- Check that status exists for the team
- Review logs for status lookup errors

## Development

### Project Structure

```
.
├── main.py              # FastAPI webhook server
├── webhook_handler.py   # Event processing logic
├── linear_client.py     # Linear GraphQL client
├── config.py           # Configuration management
├── requirements.txt    # Python dependencies
├── .env.example        # Environment variable template
└── README.md           # This file
```

### Adding Features

To extend the automation:
1. Add new event handlers in `webhook_handler.py`
2. Add new GraphQL queries/mutations in `linear_client.py`
3. Update configuration in `config.py` if needed

## License

MIT
