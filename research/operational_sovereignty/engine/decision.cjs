'use strict';
require('./rules.js');
const {requirements}=globalThis.OmegaRules;
const fs=require('node:fs');
process.stdout.write(JSON.stringify(requirements(JSON.parse(fs.readFileSync(0,'utf8')))));
