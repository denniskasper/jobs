import { defineConfig } from 'orval'

export default defineConfig({
  jobs: {
    input: './openapi.json',
    output: {
      target: './src/api/generated.ts',
      client: 'react-query',
      httpClient: 'fetch',
      override: {
        fetch: { includeHttpResponseReturnType: false },
        mutator: { path: './src/api/request.ts', name: 'request' },
      },
    },
  },
})
