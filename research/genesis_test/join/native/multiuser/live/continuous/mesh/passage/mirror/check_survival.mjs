import { readFileSync } from 'node:fs'
import { assess } from './survival.mjs'
if (process.argv.length!==3) throw Error('Supply one private redacted plan')
const report=assess(JSON.parse(readFileSync(process.argv[2],'utf8')))
console.log(JSON.stringify(report,null,2))
if (!report.modelCovered) process.exitCode=2
