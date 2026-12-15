import { afterEach, expect, it } from 'vitest'
import { mkdtemp, mkdir, writeFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join, resolve, sep, basename } from 'node:path'
import { createHash } from 'node:crypto'
import { verifiedCpuArtifact } from '../../../local/cpu-trial-preview'
const roots: string[] = []
afterEach(async () => {
  for (const root of roots.splice(0)) {
    if (
      !resolve(root).startsWith(resolve(tmpdir()) + sep) ||
      !basename(root).startsWith('cpu-view-')
    )
      throw Error('Unsafe test cleanup')
    await rm(root, { recursive: true, force: true })
  }
})
it('本地真实产物读取必须绑定已验证回执、大小及SHA，篡改拒绝', async () => {
  const root = await mkdtemp(join(tmpdir(), 'cpu-view-'))
  roots.push(root)
  const folder = join(root, 'data/cpu/fixture')
  await mkdir(folder, { recursive: true })
  const glb = join(folder, 'scene.glb'),
    receipt = join(folder, 'download-receipt.json'),
    bytes = Buffer.from('synthetic-test-bytes')
  await writeFile(glb, bytes)
  await writeFile(
    receipt,
    JSON.stringify({
      scope: 'readonly_existing_cpu_trial_evidence',
      artifact_sha_verified: true,
      glb,
      outputs: [
        {
          file: 'scene.glb',
          sha256: createHash('sha256').update(bytes).digest('hex'),
          size_bytes: bytes.length,
        },
      ],
      checks: {
        blender_version: 'test-only',
        static_no_engineering_objects: true,
        snapshot: { triangle_count: 1 },
      },
    }),
  )
  expect((await verifiedCpuArtifact(receipt, root)).bytes).toEqual(bytes)
  expect((await verifiedCpuArtifact(receipt, root)).manifest.static_scan).toBe(true)
  await writeFile(glb, 'changed')
  await expect(verifiedCpuArtifact(receipt, root)).rejects.toThrow('cpu_preview_sha_mismatch')
})
