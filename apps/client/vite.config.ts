import { defineConfig } from 'vite';

export default defineConfig({
  server: {
    fs: {
      deny: [
        '.env',
        '.env.*',
        '*.{crt,pem,key,p12,pfx,cer,der}',
        '.npmrc',
        '.yarnrc.yml',
        '**/.git/**',
        '**/references/private/**',
        '**/docs/map-check/private/**',
        '**/data/raw/chengdu_core_osm.geojson',
        '**/work/**',
      ],
    },
  },
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          // Keep engine and protocol dependencies cacheable across gameplay updates.
          includeDependenciesRecursively: false,
          groups: [{
            debugName: 'runtime-dependencies',
            name(moduleId) {
              const path = moduleId.replaceAll('\\', '/');
              if (path.includes('/node_modules/three/')) {
                return path.endsWith('/build/three.core.js') ? 'three-core' : 'three-webgl';
              }
              if (path.includes('/node_modules/')) return 'network';
              return null;
            },
          }],
        },
      },
    },
  },
});
