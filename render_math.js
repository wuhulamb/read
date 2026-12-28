const katex = require('katex');

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => { input += chunk; });
process.stdin.on('end', () => {
  try {
    const { tex, displayMode } = JSON.parse(input);
    const html = katex.renderToString(tex, {
      displayMode: Boolean(displayMode),
      output: 'htmlAndMathml',
      throwOnError: true,
      strict: 'ignore',
    });
    process.stdout.write(html);
  } catch (err) {
    console.error(err && err.message ? err.message : String(err));
    process.exit(1);
  }
});
