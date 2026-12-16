/**
 * Persistent runner for the jsdom test harnesses.
 *
 * Usage: node js_serve.js <harness.js>
 *
 * Starting `node` + jsdom costs about one second per test. This process loads a harness once
 * and then runs it for every scenario received on stdin (one JSON scenario per line), exactly
 * as `node harness.js '<scenario>'` would: the harness sees the scenario as process.argv[2] and
 * whatever it writes with process.stdout.write is the answer.
 *
 * Reply, one JSON line per request: {"ok": true, "out": "<harness stdout>"} or
 * {"ok": false, "error": "<message and stack>"}.
 */

'use strict'

const fs = require('fs')
const path = require('path')
const readline = require('readline')
const { createRequire } = require('module')

const harnessPath = path.resolve(process.argv[2])
const source = fs.readFileSync(harnessPath, 'utf8')
const harnessRequire = createRequire(harnessPath)
// The harness is a plain script: wrap it so each scenario gets a fresh scope.
const runHarness = new Function('require', 'process', '__dirname', '__filename', source)

let pending = null

process.on('unhandledRejection', (err) => {
  if (pending) pending.reject(err)
})

function runScenario(scenarioJson) {
  return new Promise((resolve, reject) => {
    pending = { reject }
    let out = ''
    const fakeProcess = {
      argv: [process.argv[0], harnessPath, scenarioJson],
      env: process.env,
      cwd: () => process.cwd(),
      stdout: { write: (chunk) => { out += chunk; resolve(out); return true } },
      stderr: process.stderr,
      exit: (code) => reject(new Error('harness called process.exit(' + code + ')')),
    }
    try {
      runHarness(harnessRequire, fakeProcess, path.dirname(harnessPath), harnessPath)
    } catch (err) {
      reject(err)
    }
  })
}

function reply(payload) {
  process.stdout.write(JSON.stringify(payload) + '\n')
}

const lines = readline.createInterface({ input: process.stdin })
let queue = Promise.resolve()
lines.on('line', (line) => {
  queue = queue.then(() =>
    runScenario(line).then(
      (out) => reply({ ok: true, out }),
      (err) => reply({ ok: false, error: String((err && err.stack) || err) }),
    ).finally(() => { pending = null }),
  )
})
