"""Check the frontend's actual mock and request against A02 contracts."""
import json
import subprocess
from pathlib import Path

from contracts.validate import check

ROOT = Path(__file__).resolve().parents[2]


def test_frontend_contract():
    script = """
import { createClient } from './web/translator/client.js';
let request;
const mock = await createClient({mock: true})('Ma a könyvtárba megyek.');
try {
  await createClient({fetchImpl: async (url, options) => {
    request = JSON.parse(options.body);
    return {ok: false, json: async () => ({code: 'busy', message: 'Try later', retryable: true})};
  }})('sample');
} catch (error) {
  console.log(JSON.stringify({request, response: mock,
    error: {code: error.code, message: error.message, retryable: error.retryable}}));
}
"""
    data = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", script], cwd=ROOT, text=True, encoding="utf-8"
    ))
    for key, schema in [("request", "translate_request"), ("response", "translate_response"),
                        ("error", "error")]:
        assert check(schema, data[key]) == []
