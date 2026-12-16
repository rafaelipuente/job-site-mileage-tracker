import type { CapacitorConfig } from '@capacitor/cli';

const apiUrl = process.env.CAPACITOR_API_URL || 'http://localhost:5555';

const config: CapacitorConfig = {
  appId: 'com.rafaelipuente.mileagetracker',
  appName: 'Job Site Mileage Tracker',
  webDir: 'dist',
  
  ios: {
    contentInset: 'always',
    backgroundColor: '#000000',
  },
  
  server: {
    androidScheme: 'https',
  },
  
  plugins: {
    Geolocation: {
      enableHighAccuracy: true,
      backgroundUpdates: true,
    },
  },
};

export default config;
