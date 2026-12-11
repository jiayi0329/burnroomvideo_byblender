import { createHash } from 'node:crypto'
import { mkdir, writeFile, readFile, lstat } from 'node:fs/promises'
import { resolve } from 'node:path'

/** One key/payload per explicitly configured review, persisted before upstream. */
export async function reserveSubmission(
  directory: string,
  review: string,
  key: string,
  payload: Record<string, unknown>,
) {
  if (!/^[a-f0-9]{64}$/.test(review) || !/^[A-Za-z0-9][A-Za-z0-9_-]{7,95}$/.test(key))
    throw Error('invalid_review')
  const sha = (text: string) => createHash('sha256').update(text).digest('hex')
  const record = {
    review,
    key_sha256: sha(key),
    payload_sha256: sha(
      JSON.stringify(
        Object.fromEntries(Object.entries(payload).sort(([a], [b]) => a.localeCompare(b))),
      ),
    ),
  }
  await mkdir(directory, { recursive: true })
  if ((await lstat(directory)).isSymbolicLink()) throw Error('unsafe_reservation_directory')
  const path = resolve(directory, review + '.json')
  try {
    await writeFile(path, JSON.stringify(record), { flag: 'wx', mode: 0o600 })
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== 'EEXIST') throw error
    const info = await lstat(path)
    if (!info.isFile() || info.isSymbolicLink() || info.size > 4096)
      throw Error('unsafe_reservation')
    const saved = JSON.parse(await readFile(path, 'utf8'))
    if (JSON.stringify(saved) !== JSON.stringify(record)) throw Error('review_already_reserved')
  }
}
