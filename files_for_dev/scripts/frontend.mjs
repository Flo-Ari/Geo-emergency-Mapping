/** Optional development runner. The product never imports this directory. */
import {existsSync, mkdirSync, symlinkSync} from 'node:fs'
import {fileURLToPath} from 'node:url'
import {spawnSync} from 'node:child_process'
const root=fileURLToPath(new URL('../../',import.meta.url))
const frontend=new URL('../../frontend/',import.meta.url)
const mode=process.argv[2]??'test'
if(!['test','e2e','assets'].includes(mode))throw new Error('Use test, e2e or assets')
if(!existsSync(new URL('node_modules/',frontend)))throw new Error('先在 frontend 运行 npm ci')
// Resolve testing packages from the same installation as the product, including Vue.
// Only the removable directory contains this link; no product file links back to it.
const link=new URL('../frontend/node_modules',import.meta.url)
if(!existsSync(link))symlinkSync('../../frontend/node_modules',link,'dir')
mkdirSync(new URL('../artifacts/',import.meta.url),{recursive:true})
const commands=mode==='assets'
  ? ['verify-cesium.mjs','verify-maplibre.mjs'].map(file=>[fileURLToPath(new URL('../frontend/checks/'+file,import.meta.url))])
  : mode==='e2e'
    ? [[fileURLToPath(new URL('node_modules/@playwright/test/cli.js',frontend)),'test','--config',root+'files_for_dev/frontend/playwright.config.ts',...process.argv.slice(3)]]
    : [[fileURLToPath(new URL('node_modules/vitest/vitest.mjs',frontend)),'run','--config',root+'files_for_dev/frontend/vitest.config.ts',...process.argv.slice(3)]]
for(const args of commands){
  const child=spawnSync(process.execPath,args,{cwd:frontend,stdio:'inherit'})
  if(child.error)throw child.error
  if(child.status!==0)process.exit(child.status??1)
}
