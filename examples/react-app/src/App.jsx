import { useState, useEffect, useCallback } from 'react';

const TOKEN_SERVER_URL = 'http://localhost:3001';
const API_URL = 'http://localhost:8000';
const PUBLISHABLE_KEY = 'pk_live_your_key_here';

export default function App() {
  const [token, setToken] = useState(null);
  const [isTracking, setIsTracking] = useState(false);
  const [locations, setLocations] = useState([]);
  const [error, setError] = useState(null);
  const [position, setPosition] = useState(null);

  const getToken = useCallback(async () => {
    try {
      const response = await fetch(`${TOKEN_SERVER_URL}/api/mileage-token`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          userId: 'demo-user-123',
          name: 'Demo User',
        }),
      });
      
      if (!response.ok) {
        throw new Error('Token exchange failed');
      }
      
      const data = await response.json();
      setToken(data.token);
      return data.token;
    } catch (err) {
      setError(`Failed to get token: ${err.message}`);
      return null;
    }
  }, []);

  useEffect(() => {
    getToken();
  }, [getToken]);

  const watchPosition = useCallback(() => {
    if (!navigator.geolocation) {
      setError('Geolocation not supported');
      return null;
    }

    return navigator.geolocation.watchPosition(
      (pos) => {
        setPosition({
          lat: pos.coords.latitude,
          lng: pos.coords.longitude,
          accuracy_m: pos.coords.accuracy,
          speed_mps: pos.coords.speed,
        });
        setError(null);
      },
      (err) => {
        setError(`Location error: ${err.message}`);
      },
      { enableHighAccuracy: true }
    );
  }, []);

  const startTracking = async () => {
    if (!token || !position) return;

    try {
      const response = await fetch(`${API_URL}/v1/embed/stops/start`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
          'X-Publishable-Key': PUBLISHABLE_KEY,
          'Origin': window.location.origin,
        },
        body: JSON.stringify({
          lat: position.lat,
          lng: position.lng,
          accuracy_m: position.accuracy_m,
        }),
      });

      if (!response.ok) {
        const data = await response.json();
        throw new Error(data.detail || 'Failed to start');
      }

      const stop = await response.json();
      setIsTracking(true);
      setLocations(prev => [...prev, { ...stop, type: 'stop_start' }]);
    } catch (err) {
      setError(err.message);
    }
  };

  const saveLocation = async () => {
    if (!token || !position) return;

    try {
      const response = await fetch(`${API_URL}/v1/embed/save-location`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`,
          'X-Publishable-Key': PUBLISHABLE_KEY,
          'Origin': window.location.origin,
        },
        body: JSON.stringify({
          lat: position.lat,
          lng: position.lng,
          accuracy_m: position.accuracy_m,
          speed_mps: position.speed_mps,
        }),
      });

      if (!response.ok) {
        const data = await response.json();
        if (data.detail?.code === 'moving_too_fast') {
          setError(`Slow down! Moving at ${data.detail.speed_mph?.toFixed(0)} mph`);
          return;
        }
        throw new Error(data.detail || 'Failed to save');
      }

      const result = await response.json();
      setLocations(prev => [...prev, { ...result.location, type: 'manual' }]);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    const watchId = watchPosition();
    return () => {
      if (watchId !== null) {
        navigator.geolocation.clearWatch(watchId);
      }
    };
  }, [watchPosition]);

  return (
    <div style={{ padding: 20, maxWidth: 400, margin: '0 auto' }}>
      <h1 style={{ fontSize: 24, marginBottom: 20 }}>Mileage Tracker Demo</h1>
      
      {error && (
        <div style={{ 
          background: 'rgba(255, 69, 58, 0.2)', 
          color: '#ff453a',
          padding: 12, 
          borderRadius: 8, 
          marginBottom: 16 
        }}>
          {error}
        </div>
      )}

      <div style={{ 
        background: '#1c1c1e', 
        padding: 16, 
        borderRadius: 12, 
        marginBottom: 16 
      }}>
        <div style={{ fontSize: 14, color: '#8e8e93', marginBottom: 8 }}>
          Current Position
        </div>
        {position ? (
          <div style={{ fontSize: 14 }}>
            {position.lat.toFixed(6)}, {position.lng.toFixed(6)}
            <br />
            <span style={{ color: '#8e8e93' }}>
              ±{position.accuracy_m?.toFixed(0)}m
              {position.speed_mps && ` • ${(position.speed_mps * 2.237).toFixed(0)} mph`}
            </span>
          </div>
        ) : (
          <div style={{ color: '#8e8e93' }}>Waiting for location...</div>
        )}
      </div>

      <div style={{ display: 'flex', gap: 12, marginBottom: 20 }}>
        <button
          onClick={startTracking}
          disabled={!token || !position || isTracking}
          style={{
            flex: 1,
            padding: '12px 16px',
            background: isTracking ? '#3a3a3c' : '#30d158',
            color: '#fff',
            border: 'none',
            borderRadius: 8,
            fontSize: 16,
            fontWeight: 600,
            cursor: 'pointer',
            opacity: (!token || !position || isTracking) ? 0.5 : 1,
          }}
        >
          {isTracking ? 'Tracking...' : 'Start Tracking'}
        </button>

        <button
          onClick={saveLocation}
          disabled={!token || !position}
          style={{
            flex: 1,
            padding: '12px 16px',
            background: '#0a84ff',
            color: '#fff',
            border: 'none',
            borderRadius: 8,
            fontSize: 16,
            fontWeight: 600,
            cursor: 'pointer',
            opacity: (!token || !position) ? 0.5 : 1,
          }}
        >
          Save Location
        </button>
      </div>

      {locations.length > 0 && (
        <div style={{ background: '#1c1c1e', borderRadius: 12, padding: 16 }}>
          <div style={{ fontSize: 14, color: '#8e8e93', marginBottom: 12 }}>
            Saved Locations ({locations.length})
          </div>
          {locations.map((loc, i) => (
            <div 
              key={i} 
              style={{ 
                padding: '8px 0',
                borderBottom: i < locations.length - 1 ? '1px solid #2c2c2e' : 'none'
              }}
            >
              <div style={{ fontSize: 14 }}>{loc.address}</div>
              <div style={{ fontSize: 12, color: '#8e8e93' }}>
                {loc.type === 'manual' ? 'Manual' : 'Auto'}
              </div>
            </div>
          ))}
        </div>
      )}

      <div style={{ 
        marginTop: 20, 
        fontSize: 12, 
        color: '#636366', 
        textAlign: 'center' 
      }}>
        Token: {token ? '✓ Valid' : '⏳ Loading...'}
      </div>
    </div>
  );
}
