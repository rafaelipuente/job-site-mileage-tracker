import express from 'express';
import cors from 'cors';

const app = express();
app.use(express.json());
app.use(cors({
  origin: process.env.ALLOWED_ORIGIN || 'http://localhost:5173',
  credentials: true,
}));

const MILEAGE_API_URL = process.env.MILEAGE_API_URL || 'http://localhost:8000';
const SECRET_KEY = process.env.MILEAGE_SECRET_KEY;

if (!SECRET_KEY) {
  console.error('ERROR: MILEAGE_SECRET_KEY environment variable is required');
  console.error('Get your secret key from the organization dashboard');
  process.exit(1);
}

app.post('/api/mileage-token', async (req, res) => {
  try {
    const { userId, email, name } = req.body;
    
    if (!userId) {
      return res.status(400).json({ error: 'userId is required' });
    }

    const response = await fetch(`${MILEAGE_API_URL}/v1/embed/sessions`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${SECRET_KEY}`,
      },
      body: JSON.stringify({
        external_user_id: userId,
        display_name: name || userId,
      }),
    });

    if (!response.ok) {
      const error = await response.json();
      console.error('Token exchange failed:', error);
      return res.status(response.status).json({ error: error.detail || 'Token exchange failed' });
    }

    const { embed_token, expires_at } = await response.json();
    
    res.json({
      token: embed_token,
      expiresAt: expires_at,
    });
  } catch (error) {
    console.error('Token exchange error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

app.get('/health', (req, res) => {
  res.json({ status: 'ok' });
});

const PORT = process.env.PORT || 3001;
app.listen(PORT, () => {
  console.log(`Token server running on http://localhost:${PORT}`);
  console.log(`  POST /api/mileage-token - Exchange user ID for embed token`);
  console.log(`  GET /health - Health check`);
});
