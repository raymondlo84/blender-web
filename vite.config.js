import { defineConfig } from 'vite';

export default defineConfig({
  server: { host: true, port: 5173 },   // host:true => reachable on tailnet (0.0.0.0)
  preview: { host: true, port: 4173 },
  build: {
    target: 'esnext',
    rollupOptions: {
      input: { main: 'index.html', globe: 'snowglobe.html', ornament: 'ornament.html' },
    },
  },
  plugins: [
    {
      // iOS Safari caches aggressively — no-store everywhere so fixes reach the phone
      name: 'no-store-cache',
      configureServer(server) {
        server.middlewares.use((req, res, next) => {
          res.setHeader('Cache-Control', 'no-store');
          next();
        });
      },
    },
  ],
});