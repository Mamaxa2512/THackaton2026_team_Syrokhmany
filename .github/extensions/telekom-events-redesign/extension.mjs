import { createHash, randomUUID } from 'node:crypto'
import { mkdir, readFile, rename, unlink, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { homedir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { CanvasError, createCanvas, joinSession } from '@github/copilot-sdk/extension'
import declaration from './extension.json' with { type: 'json' }

const extensionDirectory = dirname(fileURLToPath(import.meta.url))
const workspaceIdentity = resolve(extensionDirectory, '../../..')
const copilotHome = process.env.COPILOT_HOME && process.env.COPILOT_HOME.length > 0
  ? process.env.COPILOT_HOME
  : join(homedir(), '.copilot')
const stateDirectory = join(copilotHome, 'extension-data', 'telekom-events-redesign')
const stateFile = join(
  stateDirectory,
  `${createHash('sha256').update(workspaceIdentity).digest('hex')}.json`,
)
const servers = new Map()
const knownScreens = new Set([
  'home',
  'auth',
  'join',
  'notes',
  'folder',
  'profile',
  'invitation',
  'event-overview',
  'now',
  'schedule',
  'attendee-speeches',
  'updates',
  'pass',
  'feedback',
  'questions',
  'expectations',
  'organizer-overview',
  'create-event',
  'edit-event',
  'organizer-agenda',
  'organizer-speeches',
  'attendance',
  'organizer-questions',
  'announcements',
  'tasks',
  'new-task',
  'settings',
])
const knownStates = new Set(['default', 'loading', 'empty', 'error', 'success'])
const assets = new Map([
  ['/', { file: 'prototype.html', type: 'text/html; charset=utf-8' }],
  ['/prototype.html', { file: 'prototype.html', type: 'text/html; charset=utf-8' }],
  ['/prototype.css', { file: 'prototype.css', type: 'text/css; charset=utf-8' }],
  ['/prototype.js', { file: 'prototype.js', type: 'text/javascript; charset=utf-8' }],
])

function defaultViewState() {
  return { screenId: 'home', screenState: 'default' }
}

function isValidViewState(value, legacy = false) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false
  const keys = Object.keys(value).sort()
  const expectedKeys = legacy
    ? ['mobileViewport', 'screenId', 'screenState']
    : ['screenId', 'screenState']
  return keys.length === expectedKeys.length
    && keys.every((key, index) => key === expectedKeys[index])
    && knownScreens.has(value.screenId)
    && knownStates.has(value.screenState)
    && (!legacy || typeof value.mobileViewport === 'boolean')
}

async function loadSavedViewState() {
  let contents
  try {
    contents = await readFile(stateFile, 'utf8')
  } catch (error) {
    if (error?.code === 'ENOENT') return defaultViewState()
    throw error
  }

  let record
  try {
    record = JSON.parse(contents)
  } catch {
    throw new CanvasError(
      'prototype_state_corrupt',
      'Saved prototype state is invalid JSON and was not overwritten.',
    )
  }

  const legacy = record?.version === 1
  const validState = isValidViewState(record?.state, legacy)
  if (
    !record
    || Object.keys(record).sort().join(',') !== 'format,state,version,workspaceIdentity'
    || record.format !== 'telekom-events-redesign-state'
    || (!legacy && record.version !== 2)
    || record.workspaceIdentity !== workspaceIdentity
    || !validState
  ) {
    throw new CanvasError(
      'prototype_state_unrecognized',
      'Saved prototype state has an unsupported format and was not overwritten.',
    )
  }

  return { screenId: record.state.screenId, screenState: record.state.screenState }
}

async function saveViewState(state) {
  await loadSavedViewState()
  const record = {
    format: 'telekom-events-redesign-state',
    version: 2,
    workspaceIdentity,
    state,
  }
  const temporaryFile = `${stateFile}.${process.pid}.${randomUUID()}.tmp`

  try {
    await writeFile(temporaryFile, JSON.stringify(record), {
      encoding: 'utf8',
      flag: 'wx',
      mode: 0o600,
    })
    await rename(temporaryFile, stateFile)
  } catch (error) {
    try {
      await unlink(temporaryFile)
    } catch (cleanupError) {
      if (cleanupError?.code !== 'ENOENT') throw cleanupError
    }
    throw error
  }
}

function sendJson(response, status, value) {
  const contents = Buffer.from(JSON.stringify(value))
  response.writeHead(status, {
    'Cache-Control': 'no-store',
    'Content-Length': contents.length,
    'Content-Type': 'application/json; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
  })
  response.end(contents)
}

async function handleStateRequest(request, response) {
  if (request.method === 'GET') {
    try {
      sendJson(response, 200, await loadSavedViewState())
    } catch (error) {
      const message = error instanceof CanvasError
        ? error.message
        : 'Saved prototype state could not be read.'
      sendJson(response, 500, { error: message })
    }
    return
  }

  if (request.method !== 'POST') {
    response.writeHead(405, { Allow: 'GET, POST' })
    response.end()
    return
  }

  const contentType = request.headers['content-type']?.split(';')[0].trim().toLowerCase()
  if (contentType !== 'application/json') {
    sendJson(response, 415, { error: 'State updates must use application/json.' })
    return
  }

  const chunks = []
  let size = 0
  let tooLarge = false
  for await (const chunk of request) {
    size += chunk.length
    if (size > 8192) {
      tooLarge = true
      chunks.length = 0
    } else if (!tooLarge) {
      chunks.push(chunk)
    }
  }

  if (tooLarge) {
    sendJson(response, 413, { error: 'The prototype state payload is too large.' })
    return
  }

  let state
  try {
    state = JSON.parse(Buffer.concat(chunks).toString('utf8'))
  } catch {
    sendJson(response, 400, { error: 'The prototype state payload must be valid JSON.' })
    return
  }

  if (!isValidViewState(state)) {
    sendJson(response, 400, { error: 'The prototype state payload is invalid.' })
    return
  }

  try {
    await saveViewState(state)
    response.writeHead(204, { 'Cache-Control': 'no-store' })
    response.end()
  } catch {
    sendJson(response, 500, { error: 'Prototype state could not be saved.' })
  }
}

async function serveAsset(request, response) {
  let pathname
  try {
    pathname = new URL(request.url ?? '/', 'http://127.0.0.1').pathname
  } catch {
    response.writeHead(400, { 'Content-Type': 'text/plain; charset=utf-8' })
    response.end('Invalid request path')
    return
  }

  if (pathname === '/state') {
    await handleStateRequest(request, response)
    return
  }

  if (request.method !== 'GET' && request.method !== 'HEAD') {
    response.writeHead(405, { Allow: 'GET, HEAD' })
    response.end()
    return
  }

  const asset = assets.get(pathname)
  if (!asset) {
    response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' })
    response.end('Not found')
    return
  }

  let contents
  try {
    contents = await readFile(join(extensionDirectory, asset.file))
  } catch {
    response.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' })
    response.end('Prototype asset unavailable. Reload the canvas.')
    return
  }

  response.writeHead(200, {
    'Cache-Control': 'no-store',
    'Content-Length': contents.length,
    'Content-Security-Policy':
      "default-src 'self'; img-src 'self' https://images.unsplash.com data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'",
    'Content-Type': asset.type,
    'Referrer-Policy': 'no-referrer',
    'X-Content-Type-Options': 'nosniff',
  })
  response.end(request.method === 'HEAD' ? undefined : contents)
}

async function startServer() {
  const server = createServer((request, response) => {
    void serveAsset(request, response).catch(() => {
      if (response.headersSent) {
        response.destroy()
        return
      }
      sendJson(response, 500, { error: 'The prototype request could not be completed.' })
    })
  })

  await new Promise((resolve, reject) => {
    const onError = (error) => {
      server.off('listening', onListening)
      reject(error)
    }
    const onListening = () => {
      server.off('error', onError)
      resolve()
    }

    server.once('error', onError)
    server.once('listening', onListening)
    server.listen(0, '127.0.0.1')
  })

  const address = server.address()
  if (!address || typeof address === 'string') {
    await new Promise((resolve) => server.close(resolve))
    throw new Error('The local prototype server did not receive a TCP address.')
  }

  return { server, url: `http://127.0.0.1:${address.port}/` }
}

async function stopServer(instanceId) {
  const entry = servers.get(instanceId)
  if (!entry) return

  servers.delete(instanceId)
  if (entry.server.listening) {
    await new Promise((resolve) => entry.server.close(resolve))
  }
}

const canvas = createCanvas({
  ...declaration.canvases[0],
  open: async ({ instanceId }) => {
    let entry = servers.get(instanceId)
    if (!entry?.server.listening) {
      if (entry) await stopServer(instanceId)
      try {
        await mkdir(stateDirectory, { recursive: true })
        await loadSavedViewState()
        entry = await startServer()
      } catch (error) {
        if (error instanceof CanvasError) throw error
        const detail = error instanceof Error ? error.message : 'Unknown server error'
        throw new CanvasError(
          'prototype_open_failed',
          `Could not load the saved view or start the design prototype server: ${detail}`,
        )
      }
      servers.set(instanceId, entry)
    }

    return {
      title: 'Deutsche Telekom Events — Visual redesign',
      url: entry.url,
    }
  },
  onClose: async ({ instanceId }) => {
    await stopServer(instanceId)
  },
})

await joinSession({ canvases: [canvas] })
