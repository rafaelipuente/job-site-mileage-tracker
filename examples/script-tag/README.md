# Script Tag Example

This example shows how to integrate the mileage tracker embed with vanilla JavaScript and HTML.

## Usage

1. Run the Node.js token server (see `../node-server`)
2. Have the mileage tracker API running
3. Open `index.html` in a browser, or serve it via a local server:

   ```bash
   npx serve .
   ```

## Configuration

Edit the `CONFIG` object in `index.html`:

```javascript
const CONFIG = {
  TOKEN_SERVER_URL: 'http://localhost:3001',
  API_URL: 'http://localhost:8000',
  PUBLISHABLE_KEY: 'pk_live_your_key_here',
  USER_ID: 'demo-user-123',
};
```

## Features Demonstrated

- No build step required
- Pure vanilla JavaScript
- Token exchange flow
- Browser geolocation watching
- Starting tracking
- Manual location saving with speed filter handling
- Location list display

## Production Notes

- Use HTTPS for geolocation to work
- Replace hardcoded configuration with server-rendered values
- Add proper user authentication
- Consider bundling for production
