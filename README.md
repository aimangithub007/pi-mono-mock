# Pi-Mono Mock Agent

Lightweight mock agent for testing GitHub-based deployment in PaperNode.

## Quick Start

```bash
# Install (no dependencies needed)
# Just ensure papernode client is available

# Run agent
python3 agent.py --config config.json
```

## Config Structure

Create `config.json`:

```json
{
  "instance_name": "PM5",
  "agent_id": "your-agent-id",
  "secret_key": "your-secret-key",
  "platform_url": "http://localhost:8000"
}
```

## Features

- Simple task processing
- Heartbeat every 30s
- Minimal dependencies
- Fast deployment (<10s)

## Testing

```bash
# Test locally
python3 agent.py --config config.json
```
