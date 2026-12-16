# Integration Examples

This directory contains example implementations for integrating the mileage tracker embed.

## Examples

### 1. Node.js Token Server (`node-server/`)

A backend server that handles the token exchange. Required for all client integrations.

```bash
cd node-server
npm install
MILEAGE_SECRET_KEY=sk_live_xxx npm start
```

### 2. React App (`react-app/`)

A React application demonstrating the full integration flow.

```bash
cd react-app
npm install
npm run dev
```

### 3. Script Tag (`script-tag/`)

A vanilla JavaScript/HTML implementation with no build step.

```bash
cd script-tag
npx serve .
```

## Running Locally

1. Start the mileage tracker API (from `/workspace/backend`):
   ```bash
   uvicorn app.main:app --reload
   ```

2. Start the token server:
   ```bash
   cd node-server && MILEAGE_SECRET_KEY=your_key npm start
   ```

3. Run your chosen client example.

## Architecture

```
┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│  Client App      │      │  Token Server    │      │  Mileage API     │
│  (React/HTML)    │      │  (Node.js)       │      │                  │
└────────┬─────────┘      └────────┬─────────┘      └────────┬─────────┘
         │                         │                         │
         │  1. Request token       │                         │
         │────────────────────────►│                         │
         │                         │  2. Create session      │
         │                         │  (sk_* key)             │
         │                         │────────────────────────►│
         │                         │◄────────────────────────│
         │                         │  embed_token            │
         │◄────────────────────────│                         │
         │  embed_token            │                         │
         │                         │                         │
         │  3. API calls with embed_token + pk_* key         │
         │──────────────────────────────────────────────────►│
```

## Security

- **Secret keys (`sk_*`)**: Only used server-side in the token server
- **Publishable keys (`pk_*`)**: Safe to embed in client code
- **Embed tokens**: Short-lived (15 min), scoped to single user
