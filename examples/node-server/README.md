# Node.js Token Server Example

This example shows how to create a token exchange server for the mileage tracker embed.

## Setup

1. Install dependencies:
   ```bash
   npm install
   ```

2. Set environment variables:
   ```bash
   export MILEAGE_SECRET_KEY=sk_live_your_key_here
   export MILEAGE_API_URL=http://localhost:8000  # or production URL
   export ALLOWED_ORIGIN=http://localhost:5173   # your frontend origin
   ```

3. Run the server:
   ```bash
   npm start
   ```

## Endpoints

### POST /api/mileage-token

Exchange a user ID for an embed token.

**Request:**
```json
{
  "userId": "user-123",
  "email": "user@example.com",
  "name": "John Doe"
}
```

**Response:**
```json
{
  "token": "eyJ...",
  "expiresAt": "2024-01-15T10:45:00Z"
}
```

## Security Notes

- Never expose your secret key (`sk_*`) to the client
- Always validate the user session before issuing tokens
- Consider adding rate limiting in production
- Use HTTPS in production
