const { createProxyMiddleware } = require('http-proxy-middleware');

module.exports = function(app) {
  const rawTarget = process.env.REACT_APP_PROXY_TARGET || 'http://127.0.0.1:8000';
  const target = rawTarget.replace('://localhost', '://127.0.0.1');

  // Proxy API requests
  app.use(
    '/api',
    createProxyMiddleware({
      target,
      changeOrigin: true,
      ws: true, // Enable WebSocket proxy
    })
  );
};
