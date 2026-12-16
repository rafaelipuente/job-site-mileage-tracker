# React App Example

This example shows how to integrate the mileage tracker embed in a React application.

## Prerequisites

1. Run the Node.js token server (see `../node-server`)
2. Have the mileage tracker API running

## Setup

1. Install dependencies:
   ```bash
   npm install
   ```

2. Update the configuration in `src/App.jsx`:
   - `TOKEN_SERVER_URL`: Your token server URL
   - `API_URL`: The mileage tracker API URL
   - `PUBLISHABLE_KEY`: Your publishable key (pk_live_*)

3. Run the development server:
   ```bash
   npm run dev
   ```

4. Open http://localhost:5173

## Features Demonstrated

- Token exchange flow
- Location watching with browser geolocation
- Starting tracking (stop/start)
- Manual location saving
- Speed filter error handling
- Displaying saved locations

## Production Notes

- Replace hardcoded URLs with environment variables
- Use proper user authentication
- Add error boundary components
- Implement token refresh on expiry
