// Checks a storyboard and fact sheet with the same rules the renderer uses,
// without rendering. The Python pipeline runs this after the storyboard agent.
//   npx tsx scripts/validate.ts input.json
// input.json is {"storyboard": ..., "factSheet": ...}. Prints OK, or every problem and exits with 1.

import {readFileSync} from 'node:fs';
import {validateStoryboard} from '../src/validate';

const input = JSON.parse(readFileSync(process.argv[2], 'utf8'));
try {
	validateStoryboard(input.storyboard, input.factSheet);
	console.log('OK');
} catch (error) {
	console.log((error as Error).message);
	process.exit(1);
}
