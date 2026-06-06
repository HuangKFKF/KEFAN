# Proxy Configuration Fix

## Problem
API requests from frontend were going to `http://localhost:3002/api/...` instead of being proxied to backend at `http://localhost:8001/api/...`, causing 500 errors.

## Root Cause
When using a custom port (PORT=3002) with Create React App, the simple `"proxy"` field in package.json may not work reliably. Need explicit proxy middleware configuration.

## Solution
Created `setupProxy.js` file in `web-timevis/frontend/src/` to explicitly configure proxy middleware:

```javascript
const { createProxyMiddleware } = require('http-proxy-middleware');

module.exports = function(app) {
  app.use(
    '/api',
    createProxyMiddleware({
      target: 'http://localhost:8001',
      changeOrigin: true,
      logLevel: 'debug',
    })
  );
};
```

## Changes Made
1. **Installed dependency**: `npm install --save-dev http-proxy-middleware`
2. **Created file**: `web-timevis/frontend/src/setupProxy.js`
3. **Restarted frontend**: Stopped and restarted frontend server to load new proxy configuration

## How It Works
- All requests to `/api/*` from frontend (port 3002) are now proxied to backend (port 8001)
- Example: `fetch('/api/v1/recommendation/suggest')` → `http://localhost:8001/api/v1/recommendation/suggest`
- The proxy middleware handles CORS and connection issues automatically

## Status
✓ http-proxy-middleware installed
✓ setupProxy.js created
✓ Frontend restarted (process ID: 8)
✓ Backend running (process ID: 3)
✓ Proxy configuration active

## Testing
1. Open browser at http://localhost:3002
2. Open browser DevTools (F12) → Network tab
3. Select a training task
4. Click "Get Recommendations" in Active Learning tab
5. Check Network tab - should see:
   - Request URL: `http://localhost:3002/api/v1/recommendation/suggest`
   - Status: 200 OK (not 500)
   - Response with recommended samples

## Previous Fixes
1. **Path conversion**: Added WSL to Windows path conversion in backend
2. **Proxy configuration**: Added explicit proxy middleware for frontend

## Next Steps
- Refresh browser page
- Test Active Learning recommendations
- Test Anomaly Detection
- Verify Query Results Panel displays data correctly
