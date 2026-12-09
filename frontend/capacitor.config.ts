import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'org.aers.emergency',
  appName: 'AERS',
  webDir: 'dist',
  server: { androidScheme: 'http' },
  plugins: {
    Geolocation: {
      permissions: {
        location: 'AERS uses your location to attach coordinates to an emergency SOS report.',
        coarseLocation: 'Approximate location helps identify the area of an emergency report.'
      }
    }
  }
};

export default config;
