import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { execSync } from 'child_process'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')

  let gitCommit = 'unknown'
  let gitDirty = ''
  try {
    gitCommit = execSync('git rev-parse HEAD').toString().trim()
    const dirty = execSync('git status --porcelain').toString().trim()
    gitDirty = dirty ? '-dirty' : ''
  } catch {
    if (process.env.CI) {
      throw new Error('Git commit unavailable in CI environment. Refusing to build official distribution.')
    }
  }

  const buildDate = new Date().toISOString()
  const buildProfile = env.VITE_BUILD_PROFILE || mode || 'development'
  const buildVersion = '2.0.0'
  const buildId = `SEFEL-${buildVersion}-${buildProfile.toUpperCase()}-${gitCommit.slice(0, 8)}${gitDirty}-${Date.now()}`

  return {
    plugins: [react()],
    server: {
      watch: { ignored: ['**/src-tauri/target/**', '**/src-tauri/gen/**'] },
    },
    define: {
      __BUILD_COMMIT__: JSON.stringify(gitCommit + gitDirty),
      __BUILD_DATE__: JSON.stringify(buildDate),
      __BUILD_VERSION__: JSON.stringify(buildVersion),
      __BUILD_PROFILE__: JSON.stringify(buildProfile),
      __BUILD_DIRTY__: JSON.stringify(gitDirty ? true : false),
      __BUILD_ID__: JSON.stringify(buildId),
    },
  }
})
